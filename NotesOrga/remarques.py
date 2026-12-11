# -*- coding: utf-8 -*-
"""
« Remarques au club » : le retour que l'ATR envoie au club organisateur après
avoir contrôlé sa note d'organisation.

Le club rédige et publie lui-même sa note ; la Ligue n'est pas un passage
obligé. Ce document reprend simplement le résultat de `regles.controler`,
formulé pour le club :
  - les écarts au règlement, puis les points à vérifier ;
  - une phrase par point, avec la référence au règlement quand elle existe ;
  - sans code interne (C04, C20...) et sans les lignes d'information.

Aucune règle n'est rejouée ici : tout vient de `regles.py`.
"""
from datetime import date

import regles as R
import generateur as G

# Section et page du « Règlement sportif LREGE 2026-2027 V2 du 16/10/2026 »
# correspondant à chaque référence de regles.py. Une référence absente de cette
# table est imprimée telle quelle.
SECTIONS = {
    R.REF_CLOTURE: "I.E « Engagements aux compétitions », p. 9",
    R.REF_HORS_DELAI: "I.E « Engagements aux compétitions », p. 9-10",
    R.REF_NIVEAU: "I.E, tableau des niveaux d'engagement, p. 10",
    R.REF_MONTANTS: "I.E « Montant des engagements », p. 10",
    R.REF_MONTANTS_HD: "I.E « Montant des engagements hors délais », p. 10",
    R.REF_HORAIRES: "I.B.5 « Horaires des compétitions », p. 7",
    R.REF_FORMULES: "I.B.3 « Formule des compétitions », p. 5-6",
    R.REF_ARBITRAGE: "I.B.4 « Arbitrage », p. 6",
    R.REF_USAGE: "usage LREGE / cahier des charges FFE (hors règlement régional)",
}


def reference(ref):
    if not ref:
        return ""
    return SECTIONS.get(ref, ref)


def _points(anomalies, niveau):
    vus, out = set(), []
    for a in anomalies:
        if a.get("niveau") != niveau:
            continue
        cle = (a.get("message"), a.get("reference"))
        if cle in vus:          # un meme constat repete (une ligne par epreuve)
            continue
        vus.add(cle)
        out.append({"texte": a.get("message", "").strip(),
                    "reference": reference(a.get("reference"))})
    return out


def _dates(note):
    d1, d2 = note.get("date_debut"), note.get("date_fin")
    try:
        t = G._jolie_date(date.fromisoformat(d1)) if d1 else ""
        if d2 and d2 != d1:
            t += " et " + G._jolie_date(date.fromisoformat(d2))
        return t
    except (TypeError, ValueError):
        return d1 or ""


def construire(note, anomalies=None):
    anos = R.controler(note) if anomalies is None else anomalies
    lieu = note.get("lieu") or {}
    org = note.get("organisateur") or {}
    ent = [
        ("Compétition", note.get("intitule") or ""),
        ("Type", R.LIBELLES_TYPE.get(note.get("type_epreuve"), note.get("type_epreuve") or "")),
        ("Club organisateur", org.get("club") or ""),
        ("Date", _dates(note)),
        ("Lieu", " ".join(x for x in (lieu.get("salle"), lieu.get("ville")) if x)),
    ]
    ecarts = _points(anos, R.BLOQUANT)
    a_verifier = _points(anos, R.AVERTISSEMENT)
    return {
        "titre": "Remarques sur votre note d'organisation",
        "entete": [(k, v) for k, v in ent if v],
        "intro": ("Merci pour la transmission de votre note d'organisation. Voici les "
                  "remarques relevées au regard du %s." % R.SOURCE),
        "ecarts": ecarts,
        "a_verifier": a_verifier,
        "conclusion": (
            "Aucune remarque : la note est conforme au règlement sur les points contrôlés."
            if not ecarts and not a_verifier else
            "Les écarts au règlement sont à corriger avant diffusion ; les points à "
            "vérifier sont à confirmer ou à compléter. N'hésitez pas à revenir vers la "
            "Ligue pour toute question."),
        "contact": "Ligue Régionale d'Escrime du Grand Est — saison %s" % R.SAISON,
    }


def en_texte(note, anomalies=None):
    d = construire(note, anomalies)
    L = [d["titre"], "=" * len(d["titre"]), ""]
    L += ["%s : %s" % kv for kv in d["entete"]] + ["", d["intro"], ""]

    def bloc(titre, points):
        if not points:
            return
        L.append("%s (%d)" % (titre, len(points)))
        for i, p in enumerate(points, 1):
            L.append("%d. %s" % (i, p["texte"]))
            if p["reference"]:
                L.append("   Référence : %s" % p["reference"])
        L.append("")
    bloc("Écarts au règlement", d["ecarts"])
    bloc("Points à vérifier", d["a_verifier"])
    L += [d["conclusion"], "", d["contact"]]
    return "\n".join(L)


def en_pdf(note, anomalies=None):
    from io import BytesIO
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

    d = construire(note, anomalies)
    buf = BytesIO()
    pdf = SimpleDocTemplate(buf, pagesize=A4, topMargin=16 * mm, bottomMargin=16 * mm,
                            leftMargin=18 * mm, rightMargin=18 * mm, title=d["titre"])
    ss = getSampleStyleSheet()
    bleu = colors.HexColor("#1F3864")
    gris = colors.HexColor("#6B7A99")
    st_h1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=15, textColor=bleu,
                           alignment=0, spaceAfter=6)
    st_h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=11, textColor=bleu,
                           spaceBefore=12, spaceAfter=4)
    st_p = ParagraphStyle("p", parent=ss["Normal"], fontSize=9.5, leading=13, spaceAfter=4)
    st_li = ParagraphStyle("li", parent=st_p, leftIndent=14, bulletIndent=0, spaceAfter=1)
    st_ref = ParagraphStyle("ref", parent=st_p, leftIndent=14, fontSize=8,
                            textColor=gris, spaceAfter=6)
    st_pied = ParagraphStyle("pied", parent=st_p, fontSize=8, textColor=gris, spaceBefore=12)

    flow = []
    logo = G.logo_ligue()
    titre = Paragraph(G._esc(d["titre"]), st_h1)
    if logo:
        try:
            im = G._image_reportlab(logo, 16)
            t = Table([[titre, im]], colWidths=[pdf.width - im.drawWidth - 4 * mm,
                                               im.drawWidth + 4 * mm])
            t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                   ("ALIGN", (-1, 0), (-1, 0), "RIGHT"),
                                   ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                   ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
            flow.append(t)
        except Exception:
            flow.append(titre)
    else:
        flow.append(titre)
    for k, v in d["entete"]:
        flow.append(Paragraph("<b>%s :</b> %s" % (G._esc(k), G._esc(v)), st_p))
    flow += [Spacer(1, 6), Paragraph(G._esc(d["intro"]), st_p)]

    def bloc(titre, points):
        if not points:
            return
        flow.append(Paragraph("%s (%d)" % (titre, len(points)), st_h2))
        for i, p in enumerate(points, 1):
            flow.append(Paragraph(G._esc(p["texte"]), st_li, bulletText="%d." % i))
            if p["reference"]:
                flow.append(Paragraph("Référence : " + G._esc(p["reference"]), st_ref))
    bloc("Écarts au règlement", d["ecarts"])
    bloc("Points à vérifier", d["a_verifier"])
    flow.append(Paragraph(G._esc(d["conclusion"]), st_pied))
    flow.append(Paragraph(G._esc(d["contact"]), st_pied))
    pdf.build(flow)
    return buf.getvalue()
