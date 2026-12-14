"""Old-Minecraft UI sounds, synthesized with numpy (nothing to download, no licences).

click(): the classic button / menu "select" tick of old Minecraft: a very short, dry, slightly wooden click.
"""
import numpy as np

SR = 44100


def _bandpass(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(X, len(x))


def click():
    rng = np.random.default_rng(4)
    n = int(0.085 * SR)
    t = np.arange(n) / SR
    attack = 1 - np.exp(-t / 0.0004)
    ticks = _bandpass(rng.normal(0, 1, n), 1500, 6500) * np.exp(-t / 0.006)              # the "tk" transient
    wood = (np.sin(2 * np.pi * 1850 * t) * np.exp(-t / 0.010) * 0.55
            + np.sin(2 * np.pi * 640 * t) * np.exp(-t / 0.018) * 0.45)                    # a small hollow body
    x = (ticks / (np.abs(ticks).max() + 1e-9) * 0.8 + wood) * attack
    return (x / (np.abs(x).max() + 1e-9) * 0.9).astype(np.float32)


def place(events, total_s, vol=0.30):
    """events: [(time_s, samples)] -> mono float32 track of total_s seconds."""
    out = np.zeros(int(total_s * SR) + SR, np.float32)
    for t, x in events:
        i = int(t * SR)
        if 0 <= i < len(out):
            seg = x[: len(out) - i]
            out[i:i + len(seg)] += seg * vol
    return out
