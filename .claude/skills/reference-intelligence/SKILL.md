---
name: reference-intelligence
description: Analyser 3 à 4 références de montage (vidéos ou images) pour en tirer une direction artistique appliquée aux Shorts du studio podcast-shorts-studio — rythme, coupes, zooms, palette, sous-titres, illustrations, transitions. À utiliser après l'analyse d'un projet qui a des références, ou quand l'utilisateur demande « fais comme cette vidéo ».
---

# Intelligence des références

Les références sont une direction artistique à adapter, pas une vidéo à copier.

## 1. Mesures objectives (déjà calculées par `studio/references.py`)
Lire `projects/<id>/references.json` : par référence, liste des plans (durée, mouvement, zoom, présence de visages,
texte), coupes/min, transitions (cut / dynamique), palette (k-means), luminosité, et sous-titres par OCR
(position verticale, taille, mots par écran, part de MAJUSCULES, couleurs). `style.json` est la synthèse utilisée au rendu.

## 2. Regarder (obligatoire — c'est ce que les mesures ne voient pas)
Ouvrir avec l'outil Read chaque `projects/<id>/refs/NN/contact_sheet.jpg` (une image par plan), puis les
`keyframe_*.jpg` utiles. Décomposer en séquences et noter : style graphique (2D plat, glass UI, stickers, 3D),
typographie (graisse, casse, contour, ombre, boîte surlignée ?), type de sous-titres (mot par mot, karaoké, ligne),
illustrations/personnages/graphiques/icônes et QUAND ils apparaissent par rapport à la parole, transitions, rythme.
Ne décrire que ce qui est visible. Si une référence est un lien inaccessible, demander le fichier.

## 3. Traduire en réglages
Écrire `art.json` puis `python cli.py style <id> art.json` (fusion profonde dans style.json). Clés disponibles :
- `palette.accent`, `palette.accent2` (#rrggbb), `palette.panel`
- `captions.style` : `karaoke_highlight` | `word_pop` (mot par mot) | `box_highlight` | `line_static`
- `captions.words_per_chunk` (1-5), `captions.uppercase` (bool), `captions.y` (0.55-0.82), `captions.size` (0.035-0.06), `captions.weight` (`black`|`bold`)
- `pace.reframe_every_sec`, `pace.zoom_strength` (0.04-0.2), `pace.push_in` (bool)
- `transitions` : `cut` | `dynamique` ; `graphics_density` : `low` | `medium` | `high`
- `principles` : liste de phrases (reprises dans le rapport de montage)
Justifier chaque choix par ce qui a été vu ou mesuré. Si une technique des références n'est pas encore
disponible dans le moteur (ex. personnage animé, 3D), le dire à l'utilisateur au lieu de prétendre l'appliquer.
