# -*- coding: utf-8 -*-
"""Tests de l'import assiste (PDF / DOCX).

Necessite reportlab, pdfplumber et python-docx.
Execution depuis la racine du module :  python tests/test_import.py
"""
import io, os, sys
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, RACINE)
sys.path.insert(0, ICI)
import importateur as I
import regles as R

TITRE = "ÉPREUVE RÉGIONALE N°2 M15 ÉPÉE — CERCLE D'ESCRIME DE NANCY"
LIGNES = [
    "Note d'organisation",
    "Dimanche 15 mars 2026",
    "Gymnase Jean Moulin, 12 rue des Sports, 54000 Nancy",
    "Parking gratuit devant le gymnase.",
    "Responsable : Jean Dupont — 06 12 34 56 78 — contact@club-exemple.fr",
    "HORAIRES",
    "M15 Épée Hommes : appel 10h00, scratch 10h30, début 10h45",
    "M15 Épée Dames : appel 13h00, scratch 13h30, début 13h45",
    "ENGAGEMENTS",
    "Inscriptions par les clubs sur l'extranet FFE.",
    "Droit d'engagement M15 : 10 €",
    "Clôture des engagements : 04/03/2026 à 23h59.",
    "Engagement hors délai jusqu'au 12/03/2026, règlement sur HelloAsso.",
    "En cas d'absence d'un tireur engagé, les frais restent dus.",
    "FORMULE",
    "Deux tours de poules avec décalage par club, puis tableau d'élimination directe.",
    "ARBITRAGE",
    "Chaque club engageant 4 tireurs et plus doit fournir un arbitre.",
    "DIVERS",
    "Directoire technique constitué sur place. Contrôle du matériel avant les poules.",
    "Buvette et restauration chaude sur place. Récompenses aux trois premiers.",
]


def _pdf(lignes):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph
    buf = io.BytesIO()
    d = SimpleDocTemplate(buf, pagesize=A4)
    ss = getSampleStyleSheet()
    flow = [Paragraph(TITRE, ss["Heading1"])]
    for l in lignes:
        flow.append(Paragraph(l, ss["Normal"]))
    d.build(flow)
    return buf.getvalue()


def _pdf_brut(lignes):
    """PDF sans le titre commun : sert aux cas ou l'arme du document compte."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph
    buf = io.BytesIO()
    d = SimpleDocTemplate(buf, pagesize=A4)
    ss = getSampleStyleSheet()
    d.build([Paragraph(l, ss["Normal"]) for l in lignes])
    return buf.getvalue()


def _docx_tableau():
    """Horaires dans un tableau plutot qu'en prose."""
    import docx
    doc = docx.Document()
    doc.add_heading(TITRE, 1)
    for l in LIGNES[:5]:
        doc.add_paragraph(l)
    doc.add_paragraph("HORAIRES")
    t = doc.add_table(rows=1, cols=4)
    h = t.rows[0].cells
    h[0].text, h[1].text, h[2].text, h[3].text = "Épreuve", "Appel", "Scratch", "Début"
    for lib, a, s, b in [("M15 Épée Hommes", "10h00", "10h30", "10h45"),
                         ("M15 Épée Dames", "13h00", "13h30", "13h45")]:
        r = t.add_row().cells
        r[0].text, r[1].text, r[2].text, r[3].text = lib, a, s, b
    for l in LIGNES[8:]:
        doc.add_paragraph(l)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _valeurs(res):
    return dict((d["champ"], d["valeur"]) for d in res["detections"])


ko = []
_n = [0]


def ok(cond, msg):
    _n[0] += 1
    if not cond:
        ko.append(msg)


# --- 1. PDF en prose ------------------------------------------------------
res = I.detecter(I.extraire("note.pdf", _pdf(LIGNES)))
v = _valeurs(res)
ok(v.get("date_debut") == "2026-03-15", "PDF date_debut : %r" % v.get("date_debut"))
ok(v.get("cloture_annoncee") == "2026-03-04", "PDF cloture : %r" % v.get("cloture_annoncee"))
ok(v.get("hors_delai_annonce") == "2026-03-12", "PDF hors delai : %r" % v.get("hors_delai_annonce"))
ok(v.get("lieu.cp") == "54000" and v.get("lieu.ville") == "Nancy", "PDF lieu : %r" % v)
ok(v.get("organisateur.email") == "contact@club-exemple.fr", "PDF mail : %r" % v.get("organisateur.email"))
ok(v.get("organisateur.tel", "").replace(" ", "") == "0612345678", "PDF tel : %r" % v.get("organisateur.tel"))
ok(v.get("niveau_engagement") == "club", "PDF niveau : %r" % v.get("niveau_engagement"))
ok("match_3e_place_individuel" not in v, "PDF : 3e place detectee a tort")
ok(len(res["epreuves"]) == 2, "PDF : %d epreuves" % len(res["epreuves"]))
e0 = res["epreuves"][0]
ok((e0["categorie"], e0["arme"], e0["genre"], e0["type"]) == ("M15", "E", "H", "I"),
   "PDF epreuve 0 : %r" % e0)
ok((e0["appel"], e0["scratch"], e0["debut"]) == ("10:00", "10:30", "10:45"),
   "PDF horaires : %r" % e0)
ok(e0["tarif"] == 10, "PDF tarif rattache : %r" % e0["tarif"])
ok(res["epreuves"][1]["genre"] == "D", "PDF epreuve 1 genre : %r" % res["epreuves"][1])

# --- 2. DOCX avec tableau -------------------------------------------------
res2 = I.detecter(I.extraire("note.docx", _docx_tableau()))
v2 = _valeurs(res2)
ok(len(res2["epreuves"]) == 2, "DOCX : %d epreuves" % len(res2["epreuves"]))
ok(res2["epreuves"][0]["appel"] == "10:00", "DOCX horaires tableau : %r" % res2["epreuves"][0])
ok(v2.get("date_debut") == "2026-03-15", "DOCX date_debut : %r" % v2.get("date_debut"))
ok(v2.get("cloture_annoncee") == "2026-03-04", "DOCX cloture : %r" % v2.get("cloture_annoncee"))

# --- 3. Aucun tarif dans le document : rien ne doit etre devine -----------
sans_euro = [l for l in LIGNES if "€" not in l]
res3 = I.detecter(I.extraire("x.pdf", _pdf(sans_euro)))
ok(all(e["tarif"] is None for e in res3["epreuves"]),
   "tarif invente : %r" % [e["tarif"] for e in res3["epreuves"]])
ok(res3["mentions"]["tarifs"] is False, "mention tarifs cochee a tort")
n = {"type_epreuve": "ER2", "niveau_engagement": "club", "date_debut": "2026-03-15",
     "date_fin": "2026-03-15", "cloture_annoncee": "2026-03-04",
     "hors_delai_annonce": "2026-03-12", "epreuves": res3["epreuves"],
     "mentions": res3["mentions"]}
codes = set(a["code"] for a in R.controler(n) if a["niveau"] == R.BLOQUANT)
ok("C12" in codes, "une note sans tarif doit bloquer en C12 : %r" % sorted(codes))

# --- 4. Ligne d'horaire incomplete : signalee, pas completee --------------
res4 = I.detecter(I.extraire("y.pdf", _pdf([
    "Dimanche 15 mars 2026",
    "M15 Épée Hommes : appel 10h00, scratch 10h30"])))
ok(res4["epreuves"] == [], "epreuve retenue avec 2 horaires seulement")
ok(len(res4["non_exploite"]) == 1, "ligne incomplete non signalee : %r" % res4["non_exploite"])

# --- 4bis. Mise en page reelle : arme dans le titre, "H / F", en-tetes de jour,
#           horaires en majuscule, tarif en fin de ligne --------------------
REEL = [
    "ÉPREUVE GRAND EST FLEURET « HORIZON 2036 » Hommes / Dames M15",
    "Samedi 26 septembre 2026",
    "Catégories\tAppel\tScratch\tAssaut\tTarif",
    "M15 H / F Ligue Grand-EST\t11h00\t11h30\t11H45\t\t15€",
    "Dimanche 27 septembre 2026",
    "M17 H / F open\t9h00\t9h30\t9h45\t\t20€",
    "Clôture des engagements : 16/09/2026 à 23h59.",
]
res5 = I.detecter(I.extraire("reel.pdf", _pdf_brut(REEL)))
ep = res5["epreuves"]
ok(len(ep) == 4, "mise en page reelle : %d epreuves au lieu de 4" % len(ep))
ok(all(e["arme"] == "F" for e in ep), "arme du titre non propagee : %r" % [e["arme"] for e in ep])
ok(all(e.get("arme_deduite") for e in ep), "arme deduite non signalee")
ok(sorted(set(e["genre"] for e in ep)) == ["D", "H"], "« H / F » non eclate en deux epreuves")
m15 = [e for e in ep if e["categorie"] == "M15"]
ok(len(m15) == 2, "M15 : %d epreuves" % len(m15))
ok(m15[0]["appel"] == "11:00", "« M15 H » lu comme une heure : appel %r" % m15[0]["appel"])
ok(m15[0]["debut"] == "11:45", "horaire en majuscule (11H45) non lu : %r" % m15[0]["debut"])
ok(m15[0]["tarif"] == 15, "tarif de fin de ligne non rattache : %r" % m15[0]["tarif"])
ok(m15[0]["jour"] == "2026-09-26", "en-tete de journee non applique : %r" % m15[0]["jour"])
m17 = [e for e in ep if e["categorie"] == "M17"]
ok(m17 and m17[0]["jour"] == "2026-09-27", "2e journee non appliquee : %r" % (m17 and m17[0]["jour"]))
ok(m17 and m17[0]["tarif"] == 20, "tarif M17 : %r" % (m17 and m17[0]["tarif"]))

# deux armes citees : aucune deduction
res6 = I.detecter(I.extraire("deux.pdf", _pdf_brut([
    "ÉPREUVE RÉGIONALE FLEURET ET ÉPÉE M15",
    "Samedi 26 septembre 2026",
    "M15 H / F\t11h00\t11h30\t11h45"])))
ok(res6["epreuves"] == [], "arme deduite alors que deux armes sont citees")
ok(len(res6["non_exploite"]) == 1, "ligne sans arme non signalee : %r" % res6["non_exploite"])

# --- 4ter. Formulations reelles des dates d'engagement --------------------
res7 = I.detecter(I.extraire("dates.pdf", _pdf_brut([
    "Samedi 26 septembre 2026",
    "Engagement jusqu'au lundi 21 septembre 2026 23h59 sur le site FFE",
    "L'extranet reste ouvert jusqu'au 21 septembre 2026",
    "Engagements hors delais jusqu'au 24 septembre 2026 avec tarif x 3"])))
v7 = _valeurs(res7)
ok(v7.get("cloture_annoncee") == "2026-09-21",
   "« Engagement jusqu'au ... » non lu comme date annoncee : %r" % v7.get("cloture_annoncee"))
ok(v7.get("extranet_annonce") == "2026-09-21", "extranet non detecte : %r" % v7.get("extranet_annonce"))
ok(v7.get("hors_delai_annonce") == "2026-09-24", "hors delai : %r" % v7.get("hors_delai_annonce"))
ok(v7.get("date_debut") == "2026-09-26",
   "les dates d'engagement polluent la date de competition : %r" % v7.get("date_debut"))
n7 = {"type_epreuve": "ER1", "niveau_engagement": "club", "date_debut": "2026-09-26",
      "date_fin": "2026-09-26", "cloture_annoncee": v7.get("cloture_annoncee"),
      "extranet_annonce": v7.get("extranet_annonce"),
      "hors_delai_annonce": v7.get("hors_delai_annonce"), "epreuves": [], "mentions": {}}
c7 = set(a["code"] for a in R.controler(n7))
ok("C30" in c7 and "C04" not in c7, "date du lundi mal qualifiee : %r" % sorted(c7))

# --- 4quater. Dates ecrites sans l'annee (cas le plus frequent) -----------
res8 = I.detecter(I.extraire("an.pdf", _pdf_brut([
    "Samedi 26 septembre 2026 - Dimanche 27 septembre 2026",
    "Engagement jusqu'au lundi 21 septembre 23h59 sur le site FFE",
    "Engagements hors delais jusqu'au jeudi 24 avec tarif x 3"])))
v8 = _valeurs(res8)
ok(v8.get("cloture_annoncee") == "2026-09-21",
   "annee non completee depuis le document : %r" % v8.get("cloture_annoncee"))
ok("hors_delai_annonce" not in v8,
   "« jeudi 24 » complete au juge : %r" % v8.get("hors_delai_annonce"))
ok(I.annee_du_document(["Samedi 26 septembre 2026", "le 12/03/2025"]) is None,
   "deux annees dans le document : aucune completion ne doit avoir lieu")

# --- 5. Formats refuses ---------------------------------------------------
for nom in ("note.doc", "note.odt"):
    try:
        I.extraire(nom, b"xx")
        ko.append("format %s accepte a tort" % nom)
    except I.ImportError_ as e:
        ok(len(str(e)) > 20, "message d'erreur trop court pour %s" % nom)

# --- 5bis. Note reelle d'ER2 epee (mise en page d'un club, decembre 2026) --
# Fixture TEXTE (pas le PDF du club) reprenant la mise en page qui a fait
# echouer l'import : cloture coupee en fin de ligne, « Homme / Dame » au
# singulier, programme relu dans un tableau, tarif commun a trois categories.
CHALONS = [
    "Cercle d’Escrime d’Exempleville · Épreuve régionale Grand Est 2027",
    "ÉPREUVE RÉGIONALE GRAND EST",
    "ÉPÉE · M15 À SENIOR · DAME & HOMME",
    "9 ET 10 JANVIER 2027",
    "PROGRAMME DE LA COMPÉTITION",
    "SAMEDI 9 JANVIER 2027",
    "Catégorie Épreuve Appel Scratch Début",
    "M15 Homme / Dame 10h 00 10h 30 11h 00",
    "M20 Homme / Dame 12h 30 13h00 13h30",
    "DIMANCHE 10 JANVIER 2027",
    "Catégorie Épreuve Appel Scratch Début",
    "M17 Homme / Dame 8h 45 9h 00 9h 30",
    "Seniors Homme / Dame 10h 00 10h 30 11h 00",
    "LIEU",
    "Salle d’Armes du Cercle d’Escrime d’Exempleville",
    "Complexe sportif, 19 avenue du Stade, 51000 Châlons-en-Champagne",
    "Les engagements aux épreuves individuelles et par équipes sont effectués par les clubs sur l’extranet, au plus",
    "tard le mercredi 30 décembre 2026 à 23 h 59.",
    "L'extranet reste ouvert jusqu'au Lundi 4 janvier 2027 à 23h59 pour les retardataires.",
    "Droits d’engagement :",
    "M15 : 10 € en individuel",
    "M17, M20 et Seniors : 15 €",
    "CONTACT",
    "Jean DUPONT · 06 00 00 00 01 · contact@club-exemple.fr",
    "Cercle d’Escrime d’Exempleville · Épreuve régionale Grand Est 2027",
]
ex_ch = {"source": "pdf", "texte": "\n".join(CHALONS), "lignes": list(CHALONS),
         # pdfplumber relit le programme du samedi comme un tableau, APRES le texte
         "tableaux": [[["Catégorie", "Épreuve", "Appel", "Scratch", "Début"],
                       ["M15", "Homme / Dame", "10h 00", "10h 30", "11h 00"],
                       ["M20", "Homme / Dame", "12h 30", "13h00", "13h30"]]]}
res_ch = I.detecter(ex_ch)
v_ch = _valeurs(res_ch)
ep_ch = res_ch["epreuves"]
# (1) cloture coupee sur deux lignes + « au plus tard »
ok(v_ch.get("cloture_annoncee") == "2026-12-30",
   "Chalons : cloture sur deux lignes non lue : %r" % v_ch.get("cloture_annoncee"))
ok(v_ch.get("date_debut") == "2027-01-09",
   "Chalons : la date de cloture est prise pour la date de debut : %r" % v_ch.get("date_debut"))
ok(v_ch.get("extranet_annonce") == "2027-01-04", "Chalons : extranet %r" % v_ch.get("extranet_annonce"))
# (2) « Homme / Dame » au singulier -> H et D
ok(sorted((e["categorie"], e["genre"]) for e in ep_ch) ==
   sorted((c, g) for c in ("M15", "M20", "M17", "Seniors") for g in "HD"),
   "Chalons : epreuves H/D : %r" % [(e["categorie"], e["genre"], e["jour"]) for e in ep_ch])
# (3) pas de doublon tableau / texte, chaque epreuve a son vrai jour
jours = {(e["categorie"], e["genre"]): e["jour"] for e in ep_ch}
ok(len(ep_ch) == 8 and jours[("M15", "H")] == "2027-01-09"
   and jours[("M20", "D")] == "2027-01-09" and jours[("M17", "H")] == "2027-01-10",
   "Chalons : doublons ou jours faux : %r" % [(e["categorie"], e["genre"], e["jour"]) for e in ep_ch])
# (4) un tarif pour plusieurs categories
tar = {e["categorie"]: e["tarif"] for e in ep_ch}
ok(tar == {"M15": 10, "M17": 15, "M20": 15, "Seniors": 15},
   "Chalons : tarif multi-categories : %r" % tar)

# (5) niveau d'engagement en formulation longue (« ...sont effectues par les
#     clubs sur l'extranet ») -> club ; cas negatif : un verbe de paiement
#     (« regles par les clubs ») ne vaut pas niveau d'engagement.
ok(v_ch.get("niveau_engagement") == "club",
   "Chalons : « effectues par les clubs » non lu : %r" % v_ch.get("niveau_engagement"))
neg = I.detecter({"source": "pdf", "texte": "Les engagements seront réglés par les clubs au pointage.",
                  "lignes": ["Les engagements seront réglés par les clubs au pointage."],
                  "tableaux": []})
ok("niveau_engagement" not in _valeurs(neg), "paiement lu comme niveau d'engagement")
# (6) salle / adresse / club / responsable : proposes A VERIFIER (decoches)
dch = {d["champ"]: d for d in res_ch["detections"]}
ok(dch.get("lieu.salle", {}).get("valeur") == "Salle d’Armes du Cercle d’Escrime d’Exempleville",
   "Chalons : salle %r" % dch.get("lieu.salle"))
ok(dch.get("lieu.adresse", {}).get("valeur") == "Complexe sportif, 19 avenue du Stade",
   "Chalons : adresse %r" % dch.get("lieu.adresse"))
ok(dch.get("organisateur.club", {}).get("valeur") == "Cercle d’Escrime d’Exempleville",
   "Chalons : club %r" % dch.get("organisateur.club"))
ok(dch.get("organisateur.contact", {}).get("valeur") == "Jean DUPONT",
   "Chalons : responsable %r" % dch.get("organisateur.contact"))
ok(all(dch.get(c, {}).get("a_verifier") for c in ("lieu.salle", "lieu.adresse", "organisateur.club",
                                      "organisateur.contact")),
   "salle/adresse/club/responsable non marques a verifier")
ok(not dch.get("date_debut", {}).get("a_verifier", True), "une date lue sans ambiguite est marquee a verifier")
# cas negatifs : pas de nom devant le telephone, pas d'en-tete de club, pas de salle
neg2 = I.detecter({"source": "pdf", "texte": "", "tableaux": [], "lignes": [
    "Renseignements au 06 00 00 00 02",
    "Les arbitres du club d'escrime local seront présents.",
    "Accueil à partir de 9h."]})
v2n = _valeurs(neg2)
ok(not any(k in v2n for k in ("organisateur.contact", "organisateur.club", "lieu.salle")),
   "detection inventee sur texte neutre : %r" % v2n)

# --- 5ter. Formulations reelles 2026-2027 (extraits anonymises) ------------
def _det_l(lignes):
    return _valeurs(I.detecter({"source": "pdf", "texte": "\n".join(lignes),
                                "tableaux": [], "lignes": list(lignes)}))

# cloture coupee en fin de ligne + extranet « reste ouvert » + courriel CRA
v = _det_l([
    "Samedi 10 et Dimanche 11 Octobre 2026",
    "Les arbitres départementaux sont autorisés avec l'accord de la Présidente de la CRA.",
    "Demande à faire à arbitrage@escrime-grandest.fr",
    "Enregistrement des inscriptions en ligne sur le serveur de la FFE jusqu’au mercredi 30",
    "septembre 2026 à 23H59.",
    "L'extranet reste ouvert jusqu'au Lundi 5 octobre 2026 à 23h59 pour les retardataires",
    "Au-delà de la clôture des engagements, il restera possible d’engager un compétiteur",
    "jusqu’au jeudi 8 octobre 2026 23h59 en payant l’engagement hors délai.",
    "Tél : 06 00 00 00 03"])
ok(v.get("date_debut") == "2026-10-10" and v.get("date_fin") == "2026-10-11",
   "dates groupees « Samedi 10 et Dimanche 11 » : %r / %r" % (v.get("date_debut"), v.get("date_fin")))
ok(v.get("cloture_annoncee") == "2026-09-30", "cloture sur deux lignes : %r" % v.get("cloture_annoncee"))
ok(v.get("extranet_annonce") == "2026-10-05", "extranet : %r" % v.get("extranet_annonce"))
ok(v.get("hors_delai_annonce") == "2026-10-08", "hors delai : %r" % v.get("hors_delai_annonce"))
ok("organisateur.email" not in v, "courriel de la CRA pris pour l'organisateur : %r" % v.get("organisateur.email"))

# « au plus tard le » + date ligne suivante, « inscription tardive jusqu'au »,
# courriel CRA avant celui du club
v = _det_l([
    "Dimanche 15 Novembre 2026 à Exempleville",
    "Les engagements pour l'épreuve régionale se feront par les clubs sur extranet au plus tard le",
    "Mercredi 4 novembre 2026 à 23h59.",
    "• Inscription tardive possible jusqu’au lundi 9 novembre 2026 à 23 h 59.",
    "Demande à faire à arbitrage@escrime-grandest.fr",
    "contact@club-exemple.fr"])
ok(v.get("date_debut") == "2026-11-15" and "date_fin" not in v,
   "date de cloture prise pour date de debut : %r" % v.get("date_debut"))
ok(v.get("cloture_annoncee") == "2026-11-04", "« au plus tard le » : %r" % v.get("cloture_annoncee"))
ok(v.get("extranet_annonce") == "2026-11-09", "« inscription tardive » : %r" % v.get("extranet_annonce"))
ok(v.get("organisateur.email") == "contact@club-exemple.fr", "courriel club : %r" % v.get("organisateur.email"))

# « avant lemercredi » (mots colles), « 22novembre », « extranet » lieu
# d'inscription (pas une date de retardataires), liste des arbitres communiquee
v = _det_l([
    "Samedi 21 et Dimanche 22novembre 2026",
    "La liste des arbitres retenus sera communiquée le jeudi 19 novembre 2026.",
    "Inscriptions : Elles doivent être enregistrées en ligne sur le serveur de la FFE avant lemercredi 11 novembre 2026 à",
    "23H59. L’extranet restera ouvert jusqu’au lundi 16 novembre à 23h59 pour les éventuels retardataires."])
ok(v.get("date_debut") == "2026-11-21" and v.get("date_fin") == "2026-11-22",
   "dates colle/groupees : %r / %r" % (v.get("date_debut"), v.get("date_fin")))
ok(v.get("cloture_annoncee") == "2026-11-11", "« avant lemercredi » : %r" % v.get("cloture_annoncee"))
ok(v.get("extranet_annonce") == "2026-11-16", "extranet sans annee : %r" % v.get("extranet_annonce"))
v = _det_l([
    "14 Novembre 2026 à Exempleville",
    "Les engagements pour le challenge se feront par les clubs sur",
    "extranet au plus tard le Lundi 9 Novembre 2026 à 23h59."])
ok(v.get("cloture_annoncee") == "2026-11-09", "cloture « sur / extranet au plus tard » : %r" % v.get("cloture_annoncee"))
ok("extranet_annonce" not in v, "« extranet » lieu d'inscription lu comme retardataires : %r" % v.get("extranet_annonce"))

# « Date limite » + en-tetes de journee sans annee (5-6 decembre 2026)
ex = {"source": "pdf", "tableaux": [], "lignes": [
    "5-6 décembre 2026 à Exempleville",
    "Samedi 5 décembre - Sabre",
    "Seniors Sabre Dames 13h00 13h15 13h30",
    "Dimanche 6 décembre – Épée",
    "M15 Épée Hommes 8h30 8h45 9h00",
    " Date limite : Lundi 30 novembre 2026"]}
ex["texte"] = "\n".join(ex["lignes"])
r = I.detecter(ex); v = _valeurs(r)
ok(v.get("date_debut") == "2026-12-05" and v.get("date_fin") == "2026-12-06",
   "« 5-6 decembre » : %r / %r" % (v.get("date_debut"), v.get("date_fin")))
ok(v.get("cloture_annoncee") == "2026-11-30", "« Date limite » : %r" % v.get("cloture_annoncee"))
ok(sorted(e["jour"] for e in r["epreuves"]) == ["2026-12-05", "2026-12-06"],
   "en-tete de journee sans annee : %r" % [e["jour"] for e in r["epreuves"]])
# pas de cloture sur une phrase de paiement ou de retard
v = _det_l(["Samedi 7 novembre 2026",
            "Les engagements seront à régler au plus tard le mercredi 28 octobre 2026."])
ok("cloture_annoncee" not in v, "phrase de paiement lue comme cloture : %r" % v.get("cloture_annoncee"))

# Niveau d'engagement : « se feront par les clubs » ; deduction depuis
# « enregistrees en ligne sur le serveur de la FFE » (a verifier) ; jamais
# sur une phrase de paiement
def _dets(lignes):
    return {d["champ"]: d for d in I.detecter({"source": "pdf", "texte": "\n".join(lignes),
                                               "tableaux": [], "lignes": list(lignes)})["detections"]}
d = _dets(["Les engagements pour l'épreuve régionale se feront par les clubs sur extranet au plus tard le",
           "Mercredi 4 novembre 2026 à 23h59."])
ok(d.get("niveau_engagement", {}).get("valeur") == "club"
   and not d["niveau_engagement"]["a_verifier"], "« se feront par les clubs » : %r" % d.get("niveau_engagement"))
d = _dets(["Inscriptions : Elles doivent être enregistrées en ligne sur le serveur de la FFE avant le",
           "mercredi 11 novembre 2026 à 23H59."])
ok(d.get("niveau_engagement", {}).get("valeur") == "club" and d["niveau_engagement"]["a_verifier"],
   "serveur FFE -> club a verifier : %r" % d.get("niveau_engagement"))
d = _dets(["Enregistrement des inscriptions en ligne sur le serveur de la FFE jusqu’au mercredi 30"])
ok(d.get("niveau_engagement", {}).get("valeur") == "club",
   "« Enregistrement des inscriptions en ligne » : %r" % d.get("niveau_engagement"))
d = _dets(["Les engagements seront réglés par les clubs au pointage.",
           "Résultats en ligne sur le site de la FFE."])
ok("niveau_engagement" not in d, "paiement / resultats lus comme niveau : %r" % d.get("niveau_engagement"))

# Club organisateur : « Organisé par le Cercle des Armes de X », « Organisateur : »
d = _dets(["15 Novembre à Exempleville", "Organisé par le Cercle des Armes d'Exempleville",
           "Le lieu de compétition :"])
ok(d.get("organisateur.club", {}).get("valeur") == "Cercle des Armes d'Exempleville",
   "« Organisé par le Cercle des Armes » : %r" % d.get("organisateur.club"))
d = _dets(["1. Organisateur : Société d’Escrime d’Exempleville", "Mail : contact@club-exemple.fr"])
ok(d.get("organisateur.club", {}).get("valeur") == "Société d’Escrime d’Exempleville",
   "« Organisateur : » : %r" % d.get("organisateur.club"))
d = _dets(["Organisé par la Ligue Régionale d'Escrime du Grand Est",
           "Organisation : Jean DUPONT", "Organise"])
ok("organisateur.club" not in d, "ligue / personne prise pour le club : %r" % d.get("organisateur.club"))

# Quotas d'arbitrage annonces (lus, jamais deduits)
def _q(lignes):
    return I.detecter_quotas(list(lignes))
q = _q(["Arbitrage : Quota d’arbitres à présenter pour les clubs :",
        "Les clubs devront mettre à disposition de l’organisateur pour la durée",
        "entière de la compétition :",
        "1 arbitre à partir de 4 tireurs engagés hommes et dames confondus.",
        "2 arbitres à partir de 8 tireurs engagés hommes et dames confondus"])
ok(q and q["individuel"] == [[1, 4], [2, 8]], "« a partir de » : %r" % q)
ok(q and q["base"] == "competition", "« duree entiere » : %r" % (q and q["base"]))
q = _q(["ARBITRAGE", "Tout club engageant des tireurs au cours d’une même journée doit présenter",
        " De 4 à 8 tireurs engagés : 1 arbitre", " À partir de 9 tireurs engagés : 2 arbitres"])
ok(q and q["individuel"] == [[1, 4], [2, 9]] and q["base"] == "journee", "tranches : %r" % q)
q = _q(["Les clubs qui engagent entre 4 et 8 tireurs sur la journée doivent fournir un arbitre.",
        "Les clubs qui engagent 9 tireurs et plus sur la journée doivent fournir deux arbitres."])
ok(q and q["individuel"] == [[1, 4], [2, 9]], "« entre 4 et 8 … un arbitre » : %r" % q)
q = _q(["Arbitrage : quota selon les inscrits", "1 à 3 tireurs : pas d’obligation d’arbitre",
        "4 à 8 tireurs : 1 arbitre", "9 tireurs et plus : 2 arbitres"])
ok(q and q["individuel"] == [[1, 4], [2, 9]], "« pas d'obligation » lu comme quota : %r" % q)
q = _q(["Arbitrage vétérans fleuret et sabre : 3 à 8 tireurs → 1 arbitre"])
ok(q and q["individuel"] == [[1, 3]], "« veterans 3 a 8 » : %r" % q)
q = _q(["4 tireurs engagés dans une arme = 1 arbitre", "Arbitres : voir la CRA",
        "1 ou 2 équipes → 1 arbitre ; 3 ou 4 équipes → 2 arbitres"])
ok(q and q["equipes"] == [[1, 1], [2, 3]], "quotas equipes : %r" % q)
ok(_q(["Les arbitres seront indemnisés selon leur diplôme.",
       "Arbitre régional au minimum, pas d'arbitre-tireur."]) is None,
   "quotas inventes sur un texte sans bareme")
d = _dets(["Arbitrage", "De 4 à 8 tireurs engagés : 1 arbitre"])
ok(d.get("arbitrage_annonce", {}).get("affichage", "").startswith("1 arbitre dès 4 tireurs"),
   "detection quotas : %r" % d.get("arbitrage_annonce"))

# --- 5quater. Relecture d'une note produite par le formulaire club --------
_L = ["Épreuve Régionale n°2 Sabre", "Date : dimanche 17 janvier 2027",
      "Adresse : 12 rue des Escrimeurs 67400 Illkirch-Graffenstaden",
      "Club organisateur : Cercle d'Escrime d'Illkirch-Graffenstaden",
      "Programme et horaires", "Épreuve Appel Scratch Début",
      "M15 Sabre Hommes — individuel 09:00 09:30 09:45",
      "M13 Sabre Dames — individuel 09:00 09:30 09:45",
      "Épreuve Droit d'engagement Hors délai (×3)",
      "M15 Sabre Hommes — individuel 10 € 30 €",
      "M13 Sabre Dames — individuel 10 € —",
      "4 à 8 tireurs engagés (vétérans compris) → 1 arbitre ; 9 et plus → 2 arbitres",
      "6. Cadre technique et sécurité", "Directoire technique : désigné par la Ligue."]
_r = I.detecter({"source": "pdf", "texte": "\n".join(_L), "tableaux": [], "lignes": _L})
_d = {x["champ"]: x for x in _r["detections"]}
_e = {(e["categorie"], e["genre"]): e for e in _r["epreuves"]}
ok(_e[("M15", "H")]["tarif"] == 10 and _e[("M15", "H")]["tarif_hors_delai"] == 30,
   "ligne « 10 € 30 € » : %r" % _e.get(("M15", "H")))
ok(_e[("M13", "D")]["tarif"] == 10 and _e[("M13", "D")]["tarif_hors_delai"] is None,  # « — » non lu
   "ligne M13 « 10 € — » : %r" % _e.get(("M13", "D")))
ok(not _r["montants_orphelins"], "montants orphelins : %r" % _r["montants_orphelins"])
ok(_d["lieu.adresse"]["valeur"] == "12 rue des Escrimeurs", "adresse : %r" % _d["lieu.adresse"]["valeur"])
ok(_d["organisateur.club"]["valeur"] == "Cercle d'Escrime d'Illkirch-Graffenstaden",
   "club : %r" % _d["organisateur.club"]["valeur"])
ok(_r["mentions"]["securite"] is False, "titre « Cadre technique et sécurité » lu comme mention")
ok(_d["arbitrage_annonce"]["valeur"]["individuel"] == [[1, 4], [2, 9]],
   "tranche « 9 et plus → 2 » : %r" % _d["arbitrage_annonce"]["valeur"])

# --- 6. Route /api/importer ----------------------------------------------
import app as A
A.DATA_FILE = os.path.join(ICI, "notes_import_test.json")
c = A.app.test_client()
r = c.post("/api/importer", data={"fichier": (io.BytesIO(_pdf(LIGNES)), "note.pdf")},
           content_type="multipart/form-data")
ok(r.status_code == 200, "POST /api/importer : %s" % r.status_code)
j = r.get_json()
ok(len(j["epreuves"]) == 2 and j["source"] == "pdf", "route import : %r" % j.get("source"))
ok("Gymnase Jean Moulin" in j["texte"], "texte source absent de la reponse")
r = c.post("/api/importer", data={"fichier": (io.BytesIO(b"xx"), "note.doc")},
           content_type="multipart/form-data")
ok(r.status_code == 400 and "docx" in r.get_json()["erreur"], "refus .doc : %r" % r.get_json())
ok(c.post("/api/importer", data={}, content_type="multipart/form-data").status_code == 400,
   "import sans fichier")
if os.path.exists(A.DATA_FILE):
    os.remove(A.DATA_FILE)

if ko:
    for m in ko:
        print("FAIL :", m)
    sys.exit(1)
print("import : %d/%d OK" % (_n[0], _n[0]))
