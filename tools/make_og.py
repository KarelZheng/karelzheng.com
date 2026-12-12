#!/usr/bin/env python3
"""Redraw og-image.png, the 1200x630 card shown when the site is shared on LinkedIn, X, Slack or iMessage.

    python3 tools/make_og.py          (needs: pip install pillow)

Edit the text below, run the script, commit. Platforms cache the old card for a while.
"""
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.path.join(ROOT, "tools", "src", "SchibstedGrotesk[wght].ttf")
PHOTO = os.path.join(ROOT, "tools", "src", "karel-zheng-source.jpg")

NAME = "Karel Zheng"
ROLE = "General Partner at KAYA"
LINES = ["High-conviction tickets into irrationally", "motivated founders. $1M to $4M first ticket."]
SITE = "karelzheng.com"
CITIES = "Prague  ·  Warsaw  ·  San Francisco  ·  Budapest"

S = 2  # draw at 2x, scale down for clean edges
W, H = 1200 * S, 630 * S
BG, INK, MUTED, ACCENT, LINE = (247, 248, 246), (29, 33, 30), (108, 116, 110), (31, 107, 69), (223, 227, 223)


def font(size, weight):
    f = ImageFont.truetype(FONT, size * S)
    f.set_variation_by_axes([weight])
    return f


im = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(im)
D = 260 * S
px, py = 96 * S, (H - D) // 2 - 20 * S
photo = Image.open(PHOTO).convert("RGB").resize((D, D), Image.LANCZOS)
mask = Image.new("L", (D, D), 0)
ImageDraw.Draw(mask).ellipse((0, 0, D - 1, D - 1), fill=255)
im.paste(photo, (px, py), mask)
x, y = px + D + 72 * S, py + 6 * S
d.text((x, y), NAME, font=font(84, 600), fill=INK)
y += 112 * S
d.text((x, y), ROLE, font=font(36, 500), fill=ACCENT)
y += 64 * S
for line in LINES:
    d.text((x, y), line, font=font(30, 400), fill=MUTED)
    y += 44 * S
fy = H - 84 * S
d.line((96 * S, fy - 28 * S, W - 96 * S, fy - 28 * S), fill=LINE, width=S)
d.text((96 * S, fy), SITE, font=font(24, 500), fill=INK)
f = font(24, 400)
d.text((W - 96 * S - d.textlength(CITIES, font=f), fy), CITIES, font=f, fill=MUTED)
im.resize((1200, 630), Image.LANCZOS).save(os.path.join(ROOT, "og-image.png"))
print("wrote og-image.png")
