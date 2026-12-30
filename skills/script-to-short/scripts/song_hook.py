"""Where to cut a film song or BGM for a sound moment (2026-12-30, Thaniyana Neram + the Asareeri teaser BGM): the most
repeated 4 s window (the chorus, by chroma self-similarity) and the loudest stretch. Whisper can't find a Tamil hook line
in a mixed song, so this listens for repetition and energy instead. Skip a label's ad at the start (Saregama's lyrical
videos open with a ~4 s "Saregama Carvaan" ad).

  <lab>/.venv python song_hook.py <audio> [--skip 4]   (librosa comes with setup_chatterbox.py's venv, ~/tts-lab or $TTS_LAB)
  -> chorus candidates (start s, repeat score, loudness) and the loudest 3 s windows; use one as sound=<file>@<start>"""
import sys
import numpy as np


def analyse(y, sr, skip=0.0, win=4.0, hop_s=0.5):
    import librosa
    hop = int(sr * hop_s)
    c = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop)
    c /= np.linalg.norm(c, axis=0, keepdims=True) + 1e-9
    w = int(win / hop_s)
    n = c.shape[1] - w
    X = np.stack([c[:, i:i + w].ravel() for i in range(n)])
    X /= np.linalg.norm(X, axis=1, keepdims=True) + 1e-9
    S = X @ X.T
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    db = 20 * np.log10(rms + 1e-9)
    far = np.abs(np.arange(n)[:, None] - np.arange(n)[None, :]) >= 2 * w  # a repeat must be a separate occurrence
    rep = np.array([np.sort(S[i][far[i]])[-3:].mean() if far[i].any() else 0 for i in range(n)])
    ok = np.arange(n) * hop_s >= skip
    loud = np.array([db[i:i + int(3 / hop_s)].mean() for i in range(n)])
    # a chorus is both repeated and loud: rank by repetition among windows within 6 dB of the loudest
    cand = [i for i in np.argsort(rep)[::-1] if ok[i] and loud[i] > loud[ok].max() - 6]
    return [(i * hop_s, rep[i], loud[i]) for i in cand], [(i * hop_s, loud[i]) for i in np.argsort(loud)[::-1] if ok[i]]


def pick(found, gap=8.0, k=5):
    out = []
    for t, *rest in found:
        if all(abs(t - o[0]) >= gap for o in out):
            out.append((t, *rest))
        if len(out) == k:
            break
    return out


def selftest():
    sr = 22050
    t = np.arange(int(sr * 4)) / sr
    verse = lambda f: 0.1 * np.sin(2 * np.pi * f * t)
    hook = 0.4 * (np.sin(2 * np.pi * 440 * t) + np.sin(2 * np.pi * 554 * t) * (t % 1 < 0.5))
    y = np.concatenate([verse(196), hook, verse(247), verse(294), hook, verse(330), hook])  # hook at 4, 16 and 24 s
    chorus, _ = analyse(y.astype(np.float32), sr)
    assert any(abs(c[0] - x) <= 0.5 for c in chorus[:3] for x in (4, 16, 24)), chorus[:3]
    print("song_hook selftest ok")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
        sys.exit()
    import librosa
    path = sys.argv[1]
    skip = float(sys.argv[sys.argv.index("--skip") + 1]) if "--skip" in sys.argv else 0.0
    y, sr = librosa.load(path, sr=22050, mono=True)
    chorus, loudest = analyse(y, sr, skip)
    print("chorus candidates (most repeated, loud):")
    for t, r, l in pick(chorus):
        print(f"  {t:6.1f} s  repeat {r:.3f}  {l:5.1f} dB")
    print("loudest 3 s windows:")
    for t, l in pick(loudest, gap=4.0):
        print(f"  {t:6.1f} s  {l:5.1f} dB")
