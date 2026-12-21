# Robot Le Flair Foot

Chaque jour, le robot fabrique les vidéos des comptes publics, les **contrôle** et, si tu l'as allumée,
les **publie seul** :

1. il récupère les matchs du jour sur **football-data.org** (gratuit, 12 compétitions) ;
2. il choisit les gros matchs (compétition, clubs vitrines, classement serré) ;
3. l'**API Claude** cherche les absents sur des sites fiables, puis écrit le script
   (accroche, 3 raisons, le danger, le verdict, appel à l'action) ;
4. **ElevenLabs** lit le script et donne l'instant de chaque mot (sous-titres calés) ;
5. **Remotion** rend la vidéo **Match** (1080x1920) et la vidéo **Rapid** (3 à 5 matchs, musique seule) ;
6. il écrit les **légendes** pour TikTok, YouTube, Instagram et Facebook ;
7. il contrôle **tout le texte** (écrans, sous-titres, légendes) : un seul mot lié aux paris
   et la vidéo est bloquée, avec une alerte qui donne le mot trouvé ;
8. il t'envoie le script et les vidéos sur Telegram ;
9. si la publication est allumée (partie 4), chaque vidéo qui passe **tous les contrôles** part seule
   sur TikTok, YouTube, Instagram et Facebook via **Postiz**, sans validation de ta part ;
10. il vérifie ensuite, en plusieurs passages, que chaque réseau l'a bien mise en ligne, relance
   un réseau qui a refusé, et te fait le compte rendu sur Telegram.

## Ce qu'il te reste à brancher

### 1. Le dépôt GitHub
Crée un dépôt **privé** (par exemple `flair-robot`) et mets-y tout ce dossier, sauf
`engine/node_modules` (il se recrée tout seul).

### 2. Les secrets
Dans le dépôt : **Settings → Secrets and variables → Actions → New repository secret**.
Tu colles chaque clé toi-même, elle n'apparaît plus jamais ensuite.

| Nom du secret | Où l'obtenir | Obligatoire |
|---|---|---|
| `FOOTBALL_DATA_TOKEN` | Inscription gratuite sur football-data.org, la clé arrive par e-mail | oui |
| `ANTHROPIC_API_KEY` | platform.claude.com → API keys | oui (sinon scripts de test) |
| `ELEVENLABS_API_KEY` | elevenlabs.io → Developers → API Keys | pour la voix |
| `ELEVENLABS_VOICE_ID` | elevenlabs.io → Voices → la voix voulue → copier son « Voice ID » | pour la voix |
| `TELEGRAM_BOT_TOKEN` | Telegram → @BotFather → /newbot | conseillé (comptes rendus et alertes) |
| `TELEGRAM_CHAT_ID` | ton identifiant Telegram (écris à @userinfobot) | conseillé |
| `POSTIZ_API_KEY` | Postiz → Settings → clé API (voir partie 4) | pour publier |

Pour le bot Telegram : après l'avoir créé, envoie-lui `/start`, sinon il ne peut pas t'écrire.

Facultatif : une **variable** (onglet Variables) `CLAUDE_MODEL` = `claude-sonnet-5-5` pour des textes
plus fins. Par défaut : `claude-haiku-5-5`, le moins cher.

### 3. Le premier essai
Onglet **Actions → Le Flair Foot - vidéos du jour → Run workflow**, avec **voix = non**
(aucun crédit ElevenLabs). En 5 à 10 minutes, les vidéos arrivent sur Telegram et dans
l'onglet Actions (fichier `videos-N`, gardé 7 jours). Si tout va bien, relance avec **voix = oui**.

Ensuite, il tourne seul **chaque jour à 8h UTC** (8h Abidjan, 9h Cotonou).
Trois tâches apparaissent dans l'onglet Actions : « vidéos du jour », « vérification » (ne fait rien
tant que la publication est éteinte) et « Postiz - mes comptes » (à lancer à la main).
Si le passage du jour plante, il se relance une fois tout seul 2 minutes plus tard ; s'il plante encore,
tu reçois un message Telegram avec le lien vers le détail.
Pour changer l'heure : ligne `cron` du fichier `.github/workflows/flair-daily.yml`.

### 4. La publication automatique (éteinte tant que tu ne l'allumes pas)

Rien ne part sur les réseaux tant que la variable `FLAIR_PUBLICATION` n'est pas `oui`.
Une fois allumée, **tout est autonome** : pas de validation de ta part, les contrôles décident.

#### a) Le compte Postiz : ce qui est payant
- **Postiz Cloud (postiz.com)** : pas d'offre gratuite. Essai de **7 jours**, carte bancaire
  demandée, **débitée le 7e jour** si tu n'annules pas avant. Ensuite **29 $/mois** (offre Standard,
  5 comptes) ou **39 $/mois** (Team, 10 comptes). Les 4 comptes Le Flair Foot tiennent dans
  Standard ; avec les 4 comptes Le Récap Foot (8 en tout), il faut Team. L'API est incluse partout.
  C'est la seule façon d'être prêt pour mercredi : TikTok, Meta et YouTube sont déjà autorisés chez Postiz.
- **Postiz auto-hébergé** : le logiciel est gratuit, mais il faut un serveur (au moins 2 processeurs
  et 2 Go de mémoire, souvent payant) et **créer toi-même une application développeur chez TikTok,
  Meta et Google**, puis attendre leur validation, qui peut prendre des semaines. Pas pour mercredi.
  Si tu le fais plus tard : variable `POSTIZ_API_URL` = `https://ton-domaine/api/public/v1`.

#### b) Relier tes comptes dans Postiz
1. Inscris-toi sur postiz.com et choisis l'offre (l'essai démarre).
2. **Add channel**, puis relie un à un :
   - **TikTok** : le compte @leflairfoot ;
   - **YouTube** : ta chaîne ;
   - **Instagram** : il doit être un compte **professionnel** (Créateur ou Entreprise). Choisis
     « Instagram » s'il est lié à ta page Facebook, sinon « Instagram (standalone) » ;
   - **Facebook** : Postiz publie sur une **Page** Facebook, pas sur un profil personnel.
3. Dans **Settings** (réglages), copie ta **clé API** (API Key).

#### c) Les nouveaux réglages dans GitHub
Dans le dépôt : **Settings → Secrets and variables → Actions**.

Onglet **Secrets** :
| Nom | Valeur |
|---|---|
| `POSTIZ_API_KEY` | la clé copiée dans Postiz |

Onglet **Variables** (pas secrètes) :
| Nom | Valeur | Rôle |
|---|---|---|
| `POSTIZ_CANAUX` | identifiants des comptes, séparés par des virgules | où publier (voir ci-dessous) |
| `FLAIR_PUBLICATION` | `oui` | l'interrupteur. Supprime la variable ou mets `non` pour tout arrêter |
| `FLAIR_TEST_PRIVE` | `oui` pendant les tests | TikTok « moi uniquement », YouTube privé, rien sur Instagram et Facebook |
| `FLAIR_LABEL_IA` | `oui` (par défaut) ou `non` | mention « créé avec l'IA » (voix de synthèse) sur TikTok, YouTube, Instagram |
| `FLAIR_MIN_AVANT_MATCH` | `30` (par défaut) | plus de publication si le match commence dans moins de 30 minutes |
| `FLAIR_ESSAIS` | `2` (par défaut) | nouveaux essais quand un réseau refuse la vidéo |

Pour trouver les identifiants : onglet **Actions → Postiz - mes comptes → Run workflow**.
Ouvre le passage terminé, étape « Lister les comptes » : la dernière ligne est prête à copier
dans `POSTIZ_CANAUX`.

Si l'étape « Enregistrer les traces de publication » échoue avec une erreur 403 :
**Settings → Actions → General → Workflow permissions → Read and write permissions**.

#### d) Les contrôles automatiques
Le robot vérifie à quatre moments, corrige ce qu'il peut et met de côté le reste :

| Moment | Ce qui est vérifié | Ce qu'il fait tout seul |
|---|---|---|
| 1. Après le script | mots liés aux paris, longueur des textes, équipes citées | renvoie le script à Claude pour correction (2 essais), sinon écarte le match |
| 2. Après le rendu | fichier, format 1080x1920, durée, son, écran noir, silence | refait le rendu ou réencode la vidéo, sinon la met de côté |
| 3. Juste avant l'envoi | légendes (mots interdits, longueurs, hashtags), match toujours prévu et pas commencé, doublon | retire une ligne fautive ou met une légende neutre ; un match reporté ou trop proche bloque la vidéo |
| 4. Après l'envoi | chaque réseau : publiée, refusée ou bloquée | 4 passages juste après, puis toutes les 30 min ; relance un réseau qui refuse (2 fois), puis t'envoie le détail |

Jamais publiés, quoi qu'il arrive : Picks et Deep complet, les scripts de test (sans clé Claude),
une vidéo déjà publiée. Sur Telegram, tu reçois le compte rendu du matin (ce qui est parti, ce qui
a été corrigé, ce qui est bloqué et pourquoi) puis le bilan par vidéo avec les liens.

#### e) Tester avant le lancement
1. `FLAIR_PUBLICATION` = `oui` et `FLAIR_TEST_PRIVE` = `oui`.
2. **Actions → Le Flair Foot - vidéos du jour → Run workflow** (voix = non). Il faut un match
   pas encore commencé ce jour-là, et la clé Claude : les scripts de test ne sont jamais publiés.
3. La vidéo doit apparaître en privé sur TikTok et YouTube, et le bilan arriver sur Telegram.
4. Si tout est bon, supprime la variable `FLAIR_TEST_PRIVE` : c'est parti pour de vrai.

## Ce que ça consomme
- **football-data.org** : gratuit (une vingtaine de requêtes par jour, limite 10 par minute).
- **API Claude** (Haiku 5.5) : quelques centimes par jour, recherche web comprise.
- **ElevenLabs** : environ 1 crédit par caractère, soit 450 à 600 crédits par vidéo Match,
  donc 15 000 à 18 000 par mois pour une vidéo par jour.
- **GitHub Actions** : gratuit sur un dépôt privé jusqu'à 2 000 minutes par mois. Un passage du matin
  ≈ 6 à 10 min (+ 5 min de vérification si la publication est allumée) ; chaque passage de
  vérification ≈ 1 min, seulement quand une publication est à vérifier. Total : environ 900 à 1 300 min par mois.
  Une relance après plantage refait tout le passage (donc un peu de crédit Claude et ElevenLabs en plus).
- **Postiz** : 29 $ par mois (Standard) ou 39 $ (Team), après 7 jours d'essai. Voir partie 4.

## Les fichiers
- `run_daily.py` : le chef d'orchestre.
- `pipeline/` : données foot, choix des matchs, rédaction, voix, contrôle des mots interdits, légendes, rendu.
- `pipeline/config.py` : réglages (compétitions, sites fiables, couleurs des clubs, fuseaux).
  Un club sans couleur connue sort en bleu : ajoute-le dans `TEAMS`.
- `pipeline/guard.py` : la liste des mots interdits.
- `pipeline/checks.py` : les contrôles et les corrections ; `pipeline/publisher.py` : la publication
  et les vérifications après envoi ; `pipeline/postiz.py` : l'API Postiz.
- `verify.py` : vérifie que les vidéos sont en ligne ; `postiz_canaux.py` : liste tes comptes Postiz.
- `etat/publications/` : traces des publications (anti-doublon, suivi), écrites par le robot.
- `tests/` : tests des contrôles et de la publication, sans réseau (`python -m unittest discover -s tests`).
- `engine/` : le moteur vidéo du kit (Match, Rapid, Picks, Deep, et **DeepPublic**).
- `samples/` : les données et le script de la vidéo d'exemple Arsenal – Man United.

## Formats et comptes
- **Comptes publics** : Match, Rapid (sans la mention « 18+ »), DeepPublic.
- **WhatsApp / Telegram seulement** : Picks et Deep complet.
- **DeepPublic** = Deep coupé avant la première scène de pari (options, pari perso, code promo),
  voix et sous-titres compris. Les scènes de pari doivent donc venir après l'analyse.
  Rendu : `cd engine && npx remotion render DeepPublic out/video.mp4 --props=props/fichier.json`

## Tester à la main
```
cd engine && npm install && cd ..
pip install -r requirements.txt
python run_daily.py --data samples/dossier_20dec.json --script samples/script_20dec.json --no-voice --no-rapid
```
