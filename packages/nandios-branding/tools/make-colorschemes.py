#!/usr/bin/env python3
"""Generates NandiDark.colors and NandiLight.colors (KDE color schemes).

NANDI brand: Deep Navy #152331, Navy Lifted #1A2B3C, Navy Medium #1E3347,
Navy Border #2B3B4B, Warm Gold #C18E3A (only accent), White Primary #FFFFFF,
Muted Steel #A0AEC0. No pure black surfaces, no neon. The light scheme avoids
pure white backgrounds. Selection = Warm Gold with Deep Navy text (~5.5:1).

usage: make-colorschemes.py OUTDIR
"""
import sys
from pathlib import Path

GOLD, DEEP_GOLD, GOLD_GLOW = "#C18E3A", "#9E732E", "#D4AF6A"
NEG, NEUTRAL, POS = "#EF4444", "#F59E0B", "#22C55E"


def rgb(h: str) -> str:
    h = h.lstrip("#")
    return ",".join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))


def section(name: str, bg: str, alt: str, fg: str, inactive: str, c: dict) -> list[str]:
    return [
        f"[Colors:{name}]",
        f"BackgroundAlternate={rgb(alt)}",
        f"BackgroundNormal={rgb(bg)}",
        f"DecorationFocus={rgb(GOLD)}",
        f"DecorationHover={rgb(c['hover'])}",
        f"ForegroundActive={rgb(GOLD)}",
        f"ForegroundInactive={rgb(inactive)}",
        f"ForegroundLink={rgb(c['link'])}",
        f"ForegroundNegative={rgb(NEG)}",
        f"ForegroundNeutral={rgb(NEUTRAL)}",
        f"ForegroundNormal={rgb(fg)}",
        f"ForegroundPositive={rgb(POS)}",
        f"ForegroundVisited={rgb(c['visited'])}",
        "",
    ]


def scheme(name: str, title: str, c: dict) -> str:
    out = [
        f"# {title}: NandiOS color scheme (NANDI brand). Warm Gold is the only accent.",
        "[ColorEffects:Disabled]", "Color=56,56,56", "ColorAmount=0", "ColorEffect=0",
        "ContrastAmount=0.65", "ContrastEffect=1", "IntensityAmount=0.1", "IntensityEffect=2", "",
        "[ColorEffects:Inactive]", "ChangeSelectionColor=true", "Color=112,111,110",
        "ColorAmount=0.025", "ColorEffect=2", "ContrastAmount=0.1", "ContrastEffect=2",
        "Enable=false", "IntensityAmount=0", "IntensityEffect=0", "",
    ]
    out.extend(section("Button", c["button"], c["alt"], c["fg"], c["inactive"], c))
    # Complementary (lock screen, logout, OSDs): always navy.
    out.extend(section("Complementary", "#152331", "#1A2B3C", "#FFFFFF", "#A0AEC0", c))
    out.extend(section("Header", c["header"], c["alt"], c["fg"], c["inactive"], c))
    out.extend([
        "[Colors:Header][Inactive]",
        f"BackgroundAlternate={rgb(c['alt'])}",
        f"BackgroundNormal={rgb(c['window'])}",
        f"ForegroundInactive={rgb(c['inactive'])}",
        f"ForegroundNormal={rgb(c['fg'])}",
        "",
        "[Colors:Selection]",
        f"BackgroundAlternate={rgb(DEEP_GOLD)}",
        f"BackgroundNormal={rgb(GOLD)}",
        f"DecorationFocus={rgb(GOLD)}",
        f"DecorationHover={rgb(GOLD_GLOW)}",
        f"ForegroundActive={rgb('#152331')}",
        f"ForegroundInactive={rgb('#1E3347')}",
        f"ForegroundLink={rgb('#152331')}",
        f"ForegroundNegative={rgb('#7F1D1D')}",
        f"ForegroundNeutral={rgb('#78350F')}",
        f"ForegroundNormal={rgb('#152331')}",
        f"ForegroundPositive={rgb('#14532D')}",
        f"ForegroundVisited={rgb('#1E3347')}",
        "",
    ])
    out.extend(section("Tooltip", c["tooltip"], c["alt"], c["fg"], c["inactive"], c))
    out.extend(section("View", c["view"], c["view_alt"], c["fg"], c["inactive"], c))
    out.extend(section("Window", c["window"], c["alt"], c["fg"], c["inactive"], c))
    out.extend([
        "[General]", f"ColorScheme={name}", f"Name={title}", "shadeSortColumn=true", "",
        "[KDE]", "contrast=4", "",
        "[WM]",
        f"activeBackground={rgb(c['window'])}",
        f"activeBlend={rgb(c['fg'])}",
        f"activeForeground={rgb(c['fg'])}",
        f"inactiveBackground={rgb(c['window'])}",
        f"inactiveBlend={rgb(c['inactive'])}",
        f"inactiveForeground={rgb(c['inactive'])}",
        "",
    ])
    return "\n".join(out)


DARK = dict(window="#152331", alt="#1E3347", view="#1A2B3C", view_alt="#1E3347",
            button="#1E3347", header="#152331", tooltip="#1E3347",
            fg="#FFFFFF", inactive="#A0AEC0", hover=GOLD_GLOW, link=GOLD_GLOW, visited=GOLD)
LIGHT = dict(window="#EEF1F4", alt="#E4E8ED", view="#F7F8FA", view_alt="#EEF1F4",
             button="#E4E8ED", header="#E4E8ED", tooltip="#F7F8FA",
             fg="#152331", inactive="#64748B", hover=DEEP_GOLD, link=DEEP_GOLD, visited="#7A5A24")

def font(family: str, size: int, weight: int = 400) -> str:
    return f"{family},{size},-1,5,{weight},0,0,0,0,0,0,0,0,0,0,1"


def kdeglobals() -> str:
    """System-wide KDE defaults (/etc/xdg/kdeglobals): the NandiDark colours
    themselves (KDE reads [Colors:*], not just the scheme name), fonts, icons."""
    colors = scheme("NandiDark", "Nandi Oscuro", DARK).splitlines()
    keep, skip = [], False
    for line in colors[1:]:
        if line.startswith("["):
            skip = line in ("[General]", "[WM]")
        if not skip:
            keep.append(line)
    return "\n".join([
        "# NandiOS: system-wide KDE defaults (generated by tools/make-colorschemes.py).",
        "# Users' own settings always win. Dark is the default; nandi-welcome switches.",
        "[KDE]",
        "LookAndFeelPackage=org.nandios.desktop",
        "",
        "[General]",
        "AccentColor=193,142,58",
        "ColorScheme=NandiDark",
        f"font={font('IBM Plex Sans', 10)}",
        f"menuFont={font('IBM Plex Sans', 10)}",
        f"toolBarFont={font('IBM Plex Sans', 9)}",
        f"smallestReadableFont={font('IBM Plex Sans', 8)}",
        f"fixed={font('JetBrains Mono', 10)}",
        "",
        "[Icons]",
        "Theme=Papirus-Nandi-Dark",
        "",
        "[WM]",
        f"activeFont={font('JetBrains Mono', 10, 600)}",
        f"activeBackground={rgb(DARK['window'])}",
        f"activeForeground={rgb(DARK['fg'])}",
        f"inactiveBackground={rgb(DARK['window'])}",
        f"inactiveForeground={rgb(DARK['inactive'])}",
        "",
    ] + keep)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    for name, title, colors in (("NandiDark", "Nandi Oscuro", DARK), ("NandiLight", "Nandi Claro", LIGHT)):
        (out / f"{name}.colors").write_text(scheme(name, title, colors), encoding="utf-8", newline="\n")
        print(f"wrote {name}.colors")
    (out / "kdeglobals").write_text(kdeglobals(), encoding="utf-8", newline="\n")
    print("wrote kdeglobals")
