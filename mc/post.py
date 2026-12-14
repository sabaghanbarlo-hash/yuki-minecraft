#!/usr/bin/env python3
"""Add Minecraft captions + click sounds to a rendered video.

    python -m mc.post in.mp4 in.plan.json out.mp4 [--hl prep/name.hl.json] [--sfx-vol 0.30] [--blur-first 1] [--highlight auto|starred|off]

in.plan.json is written by render_with_sentences.py (the yuki-video plan plus the timing of every sentence).
"""
import argparse, json, subprocess, sys, wave, tempfile, os
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

from . import captions as C
from . import sfx as S


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate", "-of", "json", str(path)],
                       capture_output=True, text=True, check=True)
    st = json.loads(r.stdout)["streams"][0]
    n, d = st["r_frame_rate"].split("/")
    return int(st["width"]), int(st["height"]), float(n) / float(d)


def sentences_from_plan(plan):
    out = []
    for sc in plan.get("scenes", []):
        if sc.get("kind") != "body":
            continue
        if sc.get("sentences"):
            out += [s for s in sc["sentences"] if s.get("text")]
        elif sc.get("text"):                                   # older plan without per-sentence timing: spread the scene text evenly
            import re
            parts = [p for p in re.split(r"(?<=[.!?])\s+", sc["text"]) if p.strip()]
            a, b = sc["t0"], sc["t1"]
            for k, p in enumerate(parts):
                out.append(dict(text=p, t0=a + (b - a) * k / len(parts), t1=a + (b - a) * (k + 1) / len(parts) - 0.1))
    return out


def read_audio(path, sr=S.SR):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-f", "f32le", "-ac", "2", "-ar", str(sr), "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2)


def write_wav(path, x, sr=S.SR):
    x = np.clip(x, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video"); ap.add_argument("plan"); ap.add_argument("out")
    ap.add_argument("--hl", default=None, help="json list of words marked *like this* in the script (always yellow)")
    ap.add_argument("--sfx-vol", type=float, default=0.30)
    ap.add_argument("--blur-first", type=int, default=1, help="how many sentences at the start sit on a blurred picture (the hook); 0 = none")
    ap.add_argument("--highlight", default="auto", choices=["auto", "starred", "off"])
    ap.add_argument("--no-captions", action="store_true")
    ap.add_argument("--no-sfx", action="store_true")
    ap.add_argument("--limit", type=float, default=0, help="only the first N seconds (testing)")
    a = ap.parse_args()

    W, H, fps = probe(a.video)
    plan = json.load(open(a.plan, encoding="utf-8"))
    sents = sentences_from_plan(plan)
    starred = set(json.load(open(a.hl))) if a.hl and Path(a.hl).exists() else set()
    caps = [] if a.no_captions else C.build(sents, starred, a.highlight)
    print(f"{len(sents)} sentences -> {len(caps)} captions, picture {W}x{H} @ {fps:g} fps", flush=True)
    for c in caps:
        c["img"], c["x"], c["y"] = C.render(c["words"], c["hl"], W, H)
        c["rgb"] = c["img"][..., :3].astype(np.float32)
        c["al"] = (c["img"][..., 3:4].astype(np.float32)) / 255.0

    blur_until = 0.0
    if a.blur_first > 0 and sents:
        blur_until = float(sents[min(a.blur_first, len(sents)) - 1]["t1"]) + 0.15
        blur_from = 0.0

    # ---- audio: original + a click when each caption appears
    tmp = Path(tempfile.mkdtemp())
    audio = read_audio(a.video)
    if not a.no_sfx and caps:
        click = S.click()
        ev, last = [], -9.0
        for c in caps:
            if c["t0"] - last >= 0.30:                         # never machine-gun clicks
                ev.append((c["t0"], click)); last = c["t0"]
        track = S.place(ev, len(audio) / S.SR, a.sfx_vol)[: len(audio)]
        audio = audio.copy()
        audio[: len(track)] += track[:, None]
        peak = float(np.abs(audio).max())
        if peak > 0.98:
            audio /= peak / 0.98
    wav = tmp / "mixed.wav"
    write_wav(wav, audio)

    # ---- video: decode -> captions -> encode
    rd = subprocess.Popen(["ffmpeg", "-v", "error", "-i", a.video, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", f"{fps:g}", "-i", "-", "-i", str(wav)]
    if a.limit:
        cmd += ["-t", str(a.limit)]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", a.out]
    wr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    fb = W * H * 3
    k, ci, nf = 0, 0, 0
    while True:
        buf = rd.stdout.read(fb)
        if len(buf) < fb:
            break
        t = k / fps
        if a.limit and t >= a.limit:
            break
        fr = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
        if t < blur_until:                                      # the hook sits on a blurred, slightly darkened picture
            im = Image.fromarray(fr).filter(ImageFilter.GaussianBlur(max(4, H // 55)))
            fr = (np.asarray(im).astype(np.float32) * 0.82).astype(np.uint8)
        while ci < len(caps) and caps[ci]["t1"] <= t:
            ci += 1
        if ci < len(caps) and caps[ci]["t0"] <= t < caps[ci]["t1"]:
            c = caps[ci]
            h, w = c["al"].shape[:2]
            y0, x0 = max(0, c["y"]), max(0, c["x"])
            y1, x1 = min(H, c["y"] + h), min(W, c["x"] + w)
            if y1 > y0 and x1 > x0:
                fr = fr.copy()
                al = c["al"][y0 - c["y"]:y1 - c["y"], x0 - c["x"]:x1 - c["x"]]
                rgb = c["rgb"][y0 - c["y"]:y1 - c["y"], x0 - c["x"]:x1 - c["x"]]
                roi = fr[y0:y1, x0:x1].astype(np.float32)
                fr[y0:y1, x0:x1] = (roi * (1 - al) + rgb * al).astype(np.uint8)
        wr.stdin.write(fr.tobytes())
        k += 1
        nf += 1
        if nf % 600 == 0:
            print(f"  {nf} frames ({t:.0f}s)", flush=True)
    if a.limit:
        rd.kill()
    wr.stdin.close(); rd.stdout.close()
    rc = wr.wait(); rd.wait()
    if rc != 0:
        sys.exit("ffmpeg could not write the final video")
    print(f"done: {a.out} ({nf} frames)", flush=True)


if __name__ == "__main__":
    main()
