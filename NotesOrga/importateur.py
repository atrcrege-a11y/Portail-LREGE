# -*- coding: utf-8 -*-
"""
Import assisté d'une note d'organisation existante (PDF ou DOCX).

Principe : on ne pré-remplit QUE ce qui est lisible sans ambiguïté dans le
document, et chaque valeur détectée est accompagnée de l'extrait qui la
justifie. Ce qui n'est pas détecté reste vide — et déclenche donc un blocage
au contrôle. On ne complète JAMAIS un champ depuis le barème du règlement :
un tarif absent du document doit rester absent, sinon le contrôle validerait
une note qu'il n'a pas su lire.
"""
import re
import unicodedata

MOIS = {"janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6,
        "juillet": 7, "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11,
        "decembre": 12}

CATEGORIES = [("M11", ["m11"]), ("M13", ["m13"]), ("M15", ["m15"]),
              ("M17", ["m17"]), ("M20", ["m20"]),
              ("Seniors", ["senior", "seniors"]),
              ("Veterans", ["veteran", "veterans", "v1", "v2", "v3", "v4"])]
ARMES = [("E", ["epee", "epées", "epee"]), ("F", ["fleuret"]), ("S", ["sabre"])]
GENRES = [("H", ["hommes", "homme", "messieurs", "masculin"]),
          ("D", ["dames", "dame", "feminin", "feminine", "femmes"]),
          ("M", ["mixte", "mixtes"])]

RE_HEURE = re.compile(
    r"(?<![0-9A-Za-zÀ-ÖØ-öø-ÿ])([01]?\d|2[0-3])\s*[h:]\s*([0-5]\d)?(?!\d)", re.I)
RE_DATE_NUM = re.compile(r"(?<!\d)(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})(?!\d)")
RE_DATE_TXT = re.compile(r"(?<!\d)(\d{1,2})(?:er)?\s+(%s)\s+(\d{4})" % "|".join(MOIS))
RE_DATE_SANS_AN = re.compile(r"(?<!\d)(\d{1,2})(?:er)?\s+(%s)(?!\s+\d{4})" % "|".join(MOIS))
RE_EURO = re.compile(r"(?<!\d)(\d{1,3})(?:[,.]00)?\s*(?:€|euros?\b)")
RE_MAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]{2,}")
RE_TEL = re.compile(r"(?<!\d)0\s?\d(?:[\s.\-]?\d{2}){4}(?!\d)")
RE_CP_VILLE = re.compile(r"(?<!\d)(\d{5})(?!\d)[\s,]+([A-ZÀ-ÖØ-Þ][\w'À-ÿ\-]+(?:[\s\-][A-ZÀ-ÖØ-Þ]?[\w'À-ÿ\-]+){0,3})")

MOTS_MENTIONS = {
    "acces_parking": ["parking", "stationnement", "acces "],
    "modalites_paiement": ["cheque", "virement", "paiement", "reglement des engagement",
                           "helloasso"],
    "hors_delai_helloasso": ["helloasso"],
    "rappel_absence": ["absence", "absent"],
    "arbitrage": ["arbitre", "arbitrage"],
    "formule": ["poule", "elimination directe", "tableau"],
    "directoire_technique": ["directoire technique"],
    "controle_materiel": ["controle du materiel", "controle des armes",
                          "controle materiel", "verification du materiel"],
    "restauration": ["restauration", "buvette", "sandwich"],
    "recompenses": ["recompense", "podium", "protocole", "medaille"],
    "lien_engagement": ["extranet", "site du club", "site de la ffe", "site ffe",
                        "sur le site de la federation"],
    "remboursement": ["remboursement", "certificat medical"],
    "tenue_epreuves": ["tenue", "reglement en vigueur de la f.f.e",
                       "reglement en vigueur de la ffe"],
    "securite": ["securite", "en cas de vol", "sur les pistes"],
    "hebergement": ["hebergement", "office du tourisme", "hotel"],
    "resultats": ["resultats"],
}


def _sans_accent(t):
    return "".join(c for c in unicodedata.normalize("NFD", t or "")
                   if unicodedata.category(c) != "Mn").lower()


# --------------------------------------------------------------------------
# Extraction brute
# --------------------------------------------------------------------------
class ImportError_(Exception):
    pass


def extraire(nom_fichier, octets):
    """Retourne {'source', 'texte', 'lignes', 'tableaux'}.

    'tableaux' : liste de tableaux, chaque tableau étant une liste de lignes de
    cellules (chaînes). Les tableaux servent à retrouver des horaires que le
    texte à plat mélangerait.
    """
    nom = (nom_fichier or "").lower()
    if nom.endswith(".pdf"):
        return _extraire_pdf(octets)
    if nom.endswith(".docx"):
        return _extraire_docx(octets)
    if nom.endswith(".doc"):
        raise ImportError_(
            "Le format .doc (Word 97) n'est pas lisible directement. "
            "Enregistrer le fichier en .docx ou en PDF depuis Word, puis réimporter.")
    raise ImportError_("Format non pris en charge : %s (attendu .pdf ou .docx)."
                       % (nom_fichier or "?"))


def _extraire_pdf(octets):
    try:
        import pdfplumber
    except ImportError:
        raise ImportError_("Module pdfplumber manquant — pip install pdfplumber")
    import io
    textes, tableaux = [], []
    with pdfplumber.open(io.BytesIO(octets)) as pdf:
        for page in pdf.pages:
            textes.append(page.extract_text() or "")
            for tb in (page.extract_tables() or []):
                tableaux.append([[(c or "").strip() for c in ligne] for ligne in tb])
    texte = "\n".join(textes)
    return {"source": "pdf", "texte": texte,
            "lignes": [l.strip() for l in texte.splitlines() if l.strip()],
            "tableaux": tableaux}


def _extraire_docx(octets):
    try:
        import docx
    except ImportError:
        raise ImportError_("Module python-docx manquant — pip install python-docx")
    import io
    d = docx.Document(io.BytesIO(octets))
    lignes = [p.text.strip() for p in d.paragraphs if p.text.strip()]
    tableaux = []
    for t in d.tables:
        tb = []
        for r in t.rows:
            cellules = [c.text.strip() for c in r.cells]
            tb.append(cellules)
            lignes.append("  ".join(x for x in cellules if x))
        tableaux.append(tb)
    return {"source": "docx", "texte": "\n".join(lignes), "lignes": lignes,
            "tableaux": tableaux}


# --------------------------------------------------------------------------
# Reconnaissance élémentaire
# --------------------------------------------------------------------------
def _heures(t):
    """Toutes les heures d'une chaîne, au format HH:MM, dans l'ordre."""
    out = []
    for m in RE_HEURE.finditer(t or ""):
        h = int(m.group(1))
        mi = int(m.group(2) or 0)
        out.append("%02d:%02d" % (h, mi))
    return out


def _dates(t):
    """Toutes les dates d'une chaîne, au format AAAA-MM-JJ, dans l'ordre."""
    out = []
    for m in RE_DATE_TXT.finditer(_sans_accent(t or "")):
        j, mo, a = int(m.group(1)), MOIS[m.group(2)], int(m.group(3))
        out.append("%04d-%02d-%02d" % (a, mo, j))
    for m in RE_DATE_NUM.finditer(t or ""):
        j, mo, a = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= j <= 31:
            out.append("%04d-%02d-%02d" % (a, mo, j))
    return out


def annee_du_document(lignes):
    """Beaucoup de notes ecrivent « jusqu'au lundi 21 septembre » sans l'annee.
    On ne la complete que si UNE SEULE annee figure dans le document."""
    ans = set()
    for l in lignes:
        for d in _dates(l):
            ans.add(d[:4])
    return ans.pop() if len(ans) == 1 else None


def _dates_completees(t, annee):
    """Dates de la chaine, y compris celles sans annee si `annee` est fournie.
    Une date reduite au seul quantieme (« jeudi 24 ») n'est jamais completee :
    trop ambigue pour etre devinee."""
    out = list(_dates(t))
    if not annee:
        return out
    for m in RE_DATE_SANS_AN.finditer(_sans_accent(t or "")):
        j, mo = int(m.group(1)), MOIS[m.group(2)]
        d = "%s-%02d-%02d" % (annee, mo, j)
        if d not in out:
            out.append(d)
    return out


def _trouver(t, table):
    n = _sans_accent(t)
    for cle, mots in table:
        for mot in mots:
            if re.search(r"\b%s\b" % re.escape(_sans_accent(mot)), n):
                return cle
    return None


def _categorie(t):
    return _trouver(t, CATEGORIES)


def _categories(t):
    """Toutes les categories citees dans la chaine, dans l'ordre du referentiel."""
    n = _sans_accent(t)
    return [cle for cle, mots in CATEGORIES
            if any(re.search(r"\b%s\b" % re.escape(_sans_accent(m)), n) for m in mots)]


def _arme(t):
    return _trouver(t, ARMES)


def _genre(t):
    return _trouver(t, GENRES)


# --------------------------------------------------------------------------
# Détection des épreuves (catégorie + arme + 3 horaires sur une même ligne)
# --------------------------------------------------------------------------
def arme_globale(extrait):
    """Beaucoup de notes ne portent l'arme que dans le titre. Si UNE SEULE arme
    est citee dans tout le document, elle vaut pour les lignes qui n'en portent
    pas. Deux armes ou plus : on ne devine pas."""
    trouvees = set()
    n = _sans_accent(extrait["texte"])
    for cle, mots in ARMES:
        for mot in mots:
            if re.search(r"\b%s" % re.escape(_sans_accent(mot)), n):
                trouvees.add(cle)
    return trouvees.pop() if len(trouvees) == 1 else None


RE_DEUX_GENRES = re.compile(r"\b(h|hommes?|messieurs)\s*[/&+]\s*(f|d|dames?|femmes?)\b", re.I)


def detecter_epreuves(extrait):
    """Une epreuve n'est retenue que si la ligne porte une categorie ET trois
    horaires. L'arme vient de la ligne, ou du document s'il n'en cite qu'une.
    Deux horaires ou moins : la ligne est signalee comme non exploitee plutot
    que completee au juge.

    Une ligne qui ne contient qu'une date sert d'en-tete de journee : les
    epreuves qui suivent lui sont rattachees.
    """
    trouvees, non_exploitees, vues = [], [], set()
    globale = arme_globale(extrait)

    # Les tableaux sont une source SECONDAIRE : relus apres le texte, ils
    # heriteraient du dernier jour lu. Une epreuve deja trouvee dans le texte
    # (meme categorie, arme, genre, type et horaires) n'est donc pas recreee.
    sources = [(l, False) for l in extrait["lignes"]]
    for tb in extrait["tableaux"]:
        for ligne in tb:
            sources.append(("  ".join(c for c in ligne if c), True))

    vues_texte = set()
    jour_courant = ""
    for ligne, de_tableau in sources:
        h = _heures(ligne)
        d = _dates(ligne)
        # en-tete de journee : une date, pas d'horaire, ligne courte
        if d and not h and len(ligne) < 70:
            jour_courant = d[0]
            continue

        cat = _categorie(ligne)
        if not cat:
            continue
        arme, arme_deduite = _arme(ligne), False
        if not arme and globale:
            arme, arme_deduite = globale, True
        if not arme:
            if h:
                non_exploitees.append(ligne[:160])
            continue

        if len(h) < 3:
            if h:
                non_exploitees.append(ligne[:160])
            continue

        equipe = bool(re.search(r"\bequipe", _sans_accent(ligne)))
        deux = bool(RE_DEUX_GENRES.search(ligne))
        genres = ["H", "D"] if deux else [_genre(ligne) or "H"]
        typ = "E" if equipe else "I"
        for g in genres:
            cle = (cat, arme, g, tuple(h[:3]), jour_courant)
            sans_jour = (cat, arme, g, typ, tuple(h[:3]))
            if cle in vues or (de_tableau and sans_jour in vues_texte):
                continue
            vues.add(cle)
            if not de_tableau:
                vues_texte.add(sans_jour)
            trouvees.append({
                "categorie": cat, "arme": arme, "genre": g,
                "type": "E" if equipe else "I",
                "appel": h[0], "scratch": h[1], "debut": h[2],
                "tarif": None, "tarif_hors_delai": None, "effectif_prevu": None,
                "jour": jour_courant, "arme_deduite": arme_deduite,
                "extrait": ligne[:160]})
    return trouvees, non_exploitees


def detecter_tarifs(extrait, epreuves):
    """Un montant n'est rattaché à une épreuve que si la même ligne porte la
    catégorie. Les autres montants sont listés à part, pour affectation manuelle.
    """
    rattaches, orphelins = {}, []
    for ligne in extrait["lignes"]:
        montants = [int(m.group(1)) for m in RE_EURO.finditer(ligne)]
        if not montants:
            continue
        cats = _categories(ligne)
        equipe = bool(re.search(r"\bequipe", _sans_accent(ligne)))
        if cats and len(montants) == 1:
            # « M17, M20 et Seniors : 15 € » : un seul montant pour plusieurs
            # categories -> rattache a chacune.
            for cat in cats:
                rattaches.setdefault((cat, "E" if equipe else "I"), []).append(
                    (montants[0], ligne[:160]))
        else:
            orphelins.append((montants, ligne[:160]))
    return rattaches, orphelins


# --------------------------------------------------------------------------
# Détection globale
# --------------------------------------------------------------------------
def _det(champ, libelle, valeur, extrait_src, note="", a_verifier=False):
    """`a_verifier` : lecture heuristique (salle, club, responsable...). La
    detection est proposee DECOCHEE dans l'interface : jamais appliquee sans
    un clic de l'utilisateur."""
    return {"champ": champ, "libelle": libelle, "valeur": valeur,
            "extrait": (extrait_src or "")[:180], "note": note,
            "a_verifier": bool(a_verifier)}


A_VERIFIER = "À vérifier : lecture déduite de la mise en page."
RE_CLUB = re.compile(
    r"^(?:(?:cercle|club|societe|academie|association|amicale|union|salle d'armes)\b"
    r".{0,40}\bescrime\b.*|escrime\s+club\b.*|.{0,30}\bescrime\s+club\b.*)$")
RE_SALLE = re.compile(r"^(?:salle|gymnase|complexe|halle|palais des sports|dojo|"
                      r"centre sportif|espace)\b")
RE_NOM = re.compile(r"^(?:[A-ZÀ-Ö][a-zà-ÿ'\-]+|[A-ZÀ-Ö][A-ZÀ-Ö'\-]+)"
                    r"(?:\s+(?:[A-ZÀ-Ö][a-zà-ÿ'\-]+|[A-ZÀ-Ö][A-ZÀ-Ö'\-]+)){1,3}$")


def _segments(l):
    """Une ligne d'en-tete/pied « Club X · Titre » -> ['Club X', 'Titre']."""
    return [s.strip() for s in re.split(r"\s[·|•–—]\s|\s-\s", l) if s.strip()]


def detecter_lieu_organisateur(lignes):
    """Salle, adresse, club organisateur, responsable : propositions A VERIFIER.

    - salle : ligne qui suit un intitule « LIEU », sinon premiere ligne qui
      commence par Salle / Gymnase / Complexe... ;
    - adresse : ce qui precede le code postal sur la ligne CP + ville ;
    - club : segment d'en-tete ou de pied du type « Cercle d'Escrime de X »,
      le plus frequent (les en-tetes se repetent de page en page) ;
    - responsable : nom (2 a 4 mots capitalises) qui precede le telephone ou
      le courriel sur la meme ligne.
    """
    det = []
    salle = None
    for i, l in enumerate(lignes):
        if re.fullmatch(r"lieu\s*:?", _sans_accent(l).strip()) and i + 1 < len(lignes):
            salle = (lignes[i + 1], lignes[i + 1])
            break
    if salle is None:
        for l in lignes:
            if RE_SALLE.match(_sans_accent(l)) and not RE_CP_VILLE.search(l):
                salle = (l, l)
                break
    if salle:
        det.append(_det("lieu.salle", "Salle", salle[0].strip(" ,;:"), salle[1],
                        A_VERIFIER, True))

    for l in lignes:
        m = RE_CP_VILLE.search(l)
        if m:
            adr = l[:m.start()].strip(" ,;:-·")
            if adr and re.search(r"\d", adr):
                det.append(_det("lieu.adresse", "Adresse", adr, l, A_VERIFIER, True))
            break

    compte = {}
    for l in lignes:
        for seg in _segments(l):
            if len(seg) <= 70 and RE_CLUB.match(_sans_accent(seg)) \
                    and not _sans_accent(seg).startswith("salle d'armes"):
                compte.setdefault(seg, [0, l])[0] += 1
    if compte:
        club, (n, src) = max(compte.items(), key=lambda kv: kv[1][0])
        det.append(_det("organisateur.club", "Club organisateur", club, src,
                        A_VERIFIER, True))

    for l in lignes:
        m = RE_TEL.search(l) or RE_MAIL.search(l)
        if not m:
            continue
        avant = re.sub(r"^\s*(contact|responsable|renseignements)\s*:?\s*", "",
                       l[:m.start()], flags=re.I).strip(" ,;:-·|•–—")
        if RE_NOM.match(avant):
            det.append(_det("organisateur.contact", "Responsable", avant, l,
                            A_VERIFIER, True))
            break
    return det


def detecter(extrait):
    """Retourne {'detections': [...], 'epreuves': [...], 'mentions': {...},
    'non_exploite': [...], 'montants_orphelins': [...]}"""
    lignes = extrait["lignes"]
    texte_n = _sans_accent(extrait["texte"])
    det = []

    # --- Dates de la compétition -----------------------------------------
    toutes = []
    for l in lignes:
        for d in _dates(l):
            toutes.append((d, l))
    dates_comp = sorted({d for d, _ in toutes})
    def _est_hd(l):
        return "hors delai" in _sans_accent(l)

    def _cloture_ici(t):
        t = _sans_accent(t)
        return bool("clotur" in t or re.search(r"engagement[s]?\s+jusqu", t)
                    or ("engag" in t and "au plus tard" in t
                        and not re.search(r"paiement|regle|reglement|somme", t)))

    # Une phrase de cloture peut etre coupee en fin de ligne (« ...sur
    # l'extranet, au plus / tard le mercredi 30 decembre »). La ligne qui la
    # termine compte comme ligne de cloture si le motif n'apparait qu'en la
    # recollant a la precedente ; seules ses propres dates sont retenues.
    lignes_cloture = []
    for i, l in enumerate(lignes):
        prec = lignes[i - 1] if i else ""
        if _est_hd(l):
            continue
        if _cloture_ici(l) or (prec and not _est_hd(prec)
                               and _cloture_ici(prec + " " + l)
                               and not _cloture_ici(prec)):
            lignes_cloture.append(l)
    lignes_extranet = [l for l in lignes if "extranet" in _sans_accent(l)]
    lignes_hd = [l for l in lignes if "hors delai" in _sans_accent(l)]
    annee = annee_du_document(lignes)
    dates_cloture = sorted({d for l in lignes_cloture for d in _dates_completees(l, annee)})
    dates_hd = sorted({d for l in lignes_hd for d in _dates_completees(l, annee)})
    dates_ext = sorted({d for l in lignes_extranet for d in _dates_completees(l, annee)})

    # les dates de clôture / hors délai ne sont pas des dates de compétition
    exclues = set(dates_cloture) | set(dates_hd) | set(dates_ext)
    dates_epreuve = [d for d in dates_comp if d not in exclues]
    if dates_epreuve:
        src = [l for d, l in toutes if d == dates_epreuve[0]]
        det.append(_det("date_debut", "Date de début", dates_epreuve[0],
                        src[0] if src else ""))
        if len(dates_epreuve) > 1:
            src = [l for d, l in toutes if d == dates_epreuve[-1]]
            det.append(_det("date_fin", "Date de fin", dates_epreuve[-1],
                            src[0] if src else "",
                            "Plusieurs dates trouvées : %s" % ", ".join(dates_epreuve)))
    if dates_cloture:
        det.append(_det("cloture_annoncee", "Clôture annoncée", dates_cloture[0],
                        lignes_cloture[0] if lignes_cloture else ""))
    if dates_ext:
        det.append(_det("extranet_annonce", "Extranet retardataires annoncé", dates_ext[0],
                        lignes_extranet[0] if lignes_extranet else ""))
    if dates_hd:
        det.append(_det("hors_delai_annonce", "Limite hors délai annoncée",
                        dates_hd[-1], lignes_hd[0] if lignes_hd else ""))

    # --- Lieu -------------------------------------------------------------
    for l in lignes:
        m = RE_CP_VILLE.search(l)
        if m:
            det.append(_det("lieu.cp", "Code postal", m.group(1), l))
            det.append(_det("lieu.ville", "Ville", m.group(2).strip(), l))
            break

    # --- Contacts ---------------------------------------------------------
    for l in lignes:
        m = RE_MAIL.search(l)
        if m:
            det.append(_det("organisateur.email", "Courriel", m.group(0), l))
            break
    for l in lignes:
        m = RE_TEL.search(l)
        if m:
            det.append(_det("organisateur.tel", "Téléphone",
                            re.sub(r"[\s.\-]", " ", m.group(0)).strip(), l))
            break

    det += detecter_lieu_organisateur(lignes)

    # --- Niveau d'engagement ---------------------------------------------
    # Formulations courtes (« engagements par le club ») ou longues : « Les
    # engagements aux epreuves ... sont effectues par les clubs sur
    # l'extranet » — verbe d'action dans la meme phrase, jamais un verbe de
    # paiement (« regles par les clubs » parle d'argent, pas d'inscription).
    def _niveau(qui):
        court = r"(inscription|engagement)s?\s+par\s+%s" % qui
        long_ = (r"(inscription|engagement)s?\b[^.;]{0,90}?\b(sont|seront|est|sera)\s+"
                 r"(effectue|realise|fait|saisi|pris)e?s?\s+(en ligne\s+)?par\s+%s" % qui)
        m = re.search(court, texte_n) or re.search(long_, texte_n)
        return m
    m_l = _niveau(r"la\s+ligue")
    m_c = None if m_l else _niveau(r"(le|les)\s+clubs?")
    if m_l:
        det.append(_det("niveau_engagement", "Inscription par", "ligue",
                        _extrait_autour(lignes, "par la ligue")))
    elif m_c:
        det.append(_det("niveau_engagement", "Inscription par", "club",
                        _extrait_autour(lignes, "par le club")
                        or _extrait_autour(lignes, "par les clubs")))

    # --- Formule ----------------------------------------------------------
    if re.search(r"3e place|troisieme place", texte_n) and \
       not re.search(r"(3e place|troisieme place)[^.]{0,40}(ne se tire pas|pas tiree)", texte_n):
        det.append(_det("match_3e_place_individuel",
                        "Match pour la 3e place annoncé", True,
                        _extrait_autour(lignes, "3e place") or
                        _extrait_autour(lignes, "troisieme place"),
                        "À vérifier : s'applique-t-il à l'individuel ou aux équipes ?"))

    # --- Épreuves et tarifs ----------------------------------------------
    epreuves, non_exploitees = detecter_epreuves(extrait)
    rattaches, orphelins = detecter_tarifs(extrait, epreuves)
    for e in epreuves:
        cle = (e["categorie"], e["type"])
        if cle in rattaches and len(set(v for v, _ in rattaches[cle])) == 1:
            e["tarif"] = rattaches[cle][0][0]
        if dates_epreuve and not e["jour"]:
            e["jour"] = dates_epreuve[0]

    # --- Mentions ---------------------------------------------------------
    mentions = {}
    for cle, mots in MOTS_MENTIONS.items():
        mentions[cle] = any(m in texte_n for m in mots)
    mentions["lieu_adresse"] = any(RE_CP_VILLE.search(l) for l in lignes)
    mentions["contact_organisateur"] = bool(RE_MAIL.search(extrait["texte"]) or
                                            RE_TEL.search(extrait["texte"]))
    mentions["horaires"] = bool(epreuves)
    mentions["tarifs"] = bool(RE_EURO.search(extrait["texte"]))

    return {"detections": det, "epreuves": epreuves, "mentions": mentions,
            "non_exploite": non_exploitees,
            "montants_orphelins": [{"montants": m, "extrait": l} for m, l in orphelins],
            "nb_lignes": len(lignes)}


def _extrait_autour(lignes, motif):
    m = _sans_accent(motif)
    for l in lignes:
        if m in _sans_accent(l):
            return l[:180]
    return ""
