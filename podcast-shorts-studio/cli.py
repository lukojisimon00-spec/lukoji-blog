#!/usr/bin/env python3
"""Command line: run the whole pipeline without the web UI.

  python cli.py run SOURCE [--ref REF ...] [--instructions TEXT] [--lang fr] [--yes]
  python cli.py analyze SOURCE --ref ...     # stops after topic selection (review in the UI or JSON)
  python cli.py render PROJECT_ID
"""
import argparse
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from studio.pipeline import Project  # noqa: E402
from studio.utils import fmt_ts, read_json  # noqa: E402


def show_topics(p: Project):
    sel = read_json(p.f("selection.json"))
    print("\n" + sel["note"])
    for k, t in enumerate(sel["topics"], 1):
        print(f"\n=== SHORT {k}: {t['title']}")
        print(f"  Minutage : {fmt_ts(t['start'])} -> {fmt_ts(t['end'])} ({t['duration']} s)")
        print(f"  Question : {t['question']}")
        print(f"  Résumé   : {t['summary']}")
        print(f"  Raison   : {t['reason']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "analyze", "render"])
    ap.add_argument("target")
    ap.add_argument("--ref", action="append", default=[])
    ap.add_argument("--music")
    ap.add_argument("--instructions", default="")
    ap.add_argument("--lang")
    ap.add_argument("--yes", action="store_true", help="valider la sélection sans confirmation")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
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
