"""Render the 10 s Claude-gigachad animation (fire, embers, CLAUDE slam title, laser flares) from gigachad.gif.
Rise, shake and fade are CSS in claude-meme.js, so the frames have no black edges.

  python make_meme.py gigachad.gif Impact.ttf out.gif
Needs numpy + Pillow (LXC 113: /opt/voice/train/claude-mww/venv). Timed to ihtbtw_meme.mp3 ("It Has To Be This Way",
vocals start ~0.2 s in).
"""
import math
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SRC, FONT, OUT = sys.argv[1:4]
W, H = 390, 429          # output size (1.3x source)
FPS, SECONDS = 10, 10.5
N = int(FPS * SECONDS)
rng = random.Random(3)
nrng = np.random.default_rng(3)

# source frames, scaled
src = Image.open(SRC)
base = []
for i in range(src.n_frames):
    src.seek(i)
    base.append(src.convert("RGB").resize((W, H), Image.LANCZOS))
src_ms = src.info.get("duration", 70)
EYES = [(int(127 * 1.3), int(97 * 1.3)), (int(168 * 1.3), int(92 * 1.3))]

# fire palette: black -> deep red -> orange -> yellow -> white (37 steps, like the Doom fire)
stops = [(0, (0, 0, 0)), (8, (120, 10, 0)), (16, (220, 50, 0)), (24, (255, 140, 10)), (31, (255, 220, 60)), (36, (255, 255, 230))]
PAL = np.zeros((37, 3), np.float32)
for (a, ca), (b, cb) in zip(stops, stops[1:]):
    for k in range(a, b + 1):
        t = (k - a) / (b - a)
        PAL[k] = [ca[c] + (cb[c] - ca[c]) * t for c in range(3)]
FW, FH = W // 3, H // 3
fire = np.zeros((FH, FW), np.int32)


def step_fire(intensity):
    fire[-1, :] = int(36 * intensity)
    for y in range(FH - 1, 0, -1):
        row = fire[y]
        r = nrng.integers(0, 4, FW)
        dst = (np.arange(FW) - r + 1) % FW
        dec = (r & 1) * (nrng.random(FW) < 0.75) + (nrng.random(FW) < 0.08)
        fire[y - 1, dst] = np.maximum(row - dec, 0)


SMOKE = (np.clip((np.arange(H) / H - 0.45) / 0.55, 0, 1) ** 1.5 * 0.75)[:, None, None]


def burn(img):
    """Darken the lower part (smoke), then lay the flames over it with alpha (not additive, so they read as fire)."""
    b = np.asarray(img, np.float32) * (1 - SMOKE) + SMOKE * np.array([40, 5, 0], np.float32)
    rgb = Image.fromarray(PAL[fire].astype(np.uint8)).resize((W, H), Image.BILINEAR).filter(ImageFilter.GaussianBlur(1.2))
    a = Image.fromarray((np.clip(fire / 14.0, 0, 1) * 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)
    a = np.asarray(a.filter(ImageFilter.GaussianBlur(1.5)), np.float32)[..., None] / 255
    out = b * (1 - a) + np.asarray(rgb, np.float32) * a
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


embers = []


def ember_layer(t):
    if t > 0.3:
        for _ in range(4):
            embers.append([rng.uniform(0, W), H + 5, rng.uniform(-0.8, 0.8), rng.uniform(3, 7), rng.uniform(1.2, 3.2), 1.0])
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for e in embers:
        e[0] += e[2] + math.sin(e[1] / 23) * 0.8
        e[1] -= e[3]
        e[5] -= 0.012
        r = e[4]
        c = (255, int(120 + 100 * e[5]), int(30 * e[5]))
        c = tuple(int(v * max(e[5], 0)) for v in c)
        d.ellipse([e[0] - r, e[1] - r, e[0] + r, e[1] + r], fill=c)
    embers[:] = [e for e in embers if e[1] > -10 and e[5] > 0]
    return img.filter(ImageFilter.GaussianBlur(0.8))


def add(a, b):
    return Image.fromarray(np.clip(np.asarray(a, np.int16) + np.asarray(b, np.int16), 0, 255).astype(np.uint8))


font = ImageFont.truetype(FONT, 64)
WORD = "CLAUDE"
tw = font.getbbox(WORD)[2]


def title(t, scale):
    """WORD in a fire gradient with an orange glow, scaled for the slam."""
    th = 80
    mask = Image.new("L", (tw + 20, th))
    ImageDraw.Draw(mask).text((10, 4), WORD, font=font, fill=255)
    grad = np.zeros((th, tw + 20, 3), np.uint8)
    for y in range(th):
        k = y / th
        grad[y] = (255, int(250 - 180 * k), int(120 - 120 * k))
    txt = Image.fromarray(grad)
    stroke = Image.new("L", mask.size)
    ImageDraw.Draw(stroke).text((10, 4), WORD, font=font, fill=255, stroke_width=4, stroke_fill=255)
    glow = stroke.filter(ImageFilter.GaussianBlur(8))
    pulse = 0.75 + 0.25 * math.sin(t * 2 * math.pi * 2)
    layer = Image.new("RGBA", mask.size, (0, 0, 0, 0))
    layer.paste(Image.new("RGBA", mask.size, (255, 90, 0, 255)), mask=glow.point(lambda v: int(v * pulse)))
    layer.paste(Image.new("RGBA", mask.size, (20, 0, 0, 255)), mask=stroke)
    layer.paste(txt.convert("RGBA"), mask=mask)
    if scale != 1:
        layer = layer.resize((int(layer.width * scale), int(layer.height * scale)), Image.LANCZOS)
    return layer


def flare(img, t):
    """Laser-eye flares pulsing on the beat (~ every 0.5 s)."""
    beat = (t * 2) % 1
    s = 1 + 1.5 * max(0, 1 - beat * 3)
    fl = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(fl)
    for x, y in EYES:
        r = 14 * s
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 40, 20))
        d.line([x - 60 * s, y, x + 60 * s, y], fill=(255, 120, 100), width=3)
    return add(img, fl.filter(ImageFilter.GaussianBlur(6)))


frames = []
for i in range(N):
    t = i / FPS
    b = base[int(t * 1000 / src_ms) % len(base)].copy()
    # rise + zoom in over the first 0.6 s
    p = min(1, t / 0.6)
    ease = 1 - (1 - p) ** 3
    z = 1.35 - 0.35 * ease
    bz = b.resize((int(W * z), int(H * z)), Image.LANCZOS)
    canvas = Image.new("RGB", (W, H))
    canvas.paste(bz, ((W - bz.width) // 2, (H - bz.height) // 2))  # rise is done in CSS (claude-meme.js)
    canvas = flare(canvas, t) if t > 0.6 else canvas
    step_fire(min(1, 0.4 + t / 1.5))
    step_fire(min(1, 0.4 + t / 1.5))
    canvas = burn(canvas)
    canvas = add(canvas, ember_layer(t))
    # warm vignette
    # title slam at 0.6 s
    if t >= 0.6:
        q = min(1, (t - 0.6) / 0.25)
        sc = 2.2 - 1.2 * (1 - (1 - q) ** 2)
        tl = title(t, sc)
        canvas.paste(tl, ((W - tl.width) // 2, 14 - (tl.height - 80) // 2), tl)
    # white flash on the slam
    if 0.6 <= t < 0.9:
        a = 1 - (t - 0.6) / 0.3
        canvas = Image.blend(canvas, Image.new("RGB", (W, H), (255, 240, 220)), 0.8 * a)
    frames.append(canvas)

pal = [f.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for f in frames]
pal[0].save(OUT, save_all=True, append_images=pal[1:], duration=int(1000 / FPS), optimize=True, disposal=1)
strip = Image.new("RGB", (W * 4, H))
for k, s in enumerate([3, 8, 25, 75]):
    strip.paste(frames[s], (k * W, 0))
strip.save(OUT.rsplit(".", 1)[0] + "_strip.png")
print("frames", N)
