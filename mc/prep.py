#!/usr/bin/env python3
"""Prepare a script for the yuki-video engine.

    python -m mc.prep scripts/my-video.txt --out prep

Writes prep/<name>.txt (the script without *emphasis* marks, which the engine does not know) and prep/<name>.hl.json
(the words you marked with *asterisks*: they are always yellow in the captions). Also prints the video title.
"""
import argparse, json, re
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script"); ap.add_argument("--out", default="prep")
    a = ap.parse_args()
    src = Path(a.script)
    text = src.read_text(encoding="utf-8")
    starred = set()
    for m in re.finditer(r"\*([^*\n]{1,60})\*", text):
        for w in m.group(1).split():
            w = re.sub(r"[^A-Za-z0-9'\-]", "", w).lower()
            if w:
                starred.add(w)
    clean = re.sub(r"\*([^*\n]{1,60})\*", r"\1", text)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    (out / f"{src.stem}.txt").write_text(clean, encoding="utf-8")
    (out / f"{src.stem}.hl.json").write_text(json.dumps(sorted(starred)), encoding="utf-8")
    print(f"prepared {out / (src.stem + '.txt')} ({len(starred)} highlighted words)")


if __name__ == "__main__":
    main()
