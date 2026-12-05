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
CANVAS = (33, 77, 217)         # config.COL_CANVAS
NAVY = (14, 18, 60)
RED = (214, 32, 38)
GOLD = (255, 200, 30)
WHITE = (255, 255, 255)
BLACK = (8, 8, 16)
SHEAR = 0.22                   # italic slant
LOGO_SCALE = 0.6               # badge size relative to the canvas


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
    im = Image.new('RGBA', (S, S), CANVAS + (255,))
    d = ImageDraw.Draw(im)
    c = S / 2
    R = S * 0.40
    for r, col in ((R + 14, BLACK), (R, GOLD), (R - 12, BLACK), (R - 18, RED),
                   (R - 92, BLACK), (R - 100, GOLD), (R - 110, NAVY)):
        d.ellipse((c - r, c - r, c + r, c + r), fill=col)
    band = R - 55
    arc_text(im, 'LOOKSMAXXING', band, 50, 0, top=True)
    arc_text(im, 'WORLD CHAMPIONSHIP', band, 42, 180, top=False)
    for a in (90, 270):
        star(d, c + band * math.sin(math.radians(a)), c - band * math.cos(math.radians(a)), 24, GOLD)

    mog = word('MOG', 210, RED, WHITE, 12, shadow=14)
    off = word('OFF', 210, RED, WHITE, 12, shadow=14)
    paste_center(im, mog, c - 6, c - 92)
    paste_center(im, off, c + 6, c + 100)
    # gold rule between the words
    d.polygon([(c - 230, c - 2), (c + 250, c - 2), (c + 240, c + 12), (c - 240, c + 12)],
              fill=GOLD, outline=BLACK)
    out = Image.new('RGB', (S, S), CANVAS)
    n = int(S * LOGO_SCALE)
    badge = im.convert('RGB').resize((n, n), Image.LANCZOS)
    out.paste(badge, ((S - n) // 2, (S - n) // 2))
    out.save(OUT)
    print('wrote', OUT)


if __name__ == '__main__':
    main()
