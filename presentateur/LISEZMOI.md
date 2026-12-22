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
- `plans` : plans de base du visage choisi (Wan 2.2 TI2V-5B) ; mettre le fichier choisi dans `entrees/plans.json`.
- `debrief` : voix (Chatterbox Multilingual) + lèvres (MuseTalk 1.5) sur le texte de `entrees/debrief.json`.
- `recuperer:<étape>` : récupère les fichiers d'un noyau qui a tourné plus longtemps que l'attente.

Les fichiers arrivent dans `presentateur/sorties/<étape>/<date>/`.
Habillage final (score, sous-titres, mention IA, rappel WhatsApp) :
`python presentateur/assembler.py presentateur/sorties/debrief/<date> debrief_final.mp4`

## Licences
RealVisXL V5.0 : OpenRAIL++-M. Wan 2.2 : Apache 2.0. Chatterbox : MIT. MuseTalk : MIT.
Toute personne montrée est inventée. Étiquette « contenu IA » obligatoire sur TikTok, YouTube et Meta.
