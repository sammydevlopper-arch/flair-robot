# Façon de parler du 2e compte (relevée sur les vidéos modèles)

Source : 6 vidéos parmi les plus vues du compte modèle, son transcrit gratuitement (faster-whisper sur GitHub).
4 des 6 n'ont presque pas de voix (musique seule) ; les 2 vidéos parlées sont les deux plus vues des formats multi-matchs.
On reprend la structure et le rythme, jamais les phrases.

## Rythme mesuré
- 3,2 à 3,3 mots par seconde sur toute la vidéo, 3,8 à 3,9 quand la voix parle.
- Presque aucun blanc : 0,05 s en moyenne entre deux phrases, 0,8 s au plus.
- Plus lent (environ 2 mots/s) sur l'heure et le lieu qui ouvrent un match, et sur la révélation de l'équipe mystère.
- Plus vif (4,5 à 5 mots/s) sur les relances courtes : le défi du début, « pas une seule fois ».
- Ton plus bas sur la conclusion de chaque match (la voix descend d'environ 2 dB).

## Construction
1. Défi au spectateur dès la 1re phrase : l'équipe mystère à trouver avant la fin.
2. Chaque match : heure + lieu (« On commence à… », « Au même moment… », « Dernier match, le plus attendu… »).
3. Un fait de contexte (le dernier match), le chiffre, puis le contrepoint (« Et en face… »).
4. La conclusion tombe toujours pareil : « Donc troisième avis : … ». Si rien ne ressort : « pas d'avis, on se méfie ».
5. De temps en temps une réaction courte qui fait réagir (au plus 2 par vidéo).
6. Fin : l'indice redit, une relance courte, le nom ralenti, « Tu l'avais trouvée ? », puis appel au commentaire.

## Réglages
- Henri (Edge) : débit +16 % pour l'avant-match (variable AVANT_VOIX_DEBIT) ; repères de ton par phrase :
  ⟨lent⟩ −12 points et −2 Hz, ⟨vif⟩ +8 points et +2 Hz, ⟨posé⟩ −4 points et −3 Hz.
- ElevenLabs (voix du 2e compte, quand elle sera choisie) : stabilité 0,36, style 0,5 (AVANT_EL_STABILITE, AVANT_EL_STYLE),
  vitesse ×0,90 / ×1,07 / ×0,96 selon le même repère. Le Flair Foot garde ses réglages (0,45 / 0,35).
