#!/usr/bin/env python3
"""Same as the engine's generate.py, but the plan.json it writes also carries the start / end time and text of every sentence
(the engine's own plan.json only has scene times). mc/post.py needs them to time the captions.

    python render_with_sentences.py /abs/path/prep/name.txt --tts voicestudio --ref ref.wav --style voxel --no-flow --out /abs/out.mp4

The engine (a clone of the yuki-video repo) is found via $YUKI_ENGINE (default: ./engine). Nothing in the engine is changed.
"""
import os, sys
from pathlib import Path

ENGINE = Path(os.environ.get("YUKI_ENGINE", Path(__file__).resolve().parent / "engine")).resolve()
if not (ENGINE / "generate.py").exists():
    sys.exit(f"yuki-video engine not found at {ENGINE} (git clone https://github.com/sabaghanbarlo-hash/yuki-video engine)")
sys.path.insert(0, str(ENGINE))

from lab import pipeline as P

_orig = P._plan_json


def _plan_json_with_sentences(plan):
    out = _orig(plan)
    for sc, o in zip(plan["scenes"], out["scenes"]):
        o["sentences"] = [dict(text=s.get("text", ""), spoken=s.get("spoken", ""), t0=round(float(s["t0"]), 3), t1=round(float(s["t1"]), 3), mood=s.get("mood"))
                          for s in sc.get("sentences", []) if "t0" in s]
    return out


P._plan_json = _plan_json_with_sentences

# The engine adds a "YUKI'S MIND LAB" title card and a "SUBSCRIBE FOR MORE" outro card to every non-collage video. This channel is a
# different brand, so the video starts straight on the first line and ends on the last one (the engine already supports that for Collage videos).
_build_plan = P.build_plan


def _build_plan_no_cards(*a, **k):
    plan = _build_plan(*a, **k)
    plan["scenes"] = [s for s in plan["scenes"] if s["kind"] not in ("title", "outro")]
    for i, s in enumerate(plan["scenes"]):
        s["idx"] = i
        s["heading"] = ""                                   # no "Talk" / "Time" section chips in the corner
    plan["has_title"] = False
    return plan


P.build_plan = _build_plan_no_cards

import generate
generate.main()
