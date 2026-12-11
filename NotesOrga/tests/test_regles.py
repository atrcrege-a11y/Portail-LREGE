# -*- coding: utf-8 -*-
"""Tests de regression du moteur de controle (regles.py).

Executable sans pytest :  python3 tests/test_regles.py
"""
import os, sys, datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import regles as R


def codes(anos):
    return sorted({a["code"] for a in anos})


# --- dates de cloture -----------------------------------------------------
def test_cloture_samedi():
    d = R.dates_cloture("2026-03-14")            # samedi
    assert d["jour_debut"] == "samedi"
    assert d["applicable"] is True
    assert d["cloture"] == datetime.date(2026, 3, 4)      # mercredi, 9 jours francs
    assert d["extranet"] == datetime.date(2026, 3, 9)     # lundi precedant
    assert d["hors_delai"] == datetime.date(2026, 3, 12)  # jeudi precedant


def test_cloture_dimanche():
    d = R.dates_cloture("2026-03-15")            # dimanche
    assert d["cloture"] == datetime.date(2026, 3, 4)      # mercredi, 10 jours francs
    assert d["extranet"] == datetime.date(2026, 3, 9)
    assert d["hors_delai"] == datetime.date(2026, 3, 12)


def test_cloture_toujours_un_mercredi():
    """Samedi comme dimanche, les deux delais tombent sur le meme mercredi :
    c'est ce qui valide la lecture en jours francs."""
    for debut, mercredi in [("2026-09-26", datetime.date(2026, 9, 16)),
                            ("2026-09-27", datetime.date(2026, 9, 16)),
                            ("2027-01-09", datetime.date(2026, 12, 30)),
                            ("2027-01-10", datetime.date(2026, 12, 30))]:
        d = R.dates_cloture(debut)
        assert d["cloture"] == mercredi, (debut, d["cloture"])
        assert d["cloture"].weekday() == 2, (debut, d["cloture"])


def test_cloture_jour_non_prevu():
    d = R.dates_cloture("2026-03-11")            # mercredi
    assert d["applicable"] is False and d["cloture"] is None


# --- arbitrage ------------------------------------------------------------
def test_arbitres_individuel():
    assert R.arbitres_dus_individuel(3) == 0
    assert R.arbitres_dus_individuel(4) == 1
    assert R.arbitres_dus_individuel(8) == 1
    assert R.arbitres_dus_individuel(9) == 2
    assert R.arbitres_dus_individuel(40) == 2


def test_arbitres_veterans_pas_de_seuil_particulier():
    """Pas de seuil veterans a 3 en LREGE : meme bareme que les autres.

    Le seuil abaisse existait dans le code (parametre veterans=True) ; il
    venait du reglement FFE des epreuves NATIONALES et ne s'applique pas
    aux epreuves regionales.
    """
    import inspect
    assert "veterans" not in inspect.signature(R.arbitres_dus_individuel).parameters
    assert R.arbitres_dus_individuel(3) == 0
    assert R.arbitres_dus_individuel(4) == 1


def test_arbitres_veterans_fleuret_3_tireurs_2026_2027():
    """Regression 2026-2027 : la regle veterans fleuret/sabre « 3 a 8 tireurs
    (H/D confondus) -> 1 arbitre » est supprimee. 3 tireurs -> 0 arbitre, et
    ni la note generee ni le formulaire club ne doivent plus l'annoncer."""
    assert R.arbitres_dus_individuel(3) == 0
    import generateur as G
    import formulaire_club as FC
    n = note_conforme()
    for e in n["epreuves"]:
        e.update(categorie="Veterans", arme="F", tarif=15, tarif_hors_delai=45,
                 effectif_prevu=3)
    md = G.en_markdown(n)
    assert "4 à 8 tireurs" in md
    assert "3 à 8" not in md, "regle veterans supprimee encore imprimee"
    assert "veterans" not in FC.constantes()["arbitrage"]
    assert "3 à 8" not in FC.generer()


def test_saison_2026_2027():
    assert R.SAISON == "2026-2027"
    assert "2026-2027 V2" in R.SOURCE and "16/10/2026" in R.SOURCE
    assert "ER1-H2036" in R.NIVEAU_ENGAGEMENT and "ER1-H2032" not in R.NIVEAU_ENGAGEMENT
    assert R.NIVEAU_ENGAGEMENT["ER1-H2036"] == "club"
    assert R.BAREME_PROVISOIRE is False and "2026-2027" in R.BAREME_SOURCE
    assert R.BAREME_ARBITRES == {
        "International": 100, "National": 70, "Formation nationale": 50,
        "Régional": 45, "Formation régionale": 35,
        "Territorial": 30, "Formation territoriale": 25}


def test_lien_helloasso_hors_delai_2026_2027():
    """Reglement 2026-2027 V2 p.11 : lien permanent + lien reduit imprimes
    dans la rubrique hors delai (note generee et formulaire club)."""
    import generateur as G
    import formulaire_club as FC
    assert R.LIEN_HELLOASSO_HD.endswith(
        "ligue-regionale-d-escrime-du-grand-est/evenements/"
        "hors-delais-epreuve-regionale-grand-est")
    assert R.LIEN_HELLOASSO_HD_COURT == "https://tinyurl.com/hdlrege"
    md = G.en_markdown(note_conforme())
    assert R.LIEN_HELLOASSO_HD in md and R.LIEN_HELLOASSO_HD_COURT in md
    assert "comite-regional" not in md and "kmey6x6f" not in md
    c = FC.constantes()
    assert c["lien_helloasso_hd"] == R.LIEN_HELLOASSO_HD
    assert c["lien_helloasso_hd_court"] == R.LIEN_HELLOASSO_HD_COURT
    assert "C.lien_helloasso_hd" in FC.generer()


def test_presidente_cra_2026_2027():
    """Reglement 2026-2027 V2 p.6 : accord de la presidente de la CRA,
    Auxane Cholley, arbitrage@escrime-grandest.fr. Constante unique."""
    import generateur as G
    import formulaire_club as FC
    assert R.PRESIDENTE_CRA == "Auxane Cholley"
    assert R.CONTACT_CRA == "arbitrage@escrime-grandest.fr"
    md = G.en_markdown(note_conforme())
    assert "présidente de la CRA, Auxane Cholley (arbitrage@escrime-grandest.fr)" in md
    assert "Kujawa" not in md
    assert FC.constantes()["presidente_cra"] == R.PRESIDENTE_CRA
    assert "C.presidente_cra" in FC.generer()


def test_estimation_arbitrage_cumul_par_arme_et_journee():
    """Reglement 2026-2027 V2 p.6 : calcul par arme et par journee. Fleuret
    3 H + 3 D le meme jour -> 6 tireurs -> 1 arbitre ; sur deux jours -> 0 + 0.
    Les equipes sont cumulees a part ; une autre arme forme son propre groupe."""
    import generateur as G
    def ep(jour, arme, genre, n, typ="I", cat="Veterans"):
        return {"jour": jour, "categorie": cat, "arme": arme, "genre": genre,
                "type": typ, "appel": "10:00", "scratch": "10:30", "debut": "10:45",
                "effectif_prevu": n}
    n = note_conforme()
    n["epreuves"] = [ep("2026-03-15", "F", "H", 3), ep("2026-03-15", "F", "D", 3)]
    g = G.estimation_arbitrage(n)
    assert [(x["arme"], x["type"], x["effectif"], x["arbitres"]) for x in g] == \
           [("F", "I", 6, 1)], g
    md = G.en_markdown(n)
    assert "6 tireurs" in md and "1 arbitre(s)" in md and "club par club" in md
    n["date_fin"] = "2026-03-16"
    n["epreuves"] = [ep("2026-03-15", "F", "H", 3), ep("2026-03-16", "F", "D", 3)]
    assert [x["arbitres"] for x in G.estimation_arbitrage(n)] == [0, 0]
    n["date_fin"] = "2026-03-15"
    n["epreuves"] = [ep("2026-03-15", "F", "H", 5, cat="M17"),
                     ep("2026-03-15", "F", "D", 5, cat="Seniors"),
                     ep("2026-03-15", "E", "H", 3),
                     ep("2026-03-15", "F", "H", 3, typ="E"),
                     ep("2026-03-15", "F", "D", 2, typ="E")]
    g = {(x["arme"], x["type"]): (x["effectif"], x["arbitres"])
         for x in G.estimation_arbitrage(n)}
    assert g == {("F", "I"): (10, 2), ("E", "I"): (3, 0), ("F", "E"): (5, 3)}, g


def test_arbitres_equipes():
    assert [R.arbitres_dus_equipes(n) for n in (1, 2, 3, 4, 5, 6, 7, 8)] == \
           [1, 1, 2, 2, 3, 3, 4, 4]


# --- formules -------------------------------------------------------------
def test_formule_equipes():
    assert "finale" in R.formule_equipes(2)
    assert "Poule de 3" in R.formule_equipes(3)
    assert "3e place" in R.formule_equipes(4)
    assert R.formule_equipes(6, True) == R.FORMULE_EQUIPES_5PLUS_MEME_JOUR
    assert R.formule_equipes(6, False) == R.FORMULE_EQUIPES_5PLUS_AUTRE_JOUR


# --- fixtures de notes ----------------------------------------------------
def note_conforme():
    """ER2 M15 epee, dimanche 15/03/2026, sans epreuve par equipes."""
    return {
        "intitule": "Epreuve Regionale n°2 M15 Epee",
        "type_epreuve": "ER2",
        "niveau_engagement": "club",
        "date_debut": "2026-03-15", "date_fin": "2026-03-15",
        "cloture_annoncee": "2026-03-04",
        "hors_delai_annonce": "2026-03-12",
        "epreuves": [
            {"jour": "2026-03-15", "categorie": "M15", "arme": "E", "genre": "H",
             "type": "I", "appel": "10:00", "scratch": "10:30", "debut": "10:45",
             "tarif": 10, "tarif_hors_delai": 30, "effectif_prevu": 60},
            {"jour": "2026-03-15", "categorie": "M15", "arme": "E", "genre": "D",
             "type": "I", "appel": "10:00", "scratch": "10:30", "debut": "10:45",
             "tarif": 10, "tarif_hors_delai": 30, "effectif_prevu": 30},
        ],
        "match_3e_place_individuel": False,
        "mentions": {c: True for c, _ in R.MENTIONS},
    }


def test_note_conforme_zero_bloquant():
    anos = R.controler(note_conforme())
    s = R.synthese(anos)
    assert s["bloquants"] == 0, [a["message"] for a in anos if a["niveau"] == R.BLOQUANT]
    assert s["avertissements"] == 0, [a["message"] for a in anos if a["niveau"] == R.AVERTISSEMENT]
    assert s["conforme"] is True


def test_appel_trop_tot_samedi_sans_equipes():
    """Samedi sans equipes : plancher 11h00. Un appel a 09h00 est bloquant."""
    n = note_conforme()
    n["date_debut"] = n["date_fin"] = "2026-03-14"
    n["cloture_annoncee"] = "2026-03-04"
    for e in n["epreuves"]:
        e["jour"] = "2026-03-14"
        e["appel"], e["scratch"], e["debut"] = "09:00", "09:30", "09:45"
    anos = R.controler(n)
    assert "C20" in codes(anos)
    assert R.synthese(anos)["bloquants"] >= 1


def test_appel_conforme_samedi_avec_equipes():
    """Meme samedi, mais avec une epreuve par equipes : plancher 09h00 -> conforme."""
    n = note_conforme()
    n["date_debut"] = n["date_fin"] = "2026-03-14"
    n["cloture_annoncee"] = "2026-03-04"
    for e in n["epreuves"]:
        e["jour"] = "2026-03-14"
        e["appel"], e["scratch"], e["debut"] = "09:00", "09:30", "09:45"
    n["epreuves"].append({"jour": "2026-03-14", "categorie": "M15", "arme": "E",
                          "genre": "H", "type": "E", "appel": "14:00",
                          "scratch": "14:30", "debut": "14:45",
                          "tarif": 30, "tarif_hors_delai": 90})
    n["nb_equipes_engagees"] = 6
    n["formule_equipes"] = R.formule_equipes(6, True)
    anos = R.controler(n)
    assert "C20" not in codes(anos)
    assert R.synthese(anos)["bloquants"] == 0, [a["message"] for a in anos if a["niveau"] == R.BLOQUANT]


def test_sabre_prime_sans_c19():
    # Decision ATR 11/12/2026 : en sabre, le plancher sabre s'applique sans
    # ambiguite, le samedi comme le dimanche -> ni C20 ni C19.
    n = note_conforme()
    n["date_debut"] = n["date_fin"] = "2026-03-14"
    n["cloture_annoncee"] = "2026-03-04"
    for e in n["epreuves"]:
        e["jour"] = "2026-03-14"; e["arme"] = "S"
        e["appel"], e["scratch"], e["debut"] = "09:00", "09:30", "09:45"
    anos = R.controler(n)
    assert "C20" not in codes(anos)          # plancher sabre 09h00 retenu
    assert "C19" not in codes(anos)          # et plus d'avertissement
    n["date_debut"] = n["date_fin"] = "2026-03-15"     # dimanche
    n["cloture_annoncee"] = "2026-03-04"
    for e in n["epreuves"]:
        e["jour"] = "2026-03-15"
    assert "C19" not in codes(R.controler(n))


def test_er3_type_club_soumis_aux_quotas():
    assert R.NIVEAU_ENGAGEMENT["ER3"] == "club"
    assert "ER3" in R.TYPES_PROPOSES and "ER3" in R.TYPES_QUOTAS_LREGE
    n = note_conforme()
    n["type_epreuve"] = "ER3"
    assert R.synthese(R.controler(n))["bloquants"] == 0


def test_tarif_faux():
    n = note_conforme()
    n["epreuves"][0]["tarif"] = 12
    anos = R.controler(n)
    assert "C13" in codes(anos)


def test_tarif_hors_delai_m13():
    # Confirme par l'ATR le 11/12/2026 : M13 hors delai = 3 x 10 = 30 €.
    n = note_conforme()
    for e in n["epreuves"]:
        e["categorie"] = "M13"
        e["tarif"], e["tarif_hors_delai"] = 10, 30
    assert "C14" not in codes(R.controler(n))
    for e in n["epreuves"]:
        e["tarif_hors_delai"] = 25
    assert "C15" in codes(R.controler(n))    # montant different : ecart bloquant


def test_cloture_fausse():
    n = note_conforme()
    n["cloture_annoncee"] = "2026-03-05"
    anos = R.controler(n)
    assert "C04" in codes(anos)


def test_niveau_engagement_faux():
    n = note_conforme()
    n["type_epreuve"] = "Master-M11-M13"
    n["niveau_engagement"] = "club"          # le reglement impose la Ligue
    anos = R.controler(n)
    assert "C08" in codes(anos)


def test_match_3e_place_individuel():
    n = note_conforme()
    n["match_3e_place_individuel"] = True
    anos = R.controler(n)
    assert "C23" in codes(anos)


def test_tarif_hors_delai_non_annonce():
    """Un tarif hors delai absent est un avertissement C27, jamais un blocage."""
    n = note_conforme()
    for e in n["epreuves"]:
        e["tarif_hors_delai"] = None
    anos = R.controler(n)
    assert "C27" in codes(anos)
    assert R.synthese(anos)["bloquants"] == 0


def test_epreuve_hors_periode():
    """Cas reel : dates du titre en septembre, tableaux horaires en octobre."""
    n = note_conforme()
    n["date_debut"] = n["date_fin"] = "2026-09-27"
    n["cloture_annoncee"] = "2026-09-16"
    n["hors_delai_annonce"] = "2026-09-24"
    for e in n["epreuves"]:
        e["jour"] = "2026-10-27"
    anos = R.controler(n)
    assert "C28" in codes(anos)
    assert R.synthese(anos)["bloquants"] >= 1


def test_periode_anormalement_longue():
    n = note_conforme()
    n["date_debut"] = "2026-09-26"
    n["date_fin"] = "2026-10-27"
    n["cloture_annoncee"] = "2026-09-16"
    n["hors_delai_annonce"] = "2026-09-24"
    for e in n["epreuves"]:
        e["jour"] = "2026-09-26"
    anos = R.controler(n)
    assert "C29" in codes(anos)


def test_date_lundi_extranet_pas_bloquante():
    """Annoncer le lundi d'ouverture extranet au lieu de la cloture J-9 est une
    omission (C30), pas une date fausse (C04)."""
    n = note_conforme()
    n["date_debut"] = n["date_fin"] = "2026-09-26"      # samedi
    n["cloture_annoncee"] = "2026-09-21"                # lundi precedant
    n["hors_delai_annonce"] = "2026-09-24"
    for e in n["epreuves"]:
        e["jour"] = "2026-09-26"
        e["appel"], e["scratch"], e["debut"] = "11:00", "11:30", "11:45"
    anos = R.controler(n)
    assert "C30" in codes(anos)
    assert "C04" not in codes(anos)
    assert R.synthese(anos)["bloquants"] == 0, [a["message"] for a in anos if a["niveau"] == R.BLOQUANT]


def test_extranet_annonce_faux():
    n = note_conforme()
    n["extranet_annonce"] = "2026-03-10"        # le lundi reglementaire est le 09/03
    anos = R.controler(n)
    assert "C31" in codes(anos)
    assert R.synthese(anos)["bloquants"] == 0


def test_cloture_vraiment_fausse_reste_bloquante():
    n = note_conforme()
    n["cloture_annoncee"] = "2026-03-05"
    anos = R.controler(n)
    assert "C04" in codes(anos) and "C30" not in codes(anos)


def test_mentions_manquantes():
    n = note_conforme()
    n["mentions"]["restauration"] = False
    n["mentions"]["arbitrage"] = False
    anos = R.controler(n)
    assert "C25" in codes(anos) and "C26" in codes(anos)
    assert R.synthese(anos)["bloquants"] == 0     # jamais bloquant


def test_jour_semaine_avertissement():
    n = note_conforme()
    n["date_debut"] = n["date_fin"] = "2026-03-11"
    for e in n["epreuves"]:
        e["jour"] = "2026-03-11"
    anos = R.controler(n)
    assert "C02" in codes(anos)



def _codes_quotas(q):
    n = note_conforme()
    n["arbitrage_annonce"] = q
    return [a["code"] for a in R.controler(n) if a["code"] in ("C32", "C33")]


def test_quotas_arbitrage_annonces():
    # conforme au reglement (p.6) : rien
    assert _codes_quotas({"individuel": [[1, 4], [2, 9]], "equipes": [], "base": "journee"}) == []
    assert _codes_quotas({"individuel": [[1, 4], [2, 9]],
                          "equipes": [[1, 1], [2, 3], [3, 5]], "base": None}) == []
    # « 2 arbitres a partir de 8 tireurs » -> ecart
    assert _codes_quotas({"individuel": [[1, 4], [2, 8]], "equipes": [], "base": "journee"}) == ["C32"]
    # ancienne regle veterans « 3 a 8 » -> ecart
    assert _codes_quotas({"individuel": [[1, 3], [2, 9]], "equipes": [], "base": None}) == ["C32"]
    # 3 arbitres des 15 tireurs (bareme des coupes departementales) -> ecart
    assert _codes_quotas({"individuel": [[1, 4], [2, 9], [3, 15]], "equipes": [], "base": None}) == ["C32"]
    # equipes : 2 arbitres des 2 equipes -> ecart
    assert _codes_quotas({"individuel": [], "equipes": [[2, 2]], "base": None}) == ["C32"]
    # base « duree de la competition » sur plusieurs jours -> a verifier, seule ;
    # sur une seule journee, sans objet
    q = {"individuel": [[1, 4], [2, 9]], "equipes": [], "base": "competition"}
    n = dict(note_conforme(), arbitrage_annonce=q)
    n["date_fin"] = n["date_debut"]
    un_jour = [a["code"] for a in R.controler(n) if a["code"] in ("C32", "C33")]
    n["date_fin"] = (datetime.date.fromisoformat(n["date_debut"]) + datetime.timedelta(days=1)).isoformat()
    deux_jours = [a["code"] for a in R.controler(n) if a["code"] in ("C32", "C33")]
    assert un_jour == [] and deux_jours == ["C33"], (un_jour, deux_jours)
    # note sans quotas lus (formulaire club, saisie) : aucun controle C32/C33
    assert _codes_quotas(None) == []
    # epreuve nationale : bareme FFE, hors champ du reglement regional
    n = note_conforme()
    n["type_epreuve"] = "EN"
    n["arbitrage_annonce"] = {"individuel": [[1, 3], [2, 9]], "equipes": [], "base": None}
    assert not [x for x in R.controler(n) if x["code"] == "C32"]
    a = [x for x in R.controler(dict(note_conforme(), arbitrage_annonce={
        "individuel": [[2, 8]], "equipes": [], "base": None})) if x["code"] == "C32"][0]
    assert a["niveau"] == R.BLOQUANT and "2 arbitres à partir de 8 tireurs" in a["message"]
    assert a["reference"] == R.REF_ARBITRAGE

if __name__ == "__main__":
    fails = 0
    tests = [(k, v) for k, v in sorted(globals().items())
             if k.startswith("test_") and callable(v)]
    for nom, fn in tests:
        try:
            fn()
        except AssertionError as ex:
            fails += 1
            print("FAIL %s : %s" % (nom, ex))
        except Exception as ex:
            fails += 1
            print("ERREUR %s : %r" % (nom, ex))
    print("%d/%d OK" % (len(tests) - fails, len(tests)))
    sys.exit(1 if fails else 0)
