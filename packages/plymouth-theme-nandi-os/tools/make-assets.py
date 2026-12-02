#!/usr/bin/env python3
"""Generates the layered PNG assets of the nandi-os Plymouth theme.

Layout reference: inicio.jpg (2752x1536). Brand rules: NANDI brand manual
(Deep Navy #152331, Gold Fade #C18E3A -> #9E732E at 135deg, JetBrains Mono,
Muted Steel #A0AEC0, no glow/shadows, no circular spinners).

Inputs (not in the repo, kept with the brand files):
  --isotipo  official isotipo on navy, e.g. the 2400x2400 image inside
             NANDI-Manual-de-Marca.docx (word/media/image5.png)
  --fonts    directory with JetBrainsMono-Regular.ttf (SIL OFL)

usage: make-assets.py --isotipo image5.png --fonts ./fonts --out ..
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

REF_H = 1536          # height of the layout reference (inicio.jpg)
A = 1.5               # assets are drawn at 1.5x the reference: sharp up to 4K

NAVY = (0x15, 0x23, 0x31)
NAVY_LIFTED = (0x1A, 0x2B, 0x3C)
GOLD_A = np.array([0xC1, 0x8E, 0x3A], float)   # Warm Gold
GOLD_B = np.array([0x9E, 0x73, 0x2E], float)   # Deep Gold
WHITE = (255, 255, 255)
STEEL = (0xA0, 0xAE, 0xC0)                      # Muted Steel

# Measured on inicio.jpg (pixels at REF_H): height of each layer.
ISO_H, DIV_W, DIV_H = 367, 5, 132
NANDI_CAP, NANDI_W = 112, 490
OS_CAP, OS_W = 114, 184
BAR_W, BAR_H = 1053, 29


def s(v: float) -> int:
    return max(1, round(v * A))


def gold_fade(w: int, h: int, angle: str = "135") -> np.ndarray:
    """RGB array with the brand Gold Fade gradient."""
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    if angle == "135":                  # top-left -> bottom-right
        t = (xx / max(w - 1, 1) + yy / max(h - 1, 1)) / 2
    else:                               # vertical
        t = yy / max(h - 1, 1)
    return GOLD_A * (1 - t)[..., None] + GOLD_B * t[..., None]


def rgba(rgb: np.ndarray, alpha: np.ndarray) -> Image.Image:
    out = np.dstack([rgb, alpha * 255]).clip(0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def isotipo(src: Path) -> Image.Image:
    im = np.asarray(Image.open(src).convert("RGB")).astype(float)
    bg = np.median(np.concatenate([im[:40, :40], im[-40:, -40:]]).reshape(-1, 3), 0)
    dist = np.sqrt(((im - bg) ** 2).sum(-1))
    gold = np.percentile(dist, 99)
    alpha = np.clip(dist / gold, 0, 1)
    alpha[alpha < 0.08] = 0                       # drop JPEG/texture noise
    ys, xs = np.where(alpha > 0)
    alpha = alpha[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = alpha.shape
    mask = Image.fromarray((alpha * 255).astype(np.uint8), "L")
    th = s(ISO_H)
    tw = round(w * th / h)
    mask = mask.resize((tw, th), Image.LANCZOS)
    return rgba(gold_fade(tw, th), np.asarray(mask) / 255)


def divider() -> Image.Image:
    w, h = s(DIV_W), s(DIV_H)
    alpha = Image.new("L", (w, h), 0)
    ImageDraw.Draw(alpha).rounded_rectangle([0, 0, w - 1, h - 1], radius=w // 2, fill=255)
    return rgba(gold_fade(w, h, "vertical"), np.asarray(alpha) / 255)


def word(text: str, font_file: Path, cap: int, width: int, color) -> Image.Image:
    """Renders text with the cap height and total width measured on inicio.jpg."""
    probe = ImageFont.truetype(str(font_file), 1000)
    cap_ratio = (probe.getbbox("H")[3] - probe.getbbox("H")[1]) / 1000
    font = ImageFont.truetype(str(font_file), round(s(cap) / cap_ratio))
    glyphs = [font.getbbox(c) for c in text]
    advance = font.getlength("H")
    ink = advance * (len(text) - 1) + (glyphs[-1][2] - glyphs[0][0])
    tracking = (s(width) - ink) / max(len(text) - 1, 1)
    top = font.getbbox("H")[1]
    img = Image.new("RGBA", (s(width) + 4, s(cap) + 4), color + (0,))
    d = ImageDraw.Draw(img)
    x = 2 - glyphs[0][0]
    for c in text:
        d.text((x, 2 - top), c, font=font, fill=color + (255,))
        x += advance + tracking
    return img


def bar_track() -> Image.Image:
    w, h, r = s(BAR_W), s(BAR_H), s(BAR_H) // 2
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle(
        [0, 0, w - 1, h - 1], radius=r, fill=NAVY_LIFTED + (255,),
        outline=STEEL + (120,), width=max(2, s(1.5)))
    return img


def bar_fill_parts() -> dict[str, Image.Image]:
    """Left cap, 1px stretchable middle and right cap of the fill."""
    inset = s(4)
    h = s(BAR_H) - 2 * inset
    r = h // 2
    full_w = 2 * r + 1
    alpha = Image.new("L", (full_w, h), 0)
    ImageDraw.Draw(alpha).rounded_rectangle([0, 0, full_w - 1, h - 1], radius=r, fill=255)
    full = rgba(gold_fade(full_w, h, "vertical"), np.asarray(alpha) / 255)
    return {
        "bar-fill-left.png": full.crop((0, 0, r, h)),
        "bar-fill-mid.png": full.crop((r, 0, r + 1, h)),
        "bar-fill-right.png": full.crop((r + 1, 0, full_w, h)),
    }


def password_parts(font_file: Path) -> dict[str, Image.Image]:
    """Encrypted-disk prompt: label, entry box and one bullet (no emoji, no glow)."""
    font = ImageFont.truetype(str(font_file), s(24))
    label_text = "Contraseña del disco"
    bbox = font.getbbox(label_text)
    label = Image.new("RGBA", (bbox[2] + 4, bbox[3] - bbox[1] + 8), STEEL + (0,))
    ImageDraw.Draw(label).text((2, 4 - bbox[1]), label_text, font=font, fill=STEEL + (255,))

    w, h = s(420), s(48)
    entry = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(entry).rounded_rectangle(
        [0, 0, w - 1, h - 1], radius=s(6), fill=NAVY_LIFTED + (255,),
        outline=tuple(int(c) for c in GOLD_A) + (255,), width=max(2, s(1.5)))

    b = s(10)
    bullet = Image.new("RGBA", (b, b), (0, 0, 0, 0))
    ImageDraw.Draw(bullet).rounded_rectangle([0, 0, b - 1, b - 1], radius=s(2), fill=WHITE + (255,))
    return {"password-label.png": label, "password-entry.png": entry, "password-bullet.png": bullet}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--isotipo", type=Path, required=True)
    ap.add_argument("--fonts", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    regular = a.fonts / "JetBrainsMono-Regular.ttf"

    layers = {
        "isotipo.png": isotipo(a.isotipo),
        "divider.png": divider(),
        "nandi.png": word("NANDI", regular, NANDI_CAP, NANDI_W, WHITE),
        "os.png": word("OS", regular, OS_CAP, OS_W, STEEL),
        "bar-track.png": bar_track(),
        **bar_fill_parts(),
        **password_parts(regular),
    }
    a.out.mkdir(parents=True, exist_ok=True)
    for name, img in layers.items():
        img.save(a.out / name, optimize=True)
        print(f"{name:22s} {img.size[0]}x{img.size[1]}")


if __name__ == "__main__":
    main()
