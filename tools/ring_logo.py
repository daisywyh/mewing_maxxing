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
APRON = (204, 15, 26)          # config.COL_APRON
APRON_OUT = os.path.join(os.path.dirname(OUT), 'apron.png')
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
    im.convert('RGB').save(OUT)
    print('wrote', OUT)
    apron()
    posts()


# Corner post face on the glass (config: CANVAS_Y 1.0, ROPE_HEIGHTS, POST_TOP 2.7,
# POST_HALF 0.15): 0.3 m wide, 1.75 m tall from the canvas up.
POST_W, POST_H = 0.3, 1.75
PAD_H = 0.26
ROPE_HEIGHTS = (0.45, 0.9, 1.35)
CORNERS = {'red': (226, 24, 30), 'blue': (30, 60, 235), 'white': (236, 236, 236)}


def _shade(col, k):
    return tuple(max(0, min(255, int(c * k))) for c in col)


def posts():
    """One texture per corner colour: shaded steel post, padded turnbuckle
    covers at the three rope heights, steel cap."""
    W, H = 96, 560
    ppm = H / POST_H
    for name, col in CORNERS.items():
        im = Image.new('RGB', (W, H))
        d = ImageDraw.Draw(im)
        steel = (110, 114, 128)
        for x in range(W):
            u = (x + 0.5) / W
            k = 0.55 + 0.6 * math.sin(math.pi * u) ** 0.7 + (0.18 if 0.28 < u < 0.36 else 0.0)
            d.line((x, 0, x, H), fill=_shade(steel, k))
        cap = int(0.07 * ppm)
        for x in range(W):
            u = (x + 0.5) / W
            d.line((x, 0, x, cap), fill=_shade((200, 204, 214), 0.65 + 0.45 * math.sin(math.pi * u)))
        d.line((0, cap, W, cap), fill=(30, 30, 40), width=3)
        for h in ROPE_HEIGHTS:
            yc = H - h * ppm
            y0, y1 = int(yc - PAD_H * ppm / 2), int(yc + PAD_H * ppm / 2)
            for y in range(y0, y1):
                v = (y - y0 + 0.5) / (y1 - y0)
                for x in range(2, W - 2):
                    u = (x + 0.5) / W
                    k = 0.62 + 0.5 * math.sin(math.pi * u) ** 0.6 * (0.75 + 0.25 * math.sin(math.pi * v))
                    k += 0.25 if (0.24 < u < 0.34 and 0.15 < v < 0.85) else 0.0
                    k *= 0.75 if v < 0.08 or v > 0.92 else 1.0
                    im.putpixel((x, y), _shade(col, k))
            d.rectangle((1, y0, W - 2, y1), outline=_shade(col, 0.3), width=3)
            d.line((6, int(yc), W - 7, int(yc)), fill=_shade(col, 0.55), width=2)   # cushion seam
        out = os.path.join(os.path.dirname(OUT), 'post_{}.png'.format(name))
        im.save(out)
        print('wrote', out)


def apron():
    """Banner for the ring apron (the skirt under the canvas), one per side,
    facing its camera: 6 m x 1 m."""
    W, H = 1536, 256
    im = Image.new('RGBA', (W, H), APRON + (255,))
    d = ImageDraw.Draw(im)
    for y0, y1, col in ((0, 14, GOLD), (14, 22, BLACK), (H - 22, H - 14, BLACK), (H - 14, H, GOLD)):
        d.rectangle((0, y0, W, y1), fill=col)
    w = word('MOG OFF', 170, WHITE, NAVY, 12, shadow=12)
    paste_center(im, w, W / 2, H / 2)
    for x in (W * 0.16, W * 0.84):
        star(d, x, H / 2, 52, GOLD)
    im.convert('RGB').save(APRON_OUT)
    print('wrote', APRON_OUT)


if __name__ == '__main__':
    main()
