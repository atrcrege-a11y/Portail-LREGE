# -*- coding: utf-8 -*-
"""
Génère le formulaire autonome distribué aux clubs organisateurs.

Un seul fichier HTML, ouvrable hors ligne, sans compte ni installation. Son
usage est FACULTATIF : le club rédige et publie lui-même sa note ; ce formulaire
l'aide à la produire (bouton « Imprimer / PDF » : la sortie EST la note du club).
Le club peut aussi envoyer le `.json` à la Ligue, qui le réimporte dans NotesOrga
pour contrôle et renvoie ses remarques (« Remarques au club »).

Principe : le formulaire **aide à la saisie mais ne juge pas**. Il affiche et
pré-remplit les valeurs du règlement (tarifs, horaires planchers, dates
d'engagement) mais ne rend aucun verdict de conformité — le contrôle reste
rendu une seule fois, côté ATR, par `regles.py`. Aucune règle n'est réécrite
en JavaScript, à une exception documentée et testée : le calcul des dates
d'engagement (`datesEngagement`), croisé avec `regles.dates_cloture` par
`tests/test_formulaire.py`.

Les constantes sont injectées ICI, à la génération, depuis `regles.py`. Un
règlement modifié impose donc de régénérer et de rediffuser le formulaire :
le fichier porte la saison et sa date de génération.
"""
import json
from datetime import datetime

import regles as R
import generateur as G

NOM_FICHIER = "Formulaire_note_organisation_LREGE_%s.html"


def constantes():
    return {
        "saison": R.SAISON,
        "source": R.SOURCE,
        "genere_le": datetime.now().strftime("%d/%m/%Y"),
        "types": [{"cle": k, "libelle": R.LIBELLES_TYPE.get(k, k),
                   "niveau": R.NIVEAU_ENGAGEMENT[k]} for k in R.TYPES_PROPOSES],
        "categories": list(R.TARIFS.keys()),
        "categories_lib": R.CATEGORIES_LIB,
        "phrase_engagement": {"club": R.phrase_engagement("club"),
                              "ligue": R.phrase_engagement("ligue")},
        "tarifs": R.TARIFS,
        "tarifs_hors_delai": R.TARIFS_HORS_DELAI,
        "planchers": R.PLANCHERS,
        "championnat_appel_min": R.CHAMPIONNAT_APPEL_MIN,
        "delai_samedi": R.DELAI_SAMEDI,
        "delai_dimanche": R.DELAI_DIMANCHE,
        "mentions": [{"cle": c, "libelle": l, "obligatoire": c in R.MENTIONS_OBLIGATOIRES,
                      "base": R.MENTIONS_OBLIGATOIRES.get(c, "")} for c, l in R.MENTIONS],
        "niveau_arbitre_min": R.NIVEAU_ARBITRE_MIN,
        "contact_cra": R.CONTACT_CRA,
        "presidente_cra": R.PRESIDENTE_CRA,
        "lien_helloasso_hd": R.LIEN_HELLOASSO_HD,
        "lien_helloasso_hd_court": R.LIEN_HELLOASSO_HD_COURT,
        "formule_individuel": R.FORMULE_INDIVIDUEL,
        "formules_equipes": {"petits": [[lo, t] for lo, _hi, t in R.FORMULES_EQUIPES],
                             "plus_meme_jour": R.FORMULE_EQUIPES_5PLUS_MEME_JOUR,
                             "plus_autre_jour": R.FORMULE_EQUIPES_5PLUS_AUTRE_JOUR},
        "max_logos": 8,
        "logo_ligue": G.logo_ligue(),
        "arbitrage": {
            "individuel": ("4 à 8 tireurs engagés (vétérans compris) → 1 arbitre ; "
                           "9 et plus → 2 arbitres"),
            "equipes": "1 ou 2 équipes → 1 arbitre ; 3 ou 4 → 2 ; 5 ou 6 → 3, et ainsi de suite",
        },
    }


def generer():
    return GABARIT.replace("/*__CONSTANTES__*/null",
                           json.dumps(constantes(), ensure_ascii=False))


def nom_fichier():
    return NOM_FICHIER % R.SAISON


GABARIT = r"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Note d'organisation — formulaire club LREGE</title>
<style>
:root{--bleu:#1F3864;--bleu2:#1F6391;--or:#C9A84C;--fond:#F0F3FA;--blanc:#fff;
 --gris:#E4E9F4;--gris2:#D0D8EE;--txt:#2C3A5C;--txt2:#6B7A99;--r:10px}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;background:var(--fond);
 color:var(--txt);font-size:15px;line-height:1.45}
.wrap{max-width:980px;margin:0 auto;padding:0 16px 60px}
header{background:var(--bleu);color:#fff;border-bottom:3px solid var(--or);padding:16px 0;margin-bottom:18px}
header .wrap{padding-bottom:0}
header h1{font-size:1.25rem;margin-bottom:3px}
header .s{font-size:.78rem;color:#9DB8D9}
.intro{background:var(--blanc);border-radius:var(--r);padding:14px 16px;margin-bottom:16px;
 box-shadow:0 2px 12px rgba(31,56,100,.08);font-size:.88rem}
.intro b{color:var(--bleu)}
.intro ol{margin:8px 0 0 20px}
.intro li{margin:3px 0}
section{background:var(--blanc);border-radius:var(--r);padding:14px 16px;margin-bottom:14px;
 box-shadow:0 2px 12px rgba(31,56,100,.08)}
h2{font-size:.72rem;text-transform:uppercase;letter-spacing:1.2px;color:var(--txt2);
 margin-bottom:12px;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:11px}
.f{display:flex;flex-direction:column;gap:3px}
.f.large{grid-column:1/-1}
label{font-size:.7rem;font-weight:700;color:var(--txt2);text-transform:uppercase;letter-spacing:.4px}
input,select,textarea{font-family:inherit;font-size:.88rem;color:var(--txt);width:100%;
 border:1px solid var(--gris2);border-radius:6px;padding:7px 9px;background:var(--blanc)}
textarea{min-height:56px;resize:vertical}
input:focus,select:focus,textarea:focus{outline:2px solid var(--bleu2);outline-offset:-1px}
.hint{font-size:.72rem;color:var(--txt2);min-height:1em}
.hint b{color:var(--bleu2)}
.btn{border:none;border-radius:7px;padding:8px 14px;font-family:inherit;font-weight:700;
 font-size:.82rem;cursor:pointer;background:var(--gris);color:var(--txt)}
.btn:hover{background:var(--gris2)}
.btn-or{background:var(--or);color:#3a2f10}
.btn-bl{background:var(--bleu);color:#fff}
.chk{display:flex;gap:7px;align-items:flex-start;font-size:.84rem;padding:3px 0}
.chk input{width:auto;margin-top:3px}
.chk label{text-transform:none;font-size:.84rem;font-weight:400;color:var(--txt);letter-spacing:0}
.mentions{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:2px}
.dn{display:block;font-size:.72rem;font-weight:400;text-transform:none;letter-spacing:0;color:var(--txt2);margin-top:2px;cursor:pointer}
.dn input{width:auto;margin:0 5px 0 0;vertical-align:-2px}
.dn.obl{cursor:default}
.dn .base{color:var(--txt2);opacity:.85}
.vign{border:1px solid var(--gris2);border-radius:8px;padding:8px;text-align:center;
 background:var(--blanc);width:150px}
.vign img{max-width:100%;max-height:60px;object-fit:contain;display:block;margin:0 auto 6px}
.vign .n{font-size:.68rem;color:var(--txt2);margin-bottom:5px;word-break:break-all}
.tbl-wrap{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:.8rem}
#tb input,#tb select{width:100%;min-width:0;padding:5px 4px;font-size:.8rem}
#tb input[type=date]{min-width:112px}#tb input[type=time]{min-width:70px}
#tb select{min-width:74px;padding-right:0}#tb td{padding-left:2px;padding-right:2px}
th{text-align:left;font-size:.64rem;text-transform:uppercase;letter-spacing:.5px;color:var(--txt2);
 padding:4px;white-space:nowrap}
td{padding:3px}
td input,td select{padding:5px 6px;font-size:.82rem}
td select{min-width:100px}
.sup{background:#F8D7DA;color:#842029;border:none;border-radius:5px;padding:5px 9px;
 cursor:pointer;font-weight:800}
.barre{position:sticky;bottom:0;background:var(--blanc);border-top:2px solid var(--or);
 padding:12px 0;margin-top:18px;box-shadow:0 -3px 14px rgba(31,56,100,.10)}
.barre .wrap{display:flex;gap:10px;align-items:center;flex-wrap:wrap;padding-bottom:0}
.barre .msg{flex:1;font-size:.78rem;color:var(--txt2)}
.tampon{font-size:.7rem;color:var(--txt2);text-align:center;margin-top:14px}
@media print{
  header,.intro,.barre,.no-print{display:none}
  body{background:#fff}
  section{box-shadow:none;border:1px solid #ccc;break-inside:avoid}
}
</style>
</head>
<body>

<header><div class="wrap">
  <h1>Note d'organisation — formulaire club</h1>
  <div class="s" id="entete"></div>
</div></header>

<div class="wrap">

<div class="intro">
  <b>Comment ça marche</b>
  <ol>
    <li>Remplissez les rubriques ci-dessous. Sous chaque champ, la case <b>« dans la note »</b>
        indique s'il sera écrit dans votre note : elle se coche d'elle-même dès que vous écrivez
        et vous pouvez la décocher ; les rubriques obligatoires sont grisées. Les valeurs du règlement (tarifs, horaires
        planchers, dates d'engagement) sont rappelées et pré-remplies sous chaque champ.</li>
    <li>Cliquez sur <b>Enregistrer le fichier</b> : un fichier <code>.json</code> est
        téléchargé sur votre ordinateur (il vous permet de reprendre la saisie).</li>
    <li>Cliquez sur <b>Imprimer / PDF</b> et choisissez « Enregistrer au format PDF » :
        c'est votre note d'organisation, à publier et diffuser comme d'habitude.</li>
    <li>Facultatif : envoyez aussi le fichier <code>.json</code> à la Ligue pour un
        contrôle ; elle vous renverra ses éventuelles remarques.</li>
  </ol>
  <p style="margin-top:8px;color:#6B7A99">Vous pouvez fermer cette page et reprendre plus tard :
     rechargez votre fichier avec le bouton <b>Reprendre un fichier</b> en bas.
     Ce formulaire fonctionne hors ligne et n'envoie rien sur Internet.</p>
</div>

<section>
  <h2>1 · La compétition</h2>
  <div class="grid">
    <div class="f large"><label>Intitulé de l'épreuve</label>
      <input id="intitule" placeholder="Épreuve Régionale n°2 M15 Fleuret"></div>
    <div class="f"><label>Type d'épreuve</label><select id="type_epreuve"></select>
      <div class="hint" id="h_type"></div></div>
    <div class="f"><label>Date de début</label><input type="date" id="date_debut">
      <div class="hint" id="h_jour"></div></div>
    <div class="f"><label>Date de fin</label><input type="date" id="date_fin">
      <div class="hint">Identique au début si la compétition tient sur une journée.</div></div>
  </div>
</section>

<section>
  <h2>2 · Lieu et organisateur</h2>
  <div class="grid">
    <div class="f"><label>Salle</label><input id="lieu.salle"></div>
    <div class="f"><label>Adresse</label><input id="lieu.adresse"></div>
    <div class="f"><label>Code postal</label><input id="lieu.cp"></div>
    <div class="f"><label>Ville</label><input id="lieu.ville"></div>
    <div class="f large"><label>Accès / stationnement</label><input id="lieu.acces"></div>
    <div class="f"><label>Club organisateur</label><input id="organisateur.club"></div>
    <div class="f"><label>Responsable</label><input id="organisateur.contact"></div>
    <div class="f"><label>Téléphone</label><input id="organisateur.tel"></div>
    <div class="f"><label>Courriel</label><input id="organisateur.email"></div>
  </div>
</section>

<section>
  <h2>3 · Épreuves et horaires
    <button class="btn no-print" onclick="ajouter()">+ Ajouter une épreuve</button>
    <button class="btn no-print" onclick="appliquerPlanchers()">Appliquer les horaires planchers</button>
  </h2>
  <div class="tbl-wrap"><table><thead><tr>
    <th>Jour</th><th>Catégorie</th><th>Arme</th><th>Genre</th><th>Type</th>
    <th>Appel</th><th>Scratch</th><th>Début</th><th>Tarif €</th><th>Hors délai €</th>
    <th>Effectif</th><th></th>
  </tr></thead><tbody id="tb"></tbody></table></div>
  <div class="hint" id="h_planchers" style="margin-top:8px"></div>
</section>

<section>
  <h2>4 · Engagements</h2>
  <div class="grid">
    <div class="f"><label>Clôture des engagements</label><input type="date" id="cloture_annoncee">
      <div class="hint" id="h_cloture"></div></div>
    <div class="f"><label>Extranet retardataires</label><input type="date" id="extranet_annonce">
      <div class="hint" id="h_extranet"></div></div>
    <div class="f"><label>Limite hors délai (×3)</label><input type="date" id="hors_delai_annonce">
      <div class="hint" id="h_hd"></div></div>
    <div class="f large"><label>Où et comment s'engager</label>
      <textarea id="lien_engagement" placeholder="Précisions : tireurs étrangers, site du club… (l'extranet FFE est déjà indiqué)"></textarea></div>
    <div class="f large"><label>Modalités de règlement</label>
      <textarea id="modalites_paiement"></textarea></div>
    <div class="f large"><label>Remboursement (force majeure)</label>
      <textarea id="remboursement"></textarea></div>
  </div>
</section>

<section>
  <h2>5 · Formule</h2>
  <div class="grid">
    <div class="f large"><label>Précisions sur la formule (facultatif)</label><input id="formule_equipes"
      placeholder="La formule du règlement est imprimée d'office"></div>
  </div>
  <div class="hint" style="margin-top:8px" id="h_formule"></div>
</section>

<section>
  <h2>6 · Logos</h2>
  <div class="grid">
    <div class="f"><label>Logo du club (en-tête)</label>
      <input type="file" id="f_club" accept="image/png,image/jpeg,image/webp" onchange="chargerLogo(this,'club')">
      <div class="hint">PNG ou JPEG. L'image est réduite automatiquement et enregistrée
        dans votre fichier — aucun envoi sur Internet.</div></div>
    <div class="f"><label>Logos des partenaires (bas de page)</label>
      <input type="file" id="f_part" accept="image/png,image/jpeg,image/webp" multiple onchange="chargerLogo(this,'partenaires')">
      <div class="hint" id="h_logos"></div></div>
    <div class="f"><label>Titre du bandeau partenaires</label>
      <input id="partenaires_titre" placeholder="Avec le soutien de"></div>
  </div>
  <div id="vignettes" style="display:flex;flex-wrap:wrap;gap:10px;margin-top:12px"></div>
</section>

<section>
  <h2>7 · Textes de votre note</h2>
  <div class="grid">
    <div class="f"><label>Directoire technique</label><textarea id="directoire_technique"></textarea></div>
    <div class="f"><label>Contrôle du matériel</label><textarea id="controle_materiel"></textarea></div>
    <div class="f"><label>Épreuves et tenues</label><textarea id="tenue_epreuves"></textarea></div>
    <div class="f"><label>Sécurité</label><textarea id="securite"></textarea></div>
    <div class="f"><label>Restauration</label><textarea id="restauration"></textarea></div>
    <div class="f"><label>Hébergement</label><textarea id="hebergement"></textarea></div>
    <div class="f"><label>Résultats</label><textarea id="resultats"></textarea></div>
    <div class="f"><label>Récompenses</label><textarea id="recompenses"></textarea></div>
    <div class="f large"><label>Informations diverses</label><textarea id="infos_diverses"></textarea></div>
  </div>
</section>

<div class="tampon" id="tampon"></div>
</div>

<div class="barre"><div class="wrap">
  <button class="btn btn-or" onclick="enregistrer()">Enregistrer le fichier</button>
  <button class="btn btn-bl" onclick="imprimer()">Imprimer / PDF</button>
  <button class="btn" onclick="document.getElementById('reprise').click()">Reprendre un fichier</button>
  <input type="file" id="reprise" accept=".json" style="display:none" onchange="reprendre(this)">
  <div class="msg" id="msg">Rien n'est envoyé sur Internet : le fichier reste sur votre ordinateur.</div>
</div></div>

<script>
var C = /*__CONSTANTES__*/null;
var ARMES = {E:"Épée", F:"Fleuret", S:"Sabre"};
var NOTE = null;

function $(id){ return document.getElementById(id); }
function get(o,c){ var p=c.split("."),v=o; for(var i=0;i<p.length;i++){ if(v==null) return ""; v=v[p[i]]; } return v==null?"":v; }
function set(o,c,v){ var p=c.split("."),x=o; for(var i=0;i<p.length-1;i++){ if(x[p[i]]==null) x[p[i]]={}; x=x[p[i]]; } x[p[p.length-1]]=v; }

var TXT = ["intitule","type_epreuve","date_debut","date_fin","cloture_annoncee",
  "extranet_annonce","hors_delai_annonce","lien_engagement","modalites_paiement",
  "remboursement","formule_equipes","directoire_technique","controle_materiel",
  "tenue_epreuves","securite","restauration","hebergement","resultats","recompenses",
  "infos_diverses","lieu.salle","lieu.adresse","lieu.cp","lieu.ville","lieu.acces",
  "organisateur.club","organisateur.contact","organisateur.tel","organisateur.email",
  "partenaires_titre"];

// Champ texte -> rubrique (mention) qui l'imprime dans la note.
// (adresse et contact : rubriques obligatoires, sans case — cf. MENTIONS_OBLIGATOIRES)
var MENTION_DU_CHAMP = {"lieu.acces":"acces_parking", "lien_engagement":"lien_engagement",
  "modalites_paiement":"modalites_paiement", "remboursement":"remboursement",
  "directoire_technique":"directoire_technique", "controle_materiel":"controle_materiel",
  "tenue_epreuves":"tenue_epreuves", "securite":"securite", "restauration":"restauration",
  "hebergement":"hebergement", "resultats":"resultats", "recompenses":"recompenses"};

// Element sous lequel s'affiche chaque rubrique obligatoire.
var ANCRE_OBLIGATOIRE = {"lieu_adresse":"lieu.adresse", "contact_organisateur":"organisateur.contact",
  "horaires":"tb", "tarifs":"tb", "hors_delai_helloasso":"hors_delai_annonce",
  "rappel_absence":"hors_delai_annonce", "formule":"formule_equipes", "arbitrage":"formule_equipes"};
// Intitule court affiche sous le champ (le detail et la base sont en infobulle).
var COURT_OBLIGATOIRE = {"lieu_adresse":"adresse", "contact_organisateur":"responsable, téléphone, courriel",
  "horaires":"horaires appel / scratch / début", "tarifs":"droits d'engagement",
  "hors_delai_helloasso":"hors délai ×3 sur HelloAsso", "rappel_absence":"frais dus en cas d'absence",
  "formule":"formule de la compétition", "arbitrage":"obligations d'arbitrage et contact CRA"};

// Champ qui porte la case d'une rubrique facultative (le premier de la table).
function champDeMention(cle){
  return Object.keys(MENTION_DU_CHAMP).filter(function(c){ return MENTION_DU_CHAMP[c] === cle; })[0];
}

// Les rubriques obligatoires sont toujours dans la note, meme si un ancien
// fichier .json les avait decochees.
function forcerObligatoires(mentions){
  C.mentions.forEach(function(x){ if(x.obligatoire) mentions[x.cle] = true; });
  return mentions;
}

// Coche la rubrique quand un champ VIDE recoit du texte ; ne la recoche pas
// tant que le club ne vide pas le champ (sa decoche est respectee).
function mentionAuto(avant, apres, cochee){
  return !cochee && !String(avant || "").trim() && !!String(apres || "").trim();
}

// Lignes de quotas d'arbitrage a imprimer : la ligne « equipes » seulement
// s'il y a au moins une epreuve par equipes.
function lignesArbitrage(epreuves, arb){
  var l = [arb.individuel];
  if((epreuves || []).some(function(e){ return e.type === "E"; })) l.push(arb.equipes);
  return l;
}

function noteVide(){
  var n = {_format:"note-organisation-lrege", _version:1, _saison:C.saison,
           lieu:{}, organisateur:{}, epreuves:[], mentions:{},
           logos:{club:null, partenaires:[]},
           niveau_engagement:"", championnat_regional:false};
  TXT.forEach(function(c){ set(n,c,""); });
  C.mentions.forEach(function(m){
    n.mentions[m.cle] = ["lieu_adresse","contact_organisateur","horaires","tarifs",
      "arbitrage","formule","rappel_absence","hors_delai_helloasso"].indexOf(m.cle) >= 0;
  });
  return n;
}

// ---------------------------------------------------------------------------
// Dates d'engagement — SEULE regle du reglement recopiee ici.
// Delais en jours francs : le jour de la cloture et celui de la competition ne
// comptent pas, d'ou J - (delai + 1). La cloture tombe donc toujours un
// mercredi. Croise avec regles.dates_cloture par tests/test_formulaire.py.
// ---------------------------------------------------------------------------
function datesEngagement(iso){
  if(!iso) return null;
  var p = iso.split("-");
  var d = new Date(Date.UTC(+p[0], +p[1]-1, +p[2]));
  if(isNaN(d.getTime())) return null;
  var wd = (d.getUTCDay() + 6) % 7;              // 0 = lundi … 5 = samedi, 6 = dimanche
  var jours = ["lundi","mardi","mercredi","jeudi","vendredi","samedi","dimanche"];
  function moins(n){ var x = new Date(d.getTime()); x.setUTCDate(x.getUTCDate()-n);
                     return x.toISOString().slice(0,10); }
  // Le modulo de JavaScript garde le signe : (0 - 3) % 7 vaut -3, pas 4.
  // On normalise, sinon le calcul diverge de Python pour les debuts en semaine.
  function recul(jour, cible){ return (((jour - cible) % 7) + 7) % 7 || 7; }
  var delai = wd === 5 ? C.delai_samedi : (wd === 6 ? C.delai_dimanche : null);
  return {
    jour: jours[wd],
    applicable: delai !== null,
    cloture: delai === null ? null : moins(delai + 1),
    extranet: moins(recul(wd, 0)),
    hors_delai: moins(recul(wd, 3))
  };
}

function planchersDuJour(eps, estSamedi, championnat){
  var equipes = eps.some(function(e){ return e.type === "E"; });
  var tries = eps.slice().sort(function(a,b){ return (a.appel||"99") < (b.appel||"99") ? -1 : 1; });
  var cle = equipes ? "equipes" : (estSamedi ? "samedi_sans_eq" : "sans_equipes");
  if(tries[0] && tries[0].arme === "S") cle = "sabre";
  var p = Object.assign({}, C.planchers[cle]);
  if(championnat && p.appel < C.championnat_appel_min) p.appel = C.championnat_appel_min;
  return p;
}

function init(){
  $("entete").textContent = "Ligue Régionale d'Escrime du Grand Est — saison " + C.saison;
  $("tampon").textContent = "Formulaire généré le " + C.genere_le + " d'après le " + C.source +
    ". En cas de modification du règlement, demandez la version à jour à la Ligue.";
  var s = $("type_epreuve");
  s.innerHTML = '<option value="">— à choisir —</option>';
  C.types.forEach(function(t){
    var o = document.createElement("option");
    o.value = t.cle; o.textContent = t.libelle;
    s.appendChild(o);
  });
  // Case « dans la note » SOUS le champ concerne, a la place des textes
  // d'aide. Rubriques obligatoires : cochees, grisees, non decochables.
  C.mentions.forEach(function(x){
    var ancre = x.obligatoire ? ANCRE_OBLIGATOIRE[x.cle] : champDeMention(x.cle);
    var e = ancre && $(ancre);
    if(!e) return;
    var bloc = e.closest(".f") || e.closest("section");
    var s = document.createElement("label");
    s.className = "dn no-print" + (x.obligatoire ? " obl" : "");
    s.title = x.libelle + (x.obligatoire ? " — obligatoire : " + x.base : "");
    s.innerHTML = '<input type="checkbox" id="m_'+x.cle+'"' + (x.obligatoire ? ' checked disabled' : '') + '>' +
      (x.obligatoire ? 'dans la note, <b>obligatoire</b> : ' + (COURT_OBLIGATOIRE[x.cle] || x.libelle)
       : 'dans la note');
    bloc.appendChild(s);
    if(!x.obligatoire) s.querySelector("input").addEventListener("change", lire);
  });
  TXT.forEach(function(c){ var e=$(c); if(e) e.addEventListener("input", lire); });
  Object.keys(MENTION_DU_CHAMP).forEach(function(c){
    var e = $(c); if(!e) return;
    e.addEventListener("focus", function(){ e._avant = e.value; });
    e.addEventListener("input", function(){
      var cle = MENTION_DU_CHAMP[c], box = $("m_" + cle);
      if(box && mentionAuto(e._avant, e.value, box.checked)){ box.checked = true; lire(); }
      e._avant = e.value;
    });
  });
  $("date_debut").addEventListener("change", proposerDates);
  NOTE = noteVide();
  afficher();
}

function afficher(){
  TXT.forEach(function(c){ var e=$(c); if(e) e.value = get(NOTE,c); });
  forcerObligatoires(NOTE.mentions);
  C.mentions.forEach(function(x){ var e=$("m_"+x.cle); if(e) e.checked = !!NOTE.mentions[x.cle]; });
  dessiner();
  vignettes();
  aides();
}

function lire(){
  TXT.forEach(function(c){ var e=$(c); if(e) set(NOTE,c,e.value); });
  // Le club ne connait pas le nombre d'equipes a l'avance : plus de saisie
  // (cles d'un ancien .json ignorees).
  delete NOTE.nb_equipes_engagees; delete NOTE.equipes_meme_jour;
  C.mentions.forEach(function(x){ var e=$("m_"+x.cle); if(e) NOTE.mentions[x.cle] = e.checked; });
  forcerObligatoires(NOTE.mentions);
  var t = C.types.filter(function(x){ return x.cle === NOTE.type_epreuve; })[0];
  NOTE.niveau_engagement = t ? t.niveau : "";
  NOTE.championnat_regional = NOTE.type_epreuve === "Championnat-Grand-Est";
  aides();
}

function aides(){
  var t = C.types.filter(function(x){ return x.cle === NOTE.type_epreuve; })[0];
  $("h_type").innerHTML = t
    ? ("Règlement : inscription par <b>" + (t.niveau === "club" ? "le club" : "la Ligue Régionale") + "</b>")
    : "";
  var d = datesEngagement(NOTE.date_debut);
  if(d){
    $("h_jour").innerHTML = "Début un <b>" + d.jour + "</b>" +
      (d.applicable ? "" : " — le règlement ne fixe de délai que pour un début le samedi ou le dimanche");
    $("h_cloture").innerHTML = d.cloture ? ("Règlement : <b>" + fr(d.cloture) + "</b> à 23h59 (mercredi)") : "";
    $("h_extranet").innerHTML = "Règlement : <b>" + fr(d.extranet) + "</b> à 23h59 (lundi)";
    $("h_hd").innerHTML = "Règlement : <b>" + fr(d.hors_delai) + "</b> à 23h59 (jeudi), dernier délai";
  } else {
    ["h_jour","h_cloture","h_extranet","h_hd"].forEach(function(i){ $(i).textContent = ""; });
  }
  var jours = grouper();
  var txt = [];
  Object.keys(jours).sort().forEach(function(j){
    var dd = j ? new Date(j + "T12:00:00") : null;
    var p = planchersDuJour(jours[j], dd && dd.getDay() === 6, NOTE.championnat_regional);
    txt.push((j ? fr(j) : "journée sans date") + " — " + p.libelle +
             " : appel " + p.appel + ", scratch " + p.scratch + ", début " + p.debut);
  });
  $("h_planchers").innerHTML = txt.length
    ? ("Horaires planchers du règlement (ils portent sur la <b>première catégorie</b> de chaque journée) :<br>" + txt.join("<br>"))
    : "";
  $("h_formule").innerHTML = "Individuel : " + C.formule_individuel +
    (NOTE.epreuves.some(function(e){ return e.type === "E"; })
      ? "<br>Par équipes : la formule du règlement, selon le nombre d'équipes engagées, est imprimée dans la note." : "");
}

function fr(iso){ var p = iso.split("-"); return p[2] + "/" + p[1] + "/" + p[0]; }

function grouper(){
  var j = {};
  NOTE.epreuves.forEach(function(e){ var k = e.jour || NOTE.date_debut || "";
    (j[k] = j[k] || []).push(e); });
  return j;
}

function proposerDates(){
  lire();
  var d = datesEngagement($("date_debut").value);
  if(!d) return;
  if(!NOTE.date_fin){ NOTE.date_fin = $("date_debut").value; $("date_fin").value = NOTE.date_fin; }
  if(d.cloture && !NOTE.cloture_annoncee){ NOTE.cloture_annoncee = d.cloture; $("cloture_annoncee").value = d.cloture; }
  if(!NOTE.extranet_annonce){ NOTE.extranet_annonce = d.extranet; $("extranet_annonce").value = d.extranet; }
  if(!NOTE.hors_delai_annonce){ NOTE.hors_delai_annonce = d.hors_delai; $("hors_delai_annonce").value = d.hors_delai; }
  NOTE.epreuves.forEach(function(e){ if(!e.jour) e.jour = $("date_debut").value; });
  afficher();
}

function opts(i,k,vals,cur,libs){
  var h = '<select data-i="'+i+'" data-k="'+k+'">';
  vals.forEach(function(v){ h += '<option value="'+v+'"'+(v===cur?' selected':'')+'>'+((libs&&libs[v])||v)+'</option>'; });
  return h + '</select>';
}

function dessiner(){
  var tb = $("tb"); tb.innerHTML = "";
  NOTE.epreuves.forEach(function(e,i){
    var tr = document.createElement("tr");
    tr.innerHTML =
      '<td><input type="date" data-i="'+i+'" data-k="jour" value="'+(e.jour||"")+'"></td>'+
      '<td>'+opts(i,"categorie",C.categories,e.categorie,C.categories_lib)+'</td>'+
      '<td>'+opts(i,"arme",["E","F","S"],e.arme,ARMES)+'</td>'+
      '<td>'+opts(i,"genre",["H","D","M"],e.genre,{H:"Hommes",D:"Dames",M:"Mixte"})+'</td>'+
      '<td>'+opts(i,"type",["I","E"],e.type,{I:"Indiv.",E:"Équipes"})+'</td>'+
      '<td><input type="time" data-i="'+i+'" data-k="appel" value="'+(e.appel||"")+'"></td>'+
      '<td><input type="time" data-i="'+i+'" data-k="scratch" value="'+(e.scratch||"")+'"></td>'+
      '<td><input type="time" data-i="'+i+'" data-k="debut" value="'+(e.debut||"")+'"></td>'+
      '<td><input type="number" style="width:56px" data-i="'+i+'" data-k="tarif" value="'+(e.tarif==null?"":e.tarif)+'"></td>'+
      '<td><input type="number" style="width:56px" data-i="'+i+'" data-k="tarif_hors_delai" value="'+(e.tarif_hors_delai==null?"":e.tarif_hors_delai)+'"></td>'+
      '<td><input type="number" style="width:56px" data-i="'+i+'" data-k="effectif_prevu" value="'+(e.effectif_prevu==null?"":e.effectif_prevu)+'"></td>'+
      '<td><button class="sup no-print" onclick="supprimer('+i+')">×</button></td>';
    tb.appendChild(tr);
  });
  tb.querySelectorAll("input,select").forEach(function(el){
    el.addEventListener("change", function(){
      var i = +el.dataset.i, k = el.dataset.k, v = el.value;
      if(["tarif","tarif_hors_delai","effectif_prevu"].indexOf(k) >= 0) v = (v === "" ? null : +v);
      NOTE.epreuves[i][k] = v;
      if(k === "categorie" || k === "type") tarifReglement(i);
      dessiner(); aides();
    });
  });
}

function tarifReglement(i){
  var e = NOTE.epreuves[i];
  var mode = e.type === "E" ? "equipes" : "individuel";
  var b = C.tarifs[e.categorie], h = C.tarifs_hors_delai[e.categorie];
  if(b) e.tarif = b[mode];
  e.tarif_hors_delai = h ? h[mode] : null;
}

function ajouter(){
  NOTE.epreuves.push({jour: NOTE.date_debut || "", categorie:"M15", arme:"F", genre:"H",
    type:"I", appel:"", scratch:"", debut:"", tarif:null, tarif_hors_delai:null,
    effectif_prevu:null});
  tarifReglement(NOTE.epreuves.length - 1);
  dessiner(); aides();
}

function supprimer(i){ NOTE.epreuves.splice(i,1); dessiner(); aides(); }

function appliquerPlanchers(){
  var jours = grouper();
  Object.keys(jours).forEach(function(j){
    var eps = jours[j];
    var dd = j ? new Date(j + "T12:00:00") : null;
    var p = planchersDuJour(eps, dd && dd.getDay() === 6, NOTE.championnat_regional);
    var tries = eps.slice().sort(function(a,b){ return (a.appel||"99") < (b.appel||"99") ? -1 : 1; });
    if(tries[0]){ tries[0].appel = p.appel; tries[0].scratch = p.scratch; tries[0].debut = p.debut; }
    eps.forEach(function(e){ if(!e.appel){ e.appel = p.appel; e.scratch = p.scratch; e.debut = p.debut; } });
  });
  dessiner(); aides();
  message("Horaires planchers appliqués à la première épreuve de chaque journée.");
}

function message(t){ $("msg").textContent = t; }

// ---------------------------------------------------------------------------
// Logos — reduits dans le navigateur puis stockes en data URI dans le fichier.
// Rien n'est televerse : tout reste sur l'ordinateur du club.
// ---------------------------------------------------------------------------
function reduire(fichier, hauteurMax){
  return new Promise(function(res, rej){
    var fr = new FileReader();
    fr.onerror = function(){ rej("lecture impossible"); };
    fr.onload = function(){
      var img = new Image();
      img.onerror = function(){ rej("image illisible"); };
      img.onload = function(){
        var k = Math.min(1, hauteurMax / (img.height || hauteurMax));
        var w = Math.max(1, Math.round(img.width * k));
        var h = Math.max(1, Math.round(img.height * k));
        var cv = document.createElement("canvas");
        cv.width = w; cv.height = h;
        var cx = cv.getContext("2d");
        var png = /png|webp/i.test(fichier.type);
        if(!png){ cx.fillStyle = "#fff"; cx.fillRect(0,0,w,h); }
        cx.drawImage(img, 0, 0, w, h);
        res(cv.toDataURL(png ? "image/png" : "image/jpeg", 0.85));
      };
      img.src = fr.result;
    };
    fr.readAsDataURL(fichier);
  });
}

function chargerLogo(input, cible){
  var fichiers = Array.prototype.slice.call(input.files || []);
  if(!fichiers.length) return;
  var hauteur = cible === "club" ? 200 : 120;
  Promise.all(fichiers.map(function(f){
    return reduire(f, hauteur).then(function(uri){ return {nom:f.name, uri:uri}; })
                              .catch(function(){ return null; });
  })).then(function(res){
    var ok = res.filter(Boolean);
    if(!ok.length){ message("Aucune image lisible. Formats acceptés : PNG, JPEG, WebP."); }
    if(cible === "club"){
      if(ok[0]) NOTE.logos.club = ok[0].uri;
    } else {
      ok.forEach(function(x){
        if(NOTE.logos.partenaires.length < C.max_logos) NOTE.logos.partenaires.push(x.uri);
      });
      if(NOTE.logos.partenaires.length >= C.max_logos)
        message("Maximum de " + C.max_logos + " logos partenaires atteint.");
    }
    input.value = "";
    vignettes();
  });
}

function retirerLogo(i){
  if(i === -1) NOTE.logos.club = null; else NOTE.logos.partenaires.splice(i,1);
  vignettes();
}

function poids(uri){ return Math.round((uri.length * 3 / 4) / 1024); }

function vignettes(){
  var d = $("vignettes"); d.innerHTML = "";
  function carte(uri, titre, i){
    var e = document.createElement("div");
    e.className = "vign";
    e.innerHTML = '<img src="'+uri+'" alt=""><div class="n">'+titre+' — '+poids(uri)+' Ko</div>'+
      '<button class="btn no-print" onclick="retirerLogo('+i+')">Retirer</button>';
    d.appendChild(e);
  }
  if(NOTE.logos.club) carte(NOTE.logos.club, "Logo du club", -1);
  NOTE.logos.partenaires.forEach(function(u,i){ carte(u, "Partenaire " + (i+1), i); });
  var total = (NOTE.logos.club ? poids(NOTE.logos.club) : 0) +
    NOTE.logos.partenaires.reduce(function(a,u){ return a + poids(u); }, 0);
  $("h_logos").innerHTML = NOTE.logos.partenaires.length + " logo(s) partenaire sur " +
    C.max_logos + " — poids total des images : <b>" + total + " Ko</b>" +
    (total > 2000 ? " (fichier volumineux, pensez à des images plus légères)" : "");
}

// ---------------------------------------------------------------------------
// Note du club — c'est la note que le club imprime et publie. La mise en page
// suit celle du generateur NotesOrga ; les valeurs reglementaires viennent des
// constantes injectees depuis regles.py (aucune regle reecrite ici).
// ---------------------------------------------------------------------------
function esc(t){ return String(t==null?"":t).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;"); }
function mm(c){ return !!NOTE.mentions[c]; }
// Montant annonce par le club ; a defaut, bareme du reglement, signale.
function montant(declare, bareme){
  if(declare != null) return declare + " €";
  if(bareme == null) return "non prévu au règlement";
  return bareme + " € (barème)";
}
function phraseEngagement(niveau){
  return niveau ? (C.phrase_engagement[niveau === "club" ? "club" : "ligue"] || "") : "";
}
// Formule par equipes du reglement, pour chaque nombre d'equipes. « Meme
// jour que l'individuel » : deduit des dates des epreuves saisies.
function formuleEquipes(eps){
  var eq = (eps || []).filter(function(e){ return e.type === "E"; });
  if(!eq.length) return [];
  var jourInd = {};
  eps.forEach(function(e){ if(e.type !== "E") jourInd[e.jour || ""] = 1; });
  var memeJour = eq.every(function(e){ return jourInd[e.jour || ""]; });
  var F = C.formules_equipes;
  return F.petits.map(function(x){ return x[0] + " équipes : " + x[1]; })
    .concat(["5 équipes et plus : " + (memeJour ? F.plus_meme_jour : F.plus_autre_jour)]);
}
function libCat(c){ return (C.categories_lib && C.categories_lib[c]) || c; }
function libEp(e){
  return (libCat(e.categorie)||"?") + " " + (ARMES[e.arme]||"?") + " " +
    ({H:"Hommes",D:"Dames",M:"Mixte"}[e.genre]||"") + " — " +
    (e.type === "E" ? "par équipes" : "individuel");
}
var MOIS = ["janvier","février","mars","avril","mai","juin","juillet","août",
            "septembre","octobre","novembre","décembre"];
function jolie(iso){
  if(!iso) return "";
  var p = iso.split("-"), d = new Date(iso + "T12:00:00");
  var j = ["dimanche","lundi","mardi","mercredi","jeudi","vendredi","samedi"][d.getDay()];
  return j + " " + (+p[2]) + " " + MOIS[+p[1]-1] + " " + p[0];
}

function apercuHtml(){
  lire();
  var L = [], n = 0;
  // Le titre reste sur la meme page que son premier bloc (pas de titre
  // orphelin en bas de page).
  function sec(titre, corps){
    if(!corps) return;
    var m = corps.match(/^(<(p|ul|table)\b[\s\S]*?<\/\2>)([\s\S]*)$/);
    var tete = m ? m[1] : corps, reste = m ? m[3] : "";
    // « jour » ou phrase d'introduction suivie d'un tableau court : ensemble
    var t2 = reste.match(/^(<table\b[\s\S]*?<\/table>)([\s\S]*)$/);
    if(m && m[2] === "p" && t2 && (t2[1].match(/<tr>/g) || []).length <= 16){ tete += t2[1]; reste = t2[2]; }
    L.push('<div class="k"><h2>' + (++n) + ". " + titre + "</h2>" + tete + "</div>" + reste);
  }
  function ul(items){ return items.length ? "<ul>" + items.map(function(x){ return "<li>"+x+"</li>"; }).join("") + "</ul>" : ""; }
  function tbl(head, rows){
    return "<table><thead><tr>" + head.map(function(h){ return "<th>"+esc(h)+"</th>"; }).join("") + "</tr></thead>" +
      rows.map(function(r){ return "<tr>" + r.map(function(c){ return "<td>"+esc(c)+"</td>"; }).join("") + "</tr>"; }).join("") +
      "</table>";
  }

  var t = C.types.filter(function(x){ return x.cle === NOTE.type_epreuve; })[0];
  var dates = jolie(NOTE.date_debut) + (NOTE.date_fin && NOTE.date_fin !== NOTE.date_debut ? " et " + jolie(NOTE.date_fin) : "");
  var id = ["Épreuve : " + esc(t ? t.libelle : "—"),
            "Catégories : " + esc([...new Set(NOTE.epreuves.map(function(e){ return libCat(e.categorie); }))].join(", ") || "—"),
            "Date : " + esc(dates || "—"),
            "Lieu : " + esc(NOTE.lieu.salle || "—")];
  if(mm("lieu_adresse")) id.push("Adresse : " + esc([NOTE.lieu.adresse, NOTE.lieu.cp, NOTE.lieu.ville].filter(Boolean).join(" ")));
  id.push("Club organisateur : " + esc(NOTE.organisateur.club || "—"));
  if(mm("contact_organisateur")) id.push("Responsable : " + esc([NOTE.organisateur.contact, NOTE.organisateur.tel, NOTE.organisateur.email].filter(Boolean).join(" — ") || "—"));
  if(mm("acces_parking") && NOTE.lieu.acces) id.push("Accès / stationnement : " + esc(NOTE.lieu.acces));
  sec("La compétition", ul(id));

  if(mm("horaires") && NOTE.epreuves.length){
    var jours = grouper(), h = "";
    Object.keys(jours).sort().forEach(function(j){
      h += "<p><b>" + esc(jolie(j)) + "</b></p>" +
        tbl(["Épreuve","Appel","Scratch","Début"],
            jours[j].map(function(e){ return [libEp(e), e.appel||"", e.scratch||"", e.debut||""]; }));
    });
    sec("Programme et horaires", h);
  }

  // Une seule phrase : qui engage (niveau fixe par le reglement, I.E), puis
  // les precisions du club.
  var eng = "<p>" + phraseEngagement(t ? t.niveau : "") +
    (mm("lien_engagement") && NOTE.lien_engagement ? " " + esc(NOTE.lien_engagement) : "") + "</p>";
  if(mm("tarifs") && NOTE.epreuves.length){
    eng += tbl(["Épreuve","Droit d'engagement","Hors délai (×3)"],
      NOTE.epreuves.map(function(e){
        var mode = e.type === "E" ? "equipes" : "individuel";
        return [libEp(e), montant(e.tarif, (C.tarifs[e.categorie]||{})[mode]),
                montant(e.tarif_hors_delai, (C.tarifs_hors_delai[e.categorie]||{})[mode])]; }));
  }
  var puces = [];
  if(NOTE.cloture_annoncee) puces.push("Clôture des engagements : <b>" + esc(jolie(NOTE.cloture_annoncee)) + "</b> à 23h59.");
  if(NOTE.extranet_annonce) puces.push("Extranet ouvert aux retardataires jusqu'au <b>" + esc(jolie(NOTE.extranet_annonce)) + "</b> à 23h59.");
  if(NOTE.hors_delai_annonce) puces.push("Engagement hors délai (×3) jusqu'au <b>" + esc(jolie(NOTE.hors_delai_annonce)) + "</b> à 23h59. Aucune inscription au-delà.");
  if(mm("hors_delai_helloasso")) puces.push("Le règlement du hors délai s'effectue sur HelloAsso avant la date indiquée : " + esc(C.lien_helloasso_hd) + " (lien réduit : " + esc(C.lien_helloasso_hd_court) + ").");
  eng += ul(puces);
  if(mm("rappel_absence")) eng += "<p>En cas d'absence d'un tireur engagé — sauf force majeure — les frais d'engagement restent dus.</p>";
  if(mm("remboursement") && NOTE.remboursement) eng += "<p>Remboursement : " + esc(NOTE.remboursement) + "</p>";
  if(mm("modalites_paiement") && NOTE.modalites_paiement) eng += "<p>Modalités de règlement : " + esc(NOTE.modalites_paiement) + "</p>";
  sec("Engagements", eng);

  if(mm("arbitrage")){
    var arb = lignesArbitrage(NOTE.epreuves, C.arbitrage).concat([
               "Niveau requis : <b>" + esc(C.niveau_arbitre_min) + " minimum</b>. Arbitres départementaux avec l'accord de la présidente de la CRA, " + esc(C.presidente_cra) + " (" + esc(C.contact_cra) + ").",
               "Présence dès le début de la journée de compétition."]);
    sec("Arbitrage", ul(arb));
  }
  if(mm("formule")) sec("Formule de la compétition",
    "<p>" + (formuleEquipes(NOTE.epreuves).length ? "<b>Individuel :</b> " : "") + esc(C.formule_individuel) + "</p>" +
    (formuleEquipes(NOTE.epreuves).length
      ? "<p><b>Par équipes</b>, selon le nombre d'équipes engagées :</p>" + ul(formuleEquipes(NOTE.epreuves).map(esc)) : "") +
    (NOTE.formule_equipes ? "<p>Précisions : " + esc(NOTE.formule_equipes) + "</p>" : ""));

  var cadre = "";
  [["directoire_technique","Directoire technique"],["controle_materiel","Matériel"],
   ["tenue_epreuves","Épreuves et tenues"],["securite","Sécurité"]].forEach(function(x){
    if(mm(x[0]) && NOTE[x[0]]) cadre += "<p><b>" + x[1] + " :</b> " + esc(NOTE[x[0]]) + "</p>";
  });
  sec("Cadre technique et sécurité", cadre);

  var prat = [];
  [["restauration","Restauration"],["hebergement","Hébergement"],
   ["resultats","Résultats"],["recompenses","Récompenses"]].forEach(function(x){
    if(mm(x[0]) && NOTE[x[0]]) prat.push(x[1] + " : " + esc(NOTE[x[0]]));
  });
  if(NOTE.infos_diverses) prat.push(esc(NOTE.infos_diverses));
  sec("Informations pratiques", ul(prat));

  var band = "";
  if(NOTE.logos.partenaires.length){
    band = '<div class="partenaires"><div class="l">' +
      esc(NOTE.partenaires_titre || "Avec le soutien de") + '</div><div class="b">' +
      NOTE.logos.partenaires.map(function(u){ return '<img src="'+u+'" alt="">'; }).join("") +
      '</div></div>';
  }

  return '<!DOCTYPE html><html lang="fr"><head><meta charset="UTF-8"><title>' +
    esc(NOTE.intitule || "Note d'organisation") + '</title><style>' +
    '@page{size:A4;margin:16mm}' +
    'body{font-family:Georgia,serif;color:#1a2233;max-width:800px;margin:0 auto;padding:24px;line-height:1.45;font-size:11pt}' +
    '.bandeau{background:#FFF3CD;color:#856404;border:1px solid #F0D48A;border-radius:6px;padding:8px 12px;font-family:system-ui,sans-serif;font-size:9pt;margin-bottom:16px}' +
    '.logos{display:flex;justify-content:space-between;align-items:center;min-height:14mm;margin-bottom:8px}' +
    '.logos img{max-height:26mm;max-width:70mm;object-fit:contain}' +
    '.logos img.ligue{max-height:18mm;max-width:30mm;margin-left:auto}' +
    'thead{display:table-header-group}tr,li{break-inside:avoid}h2{break-after:avoid}' +
    '.k{break-inside:avoid}p,li{orphans:2;widows:2}' +
    'h1{font-size:19pt;line-height:1.2;color:#1F3864;margin:0 0 2px}' +
    '.st{color:#6B7A99;font-size:10pt;margin-bottom:10px;border-bottom:2px solid #C9A84C;padding-bottom:8px}' +
    'h2{font-size:12pt;color:#1F3864;margin:16px 0 6px;border-left:4px solid #C9A84C;padding-left:8px}' +
    'table{border-collapse:collapse;width:100%;margin:6px 0;font-size:9.5pt}' +
    'th{background:#1F3864;color:#fff;text-align:left;padding:4px 8px}' +
    'td{border-bottom:1px solid #dde3f0;padding:3px 8px}' +
    'ul{margin:4px 0 4px 18px}li{margin:2px 0}p{margin:5px 0}' +
    '.partenaires{margin-top:26px;border-top:2px solid #C9A84C;padding-top:10px}' +
    '.partenaires .l{font-size:9pt;color:#6B7A99;margin-bottom:7px;text-transform:uppercase;letter-spacing:1px}' +
    '.partenaires .b{display:flex;flex-wrap:wrap;gap:14px;align-items:center}' +
    '.partenaires img{max-height:16mm;max-width:38mm;object-fit:contain}' +
    '</style></head><body>' +
    // Rangee des logos (club a gauche, Ligue a droite), puis le titre sur
    // toute la largeur.
    '<div class="logos">' +
    (NOTE.logos.club ? '<img src="'+NOTE.logos.club+'" alt="">' : '') +
    (C.logo_ligue ? '<img class="ligue" src="'+C.logo_ligue+'" alt="Ligue Régionale d\'Escrime du Grand Est">' : '') +
    '</div>' +
    '<h1>' + esc(NOTE.intitule || "Note d'organisation") + '</h1>' +
    '<div class="st">Note d\'organisation — saison ' + esc(C.saison) + '</div>' +
    L.join("") + band + '</body></html>';
}

function imprimer(){
  var w = window.open("", "_blank");
  if(!w){ message("Autorisez les fenêtres surgissantes pour imprimer la note."); return; }
  w.document.write(apercuHtml());
  w.document.close();
  // laisse aux logos le temps de s'afficher avant la boite d'impression
  setTimeout(function(){ w.focus(); w.print(); }, 400);
}

function nomFichier(){
  var base = (NOTE.organisateur.club || NOTE.intitule || "note_organisation");
  base = base.replace(/[^A-Za-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 40);
  var d = (NOTE.date_debut || "").replace(/-/g, "");
  return "note_" + base + (d ? "_" + d : "") + ".json";
}

function enregistrer(){
  lire();
  NOTE._genere_le = new Date().toISOString().slice(0,10);
  var blob = new Blob([JSON.stringify(NOTE, null, 2)], {type:"application/json"});
  var a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = nomFichier();
  document.body.appendChild(a); a.click(); document.body.removeChild(a);
  setTimeout(function(){ URL.revokeObjectURL(a.href); }, 2000);
  message("Fichier « " + a.download + " » enregistré. Vous pouvez l'envoyer à la Ligue pour contrôle (facultatif).");
}

function reprendre(input){
  var f = input.files && input.files[0];
  if(!f) return;
  var r = new FileReader();
  r.onload = function(){
    try {
      var n = JSON.parse(r.result);
      if(n._format !== "note-organisation-lrege") throw 0;
      NOTE = Object.assign(noteVide(), n);
      NOTE.lieu = Object.assign({}, n.lieu || {});
      NOTE.organisateur = Object.assign({}, n.organisateur || {});
      NOTE.mentions = Object.assign(noteVide().mentions, n.mentions || {});
      NOTE.epreuves = n.epreuves || [];
      NOTE.logos = {club: (n.logos || {}).club || null,
                    partenaires: ((n.logos || {}).partenaires || []).slice(0, C.max_logos)};
      afficher();
      message("Fichier « " + f.name + " » rechargé." +
        (n._saison && n._saison !== C.saison
          ? " Attention : il a été créé pour la saison " + n._saison + "."
          : ""));
    } catch(e){
      message("Ce fichier n'est pas une note d'organisation enregistrée depuis ce formulaire.");
    }
    input.value = "";
  };
  r.readAsText(f);
}

init();
</script>
</body>
</html>
"""
