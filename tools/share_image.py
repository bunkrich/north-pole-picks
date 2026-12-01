"""Make the site's link-preview card (site/share.svg + site/share.png, 1200x630).

The card shows the live top 5, so re-run it after a big data change:

    python3 tools/share_image.py

Needs `rsvg-convert` (librsvg) for the PNG. Netlify never runs this; both files are committed.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
W, H = 1200, 630
FONT = "'DM Sans', 'Fira Sans', 'DejaVu Sans', sans-serif"


def top(n: int = 5) -> list[dict]:
    """The same top-of-list the homepage shows: featured, not Secretly Christmas, by Picks Score."""
    movies = json.loads((ROOT / "data" / "movies.json").read_text())
    main = [m for m in movies if m.get("featured", True) and not m.get("secretly")
            and (m.get("score") or {}).get("picks") is not None]
    main.sort(key=lambda m: (m["score"]["picks"], m["popularity"]), reverse=True)
    return main[:n]


def snow() -> str:
    """A fixed, hand-placed scatter of flakes so the card is identical on every run."""
    pts = [(60, 520, 3), (140, 590, 2), (230, 470, 2), (520, 600, 3), (610, 520, 2), (90, 380, 2),
           (300, 560, 2), (410, 500, 2), (1130, 60, 3), (1050, 30, 2), (980, 90, 2), (700, 40, 2),
           (560, 70, 3), (430, 30, 2), (1160, 590, 2), (1110, 540, 3), (660, 590, 2), (30, 60, 2)]
    return "".join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#fff" opacity=".35"/>' for x, y, r in pts)


def board(movies: list[dict]) -> str:
    x, y, w, row = 700, 120, 440, 74
    h = 64 + row * len(movies)
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="28" fill="#fff" opacity=".96"/>',
           f'<text x="{x + 32}" y="{y + 46}" font-family="{FONT}" font-size="20" font-weight="700" '
           f'fill="#5d6672" letter-spacing="2">TOP PICKS RIGHT NOW</text>']
    for i, m in enumerate(movies):
        ry = y + 64 + i * row
        s = m["score"]["picks"]
        color = "#14845a" if s >= 75 else "#a86b00" if s >= 60 else "#c2334a"
        title = m["title"] if len(m["title"]) <= 22 else m["title"][:21].rstrip() + "…"
        if i:
            out.append(f'<line x1="{x + 32}" y1="{ry}" x2="{x + w - 32}" y2="{ry}" stroke="#e3e6ea" stroke-width="2"/>')
        out.append(f'<rect x="{x + 32}" y="{ry + 14}" width="64" height="46" rx="12" fill="{color}"/>'
                   f'<text x="{x + 64}" y="{ry + 46}" text-anchor="middle" font-family="{FONT}" font-size="26" '
                   f'font-weight="800" fill="#fff">{s}</text>'
                   f'<text x="{x + 116}" y="{ry + 38}" font-family="{FONT}" font-size="25" font-weight="700" '
                   f'fill="#14171c">{escape(title)}</text>'
                   f'<text x="{x + 116}" y="{ry + 61}" font-family="{FONT}" font-size="17" fill="#5d6672">{m["year"]}</text>')
    return "".join(out)


def svg(movies: list[dict]) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#e2344b"/><stop offset="1" stop-color="#a8162b"/></linearGradient></defs>
<rect width="{W}" height="{H}" fill="url(#bg)"/>
{snow()}
<g transform="translate(64 64)"><rect width="64" height="64" rx="14" fill="#fff"/>
<path d="M32 10l14 22h-7l10 16H15l10-16h-7z" fill="#d6283f"/><rect x="28" y="48" width="8" height="7" rx="1" fill="#d6283f"/></g>
<text x="148" y="108" font-family="{FONT}" font-size="34" font-weight="700" fill="#fff">North Pole Picks</text>
<text font-family="{FONT}" font-size="78" font-weight="800" fill="#fff" letter-spacing="-2">
<tspan x="64" y="268">Every</tspan><tspan x="64" y="354">Christmas movie,</tspan><tspan x="64" y="440">ranked.</tspan></text>
<text x="64" y="500" font-family="{FONT}" font-size="26" fill="#fff" opacity=".92">One score from critics + audiences.</text>
<text x="64" y="536" font-family="{FONT}" font-size="26" fill="#fff" opacity=".92">Where to stream it tonight.</text>
<text x="64" y="590" font-family="{FONT}" font-size="22" font-weight="700" fill="#fff" opacity=".8">northpolepicks.com</text>
{board(movies)}
</svg>
"""


def main() -> None:
    (SITE / "share.svg").write_text(svg(top()))
    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-w", str(W), "-h", str(H), "-o", str(SITE / "share.png"),
                        str(SITE / "share.svg")], check=True)
        print("wrote site/share.svg + site/share.png")
    else:
        print("wrote site/share.svg (install librsvg for the PNG)")


if __name__ == "__main__":
    main()
