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


JOURS_SEM = "lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche"
_MOIS_RE = "|".join(MOIS)
# « Samedi 10 et Dimanche 11 octobre 2026 », « 5-6 decembre 2026 »,
# « 21 et 22 novembre 2026 » : deux dates partagent le mois et l'annee.
RE_DATE_GROUPE = re.compile(
    r"(?<!\d)(\d{1,2})(?:er)?\s*(?:et|-|–|&|au)\s*(?:(?:%s)\s+)?(\d{1,2})(?:er)?\s+(%s)\s+(\d{4})"
    % (JOURS_SEM, _MOIS_RE))


def _norm(t):
    """Texte sans accents, minuscule, apostrophes unifiees, mots recolles par
    l'extraction PDF separes : « avant lemercredi » -> « avant le mercredi »,
    « 22novembre » -> « 22 novembre »."""
    t = _sans_accent(t or "").replace("\u2019", "'").replace("\u2018", "'")
    t = re.sub(r"\b(le|au|du|ce)(%s)\b" % JOURS_SEM, r"\1 \2", t)
    t = re.sub(r"(\d)(%s)\b" % _MOIS_RE, r"\1 \2", t)
    return t


def _dates_pos(t, annee=None, deja_norm=False):
    """[(position, 'AAAA-MM-JJ')] dans le texte normalise, tries par position.
    Les dates sans annee ne sont completees que si `annee` est fournie."""
    n = t if deja_norm else _norm(t)
    out = {}
    for m in RE_DATE_TXT.finditer(n):
        out.setdefault("%04d-%02d-%02d" % (int(m.group(3)), MOIS[m.group(2)], int(m.group(1))),
                       m.start())
    for m in RE_DATE_GROUPE.finditer(n):
        mo, a = MOIS[m.group(3)], int(m.group(4))
        for k, g in ((m.start(1), 1), (m.start(2), 2)):
            j = int(m.group(g))
            if 1 <= j <= 31:
                out.setdefault("%04d-%02d-%02d" % (a, mo, j), k)
    for m in RE_DATE_NUM.finditer(n):
        j, mo, a = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= j <= 31:
            out.setdefault("%04d-%02d-%02d" % (a, mo, j), m.start())
    if annee:
        for m in RE_DATE_SANS_AN.finditer(n):
            out.setdefault("%s-%02d-%02d" % (annee, MOIS[m.group(2)], int(m.group(1))),
                           m.start())
    return sorted(((p, d) for d, p in out.items()))


def _dates(t):
    """Toutes les dates (avec annee) d'une chaîne, au format AAAA-MM-JJ, dans l'ordre."""
    return [d for _, d in _dates_pos(t)]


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
    return [d for _, d in _dates_pos(t, annee)]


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


def detecter_epreuves(extrait, annee=None):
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
        # en-tete « Samedi 5 decembre - Sabre » : annee completee si le
        # document n'en cite qu'une (regle de annee_du_document)
        d = _dates_completees(ligne, annee)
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
        if len(cats) == 1 and len(montants) == 2 and montants[1] == 3 * montants[0]:
            # ligne de tableau « M15 Sabre Hommes — individuel 10 € 30 € » :
            # droit d'engagement puis hors delai (x3, reglement I.E).
            cle = (cats[0], "E" if equipe else "I")
            rattaches.setdefault(cle, []).append((montants[0], ligne[:160]))
            rattaches.setdefault(cle + ("hd",), []).append((montants[1], ligne[:160]))
        elif cats and len(montants) == 1:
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
    r".{0,40}\b(?:escrime|armes)\b.*|escrime\s+club\b.*|.{0,30}\bescrime\s+club\b.*)$")
# « Organise par le Cercle des Armes de X », « 1. Organisateur : Societe d'Escrime de X »
RE_ORGANISE = re.compile(
    r"^\s*(?:\d+\s*[.)]\s*)?organis\w*\s*(?:par|:)\s*(?:(?:le|la|les)\s+|l['’]\s*)?"
    r"(.{3,70}?)\s*[.;]?\s*$", re.I)
RE_MOT_CLUB = re.compile(r"\b(?:cercle|club|societe|academie|association|amicale|union|"
                         r"escrime|armes|ce|se|ae)\b")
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
            adr = re.sub(r"^\s*(?:adresse|lieu)\s*:\s*", "", l[:m.start()],
                         flags=re.I).strip(" ,;:-·")
            if adr and re.search(r"\d", adr):
                det.append(_det("lieu.adresse", "Adresse", adr, l, A_VERIFIER, True))
            break

    explicite = None
    for l in lignes:
        m = re.match(r"^\s*club organisateur\s*:\s*(.{3,70}?)\s*$", l, re.I)
        if m:
            explicite = (m.group(1).strip(" ,;:."), l)
            break
    for l in ([] if explicite else lignes):
        m = RE_ORGANISE.match(l)
        if m and RE_MOT_CLUB.search(_sans_accent(m.group(1))) \
                and not re.search(r"\bligue\b|\bcomite\b", _sans_accent(m.group(1))):
            explicite = (m.group(1).strip(" ,;:"), l)
            break
    compte = {}
    for l in lignes:
        for seg in _segments(l):
            if len(seg) <= 70 and RE_CLUB.match(_sans_accent(seg)) \
                    and not _sans_accent(seg).startswith("salle d'armes"):
                compte.setdefault(seg, [0, l])[0] += 1
    if explicite:
        det.append(_det("organisateur.club", "Club organisateur", explicite[0],
                        explicite[1], A_VERIFIER, True))
    elif compte:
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


# --------------------------------------------------------------------------
# Quotas d'arbitrage annonces
# --------------------------------------------------------------------------
_NB = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4}
_N = r"(\d{1,2}|une?|deux|trois|quatre)"


def _nb(t):
    return int(t) if t.isdigit() else _NB[t]


def detecter_quotas(lignes):
    """Quotas d'arbitrage tels que la note les ANNONCE (pas ceux du reglement).

    -> None si rien de lisible, sinon {"individuel": [[arbitres, seuil], ...],
    "equipes": [[arbitres, seuil], ...], "base": "journee"|"competition"|None,
    "extraits": [...]}. `seuil` = plus petit nombre de tireurs (ou d'equipes)
    pour lequel la note demande ce nombre d'arbitres. Rien n'est deduit : une
    formulation non reconnue n'est pas lue."""
    ind, eq, extraits, base = [], [], [], set()
    n = len(lignes)
    for i in range(n):
        l = _norm(lignes[i])
        if "arbitr" not in l and "arbitr" not in (_norm(lignes[i - 1]) if i else ""):
            continue
        # une phrase coupee : on lit la ligne recollee a la suivante, mais on
        # ne garde que les constats qui COMMENCENT sur cette ligne
        fen = l + " " + (_norm(lignes[i + 1]) if i + 1 < n else "")
        trouves = []

        def ajoute(m, arb, seuil, unite):
            if m.start() >= len(l) or seuil < 1:
                return
            cible = eq if unite.startswith("equipe") else ind
            if [arb, seuil] not in cible:
                cible.append([arb, seuil])
                trouves.append(1)
        U = r"(tireu\w*|escrimeu\w*|engage\w*|equipes?)"
        # « 1 arbitre (inscrit) a partir de 4 tireurs », « 2 arbitres a partir de 8 »
        for m in re.finditer(_N + r"\s+arbitres?\b[^.;:]{0,25}?\b(?:a partir de|des|pour)\s+(\d{1,2})"
                             r"(?:\s+" + U + r")?", fen):
            if re.search(r"[:=>\u2192]\s*$", fen[:m.start()]):
                continue    # « ... : 1 arbitre » repond a la tranche precedente
            unite = m.group(3) or ("equipe" if re.search(r"equipe", fen[max(0, m.start()-60):m.start()])
                                   else "tireur")
            ajoute(m, _nb(m.group(1)), int(m.group(2)), unite)
        # « 4 a 8 tireurs : 1 arbitre », « de 4 a 8 tireurs engages -> 1 arbitre »,
        # « entre 4 et 8 tireurs ... un arbitre », « 1 ou 2 equipes -> 1 arbitre »
        for m in re.finditer(r"(?:entre\s+)?(\d{1,2})\s*(?:a|-|et|ou)\s*(\d{1,2})\s+" + U +
                             r"[^.;\d]{0,60}?(?:[:=>\u2192]|fourni\w*|present\w*)\s*" + _N +
                             r"\s+arbitres?", fen):
            if re.search(r"pas d|aucun", m.group(0)):
                continue
            ajoute(m, _nb(m.group(4)), int(m.group(1)), m.group(3))
        # « 9 tireurs et plus : 2 arbitres », « 4 tireurs engages dans une arme = 1 arbitre »
        for m in re.finditer(r"(\d{1,2})\s+" + U + r"(?:\s+et\s+(?:plus|au-?\s?dela))?[^.;\d]{0,60}?"
                             r"(?:[:=>\u2192]|fourni\w*|present\w*)\s*" + _N + r"\s+arbitres?", fen):
            if re.search(r"(?:\d\s*(?:a|-|et|ou)|entre)\s*$", fen[:m.start()]) \
                    or re.search(r"pas d|aucun", m.group(0)):
                continue    # borne haute d'une tranche « 4 a 8 tireurs »
            ajoute(m, _nb(m.group(3)), int(m.group(1)), m.group(2))
        # « 4 a 8 tireurs -> 1 arbitre ; 9 et plus -> 2 arbitres » : tranche
        # sans unite repetee, qui reprend celle de la tranche precedente
        for m in re.finditer(r"[;,]\s*(\d{1,2})\s+et\s+(?:plus|au-?\s?dela)\s*[:=>\u2192]\s*" + _N +
                             r"\s+arbitres?", fen):
            us = re.findall(U, fen[:m.start()])
            ajoute(m, _nb(m.group(2)), int(m.group(1)), us[-1] if us else "tireur")
        if trouves:
            extraits.append(lignes[i][:180])
        # base de calcul : la phrase peut etre coupee (« pour la duree /
        # entiere de la competition ») -> lue sur la fenetre de deux lignes
        if re.search(r"duree\s+entiere|toute la duree|duree de la competition|"
                     r"l'ensemble de la competition|tout le week-?end", fen):
            base.add("competition")
        if re.search(r"par journee|sur la journee|l'ensemble de la journee|toutes? la journee|"
                     r"par jour\b|journee de competition|meme journee", fen):
            base.add("journee")
    if not ind and not eq:
        return None
    return {"individuel": sorted(ind, key=lambda x: (x[1], x[0])),
            "equipes": sorted(eq, key=lambda x: (x[1], x[0])),
            "base": "journee" if "journee" in base else ("competition" if base else None),
            "extraits": extraits[:4]}


def texte_quotas(q):
    """Resume lisible des quotas annonces (pour l'ecran d'import)."""
    def f(lst, u):
        return ", ".join("%d arbitre%s dès %d %s" % (a, "s" if a > 1 else "", s, u)
                         for a, s in lst)
    parts = [x for x in (f(q.get("individuel") or [], "tireurs"),
                         f(q.get("equipes") or [], "équipes")) if x]
    b = {"journee": "par journée", "competition": "sur la durée de la compétition"}.get(q.get("base"))
    return " ; ".join(parts) + (" (%s)" % b if b else "")


def detecter(extrait):
    """Retourne {'detections': [...], 'epreuves': [...], 'mentions': {...},
    'non_exploite': [...], 'montants_orphelins': [...]}"""
    lignes = extrait["lignes"]
    texte_n = _sans_accent(extrait["texte"])
    det = []

    # --- Dates de la compétition -----------------------------------------
    toutes = []
    for l in lignes:
        # « La liste des arbitres retenus sera communiquee le jeudi 10 decembre »
        # n'est pas une date de competition.
        if re.search(r"communiqu|arbitres? retenus", _norm(l)):
            continue
        for d in _dates(l):
            toutes.append((d, l))
    dates_comp = sorted({d for d, _ in toutes})
    def _est_hd(l):
        return "hors delai" in _sans_accent(l)

    annee = annee_du_document(lignes)

    def _date_apres(motif, exclus, i):
        """Cherche `motif` dans la ligne i recollee a la suivante (les phrases
        sont souvent coupees : « ...au plus / tard le mercredi 4 novembre »,
        « jusqu'au mercredi 30 / septembre 2026 »). Retient la PREMIERE date
        qui suit le motif de pres (40 caracteres), si rien entre les deux ne
        parle d'autre chose (`exclus`). -> (date, extrait) ou None."""
        l = _norm(lignes[i])
        suite = _norm(lignes[i + 1]) if i + 1 < len(lignes) else ""
        fen = l + " " + suite
        for m in re.finditer(motif, fen):
            if m.start() >= len(l):          # motif propre a la ligne suivante
                break
            avant = fen[max(0, m.start() - 20):m.start()]
            for p, d in _dates_pos(fen, annee, deja_norm=True):
                if p < m.end() - 1:
                    continue
                if p - m.end() > 40:
                    break
                entre = fen[m.start():p]
                if re.search(exclus, entre) or re.search(r"au-?\s?dela", avant):
                    break
                return d, (lignes[i] + " " + (lignes[i + 1] if suite else ""))[:180]
        return None

    # Cloture : « cloture », « date limite », « engagements jusqu'au », ou une
    # phrase d'inscription/engagement suivie de « au plus tard », « avant (le) »,
    # « jusqu'au ». Jamais une phrase de retard, de hors delai ou de paiement.
    MOTIF_CLOTURE = (r"clotur\w*|date\s+limite|engagements?\s+jusqu|"
                     r"(?:inscri|engag)[^.]{0,120}?(?:au plus tard(?: le)?|avant(?: le)?|jusqu'?au)")
    EXCLUS_CLOTURE = (r"hors delai|tardiv|retardataire|ouvert|possible|pourra|"
                      r"paiement|regl|somme|arbitre")
    # Extranet retardataires : « l'extranet reste/restera ouvert », « retardataires »,
    # « inscription tardive », « pourra s'inscrire jusqu'au ». Le mot « extranet »
    # seul (lieu d'inscription) ne suffit pas.
    MOTIF_EXT = (r"extranet[^.]{0,40}?ouvert\w*(?:[^.]{0,20}?jusqu'?au)?|"
                 r"(?:inscription|engagement)s?\s+tardives?[^.]{0,30}?jusqu'?au|"
                 r"pourra s'inscrire jusqu'?au|retardataires?[^.]{0,20}?jusqu'?au")
    EXCLUS_EXT = r"hors delai|clotur"

    lignes_cloture, dates_cloture, lignes_extranet, dates_ext = [], [], [], []
    for i in range(len(lignes)):
        if not _est_hd(lignes[i]):
            c = _date_apres(MOTIF_CLOTURE, EXCLUS_CLOTURE, i)
            if c and c[0] not in dates_cloture:
                dates_cloture.append(c[0]); lignes_cloture.append(c[1])
        e = _date_apres(MOTIF_EXT, EXCLUS_EXT, i)
        if e and e[0] not in dates_ext:
            dates_ext.append(e[0]); lignes_extranet.append(e[1])
    lignes_hd = [l for l in lignes if "hors delai" in _sans_accent(l)]
    dates_hd = sorted({d for l in lignes_hd for d in _dates_completees(l, annee)})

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
    # Les adresses de la Ligue / CRA / FFE citees dans la note (demande
    # d'arbitre departemental, hors delai...) ne sont pas celles du club.
    institution = re.compile(r"@(?:escrime-grandest\.fr|ffescrime\.fr|[\w.-]*lrege[\w.-]*|"
                             r"[\w.-]*crege[\w.-]*)$|^(?:arbitrage|organisateurs)@", re.I)
    for l in lignes:
        m = next((x for x in RE_MAIL.finditer(l) if not institution.search(x.group(0))), None)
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
        # « ...sont effectuees par », « se feront par », « doivent etre
        # enregistres par ». Jamais un verbe de paiement (« regles par »).
        long_ = (r"(inscription|engagement)s?\b[^.;]{0,90}?\b(?:se\s+fer[oa]nt|se\s+font|"
                 r"(?:sont|seront|est|sera|doivent\s+etre|devront\s+etre)\s+"
                 r"(?:effectue|realise|fait|saisi|pris|enregistre)e?s?)\s+"
                 r"(?:en ligne\s+)?par\s+%s" % qui)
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
    else:
        # Formulation implicite : « inscriptions enregistrees en ligne sur le
        # serveur de la FFE / sur l'extranet » -> le club inscrit ses tireurs.
        # Deduction : proposee a verifier, jamais appliquee d'office.
        tn = _norm(extrait["texte"])
        serveur = r"sur\s+(?:l'\s?extranet|le serveur de la ffe|le site de la ffe|le site federal)"
        m_i = re.search(r"(?:(inscription|engagement)s?\b[^.;]{0,80}?\b(?:enregistre|effectue|saisi|"
                        r"fait|faite|parvenir)\w*|enregistrement des (?:inscription|engagement)s)"
                        r"\s+(?:en ligne\s+)?" + serveur, tn)
        if m_i and not re.search(r"\bligue\b", m_i.group(0)):
            det.append(_det("niveau_engagement", "Inscription par", "club",
                            m_i.group(0), "Déduit de l'inscription en ligne sur le serveur "
                            "de la FFE : à confirmer.", True))

    # --- Quotas d'arbitrage annonces -------------------------------------
    q = detecter_quotas(lignes)
    if q:
        d = _det("arbitrage_annonce", "Quotas d'arbitrage annoncés", q,
                 " / ".join(q["extraits"]), "Comparés au barème du règlement lors du contrôle.")
        d["affichage"] = texte_quotas(q)
        det.append(d)

    # --- Formule ----------------------------------------------------------
    if re.search(r"3e place|troisieme place", texte_n) and \
       not re.search(r"(3e place|troisieme place)[^.]{0,40}(ne se tire pas|pas tiree)", texte_n):
        det.append(_det("match_3e_place_individuel",
                        "Match pour la 3e place annoncé", True,
                        _extrait_autour(lignes, "3e place") or
                        _extrait_autour(lignes, "troisieme place"),
                        "À vérifier : s'applique-t-il à l'individuel ou aux équipes ?"))

    # --- Épreuves et tarifs ----------------------------------------------
    epreuves, non_exploitees = detecter_epreuves(extrait, annee_du_document(lignes))
    rattaches, orphelins = detecter_tarifs(extrait, epreuves)
    for e in epreuves:
        cle = (e["categorie"], e["type"])
        if cle in rattaches and len(set(v for v, _ in rattaches[cle])) == 1:
            e["tarif"] = rattaches[cle][0][0]
        hd = rattaches.get(cle + ("hd",))
        if hd and len(set(v for v, _ in hd)) == 1:
            e["tarif_hors_delai"] = hd[0][0]
        if dates_epreuve and not e["jour"]:
            e["jour"] = dates_epreuve[0]

    # --- Mentions ---------------------------------------------------------
    mentions = {}
    # un titre de section n'est pas une rubrique : « Cadre technique et
    # securite » (note produite par NotesOrga) ne vaut pas mention securite
    texte_mentions = re.sub(r"\d*\.?\s*cadre technique et securite", " ", texte_n)
    for cle, mots in MOTS_MENTIONS.items():
        mentions[cle] = any(m in texte_mentions for m in mots)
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
