#!/usr/bin/env python3
"""NANDI wallpapers for NandiOS, drawn from the brand palette.

Writes packages/nandios-branding/wallpapers/<Id>.jpg (3840x2160) and
<Id>-thumb.jpg (480x270). nandios-branding installs each one as a Plasma
wallpaper package /usr/share/wallpapers/NandiOS-<Id>/, so they show up both in
the Bienvenida ("Personalizá tu PC") and in Plasma's own wallpaper chooser.
Deterministic (fixed seeds): running it again gives the same images.

usage: make-wallpapers.py [outdir]     (needs Pillow and numpy)
See docs/14-branding.md.
"""
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 3840, 2160
SS = 2                                  # supersampling for smooth lines
NAVY = (0x15, 0x23, 0x31)
NAVY_DEEP = (0x0E, 0x18, 0x22)
NAVY_LIFT = (0x1E, 0x33, 0x47)
GOLD = (0xC1, 0x8E, 0x3A)
GOLD_SOFT = (0xE0, 0xB8, 0x6A)
STEEL = (0xA0, 0xAE, 0xC0)
CREAM = (0xF4, 0xEF, 0xE6)


def gradient(top, bottom, w=W, h=H, radial=None):
    """Vertical gradient, optionally plus a radial glow (cx, cy, r, color, strength)."""
    y = np.linspace(0, 1, h)[:, None, None]
    img = np.array(top, float) * (1 - y) + np.array(bottom, float) * y
    img = np.repeat(img, w, axis=1)
    if radial:
        cx, cy, r, color, k = radial
        yy, xx = np.mgrid[0:h, 0:w]
        d = np.sqrt((xx - cx * w) ** 2 + (yy - cy * h) ** 2) / (r * w)
        a = np.clip(1 - d, 0, 1) ** 2 * k
        img = img * (1 - a[..., None]) + np.array(color, float) * a[..., None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")


def grain(img, amount=3.0, seed=1):
    rng = np.random.default_rng(seed)
    a = np.asarray(img, float) + rng.normal(0, amount, (img.height, img.width, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def overlay(base, draw_fn, blur=0):
    """Draw on a transparent layer at SS x, scale down, composite."""
    layer = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(layer), W * SS, H * SS)
    layer = layer.resize((W, H), Image.LANCZOS)
    if blur:
        glow = layer.filter(ImageFilter.GaussianBlur(blur))
        base = Image.alpha_composite(base.convert("RGBA"), glow)
    return Image.alpha_composite(base.convert("RGBA"), layer).convert("RGB")


def rgba(c, a):
    return (c[0], c[1], c[2], int(a))


# ------------------------------------------------------------------ designs
def ondas():
    """Gold contour lines flowing across deep navy, like a topographic map."""
    base = gradient(NAVY_DEEP, NAVY, radial=(0.75, 0.35, 0.7, NAVY_LIFT, 0.8))

    def d(dr, w, h):
        for i in range(34):
            t = i / 33
            pts = []
            for x in range(0, w + 40, 24):
                u = x / w
                y = (0.18 + 0.7 * t) * h \
                    + math.sin(u * 5.2 + t * 3.1) * h * 0.05 \
                    + math.sin(u * 11.0 + t * 7.0) * h * 0.012 \
                    + math.cos(u * 2.1 - t * 1.7) * h * 0.08
                pts.append((x, y))
            fade = math.sin(math.pi * t)
            color = GOLD if i % 3 == 0 else STEEL
            alpha = (230 if i % 3 == 0 else 70) * (0.35 + 0.65 * fade)
            dr.line(pts, fill=rgba(color, alpha), width=(6 if i % 3 == 0 else 3) * SS // 2, joint="curve")
    return grain(overlay(base, d, blur=6))


def circuito():
    """Circuit traces with nodes: the cybersecurity side of NANDI."""
    base = gradient(NAVY, NAVY_DEEP, radial=(0.2, 0.8, 0.8, NAVY_LIFT, 0.7))
    rng = random.Random(7)

    def d(dr, w, h):
        g = 60 * SS
        for _ in range(170):
            x = rng.randrange(0, w // g) * g
            y = rng.randrange(0, h // g) * g
            # denser towards the right, empty-ish on the left for icons
            if x < w * 0.35 and rng.random() < 0.75:
                continue
            gold = rng.random() < 0.22
            color, alpha, width = (GOLD, 200, 4 * SS) if gold else (STEEL, 60, 2 * SS)
            pts = [(x, y)]
            for _ in range(rng.randint(2, 5)):
                dx, dy = rng.choice([(1, 0), (0, 1), (1, 1), (1, -1), (0, -1)])
                n = rng.randint(1, 5) * g
                x, y = x + dx * n, y + dy * n
                pts.append((x, y))
            dr.line(pts, fill=rgba(color, alpha), width=width, joint="curve")
            r = (9 if gold else 6) * SS
            for px, py in (pts[0], pts[-1]):
                dr.ellipse((px - r, py - r, px + r, py + r), outline=rgba(color, alpha + 30), width=width)
    return grain(overlay(base, d, blur=8))


def amanecer():
    """A warm gold horizon rising behind a navy night, with a perspective grid."""
    top, bottom = NAVY_DEEP, (0x2A, 0x2A, 0x33)
    base = gradient(top, bottom, radial=(0.5, 0.78, 0.65, (0xB0, 0x7A, 0x30), 0.85))

    def d(dr, w, h):
        hy = h * 0.70
        # sun
        r = h * 0.17
        dr.ellipse((w / 2 - r, hy - r, w / 2 + r, hy + r), fill=rgba(GOLD_SOFT, 235))
        # horizon bands cut through the sun
        for i in range(6):
            y = hy - r * 0.55 + i * r * 0.17
            dr.rectangle((w / 2 - r - 4, y, w / 2 + r + 4, y + r * (0.02 + 0.012 * i)),
                         fill=rgba((0x6B, 0x4A, 0x2A), 255))
        # ground
        dr.rectangle((0, hy, w, h), fill=rgba(NAVY_DEEP, 255))
        for i in range(1, 18):
            t = (i / 18) ** 2.2
            y = hy + (h - hy) * t
            dr.line((0, y, w, y), fill=rgba(GOLD, 40 + 120 * t), width=2 * SS)
        for i in range(-24, 25):
            x0 = w / 2 + i * w * 0.012
            x1 = w / 2 + i * w * 0.11
            dr.line((x0, hy, x1, h), fill=rgba(GOLD, 70), width=2 * SS)
    return grain(overlay(base, d, blur=10), 2.5)


def hexagonos():
    """A honeycomb mesh fading in from the corner, a few cells lit in gold."""
    base = gradient(NAVY_DEEP, NAVY, radial=(0.85, 0.15, 0.9, NAVY_LIFT, 0.9))
    rng = random.Random(11)

    def d(dr, w, h):
        s = 74 * SS
        hw = math.sqrt(3) * s
        for row in range(-1, int(h / (1.5 * s)) + 2):
            for col in range(-1, int(w / hw) + 2):
                cx = col * hw + (hw / 2 if row % 2 else 0)
                cy = row * 1.5 * s
                fx, fy = cx / w, cy / h
                k = max(0.0, min(1.0, (fx * 0.9 + (1 - fy) * 0.6) - 0.35))
                if k <= 0:
                    continue
                pts = [(cx + s * math.cos(math.radians(60 * a + 30)),
                        cy + s * math.sin(math.radians(60 * a + 30))) for a in range(7)]
                lit = rng.random() < 0.045 * k
                if lit:
                    dr.polygon(pts[:-1], fill=rgba(GOLD, 70 * k))
                dr.line(pts, fill=rgba(GOLD if lit else STEEL, (230 if lit else 95) * k),
                        width=(4 if lit else 2) * SS)
    return grain(overlay(base, d, blur=7))


def constelacion():
    """Stars joined by thin gold lines: a network seen as a night sky."""
    base = gradient((0x0B, 0x13, 0x1C), NAVY, radial=(0.3, 0.25, 0.8, NAVY_LIFT, 0.6))
    rng = random.Random(3)

    def d(dr, w, h):
        for _ in range(900):
            x, y = rng.random() * w, rng.random() * h
            r = rng.choice([1, 1, 1, 2, 2, 3]) * SS
            dr.ellipse((x - r, y - r, x + r, y + r), fill=rgba((0xFF, 0xFF, 0xFF), rng.randint(60, 200)))
        nodes = [(w * (0.52 + rng.random() * 0.42), h * (0.12 + rng.random() * 0.7)) for _ in range(26)]
        for i, (x, y) in enumerate(nodes):
            near = sorted(nodes, key=lambda p: (p[0] - x) ** 2 + (p[1] - y) ** 2)[1:3]
            for nx, ny in near:
                dr.line((x, y, nx, ny), fill=rgba(GOLD, 110), width=2 * SS)
        for x, y in nodes:
            r = rng.choice([5, 6, 8]) * SS
            dr.ellipse((x - r, y - r, x + r, y + r), fill=rgba(GOLD_SOFT, 255))
    return grain(overlay(base, d, blur=12), 2.0)


def claro():
    """For light mode: warm paper with fine navy lines and one gold stroke."""
    base = gradient(CREAM, (0xE8, 0xE1, 0xD4), radial=(0.8, 0.2, 0.8, (0xFF, 0xFD, 0xF8), 0.7))

    def d(dr, w, h):
        for i in range(22):
            t = i / 21
            pts = []
            for x in range(0, w + 40, 24):
                u = x / w
                y = (0.42 + 0.5 * t) * h + math.sin(u * 3.4 + t * 2.0) * h * 0.06 \
                    + math.cos(u * 1.3 - t) * h * 0.07
                pts.append((x, y))
            gold = i == 9
            dr.line(pts, fill=rgba(GOLD if gold else NAVY, 200 if gold else 34),
                    width=(6 if gold else 2) * SS, joint="curve")
    return grain(overlay(base, d), 2.0)


def medianoche():
    """Plain and calm: navy with a soft gold glow in a corner. Best for icons."""
    base = gradient(NAVY, NAVY_DEEP, radial=(0.92, 0.95, 0.9, (0x7A, 0x5A, 0x28), 0.55))
    return grain(base, 2.0)


DESIGNS = [
    ("Ondas", "Ondas doradas", ondas),
    ("Circuito", "Circuito", circuito),
    ("Amanecer", "Amanecer", amanecer),
    ("Hexagonos", "Hexágonos", hexagonos),
    ("Constelacion", "Constelación", constelacion),
    ("Medianoche", "Medianoche", medianoche),
    ("Claro", "Claro", claro),
]


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "packages/nandios-branding/wallpapers")
    out.mkdir(parents=True, exist_ok=True)
    names = []
    for wid, name, fn in DESIGNS:
        img = fn()
        img.save(out / f"{wid}.jpg", quality=90, optimize=True, progressive=True)
        img.resize((480, 270), Image.LANCZOS).save(out / f"{wid}-thumb.jpg", quality=85)
        names.append(f"{wid}|{name}")
        print("wrote", out / f"{wid}.jpg")
    (out / "names.txt").write_text("\n".join(names) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
