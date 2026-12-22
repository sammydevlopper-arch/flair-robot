# Présentateur IA (essai pour le 2e compte)

Tout tourne gratuitement sur Kaggle (GPU T4), lancé depuis GitHub. Rien n'est publié.
Le Flair Foot n'est pas touché.

## Une seule fois
1. Compte Kaggle gratuit, téléphone vérifié (sinon pas de GPU ni d'internet dans les noyaux).
2. Kaggle > Settings > API > Create New Token.
3. GitHub > dépôt > Settings > Secrets and variables > Actions : ajouter `KAGGLE_USERNAME`
   (ton nom d'utilisateur Kaggle) et `KAGGLE_KEY` (la clé du jeton ; si Kaggle donne un jeton
   qui commence par KGAT_, le mettre plutôt dans `KAGGLE_API_TOKEN`).

## Étapes (écrire le nom de l'étape sur la 1re ligne de `presentateur/lancer.txt`)
- `verifier` : teste la connexion à Kaggle.
- `visages` : 8 visages candidats (4 personnes inventées × 2 essais), RealVisXL V5.0.
- `plans` : 4 plans de base du visage choisi (calme, énergique, accueil, réaction), Wan 2.2 TI2V-5B ;
  mettre le fichier du visage choisi dans `entrees/plans.json`. Ces plans servent à TOUS les formats.
- `debrief` : voix (Chatterbox Multilingual, graine fixe) + lèvres (MuseTalk 1.5) pour chaque segment de
  `entrees/debrief.json` (débrief, intro de quiz, fin de quiz…). Sortie : `parole_<segment>.mp4`.
- `recuperer:<étape>` : récupère les fichiers d'un noyau qui a tourné plus longtemps que l'attente.

Les fichiers arrivent dans `presentateur/sorties/<étape>/<date>/`.
Habillage final (score, sous-titres, mention IA, rappel WhatsApp) :
`python presentateur/assembler.py presentateur/sorties/debrief/<date> debrief_final.mp4`

Intro et conclusion autour d'un quiz (ou de toute autre vidéo) :
`python presentateur/enrober.py intro.mp4 quiz.mp4 fin.mp4 quiz_complet.mp4`

Même visage, même voix (même enregistrement de référence + même graine), même studio partout.

## Licences
RealVisXL V5.0 : OpenRAIL++-M. Wan 2.2 : Apache 2.0. Chatterbox : MIT. MuseTalk : MIT.
Toute personne montrée est inventée. Étiquette « contenu IA » obligatoire sur TikTok, YouTube et Meta.
