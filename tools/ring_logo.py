"""Bakes the circular MOG OFF ring logo to assets/ring/logo.png.

Font: Russo One (SIL OFL, assets/ring/fonts), sheared into an italic sports
display face. Run with any Python that has Pillow:
    python3 tools/ring_logo.py
"""
import math
import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.path.join(ROOT, 'assets', 'ring', 'fonts', 'RussoOne-Regular.ttf')
OUT = os.path.join(ROOT, 'assets', 'ring', 'logo.png')

S = 1024                       # texture size, covers the whole canvas
APRON_HALF = 3.0                # config.APRON_HALF: the canvas is 2x this wide
CANVAS = (33, 77, 217)         # config.COL_CANVAS
NAVY = (14, 18, 60)
RED = (214, 32, 38)
GOLD = (255, 200, 30)
WHITE = (255, 255, 255)
BLACK = (8, 8, 16)
SHEAR = 0.22                   # italic slant


def font(px):
    return ImageFont.truetype(FONT, px)


def word(text, px, fill, stroke, stroke_w, shadow=0):
    """One sheared word on a transparent layer, tightly cropped."""
    f = font(px)
    pad = stroke_w + shadow + 8
    l, t, r, b = f.getbbox(text, stroke_width=stroke_w)
    w, h = r - l + 2 * pad, b - t + 2 * pad
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if shadow:
        d.text((pad - l + shadow, pad - t + shadow), text, font=f, fill=BLACK,
               stroke_width=stroke_w, stroke_fill=BLACK)
    d.text((pad - l, pad - t), text, font=f, fill=fill,
           stroke_width=stroke_w, stroke_fill=stroke)
    extra = int(h * SHEAR)
    im = im.transform((w + extra, h), Image.AFFINE, (1, SHEAR, -extra, 0, 1, 0),
                      resample=Image.BICUBIC)
    return im.crop(im.getbbox())


def paste_center(base, im, cx, cy):
    base.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))


def arc_text(base, text, radius, px, centre_deg, top=True, fill=WHITE):
    f = font(px)
    widths = [f.getlength(c) + px * 0.08 for c in text]
    total = sum(widths)
    ang = math.radians(centre_deg) - (total / radius) / 2 * (1 if top else -1)
    for c, w in zip(text, widths):
        step = (w / radius) * (1 if top else -1)
        a = ang + step / 2
        x = S / 2 + radius * math.sin(a)
        y = S / 2 - radius * math.cos(a)
        g = Image.new('RGBA', (px * 2, px * 2), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((px, px), c, font=f, fill=fill, anchor='mm',
                               stroke_width=2, stroke_fill=BLACK)
        rot = -math.degrees(a) if top else 180 - math.degrees(a)
        g = g.rotate(rot, resample=Image.BICUBIC)
        paste_center(base, g, x, y)
        ang += step


def star(d, cx, cy, r, fill):
    pts = []
    for i in range(10):
        a = math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.42
        pts.append((cx + rr * math.cos(a), cy - rr * math.sin(a)))
    d.polygon(pts, fill=fill, outline=BLACK)


def main():
    """Square badge with MOG OFF printed four times, one upright for each cube
    face, in the strip of mat each side sees below its bottom rope.
    Image bottom faces side 1 (+Z), right side 2 (+X), top side 3, left side 4."""
    pm = S / (2.0 * APRON_HALF)               # pixels per metre on the mat
    c = S / 2
    im = Image.new('RGBA', (S, S), CANVAS + (255,))
    d = ImageDraw.Draw(im)
    for half, col in ((2.9, BLACK), (2.84, GOLD), (2.76, BLACK), (2.70, NAVY)):
        h = half * pm
        d.rounded_rectangle((c - h, c - h, c + h, c + h), radius=0.5 * pm, fill=col)
    for r, col in ((1.5, GOLD), (1.42, BLACK), (1.34, RED), (1.0, BLACK), (0.94, GOLD), (0.88, NAVY)):
        r *= pm
        d.ellipse((c - r, c - r, c + r, c + r), fill=col)
    star(d, c, c, 0.72 * pm, GOLD)
    for sx in (-1, 1):
        for sy in (-1, 1):
            star(d, c + sx * 2.22 * pm, c + sy * 2.22 * pm, 0.26 * pm, GOLD)
    # band 1.65..2.65 m from the centre; stretched in depth for the low view
    inner, outer = 1.65 * pm, 2.65 * pm
    w = word('MOG OFF', 150, RED, WHITE, 10, shadow=12)
    hgt = int(outer - inner)
    wid = min(int(2 * inner) - 8, int(w.width * hgt / (w.height * 1.45)))
    w = w.resize((wid, hgt), Image.LANCZOS)
    layer = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    paste_center(layer, w, c, c + (inner + outer) / 2)
    for rot in (0, 90, 180, 270):
        im.alpha_composite(layer.rotate(rot, resample=Image.BICUBIC))
    im.convert('RGB').save(OUT)
    print('wrote', OUT, wid, hgt)


if __name__ == '__main__':
    main()
