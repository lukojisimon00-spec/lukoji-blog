# Podcast → Shorts Studio

Transforme un podcast, une interview ou une conférence longue en **exactement 3 YouTube Shorts** montés
(question du journaliste → réponse de l'invité), avec une direction artistique tirée de 3-4 références,
du motion design synchronisé à la parole, un recadrage 9:16 qui suit les visages et un contrôle qualité mesuré.

> Ce dossier est indépendant du blog : rien dans le site n'a été modifié.

## Installation (gratuite, CPU suffit)

```bash
sudo apt install ffmpeg tesseract-ocr tesseract-ocr-fra libegl1 libgles2   # macOS : brew install ffmpeg tesseract cairo
cd podcast-shorts-studio
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

Au premier lancement, les modèles libres sont téléchargés et mis en cache (`~/.cache/studio`, `~/.cache/huggingface`) :
Whisper (Hugging Face), YuNet (OpenCV Zoo), MediaPipe Face Landmarker (Google), carte Natural Earth et drapeaux
flag-icons (GitHub). Hôtes nécessaires : `huggingface.co` (+ son CDN), `storage.googleapis.com`,
`media.githubusercontent.com`, `raw.githubusercontent.com`.

## Utilisation

**Interface web** (coller un lien ou importer un fichier → références → analyse → validation des 3 sujets → montage → téléchargement) :

```bash
uvicorn app.server:app --host 0.0.0.0 --port 8000     # puis http://localhost:8000
```

**Ligne de commande** :

```bash
python cli.py analyze interview.mp4 --ref ref1.mp4 --ref ref2.mp4 --ref ref3.png --lang fr
python cli.py dump <id>                  # transcription numérotée + candidats -> projects/<id>/review.md
python cli.py choose <id> choices.json   # imposer/éditer les 3 sujets (validés par le code)
python cli.py style <id> art.json        # ajuster la direction artistique
python cli.py render <id>                # montage des 3 Shorts
python tools/qc.py <id>                  # planches de contrôle + calage des sous-titres
```

Livrables dans `projects/<id>/outputs/` : `SHORT_01.mp4` … `SHORT_03.mp4` (1080×1920, H.264 High yuv420p,
AAC 192 k 48 kHz, fréquence d'images de la source, -14 LUFS), `thumbnails/`, `titres.json`, `transcriptions/`
(.txt avec locuteurs + .srt), `minutages.json`, `rapport_montage.md`, `render_report.json` et un `.zip` de l'ensemble.

## Architecture

| Étape | Module | Technique |
|---|---|---|
| Import | `studio/ingest.py` | yt-dlp (liens) ou fichier, FFmpeg |
| Transcription | `studio/transcribe.py` | faster-whisper, horodatage par mot, débuts de mots recalés sur l'attaque de la voix |
| Qui parle | `studio/speakers.py` | timbre MFCC + hauteur, k-means ; rôle journaliste = celui qui pose les questions |
| Sélection | `studio/selection.py` | candidats question→réponse coupés sur phrases complètes ; choix par Claude (IDs validés par le code) ou heuristique, ou par l'agent via `dump`/`choose` |
| Références | `studio/references.py` | coupes, flux optique (mouvement/zoom), visages, palette k-means, OCR Tesseract des sous-titres, planches-contact |
| Vision | `studio/vision.py` | coupes caméra à l'image près, YuNet, suivi, lecture des lèvres (MediaPipe), cadrages single/group/follow/split/wide |
| Motion design | `studio/cues.py`, `studio/graphics.py` | montants, chiffres, %, dates, lieux (carte + drapeau), concepts (pictogrammes), titre d'accroche |
| Sous-titres | `studio/captions.py` | mot par mot synchronisé, karaoké / boîte / pop, mots-clés colorés |
| Rendu | `studio/render.py`, `studio/audio.py` | composition image par image (OpenCV) → x264 ; voix normalisée, bruitages synthétiques, musique avec ducking si fournie |
| Livrables & QA | `studio/export.py`, `tools/qc.py` | ffprobe, blackdetect, collisions visages, calage sous-titres, miniatures |

**Pourquoi pas Remotion pour le rendu ?** Le compositeur Python lit directement les données de vision et les
cadrages image par image, sans navigateur headless ni Node : plus simple à installer, plus rapide sur CPU.
Remotion reste une piste pour de futures animations 3D/React (plugin « Remotion » disponible dans l'Anthropic Directory).

## Coûts

Tout le pipeline est gratuit et local. **Optionnel** : `ANTHROPIC_API_KEY` permet à l'interface web de faire la
sélection éditoriale et la description des références par Claude (facturé à l'usage par l'API Anthropic, de
l'ordre de quelques centimes à quelques dizaines de centimes par podcast selon sa longueur). Sans clé, la sélection
est heuristique — ou faite par Claude Code lui-même via les skills (voir ci-dessous), sans coût d'API supplémentaire.

## Skills Claude Code (dans `.claude/skills/` à la racine du dépôt)

- `shorts-studio-director` : méthode complète, règles éditoriales, lecture de la transcription par l'agent.
- `reference-intelligence` : mesures + lecture visuelle des planches → réglages `style.json`.
- `motion-design-director` : animations dirigées ancrées sur des expressions réellement prononcées (`cues_extra/`).
- `shorts-quality-control` : contrôles mesurés + planches à regarder avant toute livraison.

## Limites connues (honnêtes)

- Séparation des voix acoustique : voix très proches / paroles superposées → rôles à vérifier à l'écran de validation.
  Pour mieux : pyannote.audio (gratuit, token Hugging Face, PyTorch ~2 Go).
- Illustrations = pictogrammes, compteurs, cartes, drapeaux générés. Pas de personnages animés ni de 3D pour l'instant,
  et aucune image de personne réelle n'est fabriquée.
- Les liens YouTube peuvent être bloqués par le site (anti-robot) : importer alors le fichier.
- Upscale > ×2,6 sur une source 720p : léger flou signalé dans le rapport.
- Testé de bout en bout sur une interview synthétique (voix TTS, visages fixes) et des références synthétiques ;
  à valider sur un vrai podcast.
