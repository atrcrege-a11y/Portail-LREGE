# -*- coding: utf-8 -*-
"""
NotesOrga — controle et generation des notes d'organisation LREGE.
Portail LREGE, port 5007.
"""
from flask import Flask, render_template, request, jsonify, send_file, Response
import json, os, io, uuid
from datetime import datetime

import regles as R
import generateur as G
import importateur as I
import formulaire_club as FC
import remarques as RQ

app = Flask(__name__)
PORT = 5007
BASE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE, "data", "notes.json")

NOTE_VIDE = {
    "intitule": "", "type_epreuve": "", "niveau_engagement": "",
    "date_debut": "", "date_fin": "",
    "cloture_annoncee": "", "extranet_annonce": "", "hors_delai_annonce": "",
    "lieu": {"salle": "", "adresse": "", "cp": "", "ville": "", "acces": ""},
    "organisateur": {"club": "", "contact": "", "tel": "", "email": ""},
    "epreuves": [],
    "nb_equipes_engagees": None, "equipes_meme_jour": True, "formule_equipes": "",
    "match_3e_place_individuel": False,
    "championnat_regional": False, "categorie_unique": False,
    "afficher_bareme_arbitres": False,
    "arbitrage_annonce": None,   # quotas lus par l'import (C32 / C33), jamais saisis
    "modalites_paiement": "", "directoire_technique": "", "controle_materiel": "",
    "restauration": "", "recompenses": "", "infos_diverses": "",
    "lien_engagement": "", "remboursement": "", "tenue_epreuves": "", "securite": "",
    "hebergement": "", "resultats": "",
    "logos": {"club": None, "partenaires": []},
    "partenaires_titre": "",
    "mentions": {c: False for c, _ in R.MENTIONS},
}


# --------------------------------------------------------------------------
# Persistance
# --------------------------------------------------------------------------
def charger():
    if not os.path.exists(DATA_FILE):
        return []
    try:
        with open(DATA_FILE, encoding="utf-8") as f:
            notes = json.load(f)
    except (ValueError, OSError):
        return []
    for n in notes:
        for k, v in NOTE_VIDE.items():
            if k not in n:
                n[k] = json.loads(json.dumps(v))
        for c, _ in R.MENTIONS:
            n.setdefault("mentions", {}).setdefault(c, False)
    return notes


def enregistrer(notes):
    """Ecriture atomique : fichier temporaire puis os.replace."""
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(notes, f, ensure_ascii=False, indent=2)
    os.replace(tmp, DATA_FILE)


def trouver(nid):
    for n in charger():
        if n.get("id") == nid:
            return n
    return None


def fusionner(base, payload):
    """Fusion superficielle, avec fusion de second niveau pour lieu/organisateur/mentions."""
    out = json.loads(json.dumps(base))
    for k, v in (payload or {}).items():
        if k == "id":
            continue
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k].update(v)
        else:
            out[k] = v
    return out


# --------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/referentiel")
def referentiel():
    return jsonify({
        "saison": R.SAISON, "source": R.SOURCE,
        "types": [{"cle": k, "libelle": R.LIBELLES_TYPE.get(k, k),
                   "niveau": v, "propose": k in R.TYPES_PROPOSES}
                  for k, v in sorted(R.NIVEAU_ENGAGEMENT.items(), key=lambda kv: (
                      R.TYPES_PROPOSES.index(kv[0]) if kv[0] in R.TYPES_PROPOSES
                      else len(R.TYPES_PROPOSES)))],
        "categories": list(R.TARIFS.keys()), "categories_lib": R.CATEGORIES_LIB,
        "tarifs": R.TARIFS, "tarifs_hors_delai": R.TARIFS_HORS_DELAI,
        "planchers": R.PLANCHERS,
        "mentions": [{"cle": c, "libelle": l} for c, l in R.MENTIONS],
        "libelles_niveau": R.LIBELLES_NIVEAU,
        "libelles_niveau_pluriel": R.LIBELLES_NIVEAU_PLURIEL,
        "bareme_arbitres": R.BAREME_ARBITRES,
        "bareme_provisoire": R.BAREME_PROVISOIRE,
        "contact_cra": R.CONTACT_CRA,
        "note_vide": NOTE_VIDE,
    })


@app.route("/api/dates")
def api_dates():
    d = R.dates_cloture(request.args.get("date_debut", ""))
    if d is None:
        return jsonify({"erreur": "date invalide"}), 400
    return jsonify({
        "jour_debut": d["jour_debut"], "applicable": d["applicable"],
        "cloture": d["cloture"].isoformat() if d["cloture"] else None,
        "extranet": d["extranet"].isoformat(),
        "hors_delai": d["hors_delai"].isoformat(),
    })


@app.route("/api/notes")
def api_notes():
    out = []
    for n in charger():
        anos = R.controler(n)
        out.append({"id": n.get("id"), "intitule": n.get("intitule"),
                    "type_epreuve": n.get("type_epreuve"),
                    "date_debut": n.get("date_debut"),
                    "maj": n.get("maj"),
                    "synthese": R.synthese(anos)})
    out.sort(key=lambda x: (x.get("date_debut") or "9999"), reverse=False)
    return jsonify(out)


@app.route("/api/notes/<nid>")
def api_note(nid):
    n = trouver(nid)
    if n is None:
        return jsonify({"erreur": "note introuvable"}), 404
    return jsonify(n)


@app.route("/api/notes", methods=["POST"])
def api_creer():
    n = fusionner(NOTE_VIDE, request.get_json(silent=True) or {})
    n["id"] = uuid.uuid4().hex[:12]
    n["maj"] = datetime.now().isoformat(timespec="seconds")
    notes = charger()
    notes.append(n)
    enregistrer(notes)
    return jsonify(n), 201


@app.route("/api/notes/<nid>", methods=["PUT"])
def api_modifier(nid):
    notes = charger()
    for i, n in enumerate(notes):
        if n.get("id") == nid:
            maj = fusionner(n, request.get_json(silent=True) or {})
            maj["id"] = nid
            maj["maj"] = datetime.now().isoformat(timespec="seconds")
            notes[i] = maj
            enregistrer(notes)
            return jsonify(maj)
    return jsonify({"erreur": "note introuvable"}), 404


@app.route("/api/notes/<nid>", methods=["DELETE"])
def api_supprimer(nid):
    notes = charger()
    restant = [n for n in notes if n.get("id") != nid]
    if len(restant) == len(notes):
        return jsonify({"erreur": "note introuvable"}), 404
    enregistrer(restant)
    return jsonify({"ok": True})


@app.route("/api/controler", methods=["POST"])
def api_controler():
    """Controle a la volee, sans enregistrement."""
    n = fusionner(NOTE_VIDE, request.get_json(silent=True) or {})
    anos = R.controler(n)
    return jsonify({"anomalies": anos, "synthese": R.synthese(anos)})


def _note_du_corps_ou_base(nid):
    if nid:
        return trouver(nid)
    return fusionner(NOTE_VIDE, request.get_json(silent=True) or {})


@app.route("/api/apercu", methods=["POST"])
@app.route("/api/apercu/<nid>")
def api_apercu(nid=None):
    n = _note_du_corps_ou_base(nid)
    if n is None:
        return jsonify({"erreur": "note introuvable"}), 404
    return Response(G.en_html(n), mimetype="text/html")


@app.route("/api/export/md/<nid>")
def export_md(nid):
    n = trouver(nid)
    if n is None:
        return jsonify({"erreur": "note introuvable"}), 404
    data = G.en_markdown(n).encode("utf-8")
    return send_file(io.BytesIO(data), mimetype="text/markdown",
                     as_attachment=True,
                     download_name="note_organisation_%s.md" % _slug(n))


@app.route("/api/export/pdf/<nid>")
def export_pdf(nid):
    n = trouver(nid)
    if n is None:
        return jsonify({"erreur": "note introuvable"}), 404
    try:
        data = G.en_pdf(n)
    except ImportError:
        return jsonify({"erreur": "reportlab non installe : pip install reportlab"}), 500
    return send_file(io.BytesIO(data), mimetype="application/pdf",
                     as_attachment=True,
                     download_name="note_organisation_%s.pdf" % _slug(n))


@app.route("/api/remarques", methods=["POST"])
@app.route("/api/remarques/<nid>")
def api_remarques(nid=None):
    """Remarques au club : ?format=txt (defaut, JSON {texte}) ou ?format=pdf.
    A la volee (POST, note dans le corps) ou pour une note enregistree."""
    n = _note_du_corps_ou_base(nid)
    if n is None:
        return jsonify({"erreur": "note introuvable"}), 404
    if request.args.get("format") == "pdf":
        try:
            data = RQ.en_pdf(n)
        except ImportError:
            return jsonify({"erreur": "reportlab non installe : pip install reportlab"}), 500
        return send_file(io.BytesIO(data), mimetype="application/pdf",
                         as_attachment=True,
                         download_name="remarques_au_club_%s.pdf" % _slug(n))
    return jsonify({"texte": RQ.en_texte(n)})


@app.route("/api/formulaire-club")
def api_formulaire_club():
    """Formulaire autonome a diffuser aux clubs : un seul fichier HTML, hors ligne,
    avec les valeurs du reglement injectees a la generation."""
    data = FC.generer().encode("utf-8")
    return send_file(io.BytesIO(data), mimetype="text/html",
                     as_attachment=True, download_name=FC.nom_fichier())


@app.route("/api/importer", methods=["POST"])
def api_importer():
    """Import assiste : extrait le texte d'un PDF ou d'un DOCX et renvoie les
    seuls champs detectes sans ambiguite, chacun avec son extrait source."""
    f = request.files.get("fichier")
    if f is None:
        return jsonify({"erreur": "aucun fichier transmis"}), 400
    octets = f.read()
    if not octets:
        return jsonify({"erreur": "fichier vide"}), 400
    if len(octets) > 20 * 1024 * 1024:
        return jsonify({"erreur": "fichier trop volumineux (20 Mo maximum)"}), 400
    if (f.filename or "").lower().endswith(".json"):
        try:
            recu = json.loads(octets.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return jsonify({"erreur": "fichier JSON illisible"}), 400
        if not isinstance(recu, dict) or recu.get("_format") != "note-organisation-lrege":
            return jsonify({"erreur": "ce fichier n'a pas ete produit par le formulaire "
                                      "club de NotesOrga"}), 400
        note = fusionner(NOTE_VIDE, recu)
        note.pop("id", None)
        avert = []
        if recu.get("_saison") and recu["_saison"] != R.SAISON:
            avert.append("Fichier rempli pour la saison %s ; le controle applique le "
                         "reglement %s." % (recu["_saison"], R.SAISON))
        return jsonify({"source": "json", "fichier": f.filename, "note": note,
                        "avertissements": avert,
                        "club": (recu.get("organisateur") or {}).get("club", ""),
                        "genere_le": recu.get("_genere_le", "")})

    try:
        ex = I.extraire(f.filename, octets)
    except I.ImportError_ as e:
        return jsonify({"erreur": str(e)}), 400
    except Exception as e:
        return jsonify({"erreur": "lecture impossible : %s" % e}), 400
    res = I.detecter(ex)
    res["source"] = ex["source"]
    res["fichier"] = f.filename
    res["texte"] = ex["texte"][:200000]
    return jsonify(res)


def _slug(n):
    base = (n.get("intitule") or n.get("type_epreuve") or "note")
    base = "".join(c if c.isalnum() else "_" for c in base)[:40].strip("_")
    d = (n.get("date_debut") or "").replace("-", "")
    return "%s_%s" % (base, d) if d else base


if __name__ == "__main__":
    os.makedirs(os.path.join(BASE, "data"), exist_ok=True)
    print("NotesOrga — http://localhost:%d" % PORT)
    app.run(port=PORT, debug=False)
