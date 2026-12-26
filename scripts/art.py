#!/usr/bin/env python3
"""Draw the pictures of this project with tools every Mac has: assets/hero.png and assets/social-preview.png.

    python3 scripts/art.py

The hero shows what the program printed for the demo home while this script ran. No picture holds anything of a real home.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from html import escape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
NIGHT, WALL, LINE, LAMP, RED, GREEN, PAPER, SOFT = "#20242B", "#2C323B", "#59626F", "#FFD27A", "#FF7363", "#5BD19A", "#F6F1E7", "#A9B0BA"
FONT, MONO = "'Avenir Next', 'Helvetica Neue', sans-serif", "Menlo, monospace"
TONES = {"38;5;203": RED, "38;5;78": GREEN, "38;5;221": LAMP, "2": "#8C95A1", "1": "#FFFFFF"}


def text(x, y, s, px, fill=PAPER, weight=600, anchor="start", family=FONT, spacing=0):
    return f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{px}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" letter-spacing="{spacing}">{escape(s)}</text>'


def terminal(lines, w, h, size, title):
    """Terminal lines with colour codes. Every piece gets its own place, so the columns stay straight."""
    cell, row, top = size * .602, size * 1.36, 44 + size * 1.7
    out = f'<rect width="{w}" height="{h}" fill="{NIGHT}"/><rect width="{w}" height="44" fill="{WALL}"/>'
    out += "".join(f'<circle cx="{26+24*i}" cy="22" r="6.5" fill="{LINE}"/>' for i in range(3)) + text(w - 20, 28, title, 16, SOFT, 600, "end")
    for i, line in enumerate(lines):
        col, tone = 0, PAPER
        for part in re.split(r"(\033\[[0-9;]*m)", line):
            code = re.fullmatch(r"\033\[([0-9;]*)m", part)
            if code:
                tone = TONES.get(code.group(1), PAPER)
            elif part:
                out += (f'<text xml:space="preserve" x="{22+col*cell:.1f}" y="{top+row*i:.1f}" font-family="{MONO}" font-size="{size}" font-weight="{700 if tone == "#FFFFFF" else 400}" '
                        f'fill="{tone}" textLength="{len(part)*cell:.1f}" lengthAdjust="spacingAndGlyphs">{escape(part)}</text>')
                col += len(part)
    return out


def clean_png(path):
    """Keep only the picture itself, so no hidden text travels with it."""
    with open(path, "rb") as f:
        data = f.read()
    out, i = [data[:8]], 8
    while i + 12 <= len(data):
        n = int.from_bytes(data[i:i + 4], "big")
        if data[i + 4:i + 8] in (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND", b"sRGB"):
            out.append(data[i:i + 12 + n])
        i += 12 + n
    with open(path, "wb") as f:
        f.write(b"".join(out))


def draw(pictures, w, h, folder):
    """SVG bodies to PNG files with Quick Look, which draws squares, so the square is cut afterwards."""
    side, names = max(w, h), []
    for i, body in enumerate(pictures):
        name = os.path.join(folder, "p%04d.svg" % i)
        with open(name, "w", encoding="utf-8") as f:
            f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{side}" height="{side}" viewBox="0 0 {side} {side}"><rect width="{side}" height="{side}" fill="{NIGHT}"/>'
                    f'<g transform="translate({(side-w)//2} {(side-h)//2})">{body}</g></svg>')
        names.append(name)
    for i in range(0, len(names), 20):
        subprocess.run(["/usr/bin/qlmanage", "-t", "-s", str(side), "-o", folder] + names[i:i + 20], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, timeout=180)
    return [n + ".png" for n in names]


def save(body, w, h, name):
    tmp = tempfile.mkdtemp(prefix="burglar-art-")
    try:
        png = draw([body], w, h, tmp)[0]
        subprocess.run(["/usr/bin/sips", "--cropToHeightWidth", str(h), str(w), png], stdout=subprocess.DEVNULL, check=True)
        clean_png(png)
        path = os.path.join(ASSETS, name)
        shutil.move(png, path)
        print(name, os.path.getsize(path))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def lock(x, y, color):
    return f'<path d="M{x-11} {y} v-9 a11 11 0 0 1 22 0 v9" fill="none" stroke="{color}" stroke-width="5"/><rect x="{x-18}" y="{y}" width="36" height="27" rx="5" fill="{color}"/>'


def burglar(x, y, k):
    """Cap, mask and two eyes, looking over a window sill."""
    return (f'<g transform="translate({x} {y}) scale({k})"><circle cx="0" cy="0" r="34" fill="#E9B98F"/><path d="M-37 -8 a37 37 0 0 1 74 0 z" fill="#11141A"/><rect x="-41" y="-12" width="82" height="9" rx="4" fill="#11141A"/>'
            f'<rect x="-34" y="-3" width="68" height="18" fill="#11141A"/><circle cx="-13" cy="6" r="6" fill="{PAPER}"/><circle cx="13" cy="6" r="6" fill="{PAPER}"/><circle cx="-11" cy="6" r="3" fill="#11141A"/><circle cx="15" cy="6" r="3" fill="#11141A"/></g>')


def social():
    w, h = 1280, 640
    out = f'<rect width="{w}" height="{h}" fill="{NIGHT}"/><circle cx="1180" cy="92" r="44" fill="{LAMP}"/><circle cx="1163" cy="80" r="40" fill="{NIGHT}"/>'
    out += text(70, 112, "ten-second-burglar", 33, LAMP, 700, family=MONO)
    for i, t in enumerate(("What could one", "bad package take", "from your laptop?")):
        out += text(70, 222 + 74 * i, t, 66, PAPER, 800, spacing=-2)
    out += text(70, 462, "It counts what lies open. It takes nothing.", 29, SOFT, 600)
    out += text(70, 502, "No network, no writes: macOS blocks both.", 29, SOFT, 600)
    out += text(70, 570, "One Python file. Read it before you run it.", 25, LAMP, 600)
    x, y, cw, ch = 742, 262, 112, 146
    out += f'<path d="M{x-44} {y} L{x+58} {y-120} H{x+4*cw-58+18} L{x+4*cw+62} {y} z" fill="{LINE}"/><rect x="{x+330}" y="{y-164}" width="42" height="90" fill="{LINE}"/>'
    out += f'<rect x="{x-14}" y="{y}" width="{4*cw+46}" height="{2*ch+46}" fill="{WALL}"/><rect y="{y+2*ch+46}" width="{w}" height="{h}" fill="#15181D"/>'
    for i in range(8):
        wx, wy, lit = x + 6 + (i % 4) * (cw + 4), y + 26 + (i // 4) * ch, i in (0, 2, 5)
        out += f'<rect x="{wx}" y="{wy}" width="94" height="108" rx="4" fill="{LAMP if lit else NIGHT}" stroke="{LINE}" stroke-width="4"/>'
        out += "" if lit else lock(wx + 47, wy + 50, GREEN)
        if i == 2:
            out += burglar(wx + 47, wy + 72, 1.05)
        out += f'<rect x="{wx-6}" y="{wy+106}" width="106" height="9" fill="{LINE}"/>'
    return out




def main():
    os.makedirs(ASSETS, exist_ok=True)
    import demo
    screen = demo.record()
    end = next(i for i, line in enumerate(screen[-1][1]) if "things lie open" in line)
    lines = screen[-1][1][1:end + 1]
    save(terminal(lines, 880, 800, 21.6, "demo home, fake keys"), 880, 800, "hero.png")
    save(social(), 1280, 640, "social-preview.png")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    sys.exit(main())
