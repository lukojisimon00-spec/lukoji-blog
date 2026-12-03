"""Get the source video (URL or local file) into the project folder and extract audio."""
from __future__ import annotations

import logging
import shutil
from pathlib import Path

from .utils import media_info, run

log = logging.getLogger("studio.ingest")


def download_url(url: str, dest_dir: Path, basename: str = "source") -> Path:
    """Download with yt-dlp (YouTube, Vimeo, direct links...). Max 1080p, mp4 preferred."""
    import yt_dlp

    dest_dir.mkdir(parents=True, exist_ok=True)
    opts = {
        "outtmpl": str(dest_dir / f"{basename}.%(ext)s"),
        "format": "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/bv*[height<=1080]+ba/b[height<=1080]/b",
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        path = Path(ydl.prepare_filename(info))
    if not path.exists():
        cands = sorted(dest_dir.glob(f"{basename}.*"))
        if not cands:
            raise RuntimeError("yt-dlp n'a produit aucun fichier")
        path = cands[0]
    if path.suffix != ".mp4":
        mp4 = dest_dir / f"{basename}.mp4"
        run(["ffmpeg", "-y", "-i", path, "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-c:a", "aac", "-b:a", "192k", mp4])
        path.unlink()
        path = mp4
    return path


def import_file(src: Path, dest_dir: Path, basename: str = "source") -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{basename}{src.suffix.lower()}"
    if src.resolve() != dest.resolve():
        shutil.copy2(src, dest)
    return dest


def extract_audio(video: Path, wav: Path, sr: int = 16000) -> Path:
    run(["ffmpeg", "-y", "-i", video, "-vn", "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", wav])
    return wav


def ingest(source: str, project_dir: Path) -> dict:
    media_dir = project_dir / "media"
    if source.startswith(("http://", "https://")):
        log.info("download %s", source)
        video = download_url(source, media_dir)
    else:
        video = import_file(Path(source), media_dir)
    info = media_info(video)
    if "width" not in info:
        raise RuntimeError("Le fichier source ne contient pas de piste vidéo.")
    if not info["has_audio"]:
        raise RuntimeError("Le fichier source ne contient pas de piste audio.")
    extract_audio(video, media_dir / "audio16k.wav")
    info["path"] = str(video)
    return info
