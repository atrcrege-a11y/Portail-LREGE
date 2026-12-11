# -*- coding: utf-8 -*-
"""Smoke test bout-en-bout : routes Flask + generation PDF.

Necessite flask et reportlab.  Execution depuis la racine du module :
    python tests/test_app.py
"""
import json, os, sys
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, RACINE)
sys.path.insert(0, ICI)
import app as A
import regles as R
from test_regles import note_conforme

A.DATA_FILE = os.path.join(ICI, "notes_test.json")
PDF_TEST = os.path.join(ICI, "note_test.pdf")
if os.path.exists(A.DATA_FILE):
    os.remove(A.DATA_FILE)
c = A.app.test_client()
ko = []
_n = [0]


def ok(cond, msg):
    _n[0] += 1
    if not cond:
        ko.append(msg)


# 1. page d'accueil
r = c.get("/")
ok(r.status_code == 200 and b"NotesOrga" in r.data, "GET / KO (%s)" % r.status_code)

# 2. referentiel
r = c.get("/api/referentiel")
ref = r.get_json()
ok(r.status_code == 200, "referentiel KO")
ok(len(ref["types"]) == 23, "referentiel : %d types" % len(ref["types"]))
ok([t["cle"] for t in ref["types"] if t["propose"]] == ["ER1", "ER2", "ER3", "ER1-H2036", "Championnat-Grand-Est"],
   "types proposes : %r" % [t["cle"] for t in ref["types"] if t["propose"]])
ok("typeHorsListe(NOTE.type_epreuve)" in c.get("/").get_data(as_text=True),
   "une note d'un type hors liste perdrait son type a l'affichage")
ok(ref["tarifs"]["M15"]["individuel"] == 10, "referentiel tarif M15")

# 3. dates reglementaires
d = c.get("/api/dates?date_debut=2026-03-14").get_json()
ok(d["cloture"] == "2026-03-04" and d["hors_delai"] == "2026-03-12", "api/dates KO %r" % d)
ok(c.get("/api/dates?date_debut=zzz").status_code == 400, "api/dates date invalide")

# 4. note conforme
n = note_conforme()
n["lieu"] = {"salle": "Gymnase Jean Moulin", "adresse": "12 rue des Sports",
             "cp": "54000", "ville": "Nancy", "acces": "Parking gratuit"}
n["organisateur"] = {"club": "Cercle d'Escrime de Nancy", "contact": "Jean Dupont",
                     "tel": "06 00 00 00 00", "email": "contact@cen.fr"}
n["restauration"] = "Buvette et restauration chaude sur place."
n["afficher_bareme_arbitres"] = True
n["modalites_paiement"] = "Virement au club organisateur."

s = c.post("/api/controler", json=n).get_json()["synthese"]
ok(s["bloquants"] == 0 and s["conforme"], "controle note conforme : %r" % s)

# 5. note non conforme
bad = json.loads(json.dumps(n))
bad["epreuves"][0]["tarif"] = 12
bad["cloture_annoncee"] = "2026-03-01"
bad["match_3e_place_individuel"] = True
s2 = c.post("/api/controler", json=bad).get_json()
codes = set(a["code"] for a in s2["anomalies"])
ok(set(["C13", "C04", "C23"]) <= codes, "controle note non conforme : %r" % sorted(codes))
ok(s2["synthese"]["bloquants"] >= 3, "bloquants non conforme : %r" % s2["synthese"])

# 6. CRUD
r = c.post("/api/notes", json=n)
ok(r.status_code == 201, "POST /api/notes %s" % r.status_code)
nid = r.get_json()["id"]
ok(len(c.get("/api/notes").get_json()) == 1, "liste apres creation")
r = c.put("/api/notes/" + nid, json={"intitule": "Modifie"})
ok(r.get_json()["intitule"] == "Modifie", "PUT intitule")
ok(r.get_json()["epreuves"][0]["tarif"] == 10, "PUT : fusion a preserve les epreuves")
ok(c.get("/api/notes/inconnu").status_code == 404, "404 note inconnue")

# 7. apercu HTML
r = c.get("/api/apercu/" + nid)
ok(r.status_code == 200 and b"<h1>" in r.data and u"Épreuve".encode("utf-8") in r.data,
   "apercu HTML KO")
r = c.post("/api/apercu", json=n)
ok(r.status_code == 200 and b"Gymnase Jean Moulin" in r.data, "apercu POST KO")

# 8. exports
r = c.get("/api/export/md/" + nid)
ok(r.status_code == 200 and b"# " in r.data, "export md KO")
r = c.get("/api/export/pdf/" + nid)
ok(r.status_code == 200 and r.data[:4] == b"%PDF", "export pdf KO (%s)" % r.status_code)
open(PDF_TEST, "wb").write(r.data)
ok(len(r.data) > 3000, "PDF trop petit : %d octets" % len(r.data))

# 8bis. une mention decochee ne doit PAS apparaitre dans la note generee
import generateur as G
plein = G.en_html(n)
ok("Arbitrage" in plein and "Restauration" in plein, "sections absentes de la note complete")
sans = json.loads(json.dumps(n))
for cle in ("arbitrage", "restauration", "formule", "hors_delai_helloasso",
            "acces_parking", "directoire_technique"):
    sans["mentions"][cle] = False
rendu = G.en_html(sans)
ok("Obligations d'arbitrage" not in rendu and "par arme et par" not in rendu,
   "arbitrage present malgre la decoche")
ok("Restauration" not in rendu, "restauration presente malgre la decoche")
ok("HelloAsso" not in rendu, "HelloAsso present malgre la decoche")
ok("Parking gratuit" not in rendu, "acces present malgre la decoche")
ok("Directoire technique" not in rendu, "directoire present malgre la decoche")
ok("tours de poules" not in rendu, "formule presente malgre la decoche")
ok("Cl\u00f4ture des engagements" in rendu, "les delais reglementaires ont disparu a tort")
md = G.en_markdown(sans)
ok("HelloAsso" not in md and "Restauration" not in md, "markdown : mentions decochees presentes")
pdf_sans = G.en_pdf(sans)
ok(pdf_sans[:4] == b"%PDF" and len(pdf_sans) < len(G.en_pdf(n)),
   "le PDF sans mentions devrait etre plus court")

# 8ter. la note annonce le montant DECLARE, pas le bareme
ecart = json.loads(json.dumps(n))
ecart["epreuves"][0]["tarif"] = 15          # le club facture 15 EUR, le reglement dit 10
ecart["epreuves"][0]["tarif_hors_delai"] = 45
rendu_ecart = G.en_html(ecart)
ok("15 \u20ac" in rendu_ecart, "le montant annonce par le club n'apparait pas dans la note")
ok("45 \u20ac" in rendu_ecart, "le hors delai annonce n'apparait pas dans la note")
codes_ecart = set(a["code"] for a in R.controler(ecart))
ok("C13" in codes_ecart, "l'ecart de tarif doit rester signale au controle")

manquant = json.loads(json.dumps(n))
manquant["epreuves"][0]["tarif"] = None
rendu_manquant = G.en_html(manquant)
ok("bar\u00e8me r\u00e8glement" in rendu_manquant,
   "un tarif absent doit afficher le bareme en le signalant comme tel")
ok("non pr\u00e9vu au r\u00e8glement \u20ac" not in rendu_manquant,
   "formatage casse : un euro colle a « non prevu au reglement »")

# 9. suppression
ok(c.delete("/api/notes/" + nid).status_code == 200, "DELETE KO")
ok(c.get("/api/notes").get_json() == [], "liste apres suppression")

# 10. ecriture atomique : pas de .tmp residuel
ok(not os.path.exists(A.DATA_FILE + ".tmp"), "fichier .tmp residuel")

# 11. Remarques au club : ecarts puis points a verifier, sans code ni info
import remarques as RQ
mauvaise = note_conforme()
mauvaise["cloture_annoncee"] = None
mauvaise["epreuves"][0]["appel"] = "08:00"
anos = R.controler(mauvaise)
codes = set(a["code"] for a in anos)
r = c.post("/api/remarques", json=mauvaise)
ok(r.status_code == 200, "POST /api/remarques : %s" % r.status_code)
txt = r.get_json()["texte"]
ok("Écarts au règlement" in txt, "remarques : rubrique des ecarts absente")
ok(txt.index("Écarts au règlement") < txt.index("Points à vérifier")
   if "Points à vérifier" in txt else True, "remarques : ecarts pas en premier")
ok(not any(cd in txt for cd in codes), "remarques : code interne visible %r" % sorted(codes))
infos = [a["message"] for a in anos if a["niveau"] == R.INFO]
ok(not any(m in txt for m in infos), "remarques : une information est reprise")
bloq = [a["message"] for a in anos if a["niveau"] == R.BLOQUANT]
ok(bloq and all(m in txt for m in bloq), "remarques : un ecart manque")
ok("p. 9" in txt and "p. 7" in txt, "remarques : reference cloture/horaires sans page")
ok(R.SOURCE in txt, "remarques : reglement de reference non cite")
r = c.post("/api/remarques?format=pdf", json=mauvaise)
ok(r.status_code == 200 and r.data[:4] == b"%PDF", "remarques PDF : %s" % r.status_code)
ok("Aucune remarque" in RQ.en_texte(note_conforme(), anomalies=[]),
   "remarques : note sans anomalie")
ok(c.get("/api/remarques/inexistante").status_code == 404, "remarques : 404 attendu")
ok(all(RQ.reference(ref) != ref for ref in (R.REF_CLOTURE, R.REF_HORS_DELAI, R.REF_NIVEAU,
       R.REF_MONTANTS, R.REF_MONTANTS_HD, R.REF_HORAIRES, R.REF_FORMULES)),
   "remarques : reference sans section du reglement")

# 12. Quotas d'arbitrage : un .json du formulaire club ne declenche pas C32/C33 ;
#     un quota faux lu par l'import arrive dans les remarques avec la page 6
n_form = note_conforme()
n_form.pop("arbitrage_annonce", None)
ok(not [a for a in R.controler(n_form) if a["code"] in ("C32", "C33")],
   "C32/C33 sur une note sans quotas lus")
n_q = dict(note_conforme(), arbitrage_annonce={"individuel": [[1, 4], [2, 8]],
                                               "equipes": [], "base": None})
tq = c.post("/api/remarques", json=n_q).get_json()["texte"]
ok("2 arbitres à partir de 8 tireurs" in tq and "I.B.4" in tq and "p. 6" in tq,
   "remarques : quota faux ou reference arbitrage absents")

for f in (A.DATA_FILE, PDF_TEST):
    if os.path.exists(f):
        os.remove(f)

if ko:
    for m in ko:
        print("FAIL :", m)
    sys.exit(1)
print("smoke : %d/%d OK" % (_n[0], _n[0]))
