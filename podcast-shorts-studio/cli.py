#!/usr/bin/env python3
"""Command line: run the whole pipeline without the web UI.

  python cli.py run SOURCE [--ref REF ...] [--instructions TEXT] [--lang fr] [--yes]
  python cli.py analyze SOURCE --ref ...     # stops after topic selection (review in the UI or JSON)
  python cli.py render PROJECT_ID
  python cli.py dump PROJECT_ID              # transcript with S<id>, roles and candidates -> review.md
  python cli.py choose PROJECT_ID FILE.json  # [{candidate_id, end_sentence, title, summary, reason, ...}] x3
  python cli.py style PROJECT_ID FILE.json   # deep-merge art-direction overrides into style.json
"""
import argparse
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from studio.pipeline import Project  # noqa: E402
from studio.utils import fmt_ts, read_json, write_json  # noqa: E402


def show_topics(p: Project):
    sel = read_json(p.f("selection.json"))
    print("\n" + sel["note"])
    for k, t in enumerate(sel["topics"], 1):
        print(f"\n=== SHORT {k}: {t['title']}")
        print(f"  Minutage : {fmt_ts(t['start'])} -> {fmt_ts(t['end'])} ({t['duration']} s)")
        print(f"  Question : {t['question']}")
        print(f"  Résumé   : {t['summary']}")
        print(f"  Raison   : {t['reason']}")


def _merge(a: dict, b: dict):
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            _merge(a[k], v)
        else:
            a[k] = v


def dump(p: Project) -> str:
    """Readable transcript for an agent/editor: every sentence id, speaker role, time; then candidates."""
    tr = read_json(p.f("transcript.json"))
    sel = read_json(p.f("selection.json"))
    J = tr["roles"]["journalist"]
    S = tr["sentences"]
    L = [f"# Transcription — {p.id}", "", "JOURNALISTE = locuteur %s" % J, ""]
    for x in S:
        L.append(f"S{x['id']} [{fmt_ts(x['s'])}] {'JOURNALISTE' if x['spk'] == J else 'INVITÉ'}: {x['text']}")
    L += ["", "# Candidats (question -> réponse)", ""]
    for c in sel["candidates"]:
        L.append(f"C{c['id']}: question S{c['q_start']}-S{c['q_end']}, réponse S{c['a_start']}-S{c['a_end']}, "
                 f"fins autorisées {['S%d' % e for e in c['valid_ends']]}, début {fmt_ts(c['start'])}")
    L += ["", "# Sélection actuelle", ""] + [f"- C{t['candidate_id']} -> S{t['s1']} : {t['title']}" for t in sel["topics"]]
    out = "\n".join(L)
    p.f("review.md").write_text(out, encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "analyze", "render", "dump", "choose", "style"])
    ap.add_argument("target")
    ap.add_argument("file", nargs="?")
    ap.add_argument("--ref", action="append", default=[])
    ap.add_argument("--music")
    ap.add_argument("--instructions", default="")
    ap.add_argument("--lang")
    ap.add_argument("--yes", action="store_true", help="valider la sélection sans confirmation")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    if a.cmd == "dump":
        print(dump(Project(a.target)))
        return
    if a.cmd == "choose":
        p = Project(a.target)
        p.set_topics(json.loads(Path(a.file).read_text(encoding="utf-8")))
        show_topics(p)
        return
    if a.cmd == "style":
        p = Project(a.target)
        st = read_json(p.f("style.json"))
        _merge(st, json.loads(Path(a.file).read_text(encoding="utf-8")))
        write_json(p.f("style.json"), st)
        print(json.dumps(st, ensure_ascii=False, indent=1))
        return
    if a.cmd == "render":
        p = Project(a.target)
    else:
        p = Project.create(a.target, a.instructions, a.lang)
        for r in a.ref:
            p.add_reference(Path(r))
        if a.music:
            p.update(music=str(Path(a.music).resolve()))
        p.analyze()
        if p.state["status"] == "error":
            print(p.state["error"])
            sys.exit(1)
        show_topics(p)
        if a.cmd == "analyze":
            print(f"\nProjet {p.id} analysé. Rendu : python cli.py render {p.id}")
            return
        if not a.yes and input("\nValider ces 3 sujets et lancer le montage ? [o/N] ").lower() not in ("o", "y"):
            return
    p.update(validated=True)
    p.render()
    st = p.state
    if st["status"] == "error":
        print(st["error"])
        sys.exit(1)
    print(f"\nTerminé : {p.f('outputs')}")
    print(json.dumps([{"name": r["name"], "ok": r["checks"]["all_ok"]} for r in
                      read_json(p.f("outputs/render_report.json"))], ensure_ascii=False))


if __name__ == "__main__":
    main()
