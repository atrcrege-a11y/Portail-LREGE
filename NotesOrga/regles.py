# -*- coding: utf-8 -*-
"""
Moteur de controle des notes d'organisation — regles metier LREGE.

SOURCE UNIQUE : Règlement Ligue Régionale d'Escrime du Grand Est 2026-2027 V2
                (16/10/2026). En cas d'ecart entre ce fichier et le reglement,
                LE REGLEMENT FAIT FOI et l'ecart est un bug a signaler.

Regle de conduite : aucune valeur n'est deduite ni extrapolee. Ce qui n'est pas
ecrit dans le reglement est signale comme ambiguite, pas tranche silencieusement.
"""
from datetime import date, datetime, timedelta

SAISON = "2026-2027"
SOURCE = ("Règlement Ligue Régionale d'Escrime du Grand Est 2026-2027 V2 "
          "du 16/10/2026")

# --------------------------------------------------------------------------
# 1. HORAIRES PLANCHERS (reglement, section "Horaires des competitions")
#    "Horaires planchers des PREMIERES CATEGORIES" : la contrainte porte sur
#    la premiere epreuve de la journee, pas sur chaque epreuve.
# --------------------------------------------------------------------------
PLANCHERS = {
    "equipes":        {"appel": "09:00", "scratch": "09:30", "debut": "09:45",
                       "libelle": "compétition accueillant des épreuves par équipes"},
    "sabre":          {"appel": "09:00", "scratch": "09:30", "debut": "09:45",
                       "libelle": "compétition de sabre"},
    "sans_equipes":   {"appel": "10:00", "scratch": "10:30", "debut": "10:45",
                       "libelle": "compétition sans épreuve par équipes"},
    "samedi_sans_eq": {"appel": "11:00", "scratch": "11:30", "debut": "11:45",
                       "libelle": "compétition du samedi sans épreuve par équipes"},
}
# Championnats regionaux : "pas d'appel avant 9h".
CHAMPIONNAT_APPEL_MIN = "09:00"

# --------------------------------------------------------------------------
# 2. ENGAGEMENTS — montants (reglement, "Montant des engagements")
# --------------------------------------------------------------------------
TARIFS = {
    "M13": {"individuel": 10, "equipes": 30},
    "M15": {"individuel": 10, "equipes": 30},
    "M17": {"individuel": 15, "equipes": 40},
    "M20": {"individuel": 15, "equipes": 40},
    "Seniors": {"individuel": 15, "equipes": 40},
    "Veterans": {"individuel": 15, "equipes": 40},
}
# Hors delais : x3. Le reglement ne publie PAS de ligne M13 dans cette table.
# Libelles affiches des categories (les cles restent sans accent : elles
# figurent dans les .json deja enregistres).
CATEGORIES_LIB = {"Veterans": "Vétérans"}


def lib_categorie(c):
    return CATEGORIES_LIB.get(c, c)


def phrase_engagement(niveau):
    """Qui engage les tireurs (reglement I.E, p. 9-10), en une phrase."""
    if niveau == "club":
        return "Les engagements sont effectués par les clubs sur l'extranet FFE."
    if niveau:
        return ("Les engagements sont effectués par la Ligue Régionale (épreuve sur "
                "sélection), et non par les clubs.")
    return ""


# M13 : confirmé par l'ATR le 11/12/2026, la table du règlement omet M13
# (p. 10) ; le principe « 3 fois le droit d'engagement » s'applique.
TARIFS_HORS_DELAI = {
    "M13": {"individuel": 30, "equipes": 90},
    "M15": {"individuel": 30, "equipes": 90},
    "M17": {"individuel": 45, "equipes": 120},
    "M20": {"individuel": 45, "equipes": 120},
    "Seniors": {"individuel": 45, "equipes": 120},
    "Veterans": {"individuel": 45, "equipes": 120},
}

# --------------------------------------------------------------------------
# 3. ENGAGEMENTS — délais de clôture
#
# Règlement : « 9 jours avant le début des épreuves à 23h59 (heure de Paris)
# pour les tournois débutant le samedi, 10 jours avant pour ceux débutant le
# dimanche ». Ces délais se comptent en JOURS FRANCS — les jours pleins entre
# la clôture et le début de la compétition, clôture et compétition exclues.
#
# La clôture tombe donc TOUJOURS le mercredi précédant la semaine de la
# compétition, et c'est vrai des deux cas à la fois : samedi J-10 civil et
# dimanche J-11 civil tombent sur le même mercredi. C'est la pratique constante
# de la LREGE, et c'est ce qui valide cette lecture du texte : une soustraction
# directe (J moins 9 ou 10 jours civils) donnerait le jeudi, jamais observé.
#
# Extranet retardataires : lundi 23h59 précédant la compétition.
# Hors délai (×3, HelloAsso) : jeudi 23h59 précédant. Rien au-delà.
# --------------------------------------------------------------------------
DELAI_SAMEDI = 9        # jours francs
DELAI_DIMANCHE = 10     # jours francs
# Lien permanent de paiement du hors delai (reglement 2026-2027 V2, p.11).
LIEN_HELLOASSO_HD = ("https://www.helloasso.com/associations/ligue-regionale-d-escrime-"
                     "du-grand-est/evenements/hors-delais-epreuve-regionale-grand-est")
LIEN_HELLOASSO_HD_COURT = "https://tinyurl.com/hdlrege"
JOUR_CLOTURE = "mercredi"

# --------------------------------------------------------------------------
# 4. NIVEAU D'ENGAGEMENT (reglement, table "Type de competition / Niveau")
#    Regle generale : quota regional => inscription par la Ligue Regionale.
#    2026-2027 : la ligne club couvre « Epreuves regionales (ER1, ER1 - H2036,
#    ER2 et autres ER) ou tournois ». Decision LREGE (10/12/2026) : les
#    tournois sont libres, NotesOrga ne les controle pas -> pas de type tournoi.
# --------------------------------------------------------------------------
NIVEAU_ENGAGEMENT = {
    "ER1":                     "club",
    "ER1-H2036":               "club",
    "ER2":                     "club",
    "ER3":                     "club",     # « autres ER » (p. 10) ; ajout ATR 11/12/2026
    "ER-autre":                "club",
    "EN":                      "club",
    "quart-CDF-equipes":       "club",
    "demi-CDF-equipes":        "club",
    "Championnat-Grand-Est":   "club",
    "Zone-M15":                "club",
    "Criterium-national-Vet":  "club",
    "Master-M11-M13":          "ligue",
    "Challenge-France-M13":    "ligue",
    "EN-M15":                  "ligue",
    "Fete-des-Jeunes":         "ligue",
    "CDF-M17-M20-indiv-N1":    "ligue",
    "CDF-M17-M20-indiv-N2":    "ligue",
    "CDF-M17-M20-equipes":     "ligue",
    "CDF-Seniors-indiv-N1-N2": "ligue",
    "CDF-Seniors-indiv-N3":    "ligue",
    "CDF-equipes-N1-N2":       "ligue",
    "CDF-Seniors-equipes-N3":  "ligue",
    "CDF-Veterans":            "ligue",
}
LIBELLES_TYPE = {
    "ER1": "Épreuve Régionale n°1",
    "ER1-H2036": "Épreuve Régionale n°1 — H2036",
    "ER2": "Épreuve Régionale n°2",
    "ER3": "Épreuve Régionale n°3",
    "ER-autre": "Autre Épreuve Régionale",
    "EN": "Épreuve Nationale",
    "quart-CDF-equipes": "1/4 Championnat de France par équipes",
    "demi-CDF-equipes": "1/2 Championnat de France par équipes",
    "Championnat-Grand-Est": "Championnat Grand Est",
    "Zone-M15": "Épreuve de Zone M15",
    "Criterium-national-Vet": "Critérium national Vétérans",
    "Master-M11-M13": "Master M11/M13",
    "Challenge-France-M13": "Challenge de France M13",
    "EN-M15": "Épreuve nationale M15 (1/4 sabre, 1/2 finale 6 armes)",
    "Fete-des-Jeunes": "Fête des Jeunes",
    "CDF-M17-M20-indiv-N1": "Championnat de France individuel M17/M20 N1",
    "CDF-M17-M20-indiv-N2": "Championnat de France individuel M17/M20 N2",
    "CDF-M17-M20-equipes": "Championnat de France par équipes M17/M20",
    "CDF-Seniors-indiv-N1-N2": "Championnat de France individuel Seniors N1/N2",
    "CDF-Seniors-indiv-N3": "Championnat de France individuel Seniors N3",
    "CDF-equipes-N1-N2": "Championnat de France par équipes N1/N2",
    "CDF-Seniors-equipes-N3": "Championnat de France par équipes Seniors N3",
    "CDF-Veterans": "Championnat de France Vétérans",
}

# --------------------------------------------------------------------------
# 5. ARBITRAGE (calcul PAR ARME ET PAR JOURNEE de competition)
# --------------------------------------------------------------------------
NIVEAU_ARBITRE_MIN = "Formation Régionale"
BAREME_ARBITRES = {          # informations financieres FFE 2026-2027 (officiel)
    "International": 100, "National": 70, "Formation nationale": 50,
    "Régional": 45, "Formation régionale": 35,
    "Territorial": 30, "Formation territoriale": 25,
}
BAREME_PROVISOIRE = False
BAREME_SOURCE = "informations financières FFE 2026-2027"
# Reglement 2026-2027 V2 p.6. Seul endroit a modifier au renouvellement de la CRA.
PRESIDENTE_CRA = "Auxane Cholley"
CONTACT_CRA = "arbitrage@escrime-grandest.fr"


def arbitres_dus_individuel(nb_tireurs):
    """Arbitres dus par un club, pour une arme et une journee.

    Bareme LREGE unique, toutes armes et toutes categories, veterans
    compris : 4 a 8 tireurs => 1 arbitre ; 9 et plus => 2.

    Reglement 2026-2027 V2 : la regle veterans fleuret/sabre « 3 a 8 tireurs
    (H/D confondus) => 1 arbitre » est SUPPRIMEE. Les seuils differencies du
    reglement FFE de l'arbitrage (epee veterans 4 ; fleuret et sabre veterans
    3 puis 9) ne valent que pour les epreuves nationales.
    """
    if nb_tireurs is None or nb_tireurs < 4:
        return 0
    return 1 if nb_tireurs <= 8 else 2


def arbitres_dus_equipes(nb_equipes):
    """1 ou 2 equipes => 1 arbitre ; 3 ou 4 => 2 ; 5 ou 6 => 3 ; +1 par tranche de 2."""
    if nb_equipes is None or nb_equipes <= 0:
        return 0
    return (nb_equipes + 1) // 2


# --------------------------------------------------------------------------
# 6. FORMULES DE COMPETITION
# --------------------------------------------------------------------------
FORMULE_INDIVIDUEL = ("1 ou 2 tours de poules (classement d'entrée = classement "
                      "national) avec décalage par club, puis tableau d'élimination "
                      "directe. La 3e place ne se tire pas.")

FORMULES_EQUIPES = [
    (2, 2, "Match de finale"),
    (3, 3, "Poule de 3 — le classement final est le résultat de la poule"),
    (4, 4, "Classement initial national, demi-finales, finale, match pour la 3e place"),
]
FORMULE_EQUIPES_5PLUS_MEME_JOUR = ("Tableau d'élimination directe (classement initial "
                                   "national) avec match pour la 3e place")
FORMULE_EQUIPES_5PLUS_AUTRE_JOUR = ("1 tour de poules en 3 relais, puis tableau "
                                    "d'élimination directe avec tirage de la 3e place "
                                    "et places de classement")


def formule_equipes(nb_equipes, meme_jour_que_individuel=True):
    if nb_equipes is None or nb_equipes < 2:
        return None
    for lo, hi, txt in FORMULES_EQUIPES:
        if lo <= nb_equipes <= hi:
            return txt
    return (FORMULE_EQUIPES_5PLUS_MEME_JOUR if meme_jour_que_individuel
            else FORMULE_EQUIPES_5PLUS_AUTRE_JOUR)


# --------------------------------------------------------------------------
# 7. MENTIONS ATTENDUES DANS UNE NOTE D'ORGANISATION
#    Origine : usage LREGE / cahier des charges FFE, PAS une liste limitative
#    du reglement regional. Signalees en "avertissement", jamais en "bloquant".
# --------------------------------------------------------------------------
MENTIONS = [
    ("lieu_adresse",        "Adresse complète de la salle"),
    ("acces_parking",       "Accès / stationnement"),
    ("contact_organisateur","Nom, téléphone et courriel du responsable de l'organisation"),
    ("horaires",            "Horaires appel / scratch / début par catégorie"),
    ("tarifs",              "Montant des droits d'engagement"),
    ("lien_engagement",     "Où et comment s'engager (extranet FFE, site du club)"),
    ("modalites_paiement",  "Modalités de règlement des engagements"),
    ("hors_delai_helloasso","Rappel du hors-délai (×3) à régler sur HelloAsso"),
    ("rappel_absence",      "Rappel : les frais restent dus en cas d'absence d'un engagé"),
    ("remboursement",       "Conditions de remboursement (force majeure)"),
    ("arbitrage",           "Obligations d'arbitrage des clubs et contact CRA"),
    ("formule",             "Formule de la compétition"),
    ("directoire_technique","Composition et rôle du directoire technique"),
    ("controle_materiel",   "Modalités de contrôle du matériel et des armes"),
    ("tenue_epreuves",      "Renvoi au règlement FFE pour les épreuves et les tenues"),
    ("securite",            "Sécurité, accès aux pistes, responsabilité en cas de vol"),
    ("restauration",        "Restauration sur place"),
    ("hebergement",         "Hébergement"),
    ("resultats",           "Publication des résultats"),
    ("recompenses",         "Récompenses / protocole"),
]

# Rubriques que le reglement 2026-2027 V2 impose a toute note : le formulaire
# club les imprime toujours (case cochee, non decochable). Base :
MENTIONS_OBLIGATOIRES = {
    "horaires":             "I.B.5 Horaires des compétitions, p. 7",
    "formule":              "I.B.3 Formule des compétitions, p. 5-6",
    "arbitrage":            "I.B.4 Arbitrage, p. 6",
    "tarifs":               "I.E Montant des engagements, p. 10",
    "rappel_absence":       "I.E frais dus en cas d'absence, p. 10",
    "hors_delai_helloasso": "I.E hors délai réglé sur HelloAsso, p. 10-11",
    # Hors reglement : choix de la Ligue (ATR, decision du 11/12/2026) — une
    # note sans adresse ni contact n'est pas exploitable.
    "lieu_adresse":         "choix de la Ligue (hors règlement)",
    "contact_organisateur": "choix de la Ligue (hors règlement)",
}


# --------------------------------------------------------------------------
# Outils
# --------------------------------------------------------------------------
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def _d(s):
    """'AAAA-MM-JJ' -> date, ou None."""
    if not s:
        return None
    try:
        return datetime.strptime(s[:10], "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def _hm(s):
    """'HH:MM' -> minutes depuis minuit, ou None."""
    if not s:
        return None
    try:
        h, m = str(s).split(":")[:2]
        return int(h) * 60 + int(m)
    except (ValueError, TypeError):
        return None


def _fmt(minutes):
    return "%02d:%02d" % (minutes // 60, minutes % 60)


def dates_cloture(date_debut):
    """Dates reglementaires d'engagement pour une competition debutant le jour donne.

    Retourne un dict, ou None si la date est absente/invalide.
    'cloture' : J-9 (samedi) ou J-10 (dimanche), 23h59.
    'extranet' : lundi precedant la competition, 23h59.
    'hors_delai' : jeudi precedant la competition, 23h59.
    """
    d = _d(date_debut)
    if d is None:
        return None
    wd = d.weekday()                       # 5 = samedi, 6 = dimanche
    if wd == 5:
        delai, applicable = DELAI_SAMEDI, True
    elif wd == 6:
        delai, applicable = DELAI_DIMANCHE, True
    else:
        delai, applicable = None, False
    # jours francs : le delai exclut le jour de la cloture et celui de la competition
    cloture = d - timedelta(days=delai + 1) if delai else None
    # lundi et jeudi precedant immediatement le debut de la competition
    lundi = d - timedelta(days=(wd - 0) % 7 or 7)
    jeudi = d - timedelta(days=(wd - 3) % 7 or 7)
    return {
        "jour_debut": JOURS[wd],
        "applicable": applicable,
        "cloture": cloture,
        "extranet": lundi,
        "hors_delai": jeudi,
    }


def planchers_du_jour(epreuves_du_jour, est_samedi, championnat_regional=False):
    """Plancher horaire applicable à la première épreuve d'une journée.

    Retourne (dict plancher, clé, liste d'ambiguïtés).
    Le règlement énonce quatre cas. Le cas 'sabre' est spécifique à l'arme :
    quand la première épreuve de la journée est au sabre, il s'applique sans
    ambiguïté (décision ATR du 11/12/2026 : « le sabre prime ») — plus de C19
    pour ce cas. C19 ne sert plus qu'au rappel « championnat régional ».
    """
    ambigu = []
    avec_equipes = any(e.get("type") == "E" for e in epreuves_du_jour)
    premieres = sorted(epreuves_du_jour,
                       key=lambda e: (_hm(e.get("appel")) if _hm(e.get("appel")) is not None else 10 ** 6))
    premiere = premieres[0] if premieres else {}
    sabre = premiere.get("arme") == "S"

    if avec_equipes:
        cle = "equipes"
    elif est_samedi:
        cle = "samedi_sans_eq"
    else:
        cle = "sans_equipes"

    if sabre:
        cle = "sabre"

    plancher = dict(PLANCHERS[cle])
    if championnat_regional and _hm(plancher["appel"]) < _hm(CHAMPIONNAT_APPEL_MIN):
        plancher["appel"] = CHAMPIONNAT_APPEL_MIN
        ambigu.append("Championnat régional : aucun appel avant %s." % CHAMPIONNAT_APPEL_MIN)
    return plancher, cle, ambigu


# --------------------------------------------------------------------------
# Anomalies
# --------------------------------------------------------------------------
BLOQUANT = "bloquant"
AVERTISSEMENT = "avertissement"
INFO = "info"
ORDRE_NIVEAU = {BLOQUANT: 0, AVERTISSEMENT: 1, INFO: 2}

# Libelles affiches. Les cles internes (bloquant / avertissement / info) restent
# stables — elles servent de classes CSS, de cles JSON et d'assertions de test.
# Rien n'est jamais bloque dans l'outil : la saisie, l'enregistrement et les
# exports restent toujours possibles. Le mot « bloquant » promettait le
# contraire, d'ou ces libelles.
LIBELLES_NIVEAU = {
    BLOQUANT: "écart au règlement",
    AVERTISSEMENT: "à vérifier",
    INFO: "information",
}
LIBELLES_NIVEAU_PLURIEL = {
    BLOQUANT: "écarts au règlement",
    AVERTISSEMENT: "à vérifier",
    INFO: "informations",
}

REF_CLOTURE = "Engagements — dates de clôture"
REF_HORS_DELAI = "Engagements — hors délai"
REF_NIVEAU = "Niveau d'engagement"
REF_MONTANTS = "Montant des engagements"
REF_MONTANTS_HD = "Montant des engagements hors délais"
REF_HORAIRES = "Horaires des compétitions"
REF_FORMULES = "Formules de compétition"
REF_ARBITRAGE = "Arbitrage"
REF_USAGE = "Usage LREGE / cahier des charges FFE (hors règlement régional)"

ARMES_LIB = {"E": "épée", "F": "fleuret", "S": "sabre"}
GENRES_LIB = {"H": "hommes", "D": "dames", "M": "mixte"}


def _a(code, niveau, message, reference="", champ=""):
    return {"code": code, "niveau": niveau, "message": message,
            "reference": reference, "champ": champ}


def libelle_epreuve(e):
    return "%s %s %s %s" % (
        lib_categorie(e.get("categorie")) or "?",
        ARMES_LIB.get(e.get("arme"), "?"),
        GENRES_LIB.get(e.get("genre"), ""),
        "par équipes" if e.get("type") == "E" else "individuel")


def _quota_conforme(arbitres, seuil, dus):
    """Vrai si « `arbitres` arbitre(s) a partir de `seuil` » est le bareme `dus` :
    a `seuil` on doit exactement `arbitres`, et un de moins en dessous."""
    return dus(seuil) == arbitres and (seuil <= 1 or dus(seuil - 1) < arbitres)


# Epreuves auxquelles s'applique le bareme d'arbitrage du reglement regional
# (I.B.4, p.6). Les epreuves nationales suivent le reglement FFE de l'arbitrage
# (ex. veterans fleuret/sabre : 1 arbitre des 3 tireurs) : pas de C32.
# Types proposes dans les listes (formulaire club et interface NotesOrga),
# decision ATR du 11/12/2026 : epreuves regionales 1 et 2, H2036 et
# championnat regional. NIVEAU_ENGAGEMENT reste complet : une note d'un autre
# type reste lisible et controlee, mais ce type n'est plus propose.
TYPES_PROPOSES = ("ER1", "ER2", "ER3", "ER1-H2036", "Championnat-Grand-Est")

TYPES_QUOTAS_LREGE = ("ER1", "ER1-H2036", "ER2", "ER3", "ER-autre", "Championnat-Grand-Est")


def controler_quotas(q, type_epreuve=None, plusieurs_jours=True):
    """C32 / C33 : quotas d'arbitrage ANNONCES dans la note (lus par l'import)
    face au bareme du reglement (arbitres_dus_individuel / _equipes, p.6).
    Rien a controler si la note n'en annonce pas (formulaire club, generateur :
    le texte imprime vient deja du reglement ; quotas absents -> C25)."""
    an = []
    if not q or type_epreuve not in TYPES_QUOTAS_LREGE:
        return an
    faux = []
    for arb, seuil in q.get("individuel") or []:
        if not _quota_conforme(arb, seuil, arbitres_dus_individuel):
            faux.append("%d arbitre%s à partir de %d tireurs" % (arb, "s" if arb > 1 else "", seuil))
    for arb, seuil in q.get("equipes") or []:
        if not _quota_conforme(arb, seuil, arbitres_dus_equipes):
            faux.append("%d arbitre%s à partir de %d équipes" % (arb, "s" if arb > 1 else "", seuil))
    if faux:
        an.append(_a("C32", BLOQUANT,
                     "Quotas d'arbitrage annoncés non conformes : %s. Le règlement prévoit, "
                     "par club, par arme et par journée : 4 à 8 tireurs → 1 arbitre ; 9 et "
                     "plus → 2 arbitres (vétérans compris) ; par équipes : 1 ou 2 équipes → "
                     "1 arbitre, 3 ou 4 → 2, 5 ou 6 → 3, et ainsi de suite."
                     % " ; ".join(faux), REF_ARBITRAGE, "arbitrage_annonce"))
    # sur une seule journee, « duree de la competition » = la journee : rien a dire
    if q.get("base") == "competition" and plusieurs_jours:
        an.append(_a("C33", AVERTISSEMENT,
                     "Les quotas d'arbitrage semblent rapportés à la durée de la compétition ; "
                     "le règlement les calcule par arme et par journée. Préciser la base de "
                     "calcul (la présence des arbitres sur toute la journée reste exigée).",
                     REF_ARBITRAGE, "arbitrage_annonce"))
    return an


def controler(note):
    """Confronte une note d'organisation au règlement LREGE.

    `note` : dict (cf. app.py / NOTE_VIDE). Retourne une liste d'anomalies
    triées par gravité.
    """
    an = []
    epreuves = note.get("epreuves") or []

    # --- Dates ------------------------------------------------------------
    d_debut = _d(note.get("date_debut"))
    d_fin = _d(note.get("date_fin")) or d_debut
    if d_debut is None:
        an.append(_a("C00", BLOQUANT, "Date de début absente ou invalide.",
                     champ="date_debut"))
    else:
        if d_fin and d_fin < d_debut:
            an.append(_a("C01", BLOQUANT, "La date de fin précède la date de début.",
                         champ="date_fin"))
        dc = dates_cloture(note.get("date_debut"))
        if not dc["applicable"]:
            an.append(_a("C02", AVERTISSEMENT,
                         "La compétition débute un %s. Le règlement ne fixe de délai "
                         "de clôture que pour les tournois débutant le samedi (J-9) ou "
                         "le dimanche (J-10) : le délai applicable est à valider."
                         % dc["jour_debut"], REF_CLOTURE, "date_debut"))
        else:
            att = dc["cloture"]
            ann = _d(note.get("cloture_annoncee"))
            if ann is None:
                an.append(_a("C03", BLOQUANT,
                             "Date de clôture des engagements non annoncée "
                             "(attendue : mercredi %s à 23h59)." % att.strftime("%d/%m/%Y"),
                             REF_CLOTURE, "cloture_annoncee"))
            elif ann == dc["extranet"]:
                an.append(_a("C30", AVERTISSEMENT,
                             "La date annoncée en clôture (%s) est celle de l'ouverture "
                             "de l'extranet pour les retardataires, pas la clôture des "
                             "engagements, fixée au mercredi %s à 23h59 (%d jours francs). "
                             "Les deux dates "
                             "doivent figurer dans la note."
                             % (ann.strftime("%d/%m/%Y"), att.strftime("%d/%m/%Y"),
                                DELAI_SAMEDI if dc["jour_debut"] == "samedi" else DELAI_DIMANCHE),
                             REF_CLOTURE, "cloture_annoncee"))
            elif ann != att:
                an.append(_a("C04", BLOQUANT,
                             "Clôture annoncée le %s ; le règlement impose le mercredi "
                             "%s à 23h59 (%d jours francs avant un début le %s)."
                             % (ann.strftime("%d/%m/%Y"), att.strftime("%d/%m/%Y"),
                                DELAI_SAMEDI if dc["jour_debut"] == "samedi" else DELAI_DIMANCHE,
                                dc["jour_debut"]), REF_CLOTURE, "cloture_annoncee"))
            ext = _d(note.get("extranet_annonce"))
            if ext is not None and ext != dc["extranet"]:
                an.append(_a("C31", AVERTISSEMENT,
                             "Ouverture extranet retardataires annoncée le %s ; le "
                             "règlement la fixe au lundi précédant la compétition, soit "
                             "le %s à 23h59."
                             % (ext.strftime("%d/%m/%Y"), dc["extranet"].strftime("%d/%m/%Y")),
                             REF_CLOTURE, "extranet_annonce"))

            hd_att = dc["hors_delai"]
            hd = _d(note.get("hors_delai_annonce"))
            if hd is not None and hd != hd_att:
                an.append(_a("C05", BLOQUANT,
                             "Limite hors délai annoncée le %s ; le règlement impose le "
                             "jeudi précédant la compétition, soit le %s à 23h59, sans "
                             "aucune inscription au-delà."
                             % (hd.strftime("%d/%m/%Y"), hd_att.strftime("%d/%m/%Y")),
                             REF_HORS_DELAI, "hors_delai_annonce"))
            if hd is None:
                an.append(_a("C06", AVERTISSEMENT,
                             "Limite d'engagement hors délai non annoncée "
                             "(attendue : %s à 23h59)." % hd_att.strftime("%d/%m/%Y"),
                             REF_HORS_DELAI, "hors_delai_annonce"))

    # --- Niveau d'engagement ---------------------------------------------
    t = note.get("type_epreuve")
    attendu = NIVEAU_ENGAGEMENT.get(t)
    declare = note.get("niveau_engagement")
    if attendu is None:
        an.append(_a("C07", AVERTISSEMENT,
                     "Type d'épreuve « %s » absent de la table du règlement : le niveau "
                     "d'engagement ne peut pas être vérifié." % (t or "non renseigné"),
                     REF_NIVEAU, "type_epreuve"))
    elif declare and declare != attendu:
        an.append(_a("C08", BLOQUANT,
                     "La note annonce une inscription par %s ; pour « %s » le règlement "
                     "prévoit une inscription par %s."
                     % ("le club" if declare == "club" else "la Ligue",
                        LIBELLES_TYPE.get(t, t),
                        "le club" if attendu == "club" else "la Ligue Régionale"),
                     REF_NIVEAU, "niveau_engagement"))
    elif not declare:
        an.append(_a("C09", AVERTISSEMENT,
                     "Niveau d'engagement non précisé dans la note (attendu : %s)."
                     % ("club" if attendu == "club" else "Ligue Régionale"),
                     REF_NIVEAU, "niveau_engagement"))

    # --- Épreuves : tarifs et horaires ------------------------------------
    if not epreuves:
        an.append(_a("C10", BLOQUANT, "Aucune épreuve déclarée dans la note.",
                     champ="epreuves"))

    for i, e in enumerate(epreuves):
        cat = e.get("categorie")
        mode = "equipes" if e.get("type") == "E" else "individuel"
        lib = libelle_epreuve(e)
        bareme = TARIFS.get(cat)
        if bareme is None:
            an.append(_a("C11", AVERTISSEMENT,
                         "%s : catégorie inconnue de la table des engagements." % lib,
                         REF_MONTANTS, "epreuves[%d].categorie" % i))
        else:
            tarif = e.get("tarif")
            if tarif is None:
                an.append(_a("C12", BLOQUANT,
                             "%s : droit d'engagement non annoncé (attendu : %d €)."
                             % (lib, bareme[mode]),
                             REF_MONTANTS, "epreuves[%d].tarif" % i))
            elif float(tarif) != float(bareme[mode]):
                an.append(_a("C13", BLOQUANT,
                             "%s : droit d'engagement annoncé à %s € ; le règlement "
                             "fixe %d €." % (lib, tarif, bareme[mode]),
                             REF_MONTANTS, "epreuves[%d].tarif" % i))
            hd = TARIFS_HORS_DELAI.get(cat)
            th = e.get("tarif_hors_delai")
            if hd is None and th is not None:
                an.append(_a("C14", AVERTISSEMENT,
                             "%s : la table des engagements hors délais du règlement ne "
                             "comporte pas de ligne %s. Le tarif de %s € annoncé est hors "
                             "règlement écrit — à faire valider." % (lib, cat, th),
                             REF_MONTANTS_HD, "epreuves[%d].tarif_hors_delai" % i))
            elif hd is not None and th is None:
                an.append(_a("C27", AVERTISSEMENT,
                             "%s : tarif hors délai non annoncé (le règlement fixe "
                             "%d €, soit ×3)." % (lib, hd[mode]),
                             REF_MONTANTS_HD, "epreuves[%d].tarif_hors_delai" % i))
            elif hd is not None and th is not None and float(th) != float(hd[mode]):
                an.append(_a("C15", BLOQUANT,
                             "%s : tarif hors délai annoncé à %s € ; le règlement fixe "
                             "%d € (×3)." % (lib, th, hd[mode]),
                             REF_MONTANTS_HD, "epreuves[%d].tarif_hors_delai" % i))

        # Cohérence appel / scratch / début
        a_, s_, b_ = _hm(e.get("appel")), _hm(e.get("scratch")), _hm(e.get("debut"))
        if a_ is None or s_ is None or b_ is None:
            an.append(_a("C16", BLOQUANT,
                         "%s : horaires appel / scratch / début incomplets." % lib,
                         REF_HORAIRES, "epreuves[%d]" % i))
        else:
            if s_ - a_ != 30:
                an.append(_a("C17", AVERTISSEMENT,
                             "%s : %d min entre l'appel et le scratch ; le règlement cale "
                             "ses horaires planchers sur 30 min." % (lib, s_ - a_),
                             REF_HORAIRES, "epreuves[%d].scratch" % i))
            if b_ - s_ != 15:
                an.append(_a("C18", AVERTISSEMENT,
                             "%s : %d min entre le scratch et le début ; le règlement cale "
                             "ses horaires planchers sur 15 min." % (lib, b_ - s_),
                             REF_HORAIRES, "epreuves[%d].debut" % i))

    # --- Horaires planchers, journée par journée --------------------------
    championnat = (note.get("type_epreuve") == "Championnat-Grand-Est"
                   or bool(note.get("championnat_regional")))
    par_jour = {}
    for e in epreuves:
        par_jour.setdefault(e.get("jour") or note.get("date_debut"), []).append(e)

    for jour, eps in sorted(par_jour.items()):
        dj = _d(jour)
        if dj is None:
            continue
        est_samedi = dj.weekday() == 5
        plancher, cle, ambigu = planchers_du_jour(eps, est_samedi, championnat)
        for msg in ambigu:
            an.append(_a("C19", AVERTISSEMENT,
                         "%s — %s" % (dj.strftime("%d/%m/%Y"), msg), REF_HORAIRES))
        appels = [(_hm(e.get("appel")), e) for e in eps if _hm(e.get("appel")) is not None]
        if not appels:
            continue
        mini, e_min = min(appels, key=lambda x: x[0])
        if mini < _hm(plancher["appel"]):
            an.append(_a("C20", BLOQUANT,
                         "%s : premier appel à %s. Plancher applicable (%s) : appel %s, "
                         "scratch %s, début %s."
                         % (dj.strftime("%d/%m/%Y"), _fmt(mini), plancher["libelle"],
                            plancher["appel"], plancher["scratch"], plancher["debut"]),
                         REF_HORAIRES))
        else:
            an.append(_a("C21", INFO,
                         "%s : plancher applicable (%s), appel %s — premier appel "
                         "annoncé à %s."
                         % (dj.strftime("%d/%m/%Y"), plancher["libelle"],
                            plancher["appel"], _fmt(mini)), REF_HORAIRES))
        if (note.get("categorie_unique") and dj == d_debut and d_fin == d_debut):
            an.append(_a("C22", INFO,
                         "Catégorie unique sur une seule journée : les horaires doivent "
                         "permettre, dans la mesure du possible, la venue de tous les "
                         "tireurs de la région sans hébergement.", REF_HORAIRES))

    # --- Cohérence des dates d'épreuve ------------------------------------
    if d_debut:
        for i, e in enumerate(epreuves):
            dj = _d(e.get("jour"))
            if dj is None:
                continue
            if dj < d_debut or (d_fin and dj > d_fin):
                an.append(_a("C28", BLOQUANT,
                             "%s : épreuve datée du %s, hors de la période annoncée "
                             "(%s au %s). Vérifier les dates du document."
                             % (libelle_epreuve(e), dj.strftime("%d/%m/%Y"),
                                d_debut.strftime("%d/%m/%Y"),
                                (d_fin or d_debut).strftime("%d/%m/%Y")),
                             "Cohérence interne", "epreuves[%d].jour" % i))

    if d_debut and d_fin and (d_fin - d_debut).days > 3:
        an.append(_a("C29", AVERTISSEMENT,
                     "La compétition s'étend sur %d jours (%s au %s). Vérifier les dates : "
                     "un écart de mois entre le titre et les tableaux horaires est une "
                     "erreur fréquente."
                     % ((d_fin - d_debut).days + 1, d_debut.strftime("%d/%m/%Y"),
                        d_fin.strftime("%d/%m/%Y")),
                     "Cohérence interne", "date_fin"))

    # --- Formule ----------------------------------------------------------
    if note.get("match_3e_place_individuel"):
        an.append(_a("C23", BLOQUANT,
                     "La note prévoit un match pour la 3e place en individuel : le "
                     "règlement précise que la 3e place ne se tire pas.",
                     REF_FORMULES, "match_3e_place_individuel"))
    nb_eq = note.get("nb_equipes_engagees")
    if nb_eq:
        f = formule_equipes(nb_eq, note.get("equipes_meme_jour") is not False)
        decl = (note.get("formule_equipes") or "").strip()
        if not decl:
            an.append(_a("C24", AVERTISSEMENT,
                         "Formule par équipes non annoncée. Pour %d équipes engagées le "
                         "règlement prévoit : %s" % (nb_eq, f),
                         REF_FORMULES, "formule_equipes"))

    # --- Arbitrage --------------------------------------------------------
    if not (note.get("mentions") or {}).get("arbitrage"):
        an.append(_a("C25", AVERTISSEMENT,
                     "La note ne rappelle pas les obligations d'arbitrage des clubs "
                     "(calcul par arme et par journée, niveau %s minimum, présence dès "
                     "le début de la journée)." % NIVEAU_ARBITRE_MIN,
                     REF_ARBITRAGE, "mentions.arbitrage"))
    an.extend(controler_quotas(note.get("arbitrage_annonce"), note.get("type_epreuve"),
                               plusieurs_jours=bool(note.get("date_fin")) and
                               note.get("date_fin") != note.get("date_debut")))

    # --- Mentions ---------------------------------------------------------
    m = note.get("mentions") or {}
    manquantes = [lab for cle_m, lab in MENTIONS if not m.get(cle_m)]
    if manquantes:
        an.append(_a("C26", AVERTISSEMENT,
                     "Mentions absentes de la note : %s." % ", ".join(manquantes),
                     REF_USAGE, "mentions"))

    an.sort(key=lambda x: (ORDRE_NIVEAU[x["niveau"]], x["code"]))
    return an


def synthese(anomalies):
    n = {BLOQUANT: 0, AVERTISSEMENT: 0, INFO: 0}
    for a in anomalies:
        n[a["niveau"]] += 1
    return {"bloquants": n[BLOQUANT], "avertissements": n[AVERTISSEMENT],
            "infos": n[INFO], "conforme": n[BLOQUANT] == 0}
