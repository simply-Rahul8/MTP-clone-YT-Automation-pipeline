"""Follow cards over the sign-off: an Instagram-style card pops up and a finger taps Follow, then a YouTube-style card
replaces it and the finger taps Subscribe and the bell, which rings. One cut for both platforms. No logos: just the
buttons, your handles from config.json and your avatar cropped from my/sheet.png (via my/sheet.json).

Usage:  python follow_cards.py [folder] [--start S] [--y TOP] [--selftest]
Needs youtube_channel and instagram_account in config.json (it skips itself without an Instagram account).
Run it on the final render, before the preview. It finds the shot where your name (creator_name, the sign-off) is
spoken in short/timeline.json and starts 0.11 s into it (3.3 s of cards, so they usually run ~0.7 s into the next
line; with no name in the script pass --start). Safe to re-run: a fresh render is
copied to short-clean.mp4 first, and a short.mp4 that already has cards (md5 in short/cards.json) is redone from that copy.
short.mp4 is replaced only after the new file decodes clean, keeps the duration and has a bit-identical audio stream.
Then look at checks/cards.png: the card (frame y TOP..TOP+150, x 340-1040) must miss the face, the hair and any poster.
"""
import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

FF = imageio_ffmpeg.get_ffmpeg_exe()
REPO = Path(__file__).resolve().parents[3]
CFG = json.loads((REPO / "config.json").read_text(encoding="utf-8")) if (REPO / "config.json").exists() else {}
NAME = CFG.get("creator_name", "")
SUBLINE = f"{NAME} \u00b7 new one daily"
N = 100                              # 3.33 s at 30 fps
OX, CW, CH = 300, 780, 660           # overlay canvas; the finger rises from below the card
CX, CY, W, H = 40, 34, 700, 150      # card inside the canvas (frame x 340-1040)
S = 2                                # draw at 2x, downsample for smooth edges
IG = dict(handle=CFG.get("instagram_account", "").lstrip("@"), btn="Follow", btn_rgb=(0, 149, 246), done="Following",
          ring=True, r=12, bell=False, start=0.0, out=(0.95, 1.15), taps={"btn": 0.52})
YT = dict(handle="@" + CFG.get("youtube_channel", "").lstrip("@"), btn="Subscribe", btn_rgb=(255, 0, 51), done="Subscribed",
          ring=False, r=29, bell=True, start=1.05, out=(3.05, 3.30), taps={"btn": 1.47, "bell": 1.97})


def font(names, px):
    for f in names:
        try:
            return ImageFont.truetype(f, px)
        except OSError:
            pass
    return ImageFont.load_default(px)


BOLD = ("C:/Windows/Fonts/segoeuib.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "DejaVuSans-Bold.ttf")
REGULAR = ("C:/Windows/Fonts/segoeui.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf", "DejaVuSans.ttf")
bold = lambda px: font(BOLD, px * S)


def avatar_face():
    """Square crop around the face of the closed-mouth figure, from the calibration build_poses.py uses."""
    sh = json.loads((REPO / "my/sheet.json").read_text(encoding="utf-8"))
    cx, cy = sh["BOX"][0] + sh["MOUTH"][0], sh["BOX"][1] + sh["MOUTH"][1] - sh["FACE_UP"]
    r = int(sh["FACE_W"] * 0.68)  # face plus hair
    return Image.open(REPO / "my/sheet.png").convert("RGB").crop((cx - r, cy - r, cx + r, cy + r))


def ramp(t, a, b):
    x = min(max((t - a) / (b - a), 0.0), 1.0)
    return x * x * (3 - 2 * x)


def lerp(p, q, k):
    return (p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k)


def fade(im, a):
    im = im.copy()
    im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    return im


def press(t, at):
    return ramp(t, at - 0.07, at) - ramp(t, at, at + 0.10)


def avatar(ring):
    d, o = 104 * S, 120 * S
    m = Image.new("L", (d, d))
    ImageDraw.Draw(m).ellipse((0, 0, d - 1, d - 1), fill=255)
    face = avatar_face().resize((d, d), Image.LANCZOS)
    out = Image.new("RGBA", (o, o))
    if ring:  # story-style gradient ring: yellow -> orange -> pink -> purple along the diagonal
        stops = [(254, 218, 117), (250, 126, 30), (214, 41, 118), (150, 47, 191)]
        g = Image.new("RGB", (o, o))
        px = g.load()
        for y in range(o):
            for x in range(o):
                k = (o - 1 - x + y) / (2 * (o - 1)) * 3
                i = min(int(k), 2)
                px[x, y] = tuple(int(stops[i][c] + (stops[i + 1][c] - stops[i][c]) * (k - i)) for c in range(3))
        rm = Image.new("L", (o, o))
        ImageDraw.Draw(rm).ellipse((0, 0, o - 1, o - 1), fill=255)
        out.paste(g, (0, 0), rm)
        ImageDraw.Draw(out).ellipse((4 * S, 4 * S, o - 4 * S - 1, o - 4 * S - 1), fill=(18, 18, 22, 255))
    out.paste(face, ((o - d) // 2, (o - d) // 2), m)
    return out


def bell(on, angle):
    s = 56 * S
    b = Image.new("RGBA", (s, s))
    d = ImageDraw.Draw(b)
    c, u = s // 2, s / 56
    col = (255, 255, 255, 255 if on else 150)
    d.ellipse((c - 3 * u, 6 * u, c + 3 * u, 12 * u), fill=col)
    d.pieslice((c - 16 * u, 9 * u, c + 16 * u, 41 * u), 180, 360, fill=col)
    d.polygon([(c - 16 * u, 25 * u), (c + 16 * u, 25 * u), (c + 20 * u, 39 * u), (c - 20 * u, 39 * u)], fill=col)
    d.rounded_rectangle((c - 21 * u, 37 * u, c + 21 * u, 42 * u), radius=2 * u, fill=col)
    d.ellipse((c - 5 * u, 42 * u, c + 5 * u, 50 * u), fill=col)
    if not on:  # outline look before the tap
        d.pieslice((c - 12 * u, 13 * u, c + 12 * u, 37 * u), 180, 360, fill=(18, 18, 22, 255))
        d.polygon([(c - 12 * u, 25 * u), (c + 12 * u, 25 * u), (c + 15 * u, 36 * u), (c - 15 * u, 36 * u)], fill=(18, 18, 22, 255))
    return b.rotate(angle, resample=Image.BICUBIC, center=(c, 9 * u))


def layout(st):
    """Button box and bell centre in card coordinates, and both tap points in canvas coordinates."""
    f = bold(27)
    bw = max(f.getbbox(st["btn"])[2], f.getbbox(st["done"])[2]) // S + 56
    bell_c = (W - 22 - 28, H // 2)
    right = bell_c[0] - 28 - 20 if st["bell"] else W - 26
    btn = (right - bw, H // 2 - 29, right, H // 2 + 29)
    return btn, bell_c, {"btn": (CX + (btn[0] + btn[2]) / 2, CY + H / 2 + 6), "bell": (CX + bell_c[0], CY + bell_c[1] + 8)}


def card(st, av, t):
    (x0, y0, x1, y1), (bx, by), _ = layout(st)
    im = Image.new("RGBA", (W * S, H * S))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, W * S - 1, H * S - 1), radius=34 * S, fill=(18, 18, 22, 228), outline=(255, 255, 255, 60), width=2 * S)
    im.alpha_composite(av, (15 * S, (H * S - av.height) // 2))
    size = 31  # a long handle shrinks to end before the button
    while bold(size).getbbox(st["handle"])[2] > (x0 - 162) * S and size > 18:
        size -= 1
    d.text((150 * S, 52 * S), st["handle"], font=bold(size), fill="white", anchor="lm")
    d.text((150 * S, 96 * S), SUBLINE, font=font(REGULAR, 23 * S), fill=(175, 175, 180), anchor="lm")
    done = t >= st["taps"]["btn"]
    k = 1 - 0.07 * press(t, st["taps"]["btn"])
    mx, my, hw, hh = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 * k, (y1 - y0) / 2 * k
    d.rounded_rectangle(((mx - hw) * S, (my - hh) * S, (mx + hw) * S, (my + hh) * S), radius=int(st["r"] * k * S),
                        fill=(58, 58, 62) if done else st["btn_rgb"])
    d.text((mx * S, my * S), st["done"] if done else st["btn"], font=font(BOLD, int(27 * k * S)),
           fill="white", anchor="mm")
    if st["bell"]:
        wig = t - st["taps"]["bell"]
        ringing = 0 <= wig < 0.5
        b = bell(wig >= 0, 18 * math.sin(2 * math.pi * wig / 0.16) * (1 - wig / 0.5) if ringing else 0)
        im.alpha_composite(b, (bx * S - b.width // 2, by * S - b.height // 2))
        if ringing:  # short "ringing" arcs beside the bell
            a = int(255 * (1 - wig / 0.5))
            for sgn in (-1, 1):
                for r in (28, 36):
                    box = ((bx - r) * S, (by - r) * S, (bx + r) * S, (by + r) * S)
                    d.arc(box, 155 if sgn < 0 else -25, 205 if sgn < 0 else 25, fill=(255, 255, 255, a), width=3 * S)
    return im


FINGER = Image.new("RGBA", (150 * S, 150 * S))
try:  # the colour pointing-finger emoji (Windows' Segoe UI Emoji)
    ImageDraw.Draw(FINGER).text((10 * S, 0), "\U0001F446", font=ImageFont.truetype("C:/Windows/Fonts/seguiemj.ttf", 110 * S),
                                embedded_color=True)
except OSError:  # elsewhere: a white touch dot, tip at its top
    ImageDraw.Draw(FINGER).ellipse((20 * S, 0, 80 * S, 60 * S), fill=(255, 255, 255, 230), outline=(0, 0, 0, 200), width=3 * S)
FINGER = FINGER.crop(FINGER.getbbox())
_a = FINGER.getchannel("A").load()
_top = next(y for y in range(FINGER.height) if any(_a[x, y] > 128 for x in range(FINGER.width)))
_xs = [x for x in range(FINGER.width) if _a[x, _top] > 128]
TIP = (sum(_xs) / len(_xs), _top)
P_IG, P_YT = layout(IG)[2], layout(YT)[2]
# finger keyframes (time, canvas point): rise to Follow, hop to Subscribe once the YouTube card is in, then the bell, then leave
PATH = [(0.10, (CX + W - 70, CY + H + 360)), (0.45, P_IG["btn"]), (1.10, P_IG["btn"]), (1.40, P_YT["btn"]),
        (1.62, P_YT["btn"]), (1.90, P_YT["bell"]), (2.15, P_YT["bell"]), (2.45, (CX + W - 30, CY + H + 380))]
TAPS = [(IG["taps"]["btn"], P_IG["btn"]), (YT["taps"]["btn"], P_YT["btn"]), (YT["taps"]["bell"], P_YT["bell"])]


def finger_at(t):
    for (t0, p0), (t1, p1) in zip(PATH, PATH[1:]):
        if t < t1:
            return lerp(p0, p1, ramp(t, t0, t1))
    return PATH[-1][1]


def frame(avs, t):
    cv = Image.new("RGBA", (CW * S, CH * S))
    for st, av in zip((IG, YT), avs):
        if st["start"] <= t <= st["out"][1]:
            e_in, e_out = 1 - (1 - min((t - st["start"]) / 0.2, 1)) ** 3, ramp(t, *st["out"])
            cv.alpha_composite(fade(card(st, av, t), e_in * (1 - e_out)), (CX * S, int((CY - 24 * (1 - e_in) - 16 * e_out) * S)))
    fx = Image.new("RGBA", cv.size)
    fd = ImageDraw.Draw(fx)
    for t0, p in TAPS:
        k = (t - t0) / 0.35
        if 0 <= k < 1:
            r = 18 + 62 * k
            fd.ellipse(((p[0] - r) * S, (p[1] - r) * S, (p[0] + r) * S, (p[1] + r) * S), fill=(255, 255, 255, int(50 * (1 - k))),
                       outline=(255, 255, 255, int(150 * (1 - k))), width=4 * S)
    cv.alpha_composite(fx)
    fa = ramp(t, 0.10, 0.25) * (1 - ramp(t, 2.15, 2.45))
    if fa > 0:
        k = 1 - 0.12 * max(press(t, at) for at, _ in TAPS)
        pos = finger_at(t)
        f = FINGER.resize((int(FINGER.width * k), int(FINGER.height * k)), Image.LANCZOS)
        cv.alpha_composite(fade(f, fa), (int(pos[0] * S - TIP[0] * k), int(pos[1] * S - TIP[1] * k)))
    return cv.resize((CW, CH), Image.LANCZOS)


def sign_off_frame(timeline, name=NAME):
    """First frame of cards: 0.11 s into the shot where the caption word of your name (the sign-off) is spoken last."""
    said = [w[0] for w in timeline["words"] if name and re.sub(r"\W", "", w[2]).upper() == re.sub(r"\W", "", name).upper()]
    assert said, f"no '{name}' word in short/timeline.json: pass --start"
    shot_t = max(s["t"] for s in timeline["shots"] if s["t"] <= said[-1] + 1e-6)
    return round((shot_t + 0.11) * 30)


def probe(mp4):
    """(clean decode?, duration s, audio md5)"""
    bad = subprocess.run([FF, "-v", "error", "-i", str(mp4), "-f", "null", "-"], capture_output=True, text=True).stderr.strip()
    dur = re.search(r"Duration: (\d+):(\d+):([\d.]+)", subprocess.run([FF, "-i", str(mp4)], capture_output=True, text=True).stderr)
    md5 = subprocess.run([FF, "-v", "error", "-i", str(mp4), "-map", "0:a", "-c", "copy", "-f", "md5", "-"],
                         capture_output=True, text=True).stdout.strip()
    return not bad, int(dur[1]) * 3600 + int(dur[2]) * 60 + float(dur[3]), md5


def file_md5(p):
    return hashlib.md5(p.read_bytes()).hexdigest()


def encode(src, seq, f0, oy, out):
    fc = f"[1:v]format=rgba,setpts=PTS+{f0}/30/TB[p];[0:v][p]overlay={OX}:{oy}:eof_action=pass[v]"
    subprocess.run([FF, "-y", "-v", "error", "-i", str(src), "-framerate", "30", "-i", str(seq / "%03d.png"),
                    "-filter_complex", fc, "-map", "[v]", "-map", "0:a",
                    # render.py's exact x264 settings (YouTube's recommended upload spec), audio stream copied untouched
                    "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-maxrate", "16M", "-bufsize", "32M", "-profile:v", "high",
                    "-level:v", "4.2", "-g", "15", "-bf", "2", "-flags", "+cgop", "-pix_fmt", "yuv420p",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-c:a", "copy", "-movflags", "+faststart", str(out)], check=True)


def main(folder, start, top):
    if not (IG["handle"] and YT["handle"] != "@"):
        sys.exit("follow cards skipped: set youtube_channel and instagram_account in config.json")
    mp4, clean, rec = folder / "short.mp4", folder / "short-clean.mp4", folder / "short/cards.json"
    done = json.loads(rec.read_text()) if rec.exists() else {}
    if not (clean.exists() and done.get("out_md5") == file_md5(mp4)):  # a fresh render: keep it as the clean source
        shutil.copy2(mp4, clean)
    timeline = json.loads((folder / "short/timeline.json").read_text(encoding="utf-8"))
    f0 = round(start * 30) if start is not None else sign_off_frame(timeline)
    ok, dur, md5 = probe(clean)
    assert ok, "short-clean.mp4 does not decode clean"
    assert (f0 + N) / 30 <= dur - 0.3, f"cards would run to {(f0 + N) / 30:.2f} s of a {dur:.2f} s video: pass an earlier --start"
    assert top >= 180, "the card must stay below the apps' top bars (y >= 180)"
    seq = folder / "short/cards"
    shutil.rmtree(seq, ignore_errors=True)
    seq.mkdir(parents=True)
    avs = (avatar(True), avatar(False))
    for i in range(N):
        frame(avs, i / 30).save(seq / f"{i:03d}.png")
    tmp = folder / "short/cards-tmp.mp4"
    encode(clean, seq, f0, top - CY, tmp)
    ok2, dur2, md5b = probe(tmp)
    assert ok2 and abs(dur2 - dur) < 0.05 and md5b == md5, f"cards cut failed its checks: clean={ok2} {dur2:.2f}s audio same={md5b == md5}"
    os.replace(tmp, mp4)
    rec.write_text(json.dumps({"out_md5": file_md5(mp4), "first_frame": f0, "top": top}))
    (folder / "checks").mkdir(exist_ok=True)
    picks = "+".join(f"eq(n\\,{f0 + k})" for k in (-1, 12, 22, 44, 52, 66, 82, 96, N))
    subprocess.run([FF, "-v", "error", "-y", "-i", str(mp4), "-vf", f"select='{picks}',crop=1080:760:0:100,scale=270:190,tile=9x1",
                    "-frames:v", "1", "-fps_mode", "vfr", str(folder / "checks/cards.png")], check=True)
    print(f"cards {f0 / 30:.2f}-{(f0 + N) / 30:.2f} s at y {top}-{top + H}; {dur2:.2f} s, decode clean, audio identical; "
          f"look at {folder / 'checks/cards.png'}")


def selftest():
    tl = {"words": [[0.0, 0.3, "Hello"], [50.0, 50.3, "I'm"], [50.3, 50.6, "AJ,"], [51.0, 51.4, "talk"]],
          "shots": [{"t": 0.0}, {"t": 49.8}, {"t": 53.0}]}
    assert sign_off_frame(tl, "AJ") == round((49.8 + 0.11) * 30)
    assert IG["out"][1] < YT["start"] + 0.2 and YT["out"][1] * 30 < N and OX + CX >= 330
    if (REPO / "my/sheet.json").exists():  # drawing needs your character sheet
        im = frame((avatar(True), avatar(False)), 1.5)
        assert im.size == (CW, CH) and im.getbbox()
    print("selftest ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", nargs="?", default=".")
    ap.add_argument("--start", type=float, help="first second of the cards (default: 0.11 s into the sign-off shot)")
    ap.add_argument("--y", type=int, default=186, help="card top in the 1080x1920 frame")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    selftest() if a.selftest else main(Path(a.folder).resolve(), a.start, a.y)
