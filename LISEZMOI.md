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
   sur TikTok, YouTube, Instagram et Facebook via **Upload-Post**, sans validation de ta part ;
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
| `UPLOADPOST_API_KEY` | Upload-Post → API Keys (voir partie 4) | pour publier |

Pour le bot Telegram : après l'avoir créé, envoie-lui `/start`, sinon il ne peut pas t'écrire.

Facultatif : une **variable** (onglet Variables) `CLAUDE_MODEL` = `claude-sonnet-5-5` pour des textes
plus fins. Par défaut : `claude-haiku-5-5`, le moins cher.

### 3. Le premier essai
Onglet **Actions → Le Flair Foot - vidéos du jour → Run workflow**, avec **voix = non**
(aucun crédit ElevenLabs). En 5 à 10 minutes, les vidéos arrivent sur Telegram et dans
l'onglet Actions (fichier `videos-N`, gardé 7 jours). Si tout va bien, relance avec **voix = oui**.

Ensuite, il tourne seul **chaque jour à 8h UTC** (8h Abidjan, 9h Cotonou).
Trois tâches apparaissent dans l'onglet Actions : « vidéos du jour », « vérification » (ne fait rien
tant que la publication est éteinte) et « Upload-Post - mes comptes » (à lancer à la main).
Si le passage du jour plante, il se relance une fois tout seul 2 minutes plus tard ; s'il plante encore,
tu reçois un message Telegram avec le lien vers le détail.
Pour changer l'heure : ligne `cron` du fichier `.github/workflows/flair-daily.yml`.

### 4. La publication automatique (éteinte tant que tu ne l'allumes pas)

Rien ne part sur les réseaux tant que la variable `FLAIR_PUBLICATION` n'est pas `oui`.
Une fois allumée, **tout est autonome** : pas de validation de ta part, les contrôles décident.

#### a) Le compte Upload-Post : ce qui est gratuit, ce qui est payant
- **Gratuit, sans carte bancaire** : 10 envois par mois, 2 profils, **sans TikTok**. Assez pour
  tester Instagram, YouTube et Facebook.
- **Basic, 24 $ par mois** (16 $ par mois si payé à l'année) : TikTok compris, envois illimités,
  5 profils. Remboursable dans les 15 jours après le premier paiement.
- Un **profil** = un concept, avec **un compte par réseau**. Le Flair Foot = 1 profil ; Le Récap Foot
  sera un 2e profil plus tard. Tes 8 comptes tiennent donc dans 2 profils.
- Limites des réseaux (comptées par compte, sur 24 h) : TikTok 15 vidéos, YouTube 30, Facebook 25,
  Instagram 50. Au début, reste à 2 ou 3 vidéos par jour et par compte.

#### b) Créer le profil et relier tes comptes
1. Inscris-toi sur **app.upload-post.com** (offre gratuite).
2. **Manage Users** : crée un profil, par exemple `leflairfoot`. Ce nom ne pourra plus changer
   (lettres, chiffres, `_`, `-`).
3. Dans ce profil, relie un compte par réseau :
   - **Instagram** : il doit être un compte **professionnel** (Créateur ou Entreprise) ;
   - **YouTube** : ta chaîne ;
   - **Facebook** : ta **Page** Le Flair Foot (pas ton profil personnel) ;
   - **TikTok** : seulement après être passé à l'offre Basic.
4. **API Keys** → **Generate New API Key** : copie la clé.

#### c) Les réglages dans GitHub
Dans le dépôt : **Settings → Secrets and variables → Actions**.

Onglet **Secrets** :
| Nom | Valeur |
|---|---|
| `UPLOADPOST_API_KEY` | la clé copiée dans Upload-Post |

Onglet **Variables** (pas secrètes) :
| Nom | Valeur | Rôle |
|---|---|---|
| `UPLOADPOST_PROFIL` | `leflairfoot` (le nom exact du profil) | où publier |
| `FLAIR_PUBLICATION` | `oui` | l'interrupteur. Supprime la variable ou mets `non` pour tout arrêter |
| `FLAIR_TEST_PRIVE` | `oui` pendant les tests | TikTok « moi uniquement », YouTube privé, rien sur Instagram et Facebook |
| `UPLOADPOST_RESEAUX` | facultatif, ex. `youtube,instagram,facebook` | limiter les réseaux (par défaut : les 4) |
| `UPLOADPOST_PAGE_FB` | facultatif | identifiant de la Page Facebook, si plusieurs Pages sont reliées |
| `FLAIR_LABEL_IA` | `oui` (par défaut) ou `non` | mention « créé avec l'IA » (voix de synthèse) sur TikTok, YouTube, Instagram, Facebook |
| `FLAIR_MIN_AVANT_MATCH` | `30` (par défaut) | plus de publication si le match commence dans moins de 30 minutes |
| `FLAIR_ESSAIS` | `2` (par défaut) | nouveaux essais quand un réseau échoue (jamais après un refus pour spam de TikTok) ; si YouTube refuse pour sa limite quotidienne (partagée par tous les clients d'Upload-Post), un seul essai après la remise à zéro (vers 9h10 à Cotonou), seulement pour un Bilan ou un quiz de moins de 36 h, ou une analyse dont le match n'a pas commencé |
| `FLAIR_PUBLIEUR` | `uploadpost` (par défaut) ou `postiz` | passer sur Postiz en secours (il faut alors `POSTIZ_API_KEY` et `POSTIZ_CANAUX`) |

Pour vérifier le profil et les comptes : onglet **Actions → Upload-Post - mes comptes → Run workflow**.
Ouvre le passage terminé, étape « Lister les profils et les comptes » : tu y vois chaque réseau relié,
et une alerte si un compte est à reconnecter.

Si l'étape « Enregistrer les traces de publication » échoue avec une erreur 403 :
**Settings → Actions → General → Workflow permissions → Read and write permissions**.

#### d) Les contrôles automatiques
Le robot vérifie à quatre moments, corrige ce qu'il peut et met de côté le reste :

| Moment | Ce qui est vérifié | Ce qu'il fait tout seul |
|---|---|---|
| 1. Après le script | mots liés aux paris, longueur des textes, équipes citées | renvoie le script à Claude pour correction (2 essais), sinon écarte le match |
| 2. Après le rendu | fichier, format 1080x1920, durée, son, écran noir, silence | refait le rendu ou réencode la vidéo, sinon la met de côté |
| 3. Juste avant l'envoi | légendes (mots interdits, longueurs, hashtags), match toujours prévu et pas commencé, doublon | retire une ligne fautive ou met une légende neutre ; un match reporté ou trop proche bloque la vidéo |
| 4. Après l'envoi | chaque réseau : publiée, en échec, refusée | 4 passages juste après, puis toutes les 30 min ; relance un réseau en échec (2 fois), jamais un refus pour spam de TikTok ; puis t'envoie le détail avec les liens |

Jamais publiés, quoi qu'il arrive : Picks et Deep complet, les scripts de test (sans clé Claude),
une vidéo déjà publiée. Sur Telegram, tu reçois le compte rendu du matin (ce qui est parti, ce qui
a été corrigé, ce qui est bloqué et pourquoi) puis le bilan par vidéo avec les liens.

#### e) Tester avant le lancement (en privé)
1. Variables : `FLAIR_PUBLICATION` = `oui`, `FLAIR_TEST_PRIVE` = `oui`, `UPLOADPOST_PROFIL` = `leflairfoot`.
2. **Actions → Le Flair Foot - vidéos du jour → Run workflow** (voix = non). Il faut un match pas encore
   commencé ce jour-là, et la clé Claude : les scripts de test ne sont jamais publiés.
3. En offre gratuite, seul YouTube reçoit la vidéo, en privé (Instagram et Facebook n'ont pas de mode
   privé, TikTok demande l'offre Basic). Le bilan arrive sur Telegram.
4. Pour tester Instagram et Facebook en vrai sans attendre, retire `FLAIR_TEST_PRIVE` et mets
   `UPLOADPOST_RESEAUX` = `instagram,facebook` : la vidéo sera publique sur ces deux comptes.
5. Passe à l'offre Basic, relie TikTok, remets `FLAIR_TEST_PRIVE` = `oui` pour un essai TikTok privé,
   puis supprime `FLAIR_TEST_PRIVE` et `UPLOADPOST_RESEAUX` : c'est parti pour de vrai sur les 4 réseaux.

### 5. La vidéo Bilan, le soir même (rien à brancher)

Le workflow « Le Flair Foot - soir » passe toutes les 30 minutes de 15h15 à 0h45 UTC (16h15 à 1h45 à
Cotonou). Pour chaque analyse Match publiée le matin, il tente le Bilan 2 h 25 après le coup d'envoi
(environ 30 min après la fin du match). Si aucune source ne donne encore le score final, il réessaie au
passage suivant, sans te déranger. Un Bilan manqué le soir est rattrapé à 7h20 UTC (8h20 à Cotonou), donc
jamais en même temps que l'analyse du jour (8h UTC, 9h à Cotonou). Exemple : coup d'envoi à 20h45 UTC
(21h45 à Cotonou) -> Bilan tenté au passage de 23h15 UTC, en ligne vers 0h30 à Cotonou.
GitHub peut lancer un passage planifié avec 10 à 30 min de retard.

La vidéo (15 à 20 s, même compte Le Flair Foot) :
1. **Ce matin, on t'avait dit :** le verdict de l'analyse (« SPORTING GAGNE »).
2. **Score final :** le vrai score, avec les buteurs, les penalties et les cartons rouges.
3. **VALIDÉ ou RATÉ**, sans arrangement possible. Si c'est validé : le fait du match (doublé, premier buteur).
   Si c'est raté : une raison vraie, tirée des faits du match (carton rouge, penalty raté, but dans les
   dernières minutes, but contre son camp, penalty adverse) ; sinon une raison trouvée par la recherche web
   de Claude sur un site de la liste fiable ; sinon AUCUNE raison, juste « Raté ». Jamais d'excuse inventée,
   jamais d'avis sur l'arbitre.
4. **Le compteur :** « 7 sur 9 depuis le 22 décembre ». Chaque analyse publiée y entre, validée ou ratée
   (fichier `etat/bilan/historique.json`, enregistré dans le dépôt). Un match reporté n'est pas compté.
5. **Le lien vers l'analyse :** dans la description YouTube et Facebook ; sur TikTok et Instagram (pas de
   lien cliquable), la légende dit que l'analyse d'avant-match est sur le profil.

**Sources des résultats (toutes gratuites, sans compte, sans clé à ajouter) :**
- **Score final**, demandé à 4 sources : ESPN (flux public de scores), football-data.org (ta clé
  actuelle), TheSportsDB (clé publique « 123 ») et OpenLigaDB (Bundesliga seulement). Une seule source
  suffit, mais si deux sources donnent des scores différents, pas de bilan ce jour-là : nouvel essai le
  lendemain, et tu es prévenu.
- **Faits du match**, dans cet ordre : ESPN (buteurs, penalties, cartons) ; sinon OpenLigaDB pour la
  Bundesliga (buteurs, penalties, contre son camp) ; sinon TheSportsDB, dont la clé gratuite ne donne que
  les 5 premiers faits du match (le robot n'en garde que les cartons rouges et les penalties ratés) ;
  sinon le bilan se fait avec le score seul.
- Quand la liste des buts est incomplète (moins de buts que le score), le robot ne dit jamais « but à la
  fin » ni « X ouvre le score », puisqu'il ne peut pas en être sûr.
- Le flux d'ESPN n'est pas officiellement documenté et peut changer sans prévenir : c'est pour ça que les
  autres sources prennent le relais.

Le Bilan passe par les mêmes contrôles que les autres vidéos (mots interdits, vidéo, légendes, doublons)
et se publie seulement si `FLAIR_PUBLICATION` = `oui`. Une seule vidéo par match ; si l'envoi échoue,
3 essais au plus, puis tu es prévenu (le verdict reste dans le compteur).
Vérification des publications : le passage de 8h vérifie 4 fois, le workflow « vérification » passe
toutes les heures de 9h40 à 14h40 UTC, puis « Le Flair Foot - soir » vérifie toutes les 30 min. En mode test privé (`FLAIR_TEST_PRIVE` = `oui`),
les analyses de test n'ont pas de bilan.

### 6. Alertes Telegram avant que le robot s'arrête (workflow « Le Flair Foot - contrôle des crédits »)

Deux fois par jour (7h30 et 19h30 à Cotonou), le robot lit, sans rien payer ni publier :
- OpenRouter : solde restant et jours d'usage au rythme actuel (alerte sous 3 $ ou sous 7 jours) ;
- ElevenLabs : caractères restants (alerte sous 20 %), paiement raté, prochain paiement à J-3, J-1 et le jour même ;
- Upload-Post : offre toujours payante, envois restants (alerte sous 15 %), rappel de renouvellement à J-3, J-1
  et le jour même. L'API d'Upload-Post ne donne pas la date : le robot prend le 21 de chaque mois, la date de
  renouvellement annoncée par Link (variable `UPLOADPOST_JOUR_RENOUVELLEMENT`, 21 par défaut) ;
- football-data.org : la clé marche encore ;
- GitHub : workflow désactivé, passage qui n'a pas tourné, pannes des dernières 24 h.

Rien n'arrive quand tout va bien, sauf un court point le dimanche matin. Le soir, seulement l'urgent.
Une même alerte part au plus une fois par jour, et chaque passage envoie un seul message.

Limites de Telegram : le robot laisse au moins 3 s entre deux envois (variable `TELEGRAM_ESPACE`), attend le
délai demandé si Telegram dit « trop de requêtes », regroupe les comptes rendus de vérification en un message
et envoie les vidéos d'un passage en un seul album. Ces limites visent le bot ; ton compte Telegram n'est pas en jeu.
Les montants partent sur Telegram, jamais dans le journal GitHub (le dépôt est public).
En plus, si OpenRouter ou ElevenLabs refuse un texte ou une voix faute de crédit, le compte rendu du passage le dit clairement.

Relier Telegram (une fois) :
1. Dans Telegram, ouvre @BotFather, envoie `/newbot`, choisis un nom et un identifiant finissant par `bot`.
   Il te donne un jeton : ne le colle nulle part ailleurs que dans GitHub.
2. GitHub > dépôt flair-robot > Settings > Secrets and variables > Actions > New repository secret :
   nom `TELEGRAM_BOT_TOKEN`, valeur = le jeton.
3. Ouvre ton nouveau bot dans Telegram et appuie sur Démarrer (`/start`).
4. Onglet Actions > « Telegram - mon chat id » > Run workflow. Ton bot t'envoie un nombre.
5. Nouveau secret `TELEGRAM_CHAT_ID` = ce nombre.
6. Onglet Actions > « Le Flair Foot - contrôle des crédits » > Run workflow (essai = oui) : tu reçois l'état complet.

Facultatif, pour suivre le vrai solde OpenRouter : sur openrouter.ai > Settings > Management keys, crée une clé
et mets-la dans le secret `OPENROUTER_CLE_GESTION`. Sans elle, le solde n'est lisible que si ta clé a une limite.
Pour ElevenLabs, la clé du robot doit avoir le droit « User : Read » pour lire les caractères.

## Ce que ça consomme
- **football-data.org** : gratuit (une vingtaine de requêtes par jour, limite 10 par minute).
- **API Claude** (Haiku 5.5) : quelques centimes par jour, recherche web comprise.
- **ElevenLabs** : environ 1 crédit par caractère, soit 450 à 600 crédits par vidéo Match,
  donc 15 000 à 18 000 par mois pour une vidéo par jour.
- **GitHub Actions** : gratuit sur un dépôt privé jusqu'à 2 000 minutes par mois. Un passage du matin
  ≈ 6 à 10 min (+ 5 min de vérification si la publication est allumée) ; chaque passage de
  vérification ≈ 1 min, seulement quand une publication est à vérifier. Total : environ 900 à 1 300 min par mois.
  Une relance après plantage refait tout le passage (donc un peu de crédit Claude et ElevenLabs en plus).
- **Upload-Post** : gratuit pour tester sans TikTok (10 envois par mois), puis 24 $ par mois (Basic,
  TikTok compris, envois illimités, 5 profils). Voir partie 4.

## Les fichiers
- `run_daily.py` : le chef d'orchestre du matin (analyses) ; `run_bilan.py` : les vidéos Bilan du soir.
- `pipeline/bilan.py` : verdict validé ou raté, raison, compteur ; `pipeline/results.py` : scores et faits
  des matchs terminés (ESPN, football-data.org, TheSportsDB, OpenLigaDB).
- `pipeline/` : données foot, choix des matchs, rédaction, voix, contrôle des mots interdits, légendes, rendu.
- `pipeline/config.py` : réglages (compétitions, sites fiables, couleurs des clubs, fuseaux).
  Un club sans couleur connue sort en bleu : ajoute-le dans `TEAMS`.
- `pipeline/guard.py` : la liste des mots interdits.
- `pipeline/checks.py` : les contrôles et les corrections ; `pipeline/publisher.py` : la publication
  et les vérifications après envoi ; `pipeline/uploadpost.py` : l'API Upload-Post ;
  `pipeline/postiz.py` : l'API Postiz (gardée en secours).
- `verify.py` : vérifie que les vidéos sont en ligne ; `uploadpost_comptes.py` : liste tes profils et
  comptes Upload-Post ; `postiz_canaux.py` : liste tes comptes Postiz (secours).
- `etat/publications/` : traces des publications (anti-doublon, suivi), écrites par le robot.
- `etat/bilan/historique.json` : chaque verdict jugé (validé, raté, reporté), pour le compteur.
- `tests/` : tests des contrôles et de la publication, sans réseau (`python -m unittest discover -s tests`).
- `engine/` : le moteur vidéo du kit (Match, Rapid, Picks, Deep, **DeepPublic** et **Bilan**).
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

---

# Compte quiz (2e compte) : un défi foot, 2 fois par jour

Ce compte n'a **aucun lien** avec Le Flair Foot : autre nom, autres couleurs, autre profil Upload-Post,
autres traces (`etat/quiz/`). Il publie des défis où les gens écrivent leur réponse en commentaire.

## Les 5 défis (ils tournent)
1. **Carrière** : « Devine le joueur grâce à sa carrière » (clubs et années un par un, compte à rebours 6 s, réponse).
2. **2 clubs** : « Cite un joueur passé par ces 2 clubs » (« 99 % vont échouer », 10 s, 3 bonnes réponses).
3. **Qui suis-je ?** : 3 indices (sélection et poste, année de naissance et nombre de clubs, deux clubs), 5 s, réponse.
4. **Un joueur, 3 clubs** : « Quel joueur est passé par ces 3 clubs ? » (plus dur, 10 s, toutes les bonnes réponses connues).
5. **Histoire du foot** : 3 questions à 4 choix (Coupe du monde, Euro, Ligue des champions, Ballon d'Or),
   5 s chacune, bonne réponse en vert, « Combien sur 3 ? ».

Règles propres à l'histoire : un seul vainqueur par édition dans Wikidata (sinon question écartée : l'Euro 2004
y a par erreur deux vainqueurs), édition terminée, et source citée ou édition vieille d'au moins 3 ans.
Une question « la toute première… » n'est posée que si la plus ancienne édition connue est bien l'année de création
de la compétition (oui pour Coupe du monde, Euro et C1 ; non pour le Ballon d'Or, incomplet dans Wikidata).

## Photos des joueurs (facultatif, variable `QUIZ_PHOTOS`, `oui` par défaut)
À la réponse, la photo du joueur s'affiche si Wikimedia Commons en a une **sous licence libre** qui permet l'usage
commercial (domaine public, CC0, CC BY, CC BY-SA), **sans restriction signalée** (droit à l'image, marque) et avec
un auteur connu. Jamais de photo de presse. Le crédit (« Photo : auteur, licence, Wikimedia Commons ») est écrit
en bas de la vidéo et dans chaque légende. Sans photo valable : la silhouette dessinée.

## Le présentateur (un seul visage pour tout le compte)
Place ses clips dans `engine/public/presentateur/` : `intro.mp4` (avant le quiz) et `conclusion.mp4` (après).
Ils sont ajoutés tout seuls au début et à la fin de chaque quiz ; sans eux, le quiz sort seul, comme maintenant.

Vidéos de 27 à 40 s en 1080x1920, sans photo de joueur ni logo (texte, formes, silhouette dessinée),
sons et musique fabriqués par le robot (`quiz/sons.py`), police Archivo Black (licence libre OFL).

## D'où viennent les réponses
**Wikidata** (données libres, gratuites, sans clé ni compte). Aucune IA n'écrit les réponses.
Un défi n'est fait que si les données passent tous ces contrôles (`pipeline/quiz_data.py`) :
- clubs seniors seulement (sélections, équipes de jeunes, équipes B et réserves retirées) ;
- chaque passage en club a ses deux dates, et elles sont possibles ;
- carrière **terminée depuis au moins 2 ans** (aucun « club actuel » qui pourrait être périmé) ;
- au moins la moitié des passages ont une **source citée** dans Wikidata ;
- pays et poste sans ambiguïté (sinon pas d'indice sur le poste, ou joueur écarté) ;
- défi 2 clubs : les deux passages datés **et** sourcés, arrivées entre 1990 et l'an dernier, 3 réponses au minimum.

Pas deux fois le même joueur ni la même paire de clubs avant 120 jours (`etat/quiz/historique.json`).

## La voix (crédits ElevenLabs partagés avec Le Flair Foot)
Voix très courte : l'**accroche** (6 phrases possibles, payées **une seule fois** puis relues depuis le cache
`etat/quiz/voix/`) et la **réponse** (« C'était Didier Drogba ! », 20 à 60 caractères).
- Par vidéo : environ 20 à 60 caractères payés (la 1re fois de chaque accroche : +55 à 75).
- Par mois (60 vidéos) : environ **2 000 à 2 500 caractères**, plus environ 400 une seule fois pour les accroches.
  Pour comparer, une seule vidéo Match de Le Flair Foot en prend 450 à 600.
- Variable `QUIZ_VOIX` : `oui` (accroche + réponse, par défaut), `accroche` (accroche seule : presque 0 crédit
  par mois une fois le cache rempli) ou `non` (aucune voix, musique et sons seulement).

## Ce qu'il te reste à brancher (le jour où tu dis oui)
1. **Upload-Post** : crée un 2e profil (par exemple `defifoot`) et relie-y les comptes TikTok, YouTube, Instagram
   et la Page Facebook du quiz. L'offre Basic que tu as déjà compte 5 profils.
2. **Variables GitHub** (Settings > Secrets and variables > Actions > onglet Variables) :
   - `QUIZ_UPLOADPOST_PROFIL` = le nom du profil quiz (jamais `leflairfoot`) ;
   - `QUIZ_PUBLICATION` = `oui` pour allumer la publication du quiz ;
   - `QUIZ_TEST_PRIVE` = `oui` pour le 1er essai (TikTok « moi seul », YouTube privé, rien sur Instagram/Facebook) ;
   - facultatif : `QUIZ_UPLOADPOST_PAGE_FB` (Page Facebook), `QUIZ_HANDLE` (le @ affiché en fin de vidéo),
     `QUIZ_VOICE_ID` (une autre voix ElevenLabs que celle de Le Flair Foot), `QUIZ_VOIX`.
   - Les secrets existants servent tels quels (`UPLOADPOST_API_KEY`, `ELEVENLABS_API_KEY`, Telegram).
3. **Nom et couleurs** : un seul fichier, `quiz/marque.json` (nom affiché, nom court, @, couleurs).
4. Essai à la main : Actions > « Quiz foot - défi du jour » > Run workflow (voix « non » pour ne rien dépenser).

Horaires : 11h30 et 14h30 UTC (12h30 et 15h30 à Cotonou), loin de l'analyse du matin (9h Cotonou)
et des Bilans du soir (à partir de 16h15). Pour changer : les lignes `cron` de `.github/workflows/quiz-daily.yml`.
Consommation GitHub Actions : environ 5 à 7 min par passage, soit 300 à 450 min par mois.

## Tester à la main (sans réseau, sans crédit)
```
python run_quiz.py --data samples/quiz --type carriere --joueur Q48892 --no-voice --exemple
python run_quiz.py --data samples/quiz --type qui_suis_je --joueur Q1255625 --no-voice --exemple
python run_quiz.py --data samples/quiz --type deux_clubs --paire Q7156,Q631 --no-voice --exemple
python run_quiz.py --data samples/quiz --type trois_clubs --paire Q180305,Q1422,Q9617 --no-voice --exemple
python run_quiz.py --data samples/quiz --type histoire --seed 3 --no-voice --exemple
python -m pytest tests/test_quiz.py -q
```

## Quiz sur Le Flair Foot (depuis le 23 déc. 2026)

- **Chaque jour à 16h (Cotonou)** : workflow « Le Flair Foot - quiz du jour » (`flair-quiz.yml`), en plus de
  l'analyse de 9h et du Bilan. Même profil Upload-Post, même variable `FLAIR_PUBLICATION`, même mode test privé.
- **Les jours sans match** : le passage de 9h publie un quiz à la place de l'analyse (d'un autre type que celui de 16h).
- Couleurs, police (Anton), @leflairfoot et fin « ANALYSES COMPLÈTES : LIEN EN BIO » : `quiz/marque_leflairfoot.json`.
- Historique à part (`etat/quiz_leflairfoot/`) : pas deux fois le même joueur ou les mêmes clubs avant 120 jours,
  et le type de défi tourne d'un passage à l'autre.
- Wikidata muet : le robot s'arrête après 3 échecs d'affilée et prend un défi dans la banque de secours du dépôt
  (`samples/quiz/`, réponses déjà vérifiées). Rien de sûr : rien n'est publié et tu es prévenu sur Telegram.
- Lancer à la main : onglet Actions > « Le Flair Foot - quiz du jour » > Run workflow (type, joueur, clubs imposés,
  `donnees = secours` pour reprendre exactement un défi déjà vu en aperçu).
- Variables facultatives : `QUIZ_VOIX` (`oui` par défaut, `accroche` ou `non` pour économiser ElevenLabs),
  `QUIZ_TYPES`, `QUIZ_PHOTOS`. Aucun nouveau secret.
- Le workflow du 2e compte (`quiz-daily.yml`) n'a plus d'horaire tant que ce compte n'est pas validé.

### Voix off des quiz (gratuite, sans ElevenLabs)
- Toute la vidéo est commentée : accroche, chaque club ou indice, « Tu as dix secondes », « Trois, deux, un »,
  la réponse, puis la fin vers le lien en bio. La vidéo se cale sur la durée de chaque phrase.
- Variable `QUIZ_TTS` : `edge` (par défaut, voix Microsoft « Henri », rapide), `chatterbox` (Chatterbox
  Multilingual, licence MIT, plus expressif, émotion réglée par `QUIZ_VOIX_EXPRESSION` de 0.3 à 1.0, mais
  8 à 9 min de plus par quiz sur GitHub), `piper` (voix libre SIWIS, CC BY 4.0, crédit ajouté aux légendes),
  `elevenlabs` (ancienne voix payante). `QUIZ_VOIX_EDGE` change la voix Edge (ex. `fr-FR-RemyMultilingualNeural`).
- La voix Edge passe par le service gratuit « Lire à voix haute » de Microsoft Edge, sans accord officiel de
  Microsoft : s'il ne répond pas, le robot passe tout seul à Piper. `QUIZ_VOIX = non` coupe la voix.
- Essai comparatif : branche `essais-voix` (workflow « Essai des voix off »).
