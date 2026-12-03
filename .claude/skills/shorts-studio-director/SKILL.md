---
name: shorts-studio-director
description: Transformer un podcast, une interview ou une conférence longue en exactement 3 YouTube Shorts montés (question du journaliste -> réponse), avec le studio podcast-shorts-studio de ce dépôt. À utiliser dès que l'utilisateur fournit une vidéo longue (lien ou fichier) et des références de montage, ou demande des Shorts/extraits d'une interview. Orchestre la sélection éditoriale, la direction artistique, le montage et le contrôle qualité.
---

# Directeur du studio Podcast → Shorts

Le code est dans `podcast-shorts-studio/` (lire son README pour l'installation). Ce skill donne la méthode ;
les logiciels (FFmpeg, Whisper, OpenCV, MediaPipe) font l'exécution.

## Règles non négociables
- Exactement 3 Shorts. Chacun commence au début de la question du journaliste et finit sur une phrase complète de la réponse.
- Ne jamais réécrire, couper au milieu d'une phrase, inventer ou détourner une parole. Les sous-titres = mots transcrits.
- Titres et résumés sont éditoriaux : fidèles, sans sensationnalisme trompeur, sans citation inventée.
- Ne jamais prétendre avoir analysé un lien ou une référence inaccessible : demander le fichier.
- Ne déclarer un Short prêt qu'après le skill `shorts-quality-control` (mesures + planche regardée).

## Déroulé
1. **Analyse** : `cd podcast-shorts-studio && python cli.py analyze SOURCE --ref R1 --ref R2 --ref R3 [--lang fr] [--instructions "..."]`
   (projets dans `projects/<id>/`). Si un lien échoue (réseau, site protégé), demander le fichier vidéo.
2. **Lecture éditoriale (toi, sans clé API)** : `python cli.py dump <id>` puis lire `projects/<id>/review.md` EN ENTIER.
   - Vérifier que les rôles JOURNALISTE/INVITÉ sont justes (la séparation des voix est acoustique, elle peut se tromper).
   - Choisir 3 candidats `C<n>` selon : curiosité, valeur de l'information, révélation/histoire, opinion forte,
     conseil pratique, émotion, potentiel de partage. Jamais « parce que c'est court ». 3 sujets différents.
   - Pour chacun, choisir `end_sentence` parmi les fins autorisées : garder la chute/la conclusion, compréhensible seul.
   - Écrire `choices.json` : `[{"candidate_id", "end_sentence", "title", "alt_titles", "summary", "reason", "hook_words", "method": "agent"}]` x3
     (`hook_words` = 2-5 mots exacts de la réponse à mettre en valeur), puis `python cli.py choose <id> choices.json`.
3. **Présenter à l'utilisateur AVANT le montage** : pour chaque Short, titre provisoire, question exacte, résumé,
   minutage début/fin, raison. Attendre sa validation (ou l'interface web : `uvicorn app.server:app`).
4. **Direction artistique** : appliquer le skill `reference-intelligence`.
5. **Motion design** : appliquer le skill `motion-design-director` (animations dirigées dans `cues_extra/`).
6. **Montage** : `python cli.py render <id>` -> `projects/<id>/outputs/` (SHORT_0N.mp4, miniatures, titres,
   transcriptions, minutages, rapport_montage.md, zip).
7. **Contrôle** : skill `shorts-quality-control`. Corriger et re-rendre tant qu'un point échoue.

## Réglages utiles (variables d'environnement)
`STUDIO_WHISPER_MODEL` (small|medium|large-v3 — medium/large pour la qualité finale), `STUDIO_MIN_SEC`/`STUDIO_MAX_SEC`/
`STUDIO_TARGET_SEC` (durées), `ANTHROPIC_API_KEY` (optionnel : sélection automatique par Claude dans l'interface web).
