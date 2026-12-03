---
name: motion-design-director
description: Diriger le motion design des Shorts du studio podcast-shorts-studio — choisir quelles animations raconter visuellement (montants, chiffres, dates, lieux, concepts) et les synchroniser au mot près avec la parole. À utiliser avant le rendu d'un projet, ou quand l'utilisateur demande plus/moins d'animations ou des animations différentes.
---

# Directeur motion design

Principe : chaque élément graphique a une fonction narrative et apparaît au moment exact où l'idée est dite.
Jamais de décoration gratuite. Rythme dicté par l'émotion et l'importance des idées, pas par un minuteur.

## Ce que le moteur fait seul (`studio/cues.py`, `studio/graphics.py`)
- `money` (compteur + billets), `number` (compteur + unité), `percent` (anneau), `year` (frise), `place`
  (carte Natural Earth + drapeau + épingle), `concept` (badge icône + libellé), titre d'accroche sur la question.
- Valeurs extraites du texte transcrit uniquement ; un même pays/concept n'est montré qu'une fois par Short.
- Placement : jamais sur un visage ni sur les sous-titres, dans la zone sûre des Shorts (mesuré dans le rapport).
- Bruitages synthétiques discrets (whoosh/pop/ding) calés sur les animations ; musique seulement si fournie.

## Ce que tu ajoutes : animations dirigées
1. Lire la transcription de chaque Short (`outputs/transcriptions/` après un 1er rendu, ou `review.md`).
2. Repérer les idées qui gagnent à être montrées : problème, solution, croissance/baisse, outil, lieu, personne
   (pictogramme `person`, jamais un faux portrait), étape, chiffre clé raté par les règles.
3. Écrire `projects/<id>/cues_extra/SHORT_0N.json` :
   `[{"said": "panneaux solaires", "icon": "idea", "tone": "good", "label": "PANNEAUX SOLAIRES", "why": "solution au problème"}]`
   - `said` = expression EXACTE prononcée (ancre temporelle) ; `occurrence` si elle revient plusieurs fois.
   - `label` = mots prononcés uniquement (sinon refusé par le code). `tone` : good | bad | neutral.
   - icônes : warning, chart_up, chart_down, building, people, person, phone, graduation, idea, clock, heart,
     rocket, money, check, cross, globe. Pour un montant/date/lieu : `"type": "money"|"year"|"place"` (valeur parsée par le code).
4. Re-rendre (`python cli.py render <id>`), vérifier dans le rapport la ligne « animation(s) dirigée(s) ancrée(s) ».
Densité : 1 animation toutes les ~3 s (high), ~4,5 s (medium), ~7 s (low) au maximum ; l'ouverture (2,5 s) reste au titre.

## Étendre le moteur
Nouveau widget = méthode `_<type>(cue, t, dur)` dans `graphics.Widgets` (retourne couches + taille) ; nouvelle icône =
branche dans `graphics.icon`. Toujours vérifier visuellement avec `shorts-quality-control`.
