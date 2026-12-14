#!/usr/bin/env python3
"""Regenerate the site icons from the refined mark (logo.py): the small cut on an Ink rounded tile, as in
mockups_v4/Logo2 (the mark fills 96/108 of the tile; corner radius 12/108).

Writes static/img/logo.svg (the regular mark in Ink), favicon.svg, favicon-32.png, apple-touch-icon.png (180), icon-192.png, icon-512.png, favicon.ico
(16, 32, 48) and static/site.webmanifest. Run from the repository root: python tools/make_icons.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import logo  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

IMG = ROOT / "static" / "img"
MARK_FRAC, RADIUS_FRAC = 96 / 108, 12 / 108


def svg() -> str:
    inset = (1 - MARK_FRAC) / 2 * 64 / MARK_FRAC        # tile in mark units: 64 / MARK_FRAC wide
    tile = 64 / MARK_FRAC
    rects = "".join(f'<rect x="{x + inset:.3f}" y="{y + inset:.3f}" width="{w}" height="{h}" '
                    f'fill="{logo.SIGNAL if part == "rise" else "#FFFFFF"}"/>' for part, x, y, w, h in logo.MARK_SMALL)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {tile:.3f} {tile:.3f}">'
            f'<rect width="{tile:.3f}" height="{tile:.3f}" rx="{tile * RADIUS_FRAC:.3f}" fill="{logo.INK}"/>'
            f'{rects}</svg>\n')


def png(size: int) -> Image.Image:
    s = 8                                                   # draw at 8x, then downsample for clean edges
    big = size * s
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, big - 1, big - 1], radius=round(big * RADIUS_FRAC), fill=logo.INK)
    unit = big * MARK_FRAC / 64
    off = big * (1 - MARK_FRAC) / 2
    for part, x, y, w, h in logo.MARK_SMALL:
        d.rectangle([off + x * unit, off + y * unit, off + (x + w) * unit - 1, off + (y + h) * unit - 1],
                    fill=logo.SIGNAL if part == "rise" else "#FFFFFF")
    return img.resize((size, size), Image.LANCZOS)


def main():
    (IMG / "favicon.svg").write_text(svg(), encoding="utf-8")
    mark = logo.mark_svg(logo.INK, 64).replace('<svg class="mark" width="64" height="64" viewBox="0 0 64 64" '
                                               'aria-hidden="true" focusable="false">',
                                               '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" '
                                               'aria-label="Threshold Data Sciences mark">')
    (IMG / "logo.svg").write_text(mark + "\n", encoding="utf-8")   # the JSON-LD Organization logo
    png(32).save(IMG / "favicon-32.png", optimize=True)
    png(180).convert("RGB").save(IMG / "apple-touch-icon.png", optimize=True)   # iOS: no transparency
    png(192).save(IMG / "icon-192.png", optimize=True)
    png(512).save(IMG / "icon-512.png", optimize=True)
    png(48).save(IMG / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    (ROOT / "static" / "site.webmanifest").write_text(json.dumps({
        "name": "Threshold Data Sciences", "short_name": "Threshold",
        "icons": [{"src": "/static/img/icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/static/img/icon-512.png", "sizes": "512x512", "type": "image/png"}],
        "theme_color": logo.INK, "background_color": "#F5F3EE", "display": "browser"}, indent=2) + "\n",
        encoding="utf-8")
    print("wrote favicon.svg, favicon-32.png, apple-touch-icon.png, icon-192.png, icon-512.png, favicon.ico, "
          "site.webmanifest")


if __name__ == "__main__":
    main()
