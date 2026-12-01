"""
core/parser.py
Parsing des fichiers XML Engarde et construction des structures de données.
Indépendant de tout type de compétition.
"""

import datetime
import unicodedata
from collections import defaultdict
from .config import JOURS_SEMAINE


# ── Helpers dates

def parse_date_key(d):
    try:
        j, m, a = d.split(".")
        return (int(a), int(m), int(j))
    except Exception:
        return (0, 0, 0)


def date_avec_jour(d):
    try:
        j, m, a = d.split(".")
        dt = datetime.date(int(a), int(m), int(j))
        return f"{JOURS_SEMAINE[dt.weekday()]} {d}"
    except Exception:
        pass
    try:
        # Format ISO : 2026-05-16
        a, m, j = d.split("-")
        dt = datetime.date(int(a), int(m), int(j))
        return f"{JOURS_SEMAINE[dt.weekday()]} {j.zfill(2)}.{m.zfill(2)}.{a}"
    except Exception:
        return d


# ── Parsing XML

class ParseError(ValueError):
    """Erreur de parsing XML Engarde avec message lisible."""
    pass


def parse_xml(content_bytes, filename=""):
    """
    Parse un fichier XML Engarde.
    Retourne (meta, tireurs, arbitres).
    Lève ParseError avec un message lisible si le fichier est invalide.
    """
    import xml.etree.ElementTree as ET

    # ── Parsing XML brut
    try:
        root = ET.fromstring(content_bytes)
    except ET.ParseError as exc:
        raise ParseError(
            f"Fichier XML invalide ou corrompu — impossible de le lire. "
            f"Vérifiez qu'il provient bien d'Engarde. Détail : {exc}"
        ) from exc

    # ── Vérification de la balise racine
    # Engarde exporte soit la competition elle-meme (<CompetitionIndividuelle>),
    # soit sa base d'engages (<BaseCompetitionIndividuelle>) : meme structure,
    # memes attributs. Les deux familles sont acceptees.
    # ParEquipes : export des épreuves par équipes (Type="E"), même structure
    # que les épreuves individuelles, les équipes sont portées par Tireur@Equipe.
    _RACINES = {"CompetitionIndividuelle", "CompetitionEquipe",
                "CompetitionParEquipes", "CompetitionSynchrone",
                "Competition", "Epreuve"}
    BALISES_ENGARDE = _RACINES | {"Base" + b for b in _RACINES}
    if root.tag not in BALISES_ENGARDE:
        raise ParseError(
            f"Ce fichier n'est pas un export Engarde reconnu "
            f"(balise racine : <{root.tag}>). "
            f"Format attendu : <CompetitionIndividuelle> ou <CompetitionEquipe>."
        )

    ARME = {"F": "Fleuret", "E": "Épée", "S": "Sabre"}
    SEXE = {"M": "Hommes", "F": "Dames", "MF": "Mixte"}

    def g(node, k, default=""):
        return node.attrib.get(k, default)

    # ── Validation des champs obligatoires
    arme_code = g(root, "Arme", "")
    sexe_code = g(root, "Sexe", "")
    categorie = g(root, "Categorie", "").strip().upper()
    date_val  = g(root, "DateDebut") or g(root, "Date")

    erreurs = []
    if not arme_code:
        erreurs.append("arme manquante (attribut 'Arme')")
    elif arme_code not in ARME:
        erreurs.append(f"arme inconnue : '{arme_code}' (valeurs attendues : F, E, S)")
    if not sexe_code:
        erreurs.append("sexe manquant (attribut 'Sexe')")
    elif sexe_code not in SEXE:
        erreurs.append(f"sexe inconnu : '{sexe_code}' (valeurs attendues : M, F, MF)")
    if not categorie:
        erreurs.append("catégorie manquante (attribut 'Categorie')")
    if not date_val:
        erreurs.append("date manquante (attributs 'DateDebut' ou 'Date')")

    if erreurs:
        raise ParseError(
            f"Fichier Engarde incomplet — champ(s) manquant(s) : "
            + " ; ".join(erreurs) + "."
        )

    meta = {
        "arme":        arme_code,
        "arme_label":  ARME[arme_code],
        "categorie":   categorie,
        "sexe":        sexe_code,
        "sexe_label":  SEXE[sexe_code],
        "titre":       g(root, "TitreLong") or f"{categorie} {ARME[arme_code]} {SEXE[sexe_code]}",
        "date":        g(root, "Date"),
        "date_debut":  g(root, "DateDebut") or g(root, "Date"),
        "date_fin":    g(root, "DateFin")   or g(root, "Date"),
        "id":          g(root, "ID"),
        "type":        g(root, "Type", "I"),   # I=individuel, E=équipe
        "filename":    filename,
    }

    # ── Tireurs
    tireurs = []
    for t in root.iter("Tireur"):
        nom = g(t, "Nom", "").strip()
        if not nom:
            continue  # ignorer les nœuds Tireur vides
        tireurs.append({
            "nom":       nom,
            "prenom":    g(t, "Prenom"),
            "licence":   g(t, "Licence"),
            "club":      g(t, "Club"),
            "equipe":    g(t, "Equipe"),
            "region":    g(t, "Region"),
            "ligue":     g(t, "Ligue"),
            "dept":      g(t, "Departement"),
            "sexe":      g(t, "Sexe"),
            "naissance": g(t, "DateNaissance"),
        })

    if not tireurs:
        raise ParseError(
            f"Aucun tireur trouvé dans ce fichier. "
            f"Vérifiez que l'export Engarde contient bien les participants "
            f"(catégorie : {categorie}, arme : {ARME[arme_code]})."
        )

    # ── Arbitres (optionnels — pas d'erreur si absent)
    arbitres = []
    for a in root.iter("Arbitre"):
        arbitres.append({
            "nom":       g(a, "Nom"),
            "prenom":    g(a, "Prenom"),
            "licence":   g(a, "Licence"),
            "club":      g(a, "Club"),
            "region":    g(a, "Region"),
            "ligue":     g(a, "Ligue"),
            "dept":      g(a, "Departement"),
            "categorie": g(a, "Categorie"),
        })

    return meta, tireurs, arbitres


# ── Arbitres exportes a part (EngardeArbitres.txt)

# Niveaux d'arbitrage reconnus par le bareme (core/config.py : BAREME_ARBITRES).
NIVEAUX_ARBITRE = {"FT", "FD", "T", "D", "FR", "R", "FN", "N", "I"}

# Libelles longs rencontres dans les exports -> code du bareme.
_NIVEAU_ALIAS = {
    "FORMATION TERRITORIALE": "FT",
    "FORMATION TERRITORIAL": "FT",
    "TERRITORIAL": "T",
    "TERRITORIALE": "T",
    "FORMATION REGIONALE": "FR",
    "FORMATION REGIONAL": "FR",
    "REGIONAL": "R",
    "REGIONALE": "R",
    "FORMATION NATIONALE": "FN",
    "FORMATION NATIONAL": "FN",
    "NATIONAL": "N",
    "NATIONALE": "N",
    "INTERNATIONAL": "I",
    "INTERNATIONALE": "I",
}


def normaliser_niveau_arbitre(valeur):
    """
    Ramene un niveau d'arbitrage a un code du bareme (FT, D, R, N...).
    Retourne (code, reconnu). Si non reconnu, code = valeur brute nettoyee
    et reconnu = False : l'appelant doit le signaler, jamais le passer a 0 en silence.
    """
    brut = (valeur or "").strip()
    if not brut:
        return "", False
    haut = brut.upper()
    if haut in NIVEAUX_ARBITRE:
        return haut, True
    sans_accent = "".join(
        c for c in unicodedata.normalize("NFD", haut)
        if unicodedata.category(c) != "Mn"
    )
    if sans_accent in _NIVEAU_ALIAS:
        return _NIVEAU_ALIAS[sans_accent], True
    return brut, False


def parse_arbitres_txt(content_bytes, filename=""):
    """
    Lit un EngardeArbitres.txt (CSV ';' avec ligne d'en-tete).

    En-tete de reference :
      nom;prenom;sexe;categorie;club;ligue;nation;date_nais;licence_fie;licence;

    Les colonnes sont lues PAR NOM d'en-tete, jamais par position : un export
    qui ajoute ou deplace une colonne ne doit pas decaler les donnees en silence.

    Retourne (arbitres, avertissements) au meme format que les <Arbitre> du XML.
    """
    if isinstance(content_bytes, bytes):
        for enc in ("utf-8-sig", "cp1252", "iso-8859-1"):
            try:
                texte = content_bytes.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            raise ParseError(f"{filename} — encodage illisible.")
    else:
        texte = content_bytes
    texte = texte.lstrip("\ufeff")

    lignes = [l for l in texte.splitlines() if l.strip(";").strip()]
    if not lignes:
        return [], []

    entete = [c.strip().lower() for c in lignes[0].split(";")]
    if "nom" not in entete:
        raise ParseError(
            f"{filename} — en-tete inattendue : colonne 'nom' absente "
            f"(colonnes lues : {', '.join(c for c in entete if c) or 'aucune'})."
        )

    def col(ligne, nom):
        if nom not in entete:
            return ""
        i = entete.index(nom)
        return ligne[i].strip() if i < len(ligne) else ""

    arbitres, avertissements = [], []
    for brut in lignes[1:]:
        ligne = brut.split(";")
        nom = col(ligne, "nom")
        if not nom:
            continue
        niveau, reconnu = normaliser_niveau_arbitre(col(ligne, "categorie"))
        if niveau and not reconnu:
            avertissements.append(
                f"{filename} — niveau d'arbitrage non reconnu : "
                f"'{niveau}' ({nom}). Indemnite non calculee."
            )
        arbitres.append({
            "nom":       nom,
            "prenom":    col(ligne, "prenom"),
            "licence":   col(ligne, "licence"),
            "club":      col(ligne, "club"),
            "region":    col(ligne, "ligue"),   # pas de colonne 'region' dans ce format
            "ligue":     col(ligne, "ligue"),
            "dept":      "",
            "categorie": niveau,
        })
    return arbitres, avertissements


# ── Construction des données agrégées

def appliquer_corrections_excel(arbitres_all, arbitres_excel):
    """Applique l'Excel rechargé : club corrigé, arbitres « Libéré » retirés.
    Rapprochement par jour et licence (zéros de tête ignorés)."""
    def _lic(x):
        return str(x or "").strip().lstrip("0")
    corriges = []
    for a in arbitres_all:
        for e in arbitres_excel:
            if (e["statut"] != "Libéré" and e["jour"] in str(a.get("date_source", ""))
                    and _lic(e["licence"]) == _lic(a.get("licence"))):
                corriges.append({**a, "club": e["club"]})
                break
    return corriges


def construire_donnees(fichiers_list, cat_map_indiv, cat_map_equipe, par_arme=False,
                       arbitres_manuels=None, arbitres_excel=None):
    """
    Agrège les données de tous les fichiers XML.

    Paramètres :
      fichiers_list  : [(meta, tireurs, arbitres), ...]
      cat_map_indiv  : {cat_xml: cat_key} pour individuel
      cat_map_equipe : {cat_xml: cat_key} pour équipe
      par_arme       : si True, la cat_key devient "CAT|ARME" (ex: "M9|F")

    Retourne :
      groupes_indiv   : {date: {cat: {club: {"H": n, "D": n}}}}
      groupes_equipe  : {date: {cat: {club: {"equipes": set, "tireurs_H": n, "tireurs_D": n}}}}
      arbitres_all    : [arbitre enrichi avec date_source]
      titre           : str (premier TitreLong trouvé)
      ligue_info      : {club: {region, ligue, dept}}
      plage_dates     : str formatée (ex: "samedi 30.03.2024 au dimanche 31.03.2024")
      dates_ordonnees : [date_str, ...] triées
    """
    groupes_indiv  = defaultdict(lambda: defaultdict(
        lambda: defaultdict(lambda: {"H": 0, "D": 0})
    ))
    groupes_equipe = defaultdict(lambda: defaultdict(
        lambda: defaultdict(lambda: {"equipes": set(), "tireurs_H": 0, "tireurs_D": 0})
    ))

    ligue_info   = {}
    arbitres_all = []
    titre        = ""
    toutes_dates = set()

    for meta, tireurs, arbitres in fichiers_list:
        if not titre and meta.get("titre"):
            titre = meta["titre"]

        cat_raw   = meta["categorie"].upper()
        type_comp = meta["type"]
        date_src  = meta.get("date_debut") or meta.get("date", "")

        if date_src:
            toutes_dates.add(date_src)

        # Choisir le mapping selon le type
        cat_key = (cat_map_equipe if type_comp == "E" else cat_map_indiv).get(cat_raw)
        if cat_key is None:
            continue

        # Mode par arme : enrichir la clé avec l'arme (ex: "M9|F")
        if par_arme:
            arme_code = meta.get("arme", "?")
            cat_key = f"{cat_key}|{arme_code}"

        for t in tireurs:
            club  = t["club"].strip()
            sexe  = "H" if t["sexe"].upper() == "M" else "D"
            equipe = t["equipe"].strip()

            if club not in ligue_info:
                ligue_info[club] = {
                    "region": t["region"],
                    "ligue":  t["ligue"],
                    "dept":   t["dept"],
                }

            if type_comp == "E":
                g = groupes_equipe[date_src][cat_key][club]
                if equipe:
                    g["equipes"].add(equipe)
                # Détecter si l'épreuve est mixte (sexe MF au niveau du fichier)
                sexe_epreuve = meta.get("sexe", "").upper()
                if sexe_epreuve == "MF":
                    g["mixte"] = True
                    g["tireurs_MX"] = g.get("tireurs_MX", 0) + 1
                elif sexe == "H":
                    g["tireurs_H"] += 1
                else:
                    g["tireurs_D"] += 1
            else:
                g = groupes_indiv[date_src][cat_key][club]
                g[sexe] += 1

        for a in arbitres:
            club = a["club"].strip()
            arbitres_all.append({
                **a,
                "arme":        meta.get("arme", "?"),
                "arme_label":  meta.get("arme_label", "?"),
                "cat_comp":    cat_raw,
                "type_comp":   type_comp,
                "date_source": date_src,
            })
            if club not in ligue_info:
                ligue_info[club] = {
                    "region": a["region"],
                    "ligue":  a["ligue"],
                    "dept":   a["dept"],
                }

    # Arbitres saisis à la main : liste séparée par session, rattachée à un jour
    # d'épreuve existant. Ajoutés après les XML : le dédoublonnage par licence
    # (REGLES.md §9) garde la version XML si la licence existe déjà ce jour-là.
    cles_xml = {(a.get("licence", "").strip(), a.get("date_source", ""))
                for a in arbitres_all}
    for a in (arbitres_manuels or []):
        if (a.get("licence", "").strip(), a.get("date_source", "")) in cles_xml:
            continue  # déjà présent dans les XML ce jour-là : compté une seule fois
        arbitres_all.append({
            **a,
            "arme":        "?",
            "arme_label":  "?",
            "cat_comp":    "",
            "type_comp":   "",
        })

    if arbitres_excel is not None:
        arbitres_all = appliquer_corrections_excel(arbitres_all, arbitres_excel)

    dates_ordonnees = sorted(toutes_dates, key=parse_date_key)

    if dates_ordonnees:
        d_min, d_max = dates_ordonnees[0], dates_ordonnees[-1]
        plage_dates = (
            date_avec_jour(d_min) if d_min == d_max
            else f"{date_avec_jour(d_min)} au {date_avec_jour(d_max)}"
        )
    else:
        plage_dates = ""

    return (groupes_indiv, groupes_equipe, arbitres_all,
            titre, ligue_info, plage_dates, dates_ordonnees)


def detecter_arbitres_tireurs(fichiers_list, arbitres_all):
    """
    Arbitres également tireurs LE MÊME JOUR (REGLES.md §10).
    Croisement licence + date de début d'épreuve : un arbitre du samedi
    qui tire le dimanche n'est pas signalé.
    Retourne [(licence, tireur, arbitre, date), ...] trié par club, un seul
    élément par (licence, date).
    """
    tireurs_jour = {}
    for meta, tireurs, _ in fichiers_list:
        date_src = meta.get("date_debut") or meta.get("date", "")
        for t in tireurs:
            lic = t.get("licence", "").strip()
            if lic:
                tireurs_jour.setdefault((lic, date_src), t)
    res, vus = [], set()
    for a in arbitres_all:
        cle = (a.get("licence", "").strip(), a.get("date_source", ""))
        if cle[0] and cle in tireurs_jour and cle not in vus:
            vus.add(cle)
            res.append((cle[0], tireurs_jour[cle], a, cle[1]))
    res.sort(key=lambda x: (x[1].get("club", ""), x[3]))
    return res
