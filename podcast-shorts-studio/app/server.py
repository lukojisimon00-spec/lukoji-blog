"""Web UI backend: FastAPI. Long steps run in background threads; the page polls the project state.

Run:  uvicorn app.server:app --host 0.0.0.0 --port 8000   (from podcast-shorts-studio/)
"""
from __future__ import annotations

import logging
import shutil
import sys
import tempfile
import threading
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from studio import config, llm  # noqa: E402
from studio.pipeline import Project  # noqa: E402
from studio.utils import read_json  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
app = FastAPI(title="Podcast → Shorts Studio")
STATIC = Path(__file__).parent / "static"
_jobs: dict[str, threading.Thread] = {}


def _proj(pid: str) -> Project:
    if "/" in pid or ".." in pid:
        raise HTTPException(400, "id invalide")
    p = Project(pid)
    if not p.state_path.exists():
        raise HTTPException(404, "projet introuvable")
    return p


def _busy(pid):
    t = _jobs.get(pid)
    return t is not None and t.is_alive()


def _start(pid, fn):
    if _busy(pid):
        raise HTTPException(409, "une tâche est déjà en cours pour ce projet")
    t = threading.Thread(target=fn, daemon=True)
    _jobs[pid] = t
    t.start()


def _save_upload(up: UploadFile, dest_dir: Path) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    name = Path(up.filename or "fichier").name.replace(" ", "_")
    dest = dest_dir / name
    with open(dest, "wb") as f:
        shutil.copyfileobj(up.file, f)
    return dest


@app.get("/api/info")
def info():
    return {"llm": llm.available(), "llm_model": config.ANTHROPIC_MODEL if llm.available() else None,
            "whisper_model": config.WHISPER_MODEL}


@app.post("/api/projects")
def create(url: str = Form(""), instructions: str = Form(""), language: str = Form(""),
           video: UploadFile | None = File(None)):
    if not url and not video:
        raise HTTPException(400, "Fournissez un lien ou un fichier vidéo")
    tmp = None
    if video is not None and video.filename:
        tmp = _save_upload(video, Path(tempfile.mkdtemp()))
        source = str(tmp)
    else:
        source = url.strip()
    p = Project.create(source, instructions, language or None)
    if tmp:  # move upload into the project, keep the original file name out of the way
        dest = p.f("upload") / tmp.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(tmp, dest)
        p.update(source=str(dest))
    return {"id": p.id}


@app.post("/api/projects/{pid}/references")
def add_refs(pid: str, files: list[UploadFile] = File(...)):
    p = _proj(pid)
    if len(p.state["references"]) + len(files) > 4:
        raise HTTPException(400, "4 références maximum")
    tmpdir = Path(tempfile.mkdtemp())
    for f in files:
        p.add_reference(_save_upload(f, tmpdir))
    shutil.rmtree(tmpdir, ignore_errors=True)
    return {"references": [Path(r).name for r in p.state["references"]]}


@app.post("/api/projects/{pid}/music")
def add_music(pid: str, file: UploadFile = File(...)):
    p = _proj(pid)
    dest = _save_upload(file, p.f("music"))
    p.update(music=str(dest))
    return {"music": dest.name}


@app.post("/api/projects/{pid}/analyze")
def analyze(pid: str):
    p = _proj(pid)
    _start(pid, p.analyze)
    return {"ok": True}


@app.get("/api/projects/{pid}")
def get(pid: str):
    p = _proj(pid)
    st = p.state
    st["busy"] = _busy(pid)
    st["log"] = st["log"][-40:]
    sel = read_json(p.f("selection.json"))
    if sel:
        tr = read_json(p.f("transcript.json"))
        S = tr["sentences"]
        st["topics"] = sel["topics"]
        st["alternates"] = sel.get("alternates", [])
        st["selection_note"] = sel["note"]
        st["candidates"] = [{
            "id": c["id"], "question": c["question"], "start": c["start"], "score": c.get("scores", {}).get("total"),
            "ends": [{"id": e, "t": S[e]["e"], "text": S[e]["text"][-90:]} for e in c["valid_ends"]],
        } for c in sel["candidates"]]
    st["style"] = read_json(p.f("style.json"))
    refs = read_json(p.f("references.json")) or []
    st["reference_analysis"] = [{k: r.get(k) for k in ("name", "kind", "avg_shot_sec", "cuts_per_min", "transitions",
                                                       "camera_motion", "zoom_in_ratio", "broll_ratio", "captions")}
                                | {"palette": [x["hex"] for x in r.get("palette", [])[:5]],
                                   "sheet": f"/files/{pid}/refs/{k:02d}/{Path(r['contact_sheet']).name}"
                                   if r.get("contact_sheet") else None}
                                for k, r in enumerate(refs)]
    rep = read_json(p.f("outputs/render_report.json"))
    if rep:
        st["outputs"] = [{"name": r["name"], "title": r["topic"]["title"], "video": f"/files/{pid}/outputs/{r['name']}.mp4",
                          "thumb": f"/files/{pid}/outputs/thumbnails/{r['name']}.jpg", "checks": r["checks"],
                          "qa": {k: r["qa"][k] for k in ("face_overlap_frames", "offscreen_caption_frames", "max_upscale")},
                          "cues": r["cues"]} for r in rep]
        st["zip"] = f"/files/{pid}/outputs/shorts_{pid}.zip"
        st["report"] = f"/files/{pid}/outputs/rapport_montage.md"
    if st.get("media"):
        st["source_url"] = f"/files/{pid}/media/{Path(st['media']['path']).name}"
    return st


class Choice(BaseModel):
    candidate_id: int
    end_sentence: int | None = None
    title: str | None = None


@app.put("/api/projects/{pid}/topics")
def set_topics(pid: str, choices: list[Choice]):
    p = _proj(pid)
    if len(choices) != config.NUM_SHORTS:
        raise HTTPException(400, f"Il faut exactement {config.NUM_SHORTS} sujets")
    try:
        p.set_topics([c.model_dump(exclude_none=True) for c in choices])
    except (ValueError, KeyError) as e:
        raise HTTPException(400, str(e))
    return {"ok": True}


@app.post("/api/projects/{pid}/render")
def render(pid: str):
    p = _proj(pid)
    if not p.state.get("validated"):
        raise HTTPException(400, "Validez d'abord les 3 sujets")
    _start(pid, p.render)
    return {"ok": True}


@app.get("/files/{pid}/{path:path}")
def files(pid: str, path: str):
    p = _proj(pid)
    f = (p.dir / path).resolve()
    if not str(f).startswith(str(p.dir.resolve())) or not f.is_file():
        raise HTTPException(404)
    return FileResponse(f)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
