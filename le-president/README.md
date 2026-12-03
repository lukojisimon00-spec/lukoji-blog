# LE PRÉSIDENT — moteur de documentaires animés

Projet Remotion (React + SVG) qui produit des épisodes biographiques animés en 2D, au format 1920×1080, 30 fps, en MP4.

## Lancer

```bash
npm install
npm run studio                 # prévisualisation interactive (Remotion Studio)
npm run render:pilot           # rendu MP4 -> out/pilot.mp4
python3 tools/analyze_audio.py public/voix.wav src/data/voix_mouth.json 30   # courbe de lip-sync
```

Les fichiers audio vont dans `public/`. Ils ne sont pas versionnés : `vo_pilot.wav` est un extrait de la voix off et `bed_pilot.wav` la musique.

## Architecture

```
src/
  engine/        moteur indépendant de tout épisode
    Camera.tsx   caméra virtuelle (x, y, zoom, roulis) + <Layer depth> pour la parallaxe,
                 camAt() = interpolation de keyframes + caméra à l'épaule, toScreen() = projection
    Timeline.tsx Shot (début/fin sur la voix off), ShotTrack (coupes franches), mouthAt() (lip-sync)
    math.ts      easings, keyframes, bruit
    svg.tsx      splines, membres articulés à contour noir
  characters/
    models.ts    personnages = données (proportions, visage, garde-robe) ; un âge = un modèle
    Head.tsx     visage paramétrique : expressions, regard, rotation de tête, clignement,
                 bouche (lip-sync), lunettes, toque léopard animable
    Character.tsx rig articulé : jambes en cinématique inverse (pieds plantés, pas de glisse),
                 bras en cinématique directe, respiration, marche/course/assis, gestes
  sets/          décors en couches (fond, milieu, plan des personnages, premier plan)
    Palace.tsx   palais présidentiel      Village.tsx  Lisala, fleuve Congo, années 1930
    elements.tsx palmiers, cases, nuages, drapeau du Zaïre…
  fx/Overlays.tsx  grammaire de montage : étiquettes de nom, pastille de lieu, date tapée,
                 bulles, filigrane, étalonnage, flash
  compositions/  Pilot.tsx (scène pilote), Sheet.tsx (planche expressions/poses)
tools/analyze_audio.py  analyse de la voix off -> ouverture de bouche par image
```

### Principes

- **Personnages indépendants des décors.** Un décor est une pile de `<Layer depth>`, et les personnages sont des enfants placés sur le plan `depth=1`. Plusieurs personnages peuvent se déplacer dans le même décor.
- **Pas de glisse.** La position du personnage pilote la phase de marche (`distance`), et les pieds d'appui restent fixes au sol. `walkBlend` gère le passage de la marche à l'arrêt.
- **Synchronisation.** Chaque plan est défini en secondes sur la voix off, à partir des phrases alignées du script. La durée vient donc de la narration, jamais d'une durée fixe.
- **Montage façon référence.** Coupes franches toutes les 2 à 3 s, punch-ins, travellings, pastilles de nom qui « pop », bulles, date tapée, pastille de lieu.

## Feuille de route

1. ✅ Scène pilote (palais → gros plan → toque et lunettes retirées → enfant → village → marche).
2. Format d'épisode en JSON (script aligné, plans, caméra, personnages, décors) et lecteur générique.
3. Interface de production : épisodes, import de voix off/script/références, personnages, décors, plans, durées, caméra, aperçu, export (Remotion Studio + panneau React).
4. Import d'assets : images IA (si un service est connecté) ou import manuel, en calques `<image>` dans les décors.
5. Bibliothèque de décors : école, caserne, bureau, rue, salle de réunion, prison, aéroport, ville.
