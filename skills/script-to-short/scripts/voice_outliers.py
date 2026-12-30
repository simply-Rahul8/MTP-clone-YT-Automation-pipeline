"""Flags lines whose pitch doesn't match the rest of the Short, before anyone hears it (found 2026-12-26: a closing line
re-voiced alone as [excited] came out at 250 Hz against 109-203 Hz for every other line, and it sounded like someone else).

Usage:  python voice_outliers.py [folder] [--wav file]
Splits short/voice.wav at the shot starts of short/timeline.json (one shot per line here) and prints each line's median
pitch (autocorrelation F0). OUTLIER = over 1.6x or under 0.65x the median line. Calibrated on 2026-12-30: approved lines
reached 1.49x (an excited CTA), the bad retake 1.84x. Use the clean voice track: on the final mix, music in the pauses
reads as pitch, and a cepstral timbre distance was tried and dropped (0.16-0.81 inside one consistent take).
Fix an outlier by regenerating that line in its neighbours' tone ([normal] for a line voiced alone).
"""
import argparse
import json
import sys
import wave
from pathlib import Path

import numpy as np


def load(path):
    r = wave.open(str(path))
    a = np.frombuffer(r.readframes(r.getnframes()), np.int16).astype(float)
    return (a.reshape(-1, r.getnchannels())[:, 0] if r.getnchannels() > 1 else a), r.getframerate()


def f0(x, sr):
    out, n, hop, lo, hi = [], int(0.04 * sr), int(0.02 * sr), int(sr / 450), int(sr / 70)
    for i in range(0, len(x) - n, hop):
        f = x[i:i + n] - x[i:i + n].mean()
        if np.sqrt((f ** 2).mean()) < 700:
            continue
        ac = np.correlate(f, f, "full")[n - 1:]
        if ac[0] > 0:
            k = lo + np.argmax(ac[lo:hi])
            if ac[k] / ac[0] > 0.5:
                out.append(sr / k)
    return float(np.median(out)) if out else 0.0


def judge(pitches):
    """-> per line: '' or how far its pitch is from the median line"""
    mp = np.median([p for p in pitches if p])
    return [f"pitch {p / mp:.2f}x" if p and not 0.65 * mp <= p <= 1.6 * mp else "" for p in pitches]


def main(folder, wav):
    tl = json.loads((folder / "short/timeline.json").read_text(encoding="utf-8"))
    x, sr = load(wav or folder / "short/voice.wav")
    starts = [s["t"] for s in tl["shots"]] + [len(x) / sr]
    segs = [(a, b, " ".join(w[2] for w in tl["words"] if a <= w[0] < b)) for a, b in zip(starts, starts[1:]) if b - a > 0.3]
    pitches = [f0(x[int(a * sr):int(b * sr)], sr) for a, b, _ in segs]
    flags = judge(pitches)
    for (a, _, text), p, why in zip(segs, pitches, flags):
        print(f"{a:6.2f}s  f0 {p:4.0f} Hz  {'OUTLIER ' + why if why else 'ok':20} {text[:60]}")
    print(f"{sum(bool(w) for w in flags)} outlier line(s) of {len(segs)}")
    return 1 if any(flags) else 0


def selftest():
    assert judge([136, 117, 203, 111, 250]) == ["", "", "", "", "pitch 1.84x"]  # 2026-12-30 numbers: 203 Hz ok, 250 Hz flagged
    assert judge([150, 0, 160]) == ["", "", ""]  # a silent shot gets no verdict
    sr = 24000
    t = np.arange(sr) / sr
    assert abs(f0(8000 * np.sin(2 * np.pi * 150 * t), sr) - 150) < 3
    print("selftest ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", nargs="?", default=".")
    ap.add_argument("--wav", type=Path)
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    sys.exit(selftest() if a.selftest else main(Path(a.folder).resolve(), a.wav))
