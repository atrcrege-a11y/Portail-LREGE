# CARTOGRAPHIE — NotesOrga

> Import, contrôle et génération des notes d'organisation — port **5007** — v1.9
> Module du Portail LREGE. Source réglementaire unique : **Règlement LREGE 2026-2027 V2** (16/10/2026).

---

## 1. Rôle

Import assisté d'une note existante (PDF / DOCX) **ou** saisie manuelle → confrontation au
règlement LREGE en direct → génération d'une note d'organisation conforme (HTML imprimable,
PDF, Markdown).

Principe directeur : **aucune règle n'est déduite du code ni extrapolée**. Ce que le
règlement ne tranche pas est remonté comme avertissement, jamais résolu silencieusement.

## 2. Fichiers

| Fichier | Lignes | Rôle |
|---------|--------|------|
| `regles.py` | ~550 | Constantes du règlement + `controler(note)` → liste d'anomalies |
| `generateur.py` | ~330 | `construire()` → structure de la note ; rendus `en_markdown` / `en_html` / `en_pdf` |
| `formulaire_club.py` | ~430 | Génère le formulaire autonome diffusé aux clubs (HTML unique, hors ligne) |
| `remarques.py` | ~170 | « Remarques au club » : `construire` / `en_texte` / `en_pdf` à partir de `regles.controler` |
| `importateur.py` | ~330 | `extraire()` PDF/DOCX + `detecter()` → champs détectés avec extrait source |
| `app.py` | ~230 | Flask 5007, persistance JSON atomique, routes API |
| `templates/index.html` | ~700 | Interface : formulaire + panneau de contrôle temps réel |
| `tests/test_regles.py` | 32 cas | Moteur de règles — `python tests/test_regles.py` |
| `tests/test_app.py` | 53 assertions | Bout-en-bout Flask + PDF + remarques au club — `python tests/test_app.py` |
| `tests/test_import.py` | 106 assertions | Import PDF et DOCX sur fixtures générées — `python tests/test_import.py` |
| `tests/test_formulaire.py` | 96 assertions | Formulaire club + **comparaison JS/Python des dates sur 730 jours** — `python tests/test_formulaire.py` |
| `static/logo_lrege.png` | — | Logo LREGE apposé d'office sur toute note — **remplacer ce fichier suffit** |
| `static/logo_lrege_negatif.png` | — | Version blanc sur fond noir, non utilisée — conservée pour mémoire |
| `data/notes.json` | — | Notes enregistrées (écriture atomique `.tmp` + `os.replace`) |

## 3. Constantes réglementaires (regles.py)

| Constante | Contenu |
|-----------|---------|
| `PLANCHERS` | 4 cas d'horaires planchers (équipes 9h / sabre 9h / sans équipes 10h / samedi sans équipes 11h) |
| `CHAMPIONNAT_APPEL_MIN` | `09:00` — pas d'appel avant 9h aux championnats régionaux |
| `TARIFS`, `TARIFS_HORS_DELAI` | Droits d'engagement ; M13 hors délai ajouté (30 € / 90 €) : la table du règlement l'omet, confirmé par l'ATR le 11/12/2026 |
| `DELAI_SAMEDI` / `DELAI_DIMANCHE` | 9 / 10 **jours francs** → la clôture tombe toujours le **mercredi** précédant la semaine de compétition, pour un début samedi comme dimanche |
| `NIVEAU_ENGAGEMENT` | 22 types d'épreuve → `club` ou `ligue` (2026-2027 : `ER1-H2036`, ex-`ER1-H2032`) |
| `BAREME_ARBITRES` | Officiel — `BAREME_SOURCE` = informations financières FFE 2026-2027, `BAREME_PROVISOIRE = False` (montants inchangés) |
| `PRESIDENTE_CRA`, `CONTACT_CRA` | « Auxane Cholley », arbitrage@escrime-grandest.fr (règlement p.6). **Seul endroit à changer** au renouvellement de la CRA ; imprimés dans la rubrique Arbitrage (note et formulaire) |
| `LIEN_HELLOASSO_HD`, `LIEN_HELLOASSO_HD_COURT` | Lien permanent HelloAsso hors délai + https://tinyurl.com/hdlrege (règlement p.11), imprimés quand la mention `hors_delai_helloasso` est cochée |
| `FORMULES_EQUIPES` | 2 → finale ; 3 → poule de 3 ; 4 → demies + 3e place ; 5+ selon le jour |
| `MENTIONS` | 20 rubriques — **usage LREGE, hors règlement régional** → jamais bloquant. Elles pilotent aussi le contenu de la note générée : décocher retire la rubrique |

Fonctions : `dates_cloture(date)`, `planchers_du_jour(...)`, `arbitres_dus_individuel(n)`,
`arbitres_dus_equipes(n)`, `formule_equipes(n, meme_jour)`, `controler(note)`, `synthese(anomalies)`.

## 4. Codes de contrôle

**Rien n'est jamais bloqué** : la saisie, l'enregistrement et les exports restent toujours
possibles. Les clés internes (`bloquant` / `avertissement` / `info`) sont conservées — elles
servent de classes CSS, de clés JSON et d'assertions de test — mais l'interface affiche
`LIBELLES_NIVEAU` : « écart au règlement », « à vérifier », « information ». Ne pas renommer
les clés : les tests et le CSS s'appuient dessus.

Dans le panneau de contrôle, chaque compteur est un filtre : un clic n'affiche que ce niveau,
un second l'annule, un compteur à zéro est désactivé.


| Code | Niveau | Objet |
|------|--------|-------|
| C00-C01 | bloquant | Dates absentes / incohérentes |
| C02 | avertissement | Début hors samedi/dimanche → délai non prévu au règlement |
| C03-C06 | bloquant / avert. | Clôture et limite hors délai |
| C07-C09 | bloquant / avert. | Niveau d'engagement (club vs Ligue) |
| C10-C15 | bloquant / avert. | Épreuves manquantes, tarifs, tarifs hors délai |
| C16-C18 | bloquant / avert. | Horaires incomplets, écarts appel→scratch→début |
| C19 | avertissement | Rappel championnat régional (pas d'appel avant 9h). Plus de C19 en sabre : le plancher sabre prime (décision ATR du 11/12/2026) |
| C20-C22 | bloquant / info | Plancher horaire de la journée |
| C23-C24 | bloquant / avert. | 3e place en individuel, formule par équipes |
| C25-C26 | avertissement | Rappel arbitrage, mentions manquantes |
| C27 | avertissement | Tarif hors délai non annoncé |
| C28 | bloquant | Épreuve datée hors de la période annoncée |
| C29 | avertissement | Période de plus de 3 jours — erreur de mois probable |
| C30 | avertissement | La date annoncée en clôture est en réalité le lundi d'ouverture extranet |
| C31 | avertissement | Date d'ouverture extranet annoncée ≠ lundi précédant la compétition |
| C32 | bloquant | Quotas d'arbitrage **annoncés** (lus par l'import, `arbitrage_annonce`) ≠ barème p.6 (`arbitres_dus_individuel` / `arbitres_dus_equipes`) ; ER1, ER1-H2036, ER2, autres ER, Championnat Grand Est seulement (les EN suivent le barème FFE) |
| C33 | avertissement | Quotas rapportés à la durée de la compétition au lieu de « par arme et par journée » (compétition sur plusieurs jours seulement) |

## 5. Routes

| Route | Méthode | Rôle |
|-------|---------|------|
| `/` | GET | Interface |
| `/api/referentiel` | GET | Constantes du règlement pour l'UI |
| `/api/dates?date_debut=` | GET | Clôture / extranet / hors délai calculés |
| `/api/notes` | GET / POST | Liste (avec synthèse de conformité) / création |
| `/api/notes/<id>` | GET / PUT / DELETE | Lecture / mise à jour fusionnée / suppression |
| `/api/controler` | POST | Contrôle à la volée, sans enregistrement |
| `/api/apercu` / `/api/apercu/<id>` | POST / GET | Note rendue en HTML imprimable |
| `/api/export/md/<id>` | GET | Markdown |
| `/api/export/pdf/<id>` | GET | PDF reportlab |
| `/api/importer` | POST | Fichier PDF/DOCX → détections + texte source ; fichier **.json** du formulaire club → note complète, sans détection |
| `/api/remarques` / `/api/remarques/<id>` | POST / GET | Remarques au club : `{texte}` à copier, ou PDF avec `?format=pdf` |
| `/api/formulaire-club` | GET | Télécharge le formulaire autonome à diffuser aux clubs |

## 6. Import assisté

Formats : **PDF** (pdfplumber, texte + tableaux) et **DOCX** (python-docx, paragraphes + tableaux).
Le `.doc` (Word 97) est refusé avec un message explicite : convertir en .docx ou PDF depuis Word.

Règle centrale : **rien n'est complété depuis le barème du règlement.** Un tarif absent du
document reste vide et déclenche C12 au contrôle. Compléter d'office ferait passer au vert
une note que l'outil n'a pas su lire — c'est le seul mode de défaillance à exclure absolument.

| Détection | Condition retenue |
|-----------|-------------------|
| Épreuve | La ligne (ou la ligne de tableau) porte une catégorie **et trois horaires**. Deux horaires ou moins → ligne signalée « non exploitée » |
| Arme | Celle de la ligne ; à défaut celle du document **s'il n'en cite qu'une seule** (cas courant : arme dans le titre). Deux armes citées → aucune déduction, la ligne est signalée. Une arme déduite est marquée comme telle dans le panneau |
| Genre | « H / F », « Hommes / Dames » → **deux épreuves** créées, une par genre |
| Journée | Une ligne courte ne contenant qu'une date sert d'en-tête : les épreuves qui suivent lui sont rattachées |
| Année implicite | « jusqu'au lundi 21 septembre » est complété avec l'année du document, **et seulement si le document n'en cite qu'une**. Un quantième seul (« jeudi 24 ») n'est jamais complété |
| Tarif | Un montant en € sur une ligne portant une catégorie, et un seul montant sur cette ligne. Sinon → « montant non rattaché », à affecter à la main |
| Dates | Dates textuelles et numériques ; celles des lignes « clôture » et « hors délai » sont retirées des dates de compétition |
| Lieu, contacts | Code postal + ville, courriel, téléphone français |
| Niveau d'engagement | Formulation explicite « inscription/engagement par le(s) club(s) » ou « par la ligue » |
| Mentions | Présence de mots-clés dans le texte (arbitre, HelloAsso, restauration, directoire technique…) |

Chaque détection est renvoyée avec son **extrait source**, affiché dans l'interface à côté du
texte intégral extrait, et applicable individuellement.

Un PDF scanné (image sans couche texte) ne donne aucune détection : l'interface le dit et la
saisie reste manuelle. Aucun OCR n'est embarqué.

## 7. Formulaire club

Un seul fichier HTML, généré par `formulaire_club.py`, ouvrable hors ligne par le club :
ni compte, ni installation, ni requête réseau (vérifié par test). **Usage facultatif.**

Processus (décision du 11/12/2026) : **le club rédige et publie lui-même sa note** ; la Ligue
n'est pas un passage obligé et n'édite pas la note. Le club la transmet ; l'ATR la contrôle
(import PDF/DOCX, ou `.json` du formulaire par le même bouton d'import) et renvoie ses
remarques (bouton « Remarques au club », `remarques.py`). Le formulaire n'est qu'un outil
pour produire la note : son bouton **Imprimer / PDF** sort la note du club, à publier telle
quelle ; le `.json` sert à reprendre la saisie et, si le club le souhaite, au contrôle.

Types d'épreuve proposés (formulaire club et interface) : ER1, ER2, ER3, ER1 – H2036, Championnat Grand Est (`regles.TYPES_PROPOSES`, décision ATR du 11/12/2026). `NIVEAU_ENGAGEMENT` reste complet : une note d'un autre type reste lisible et contrôlée, affichée « hors liste ».
Le formulaire club ne demande plus le nombre d'équipes ni « équipes le même jour » (décision ATR du 11/12/2026 : le club ne les connaît pas à l'avance). Dès qu'une épreuve par équipes est saisie, la note imprime la formule du règlement pour 2, 3, 4 et 5 équipes et plus (`formuleEquipes`), « même jour » étant déduit des dates des épreuves ; le champ texte ne sert plus qu'aux précisions.
Chaque rubrique a sa case **« dans la note »** SOUS le champ qui la remplit, à la place des textes d'aide
(`MENTION_DU_CHAMP`, `champDeMention`). Les rubriques imposées par le règlement
(`regles.MENTIONS_OBLIGATOIRES` : horaires, formule, arbitrage, tarifs, rappel des frais dus
en cas d'absence, hors délai HelloAsso ; plus, par **choix de la Ligue hors règlement** (décision ATR du 11/12/2026), adresse de la salle et contact du responsable) sont affichées sous leur champ (`ANCRE_OBLIGATOIRE`), cochées, grisées et non
décochables ; `forcerObligatoires` les rétablit aussi dans un ancien `.json`.
Une rubrique (mention) se coche d'elle-même quand le club saisit du texte dans un champ vide
(`MENTION_DU_CHAMP`, `mentionAuto`) ; une décoche du club est respectée. La ligne de quotas
« équipes » n'est imprimée que s'il y a une épreuve par équipes (`lignesArbitrage`). Ces deux
fonctions sont testées sous node par `tests/test_formulaire.py`.

**Le formulaire aide à la saisie mais ne juge pas.** Il affiche et pré-remplit les valeurs du
règlement (tarif de la catégorie, horaires planchers, dates d'engagement, niveau d'inscription)
sans rendre de verdict : le contrôle reste rendu une seule fois, côté ATR, par `regles.py`.
C'est ce qui évite d'avoir deux moteurs de règles à maintenir.

Les constantes sont **injectées à la génération** depuis `regles.py` — une seule source de
vérité. Le fichier porte la saison et sa date de génération ; un règlement modifié impose de
régénérer et rediffuser. Un `.json` d'une autre saison est accepté à l'import mais signalé.

### Logos

`note["logos"] = {"club": <data URI>, "partenaires": [<data URI>, …]}`, plus
`partenaires_titre`. Le club dépose ses images dans le formulaire : elles sont **réduites
dans son navigateur** (hauteur max 200 px pour le club, 120 px pour les partenaires, PNG
conservé, sinon JPEG q0,85) puis stockées en data URI dans le `.json`. Rien n'est téléversé.
Plafond : 8 logos partenaires (`generateur.MAX_LOGOS_PARTENAIRES`).

`generateur.logos()` valide chaque image — préfixe data URI, base64 décodable, octets de
signature PNG/JPEG/GIF/RIFF — et **ignore silencieusement** ce qui ne passe pas : un logo
cassé ne doit jamais empêcher l'édition de la note. Rendu : logo du club en tête (26 mm max),
bandeau partenaires en pied (16 mm), en HTML comme en PDF. L'interface ATR permet d'ajouter,
remplacer et retirer les logos reçus.

### Logo de la ligue

Le logo LREGE figure **d'office** sur toute note, en haut à droite (20 mm), en HTML comme en
PDF. Il ne dépend d'aucune mention et ne peut pas être décoché — c'est un test.

`generateur.logo_ligue()` lit `static/logo_lrege.png` au premier appel et met le résultat en
cache. **Pour changer le logo, remplacer ce fichier — aucun code à toucher** ; il est aussi
injecté dans le formulaire club à la génération, donc régénérer le formulaire après un
remplacement. Fichier absent ou illisible : pas de logo, pas d'erreur (testé).

Source actuelle : copie de `SYNESC/static/logo_lrege_excel.png` (version positive, noir sur
blanc, **115 × 80 px**). À 20 mm de haut cela fait environ 100 dpi — correct à l'écran, juste
pour l'impression. Un fichier de meilleure définition déposé au même chemin corrige tout.

### Note du club (Imprimer / PDF)

`apercuHtml()` produit **la note du club** (plus de bandeau « indicatif ») : logo du club mis
en avant à gauche, logo LREGE plus petit à droite, en-têtes de tableau répétés à chaque page.
Sa mise en page reprend celle de `generateur.py` (duplication de présentation, assumée) ;
aucune règle n'y est évaluée, les valeurs réglementaires viennent des constantes injectées.

### Remarques au club

`remarques.py` reformule le résultat de `regles.controler` pour le club : écarts au règlement,
puis points à vérifier, une phrase par point avec la section et la page du règlement 2026-2027
V2 (`SECTIONS`), sans code interne ni niveau « information ». Doublons exacts fusionnés.
L'ATR relit le texte avant envoi : une erreur de lecture de l'import produit une remarque
fausse (ex. niveau d'engagement non reconnu).

**La seule règle recopiée en JavaScript** est le calcul des dates d'engagement
(`datesEngagement`). Elle est croisée avec `regles.dates_cloture` sur 730 jours par
`tests/test_formulaire.py` — ce test a déjà rattrapé une divergence réelle (le modulo de
JavaScript garde le signe des négatifs, contrairement à Python). Ne jamais ajouter une
deuxième règle en JS sans le même croisement.

## 8. Points d'attention

| Point | Description |
|-------|-------------|
| Plancher = première catégorie | Le règlement vise « les premières catégories » : le contrôle porte sur le premier appel de chaque journée, pas sur chaque épreuve |
| Sabre vs samedi / sans équipes | Tranché par l'ATR le 11/12/2026 : en sabre, le plancher sabre (appel 9h00) s'applique sans ambiguïté ; aucun avertissement |
| M13 hors délai | La table du règlement (p. 10) omet M13 ; l'ATR a confirmé le 11/12/2026 que le ×3 s'applique : 30 € individuel, 90 € équipes. Barème et contrôle C14 comme pour les autres catégories |
| Barème d'arbitrage | Officiel FFE 2026-2027 (`BAREME_PROVISOIRE = False`). La note générée cite `BAREME_SOURCE` ; à repasser en provisoire si la saison suivante démarre sans informations financières |
| Vétérans et arbitrage | Règlement 2026-2027 : la règle « vétérans fleuret/sabre, 3 à 8 tireurs → 1 arbitre » est supprimée. Régime unique 4-8 → 1, 9+ → 2, y compris vétérans. Retirée de `generateur.py` et `formulaire_club.py` (qui l'imprimaient encore alors que `regles.py` l'avait déjà abandonnée). Une note qui annonce encore « 3 à 8 » est relevée par C32 (quotas lus par l'import) |
| Tournois | Le règlement 2026-2027 range « ER ou tournois » en engagement club. Décision du 10/12/2026 : les tournois sont libres, NotesOrga n'interfère pas — pas de type `tournoi`, ne pas en ajouter |
| Annexe arbitrage | `generateur.estimation_arbitrage(note)` cumule les effectifs prévus **par journée, arme et type** (individuel / équipes), H, D et catégories confondus, puis applique `arbitres_dus_individuel` / `arbitres_dus_equipes` (règlement p.6). Avant 2026-12 le calcul était fait épreuve par épreuve : fleuret 3 H + 3 D affichait 0 + 0 au lieu de 1. Chiffre = maximum dû par un club qui engagerait tout l'effectif ; indicatif. Absente de l'aperçu du formulaire club |
| Formulaire hors ligne | `test_formulaire` interdit toute ressource chargée (src/href http, url(), @import, fetch) ; les seules URL tolérées dans le fichier sont les deux liens HelloAsso, affichés en texte |
| Mentions | Liste d'usage, pas une liste réglementaire limitative — statut avertissement assumé |
| Saison | `SAISON = "2026-2027"`. Un `.json` club 2025-2026 est signalé à l'import ; une note enregistrée avec `ER1-H2032` tombe en C07 (type absent) jusqu'à re-sélection. Le formulaire club doit être régénéré et rediffusé |
| Import ≠ validation | Les champs importés sont marqués « à vérifier » et doivent être relus avant enregistrement — l'extraction reste une aide à la saisie |
| Type d'épreuve | Jamais détecté à l'import et sans valeur par défaut : le choix est explicite, sinon C07 |
| Import — note de Châlons (12/2026) | Quatre règles issues d'une vraie note : (1) une phrase de clôture coupée en fin de ligne (« au plus / tard le… ») est recollée à la ligne précédente, « au plus tard » + « engag » vaut clôture, et sa date sort des dates de compétition ; (2) « Homme / Dame » au singulier → H et D ; (3) les tableaux sont une source secondaire : une épreuve déjà lue dans le texte n'est pas recréée avec le dernier jour lu ; (4) un montant unique sur une ligne citant plusieurs catégories est rattaché à chacune. Fixture texte dans `tests/test_import.py` (section 5bis) |
| Import — lieu et organisateur | `detecter_lieu_organisateur()` propose salle (ligne après « LIEU », sinon Salle/Gymnase/Complexe…), adresse (avant le CP), club (segment d'en-tête/pied « Cercle d'Escrime… » le plus fréquent) et responsable (nom avant téléphone/courriel). Toutes marquées `a_verifier` : **décochées** dans la fenêtre d'import, jamais appliquées sans clic. Niveau d'engagement : formulations longues « …sont effectués par les clubs » reconnues, jamais un verbe de paiement |
| Heures et catégories | `RE_HEURE` refuse une heure précédée d'une lettre : sans cela « M15 H » se lit « 15h00 ». Ne pas relâcher cette contrainte |
| Jours francs | Les délais du règlement excluent le jour de la clôture et celui de la compétition : `cloture = J - (delai + 1)`. Une soustraction directe donnerait le jeudi, jamais pratiqué. Les deux délais convergent sur le même mercredi — c'est la vérification de la lecture |
| Trois dates distinctes | Clôture (mercredi, jours francs), ouverture extranet retardataires (lundi), limite hors délai (jeudi). Les clubs annoncent souvent la seule date du lundi : C30 le dit sans traiter la note de fausse |
| Tarifs de la note générée | Le tableau des engagements imprime le **montant déclaré** (`epreuves[].tarif`), pas le barème : imprimer le barème masquerait un écart que le contrôle vient de signaler, et le tireur paierait autre chose que ce qui est écrit. À défaut de montant déclaré, le barème sert de valeur par défaut, suivi de « (barème règlement) » |
| Mentions ↔ note générée | Les mentions ne sont pas qu'une checklist de contrôle : `generateur.m()` les lit pour décider ce qui est écrit. Ajouter une rubrique = une entrée dans `MENTIONS` + un bloc dans `construire()` |

---

*Mettre à jour ce document à chaque changement de règle ou de code de contrôle.*
