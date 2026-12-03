---
name: shorts-quality-control
description: Contrôler la qualité finale des Shorts rendus par podcast-shorts-studio avant de les déclarer prêts — format 1080x1920 H.264/AAC, synchro, écrans noirs, visages couverts, sous-titres hors cadre ou en avance sur la voix, cadrage, lisibilité. À utiliser après chaque rendu, avant d'annoncer un résultat à l'utilisateur.
---

# Contrôle qualité des Shorts

Un contrôle mesuré ne remplace pas un contrôle regardé : faire les deux.

1. `cd podcast-shorts-studio && python tools/qc.py <id>` -> `projects/<id>/outputs/qc/qc_report.md` + planches.
2. Mesures (doivent toutes passer) : 1080×1920, H.264 yuv420p, AAC, i/s = source, écart A/V < 50 ms, aucun écran
   noir, 0 image avec graphique sur un visage, 0 sous-titre hors cadre, 0 mot surligné > 120 ms avant d'être entendu.
   Agrandissement > ×2,6 = source trop petite : prévenir l'utilisateur (flou possible).
3. Regarder chaque `qc/SHORT_0N_sheet.jpg` avec l'outil Read. Vérifier image par image :
   visage entier et non déformé, pas de cadrage vide ou coupé (sinon le plan doit être en `wide`), sous-titres lisibles
   et exacts, animation pertinente au moment où l'idée est dite, rien de coupé, rien sous l'interface YouTube
   (bande droite et bas de l'écran).
4. Si un défaut est trouvé : identifier la cause (coupe non détectée, mauvais locuteur, placement…), corriger le code
   ou les réglages, re-rendre, recontrôler. Ne jamais annoncer « prêt » avec un défaut connu non signalé.
5. Rapporter à l'utilisateur ce qui a été vérifié et comment, y compris les limites restantes.
