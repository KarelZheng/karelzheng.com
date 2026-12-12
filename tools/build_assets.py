#!/usr/bin/env python3
"""Rebuild the generated assets of karelzheng.com from the sources in tools/src.

    python3 tools/build_assets.py          (needs: pip install pillow fonttools brotli)

Outputs, all committed to the repo:
  fonts/schibsted-grotesk-latin.woff2, -latin-ext.woff2   subset variable font, weights 400 to 600
  img/karel-zheng-{112,224,336}.jpg the round photo at 1x, 2x and 3x
  img/karel-zheng.jpg               full-size photo for structured data and the sitemap
  favicon.ico / favicon.svg / favicon-96.png / apple-touch-icon.png / icon-192.png / icon-512.png
It also prints the fallback-font metrics used in the pages' @font-face rule.
"""
import io
import os
import shutil
import sys

from fontTools import subset
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "tools", "src")
FONT_SRC = os.path.join(SRC, "SchibstedGrotesk[wght].ttf")
PHOTO_SRC = os.path.join(SRC, "karel-zheng-source.jpg")
PHOTO_NAME = "karel-zheng"  # photos are cached for a year: give a new photo a new name, then update the <img> in index.html
GREEN, PAPER = "#1f6b45", "#f7f8f6"
ICON_TEXT, ICON_WEIGHT = "KZ", 700


def out(*parts):
    path = os.path.join(ROOT, *parts)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


# Same unicode-range split Google Fonts uses: pages only download the Latin Extended file if they need it.
RANGES = {
    "latin": "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,"
             "U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD",
    "latin-ext": "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,"
                 "U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF",
}


def parse_range(spec):
    cps = set()
    for part in spec.split(","):
        lo, _, hi = part.strip()[2:].partition("-")
        cps |= set(range(int(lo, 16), int(hi or lo, 16) + 1))
    return cps


def build_font():
    for name, spec in RANGES.items():
        font = TTFont(FONT_SRC)
        opts = subset.Options()
        opts.layout_features = ["kern", "liga", "calt", "ccmp", "locl", "mark", "mkmk"]
        opts.name_IDs = [0, 1, 2, 3, 4, 6, 13, 14]  # keep the copyright and licence notices in the files (SIL OFL)
        opts.notdef_outline = True
        opts.hinting = False
        sub = subset.Subsetter(opts)
        sub.populate(unicodes=parse_range(spec))
        sub.subset(font)
        # round-trip through bytes so the subset tables are fully rebuilt, then drop the weights the site never uses
        buf = io.BytesIO()
        font.save(buf)
        font = instancer.instantiateVariableFont(TTFont(io.BytesIO(buf.getvalue())), {"wght": (400, 600)})
        path = out("fonts", f"schibsted-grotesk-{name}.woff2")
        font.flavor = "woff2"
        font.save(path)
        print(f"font   {os.path.getsize(path) / 1000:.1f} KB  {len(font.getGlyphOrder())} glyphs  -> fonts/schibsted-grotesk-{name}.woff2")
    shutil.copyfile(os.path.join(SRC, "OFL.txt"), out("fonts", "OFL.txt"))  # the licence travels with the fonts
    print("unicode-range latin:     " + RANGES["latin"])
    print("unicode-range latin-ext: " + RANGES["latin-ext"])


def fallback_metrics():
    """Metric overrides so the fallback (Arial) occupies the same space as the web font: no layout shift."""
    freq = {" ": 18.3, "e": 10.3, "t": 7.5, "a": 6.5, "o": 6.2, "n": 5.7, "i": 5.7, "s": 5.3, "r": 5.0, "h": 5.0,
            "l": 3.3, "d": 3.3, "u": 2.3, "c": 2.2, "m": 2.0, "f": 2.0, "w": 1.7, "g": 1.6, "p": 1.5, "y": 1.4,
            "b": 1.3, "v": 0.8, "k": 0.6}

    def avg(font):
        cmap, hmtx, upm = font.getBestCmap(), font["hmtx"], font["head"].unitsPerEm
        return sum(hmtx[cmap[ord(c)]][0] * w for c, w in freq.items()) / sum(freq.values()) / upm

    web = TTFont(FONT_SRC)
    arial = None
    for cand in ("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "/Library/Fonts/Arial.ttf",
                 "/System/Library/Fonts/Supplemental/Arial.ttf", "C:/Windows/Fonts/arial.ttf"):
        if os.path.exists(cand):
            arial = TTFont(cand)
            break
    if not arial:
        print("fallback metrics skipped: no Arial or Liberation Sans found")
        return
    adjust = avg(web) / avg(arial)
    upm, hhea = web["head"].unitsPerEm, web["hhea"]
    print(f"fallback @font-face: size-adjust:{adjust * 100:.2f}%; ascent-override:{hhea.ascent / upm / adjust * 100:.2f}%; "
          f"descent-override:{-hhea.descent / upm / adjust * 100:.2f}%; line-gap-override:{hhea.lineGap / upm / adjust * 100:.2f}%")


def build_photos():
    src = Image.open(PHOTO_SRC).convert("RGB")
    for px in (112, 224, 336):
        path = out("img", f"{PHOTO_NAME}-{px}.jpg")
        src.resize((px, px), Image.LANCZOS).save(path, "JPEG", quality=82, optimize=True, progressive=True)
        print(f"photo  {os.path.getsize(path) / 1000:.1f} KB  -> img/{PHOTO_NAME}-{px}.jpg")
    path = out("img", f"{PHOTO_NAME}.jpg")
    shutil.copyfile(PHOTO_SRC, path)  # full-size original, untouched
    print(f"photo  {os.path.getsize(path) / 1000:.1f} KB  {src.size[0]}px -> img/{PHOTO_NAME}.jpg")


def icon_geometry(size=512, text_width=0.60):
    """Return (svg path data, font, draw origin) for the monogram centred on a size x size canvas."""
    static = instancer.instantiateVariableFont(TTFont(FONT_SRC), {"wght": ICON_WEIGHT})
    glyphs, cmap, upm = static.getGlyphSet(), static.getBestCmap(), static["head"].unitsPerEm
    names = [cmap[ord(c)] for c in ICON_TEXT]
    tracking = -0.02 * upm
    # bounds of the laid-out text in font units
    bp, x = BoundsPen(glyphs), 0
    for n in names:
        glyphs[n].draw(TransformPen(bp, (1, 0, 0, 1, x, 0)))
        x += glyphs[n].width + tracking
    xmin, ymin, xmax, ymax = bp.bounds
    scale = size * text_width / (xmax - xmin)
    ox = (size - (xmax - xmin) * scale) / 2 - xmin * scale
    oy = (size + (ymax - ymin) * scale) / 2 + ymin * scale  # baseline y, canvas coordinates (y down)
    pen, x = SVGPathPen(glyphs, lambda v: f"{v:.1f}".rstrip("0").rstrip(".")), 0
    for n in names:
        glyphs[n].draw(TransformPen(pen, (scale, 0, 0, -scale, ox + x * scale, oy)))
        x += glyphs[n].width + tracking
    return pen.getCommands(), static, (scale, ox, oy, names, tracking, upm)


def draw_icon(size, rounded, static_font_bytes, geo, ss=4):
    scale, ox, oy, names, tracking, upm = geo
    k = size / 512 * ss
    canvas = Image.new("RGBA", (size * ss, size * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    if rounded:
        d.rounded_rectangle((0, 0, size * ss - 1, size * ss - 1), radius=int(112 * k), fill=GREEN)
    else:
        d.rectangle((0, 0, size * ss, size * ss), fill=GREEN)
    font = ImageFont.truetype(io.BytesIO(static_font_bytes), int(round(upm * scale * k)))
    # Pillow draws from the top of the em box (ascender); place each glyph at its pen position
    ascent = font.getmetrics()[0]
    x = ox * k
    tt = TTFont(io.BytesIO(static_font_bytes))
    widths = tt["hmtx"]
    for ch, n in zip(ICON_TEXT, names):
        d.text((x, oy * k - ascent), ch, font=font, fill=PAPER)
        x += (widths[n][0] + tracking) * scale * k
    return canvas.resize((size, size), Image.LANCZOS)


def build_icons():
    path_d, static, geo = icon_geometry(text_width=0.70)      # browser tabs and search results
    _, _, geo_app = icon_geometry(text_width=0.58)            # home-screen icons keep a safe zone
    buf = io.BytesIO()
    static.save(buf)
    font_bytes = buf.getvalue()
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">'
           f'<rect width="512" height="512" rx="112" fill="{GREEN}"/><path fill="{PAPER}" d="{path_d}"/></svg>\n')
    open(out("favicon.svg"), "w").write(svg)
    print(f"icon   {len(svg) / 1000:.1f} KB  -> favicon.svg")
    for px, name in ((96, "favicon-96.png"),):
        draw_icon(px, True, font_bytes, geo).save(out(name), optimize=True)
    for px, name in ((180, "apple-touch-icon.png"), (192, "icon-192.png"), (512, "icon-512.png")):
        draw_icon(px, False, font_bytes, geo_app).convert("RGB").save(out(name), optimize=True)
    ico = [draw_icon(px, True, font_bytes, geo, ss=8) for px in (48, 32, 16)]
    ico[0].save(out("favicon.ico"), format="ICO", sizes=[(48, 48), (32, 32), (16, 16)], append_images=ico[1:])
    for name in ("favicon.ico", "favicon-96.png", "apple-touch-icon.png", "icon-192.png", "icon-512.png"):
        print(f"icon   {os.path.getsize(out(name)) / 1000:.1f} KB  -> {name}")


if __name__ == "__main__":
    what = sys.argv[1:] or ["font", "photos", "icons", "metrics"]
    if "font" in what:
        build_font()
    if "photos" in what:
        build_photos()
    if "icons" in what:
        build_icons()
    if "metrics" in what:
        fallback_metrics()
