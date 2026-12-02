#!/usr/bin/env python3
"""Composes a preview frame with the same layout math as nandi-os.script.

usage: preview.py THEME_DIR OUT.png [WIDTH HEIGHT PROGRESS]
"""
import sys
from pathlib import Path

from PIL import Image

REF_H, A = 1536, 1.5
NAVY = (0x15, 0x23, 0x31)
# Top edge of each layer on the 1536 px reference (inicio.jpg).
TOP = {"isotipo": 316, "divider": 733, "nandi": 910, "os": 1069, "bar": 1354}


def main() -> None:
    d = Path(sys.argv[1])
    out = sys.argv[2]
    W, H = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (1920, 1080)
    progress = float(sys.argv[5]) if len(sys.argv) > 5 else 0.62
    k = H / REF_H / A                       # asset px -> screen px
    frame = Image.new("RGBA", (W, H), NAVY + (255,))

    def place(name: str, top_ref: float, width=None) -> tuple[int, int, int, int]:
        img = Image.open(d / name)
        w = round((width if width is not None else img.width) * k)
        h = round(img.height * k)
        img = img.resize((max(w, 1), max(h, 1)), Image.LANCZOS)
        x = (W - w) // 2
        y = round(top_ref * H / REF_H)
        frame.alpha_composite(img, (x, y))
        return x, y, w, h

    place("isotipo.png", TOP["isotipo"])
    place("divider.png", TOP["divider"])
    place("nandi.png", TOP["nandi"])
    place("os.png", TOP["os"])
    bx, by, bw, bh = place("bar-track.png", TOP["bar"])

    left, mid, right = (Image.open(d / f"bar-fill-{p}.png") for p in ("left", "mid", "right"))
    inset = round((Image.open(d / "bar-track.png").height - left.height) / 2 * k)
    fh = round(left.height * k)
    cap = round(left.width * k)
    inner = bw - 2 * inset
    fw = max(2 * cap, round(inner * progress))
    fx, fy = bx + inset, by + inset
    frame.alpha_composite(left.resize((cap, fh), Image.LANCZOS), (fx, fy))
    frame.alpha_composite(mid.resize((max(fw - 2 * cap, 1), fh)), (fx + cap, fy))
    frame.alpha_composite(right.resize((cap, fh), Image.LANCZOS), (fx + fw - cap, fy))
    frame.convert("RGB").save(out)


if __name__ == "__main__":
    main()
