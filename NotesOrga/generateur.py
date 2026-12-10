# -*- coding: utf-8 -*-
"""
Génération de la note d'organisation conforme au règlement LREGE en vigueur (cf. regles.SOURCE).

Le contenu réglementaire (montants, délais, seuils d'arbitrage, formules) est
lu depuis regles.py — jamais réécrit ici. Modifier une valeur se fait dans
regles.py uniquement.
"""
import base64
import os
from datetime import date

import regles as R

ARMES = {"E": "Épée", "F": "Fleuret", "S": "Sabre"}
GENRES = {"H": "Hommes", "D": "Dames", "M": "Mixte"}
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]


def _jolie_date(d):
    if d is None:
        return ""
    return "%s %d %s %d" % (R.JOURS[d.weekday()], d.day, MOIS[d.month - 1], d.year)


def _libelle_epreuve(e):
    return "%s %s %s — %s" % (
        e.get("categorie", "?"),
        ARMES.get(e.get("arme"), "?"),
        GENRES.get(e.get("genre"), ""),
        "par équipes" if e.get("type") == "E" else "individuel")


def _par_jour(note):
    jours = {}
    for e in note.get("epreuves") or []:
        jours.setdefault(e.get("jour") or note.get("date_debut"), []).append(e)
    for k in jours:
        jours[k].sort(key=lambda e: (R._hm(e.get("appel")) or 0, e.get("categorie") or ""))
    return sorted(jours.items())


def estimation_arbitrage(note):
    """Regroupe les effectifs prevus par journee, arme et type (I/E), comme le
    reglement (« par arme et par journee de competition »), et applique les
    baremes de regles.py. Les epreuves sans effectif prevu sont ignorees."""
    groupes = {}
    for jour, eps in _par_jour(note):
        for e in eps:
            n = e.get("effectif_prevu")
            if not n:
                continue
            typ = "E" if e.get("type") == "E" else "I"
            g = groupes.setdefault((jour or "", e.get("arme") or "", typ),
                                   {"jour": jour, "arme": e.get("arme"), "type": typ,
                                    "effectif": 0, "epreuves": []})
            g["effectif"] += int(n)
            g["epreuves"].append(_libelle_epreuve(e))
    out = []
    for cle in sorted(groupes):
        g = groupes[cle]
        g["arbitres"] = (R.arbitres_dus_equipes(g["effectif"]) if g["type"] == "E"
                         else R.arbitres_dus_individuel(g["effectif"]))
        out.append(g)
    return out


def _cats(note):
    return sorted({e.get("categorie") for e in (note.get("epreuves") or []) if e.get("categorie")})


def _a_des_equipes(note):
    return any(e.get("type") == "E" for e in (note.get("epreuves") or []))


# --------------------------------------------------------------------------
# Structure de la note : liste de sections {titre, blocs}
# bloc = ("p", texte) | ("liste", [textes]) | ("tableau", [en-tetes], [lignes])
# --------------------------------------------------------------------------
MAX_LOGOS_PARTENAIRES = 8
PREFIXES_LOGO = ("data:image/png;base64,", "data:image/jpeg;base64,",
                 "data:image/jpg;base64,", "data:image/webp;base64,",
                 "data:image/gif;base64,")


MAGIE_IMAGE = (b"\x89PNG\r\n", b"\xff\xd8\xff", b"GIF8", b"RIFF")


def _logo_valide(x):
    """Un logo est une image en data URI, decodable, dont les premiers octets
    sont ceux d'un format d'image connu. Tout le reste est ignore en silence :
    un logo casse ne doit jamais empecher l'edition de la note."""
    import base64
    if not (isinstance(x, str) and x.startswith(PREFIXES_LOGO) and len(x) < 3_000_000):
        return False
    try:
        brut = base64.b64decode(x.split(",", 1)[1], validate=True)
    except Exception:
        return False
    return len(brut) > 60 and brut.startswith(MAGIE_IMAGE)


LOGO_LIGUE_FICHIER = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                  "static", "logo_lrege.png")
_logo_ligue_cache = []


def logo_ligue():
    """Logo LREGE, present d'office sur toute note. Lu depuis
    `static/logo_lrege.png` : deposer un fichier de meilleure definition a ce
    chemin suffit a l'ameliorer partout, sans toucher au code. Absent ou
    illisible : la note sort sans logo de ligue, jamais d'erreur.
    """
    if _logo_ligue_cache:
        return _logo_ligue_cache[0]
    uri = None
    try:
        with open(LOGO_LIGUE_FICHIER, "rb") as f:
            brut = f.read()
        if brut.startswith(b"\x89PNG\r\n"):
            uri = "data:image/png;base64," + base64.b64encode(brut).decode()
        elif brut.startswith(b"\xff\xd8\xff"):
            uri = "data:image/jpeg;base64," + base64.b64encode(brut).decode()
    except OSError:
        uri = None
    _logo_ligue_cache.append(uri)
    return uri


def logos(note):
    """(logo du club, [logos partenaires]) — valides uniquement."""
    lg = note.get("logos") or {}
    club = lg.get("club") if _logo_valide(lg.get("club")) else None
    part = [x for x in (lg.get("partenaires") or []) if _logo_valide(x)]
    return club, part[:MAX_LOGOS_PARTENAIRES]


def _image_reportlab(data_uri, hauteur_mm):
    """Image platypus a hauteur fixe, largeur calculee sur le ratio reel."""
    import base64
    from io import BytesIO
    from reportlab.lib.units import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.platypus import Image as RLImage
    brut = base64.b64decode(data_uri.split(",", 1)[1])
    ir = ImageReader(BytesIO(brut))
    lw, lh = ir.getSize()
    h = hauteur_mm * mm
    w = h * (float(lw) / float(lh)) if lh else h
    img = RLImage(BytesIO(brut), width=w, height=h)
    img.hAlign = "LEFT"
    return img


def m(note, cle):
    """Une mention decochee retire la rubrique correspondante de la note generee."""
    return bool((note.get("mentions") or {}).get(cle))


def construire(note):
    """Structure de la note. Les rubriques suivent les mentions cochees :
    ce qui est decoche n'est pas ecrit — et reste signale au controle."""
    d_debut = R._d(note.get("date_debut"))
    d_fin = R._d(note.get("date_fin")) or d_debut
    dc = R.dates_cloture(note.get("date_debut")) or {}
    lieu = note.get("lieu") or {}
    org = note.get("organisateur") or {}
    t = note.get("type_epreuve")
    niveau = R.NIVEAU_ENGAGEMENT.get(t)

    sections = []

    # -- 1. Identification -------------------------------------------------
    dates_txt = _jolie_date(d_debut)
    if d_fin and d_fin != d_debut:
        dates_txt += " et " + _jolie_date(d_fin)
    puces = [
        "Épreuve : %s" % R.LIBELLES_TYPE.get(t, t or "—"),
        "Catégories : %s" % (", ".join(_cats(note)) or "—"),
        "Date : %s" % (dates_txt or "—"),
        "Lieu : %s" % (lieu.get("salle") or "—"),
    ]
    if m(note, "lieu_adresse"):
        puces.append("Adresse : %s %s %s" % (lieu.get("adresse", ""), lieu.get("cp", ""),
                                             lieu.get("ville", "")))
    puces.append("Club organisateur : %s" % (org.get("club") or "—"))
    if m(note, "contact_organisateur"):
        puces.append("Responsable de l'organisation : %s%s%s" % (
            org.get("contact") or "—",
            " — " + org["tel"] if org.get("tel") else "",
            " — " + org["email"] if org.get("email") else ""))
    ident = [("liste", puces)]
    if m(note, "acces_parking") and lieu.get("acces"):
        ident.append(("p", "Accès / stationnement : " + lieu["acces"]))
    sections.append({"titre": "La compétition", "blocs": ident})

    # -- 2. Programme ------------------------------------------------------
    if m(note, "horaires"):
        blocs = []
        for jour, eps in _par_jour(note):
            dj = R._d(jour)
            lignes = [[_libelle_epreuve(e), e.get("appel", ""), e.get("scratch", ""),
                       e.get("debut", "")] for e in eps]
            blocs.append(("p", "<b>%s</b>" % _jolie_date(dj).capitalize()))
            blocs.append(("tableau", ["Épreuve", "Appel", "Scratch", "Début"], lignes))
            plancher, _cle, _amb = R.planchers_du_jour(
                eps, dj.weekday() == 5 if dj else False,
                t == "Championnat-Grand-Est" or bool(note.get("championnat_regional")))
            blocs.append(("p", "<i>Horaires planchers applicables (%s) : appel %s, "
                               "scratch %s, début des matchs %s.</i>"
                          % (plancher["libelle"], plancher["appel"],
                             plancher["scratch"], plancher["debut"])))
        if blocs:
            sections.append({"titre": "Programme et horaires", "blocs": blocs})

    # -- 3. Engagements ----------------------------------------------------
    blocs = [("p", "Les engagements sont pris <b>par %s</b>."
              % ("le club" if niveau == "club" else "la Ligue Régionale"
                 if niveau else "— (type d'épreuve non référencé)"))]
    if m(note, "lien_engagement") and note.get("lien_engagement"):
        blocs.append(("p", note["lien_engagement"]))
    if m(note, "tarifs"):
        lignes = []
        for e in note.get("epreuves") or []:
            cat = e.get("categorie")
            mode = "equipes" if e.get("type") == "E" else "individuel"
            b = R.TARIFS.get(cat, {})
            h = R.TARIFS_HORS_DELAI.get(cat, {})
            # La note annonce ce que le club fera payer, PAS le bareme : imprimer
            # le bareme a la place masquerait un ecart que le controle vient de
            # signaler, et le tireur paierait autre chose que ce qui est ecrit.
            # A defaut de montant declare, le bareme sert de valeur par defaut et
            # est signale comme tel.
            def _montant(declare, reglement):
                if declare is not None:
                    return "%s €" % declare
                if reglement is None:
                    return "non prévu au règlement"
                return "%s € (barème règlement)" % reglement
            lignes.append([_libelle_epreuve(e),
                           _montant(e.get("tarif"), b.get(mode)),
                           _montant(e.get("tarif_hors_delai"), h.get(mode))])
        if lignes:
            blocs.append(("tableau", ["Épreuve", "Droit d'engagement",
                                      "Hors délai (×3)"], lignes))
    if dc.get("applicable"):
        puces = [
            "Clôture des engagements : <b>%s à 23h59</b> (heure de Paris), soit J-%d."
            % (dc["cloture"].strftime("%d/%m/%Y"),
               R.DELAI_SAMEDI if dc["jour_debut"] == "samedi" else R.DELAI_DIMANCHE),
            "L'extranet reste ouvert jusqu'au <b>%s à 23h59</b> pour les retardataires."
            % dc["extranet"].strftime("%d/%m/%Y"),
            "Au-delà, engagement possible au tarif hors délai (×3) jusqu'au "
            "<b>%s à 23h59</b>. Aucune inscription ne sera acceptée au-delà de ce délai."
            % dc["hors_delai"].strftime("%d/%m/%Y"),
        ]
        if m(note, "hors_delai_helloasso"):
            puces.append("Le règlement du hors délai s'effectue sur <b>HelloAsso</b> avant "
                         "la date indiquée : %s (lien réduit : %s). L'engagement n'est "
                         "accepté qu'à réception de la confirmation de paiement. Les "
                         "tireurs ayant payé présentent leur billet au pointage et ne "
                         "repaient pas sur place."
                         % (R.LIEN_HELLOASSO_HD, R.LIEN_HELLOASSO_HD_COURT))
        blocs.append(("liste", puces))
    else:
        blocs.append(("p", "<b>À compléter :</b> la compétition ne débute ni un samedi ni "
                           "un dimanche ; le règlement ne fixe pas de délai de clôture pour "
                           "ce cas. Délai à valider auprès de la Ligue."))
    if m(note, "rappel_absence"):
        blocs.append(("p", "En cas d'absence d'un tireur engagé — sauf cas de force "
                           "majeure — les frais d'engagement restent dus. La LREGE les "
                           "récupère auprès du club du tireur après état établi par le "
                           "club organisateur."))
        blocs.append(("p", "Un tireur non engagé qui apparaîtrait dans les résultats en "
                           "est supprimé et perd les points correspondants aux classements."))
    if m(note, "remboursement") and note.get("remboursement"):
        blocs.append(("p", "Remboursement : " + note["remboursement"]))
    if m(note, "modalites_paiement") and note.get("modalites_paiement"):
        blocs.append(("p", "Modalités de règlement : " + note["modalites_paiement"]))
    sections.append({"titre": "Engagements", "blocs": blocs})

    # -- 4. Arbitrage ------------------------------------------------------
    if m(note, "arbitrage"):
        puces = [
            "Le calcul du nombre d'arbitres dus se fait <b>par arme et par journée de "
            "compétition</b>.",
            "Épreuves individuelles, vétérans compris : 4 à 8 tireurs engagés → "
            "1 arbitre ; 9 tireurs et plus → 2 arbitres.",
        ]
        if _a_des_equipes(note):
            puces.append("Épreuves par équipes : 1 ou 2 équipes → 1 arbitre ; 3 ou 4 → "
                         "2 arbitres ; 5 ou 6 → 3 arbitres, et ainsi de suite (+1 par "
                         "tranche de 2 équipes).")
        puces += [
            "Niveau requis : <b>%s minimum</b>. Les arbitres départementaux sont autorisés "
            "avec l'accord de la présidente de la CRA, %s (%s)."
            % (R.NIVEAU_ARBITRE_MIN, R.PRESIDENTE_CRA, R.CONTACT_CRA),
            "Les arbitres sont tenus d'être présents dès le début de la journée de "
            "compétition correspondante.",
            "Les décharges éventuelles se communiquent le jeudi ou le vendredi précédant "
            "l'épreuve, en accord avec la CRA.",
        ]
        blocs = [("liste", puces)]
        if note.get("afficher_bareme_arbitres"):
            blocs.append(("tableau", ["Niveau", "Indemnité journalière"],
                          [[k, "%d €" % v] for k, v in R.BAREME_ARBITRES.items()]))
            if R.BAREME_PROVISOIRE:
                blocs.append(("p", "<i>Barème provisoire (%s) — à vérifier avant "
                                   "tout engagement financier.</i>" % R.BAREME_SOURCE))
            else:
                blocs.append(("p", "<i>Barème : %s.</i>" % R.BAREME_SOURCE))
        sections.append({"titre": "Arbitrage", "blocs": blocs})

    # -- 5. Formule --------------------------------------------------------
    if m(note, "formule"):
        blocs = [("p", R.FORMULE_INDIVIDUEL)]
        nb = note.get("nb_equipes_engagees")
        if _a_des_equipes(note):
            if nb:
                blocs.append(("p", "Épreuves par équipes (%d équipes engagées) : %s."
                              % (nb, R.formule_equipes(
                                  nb, bool(note.get("equipes_meme_jour", True))))))
            else:
                blocs.append(("p", "Épreuves par équipes : la formule dépend du nombre "
                                   "d'équipes engagées (2 → match de finale ; 3 → poule "
                                   "de 3 ; 4 → demi-finales, finale et match pour la 3e "
                                   "place ; 5 et plus → tableau d'élimination directe, ou "
                                   "poules en 3 relais puis tableau si l'épreuve se "
                                   "déroule un autre jour que l'individuel)."))
        blocs.append(("p", "En cas de faibles effectifs : poules mixtes hommes/dames et "
                           "tableaux d'élimination directe séparés. Le directoire "
                           "technique présent sur place peut adapter la formule."))
        sections.append({"titre": "Formule de la compétition", "blocs": blocs})

    # -- 6. Directoire technique, matériel, tenues -------------------------
    blocs = []
    if m(note, "directoire_technique"):
        blocs.append(("p", "<b>Directoire technique :</b> " +
                      (note.get("directoire_technique") or
                       "constitué sur place conformément aux directives de la Ligue "
                       "Régionale, présent avant le début des assauts et jusqu'à la fin "
                       "de la compétition. Il tranche toute situation litigieuse.")))
    if m(note, "controle_materiel"):
        blocs.append(("p", "<b>Matériel :</b> " +
                      (note.get("controle_materiel") or
                       "un contrôle du matériel et des armes est organisé avant le début "
                       "des épreuves, conformément à la grille de contrôle LREGE.")))
    if m(note, "tenue_epreuves"):
        blocs.append(("p", "<b>Épreuves et tenues :</b> " +
                      (note.get("tenue_epreuves") or
                       "selon le règlement en vigueur de la F.F.E.")))
    if m(note, "securite"):
        blocs.append(("p", "<b>Sécurité :</b> " +
                      (note.get("securite") or
                       "seuls les arbitres et les coachs déclarés sont admis sur les "
                       "pistes. Les organisateurs déclinent toute responsabilité en cas "
                       "de vol et peuvent exclure toute personne perturbant le tournoi.")))
    if blocs:
        sections.append({"titre": "Cadre technique et sécurité", "blocs": blocs})

    # -- 7. Informations pratiques ----------------------------------------
    prat = []
    for cle, libelle in (("restauration", "Restauration"),
                         ("hebergement", "Hébergement"),
                         ("resultats", "Résultats"),
                         ("recompenses", "Récompenses")):
        if m(note, cle) and note.get(cle):
            prat.append("%s : %s" % (libelle, note[cle]))
    if note.get("infos_diverses"):
        prat.append(note["infos_diverses"])
    if prat:
        sections.append({"titre": "Informations pratiques",
                         "blocs": [("liste", prat)]})

    # -- Annexe : estimation des besoins en arbitrage ----------------------
    est = []
    for g in estimation_arbitrage(note):
        unite = "équipes" if g["type"] == "E" else "tireurs"
        est.append(["<b>%s — %s %s</b> : %s"
                    % (_jolie_date(R._d(g["jour"])) or g["jour"] or "?",
                       ARMES.get(g["arme"], "?"),
                       "par équipes" if g["type"] == "E" else "individuel",
                       " ; ".join(g["epreuves"])),
                    "%d %s" % (g["effectif"], unite),
                    "%d arbitre(s)" % g["arbitres"]])
    if est and m(note, "arbitrage"):
        sections.append({"titre": "Annexe — Estimation des besoins en arbitrage",
                         "blocs": [("p", "Estimation indicative, calculée sur les "
                                         "effectifs prévisionnels saisis. Comme le prévoit "
                                         "le règlement, les tireurs sont cumulés <b>par arme "
                                         "et par journée</b> (hommes, dames et catégories "
                                         "confondus). L'obligation s'applique <b>club par "
                                         "club</b> : le chiffre indiqué est le maximum dû par "
                                         "un club qui engagerait à lui seul tout l'effectif."),
                                   ("tableau", ["Journée, arme : épreuves cumulées",
                                                "Effectif prévu", "Arbitres dus"], est)]})

    for i, sec in enumerate(sections):
        sec["titre"] = "%d. %s" % (i + 1, sec["titre"]) if not sec["titre"].startswith("Annexe") \
            else sec["titre"]

    logo_club, logos_part = logos(note)
    return {
        "titre": note.get("intitule") or R.LIBELLES_TYPE.get(t, "Note d'organisation"),
        "sous_titre": "Note d'organisation — saison %s" % R.SAISON,
        "pied": "Établie conformément au %s." % R.SOURCE,
        "sections": sections,
        "logo_club": logo_club,
        "logos_partenaires": logos_part,
        "logo_ligue": logo_ligue(),
        "partenaires_titre": note.get("partenaires_titre") or "Avec le soutien de",
    }


# --------------------------------------------------------------------------
# Rendus
# --------------------------------------------------------------------------
def _strip(t):
    return (t.replace("<b>", "**").replace("</b>", "**")
             .replace("<i>", "*").replace("</i>", "*"))


def en_markdown(note):
    doc = construire(note)
    out = ["# %s" % doc["titre"], "", "*%s*" % doc["sous_titre"], ""]
    for s in doc["sections"]:
        out += ["## %s" % s["titre"], ""]
        for kind, *rest in s["blocs"]:
            if kind == "p":
                out += [_strip(rest[0]), ""]
            elif kind == "liste":
                out += ["- " + _strip(x) for x in rest[0]] + [""]
            elif kind == "tableau":
                head, rows = rest
                out += ["| " + " | ".join(head) + " |",
                        "|" + "---|" * len(head)]
                out += ["| " + " | ".join(_strip(str(c)) for c in r) + " |" for r in rows]
                out += [""]
    out += ["---", "", "*%s*" % doc["pied"]]
    return "\n".join(out)


def _esc(t):
    return (str(t).replace("&", "&amp;").replace("<b>", "\x01").replace("</b>", "\x02")
            .replace("<i>", "\x03").replace("</i>", "\x04")
            .replace("<", "&lt;").replace(">", "&gt;")
            .replace("\x01", "<b>").replace("\x02", "</b>")
            .replace("\x03", "<i>").replace("\x04", "</i>"))


def en_html(note):
    """Page HTML imprimable (A4) — sert d'aperçu dans l'interface et de sortie
    papier via l'impression du navigateur."""
    doc = construire(note)
    p = ['<!DOCTYPE html><html lang="fr"><head><meta charset="UTF-8">',
         '<title>%s</title><style>' % _esc(doc["titre"]),
         '@page{size:A4;margin:16mm}',
         'body{font-family:Georgia,serif;color:#1a2233;max-width:800px;margin:0 auto;'
         'padding:24px;line-height:1.45;font-size:11pt}',
         'h1{font-size:18pt;color:#1F3864;margin:0 0 2px}',
         '.st{color:#6B7A99;font-size:10pt;margin-bottom:18px;'
         'border-bottom:2px solid #C9A84C;padding-bottom:10px}',
         'h2{font-size:12pt;color:#1F3864;margin:20px 0 8px;'
         'border-left:4px solid #C9A84C;padding-left:8px}',
         'table{border-collapse:collapse;width:100%;margin:8px 0;font-size:10pt}',
         'th{background:#1F3864;color:#fff;text-align:left;padding:5px 8px;font-weight:600}',
         'td{border-bottom:1px solid #dde3f0;padding:5px 8px}',
         'ul{margin:6px 0 6px 18px}li{margin:3px 0}',
         'p{margin:6px 0}',
         '.pied{margin-top:24px;border-top:1px solid #dde3f0;padding-top:8px;'
         'font-size:9pt;color:#6B7A99}',
         '.entete{display:flex;align-items:flex-start;gap:16px}',
         '.entete img{max-height:26mm;max-width:55mm;object-fit:contain}',
         '.entete img.ligue{max-height:20mm;max-width:34mm}',
         '.entete .t{flex:1}',
         '.partenaires{margin-top:26px;border-top:2px solid #C9A84C;padding-top:10px;'
         'break-inside:avoid;page-break-inside:avoid}',
         '.partenaires .l{font-size:9pt;color:#6B7A99;margin-bottom:7px;'
         'text-transform:uppercase;letter-spacing:1px}',
         '.partenaires .b{display:flex;flex-wrap:wrap;gap:14px;align-items:center}',
         '.partenaires img{max-height:16mm;max-width:38mm;object-fit:contain}',
         '</style></head><body>',
         '<div class="entete">',
         ('<img src="%s" alt="">' % doc["logo_club"]) if doc["logo_club"] else "",
         '<div class="t"><h1>%s</h1><div class="st">%s</div></div>'
         % (_esc(doc["titre"]), _esc(doc["sous_titre"])),
         ('<img class="ligue" src="%s" alt="Ligue Régionale d\'Escrime du Grand Est">'
          % doc["logo_ligue"]) if doc["logo_ligue"] else "",
         '</div>']
    for s in doc["sections"]:
        p.append("<h2>%s</h2>" % _esc(s["titre"]))
        for kind, *rest in s["blocs"]:
            if kind == "p":
                p.append("<p>%s</p>" % _esc(rest[0]))
            elif kind == "liste":
                p.append("<ul>%s</ul>" % "".join("<li>%s</li>" % _esc(x) for x in rest[0]))
            elif kind == "tableau":
                head, rows = rest
                p.append("<table><tr>%s</tr>%s</table>" % (
                    "".join("<th>%s</th>" % _esc(h) for h in head),
                    "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % _esc(c) for c in r)
                            for r in rows)))
    if doc["logos_partenaires"]:
        p.append('<div class="partenaires"><div class="l">%s</div><div class="b">%s</div></div>'
                 % (_esc(doc["partenaires_titre"]),
                    "".join('<img src="%s" alt="">' % x for x in doc["logos_partenaires"])))
    p.append('<div class="pied">%s</div></body></html>' % _esc(doc["pied"]))
    return "".join(p)


def en_pdf(note):
    """PDF A4 (reportlab). Retourne des octets."""
    from io import BytesIO
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                    TableStyle)

    doc_data = construire(note)
    buf = BytesIO()
    pdf = SimpleDocTemplate(buf, pagesize=A4, topMargin=16 * mm, bottomMargin=16 * mm,
                            leftMargin=16 * mm, rightMargin=16 * mm,
                            title=doc_data["titre"])
    ss = getSampleStyleSheet()
    bleu = colors.HexColor("#1F3864")
    st_h1 = ParagraphStyle("h1x", parent=ss["Title"], fontSize=16, textColor=bleu,
                           alignment=0, spaceAfter=2)
    st_sub = ParagraphStyle("subx", parent=ss["Normal"], fontSize=9,
                            textColor=colors.HexColor("#6B7A99"), spaceAfter=10)
    st_h2 = ParagraphStyle("h2x", parent=ss["Heading2"], fontSize=11, textColor=bleu,
                           spaceBefore=12, spaceAfter=4)
    st_p = ParagraphStyle("px", parent=ss["Normal"], fontSize=9, leading=12.5,
                          spaceAfter=3)
    st_li = ParagraphStyle("lix", parent=st_p, leftIndent=10, bulletIndent=2)
    st_cell = ParagraphStyle("cx", parent=ss["Normal"], fontSize=8, leading=10.5)
    st_head = ParagraphStyle("chx", parent=st_cell, textColor=colors.white,
                             fontName="Helvetica-Bold")
    st_pied = ParagraphStyle("pdx", parent=st_p, fontSize=7.5,
                             textColor=colors.HexColor("#6B7A99"), spaceBefore=14)

    titre_bloc = [Paragraph(doc_data["titre"], st_h1),
                  Paragraph(doc_data["sous_titre"], st_sub)]
    # En-tete : logo du club a gauche, titre au centre, logo LREGE a droite.
    # Un logo illisible est simplement omis — la note sort dans tous les cas.
    cellules, largeurs = [], []
    if doc_data["logo_club"]:
        try:
            lc = _image_reportlab(doc_data["logo_club"], 22)
            cellules.append(lc); largeurs.append(lc.drawWidth + 6 * mm)
        except Exception:
            pass
    cellules.append(titre_bloc); largeurs.append(None)
    if doc_data["logo_ligue"]:
        try:
            ll = _image_reportlab(doc_data["logo_ligue"], 17)
            ll.hAlign = "RIGHT"
            cellules.append(ll); largeurs.append(ll.drawWidth + 4 * mm)
        except Exception:
            pass

    flow = []
    if len(cellules) == 1:
        flow.extend(titre_bloc)
    else:
        fixe = sum(x for x in largeurs if x)
        largeurs = [x if x else max(30 * mm, pdf.width - fixe) for x in largeurs]
        entete = Table([cellules], colWidths=largeurs)
        entete.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ALIGN", (-1, 0), (-1, 0), "RIGHT"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
        flow.append(entete)
        flow.append(Spacer(1, 6))
    for s in doc_data["sections"]:
        flow.append(Paragraph(s["titre"], st_h2))
        for kind, *rest in s["blocs"]:
            if kind == "p":
                flow.append(Paragraph(rest[0], st_p))
            elif kind == "liste":
                for x in rest[0]:
                    flow.append(Paragraph(x, st_li, bulletText="•"))
            elif kind == "tableau":
                head, rows = rest
                data = [[Paragraph(str(h), st_head) for h in head]]
                data += [[Paragraph(str(c), st_cell) for c in r] for r in rows]
                largeur = pdf.width
                n = len(head)
                cols = [largeur * 0.46] + [(largeur * 0.54) / (n - 1)] * (n - 1) if n > 1 \
                    else [largeur]
                tb = Table(data, colWidths=cols, repeatRows=1)
                tb.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), bleu),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#DDE3F0")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]))
                flow.append(Spacer(1, 3))
                flow.append(tb)
                flow.append(Spacer(1, 3))
    if doc_data["logos_partenaires"]:
        images = []
        for x in doc_data["logos_partenaires"]:
            try:
                images.append(_image_reportlab(x, 13))
            except Exception:
                pass
        if images:
            st_part = ParagraphStyle("ptx", parent=st_p, fontSize=8,
                                     textColor=colors.HexColor("#6B7A99"),
                                     spaceBefore=16, spaceAfter=4)
            flow.append(Paragraph(doc_data["partenaires_titre"].upper(), st_part))
            largeurs = [i.drawWidth + 5 * mm for i in images]
            bandeau = Table([images], colWidths=largeurs)
            bandeau.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("LINEABOVE", (0, 0), (-1, 0), 1, colors.HexColor("#C9A84C"))]))
            bandeau.hAlign = "LEFT"
            flow.append(bandeau)
    flow.append(Paragraph(doc_data["pied"], st_pied))
    pdf.build(flow)
    return buf.getvalue()
