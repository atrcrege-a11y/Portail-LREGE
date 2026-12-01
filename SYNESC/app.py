"""
app.py
Point d'entrée Flask — routes uniquement.
Toute la logique métier est dans core/ et competitions/.
"""

import io
import os
import re
import uuid
import unicodedata
import zipfile
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_file, session

from core.config import APP_NAME, APP_VERSION, APP_RELEASE_DATE, CHANGELOG
from core.parser import parse_xml, parse_arbitres_txt, ParseError
from core import sessions_store, store_persist
from competitions import get_competition, COMPETITIONS_META

app = Flask(__name__)
app.secret_key = "lrege-synesc-secret-2025"
app.config["MAX_CONTENT_LENGTH"] = 32 * 1024 * 1024

# ── Store en mémoire par session (persisté sur disque, voir core/store_persist.py)
_store = store_persist.charger()
_manuels = store_persist.charger_manuels()  # arbitres saisis à la main, par sid

def get_store():
    sid = session.get("sid")
    if not sid:
        sid = str(uuid.uuid4())
        session["sid"] = sid
    return _store.setdefault(sid, [])


def get_manuels():
    """Arbitres saisis à la main pour la session courante."""
    get_store()  # garantit un sid
    return _manuels.setdefault(session["sid"], [])


# ── Excel modifié chargé via « Excel → Mail » : un fichier par sid dans sessions/
#    (persisté comme _store, pour rester cohérent avec arbitres_statuts du cookie)
_EXCEL_ARB_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), "sessions"))


def _chemin_excel_arb():
    sid = session.get("sid")
    if not sid or not re.fullmatch(r"[0-9a-f-]{36}", sid):
        return None
    return os.path.join(_EXCEL_ARB_DIR, f"_excel_arbitres_{sid}.xlsx")


def _lire_arbitres_excel():
    """Arbitres de l'Excel rechargé et sauvegardé pour la session (club, licence,
    jour, statut). None si aucun Excel rechargé."""
    import openpyxl
    chemin = _chemin_excel_arb()
    if not chemin or not os.path.isfile(chemin):
        return None
    wb = openpyxl.load_workbook(chemin, data_only=True)
    if "Arbitres" not in wb.sheetnames:
        return None
    arbitres, jour = [], ""
    for row in wb["Arbitres"].iter_rows(values_only=True):
        v0 = str(row[0] or "").strip()
        if not v0 or v0 == "Club":
            continue
        if "arbitres du" in v0.lower() or "arbitres —" in v0.lower():
            m = re.search(r"\d{2}\.\d{2}\.\d{4}", v0)
            jour = m.group(0) if m else ""
            continue
        if "tireur" in v0.lower():
            break
        if jour and row[1]:
            arbitres.append({"jour": jour, "club": v0,
                             "licence": str(row[2] or "").strip(),
                             "statut": str(row[6] or "Retenu").strip()})
    return arbitres


def _supprimer_excel_arb():
    chemin = _chemin_excel_arb()
    if chemin and os.path.isfile(chemin):
        os.remove(chemin)


# ── Routes principales

@app.route("/")
def index():
    return render_template("index.html",
                           app_name=APP_NAME,
                           version=APP_VERSION,
                           release_date=APP_RELEASE_DATE,
                           competitions=COMPETITIONS_META)


@app.route("/api/version")
def api_version():
    return jsonify({
        "version":   APP_VERSION,
        "date":      APP_RELEASE_DATE,
        "app_name":  APP_NAME,
        "changelog": CHANGELOG,
    })


# ── Upload

ARME_LABEL = {"F": "Fleuret", "E": "Épée", "S": "Sabre"}
SEXE_LABEL = {"M": "Hommes", "F": "Dames"}
TYPE_LABEL = {"I": "Individuel", "E": "Équipe"}


def _meta_to_dict(meta, tireurs, arbitres):
    return {
        "uid":        meta.get("uid", ""),
        "arme":       ARME_LABEL.get(meta["arme"], meta["arme"]),
        "categorie":  meta["categorie"],
        "sexe":       SEXE_LABEL.get(meta["sexe"], meta["sexe"]),
        "type":       TYPE_LABEL.get(meta["type"], meta["type"]),
        "nb_tireurs": len(tireurs),
        "nb_arbitres":len(arbitres),
        "date":       meta["date"],
        "date_debut": meta.get("date_debut", ""),
        "date_fin":   meta.get("date_fin", ""),
        "titre":      meta["titre"],
        "titre_long": meta["titre"].strip(),
        "id":         meta["id"],
        "filename":   meta["filename"],
    }


def _process_xml(content, filename, store, errors, arbitres_sup=None):
    """Parse un XML et l'ajoute au store. Retourne le dict ajouté ou None.

    arbitres_sup : arbitres lus hors XML (EngardeArbitres.txt du ZIP).
    Le XML fait foi : un arbitre du TXT n'est ajouté que si sa licence
    (à défaut nom+prénom) n'est pas déjà présente dans le XML.
    """
    try:
        meta, tireurs, arbitres = parse_xml(content, filename)
        if arbitres_sup:
            def _cle(a):
                lic = (a.get("licence") or "").strip()
                if lic:
                    return ("L", lic)
                return ("N", (a.get("nom") or "").strip().upper(),
                        (a.get("prenom") or "").strip().upper())
            deja = {_cle(a) for a in arbitres}
            for a in arbitres_sup:
                if _cle(a) not in deja:
                    arbitres.append(dict(a))
                    deja.add(_cle(a))
        # Dédoublonnage uid unique
        if any(s[0].get("uid") and
               s[0]["id"] == meta["id"] and
               s[0]["categorie"] == meta["categorie"] and
               s[0]["type"] == meta["type"]
               for s in store):
            errors.append(f"{filename} — déjà chargé (doublon ignoré).")
            return None
        meta["uid"] = str(uuid.uuid4())
        store.append((meta, tireurs, arbitres))
        return _meta_to_dict(meta, tireurs, arbitres)
    except ParseError as e:
        errors.append(f"{filename} — {e}")
        return None
    except Exception as e:
        errors.append(
            f"{filename} — Erreur inattendue lors du parsing : {e}. "
            f"Vérifiez que le fichier est un export XML Engarde valide."
        )
        return None


@app.route("/api/upload", methods=["POST"])
def upload():
    store  = get_store()
    added  = []
    errors = []

    for f in request.files.getlist("files"):
        fname   = f.filename.lower()
        content = f.read()

        if fname.endswith(".zip"):
            try:
                with zipfile.ZipFile(io.BytesIO(content)) as zf:
                    xml_names = sorted([
                        n for n in zf.namelist()
                        if n.lower().endswith(".xml") and "__MACOSX" not in n
                    ])
                    if not xml_names:
                        errors.append(f"{f.filename} — aucun XML trouvé.")
                        continue
                    # Arbitres exportés à part : rattachés à TOUTES les épreuves du ZIP
                    arbitres_zip = []
                    for n in zf.namelist():
                        base = Path(n).name.lower()
                        if "__MACOSX" in n or not base.endswith(".txt"):
                            continue
                        if "arbitre" not in base:
                            continue
                        try:
                            lus, avertis = parse_arbitres_txt(zf.read(n), Path(n).name)
                            arbitres_zip.extend(lus)
                            errors.extend(avertis)
                        except ParseError as e:
                            errors.append(str(e))
                    for xml_name in xml_names:
                        result = _process_xml(
                            zf.read(xml_name),
                            Path(xml_name).name,
                            store, errors,
                            arbitres_sup=arbitres_zip,
                        )
                        if result:
                            added.append(result)
            except zipfile.BadZipFile:
                errors.append(f"{f.filename} — ZIP invalide.")

        elif fname.endswith(".xml"):
            result = _process_xml(content, f.filename, store, errors)
            if result:
                added.append(result)
        else:
            errors.append(f"{f.filename} — format non supporté.")

    store_persist.sauvegarder(_store, _manuels)
    return jsonify({"added": added, "errors": errors, "total": len(store)})


@app.route("/api/files")
def list_files():
    store = get_store()
    return jsonify([_meta_to_dict(m, t, a) for m, t, a in store])


@app.route("/api/remove", methods=["POST"])
def remove_file():
    uid   = (request.get_json() or {}).get("uid", "")
    store = get_store()
    before = len(store)
    store[:] = [s for s in store if s[0].get("uid") != uid]
    store_persist.sauvegarder(_store, _manuels)
    return jsonify({"removed": before - len(store), "total": len(store)})


@app.route("/api/clear", methods=["POST"])
def clear_files():
    get_store().clear()
    get_manuels().clear()
    store_persist.sauvegarder(_store, _manuels)
    session.pop("arbitres_statuts", None)
    _supprimer_excel_arb()
    return jsonify({"total": 0})


# ── Aperçu

@app.route("/api/preview")
def preview():
    store = get_store()
    if not store:
        return jsonify({"clubs": [], "categories": []})

    from collections import defaultdict
    clubs_total = defaultdict(lambda: defaultdict(lambda: {"H": 0, "D": 0, "MX": 0}))

    for meta, tireurs, arbitres in store:
        cat_raw   = meta["categorie"].upper()
        type_comp = meta["type"]
        comp_ge = get_competition("grand_est")
        comp_al = get_competition("alsace")
        cat_map_eq = {**comp_al.CAT_MAP_EQUIPE, **comp_ge.CAT_MAP_EQUIPE}
        cat_map_in = {**comp_al.CAT_MAP_INDIV,  **comp_ge.CAT_MAP_INDIV}
        cat_map = cat_map_eq if type_comp == "E" else cat_map_in
        cat_key = cat_map.get(cat_raw)
        if not cat_key:
            continue
        for t in tireurs:
            club = t["club"].strip()
            sexe = "H" if t["sexe"].upper() == "M" else "D"
            # Pour les épreuves mixtes (MF), compter dans une clé MX
            sexe_epreuve = meta.get("sexe", "").upper()
            cle = "MX" if (type_comp == "E" and sexe_epreuve == "MF") else sexe
            clubs_total[club][cat_key][cle] += 1

    # Catégories présentes — union de Grand Est + Alsace
    all_cats = []
    seen = set()
    comp_ge = get_competition("grand_est")
    comp_al = get_competition("alsace")
    all_cat_order = list(dict.fromkeys(
        comp_al.CATS_INDIV + comp_al.CATS_EQUIPE +
        comp_ge.CATS_INDIV + comp_ge.CATS_EQUIPE
    ))
    for cat in all_cat_order:
        if cat not in seen and any(cat in clubs_total[c] for c in clubs_total):
            all_cats.append(cat)
            seen.add(cat)

    rows = []
    for club in sorted(clubs_total.keys()):
        row = {"club": club, "values": {}, "total": 0}
        for cat in all_cats:
            vh  = clubs_total[club][cat]["H"]
            vd  = clubs_total[club][cat]["D"]
            vmx = clubs_total[club][cat]["MX"]
            row["values"][f"{cat}_H"]  = vh  or ""
            row["values"][f"{cat}_D"]  = vd  or ""
            if vmx:
                row["values"][f"{cat}_MX"] = vmx
            row["total"] += vh + vd + vmx
        rows.append(row)

    rows.sort(key=lambda r: -r["total"])
    return jsonify({"clubs": rows, "categories": all_cats})


# ── Génération Excel




@app.route("/api/sessions", methods=["GET"])
def api_sessions_lister():
    """Liste les sessions sauvegardées."""
    return jsonify({"sessions": sessions_store.lister()})


@app.route("/api/sessions/charger", methods=["POST"])
def api_sessions_charger():
    """Charge une session sauvegardée dans le store courant."""
    data = request.get_json() or {}
    session_id = data.get("id", "").strip()
    if not session_id:
        return jsonify({"error": "id manquant"}), 400

    result = sessions_store.charger(session_id)
    if result is None:
        return jsonify({"error": f"Session '{session_id}' introuvable"}), 404

    store_data, titre, comp_type = result
    store = get_store()
    store.clear()
    for meta, tireurs, arbitres in store_data:
        if "uid" not in meta:
            import uuid as _uuid
            meta["uid"] = str(_uuid.uuid4())
        store.append((meta, tireurs, arbitres))
    manuels = get_manuels()
    manuels[:] = [
        {**a, "uid": a.get("uid") or str(uuid.uuid4())}
        for a in sessions_store.charger_manuels(session_id)
    ]
    store_persist.sauvegarder(_store, _manuels)

    added = [_meta_to_dict(m, t, a) for m, t, a in store]
    return jsonify({
        "ok": True,
        "titre": titre,
        "comp_type": comp_type,
        "nb": len(added),
        "added": added,
    })


@app.route("/api/sessions/supprimer", methods=["POST"])
def api_sessions_supprimer():
    """Supprime une session sauvegardée."""
    data = request.get_json() or {}
    session_id = data.get("id", "").strip()
    ok = sessions_store.supprimer(session_id)
    return jsonify({"ok": ok})

# ── Arbitres saisis à la main : licence obligatoire, rattachés à un jour d'épreuve


@app.route("/api/arbitres_manuels", methods=["GET"])
def api_arbitres_manuels_lister():
    jours = sorted({(m.get("date_debut") or m.get("date", "")) for m, _, _ in get_store()} - {""})
    return jsonify({"arbitres": get_manuels(), "jours": jours})


@app.route("/api/arbitres_manuels/ajouter", methods=["POST"])
def api_arbitres_manuels_ajouter():
    data = request.get_json() or {}
    champs = {k: str(data.get(k) or "").strip()
              for k in ("nom", "prenom", "licence", "club", "categorie", "date_source")}
    if not champs["nom"]:
        return jsonify({"error": "Nom obligatoire"}), 400
    if not champs["licence"].isdigit():
        return jsonify({"error": "Licence obligatoire (chiffres)"}), 400
    if not champs["club"]:
        return jsonify({"error": "Club obligatoire"}), 400
    jours = {(m.get("date_debut") or m.get("date", "")) for m, _, _ in get_store()}
    if champs["date_source"] not in jours:
        return jsonify({"error": "Choisir un jour d'épreuve chargé"}), 400
    liste = get_manuels()
    deja_saisi = any(a["licence"] == champs["licence"] and a["date_source"] == champs["date_source"]
                     for a in liste)
    deja_xml = any(a.get("licence", "").strip() == champs["licence"]
                   and (m.get("date_debut") or m.get("date", "")) == champs["date_source"]
                   for m, _, arbs in get_store() for a in arbs)
    if deja_saisi or deja_xml:
        return jsonify({"error": "Cet arbitre est déjà présent ce jour-là"}), 409
    arbitre = {**champs, "region": "", "ligue": "", "dept": "", "uid": str(uuid.uuid4())}
    liste.append(arbitre)
    store_persist.sauvegarder(_store, _manuels)
    return jsonify({"ok": True, "arbitre": arbitre})


@app.route("/api/arbitres_manuels/supprimer", methods=["POST"])
def api_arbitres_manuels_supprimer():
    uid = (request.get_json() or {}).get("uid", "")
    liste = get_manuels()
    avant = len(liste)
    liste[:] = [a for a in liste if a["uid"] != uid]
    store_persist.sauvegarder(_store, _manuels)
    return jsonify({"ok": len(liste) < avant})


@app.route("/api/arbitres_liste", methods=["GET"])
def api_arbitres_liste():
    """Retourne la liste des noms depuis config_arbitres.xlsx."""
    from core.arbitres import get_liste_noms, fichier_existe
    return jsonify({"noms": get_liste_noms(), "fichier_present": fichier_existe()})


@app.route("/api/upload_arbitres", methods=["POST"])
def api_upload_arbitres():
    """Téléverse un nouveau config_arbitres.xlsx."""
    from core.arbitres import chemin_fichier
    if "file" not in request.files:
        return jsonify({"error": "Aucun fichier"}), 400
    f = request.files["file"]
    if not f.filename.endswith(".xlsx"):
        return jsonify({"error": "Format attendu : .xlsx"}), 400
    f.save(chemin_fichier())
    from core.arbitres import get_liste_noms
    noms = get_liste_noms()
    return jsonify({"ok": True, "nb": len(noms), "noms": noms})


@app.route("/api/generate", methods=["POST"])
def generate():
    store = get_store()
    if not store:
        return jsonify({"error": "Aucun fichier chargé"}), 400

    data       = request.get_json() or {}
    titre_long = data.get("titre_long", "").strip()
    lieu       = data.get("lieu", "").strip()
    comp_type  = data.get("comp_type", "grand_est")

    titre = (f"{titre_long} - {lieu}" if titre_long and lieu
             else titre_long or lieu or "SYNESC")

    # Responsables saisis dans l'interface
    cra_nom        = data.get("cra_nom", "").strip()
    sup_ge         = data.get("superviseur_ge", "").strip()
    sups_lorraine  = [s.strip() for s in data.get("superviseurs_lorraine", []) if s and s.strip()]

    resp_override = None
    if comp_type in ("grand_est",) and (cra_nom or sup_ge):
        resp_override = {"type": "cra",
                         "noms": [cra_nom] if cra_nom else [],
                         "noms_superviseur": [sup_ge] if sup_ge else []}
    elif comp_type in ("alsace", "tournoi") and cra_nom:
        resp_override = {"type": "cra", "noms": [cra_nom]}
    elif comp_type == "lorraine" and sups_lorraine:
        resp_override = {"type": "superviseurs", "noms": sups_lorraine,
                         "armes": ["Fleuret", "Épée", "Sabre"]}

    comp = get_competition(comp_type)
    buf  = comp.generer_excel([(m, t, a) for m, t, a in store],
                              titre_comp=titre, responsables_override=resp_override,
                              arbitres_manuels=get_manuels(),
                              arbitres_excel=_lire_arbitres_excel())

    # Nom de fichier sans accents
    safe = unicodedata.normalize("NFD", titre)
    safe = "".join(c for c in safe if unicodedata.category(c) != "Mn")
    safe = "".join(c for c in safe if c.isalnum() or c in " -_").strip()
    safe = re.sub(r" {2,}", " ", safe).replace(" ", "_")
    filename = f"{safe}.xlsx"

    # Sauvegarde automatique de la session
    try:
        sessions_store.sauvegarder(store, titre, comp_type, get_manuels())
    except Exception:
        pass  # non bloquant

    return send_file(
        buf, as_attachment=True, download_name=filename,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )



# ── Génération mail .eml





@app.route("/api/upload_programme", methods=["POST"])
def upload_programme():
    """
    Parse le tableau des horaires depuis un PDF programme.
    Gère 3 formats : tableau structuré, texte ligne par ligne, texte condensé.
    Sans appel API externe.
    """
    import re as _re

    HEURE_RE = _re.compile(r'\b(\d{1,2})[hH](\d{0,2})\b')
    CATS = ["M9","M11","M13","M15","M17","M20",
            "Vétérans","Veteran","Seniors","Senior","Gds Vétérans",
            "V1","V2","V3","V4","V1/V2","V3/V4","V1, V2","V3, V4",
            "Hommes","Dames","Hommes & Dames",
            "M9-M11","M17-M15","M11/M15","M20/Séniors/Vétérans","M13/M17"]

    ARMES_RE = _re.compile(r'(?<![A-Za-z])(fleuret|[eé]p[eé]e|sabre)(?![A-Za-z])', _re.IGNORECASE)
    CAT_RE   = _re.compile(r'\b(M\s*\d+|V\d+|Vétérans?|Veteran|S[ée]niors?)\b', _re.IGNORECASE)

    def normaliser_cat(cat):
        """Normalise un libellé brut vers (cat_norm, arme_code).
        Ex: 'M11 Fleuret H/D' → ('M11', 'F')
        Retourne une chaîne 'M11|F' si arme détectée, sinon juste 'M11'.
        Retourne None pour les tournois loisir, handi, inauguration."""
        cat_low = cat.strip().lower()
        # Exclure les tournois non-officiels
        if any(k in cat_low for k in ["loisir", "handi", "inaugur", "consolant", "convivial"]):
            return None
        VET_MAP_ = {"V1":"Vétérans","V2":"Vétérans","V3":"Vétérans","V4":"Vétérans",
                    "V1/V2":"Vétérans","V3/V4":"Vétérans","Veteran":"Vétérans",
                    "Senior":"Seniors","Sénior":"Seniors","Séniors":"Seniors",
                    "Hommes":"Vétérans","Dames":"Vétérans","Hommes & Dames":"Vétérans"}
        cat = cat.strip().replace("\n"," ")
        # Chercher une arme dans le libellé
        arme_m = ARMES_RE.search(cat)
        arme_code = None
        if arme_m:
            a = arme_m.group(1).lower()
            arme_code = "F" if "fleuret" in a else ("S" if "sabre" in a else "E")
        # Chercher la catégorie
        cat_m = CAT_RE.search(cat)
        if cat_m:
            c = cat_m.group(1).replace(" ", "")  # M 9 → M9
            c = VET_MAP_.get(c, c)
            return f"{c}|{arme_code}" if arme_code else c
        # Correspondance directe
        c = VET_MAP_.get(cat, cat)
        cat_low = cat.lower()
        if any(k in cat_low for k in ["v1","v2","v3","v4","vétéran","veteran","hommes","dames"]):
            return f"Vétérans|{arme_code}" if arme_code else "Vétérans"
        return f"{c}|{arme_code}" if arme_code else c

    def norm_h(h, m=""):
        return f"{int(h)}h{int(m):02d}" if m else f"{int(h)}h00"

    def extraire_heure(txt):
        if not txt: return None
        m = HEURE_RE.search(txt)
        return norm_h(m.group(1), m.group(2)) if m else None

    def est_foulée(txt):
        return bool(txt) and any(k in txt.lower() for k in ["foulée","issue","individuel"])

    def detecter_date(text):
        """Extrait la première date trouvée dans le texte."""
        MOIS = {"janvier":"01","février":"02","mars":"03","avril":"04",
                "mai":"05","juin":"06","juillet":"07","août":"08",
                "septembre":"09","octobre":"10","novembre":"11","décembre":"12"}
        JOURS = ["lundi","mardi","mercredi","jeudi","vendredi","samedi","dimanche"]
        txt = text.lower().replace("\n"," ")

        # Format "Samedi30mars2024" ou "Samedi 30 mars 2024" ou "samedi 30.03.2024"
        for mois_fr, mois_n in MOIS.items():
            for jour in JOURS:
                # Avec ou sans espaces autour du mois
                pat = _re.compile(
                    rf'{jour}\s*(\d{{1,2}})\s*{mois_fr}\s*(\d{{4}})', _re.IGNORECASE)
                m = pat.search(txt)
                if m:
                    dd = m.group(1).zfill(2)
                    yy = m.group(2)
                    return f"{jour} {dd}.{mois_n}.{yy}"

        # Format numérique "samedi 30.03.2024" ou "samedi 30/03/2024"
        DATE_NUM = _re.compile(
            r'(lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)'
            r'\s+(\d{1,2})[./](\d{1,2})[./](\d{4})', _re.IGNORECASE)
        m = DATE_NUM.search(txt)
        if m:
            return f"{m.group(1).lower()} {m.group(2).zfill(2)}.{m.group(3).zfill(2)}.{m.group(4)}"

        return ""

    def detecter_lieu(text):
        # Cherche d'abord les mots clés forts (gymnase, complexe, palais, halle, centre sportif)
        # Puis en fallback les mots clés faibles (salle)
        for keywords in (
            ["gymnase", "complexe sportif", "complexe multisports", "palais des sports", "halle", "centre sportif", "espace sportif"],
            ["salle d'armes", "salle des sports", "salle polyvalente"],
        ):
            for line in text.splitlines():
                l = line.strip()
                # Frontieres de mot obligatoires : sans elles, 'halle' matche
                # a l'interieur de 'CHALLENGE' et renvoie une ligne de titre.
                if any(_re.search(r'\b' + _re.escape(k) + r'\b', l, _re.IGNORECASE)
                       for k in keywords):
                    return l
        return ""

    MOIS_NUM = {"janvier":"01","février":"02","fevrier":"02","mars":"03","avril":"04",
                "mai":"05","juin":"06","juillet":"07","août":"08","aout":"08",
                "septembre":"09","octobre":"10","novembre":"11","décembre":"12","decembre":"12"}

    def date_du_jour(jour, texte):
        """« Samedi 10 et Dimanche 11 Octobre 2026 » → samedi 10.10.2026 (mois et année communs)."""
        jl = jour.lower()
        mj = _re.search(rf'{jl}\s*(\d{{1,2}})', texte, _re.IGNORECASE)
        if not mj:
            return None
        mois = _re.search(r'(' + "|".join(MOIS_NUM) + r')\s*(\d{4})', texte, _re.IGNORECASE)
        if not mois:
            return None
        return f"{jl} {mj.group(1).zfill(2)}.{MOIS_NUM[mois.group(1).lower()]}.{mois.group(2)}"

    def programme_par_ligne(table, texte):
        """Tableau « une ligne par catégorie » : col0 = catégorie, colonnes Appel et Scratch.
        Gère les horaires décalés d'une ligne (sans libellé) et les cellules à plusieurs lignes
        (ex. « SENIORS H » / « SENIORS D » dans une même case)."""
        if not table or len(table) < 3:
            return []
        entete = " ".join(str(c or "") for c in table[0]).lower()
        if "appel" not in entete or "scratch" not in entete:
            return []
        jour = "samedi" if "samedi" in entete else ("dimanche" if "dimanche" in entete else None)
        date_j = date_du_jour(jour, texte) if jour else None
        if not date_j:
            return []
        ci_app = next(i for i, c in enumerate(table[0]) if "appel" in str(c or "").lower())
        ci_scr = next(i for i, c in enumerate(table[0]) if "scratch" in str(c or "").lower())

        def lignes(cell):
            return [x.strip() for x in str(cell or "").split("\n") if x.strip()]

        sortie = []
        en_attente = []   # catégories sans horaires sur leur ligne
        for row in table[1:]:
            libelles = lignes(row[0])
            apps = [extraire_heure(x) for x in lignes(row[ci_app])]
            scrs = [extraire_heure(x) for x in lignes(row[ci_scr])]
            if libelles:
                en_attente = []
                if len(libelles) > 1 and len(apps) == len(libelles):
                    groupes = [([lib], [a], [sc]) for lib, a, sc in zip(libelles, apps, scrs)]
                else:
                    groupes = [(libelles, apps, scrs)]
                for lib_l, app_l, scr_l in groupes:
                    if not any(app_l):
                        en_attente.extend(lib_l)
                        continue
                    for lib in lib_l:
                        cat_norm = normaliser_cat(lib)
                        if not cat_norm:
                            continue
                        sexe_v = None
                        m_sx = re.search(r"\s([HD])$", lib.strip(), re.IGNORECASE)
                        if m_sx:
                            sexe_v = m_sx.group(1).upper()
                        elif re.search(r"\bhommes?$", lib.strip(), re.IGNORECASE):
                            sexe_v = "H"
                        elif re.search(r"\b(dames?|femmes?)$", lib.strip(), re.IGNORECASE):
                            sexe_v = "D"
                        if cat_norm.upper().startswith("SENIOR"):
                            cat_norm = "Seniors"
                        sortie.append({"cat": cat_norm, "date": date_j,
                                       "sexe": sexe_v,
                                       "appel": app_l[0], "scratch": (scr_l[0] if scr_l else None),
                                       "debut": None, "equipe_appel": None,
                                       "equipe_debut": None, "equipe_info": None})
            elif any(apps) and en_attente:
                # horaires sur la ligne suivant le libellé
                for lib in en_attente:
                    cat_norm = normaliser_cat(lib)
                    if not cat_norm:
                        continue
                    if cat_norm.upper().startswith("SENIOR"):
                        cat_norm = "Seniors"
                    sortie.append({"cat": cat_norm, "date": date_j,
                                   "appel": next((a for a in apps if a), None),
                                   "scratch": next((c for c in scrs if c), None),
                                   "debut": None, "equipe_appel": None,
                                   "equipe_debut": None, "equipe_info": None})
                en_attente = []
        return [c for c in sortie if c["appel"]]

    try:
        f = request.files.get("pdf")
        if not f:
            return jsonify({"error": "Aucun fichier PDF fourni"}), 400
        pdf_bytes = f.read()

        try:
            import pdfplumber
        except ImportError:
            return jsonify({"error": "Module pdfplumber manquant — pip install pdfplumber"}), 500

        categories = []
        lieu = ""
        date_globale = ""
        full_text = ""

        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages[:3]:
                full_text += (page.extract_text() or "") + "\n"

        # Date et lieu globaux
        date_globale = detecter_date(full_text)
        lieu = detecter_lieu(full_text)

        # ── FORMAT 0a : une ligne par catégorie, un tableau par journée (Samedi / Dimanche)
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages[:2]:
                for table in page.extract_tables():
                    categories.extend(programme_par_ligne(table, full_text))

        # ── FORMAT 0b : une colonne par arme (Epée / Sabre / Fleuret H&D), jour en en-tête,
        #    lignes Appel / Scratch / Début (ex. Championnats d'Alsace M15)
        if not categories:
            m_cat0b = _re.search(r'\b(M\d{1,2}|V[1-4])\b', full_text)
            def _arme_0b(txt):
                low = str(txt or "").lower()
                if "sabre" in low: return "S"
                if "fleuret" in low: return "F"
                if _re.search(r'[eé]p[eé]e', low): return "E"
                return None
            with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
                for page in pdf.pages[:2]:
                    for table in page.extract_tables():
                        if not table or not m_cat0b: continue
                        def _ligne(pred):
                            return next((i for i, r in enumerate(table)
                                         if r and r[0] and pred(str(r[0]).lower())), None)
                        i_app = _ligne(lambda t: "appel" in t)
                        i_deb = _ligne(lambda t: "début" in t or "debut" in t or "assaut" in t)
                        i_arm = next((i for i, r in enumerate(table)
                                      if r and sum(1 for c in r if _arme_0b(c)) >= 2), None)
                        i_jour = next((i for i, r in enumerate(table)
                                       if r and any(c and re.search(r"samedi|dimanche", str(c), re.I) for c in r)), None)
                        if None in (i_app, i_deb, i_arm): continue
                        cat_0b = m_cat0b.group(1).upper()
                        for j, h in enumerate(table[i_arm]):
                            code = _arme_0b(h)
                            if not code or j == 0: continue
                            jour_txt = ""
                            if i_jour is not None:
                                jour_txt = next((str(c) for c in reversed(table[i_jour][:j+1]) if c and str(c).strip()), "")
                            date_c = detecter_date(jour_txt) or date_globale
                            cell = lambda i: str(table[i][j] or "") if j < len(table[i]) else ""
                            categories.append({
                                "cat":          f"{cat_0b}|{code}",
                                "date":         date_c,
                                "appel":        extraire_heure(cell(i_app)),
                                "scratch":      extraire_heure(cell(i_app + 1)) if i_app + 1 < i_deb else None,
                                "debut":        extraire_heure(cell(i_deb)),
                                "equipe_appel": None,
                                "equipe_debut": None,
                                "equipe_info":  "à l'issue des épreuves individuelles",
                            })

        # ── FORMAT 0 : catégories en colonnes (M15 | M20 | Vétérans | ...)
        # Tableau où une ligne contient plusieurs catégories en colonnes
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages[:2]:
                for table in page.extract_tables():
                    if not table or len(table) < 3: continue
                    # Chercher la ligne de catégories
                    cats_row_idx = None
                    cats_cols = {}   # {col_idx: cat_label}
                    dates_cols = {}  # {col_idx: date_str}
                    for ri, row in enumerate(table):
                        row_vals = [str(c or "").strip() for c in row]
                        # Ligne avec au moins 2 catégories connues
                        cat_count = sum(1 for v in row_vals
                                       if any(v == c for c in CATS))
                        if cat_count >= 2:
                            cats_row_idx = ri
                            for ci, v in enumerate(row_vals):
                                if any(v == c for c in CATS):
                                    cats_cols[ci] = v
                            break
                    if not cats_cols: continue

                    # Ligne des dates (chercher samedi/dimanche)
                    DATE_COL_RE = _re.compile(
                        r'(samedi|dimanche|lundi|mardi|mercredi|jeudi|vendredi)',
                        _re.IGNORECASE)
                    for row in table[:cats_row_idx]:
                        for ci, cell in enumerate(row):
                            if cell and DATE_COL_RE.search(str(cell)):
                                # Cette cellule couvre plusieurs colonnes (merged) —
                                # attribuer la date à toutes les colonnes cat qui suivent
                                dm = detecter_date(str(cell).replace("\n",""))
                                if dm:
                                    for ccat in cats_cols:
                                        if ccat not in dates_cols:
                                            dates_cols[ccat] = dm

                    # Lire Appel / Scratch / Début / Par Équipe
                    appels = {}; scratchs = {}; debuts = {}; equipes = {}
                    for row in table[cats_row_idx+1:]:
                        label = str(row[0] or "").lower().replace("\n","").strip()
                        if "appel" in label:
                            for ci in cats_cols:
                                h = extraire_heure(str(row[ci] or ""))
                                if h: appels[ci] = h
                        elif "scratch" in label:
                            for ci, cell in cats_cols.items():
                                h = extraire_heure(str(row[ci] or ""))
                                if h: scratchs[ci] = h
                        elif "début" in label or "debut" in label:
                            for ci in cats_cols:
                                h = extraire_heure(str(row[ci] or ""))
                                if h: debuts[ci] = h
                        elif "quipe" in label:
                            for ci in cats_cols:
                                cell = str(row[ci] or "")
                                if est_foulée(cell):
                                    equipes[ci] = "à l'issue des épreuves individuelles"
                                elif extraire_heure(cell):
                                    equipes[ci] = extraire_heure(cell)

                    if appels or debuts:
                        for ci, cat in cats_cols.items():
                            cat_norm = normaliser_cat(cat)
                            if not cat_norm: continue
                            eq = equipes.get(ci, "à l'issue des épreuves individuelles")
                            categories.append({
                                "cat":          cat_norm,
                                "date":         dates_cols.get(ci, date_globale),
                                "appel":        appels.get(ci),
                                "scratch":      scratchs.get(ci),
                                "debut":        debuts.get(ci),
                                "equipe_appel": eq if _re.match(r'\d+h', str(eq)) else None,
                                "equipe_debut": None,
                                "equipe_info":  eq if not _re.match(r'\d+h', str(eq)) else None,
                            })
                        if categories: break
                if categories: break


        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            for page in pdf.pages[:4]:
                page_text = page.extract_text() or ""

                # Dates avec position y dans la page
                words = page.extract_words()
                JOURS_SET = {"samedi","dimanche","lundi","mardi","mercredi","jeudi","vendredi"}
                dates_by_y = []  # [(y_top, date_str)]
                for wi, w in enumerate(words):
                    if w['text'].lower() in JOURS_SET:
                        # Reconstituer la ligne autour de ce mot
                        y = w['top']
                        nearby = " ".join(x['text'] for x in words
                                         if abs(x['top'] - y) < 5)
                        d = detecter_date(nearby)
                        if d and not any(abs(yy - y) < 5 for yy, _ in dates_by_y):
                            dates_by_y.append((y, d))

                def date_pour_y(table_y):
                    """Retourne la date dont le y est juste avant le tableau."""
                    best = date_globale
                    for y, d in sorted(dates_by_y):
                        if y <= table_y + 10:
                            best = d
                    return best

                tables_obj = page.find_tables()
                tables_data = page.extract_tables()

                for ti, table in enumerate(tables_data):
                    if not table or len(table) < 2: continue

                    # Position y du tableau
                    table_y = tables_obj[ti].bbox[1] if ti < len(tables_obj) else 0

                    # Chercher la ligne d'en-tête
                    header_idx = None
                    header = []
                    date_tableau = date_pour_y(table_y)

                    for ri, row in enumerate(table):
                        row_str = [str(c or "").lower().strip() for c in row]
                        # Date dans les cellules du tableau (titre fusionné type Vittel)
                        for cell in row:
                            d = detecter_date(str(cell or ""))
                            if d: date_tableau = d
                        if "appel" in row_str and ("début" in row_str or "debut" in row_str or any("assaut" in s for s in row_str)):
                            header_idx = ri
                            header = row_str
                            break

                    if header_idx is None: continue

                    ci_cat  = next((i for i,h in enumerate(header) if "cat" in h), 0)
                    ci_app  = next((i for i,h in enumerate(header) if "appel" in h or "inscript" in h), None)
                    ci_scr  = next((i for i,h in enumerate(header) if "scratch" in h), None)
                    ci_deb  = next((i for i,h in enumerate(header) if "début" in h or "debut" in h or "assaut" in h), None)

                    for row in table[header_idx+1:]:
                        cat_raw = str(row[ci_cat] or "").strip().replace("\n", " ")
                        if not cat_raw or "arbitre" in cat_raw.lower(): continue
                        cat_norm = normaliser_cat(cat_raw)
                        if not cat_norm: continue
                        scr_txt = str(row[ci_scr] or "") if ci_scr is not None else ""
                        deb_txt = str(row[ci_deb] or "") if ci_deb is not None else ""
                        # Heure coupée en deux cellules par le PDF : « 9H45 1 » + « 0H00 » = 10H00
                        mq = _re.search(r'(\d)\s*$', scr_txt)
                        md = _re.match(r'^\s*(\d)H(\d{2})\s*$', deb_txt)
                        if mq and md and mq.group(1) == "1":
                            deb_txt = f"1{md.group(1)}H{md.group(2)}"
                        categories.append({
                            "cat":          cat_norm,
                            "date":         date_tableau,
                            "appel":        extraire_heure(str(row[ci_app] or "")) if ci_app is not None else None,
                            "scratch":      extraire_heure(scr_txt) if ci_scr is not None else None,
                            "debut":        extraire_heure(deb_txt) if ci_deb is not None else None,
                            "equipe_appel": None,
                            "equipe_debut": None,
                            "equipe_info":  "à l'issue des épreuves individuelles",
                        })

        # ── FORMAT 2 : ligne par ligne "M13 ... Appel : 9h00 scratch : 9h15 début : 09h30"
        if not categories:
            # Chercher les blocs "cat + ligne appel/scratch/début"
            CAT_LINE_RE = _re.compile(
                r'^(' + '|'.join(_re.escape(c) for c in CATS) + r')\b',
                _re.IGNORECASE | _re.MULTILINE)
            BLOC_RE = _re.compile(
                r'(?:appel|inscript)[^\d]*(\d{1,2}[hH]\d{0,2})'
                r'.*?(?:scratch)[^\d]*(\d{1,2}[hH]\d{0,2})'
                r'.*?(?:début|debut)[^\d]*(\d{1,2}[hH]\d{0,2})',
                _re.IGNORECASE | _re.DOTALL)

            lines = full_text.splitlines()
            i = 0
            while i < len(lines):
                line = lines[i].strip()
                cat_m = CAT_LINE_RE.match(line)
                if cat_m:
                    cat = cat_m.group(1)
                    cat_norm = normaliser_cat(cat)
                    if not cat_norm: continue
                    bloc = " ".join(lines[i:i+4])
                    bm = BLOC_RE.search(bloc)
                    if bm:
                        categories.append({
                            "cat":          cat_norm,
                            "date":         date_globale,
                            "appel":        extraire_heure(bm.group(1)),
                            "scratch":      extraire_heure(bm.group(2)),
                            "debut":        extraire_heure(bm.group(3)),
                            "equipe_appel": None,
                            "equipe_debut": None,
                            "equipe_info":  "à l'issue des épreuves individuelles",
                        })
                i += 1

        # ── FORMAT 3 : texte condensé "M13 – Inscriptions : 8h30 – Scratch : 8h45 – Début : 9h00"
        if not categories:
            LINE_RE = _re.compile(
                r'(M\d+(?:[/-]M\d+)?|[Vv]étérans?|[Ss]eniors?)'
                r'.*?(?:inscript|appel)[^\d]*(\d{1,2}[hH]\d{0,2})'
                r'.*?scratch[^\d]*(\d{1,2}[hH]\d{0,2})'
                r'.*?(?:début|debut)[^\d]*(\d{1,2}[hH]\d{0,2})',
                _re.IGNORECASE)
            for line in full_text.splitlines():
                m = LINE_RE.search(line)
                if m:
                    cat_norm = normaliser_cat(m.group(1))
                    if not cat_norm: continue
                    categories.append({
                        "cat":          cat_norm,
                        "date":         date_globale,
                        "appel":        extraire_heure(m.group(2)),
                        "scratch":      extraire_heure(m.group(3)),
                        "debut":        extraire_heure(m.group(4)),
                        "equipe_appel": None,
                        "equipe_debut": None,
                        "equipe_info":  "à l'issue des épreuves individuelles",
                    })

        # ── FORMAT 4 : tableau texte avec jours en en-tête et 3 colonnes horaires
        # Ex: "Samedi 2 mai   appel   scratch   assauts"
        #     "M13 Sabre Hommes   14h45   15h   15h15"
        # Tenté EN PREMIER ou si FORMAT 1 donne peu de résultats (< 5)
        MOIS = {"janvier":"01","février":"02","mars":"03","avril":"04",
                "mai":"05","juin":"06","juillet":"07","août":"08",
                "septembre":"09","octobre":"10","novembre":"11","décembre":"12"}
        JOURS_FR = ["lundi","mardi","mercredi","jeudi","vendredi","samedi","dimanche"]

        # La ligne peut porter des colonnes APRES les 3 horaires (ex. Tarif '10€').
        # La queue toleree ne doit contenir aucun horaire, sinon on decalerait
        # la lecture d'une colonne (Appel/Scratch/Assaut) en silence.
        LINE4_RE = _re.compile(
            r'^(.+?)\s+'
            r'(\d{1,2}[hH]\d{0,2})\s+'
            r'(\d{1,2}[hH]\d{0,2})\s+'
            r'(\d{1,2}[hH]\d{0,2})'
            r'(?:\s+(?!\d{1,2}[hH]\d{0,2}\b)\S+)*\s*$'
        )
        JOUR_ENTETE_RE = _re.compile(
            r'^(' + '|'.join(JOURS_FR) + r')\s+(\d{1,2})\s+(' +
            '|'.join(MOIS.keys()) + r')(?:\s+(\d{4}))?',
            _re.IGNORECASE
        )

        # Prendre la plus grande année trouvée (évite de prendre 2024 si 2026 est présent)
        toutes_annees = _re.findall(r'\b(202\d)\b', full_text)
        annee = max(toutes_annees) if toutes_annees else "2026"

        categories_f4 = []
        current_date_f4 = date_globale or ""

        for line in full_text.splitlines():
            line = line.strip()
            if not line: continue
            jm = JOUR_ENTETE_RE.match(line)
            if jm:
                jour_fr = jm.group(1).lower()
                dd      = jm.group(2).zfill(2)
                mois_fr = jm.group(3).lower()
                mois_n  = MOIS.get(mois_fr, "01")
                an      = jm.group(4) or annee
                current_date_f4 = f"{jour_fr} {dd}.{mois_n}.{an}"
                continue
            if any(k in line.lower() for k in ["appel","scratch","assaut","début","merci"]):
                continue
            m4 = LINE4_RE.match(line)
            if not m4: continue
            cat_raw  = m4.group(1).strip()
            cat_norm = normaliser_cat(cat_raw)
            if not cat_norm or cat_norm in ["None", ""]: continue
            categories_f4.append({
                "cat":          cat_norm,
                "date":         current_date_f4,
                "appel":        extraire_heure(m4.group(2)),
                "scratch":      extraire_heure(m4.group(3)),
                "debut":        extraire_heure(m4.group(4)),
                "equipe_appel": None,
                "equipe_debut": None,
                "equipe_info":  "à l'issue des épreuves individuelles",
            })

        # Préférer FORMAT 4 s'il donne plus de résultats que l'actuel
        if len(categories_f4) > len(categories):
            categories = categories_f4

        if not categories:
            if not full_text.strip():
                return jsonify({"error": "PDF image (scanné) — l'extraction automatique n'est pas possible. Renseignez les horaires manuellement dans le mail."}), 400
            return jsonify({"error": "Format de programme non reconnu. L'extraction automatique n'a pu détecter aucune catégorie."}), 400

        # Déduplication : si plusieurs lignes → même cat+date après normalisation,
        # garder la première (horaire le plus tôt généralement)
        seen = {}
        categories_uniq = []
        for entry in categories:
            key = (entry["cat"], entry["date"], entry.get("sexe"))
            if key not in seen:
                seen[key] = True
                categories_uniq.append(entry)

        data = {"lieu": lieu, "categories": categories_uniq}
        session["programme"] = data
        return jsonify(data)

    except Exception as e:
        app.logger.exception("Erreur dans upload_programme")
        return jsonify({"error": f"Erreur inattendue : {str(e)[:200]}"}), 500


@app.route("/api/clear_programme", methods=["POST"])
def clear_programme():
    session.pop("programme", None)
    return jsonify({"ok": True})



def _formule_poules(n):
    """
    Retourne une string décrivant la formule poules + tableau pour n tireurs.
    Règle FFE : poules de 7 ou 6 (poule unique de 8 ou 9 tolérée en cas particulier).
    Retourne '' si n < 2.
    """
    if n < 2:
        return ""
    import math

    # Poule unique si effectif ≤ 9
    if n <= 9:
        t = 1
        while t < n:
            t *= 2
        return f"  📊 1 poule de {n} → T{t}"

    nb_poules = math.ceil(n / 7)
    nb_7 = max(0, n - 6 * nb_poules)
    nb_6 = nb_poules - nb_7

    if nb_7 == 0:
        poules_str = f"{nb_poules} poule{'s' if nb_poules > 1 else ''} de 6"
    elif nb_6 == 0:
        poules_str = f"{nb_poules} poule{'s' if nb_poules > 1 else ''} de 7"
    else:
        poules_str = f"{nb_poules} poules ({nb_6}×6 + {nb_7}×7)"

    t = 1
    while t < n:
        t *= 2
    return f"  📊 {poules_str} → T{t}"


# Toutes les catégories ont un tour de poules (y compris M9 et M11)
_CATS_TABLEAU_DIRECT = set()


def _generer_corps_mail(titre_long, lieu, comp_type, fichiers_list,
                        arbitres_statuts=None, programme_data=None,
                        arbitres_manuels=None, arbitres_excel=None):
    """
    Génère le corps du mail (sujet, HTML, texte brut).
    Retourne (corps_html, sujet).
    Utilisé par mail_body() ET generate_mail() pour garantir l'identité.
    """
    from core.parser import construire_donnees, date_avec_jour as _daj
    from core.config import (BAREME_ARBITRES, besoin_arbitre_indiv,
                             besoin_arbitre_equipe)
    from collections import defaultdict as _dd
    import html as _html
    import re as _re

    titre = (f"{titre_long} - {lieu}" if titre_long and lieu
             else titre_long or lieu or "SYNESC")

    comp_obj = get_competition(comp_type)
    (groupes_indiv, groupes_equipe, arbitres_all,
     _, _, plage_dates, dates_ordonnees) = construire_donnees(
        fichiers_list, comp_obj.CAT_MAP_INDIV, comp_obj.CAT_MAP_EQUIPE,
        par_arme=(comp_type in ("alsace", "lorraine", "tournoi")),
        arbitres_manuels=arbitres_manuels, arbitres_excel=arbitres_excel)

    CAT_LBL_I = comp_obj.CAT_LABEL_INDIV
    CAT_LBL_E = comp_obj.CAT_LABEL_EQUIPE
    BAREME_D  = dict(BAREME_ARBITRES)

    arb_par_date = _dd(list)
    seen_arb = _dd(set)
    for a in arbitres_all:
        date_src = a.get("date_source", "")
        lic = a.get("licence", "").strip()
        if lic and lic not in seen_arb[date_src]:
            seen_arb[date_src].add(lic)
            arb_par_date[date_src].append(a)

    from core.parser import detecter_arbitres_tireurs
    arb_tireurs = detecter_arbitres_tireurs(fichiers_list, arbitres_all)

    SEP = "─" * 50

    # Pré-calcul index horaires (Lorraine uniquement)
    def _date_key(d):
        """Retourne 'samedi 16.05' depuis 'samedi 16.05.2026' ou '16.05.2026'."""
        parts = d.strip().lower().split()
        for p in parts:
            segs = p.split(".")
            if len(segs) >= 2 and segs[0].isdigit() and segs[1].isdigit():
                return f"{parts[0]} {segs[0].zfill(2)}.{segs[1].zfill(2)}" if len(parts) > 1 else f"{segs[0].zfill(2)}.{segs[1].zfill(2)}"
        return d.strip().lower()

    horaires_idx = {}
    # Les horaires importes du PDF programme valent pour tous les types de
    # competition (Grand Est, Alsace, Lorraine), pas seulement la Lorraine.
    if programme_data:
        for h in programme_data.get("categories", []):
            k = (h.get("cat", "").strip().upper(),
                 _date_key(h.get("date", "")))
            horaires_idx[k] = h

    def _ligne_horaire(cat_base, arme_code, date_str):
        """Ligne horaire d'une categorie a une date, ou "" si non importee."""
        if not horaires_idx:
            return ""
        date_lbl = _date_key(_daj(date_str))
        # Essayer les deux formes : "M11|F" (groupes par arme) et "M11"
        for k in [f"{cat_base.upper()}|{arme_code}", cat_base.upper()]:
            h = horaires_idx.get((k, date_lbl))
            if h:
                parts = []
                if h.get("appel"):   parts.append(f"Appel {h['appel']}")
                if h.get("scratch"): parts.append(f"Scratch {h['scratch']}")
                if h.get("debut"):   parts.append(f"Début {h['debut']}")
                if parts:
                    return f"  ⏰ {' — '.join(parts)}"
        return ""

    import math as _math

    def _nb_poules(n):
        """Nombre de poules pour n tireurs (formule commune a tous les types)."""
        if n < 2: return 0
        if n <= 9: return 1
        return _math.ceil(n / 7)

    lignes = []
    lignes.append("Bonjour,")
    lignes.append("")
    lignes.append(f"Veuillez trouver en pièce jointe le tableau de synthèse SYNESC ainsi que le récapitulatif des inscriptions et de la situation arbitrale pour {titre}.")
    lignes.append("")

    for date_str in dates_ordonnees:
        label = _daj(date_str).capitalize()
        lignes += [SEP, f"  {label.upper()}", SEP, ""]

        cats_indiv = groupes_indiv.get(date_str, {})
        if cats_indiv:
            if comp_type == "lorraine":
                CAT_ORDER = ["M9", "M11", "M13", "M15", "M17", "M20", "Seniors", "Vétérans"]

                armes_presentes = {}
                for cat_key, clubs in cats_indiv.items():
                    arme = cat_key.split("|")[1] if "|" in cat_key else ""
                    armes_presentes.setdefault(arme, {})[cat_key] = clubs
                for arme_code, cats_arme in sorted(armes_presentes.items()):
                    ARME_LBL = {"F": "── Fleuret ──", "E": "── Épée ──", "S": "── Sabre ──"}
                    lignes.append(f"ÉPREUVES INDIVIDUELLES {ARME_LBL.get(arme_code,'')}")
                    cats_triees = sorted(cats_arme.items(),
                        key=lambda x: CAT_ORDER.index(x[0].split("|")[0])
                                      if x[0].split("|")[0] in CAT_ORDER else 99)
                    for cat_key, clubs in cats_triees:
                        cat_base = cat_key.split("|")[0]
                        nb_h = sum(v.get("H",0) for v in clubs.values())
                        nb_d = sum(v.get("D",0) for v in clubs.values())
                        lbl = CAT_LBL_I.get(cat_base, cat_base)
                        if nb_h:
                            lignes.append(f"  • {lbl} H — {nb_h} tireur(s)")
                            if cat_base not in _CATS_TABLEAU_DIRECT:
                                f_line = _formule_poules(nb_h)
                                if f_line: lignes.append(f_line)
                        if nb_d:
                            lignes.append(f"  • {lbl} D — {nb_d} tireur(s)")
                            if cat_base not in _CATS_TABLEAU_DIRECT:
                                f_line = _formule_poules(nb_d)
                                if f_line: lignes.append(f_line)
                        h_line = _ligne_horaire(cat_base, arme_code, date_str)
                        if h_line: lignes.append(h_line)
                    lignes.append("")
            else:
                lignes.append("ÉPREUVES INDIVIDUELLES")
                # Vétérans dames à l'épée : V1+V2 et V3+V4 comptés ensemble
                VET_DAMES = {"V1": "V1", "V2": "V1", "V3": "V3", "V4": "V3"}
                VET_DAMES_LBL = {"V1": "Vétérans dames (V1+V2)", "V3": "Grands vétérans dames (V3+V4)"}
                fusion_vet = bool(fichiers_list) and all(m.get("arme") == "E" for m, _, _ in fichiers_list)
                vet_traites = set()
                for cat, clubs in cats_indiv.items():
                    cat_base = cat.split("|")[0] if "|" in cat else cat
                    nb_h = sum(v.get("H",0) for v in clubs.values())
                    nb_d = sum(v.get("D",0) for v in clubs.values())
                    lbl  = CAT_LBL_I.get(cat, cat)
                    if nb_h:
                        lignes.append(f"  • {lbl} H — {nb_h} tireur(s)")
                        if cat_base not in _CATS_TABLEAU_DIRECT:
                            f_line = _formule_poules(nb_h)
                            if f_line: lignes.append(f_line)
                    if fusion_vet and cat_base in VET_DAMES:
                        groupe = VET_DAMES[cat_base]
                        if groupe not in vet_traites:
                            vet_traites.add(groupe)
                            nb_grp = sum(
                                v.get("D", 0)
                                for c2, cl2 in cats_indiv.items()
                                if VET_DAMES.get(c2.split("|")[0] if "|" in c2 else c2) == groupe
                                for v in cl2.values())
                            if nb_grp:
                                lignes.append(f"  • {VET_DAMES_LBL[groupe]} D — {nb_grp} tireur(s)")
                                if groupe not in _CATS_TABLEAU_DIRECT:
                                    f_line = _formule_poules(nb_grp)
                                    if f_line: lignes.append(f_line)
                    elif nb_d:
                        lignes.append(f"  • {lbl} D — {nb_d} tireur(s)")
                        if cat_base not in _CATS_TABLEAU_DIRECT:
                            f_line = _formule_poules(nb_d)
                            if f_line: lignes.append(f_line)
                    arme_code = cat.split("|")[1] if "|" in cat else ""
                    h_line = _ligne_horaire(cat_base, arme_code, date_str)
                    if h_line: lignes.append(h_line)
                lignes.append("")

        cats_equipe = groupes_equipe.get(date_str, {})
        if cats_equipe:
            lignes.append("ÉPREUVES PAR ÉQUIPES")
            for cat, clubs in cats_equipe.items():
                is_mx = any(v.get("mixte",False) for v in clubs.values())
                lbl   = CAT_LBL_E.get(cat, cat)
                if is_mx:
                    nb_mx = sum(len(v.get("equipes",set())) for v in clubs.values() if v.get("tireurs_MX",0)>0)
                    if nb_mx: lignes.append(f"  • Équipe {lbl} Mixte — {nb_mx} équipe(s)")
                else:
                    nb_h = sum(len(v.get("equipes",set())) for v in clubs.values() if v.get("tireurs_H",0)>0)
                    nb_d = sum(len(v.get("equipes",set())) for v in clubs.values() if v.get("tireurs_D",0)>0)
                    if nb_h: lignes.append(f"  • Équipe {lbl} H — {nb_h} équipe(s)")
                    if nb_d: lignes.append(f"  • Équipe {lbl} D — {nb_d} équipe(s)")
            lignes.append("")

        arb_jour = arb_par_date.get(date_str, [])
        nb_arb = len(arb_jour)
        total_tireurs = sum(v.get("H",0)+v.get("D",0)
                            for cats in groupes_indiv.get(date_str,{}).values()
                            for v in cats.values())
        total_equipes = sum(1 for cats in groupes_equipe.get(date_str,{}).values()
                            for v in cats.values()
                            if v.get("tireurs_H",0)+v.get("tireurs_D",0)+v.get("tireurs_MX",0)>0)

        if comp_type == "lorraine" and horaires_idx:
            # Besoin = nb poules du créneau du matin, par arme
            # Grouper par arme → par appel → prendre le plus tôt → sommer les poules

            besoin_par_arme = {}
            cats_jour = groupes_indiv.get(date_str, {})
            # Regrouper par arme
            armes_cats = {}
            for cat_key, clubs in cats_jour.items():
                arme = cat_key.split("|")[1] if "|" in cat_key else ""
                armes_cats.setdefault(arme, {})[cat_key] = clubs

            for arme_code, cats_arme in armes_cats.items():
                # Trouver l'horaire d'appel le plus tôt pour cette arme
                appels = {}
                for cat_key in cats_arme:
                    cat_base = cat_key.split("|")[0]
                    h = horaires_idx.get((f"{cat_base.upper()}|{arme_code}", _date_key(_daj(date_str))))
                    if h and h.get("appel"):
                        appels.setdefault(h["appel"], []).append(cat_key)
                if not appels:
                    besoin_par_arme[arme_code] = 0
                    continue
                # Trier les appels (format "9h30", "14h00")
                def _heure_en_min(s):
                    try:
                        s = s.lower().replace("h",":")
                        parts = s.split(":")
                        return int(parts[0])*60 + (int(parts[1]) if len(parts)>1 and parts[1] else 0)
                    except: return 9999
                premier_appel = min(appels.keys(), key=_heure_en_min)
                cats_matin = appels[premier_appel]
                # Sommer les poules de ces catégories
                total_poules = 0
                for cat_key in cats_matin:
                    clubs = cats_arme[cat_key]
                    nb_h = sum(v.get("H",0) for v in clubs.values())
                    nb_d = sum(v.get("D",0) for v in clubs.values())
                    total_poules += _nb_poules(nb_h) + _nb_poules(nb_d)
                besoin_par_arme[arme_code] = total_poules

            besoin = sum(besoin_par_arme.values())
        else:
            # Grand Est / Alsace : somme des poules de TOUTES les epreuves
            # individuelles de la journee. Le comptage se fait fichier par
            # fichier (une epreuve = une categorie + une arme + un sexe).
            # Une competition Grand Est est mono-arme, mais compter par fichier
            # reste exact quel que soit le type et evite de dependre du
            # regroupement (par_arme=False en Grand Est).
            besoin_indiv = 0
            for _m, _tireurs, _ in fichiers_list:
                if _m.get("type", "I") == "E":
                    continue
                if (_m.get("date_debut") or _m.get("date", "")) != date_str:
                    continue
                # Meme filtre que construire_donnees : une categorie hors
                # perimetre du type de competition n'est pas comptee.
                if comp_obj.CAT_MAP_INDIV.get(_m["categorie"].upper()) is None:
                    continue
                nb_h = sum(1 for _t in _tireurs if (_t.get("sexe") or "").upper() == "M")
                nb_d = sum(1 for _t in _tireurs if (_t.get("sexe") or "").upper() == "F")
                if nb_h + nb_d:
                    besoin_indiv += _nb_poules(nb_h) + _nb_poules(nb_d)
                else:
                    besoin_indiv += _nb_poules(len(_tireurs))
            besoin = besoin_indiv + \
                     (0 if total_equipes==0 else (1 if total_equipes<=2 else (2 if total_equipes<=4 else 3)))
        lignes.append(f"ARBITRES INSCRITS — {nb_arb}")
        lignes.append(f"BESOIN ESTIMÉ — {besoin}")
        if nb_arb >= besoin:
            lignes.append(f"Situation : quota couvert ({nb_arb}/{besoin}).")
        else:
            lignes.append(f"⚠ Situation : il manque {besoin-nb_arb} arbitre(s) pour couvrir le quota.")

        clubs_all = set()
        for cats in list(groupes_indiv.get(date_str,{}).values()) + list(groupes_equipe.get(date_str,{}).values()):
            clubs_all |= set(cats.keys())
        arb_par_club = _dd(int)
        for a in arb_jour: arb_par_club[a.get("club","").strip()] += 1
        def _arme_de_cat(cat_key):
            # cat_key vaut "CAT|ARME" quand construire_donnees a ete appele
            # avec par_arme=True (Alsace, Lorraine). Sinon une seule arme
            # (Grand Est est mono-arme) : toutes les categories tombent
            # dans le meme groupe "".
            return cat_key.split("|")[1] if "|" in cat_key else ""

        deficit = []
        for club in sorted(clubs_all):
            # Reglement LREGE : le bareme s'applique PAR ARME et par journee,
            # les besoins de chaque arme etant ensuite sommes. Cumuler toutes
            # les armes d'une journee donne un besoin faux des qu'un club
            # engage dans plusieurs armes le meme jour (3 epee + 3 fleuret
            # = 0 arbitre du, et non 1).
            tireurs_arme = _dd(int)
            for cat_key, cats in groupes_indiv.get(date_str,{}).items():
                v = cats.get(club)
                if v:
                    tireurs_arme[_arme_de_cat(cat_key)] += v.get("H",0)+v.get("D",0)
            equipes_arme = _dd(int)
            for cat_key, cats in groupes_equipe.get(date_str,{}).items():
                v = cats.get(club)
                if v and v.get("tireurs_H",0)+v.get("tireurs_D",0)+v.get("tireurs_MX",0)>0:
                    equipes_arme[_arme_de_cat(cat_key)] += 1
            # Cote "fournis" : total des arbitres distincts du club ce jour,
            # sans ventilation par arme. Le dedoublonnage se fait par licence
            # et par jour (REGLES.md 9) et un arbitre issu d'un
            # EngardeArbitres.txt est rattache a toutes les epreuves du ZIP :
            # son arme n'est pas une donnee fiable.
            b = sum(besoin_arbitre_indiv(n) for n in tireurs_arme.values()) + \
                sum(besoin_arbitre_equipe(n) for n in equipes_arme.values())
            f = arb_par_club.get(club,0)
            if b>0 and f<b: deficit.append((club,b,f))
        if deficit:
            lignes.append("")
            lignes.append("⚠ Clubs en déficit d'arbitrage :")
            for club,b,f in deficit:
                lignes.append(f"  • {club} — besoin : {b}, fournis : {f}, manque : {b-f}")
        lignes.append("")

    if arb_tireurs:
        lignes += [SEP, "  ARBITRES ÉGALEMENT INSCRITS EN COMPÉTITION", SEP, ""]
        for lic, tireur, arb, jour in arb_tireurs:
            nom = f"{tireur['nom']} {tireur['prenom']}".strip()
            lignes.append(f"  • {nom} ({tireur['club']}) — licence {lic} — {jour}")
        lignes.append("")

    # Bilan financier prévisionnel
    try:
        tarif_i = getattr(comp_obj, "TARIF_INDIV", {})
        tarif_e = getattr(comp_obj, "TARIF_EQUIPE", {})
        total_recettes = 0
        for date_str in dates_ordonnees:
            for cat, clubs in groupes_indiv.get(date_str, {}).items():
                cat_base = cat.split("|")[0] if "|" in cat else cat
                pu = tarif_i.get(cat_base, 0)
                nb = sum(v.get("H",0)+v.get("D",0) for v in clubs.values())
                total_recettes += nb * pu
            for cat, clubs in groupes_equipe.get(date_str, {}).items():
                cat_base = cat.split("|")[0] if "|" in cat else cat
                pu = tarif_e.get(cat_base, 0)
                is_mx = any(v.get("mixte",False) for v in clubs.values())
                if is_mx:
                    nb = sum(len(v.get("equipes",set())) for v in clubs.values() if v.get("tireurs_MX",0)>0)
                else:
                    nb_h = sum(len(v.get("equipes",set())) for v in clubs.values() if v.get("tireurs_H",0)>0)
                    nb_d = sum(len(v.get("equipes",set())) for v in clubs.values() if v.get("tireurs_D",0)>0)
                    nb = nb_h + nb_d
                total_recettes += nb * pu

        if arbitres_statuts:
            total_depenses = sum(v["cout_retenu"] for v in arbitres_statuts.values())
            source_statuts = "réel"
        else:
            total_depenses = 0
            for date_str in dates_ordonnees:
                for a in arb_par_date.get(date_str, []):
                    total_depenses += BAREME_D.get(a.get("categorie",""), 0)
            source_statuts = "prévisionnel"

        solde = total_recettes - total_depenses
        if total_recettes > 0 or total_depenses > 0:
            signe = "+" if solde >= 0 else "−"
            abs_solde = abs(solde)
            lignes += [SEP, "  BILAN FINANCIER PRÉVISIONNEL", SEP, ""]
            if source_statuts == "prévisionnel":
                lignes.append(f"Arbitres inscrits : {sum(len(v) for v in arb_par_date.values())} (tous comptés — charger l'Excel pour affiner)")
            lignes.append(f"Balance estimée : {signe} {abs_solde:,.0f} €".replace(",", " "))
            lignes.append("")
            if solde > 200:
                lignes.append("Cette marge positive permet d'envisager un ajustement du nombre d'arbitres pour le bon déroulement de la compétition.")
            elif solde >= 0:
                lignes.append("La balance est équilibrée. Tout désistement d'arbitre devra être traité avec attention.")
            else:
                lignes.append(f"La balance est négative ({signe} {abs_solde:,.0f} €). Il est recommandé de revoir le nombre d'arbitres ou de vérifier les engagements des clubs.".replace(",", " "))
            lignes.append("")
    except Exception:
        pass

    # Rappels
    lignes += [SEP, "  RAPPELS", SEP, ""]
    lignes.append("• Tireurs absents : les engagements restent dus sauf motif valable.")
    if comp_type != "lorraine":
        lignes.append('  Inscriptions hors délai majorées — <a href="https://tinyurl.com/hdlrege">https://tinyurl.com/hdlrege</a>')
    lignes.append('• Dérogations au niveau d\'arbitrage : contacter la Présidente de la CRA, Auxane Cholley — <a href="mailto:arbitrage@escrime-grandest.fr">arbitrage@escrime-grandest.fr</a>')
    lignes.append('• Fichiers résultats (*.cotcot, PDF, FFF) à transmettre à <a href="mailto:atrcrege@gmail.com">atrcrege@gmail.com</a>')
    lignes.append("")
    if comp_type == "grand_est":
        lignes.append("• Les fichiers sont normalement téléchargeables depuis l'extranet dans la partie « gestion des compétitions » à partir de mercredi, sur chaque fin de ligne dernier bouton « télécharger les inscrits ». Les classements sont intégrés dans les fichiers. Les tireurs étrangers seront à rajouter à la main dans le logiciel.")
    else:
        lignes.append('• Les fichiers sont normalement téléchargeables depuis l\'extranet dans la partie « gestion des compétitions » à partir de mercredi, sur chaque fin de ligne dernier bouton « télécharger les inscrits ». Les classements sont à télécharger sur <a href="https://crege.fr/menu-classements-quotas">https://crege.fr/menu-classements-quotas</a>. Les tireurs extérieurs seront à rajouter à la main dans le logiciel.')
    lignes += ["", "Cordialement,", "La Ligue Régionale d'Escrime Grand Est"]

    sujet = f"{titre} — Synthèse engagements et arbitrage"

    def _to_html(txt):
        parts = _re.split(r'(<a [^>]+>.*?</a>)', txt)
        out = []
        for p in parts:
            if p.startswith('<a '): out.append(p)
            else: out.append(_html.escape(p))
        return "".join(out)

    lines_html = [_to_html(l) for l in lignes]
    corps_html = (
        '<html><body><pre style="font-family:Consolas,monospace;font-size:13px;'
        'white-space:pre-wrap;line-height:1.5">'
        + "\n".join(lines_html)
        + '</pre></body></html>'
    )
    corps_txt_clean = _re.sub(r'<[^>]+>', '', "\n".join(lignes))

    return corps_html, sujet, corps_txt_clean


@app.route("/api/mail_body", methods=["POST"])
def mail_body():
    """Retourne le sujet et le corps du mail en JSON (pour Gmail)."""
    store = get_store()
    if not store:
        return jsonify({"error": "Aucun fichier chargé"}), 400

    data       = request.get_json() or {}
    titre_long = data.get("titre_long", "").strip()
    lieu       = data.get("lieu", "").strip()
    comp_type  = data.get("comp_type", "grand_est")

    fichiers_list    = [(m, t, a) for m, t, a in store]
    arbitres_statuts = session.get("arbitres_statuts")

    corps_html, sujet, corps_txt_clean = _generer_corps_mail(
        titre_long=titre_long, lieu=lieu, comp_type=comp_type,
        fichiers_list=fichiers_list, arbitres_statuts=arbitres_statuts,
        arbitres_excel=_lire_arbitres_excel(),
        programme_data=session.get("programme"),
        arbitres_manuels=get_manuels(),
    )
    return jsonify({"sujet": sujet, "corps": corps_txt_clean, "corps_html": corps_html})




@app.route("/api/generate_mail", methods=["POST"])
def generate_mail():
    import email.mime.multipart as _mp
    import email.mime.text as _mt
    import email.mime.base as _mb
    import email.encoders as _enc
    from collections import defaultdict as _dd
    from core.parser import construire_donnees
    from core.config import BAREME_ARBITRES

    store = get_store()
    if not store:
        return jsonify({"error": "Aucun fichier chargé"}), 400

    data       = request.get_json() or {}
    titre_long = data.get("titre_long", "").strip()
    lieu       = data.get("lieu", "").strip()
    comp_type  = data.get("comp_type", "grand_est")
    destinataires = data.get("destinataires", "").strip()

    titre = (f"{titre_long} - {lieu}" if titre_long and lieu
             else titre_long or lieu or "SYNESC")

    fichiers_list = [(m, t, a) for m, t, a in store]

    # Générer le fichier Excel
    comp = get_competition(comp_type)
    cra_nom_m       = data.get("cra_nom", "").strip()
    sup_ge_m        = data.get("superviseur_ge", "").strip()
    sups_lorraine_m = [s.strip() for s in data.get("superviseurs_lorraine", []) if s and s.strip()]
    resp_override_m = None
    if comp_type in ("grand_est",) and (cra_nom_m or sup_ge_m):
        resp_override_m = {"type": "cra", "noms": [cra_nom_m] if cra_nom_m else [],
                           "noms_superviseur": [sup_ge_m] if sup_ge_m else []}
    elif comp_type == "alsace" and cra_nom_m:
        resp_override_m = {"type": "cra", "noms": [cra_nom_m]}
    elif comp_type == "lorraine" and sups_lorraine_m:
        resp_override_m = {"type": "superviseurs", "noms": sups_lorraine_m,
                           "armes": ["Fleuret", "Épée", "Sabre"]}
    # Excel modifié rechargé via « Excel → Mail » prioritaire sur la régénération
    chemin_arb = _chemin_excel_arb()
    if chemin_arb and os.path.isfile(chemin_arb):
        with open(chemin_arb, "rb") as fx:
            excel_buf = io.BytesIO(fx.read())
    else:
        excel_buf = comp.generer_excel(fichiers_list, titre_comp=titre,
                                       responsables_override=resp_override_m,
                                       arbitres_manuels=get_manuels(),
                                       arbitres_excel=_lire_arbitres_excel())
    safe = unicodedata.normalize("NFD", titre)
    safe = "".join(c for c in safe if unicodedata.category(c) != "Mn")
    safe = "".join(c for c in safe if c.isalnum() or c in " -_").strip()
    safe = re.sub(r" {2,}", " ", safe).replace(" ", "_")
    excel_filename = f"{safe}.xlsx"

    # Corps du mail : appel direct à _generer_corps_mail (logique partagée avec mail_body)
    corps_html, sujet, _ = _generer_corps_mail(
        titre_long=titre_long, lieu=lieu, comp_type=comp_type,
        fichiers_list=fichiers_list,
        arbitres_statuts=session.get("arbitres_statuts"),
        arbitres_manuels=get_manuels(),
        arbitres_excel=_lire_arbitres_excel(),
        programme_data=session.get("programme"),
    )

    # Construire le .eml
    msg = _mp.MIMEMultipart()
    msg["Subject"] = sujet
    msg["From"]    = "lrege@escrime-grandest.fr"
    msg["To"]      = destinataires or ""
    msg.attach(_mt.MIMEText(corps_html, "html", "utf-8"))

    # Pièce jointe Excel
    part = _mb.MIMEBase("application",
                        "vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    part.set_payload(excel_buf.getvalue())
    _enc.encode_base64(part)
    part.add_header("Content-Disposition", "attachment",
                    filename=excel_filename)
    msg.attach(part)

    eml_bytes = msg.as_bytes()
    eml_filename = excel_filename.replace(".xlsx", ".eml")

    return send_file(
        io.BytesIO(eml_bytes),
        as_attachment=True,
        download_name=eml_filename,
        mimetype="message/rfc822",
    )


# ── Proposition de planification (simulation de compétition), une journée à la fois
def _effectifs_par_jour(comp_type):
    """({date: {cat: {"H": n, "D": n}}}, [dates triées], comp)."""
    from core.parser import construire_donnees
    comp = get_competition(comp_type)
    gi, _, _, _, _, _, dates = construire_donnees(
        get_store(), comp.CAT_MAP_INDIV, comp.CAT_MAP_EQUIPE,
        par_arme=(comp_type in ("alsace", "lorraine", "tournoi")))
    jours = {}
    for d in dates:
        tot = {}
        for cat, clubs in gi.get(d, {}).items():
            t = tot.setdefault(cat, {"H": 0, "D": 0})
            for v in clubs.values():
                t["H"] += v["H"]
                t["D"] += v["D"]
        jours[d] = tot
    return jours, dates, comp


def _epreuves_par_jour(data, jours, dates):
    """{date: [épreuve, ...]} à partir de la requête. Sans date, la première journée est utilisée."""
    from core.simulation import decouper_poules
    par_jour = {d: [] for d in dates}
    for e in data.get("epreuves", []):
        d = e.get("date") or (dates[0] if dates else "")
        tot = jours.get(d, {})
        cats = [c for c in e.get("categories", []) if c in tot]
        sexes = [s for s in e.get("sexes", ["H", "D"]) if s in ("H", "D")]
        n = sum(tot[c][s] for c in cats for s in sexes)
        if not cats or n <= 0 or d not in par_jour:
            continue
        item = {"nom": e.get("nom") or " + ".join(cats), "categorie": cats[0],
                "n": n, "debut": e.get("debut") or "10:00"}
        if e.get("poules"):
            item["poules"] = decouper_poules(n, int(e["poules"]))
        if e.get("duree_poule"):
            item["duree_poule_min"] = int(e["duree_poule"])
        par_jour[d].append(item)
    return par_jour


@app.route("/api/simulation/effectifs", methods=["POST"])
def simulation_effectifs():
    if not get_store():
        return jsonify({"error": "Aucun fichier chargé"}), 400
    data = request.get_json() or {}
    from core.parser import date_avec_jour
    jours, dates, comp = _effectifs_par_jour(data.get("comp_type", "grand_est"))
    progs = (session.get("programme") or {}).get("categories", [])
    res = []
    for d in dates:
        cats = []
        for c, v in jours[d].items():
            if v["H"] + v["D"] <= 0:
                continue
            item = {"cat": c, "label": comp.CAT_LABEL_INDIV.get(c, c), "H": v["H"], "D": v["D"],
                    "suggestion": {}}
            for sx in ("H", "D"):
                sg = _debut_depuis_programme(c, d, progs, sx)
                if sg:
                    item["suggestion"][sx] = {"debut": sg[0], "source": sg[1]}
            cats.append(item)
        res.append({"date": d, "label": date_avec_jour(d), "categories": cats})
    return jsonify({"jours": res})


def _debut_depuis_programme(cat, date_jour, progs, sexe=None):
    """Heure de début suggérée = scratch + 30 min (règle relevée sur les programmes : appel, scratch, matchs).
    Retourne (HH:MM, source) ou None si la catégorie n'est pas dans le programme."""
    def base(x):
        return str(x or "").split("|")[0].strip().upper()

    def jour_normalise(x):
        m = re.search(r"(\d{1,2})[./](\d{1,2})[./](\d{4})", str(x or ""))
        return f"{int(m.group(1))}.{int(m.group(2))}.{m.group(3)}" if m else None

    c = base(cat)
    for p in progs:
        pc = base(p.get("cat"))
        if not pc:
            continue
        if pc == c:
            pass
        elif pc in ("VÉTÉRANS", "VETERANS") and c.startswith("V"):
            pass
        else:
            continue
        if sexe and p.get("sexe") and p["sexe"] != sexe:
            continue
        # Programme sans sexe (ancienne lecture) avec plusieurs lignes pour la même catégorie :
        # impossible de savoir laquelle est la bonne -> pas de suggestion plutôt qu'une fausse.
        if sexe and not p.get("sexe") and sum(1 for q in progs if base(q.get("cat")) == pc) > 1:
            continue
        jp, jd = jour_normalise(p.get("date")), jour_normalise(date_jour)
        if jp and jd and jp != jd:
            continue
        m = re.match(r"(\d{1,2})h(\d{2})", str(p.get("scratch") or ""), re.IGNORECASE)
        if not m:
            return None
        minutes = int(m.group(1)) * 60 + int(m.group(2)) + 30
        return (f"{minutes // 60:02d}:{minutes % 60:02d}", f"programme : scratch {p['scratch']} + 30 min")
    return None


def _planifier_jours(data):
    """Renvoie [(date, label, plan)] ; lève ValueError si une journée ne tient pas."""
    from core.simulation import planifier
    from core.parser import date_avec_jour
    jours, dates, _ = _effectifs_par_jour(data.get("comp_type", "grand_est"))
    par_jour = _epreuves_par_jour(data, jours, dates)
    pistes = int(data.get("pistes") or 12)
    arbitres = int(data["arbitres"]) if data.get("arbitres") else None
    sortie = []
    for d in dates:
        if not par_jour.get(d):
            continue
        try:
            plan = planifier(par_jour[d], pistes=pistes, arbitres=arbitres)
        except ValueError as ex:
            raise ValueError(f"{date_avec_jour(d)} : {ex}")
        sortie.append((d, date_avec_jour(d), plan))
    return sortie


@app.route("/api/simulation/planifier", methods=["POST"])
def simulation_planifier():
    if not get_store():
        return jsonify({"error": "Aucun fichier chargé"}), 400
    try:
        sortie = _planifier_jours(request.get_json() or {})
    except ValueError as ex:
        return jsonify({"error": str(ex)}), 400
    return jsonify({"jours": [{"date": d, "label": lbl, "plan": plan} for d, lbl, plan in sortie]})


@app.route("/api/simulation/excel", methods=["POST"])
def simulation_excel():
    from core.simulation import grille_excel_jours
    if not get_store():
        return jsonify({"error": "Aucun fichier chargé"}), 400
    try:
        sortie = _planifier_jours(request.get_json() or {})
    except ValueError as ex:
        return jsonify({"error": str(ex)}), 400
    if not sortie:
        return jsonify({"error": "Aucune épreuve à planifier"}), 400
    return send_file(
        io.BytesIO(grille_excel_jours([{"label": lbl, "plan": plan} for _, lbl, plan in sortie])),
        as_attachment=True, download_name="Planification.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


@app.route("/api/pdf_arbitres", methods=["POST"])
def pdf_arbitres():
    """
    Reçoit un Excel SYNESC (avec feuille 'Récap Arbitres'),
    lit les statuts Retenu/Libéré et génère un PDF récapitulatif.
    """
    from core.pdf_arbitres import generer_pdf_arbitres

    f = request.files.get("excel")
    if not f:
        return jsonify({"error": "Aucun fichier Excel reçu"}), 400

    ext = f.filename.rsplit(".", 1)[-1].lower()
    if ext not in ("xlsx", "xlsm"):
        return jsonify({"error": "Fichier Excel (.xlsx) attendu"}), 400

    excel_bytes = f.read()

    try:
        pdf_buf = generer_pdf_arbitres(excel_bytes)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": f"Erreur génération PDF : {e}"}), 500

    nom_base = f.filename.rsplit(".", 1)[0]
    return send_file(
        pdf_buf,
        as_attachment=True,
        download_name=f"{nom_base}_arbitres.pdf",
        mimetype="application/pdf",
    )


@app.route("/api/charger_excel_arbitres", methods=["POST"])
def charger_excel_arbitres():
    """
    Reçoit l'Excel SYNESC modifié, lit les statuts Retenu/Libéré
    et les tarifs de la feuille Arbitres, et les stocke en session
    pour que le mail utilise les vrais montants.
    Retourne un résumé : nb retenus, nb libérés, coût retenus.
    """
    import openpyxl
    from io import BytesIO

    f = request.files.get("excel")
    if not f:
        return jsonify({"error": "Aucun fichier Excel reçu"}), 400
    if f.filename.rsplit(".", 1)[-1].lower() not in ("xlsx", "xlsm"):
        return jsonify({"error": "Fichier Excel (.xlsx) attendu"}), 400

    try:
        excel_bytes = f.read()
        wb = openpyxl.load_workbook(BytesIO(excel_bytes), data_only=True)
        if "Arbitres" not in wb.sheetnames:
            return jsonify({"error": "Feuille 'Arbitres' introuvable"}), 400

        ws = wb["Arbitres"]
        arbitres_statuts = {}  # {date_label: {retenu: nb, libere: nb, cout_retenu: float}}
        current_date = ""

        for row in ws.iter_rows(values_only=True):
            v0 = str(row[0] or "").strip()
            if not v0 or v0 == "Club": continue
            if "arbitres du" in v0.lower() or "arbitres —" in v0.lower():
                current_date = v0
                arbitres_statuts[current_date] = {"retenu": 0, "libere": 0, "cout_retenu": 0.0}
                continue
            if "tireur" in v0.lower(): break
            if current_date and row[1]:
                statut = str(row[6] or "Retenu").strip()
                tarif  = float(row[5] or 0) if row[5] is not None else 0
                if statut == "Libéré":
                    arbitres_statuts[current_date]["libere"] += 1
                else:
                    arbitres_statuts[current_date]["retenu"] += 1
                    arbitres_statuts[current_date]["cout_retenu"] += tarif

        # Totaux globaux
        nb_ret   = sum(v["retenu"]       for v in arbitres_statuts.values())
        nb_lib   = sum(v["libere"]       for v in arbitres_statuts.values())
        cout_ret = sum(v["cout_retenu"]  for v in arbitres_statuts.values())

        # Stocker en session
        session["arbitres_statuts"] = arbitres_statuts
        get_store()  # garantit un sid
        os.makedirs(_EXCEL_ARB_DIR, exist_ok=True)
        with open(_chemin_excel_arb(), "wb") as fx:
            fx.write(excel_bytes)

        return jsonify({
            "ok": True,
            "nb_retenus":  nb_ret,
            "nb_liberes":  nb_lib,
            "cout_retenus": cout_ret,
            "detail": {k: v for k, v in arbitres_statuts.items()},
        })

    except Exception as e:
        return jsonify({"error": f"Erreur lecture Excel : {e}"}), 500


@app.route("/api/clear_excel_arbitres", methods=["POST"])
def clear_excel_arbitres():
    session.pop("arbitres_statuts", None)
    _supprimer_excel_arb()
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(debug=False, port=5002)
