# -*- coding: utf-8 -*-
"""Tests du formulaire club autonome.

Le formulaire recopie UNE seule regle du reglement en JavaScript : le calcul des
dates d'engagement. Ce fichier la croise avec `regles.dates_cloture` sur deux
annees completes — c'est la garantie que les deux implementations ne divergent
pas silencieusement.

Necessite node pour la comparaison JS (ignoree proprement s'il est absent).
Execution depuis la racine du module :  python tests/test_formulaire.py
"""
import io, json, os, re, subprocess, sys
from datetime import date, timedelta

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, RACINE)
sys.path.insert(0, ICI)
import regles as R
import formulaire_club as FC

ko = []
_n = [0]


def ok(cond, msg):
    _n[0] += 1
    if not cond:
        ko.append(msg)


HTML = FC.generer()

# --- 1. Le fichier genere se tient tout seul ------------------------------
ok(HTML.startswith("<!DOCTYPE html>"), "le formulaire n'est pas un document HTML complet")
ok("__CONSTANTES__" not in HTML, "marqueur de constantes non remplace")
# Hors ligne : aucune ressource chargee depuis le reseau. Les seules URL
# admises sont les liens HelloAsso du hors delai, affiches comme du texte
# dans l'apercu (reglement 2026-2027 V2 p.11), jamais charges.
_urls = set(re.findall(r"""https?://[^\s"'<>)]+""", HTML))
ok(_urls <= {R.LIEN_HELLOASSO_HD, R.LIEN_HELLOASSO_HD_COURT},
   "URL inattendue dans le formulaire : %s" % sorted(_urls))
ok(not re.search(r"""(src|href)\s*=\s*["']?https?:|url\(\s*["']?https?:|@import|fetch\(|XMLHttpRequest""",
                 HTML, re.I),
   "le formulaire appelle une ressource externe : il doit fonctionner hors ligne")
ok(R.SAISON in HTML, "la saison n'apparait pas dans le formulaire")
ok(FC.nom_fichier().endswith(".html"), "nom de fichier inattendu")

# --- 2. Les constantes injectees viennent bien de regles.py ---------------
m = re.search(r"var C = (\{.*?\});\n", HTML, re.S)
ok(m is not None, "bloc de constantes introuvable")
C = json.loads(m.group(1)) if m else {}
ok(C.get("tarifs") == R.TARIFS, "tarifs non injectes depuis regles.py")
ok(C.get("planchers") == R.PLANCHERS, "planchers non injectes depuis regles.py")
ok(C.get("delai_samedi") == R.DELAI_SAMEDI and C.get("delai_dimanche") == R.DELAI_DIMANCHE,
   "delais non injectes depuis regles.py")
ok([t["cle"] for t in C.get("types", [])] == list(R.TYPES_PROPOSES), "types d'epreuve du formulaire")
ok(len(C.get("mentions", [])) == len(R.MENTIONS), "mentions incompletes")

# --- 3. datesEngagement (JS) == dates_cloture (Python) --------------------
def _node_dispo():
    try:
        subprocess.run(["node", "--version"], capture_output=True, timeout=10)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


if not _node_dispo():
    print("node absent : comparaison JS/Python ignoree")
else:
    corps = re.search(r"(function datesEngagement\(iso\)\{.*?\n\})\n", HTML, re.S)
    ok(corps is not None, "fonction datesEngagement introuvable dans le formulaire")
    if corps:
        jours = []
        d = date(2026, 1, 1)
        while d <= date(2027, 12, 31):
            jours.append(d.isoformat())
            d += timedelta(days=1)
        script = ("var C = " + json.dumps({"delai_samedi": R.DELAI_SAMEDI,
                                           "delai_dimanche": R.DELAI_DIMANCHE}) + ";\n"
                  + corps.group(1) + "\n"
                  + "var out = {};\n"
                  + "%s.forEach(function(j){ out[j] = datesEngagement(j); });\n" % json.dumps(jours)
                  + "console.log(JSON.stringify(out));\n")
        f = os.path.join(ICI, "_datesEngagement.js")
        io.open(f, "w", encoding="utf-8").write(script)
        r = subprocess.run(["node", f], capture_output=True, text=True, timeout=60)
        os.remove(f)
        ok(r.returncode == 0, "node a echoue : %s" % r.stderr[:300])
        if r.returncode == 0:
            js = json.loads(r.stdout)
            ecarts = []
            for j in jours:
                py = R.dates_cloture(j)
                a = js[j]
                attendu = {
                    "jour": py["jour_debut"],
                    "applicable": py["applicable"],
                    "cloture": py["cloture"].isoformat() if py["cloture"] else None,
                    "extranet": py["extranet"].isoformat(),
                    "hors_delai": py["hors_delai"].isoformat(),
                }
                if a != attendu:
                    ecarts.append((j, a, attendu))
            ok(not ecarts, "%d ecart(s) JS/Python, ex. %r" % (len(ecarts), ecarts[:2]))
            mercredis = [j for j in jours
                         if js[j]["applicable"] and js[j]["cloture"]
                         and date.fromisoformat(js[j]["cloture"]).weekday() != 2]
            ok(not mercredis, "cloture hors mercredi cote JS : %r" % mercredis[:3])
            print("dates comparees : %d jours, 0 ecart" % len(jours))

# --- 4. Aller-retour club -> ATR -----------------------------------------
import app as A
A.DATA_FILE = os.path.join(ICI, "notes_formulaire_test.json")
c = A.app.test_client()

r = c.get("/api/formulaire-club")
ok(r.status_code == 200 and r.data.startswith(b"<!DOCTYPE html>"), "telechargement du formulaire")
ok("attachment" in r.headers.get("Content-Disposition", ""), "le formulaire doit se telecharger")

fichier_club = {
    "_format": "note-organisation-lrege", "_version": 1, "_saison": R.SAISON,
    "intitule": "Épreuve Régionale n°2 M15 Fleuret", "type_epreuve": "ER2",
    "niveau_engagement": "club",
    "date_debut": "2026-03-15", "date_fin": "2026-03-15",
    "cloture_annoncee": "2026-03-04", "extranet_annonce": "2026-03-09",
    "hors_delai_annonce": "2026-03-12",
    "lieu": {"salle": "Gymnase Jean Moulin", "cp": "54000", "ville": "Nancy"},
    "organisateur": {"club": "Cercle d'Escrime de Nancy", "email": "contact@cen.fr"},
    "epreuves": [{"jour": "2026-03-15", "categorie": "M15", "arme": "F", "genre": "H",
                  "type": "I", "appel": "10:00", "scratch": "10:30", "debut": "10:45",
                  "tarif": 10, "tarif_hors_delai": 30, "effectif_prevu": 40}],
    "mentions": dict((cle, True) for cle, _ in R.MENTIONS),
}
data = json.dumps(fichier_club).encode("utf-8")
r = c.post("/api/importer", data={"fichier": (io.BytesIO(data), "note_club.json")},
           content_type="multipart/form-data")
ok(r.status_code == 200, "import du fichier club : %s" % r.status_code)
j = r.get_json()
ok(j.get("source") == "json", "source attendue json : %r" % j.get("source"))
ok(j["note"]["intitule"] == fichier_club["intitule"], "intitule perdu a l'import")
ok(len(j["note"]["epreuves"]) == 1, "epreuve perdue a l'import")
ok(j["note"].get("id") is None, "un id est arrive dans la note importee")
ok(j["avertissements"] == [], "avertissement inattendu : %r" % j["avertissements"])

# la note du club doit passer le controle sans ecart
s = R.synthese(R.controler(j["note"]))
ok(s["bloquants"] == 0, "note club conforme attendue : %r" % s)

# saison differente -> signalee, pas refusee
autre = dict(fichier_club, _saison="2024-2025")
r = c.post("/api/importer",
           data={"fichier": (io.BytesIO(json.dumps(autre).encode()), "vieux.json")},
           content_type="multipart/form-data")
ok(r.status_code == 200 and r.get_json()["avertissements"], "saison differente non signalee")

# fichier etranger -> refus explicite
r = c.post("/api/importer",
           data={"fichier": (io.BytesIO(b'{"foo":1}'), "autre.json")},
           content_type="multipart/form-data")
ok(r.status_code == 400 and "formulaire" in r.get_json()["erreur"],
   "JSON etranger accepte a tort : %r" % r.get_json())
r = c.post("/api/importer",
           data={"fichier": (io.BytesIO(b'pas du json'), "casse.json")},
           content_type="multipart/form-data")
ok(r.status_code == 400, "JSON illisible accepte a tort")

if os.path.exists(A.DATA_FILE):
    os.remove(A.DATA_FILE)

# --- 5. Logos : aller-retour et rendu ------------------------------------
import base64, struct, zlib
import generateur as G


def _png(w, h, rgb):
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    def ch(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n"
            + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b""))


def _uri(w, h, rgb):
    return "data:image/png;base64," + base64.b64encode(_png(w, h, rgb)).decode()


LOGO_CLUB = _uri(300, 100, (31, 56, 100))
LOGO_P = _uri(200, 80, (201, 168, 76))

avec_logos = dict(fichier_club)
avec_logos["logos"] = {"club": LOGO_CLUB, "partenaires": [LOGO_P, LOGO_P]}
avec_logos["partenaires_titre"] = "Nos partenaires"

r = c.post("/api/importer",
           data={"fichier": (io.BytesIO(json.dumps(avec_logos).encode()), "logos.json")},
           content_type="multipart/form-data")
ok(r.status_code == 200, "import avec logos : %s" % r.status_code)
note = r.get_json()["note"]
ok(note["logos"]["club"] == LOGO_CLUB, "logo du club perdu a l'import")
ok(len(note["logos"]["partenaires"]) == 2, "logos partenaires perdus a l'import")

html = G.en_html(note)
ok(LOGO_CLUB in html, "logo du club absent du HTML")
ok(html.count(LOGO_P) == 2, "logos partenaires absents du HTML")
ok("Nos partenaires" in html, "titre du bandeau non repris")

pdf_avec = G.en_pdf(note)
sans = json.loads(json.dumps(note)); sans["logos"] = {"club": None, "partenaires": []}
pdf_sans = G.en_pdf(sans)
ok(pdf_avec[:4] == b"%PDF" and len(pdf_avec) > len(pdf_sans),
   "les logos n'alourdissent pas le PDF : ils n'y sont probablement pas")

# logos invalides : ignores, la note sort quand meme
casse = json.loads(json.dumps(note))
casse["logos"] = {"club": "pas-une-image",
                  "partenaires": ["data:image/png;base64,ZZZZ",
                                  "http://exemple.fr/logo.png",
                                  "data:image/png;base64," + "A" * 400]}
ok(G.logos(casse) == (None, []), "logo invalide accepte : %r" % (G.logos(casse),))
ok(G.en_pdf(casse)[:4] == b"%PDF", "un logo casse empeche la sortie PDF")
ok("<h1>" in G.en_html(casse), "un logo casse empeche la sortie HTML")

# plafond du nombre de partenaires
trop = json.loads(json.dumps(note))
trop["logos"]["partenaires"] = [LOGO_P] * 20
ok(len(G.logos(trop)[1]) == G.MAX_LOGOS_PARTENAIRES,
   "plafond de logos non applique : %d" % len(G.logos(trop)[1]))

# le formulaire club expose bien le nécessaire
ok('id="f_club"' in HTML and 'id="f_part"' in HTML, "champs de logos absents du formulaire")
ok("function apercuHtml()" in HTML, "apercu absent du formulaire")
# --- 5bis. La sortie du formulaire EST la note du club ----------------------
# (le club redige et publie sa note ; la Ligue controle, n'edite pas)
for t in ("Aperçu indicatif", "note définitive", "édite la note", "fait foi",
          "Envoyez-le à la Ligue."):
    ok(t not in HTML, "texte « Ligue editrice » encore present : %r" % t)
ok('onclick="imprimer()">Imprimer / PDF<' in HTML, "bouton Imprimer / PDF absent")
ok("w.print()" in HTML, "Imprimer / PDF n'ouvre pas la boite d'impression")
ok("Aperçu de la note" not in HTML, "ancien bouton Apercu encore present")
ok("facultatif" in HTML, "l'envoi a la Ligue n'est pas presente comme facultatif")
# table champ -> mention : champs existants, mentions du reglement
mc = json.loads(re.search(r"var MENTION_DU_CHAMP = (\{.*?\});", HTML, re.S).group(1))
TXT_JS = json.loads("[" + re.search(r"var TXT = \[(.*?)\];", HTML, re.S).group(1) + "]")
ok(set(mc) <= set(TXT_JS), "MENTION_DU_CHAMP : champ inconnu %r" % (set(mc) - set(TXT_JS)))
ok(set(mc.values()) <= set(k for k, _ in R.MENTIONS),
   "MENTION_DU_CHAMP : mention inconnue %r" % (set(mc.values()) - set(k for k, _ in R.MENTIONS)))
ok(all(k in mc.values() for k in ("restauration", "resultats", "recompenses", "tenue_epreuves")),
   "rubriques texte sans cochage automatique")
# --- 5ter. Case « dans la note » a cote de chaque champ ; obligatoires figees
OBL = set(R.MENTIONS_OBLIGATOIRES)
FAC = set(k for k, _ in R.MENTIONS) - OBL
ok(OBL and OBL < set(k for k, _ in R.MENTIONS), "mentions obligatoires inconnues : %r" % OBL)
ok(set(mc.values()) == FAC, "rubriques facultatives sans case a cote d'un champ : %r / en trop : %r"
   % (FAC - set(mc.values()), set(mc.values()) - FAC))
ok({"lieu_adresse", "contact_organisateur"} <= OBL, "adresse / contact non obligatoires")
ok(all(x["obligatoire"] == (x["cle"] in OBL) and (not x["obligatoire"] or x["base"])
       for x in C["mentions"]), "drapeau / base des mentions obligatoires mal injectes")
ok("checked disabled" in HTML, "rubriques obligatoires decochables")
anc = json.loads(re.search(r"var ANCRE_OBLIGATOIRE = (\{.*?\});", HTML, re.S).group(1))
ok(set(anc) == OBL, "rubrique obligatoire sans emplacement sous un champ : %r" % (OBL ^ set(anc)))
ok(all('id="%s"' % v in HTML for v in list(anc.values()) + list(mc)),
   "case « dans la note » rattachee a un champ inexistant")
ok("Rubriques obligatoires</h2>" not in HTML, "section separee des rubriques encore presente")
ok("6 · Ce qui figurera dans la note" not in HTML, "ancienne liste des rubriques encore presente")
if _node_dispo():
    script = (re.search(r"(function forcerObligatoires\(.*?\n\})\n", HTML, re.S).group(1) +
              "\nvar C = " + json.dumps({"mentions": C["mentions"]}) + ";\n" +
              "var ancien = {}; C.mentions.forEach(function(x){ ancien[x.cle] = false; });\n" +
              "console.log(JSON.stringify(forcerObligatoires(ancien)));\n")
    f = os.path.join(ICI, "_oblig.js")
    io.open(f, "w", encoding="utf-8").write(script)
    rr = subprocess.run(["node", f], capture_output=True, text=True, encoding="utf-8", timeout=60)
    os.remove(f)
    ok(rr.returncode == 0, "node (obligatoires) : %s" % rr.stderr[:300])
    if rr.returncode == 0:
        v = json.loads(rr.stdout)
        ok(all(v[k] for k in OBL), "ancien .json : rubrique obligatoire restee decochee")
        ok(not any(v[k] for k in FAC), "ancien .json : rubrique facultative cochee d'office")

if _node_dispo():
    fns = "\n".join(re.search(r"(function %s\(.*?\n\})\n" % f, HTML, re.S).group(1)
                    for f in ("mentionAuto", "lignesArbitrage"))
    arb = C["arbitrage"]
    script = fns + "\nvar A = " + json.dumps(arb) + ";\nconsole.log(JSON.stringify([" + \
        "mentionAuto('', 'Buvette', false), mentionAuto('Buv', 'Buvette', false)," + \
        "mentionAuto('', 'Buvette', true), mentionAuto('', '   ', false)," + \
        "lignesArbitrage([{type:'I'}], A), lignesArbitrage([{type:'I'},{type:'E'}], A)," + \
        "lignesArbitrage([], A)]));\n"
    f = os.path.join(ICI, "_form_fns.js")
    io.open(f, "w", encoding="utf-8").write(script)
    rr = subprocess.run(["node", f], capture_output=True, text=True, encoding="utf-8", timeout=60)
    os.remove(f)
    ok(rr.returncode == 0, "node (fonctions formulaire) : %s" % rr.stderr[:300])
    if rr.returncode == 0:
        v = json.loads(rr.stdout)
        ok(v[0] is True, "texte saisi dans un champ vide : rubrique non cochee")
        ok(v[1] is False, "rubrique recochee alors que le club l'avait decochee")
        ok(v[3] is False, "espaces seuls : rubrique cochee a tort")
        ok(v[4] == [arb["individuel"]], "ligne equipes imprimee sans epreuve par equipes")
        ok(v[5] == [arb["individuel"], arb["equipes"]], "ligne equipes absente avec equipes")


# --- 6. Logo de la ligue, present d'office -------------------------------
ll = G.logo_ligue()
ok(ll and ll.startswith("data:image/"), "logo LREGE introuvable : %r" % (ll or "")[:40])
ok(os.path.isfile(G.LOGO_LIGUE_FICHIER), "static/logo_lrege.png absent")

nue = json.loads(json.dumps(fichier_club))
nue["logos"] = {"club": None, "partenaires": []}
html_nu = G.en_html(nue)
ok(ll in html_nu, "le logo de la ligue doit figurer meme sans logo de club")
ok('class="ligue"' in html_nu, "le logo de la ligue n'a pas sa classe dediee")
ok(G.en_pdf(nue)[:4] == b"%PDF", "PDF sans logo de club mais avec logo de ligue")

deux = json.loads(json.dumps(fichier_club))
deux["logos"] = {"club": LOGO_CLUB, "partenaires": []}
ok(ll in G.en_html(deux) and LOGO_CLUB in G.en_html(deux),
   "les deux logos d'en-tete doivent coexister")

# le logo de la ligue n'est pas pilote par les mentions : il est d'office
sans_mentions = json.loads(json.dumps(nue))
sans_mentions["mentions"] = dict((cle, False) for cle, _ in R.MENTIONS)
ok(ll in G.en_html(sans_mentions), "le logo de la ligue disparait quand tout est decoche")

# fichier manquant : pas de logo, pas d'erreur
vrai = G.LOGO_LIGUE_FICHIER
try:
    G.LOGO_LIGUE_FICHIER = os.path.join(ICI, "_inexistant.png")
    del G._logo_ligue_cache[:]
    ok(G.logo_ligue() is None, "un fichier absent devrait donner None")
    ok(G.en_pdf(nue)[:4] == b"%PDF", "un logo de ligue absent casse le PDF")
finally:
    G.LOGO_LIGUE_FICHIER = vrai
    del G._logo_ligue_cache[:]

# --- remarques d'Illkirch : en-tete, engagements, bareme, Vetérans --------
ok(C["categories_lib"].get("Veterans") == "Vétérans" and "Veterans" in C["categories"],
   "libelle Vétérans / cle Veterans")
ok(C["tarifs_hors_delai"].get("M13") == {"individuel": 30, "equipes": 90},
   "hors delai M13 non prerempli : %r" % C["tarifs_hors_delai"].get("M13"))
ok([t["cle"] for t in C["types"]] == ["ER1", "ER2", "ER3", "ER1-H2036", "Championnat-Grand-Est"],
   "types proposes au club : %r" % [t["cle"] for t in C["types"]])
ok('value="EN"' not in HTML, "type national encore propose au club")
ok("Les engagements sont pris" not in HTML, "ancienne phrase « engagements pris par le club »")
ok(C["phrase_engagement"]["club"] == R.phrase_engagement("club"), "phrase d'engagement non injectee")
ok('id="nb_equipes_engagees"' not in HTML and 'id="equipes_meme_jour"' not in HTML,
   "champs nombre d'équipes / même jour encore présents")
ok("min-width:1060px" not in HTML, "tableau des épreuves plus large que la page")
if _node_dispo():
    fns = "\n".join(re.search(r"(function %s\(.*?\n\})\n" % f, HTML, re.S).group(1)
                    for f in ("montant", "phraseEngagement", "libCat", "formuleEquipes"))
    script = fns + "\nvar C = " + json.dumps({k: C[k] for k in ("phrase_engagement", "categories_lib",
                                                                  "formules_equipes")}) + \
        ";\nvar I={type:'I',jour:'2027-01-17'}, E1={type:'E',jour:'2027-01-17'}, E2={type:'E',jour:'2027-01-18'};" + \
        "\nconsole.log(JSON.stringify([montant(null, 30), montant(12, 30), montant(null, undefined)," + \
        "phraseEngagement('club'), phraseEngagement('ligue'), libCat('Veterans'), libCat('M15')," + \
        "formuleEquipes([I]), formuleEquipes([I,E1]), formuleEquipes([I,E2])]));\n"
    f = os.path.join(ICI, "_illkirch.js")
    io.open(f, "w", encoding="utf-8").write(script)
    rr = subprocess.run(["node", f], capture_output=True, text=True, encoding="utf-8", timeout=60)
    os.remove(f)
    ok(rr.returncode == 0, "node (illkirch) : %s" % rr.stderr[:300])
    if rr.returncode == 0:
        v = json.loads(rr.stdout)
        ok(v[:3] == ["30 € (barème)", "12 €", "non prévu au règlement"], "hors délai non saisi : %r" % v[:3])
        ok(v[3] == "Les engagements sont effectués par les clubs sur l'extranet FFE."
           and "Ligue Régionale" in v[4], "phrase d'engagement : %r" % v[3:5])
        ok(v[5:7] == ["Vétérans", "M15"], "libelle categorie : %r" % v[5:7])
        ok(v[7] == [], "formule equipes sans epreuve par equipes : %r" % v[7])
        ok(len(v[8]) == 4 and v[8][0].startswith("2 équipes") and
           v[8][3] == "5 équipes et plus : " + R.FORMULE_EQUIPES_5PLUS_MEME_JOUR, "equipes meme jour : %r" % v[8])
        ok(v[9][3] == "5 équipes et plus : " + R.FORMULE_EQUIPES_5PLUS_AUTRE_JOUR, "equipes autre jour : %r" % v[9])

# le formulaire club embarque le logo pour son apercu
ok(C.get("logo_ligue") == ll, "logo de la ligue non injecte dans le formulaire club")

if ko:
    for m in ko:
        print("FAIL :", m)
    sys.exit(1)
print("formulaire : %d/%d OK" % (_n[0], _n[0]))
