"""Project orchestration. State is persisted as JSON in projects/<id>/ so every step can be resumed."""
from __future__ import annotations

import logging
import shutil
import time
import traceback
import uuid
import zipfile
from pathlib import Path

from . import config, cues as cues_mod, export, llm, references, selection, speakers, transcribe, vision
from .ingest import ingest
from .render import render_short
from .utils import fmt_ts, media_info, read_json, write_json

log = logging.getLogger("studio.pipeline")


class Project:
    def __init__(self, pid: str):
        self.id = pid
        self.dir = config.PROJECTS_DIR / pid
        self.state_path = self.dir / "project.json"

    # ---------------------------------------------------------------- state
    @classmethod
    def create(cls, source: str, instructions: str = "", language: str | None = None) -> "Project":
        pid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        p = cls(pid)
        p.dir.mkdir(parents=True, exist_ok=True)
        write_json(p.state_path, {"id": pid, "created": time.time(), "source": source, "instructions": instructions,
                                  "language": language or None, "status": "created", "step": "", "progress": 0,
                                  "log": [], "references": [], "music": None, "error": None, "validated": False})
        return p

    @property
    def state(self) -> dict:
        return read_json(self.state_path, {})

    def update(self, **kw):
        st = self.state
        st.update(kw)
        write_json(self.state_path, st)

    def say(self, msg: str, progress: float | None = None, step: str | None = None):
        log.info("[%s] %s", self.id, msg)
        st = self.state
        st["log"].append({"t": time.time(), "msg": msg})
        if progress is not None:
            st["progress"] = round(progress, 3)
        if step:
            st["step"] = step
        write_json(self.state_path, st)

    def add_reference(self, path: Path) -> str:
        ref_dir = self.dir / "references"
        ref_dir.mkdir(parents=True, exist_ok=True)
        dest = ref_dir / path.name
        if path.resolve() != dest.resolve():
            shutil.copy2(path, dest)
        st = self.state
        if str(dest) not in st["references"]:
            st["references"].append(str(dest))
        write_json(self.state_path, st)
        return str(dest)

    def f(self, name: str) -> Path:
        return self.dir / name

    # ---------------------------------------------------------------- analysis
    def analyze(self):
        try:
            self.update(status="analyzing", error=None, progress=0)
            st = self.state
            if not self.f("media/audio16k.wav").exists():
                self.say("Import de la vidéo source…", 0.02, "ingest")
                info = ingest(st["source"], self.dir)
                self.update(media=info)
            info = self.state["media"]
            self.say(f"Source : {info['width']}×{info['height']}, {info['fps']:.3f} i/s, "
                     f"{fmt_ts(info['duration'])}", 0.05)

            tr = read_json(self.f("transcript.json"))
            if not tr:
                self.say(f"Transcription intégrale (Whisper « {config.WHISPER_MODEL} »)…", 0.06, "transcribe")
                tr = transcribe.transcribe(self.f("media/audio16k.wav"), st.get("language"),
                                           progress=lambda p: self.update(progress=round(0.06 + 0.5 * p, 3)))
                from .speakers import load_wav
                n_fix = transcribe.refine_onsets(tr["words"], load_wav(self.f("media/audio16k.wav")))
                self.say(f"{len(tr['words'])} mots transcrits (langue : {tr['language']}) ; "
                         f"{n_fix} débuts de mots recalés sur la voix.", 0.56)
                self.say("Séparation des voix (qui parle quand)…", 0.57, "speakers")
                tr["diarization"] = speakers.diarize(self.f("media/audio16k.wav"), tr["words"])
                tr["sentences"] = transcribe.build_sentences(tr["words"])
                tr["roles"] = speakers.assign_roles(tr["sentences"], tr["words"])
                write_json(self.f("transcript.json"), tr)
            self.say(f"{tr['diarization']['num_speakers']} voix détectées, journaliste = locuteur "
                     f"{tr['roles']['journalist']}.", 0.62)

            self.say("Lecture éditoriale et sélection des 3 sujets…", 0.63, "select")
            sel = selection.select_topics(tr["sentences"], tr["roles"], st.get("instructions", ""))
            write_json(self.f("selection.json"), sel)
            self.say(sel["note"], 0.75)
            if len(sel["topics"]) < config.NUM_SHORTS:
                self.say(f"Attention : seulement {len(sel['topics'])} échange(s) exploitable(s) trouvé(s).")

            self.analyze_references()
            self.update(status="analyzed", progress=1.0, step="review", validated=False)
            self.say("Analyse terminée : validez les 3 sujets avant le montage.")
        except Exception as e:
            log.exception("analysis failed")
            self.update(status="error", error=f"{e}\n{traceback.format_exc()[-1500:]}")

    def analyze_references(self):
        st = self.state
        refs = []
        for k, p in enumerate(st["references"]):
            self.say(f"Analyse de la référence {k + 1}/{len(st['references'])} : {Path(p).name}…",
                     0.76 + 0.2 * k / max(1, len(st["references"])), "references")
            try:
                refs.append(references.analyze_reference(Path(p), self.f(f"refs/{k:02d}")))
            except Exception as e:
                self.say(f"Référence illisible ({Path(p).name}) : {e}")
        if not refs:
            self.say("Aucune référence fournie : direction artistique par défaut.")
        style = references.build_style(refs, st.get("instructions", ""))
        write_json(self.f("references.json"), refs)
        write_json(self.f("style.json"), style)
        self.say("Direction artistique : " + " / ".join(style["principles"][:3]), 0.97)

    # ---------------------------------------------------------------- review
    def set_topics(self, choices: list[dict]):
        """choices: [{candidate_id, end_sentence?, title?}] x3, validated against the transcript."""
        tr = read_json(self.f("transcript.json"))
        sel = read_json(self.f("selection.json"))
        S = tr["sentences"]
        cands = {c["id"]: c for c in sel["candidates"]}
        known = {t["candidate_id"]: t for t in sel["topics"] + sel.get("alternates", [])}
        topics = []
        for ch in choices:
            c = cands[int(ch["candidate_id"])]
            ends = c["valid_ends"]
            end = int(ch.get("end_sentence", c["end_sentence"]))
            if end not in ends and not (c["a_start"] <= end <= c["a_end"]):
                raise ValueError(f"Fin S{end} hors de la réponse du candidat C{c['id']}")
            base = known.get(c["id"], {})
            d = selection.describe(S, c, end)
            topics.append({
                **base, "candidate_id": c["id"], "s0": c["q_start"], "s1": end,
                "title": (ch.get("title") or base.get("title") or selection._short_title(d["question"])).strip(),
                "question": d["question"], "start": d["start"], "end": d["end"],
                "duration": round(d["end"] - d["start"], 2),
                "summary": ch.get("summary") or base.get("summary", "Choisi manuellement."),
                "reason": ch.get("reason") or base.get("reason", "Choisi manuellement par l'utilisateur."),
                "alt_titles": ch.get("alt_titles") or base.get("alt_titles", []),
                "hook_words": ch.get("hook_words") or base.get("hook_words", ""),
                "method": ch.get("method") or base.get("method", "manuel"),
            })
        spans = sorted((t["start"], t["end"]) for t in topics)
        for a, b in zip(spans, spans[1:]):
            if b[0] < a[1]:
                raise ValueError("Deux extraits se chevauchent.")
        sel["topics"] = topics
        write_json(self.f("selection.json"), sel)
        self.update(validated=True)

    # ---------------------------------------------------------------- render
    def render(self, only: list[int] | None = None):
        try:
            self.update(status="rendering", error=None, progress=0, step="render")
            st = self.state
            tr = read_json(self.f("transcript.json"))
            sel = read_json(self.f("selection.json"))
            style = read_json(self.f("style.json"))
            info = media_info(st["media"]["path"])
            out = self.f("outputs")
            (out / "thumbnails").mkdir(parents=True, exist_ok=True)
            (out / "transcriptions").mkdir(exist_ok=True)
            S, Wd = tr["sentences"], tr["words"]
            cands = {c["id"]: c for c in sel["candidates"]}
            report = []
            for k, topic in enumerate(sel["topics"]):
                if only and k not in only:
                    continue
                name = f"SHORT_{k + 1:02d}"
                base_p = k / len(sel["topics"])
                c = cands[topic["candidate_id"]]
                topic["question_end"] = S[c["q_end"]]["e"]
                w0, w1 = S[topic["s0"]]["w0"], S[topic["s1"]]["w1"]
                clip_words = Wd[w0:w1 + 1]
                self.say(f"{name} : analyse des visages et des plans…", base_p + 0.02)
                an = vision.analyze_clip(st["media"]["path"], max(0, topic["start"] - 0.5), topic["end"] + 0.6,
                                         info["fps"], Wd)
                write_json(self.f(f"work/{name}/vision.json"), an)
                self.say(f"{name} : plan d'animations synchronisées…", base_p + 0.08)
                cue_list = cues_mod.plan_cues(clip_words, topic["start"] - 0.15, style["graphics_density"],
                                              st.get("instructions", ""))
                extra = read_json(self.f(f"cues_extra/{name}.json"), [])
                if extra:
                    found = cues_mod.anchor_extra(extra, clip_words)
                    self.say(f"{name} : {len(found)}/{len(extra)} animation(s) dirigée(s) ancrée(s) sur la parole.")
                    cue_list = cues_mod.schedule(cue_list + found, clip_words, topic["start"] - 0.15,
                                                 style["graphics_density"])
                emph = set()
                for cu in cue_list:
                    emph.update(range(cu["w0"], cu["w1"] + 1))
                emph = {clip_words[i]["i"] for i in emph if i < len(clip_words)}
                hook = {cues_mod._n(x) for x in str(topic.get("hook_words", "")).split()}
                emph |= {w["i"] for w in clip_words if cues_mod._n(w["w"]) in hook and len(cues_mod._n(w["w"])) > 3}
                for cu in cue_list:  # store clip-word anchors as transcript words for the report
                    cu["said"] = " ".join(w["w"] for w in clip_words[cu["w0"]:cu["w1"] + 1])
                self.say(f"{name} : montage ({len(cue_list)} animations)…", base_p + 0.1)
                dest = out / f"{name}.mp4"
                qa = render_short(st["media"]["path"], topic, clip_words, an, style, cue_list, dest,
                                  self.f(f"work/{name}"), emph, music=st.get("music"),
                                  progress=lambda p, b=base_p: self.update(
                                      progress=round(b + (0.12 + 0.85 * p) / len(sel["topics"]), 3)))
                checks = export.qa_check(dest, qa["duration"], info["fps"])
                export.thumbnail(dest, an, qa["clip_start"] - an["start"], topic["title"], style,
                                 out / "thumbnails" / f"{name}.jpg")
                (out / "transcriptions" / f"{name}.txt").write_text(
                    export.transcript_txt(S, topic["s0"], topic["s1"], tr["roles"]), encoding="utf-8")
                (out / "transcriptions" / f"{name}.srt").write_text(
                    export.srt(clip_words, qa["clip_start"], tr["roles"]), encoding="utf-8")
                report.append({"name": name, "topic": topic, "qa": qa, "checks": checks,
                               "cues": [{k2: v for k2, v in cu.items() if k2 in ("type", "t0", "t1", "label", "said",
                                                                                   "icon", "why")} for cu in cue_list],
                               "shots": [{"t0": s["t0"], "t1": s["t1"], "layout": s["layout"]} for s in an["shots"]],
                               "detector": an["detector"], "mouth_meter": an["mouth_meter"]})
                self.say(f"{name} terminé — contrôles {'OK' if checks['all_ok'] else 'À VÉRIFIER'}.")
            write_json(self.f("outputs/render_report.json"), report)
            self.write_deliverables(report, sel, style, tr)
            self.update(status="done", progress=1.0, step="done")
            self.say("Les 3 Shorts sont prêts.")
        except Exception as e:
            log.exception("render failed")
            self.update(status="error", error=f"{e}\n{traceback.format_exc()[-1500:]}")

    # ---------------------------------------------------------------- deliverables
    def write_deliverables(self, report, sel, style, tr):
        out = self.f("outputs")
        titles = {r["name"]: {"titre": r["topic"]["title"], "alternatives": r["topic"].get("alt_titles", []),
                              "description": r["topic"]["question"]} for r in report}
        write_json(out / "titres.json", titles)
        write_json(out / "minutages.json", {r["name"]: {
            "debut_source": fmt_ts(r["qa"]["clip_start"]), "fin_source": fmt_ts(r["qa"]["clip_end"]),
            "debut_s": round(r["qa"]["clip_start"], 3), "fin_s": round(r["qa"]["clip_end"], 3),
            "duree_s": round(r["qa"]["duration"], 2)} for r in report})
        L = [f"# Rapport de montage — projet {self.id}", "",
             f"Source : `{Path(self.state['media']['path']).name}` — transcription Whisper « {tr['model']} » "
             f"({tr['language']}), {tr['diarization']['num_speakers']} voix ({tr['diarization']['method']}).",
             f"Sélection : {sel['note']}", "", "## Direction artistique (issue des références)", ""]
        L += [f"- {p}" for p in style["principles"]]
        if style.get("llm"):
            for pr in style["llm"].get("per_reference", []):
                L.append(f"- **{pr.get('name')}** : {pr.get('description')}")
        L += ["", f"Palette : accent {style['palette']['accent']}, secondaire {style['palette']['accent2']} — "
                  f"sous-titres {style['captions']['style']}, {style['captions']['words_per_chunk']} mots, "
                  f"{'MAJUSCULES' if style['captions']['uppercase'] else 'casse normale'} — transitions "
                  f"{style['transitions']} — densité graphique {style['graphics_density']}.", ""]
        for r in report:
            t, qa, ch = r["topic"], r["qa"], r["checks"]
            L += [f"## {r['name']} — {t['title']}", "",
                  f"- **Minutage source** : {fmt_ts(qa['clip_start'])} → {fmt_ts(qa['clip_end'])} "
                  f"({qa['duration']:.1f} s)",
                  f"- **Question exacte** : « {t['question']} »",
                  f"- **Résumé** : {t['summary']}",
                  f"- **Pourquoi** : {t['reason']} (méthode : {t.get('method')})",
                  f"- **Cadrage** : détecteur {r['detector']}, lecture des lèvres "
                  f"{'active' if r['mouth_meter'] else 'indisponible'} ; plans : " +
                  ", ".join(f"{s['layout']} {s['t0']:.1f}-{s['t1']:.1f}s" for s in r["shots"]),
                  f"- **Répartition des cadrages (images)** : {qa['layouts']} ; agrandissement max ×{qa['max_upscale']:.2f}"
                  + (" ⚠️ source basse définition, léger flou possible" if qa["max_upscale"] > 2.6 else ""),
                  "- **Animations synchronisées** :"]
            L += [f"  - {c['t0']:.2f}s → {c['t1']:.2f}s · {c['type']} « {c.get('label')} » déclenché par « {c['said']} »"
                  + (f" ({c['why']})" if c.get("why") else "") for c in r["cues"]] or ["  - aucune"]
            L += [f"- **Contrôles qualité (mesurés)** : 1080×1920 {_ok(ch['resolution_1080x1920'])}, H.264 "
                  f"{_ok(ch['codec_h264'])}, AAC {_ok(ch['audio_aac'])}, i/s = source {_ok(ch['fps_matches_source'])}, "
                  f"écart A/V {ch['av_duration_gap_ms']} ms {_ok(ch['av_sync_ok'])}, écrans noirs "
                  f"{_ok(ch['no_black_frames'])}, images où un graphique touche un visage : "
                  f"{qa['face_overlap_frames']}, sous-titres hors cadre : {qa['offscreen_caption_frames']}.", ""]
        L += ["## Limites connues", "",
              "- La séparation des voix est acoustique (MFCC) : deux voix très proches ou des paroles superposées "
              "peuvent être mal attribuées. Vérifiez les questions dans l'écran de validation.",
              "- Les illustrations sont des pictogrammes, compteurs, cartes et drapeaux générés : aucune image de "
              "personne réelle n'est fabriquée.",
              "" if llm.available() else "- Sans clé ANTHROPIC_API_KEY, la sélection et les illustrations "
              "conceptuelles reposent sur des règles et non sur une compréhension fine du propos."]
        (out / "rapport_montage.md").write_text("\n".join(L), encoding="utf-8")
        with zipfile.ZipFile(out / f"shorts_{self.id}.zip", "w", zipfile.ZIP_STORED) as z:
            for p in sorted(out.rglob("*")):
                if p.is_file() and p.suffix != ".zip":
                    z.write(p, p.relative_to(out))


def _ok(b):
    return "✅" if b else "❌"
