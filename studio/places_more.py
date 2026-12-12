"""More everyday flat-cartoon places: chai ki tapri, sabzi mandi, airport and bus stop.

Same idea as places.py: draw() paints the wide picture once (2600 x 1920 units); animate() adds the moving parts.
Chai tapri:  steam and bubbles, the chaiwala pouring chai from high up, swinging chips packets, a diya,
             a sleeping dog breathing and wagging, leaves drifting down, birds.
Sabzi mandi: shoppers walking behind the thelas, the hanging scale swinging, birds.
Airport:     a plane taking off past the big windows, the departure board blinking "BOARDING".
Bus stop:    a bus driving past now and then, birds.
Signs are in English letters (the picture library cannot join Hindi letters correctly).
"""
from __future__ import annotations

import math
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .realms import OUT, _sky

MORE = ("flat_village_aangan", "flat_chai_tapri", "flat_sabzi_mandi", "flat_airport", "flat_bus_stop", "flat_white", "flat_doodle",
        "flat_highway", "flat_bathroom", "flat_home", "flat_home_party", "flat_fridge", "flat_rooftop", "flat_rooftop_chill", "flat_wine_shop", "flat_road",
        "flat_bonfire", "flat_restaurant", "flat_rooftop_day", "flat_moon_field", "flat_court", "flat_court_dock", "flat_tubewell_night", "flat_sea_face", "flat_comedy_stage", "flat_mountain_top", "flat_mountain_road", "flat_beach_shack", "flat_night_hall", "flat_car")


def _mix(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def _font(px: int):
    from .config import find_devanagari_font
    fp = find_devanagari_font()
    try:
        return ImageFont.truetype(str(fp), max(8, px)) if fp else ImageFont.load_default(max(8, px))
    except Exception:  # noqa: BLE001
        return ImageFont.load_default()


def _text(d, P, ps, x, y, s, size, fill, stroke=None):
    """Text centred at (x, y) in picture units."""
    f = _font(round(size * ps))
    w = d.textlength(s, font=f)
    cx, cy = P(x, y)
    d.text((cx - w / 2, cy - size * ps * 0.6), s, font=f, fill=fill,
           stroke_width=max(1, round(size * ps * 0.08)) if stroke else 0, stroke_fill=stroke)


def _hindi(im, P, ps, x, y, text, size, fill, outline, ow, fallback):
    """Hindi text centred at (x, y) in picture units, drawn by libass (hindi_text.py); English if that fails."""
    from .hindi_text import text_image
    pic = text_image(text, max(8, round(size * ps)), fill, outline, max(1, round(ow * ps)))
    if pic is None:
        d = ImageDraw.Draw(im)
        return _text(d, P, ps, x, y, fallback, size * 0.6, fill, outline)
    cx, cy = P(x, y)
    im.paste(pic, (round(cx - pic.width / 2), round(cy - pic.height / 2)), pic)


def _flower(d, P, L, x, y, r, petal, centre=(255, 220, 60)):
    for i in range(6):
        a = i * math.pi / 3
        d.ellipse(P(x + r * math.cos(a) - r * 0.62, y + r * math.sin(a) - r * 0.62, x + r * math.cos(a) + r * 0.62,
                    y + r * math.sin(a) + r * 0.62), fill=petal, outline=OUT, width=L(2))
    d.ellipse(P(x - r * 0.55, y - r * 0.55, x + r * 0.55, y + r * 0.55), fill=centre, outline=OUT, width=L(2))


def _ground(d, im, ps, y0, top, bottom):
    for y in range(round(y0 * ps), im.height):
        u = (y / ps - y0) / (1920 - y0)
        d.line([(0, y), (im.width, y)], fill=tuple(int(a + (b - a) * u) for a, b in zip(top, bottom)))


def _buildings(d, P, L, PW, rnd, y_top=560, y_bot=1000):
    for x in range(0, PW, 430):
        h = rnd.choice((0, 60, 120))
        col = rnd.choice([(224, 170, 130), (200, 160, 150), (230, 206, 150), (180, 196, 170)])
        d.rectangle(P(x, y_top + h, x + 410, y_bot), fill=col, outline=OUT, width=L(5))
        for wy in range(y_top + h + 50, y_bot - 60, 120):
            for wx in range(x + 40, x + 380, 110):
                d.rectangle(P(wx, wy, wx + 60, wy + 70), fill=_mix(col, 0.7), outline=OUT, width=L(3))


def _veg_pile(d, P, L, x, y, kind, w=300, rows=3):
    """A heap of vegetables / fruit on a cart, centred at x, bottom at y."""
    look = {"tomato": ((214, 52, 44), 22, "round"), "onion": ((176, 80, 120), 22, "round"),
            "potato": ((176, 130, 80), 22, "oval"), "carrot": ((240, 130, 40), 0, "carrot"),
            "brinjal": ((110, 60, 140), 0, "brinjal"), "cabbage": ((120, 190, 90), 30, "round"),
            "banana": ((246, 206, 60), 0, "banana"), "orange": ((246, 150, 40), 22, "round"),
            "cucumber": ((60, 140, 60), 0, "cucumber"), "lemon": ((246, 226, 70), 16, "round"),
            "cauliflower": ((246, 242, 226), 28, "round"),
            "apple": ((200, 40, 50), 22, "round"), "chilli": ((60, 160, 60), 0, "chilli")}[kind]
    col, r, shape = look
    for row in range(rows):
        n = max(1, int(w / 48) - row)
        for k in range(n):
            cx = x - (n - 1) * 24 + k * 48
            cy = y - 22 - row * 34
            c = _mix(col, 0.92 + 0.08 * ((k + row) % 2))
            if shape == "round":
                d.ellipse(P(cx - r, cy - r, cx + r, cy + r), fill=c, outline=OUT, width=L(2.5))
                if kind == "tomato":
                    d.ellipse(P(cx - 6, cy - r - 2, cx + 6, cy - r + 8), fill=(70, 140, 60))
            elif shape == "oval":
                d.ellipse(P(cx - 26, cy - 18, cx + 26, cy + 18), fill=c, outline=OUT, width=L(2.5))
            elif shape == "carrot":
                d.polygon([tuple(P(cx - 30, cy - 10)), tuple(P(cx + 34, cy)), tuple(P(cx - 30, cy + 10))], fill=c,
                          outline=OUT)
                d.line(P(cx - 30, cy, cx - 46, cy - 12), fill=(70, 150, 60), width=L(5))
            elif shape == "brinjal":
                d.ellipse(P(cx - 30, cy - 16, cx + 26, cy + 16), fill=c, outline=OUT, width=L(2.5))
                d.ellipse(P(cx + 16, cy - 10, cx + 34, cy + 10), fill=(80, 140, 60))
            elif shape == "banana":
                d.arc(P(cx - 34, cy - 30, cx + 34, cy + 20), 20, 160, fill=c, width=L(14))
            elif shape == "cucumber":
                d.ellipse(P(cx - 34, cy - 12, cx + 34, cy + 12), fill=c, outline=OUT, width=L(2.5))
                d.line(P(cx - 24, cy - 3, cx + 24, cy - 3), fill=(130, 196, 110), width=L(3))
            elif shape == "chilli":
                d.arc(P(cx - 30, cy - 20, cx + 30, cy + 14), 10, 170, fill=c, width=L(8))


def _thela(d, P, L, x, kinds, rnd):
    """A vegetable hand-cart (thela) with two big wheels and heaps on top."""
    d.rectangle(P(x, 1160, x + 520, 1200), fill=(150, 100, 60), outline=OUT, width=L(5))          # platform
    d.line(P(x + 520, 1180, x + 640, 1150), fill=(120, 80, 50), width=L(10))                      # handles
    for wx in (x + 120, x + 400):
        d.ellipse(P(wx - 70, 1180, wx + 70, 1320), fill=None, outline=(50, 44, 40), width=L(12))
        for k in range(6):
            a = k * math.pi / 6
            d.line(P(wx - 60 * math.cos(a), 1250 - 60 * math.sin(a), wx + 60 * math.cos(a), 1250 + 60 * math.sin(a)),
                   fill=(110, 90, 70), width=L(3))
    for i, kind in enumerate(kinds):
        _veg_pile(d, P, L, x + 90 + i * 170, 1160, kind, 170, 3)
    d.rectangle(P(x + 200, 1040, x + 320, 1090), fill=(250, 246, 230), outline=OUT, width=L(3))    # price tag
    d.line(P(x + 260, 1090, x + 260, 1120), fill=OUT, width=L(3))


def _chai_tapri(im, d, P, L, PW, ps, rnd):
    """A busy, colourful chai ki tapri under a big neem tree, in front of a street of painted houses."""
    from PIL import Image, ImageDraw
    _sky(d, im.width, ps, [(0, (40, 150, 245)), (520, (110, 200, 255)), (1000, (255, 206, 150))])
    d.ellipse(P(2140, 170, 2330, 360), fill=(255, 236, 140))                                       # sun
    for cx, cy, w in ((420, 260, 160), (1500, 200, 200), (2450, 330, 130)):                        # clouds
        for dx, r in ((-w * 0.6, w * 0.45), (0, w * 0.6), (w * 0.6, w * 0.42)):
            d.ellipse(P(cx + dx - r, cy - r * 0.7, cx + dx + r, cy + r * 0.7), fill=(255, 255, 255))
    # a street of painted houses with balconies and water tanks
    houses = [(236, 64, 130), (20, 186, 186), (255, 200, 30), (120, 204, 60), (255, 120, 40), (120, 100, 240)]
    for i, x in enumerate(range(-60, PW, 330)):
        col = houses[i % len(houses)]
        top = 520 + (i * 53 % 4) * 45
        d.rectangle(P(x, top, x + 320, 1180), fill=col, outline=OUT, width=L(5))
        d.rectangle(P(x - 10, top - 18, x + 330, top), fill=_mix(col, 0.75), outline=OUT, width=L(4))
        for wy in range(top + 50, 1100, 170):
            for wx in (x + 40, x + 190):
                d.rectangle(P(wx, wy, wx + 90, wy + 100), fill=(255, 240, 200), outline=OUT, width=L(4))
                d.line(P(wx + 45, wy, wx + 45, wy + 100), fill=OUT, width=L(3))
                d.rectangle(P(wx - 8, wy + 100, wx + 98, wy + 112), fill=_mix(col, 0.7), outline=OUT, width=L(3))
        if i % 2 == 0:                                                                                  # water tank
            d.rounded_rectangle(P(x + 200, top - 90, x + 290, top - 18), radius=L(14), fill=(40, 40, 50),
                                outline=OUT, width=L(4))
    d.line(P(0, 640, PW, 600), fill=(40, 40, 46), width=L(3))                                         # cable wires
    d.line(P(0, 690, PW, 660), fill=(40, 40, 46), width=L(3))
    _ground(d, im, ps, 1180, (246, 196, 130), (226, 162, 98))                                         # warm dusty ground
    d.line(P(0, 1180, PW, 1180), fill=OUT, width=L(5))
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))                                                    # leaf shadows
    o = ImageDraw.Draw(ov)
    for _ in range(70):
        x, y = rnd.uniform(0, 1100), rnd.uniform(1220, 1900)
        r = rnd.uniform(20, 60)
        o.ellipse(P(x - r * 1.6, y - r * 0.5, x + r * 1.6, y + r * 0.5), fill=(120, 70, 30, 60))
    im.paste(ov, (0, 0), ov)
    # the big neem tree on the left
    d.polygon([tuple(P(150, 1300)), tuple(P(300, 1300)), tuple(P(270, 700)), tuple(P(330, 520)), tuple(P(250, 560)),
               tuple(P(200, 700))], fill=(130, 84, 50), outline=OUT)
    d.line(P(260, 760, 470, 600), fill=(130, 84, 50), width=L(36))
    for cx, cy, r, col in ((120, 470, 230, (40, 140, 60)), (380, 420, 220, (60, 170, 70)), (230, 300, 200, (80, 190, 80)),
                           (520, 560, 170, (50, 156, 64)), (40, 650, 150, (60, 170, 70))):
        d.ellipse(P(cx - r, cy - r, cx + r, cy + r), fill=col, outline=OUT, width=L(5))
    for _ in range(40):
        x, y = rnd.uniform(-60, 680), rnd.uniform(200, 760)
        d.ellipse(P(x - 18, y - 9, x + 18, y + 9), fill=(150, 220, 110))
    # ---------------------------------------------------------------- the tapri
    x0, x1 = 820, 1880
    d.rectangle(P(x0, 720, x1, 1300), fill=(0, 170, 190), outline=OUT, width=L(7))                   # turquoise stall
    for x in range(x0 + 40, x1, 60):
        d.line(P(x, 720, x, 1300), fill=(20, 126, 140), width=L(4))
    d.rectangle(P(x0 + 40, 760, x1 - 40, 1060), fill=(20, 90, 110), outline=OUT, width=L(5))          # inside, darker
    for y in (850, 960):                                                                              # shelves + jars
        d.rectangle(P(x0 + 50, y + 70, x1 - 50, y + 84), fill=(176, 116, 64), outline=OUT, width=L(3))
        for k, xx in enumerate(range(x0 + 80, x1 - 120, 92)):
            lid = [(240, 70, 60), (250, 200, 40), (70, 180, 90), (60, 140, 230), (220, 90, 200)][k % 5]
            fill = [(236, 180, 90), (250, 222, 140), (210, 140, 70), (246, 200, 110)][k % 4]
            d.rounded_rectangle(P(xx, y, xx + 70, y + 70), radius=L(12), fill=(214, 236, 246), outline=OUT, width=L(3))
            d.rectangle(P(xx + 7, y + 24, xx + 63, y + 64), fill=fill)
            d.rounded_rectangle(P(xx + 8, y - 12, xx + 62, y + 4), radius=L(4), fill=lid, outline=OUT, width=L(2))
    # god's picture with a marigold garland (a diya flickers in the animation)
    gx = x1 - 120
    d.rectangle(P(gx - 50, 770, gx + 50, 840), fill=(250, 220, 120), outline=OUT, width=L(4))
    d.ellipse(P(gx - 26, 778, gx + 26, 832), fill=(240, 120, 40))
    for k in range(9):
        a = math.pi * k / 8
        d.ellipse(P(gx - 50 + 100 * k / 8 - 9, 840 + 18 * math.sin(a) - 9, gx - 50 + 100 * k / 8 + 9, 840 + 18 * math.sin(a) + 9),
                  fill=(255, 150, 20) if k % 2 else (255, 200, 30))
    # (the chaiwala is drawn in _tapri_animate, as a full cartoon person behind the counter)
    # counter
    d.rectangle(P(x0 - 40, 1080, x1 + 40, 1110), fill=(186, 120, 62), outline=OUT, width=L(5))
    d.rectangle(P(x0, 1110, x1, 1300), fill=(240, 120, 40), outline=OUT, width=L(6))                 # orange front
    panel_cols = [(255, 70, 120), (40, 190, 220), (255, 200, 30), (120, 210, 70), (170, 90, 240)]
    for k, x in enumerate(range(x0, x1, 106)):                                        # truck-art painted panels
        d.rectangle(P(x + 8, 1124, x + 98, 1286), fill=(255, 150, 50), outline=OUT, width=L(3))
        _flower(d, P, L, x + 53, 1250, 16, panel_cols[k % 5])
    for k, x in enumerate(range(x0, x1, 40)):                                         # zigzag band on top
        d.polygon([tuple(P(x, 1112)), tuple(P(x + 40, 1112)), tuple(P(x + 20, 1136))], fill=panel_cols[k % 5],
                  outline=OUT)
    d.rounded_rectangle(P((x0 + x1) / 2 - 300, 1150, (x0 + x1) / 2 + 300, 1228), radius=L(18), fill=(200, 30, 60),
                        outline=OUT, width=L(5))
    _hindi(im, P, ps, (x0 + x1) / 2, 1189, "मसाला चाय ₹10", 52, (255, 255, 255), (120, 20, 40), 5,
           "MASALA CHAI Rs 10")
    d = ImageDraw.Draw(im)
    d.rectangle(P(x0 + 280, 1040, x0 + 520, 1080), fill=(50, 50, 56), outline=OUT, width=L(4))       # stove
    d.polygon([tuple(P(x0 + 300, 960)), tuple(P(x0 + 500, 960)), tuple(P(x0 + 488, 1040)), tuple(P(x0 + 312, 1040))],
              fill=(210, 214, 224), outline=OUT)                                                      # chai pateela
    d.ellipse(P(x0 + 300, 942, x0 + 500, 978), fill=(176, 104, 50), outline=OUT, width=L(4))
    tx = x0 + 600                                                                                     # tray of glasses
    d.rectangle(P(tx, 1068, tx + 330, 1080), fill=(200, 204, 214), outline=OUT, width=L(2))
    for k in range(7):
        gx_ = tx + 25 + k * 46
        d.polygon([tuple(P(gx_ - 16, 1010)), tuple(P(gx_ + 16, 1010)), tuple(P(gx_ + 12, 1068)), tuple(P(gx_ - 12, 1068))],
                  fill=(236, 246, 250), outline=OUT)
        d.polygon([tuple(P(gx_ - 14, 1026)), tuple(P(gx_ + 14, 1026)), tuple(P(gx_ + 11, 1066)), tuple(P(gx_ - 11, 1066))],
                  fill=(186, 112, 52))
    px_ = x1 - 200                                                                                    # samosa plate
    d.ellipse(P(px_ - 110, 1052, px_ + 110, 1082), fill=(240, 242, 246), outline=OUT, width=L(3))
    for dx, dy in ((-55, 0), (0, -8), (55, 0), (-28, -38), (28, -38)):
        sx, sy = px_ + dx, 1058 + dy
        d.polygon([tuple(P(sx - 34, sy)), tuple(P(sx + 34, sy)), tuple(P(sx, sy - 50))], fill=(236, 176, 80), outline=OUT)
    for k in range(5):                                                                                # kulhads
        kx = x0 + 60 + k * 44
        d.polygon([tuple(P(kx - 18, 1030)), tuple(P(kx + 18, 1030)), tuple(P(kx + 12, 1078)), tuple(P(kx - 12, 1078))],
                  fill=(190, 96, 58), outline=OUT)
    # striped awning with a scalloped edge, and the signboard
    stripes = [(240, 30, 90), (255, 214, 30)]
    d.polygon([tuple(P(x0 - 120, 640)), tuple(P(x1 + 120, 640)), tuple(P(x1 + 80, 740)), tuple(P(x0 - 80, 740))],
              fill=stripes[0], outline=OUT)
    for k in range(14):
        xa = x0 - 120 + k * (x1 - x0 + 240) / 14
        xb = xa + (x1 - x0 + 240) / 28
        d.polygon([tuple(P(xa + 3, 642)), tuple(P(xb, 642)), tuple(P(xb - 3, 738)), tuple(P(xa + 6, 738))], fill=stripes[1])
    for k in range(14):
        xa = x0 - 80 + k * (x1 - x0 + 160) / 14
        d.pieslice(P(xa, 712, xa + (x1 - x0 + 160) / 14, 776), 0, 180, fill=stripes[k % 2], outline=OUT, width=L(3))
    d.line(P(x0 - 120, 640, x1 + 120, 640), fill=OUT, width=L(6))
    for k in range(8):                                                                # marigold garlands (swags)
        xa = x0 - 80 + k * (x1 - x0 + 160) / 8
        span = (x1 - x0 + 160) / 8
        for j in range(15):
            u = j / 14
            gx_, gy_ = xa + span * u, 744 + 40 * math.sin(math.pi * u)
            d.ellipse(P(gx_ - 11, gy_ - 11, gx_ + 11, gy_ + 11), fill=(255, 140, 0) if j % 2 else (255, 200, 20),
                      outline=(170, 80, 0), width=L(1))
        d.polygon([tuple(P(xa - 8, 744)), tuple(P(xa + 8, 744)), tuple(P(xa, 784))], fill=(60, 170, 70))  # mango leaf
    bx0, bx1, by0, by1 = x0 + 40, x1 - 40, 410, 636                                   # the signboard
    d.rounded_rectangle(P(bx0 - 18, by0 - 18, bx1 + 18, by1 + 18), radius=L(34), fill=(230, 20, 110), outline=OUT,
                        width=L(7))
    d.rounded_rectangle(P(bx0, by0, bx1, by1), radius=L(24), fill=(255, 222, 40), outline=OUT, width=L(5))
    _flower(d, P, L, bx0 + 52, by0 + 52, 22, (40, 190, 220))
    _flower(d, P, L, bx1 - 52, by0 + 52, 22, (120, 210, 70))
    _flower(d, P, L, bx0 + 52, by1 - 52, 22, (170, 90, 240))
    _flower(d, P, L, bx1 - 52, by1 - 52, 22, (255, 120, 40))
    _hindi(im, P, ps, (bx0 + bx1) / 2, 498, "चाचा की चाय", 128, (214, 20, 40), (255, 252, 236), 10, "CHACHA KI CHAI")
    _hindi(im, P, ps, (bx0 + bx1) / 2, 590, "चाय • समोसा • बन मस्का", 44, (120, 40, 20), (255, 245, 210), 4,
           "CHAI - SAMOSA - BUN MASKA")
    d = ImageDraw.Draw(im)
    for x in range(x0 - 70, x1 + 80, 9):                                                              # string for packets
        d.ellipse(P(x - 2, 778, x + 2, 782), fill=(60, 50, 40))
    for k, (bx, by) in enumerate(((x0 + 60, 800), (x0 + 90, 806), (x0 + 120, 800))):                  # banana bunch
        d.arc(P(bx - 30, by - 10, bx + 30, by + 70), 200, 340, fill=(250, 210, 40), width=L(16))
    flag_cols = [(240, 30, 90), (255, 200, 20), (20, 180, 220), (120, 210, 60), (255, 120, 30), (160, 90, 240)]
    for row, (ya, yb) in enumerate(((330, 300), (395, 372))):                       # bunting across the street
        d.line(P(560, ya, PW, yb), fill=(60, 50, 40), width=L(3))
        for k, x in enumerate(range(600 + row * 30, PW, 62)):
            y = ya + (yb - ya) * (x - 560) / (PW - 560)
            d.polygon([tuple(P(x - 24, y)), tuple(P(x + 24, y)), tuple(P(x, y + 52))], fill=flag_cols[(k + row) % 6],
                      outline=OUT)
    rx, ry = 1350, 1450                                                               # rangoli in front of the stall
    for r, col in ((230, (240, 30, 90)), (180, (255, 200, 20)), (130, (20, 180, 220)), (80, (120, 210, 60)),
                   (36, (255, 255, 255))):
        d.ellipse(P(rx - r, ry - r * 0.32, rx + r, ry + r * 0.32), fill=col)
    for i in range(12):
        a = i * math.pi / 6
        px_, py_ = rx + 205 * math.cos(a), ry + 205 * 0.32 * math.sin(a)
        d.ellipse(P(px_ - 18, py_ - 8, px_ + 18, py_ + 8), fill=(255, 140, 0))
    # bench on the left, red plastic stools on the right
    bx = 360
    d.rectangle(P(bx, 1330, bx + 420, 1368), fill=(176, 110, 56), outline=OUT, width=L(5))
    for lx in (bx + 26, bx + 370):
        d.rectangle(P(lx, 1368, lx + 26, 1450), fill=(140, 86, 44), outline=OUT, width=L(3))
    for sx in (2020, 2210):
        d.polygon([tuple(P(sx - 60, 1300)), tuple(P(sx + 60, 1300)), tuple(P(sx + 46, 1420)), tuple(P(sx - 46, 1420))],
                  fill=(226, 40, 40), outline=OUT)
        d.ellipse(P(sx - 66, 1286, sx + 66, 1316), fill=(246, 70, 60), outline=OUT, width=L(4))
    d.rectangle(P(2380, 1150, 2520, 1300), fill=(60, 150, 220), outline=OUT, width=L(5))              # water drum
    d.ellipse(P(2380, 1130, 2520, 1170), fill=(100, 180, 236), outline=OUT, width=L(4))


CHAIWALA = dict(kind="human", skin=(236, 188, 146), top="vest", top_color=(252, 252, 246), bottom="pants",
                bottom_color=(70, 70, 82), hat=None, hair="short", hair_color=(36, 28, 26), mustache=True,
                stubble=True, female=False, height=1.0, build=1.16)
CHAI_X, CHAI_FEET, CHAI_K = 1140, 1357, 0.62          # where he stands (feet hidden behind the counter), his size


def _chaiwala(d, t, px, s, hand_x, hand_y):
    """The chaiwala: a full flat-cartoon person behind the counter (same drawing as the story characters),
    pouring with his right hand at (hand_x, hand_y), blinking, looking at the glass he fills."""
    from .flat import pose_for, render_sprite
    im = d._image
    tq = round(t * 12) / 12
    pose = pose_for("idle", "happy", tq, False, "chaiwala")
    pose["R"] = ("ik", (hand_x - CHAI_X) / CHAI_K, (hand_y - CHAI_FEET) / CHAI_K)
    pose["L"] = ("ik", 126, -520)
    pose["eyes_dir"] = 0.7
    pose["head_dx"] = 6
    blink = 1.0 if (t % 3.4) > 3.27 else 0.0
    spr, (ax, ay) = render_sprite(CHAIWALA, "front", 1, s * CHAI_K, pose, "happy", 0.0, blink, tq, False)
    X, Y = px(CHAI_X, CHAI_FEET)
    left, top = round(X - ax), round(Y - ay)
    keep = round(px(0, 1080)[1]) - top                                             # hidden below the counter
    if keep > 0:
        part = spr.crop((0, 0, spr.width, min(spr.height, keep)))
        im.paste(part, (left, top), part)
    g = lambda x, y: px(CHAI_X + x * CHAI_K, CHAI_FEET + y * CHAI_K)              # noqa: E731
    w = max(2, round(26 * s * CHAI_K))                                             # red gamchha on the shoulder
    d.line([g(-100, -770), g(-40, -700), g(50, -610), g(118, -540)], fill=(220, 40, 40, 255), width=w)
    d.polygon([g(-128, -790), g(-84, -786), g(-92, -620), g(-124, -626)], fill=(220, 40, 40, 255),
              outline=(36, 31, 32, 255))                                           # the end hanging in front
    for yy in (-750, -705, -660):                                                  # its checks
        d.line([g(-126, yy), g(-88, yy)], fill=(250, 220, 220, 255), width=max(1, round(4 * s * CHAI_K)))
    # the stove and the pot of chai stand in front of him
    P = lambda *v: [px(v[i], v[i + 1])[j] for i in range(0, len(v), 2) for j in (0, 1)]   # noqa: E731
    OUTA = (36, 31, 32, 255)
    d.rectangle(P(1100, 1040, 1340, 1080), fill=(50, 50, 56, 255), outline=OUTA, width=max(1, round(4 * s)))
    pts = [px(1120, 960), px(1320, 960), px(1308, 1040), px(1132, 1040)]
    d.polygon(pts, fill=(210, 214, 224, 255), outline=OUTA)
    d.ellipse(P(1120, 942, 1320, 978), fill=(176, 104, 50, 255), outline=OUTA, width=max(1, round(4 * s)))


def _tapri_animate(d, t, px, s, visible, x0, vw, PW, birds):
    """Steam, the chaiwala pouring chai from high up, swinging packets, a flickering diya, a sleeping dog, birds."""
    import random as _r
    if visible(1140):                                                                    # the chaiwala, behind the pot
        ph = (t % 3.2) / 3.2
        lift = math.sin(math.pi * min(1.0, ph / 0.8)) if ph < 0.8 else 0.0
        _chaiwala(d, t, px, s, 1240, 960 - 150 * lift)
    if visible(1050):
        for j in range(7):                                                               # steam from the pateela
            u = (t * 0.5 + j / 7) % 1
            x, y = px(1020 + 40 * math.sin(t * 1.4 + j) + 25 * u, 940 - 360 * u)
            r = (18 + 46 * u) * s
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, int(150 * (1 - u))))
        for j in range(4):                                                               # bubbles on the boil
            u = (t * 3 + j * 0.27) % 1
            x, y = px(1080 + j * 40, 958 - 8 * u)
            r = (4 + 6 * u) * s
            d.ellipse([x - r, y - r, x + r, y + r], outline=(240, 214, 170, int(255 * (1 - u))), width=max(1, round(2 * s)))
    if visible(1140):                                                                    # pouring chai from high up
        ph = (t % 3.2) / 3.2
        lift = math.sin(math.pi * min(1.0, ph / 0.8)) if ph < 0.8 else 0.0
        hx, hy = 1240, 960 - 150 * lift                                                  # the hand with the kettle
        ex, ey = px(hx, hy)
        k = s
        kx, ky = ex + 10 * k, ey - 10 * k
        d.polygon([(kx - 34 * k, ky - 40 * k), (kx + 34 * k, ky - 40 * k), (kx + 40 * k, ky + 20 * k), (kx - 40 * k, ky + 20 * k)],
                  fill=(206, 210, 222, 255), outline=(36, 31, 32, 255))
        d.line([(kx + 36 * k, ky), (kx + 70 * k, ky - 22 * k)], fill=(170, 174, 186, 255), width=max(2, round(9 * k)))
        if lift > 0.15:                                                                  # the stream of chai
            gx_, gy_ = px(1290, 1020)
            pts = []
            for i in range(9):
                v = i / 8
                pts.append((kx + 70 * k + (gx_ - kx - 70 * k) * v, ky - 22 * k + (gy_ - ky + 22 * k) * v * v + 4 * math.sin(t * 30 + i) * k))
            d.line(pts, fill=(186, 112, 52, 240), width=max(2, round(7 * k)))
        gx_, gy_ = px(1290, 1050)                                                        # the glass under it
        d.polygon([(gx_ - 16 * s, gy_ - 30 * s), (gx_ + 16 * s, gy_ - 30 * s), (gx_ + 12 * s, gy_ + 28 * s),
                   (gx_ - 12 * s, gy_ + 28 * s)], fill=(236, 246, 250, 255), outline=(36, 31, 32, 255))
        lvl = min(1.0, (t % 3.2) / 2.6)
        d.polygon([(gx_ - 14 * s + 2 * s * (1 - lvl), gy_ + 26 * s - 52 * s * lvl), (gx_ + 14 * s - 2 * s * (1 - lvl), gy_ + 26 * s - 52 * s * lvl),
                   (gx_ + 11 * s, gy_ + 26 * s), (gx_ - 11 * s, gy_ + 26 * s)], fill=(186, 112, 52, 255))
    for k in range(26):                                                                  # chasing bulbs round the sign
        u = k / 26
        per = 2 * (1016 + 262)
        dist = u * per
        if dist < 1016:
            X, Y = 842 + dist, 392
        elif dist < 1278:
            X, Y = 1858, 392 + (dist - 1016)
        elif dist < 2294:
            X, Y = 1858 - (dist - 1278), 654
        else:
            X, Y = 842, 654 - (dist - 2294)
        if not visible(X):
            continue
        x, y = px(X, Y)
        lit = (k + int(t * 6)) % 3 == 0
        d.ellipse([x - 9 * s, y - 9 * s, x + 9 * s, y + 9 * s],
                  fill=((255, 250, 200, 255) if lit else (200, 150, 60, 255)), outline=(36, 31, 32, 255))
    cols = [(240, 70, 60), (250, 200, 40), (40, 160, 230), (120, 200, 80), (230, 110, 210), (250, 130, 40)]
    for k, X in enumerate(range(760, 1960, 64)):                                         # chips packets swinging
        if not visible(X) or 1030 < X < 1350:                                            # (not in front of the chaiwala)
            continue
        a = 0.14 * math.sin(t * 2.4 + k * 0.8)
        x, y = px(X, 782)
        w, h = 24 * s, 76 * s
        pts = [(x - w, y), (x + w, y), (x + w + h * math.sin(a), y + h), (x - w + h * math.sin(a), y + h)]
        d.polygon(pts, fill=cols[k % 6] + (255,), outline=(36, 31, 32, 255))
        d.line([(x - w * 0.6 + h * 0.5 * math.sin(a), y + h * 0.5), (x + w * 0.6 + h * 0.5 * math.sin(a), y + h * 0.5)],
               fill=(255, 255, 255, 220), width=max(1, round(4 * s)))
    if visible(1760):                                                                    # diya flame under the picture
        x, y = px(1760, 862)
        f = 1 + 0.25 * math.sin(t * 17) + 0.15 * math.sin(t * 29)
        d.ellipse([x - 26 * s * f, y - 30 * s * f, x + 26 * s * f, y + 10 * s], fill=(255, 200, 80, 80))
        d.polygon([(x - 7 * s, y), (x + 7 * s, y), (x, y - 26 * s * f)], fill=(255, 170, 40, 255))
    if visible(2250):                                                                    # a dog sleeping, breathing, tail wagging
        x, y = px(2250, 1520)
        b = 1 + 0.04 * math.sin(t * 2.2)
        d.ellipse([x - 110 * s, y - 50 * s * b, x + 90 * s, y + 30 * s], fill=(196, 140, 84, 255), outline=(36, 31, 32, 255),
                  width=max(1, round(4 * s)))
        d.ellipse([x + 60 * s, y - 40 * s, x + 140 * s, y + 20 * s], fill=(196, 140, 84, 255), outline=(36, 31, 32, 255),
                  width=max(1, round(4 * s)))
        d.polygon([(x + 120 * s, y - 34 * s), (x + 150 * s, y - 20 * s), (x + 118 * s, y - 6 * s)], fill=(150, 100, 60, 255))
        d.line([(x + 100 * s, y - 12 * s), (x + 112 * s, y - 12 * s)], fill=(36, 31, 32, 255), width=max(1, round(3 * s)))
        wag = 0.5 * math.sin(t * 5)
        d.line([(x - 104 * s, y - 10 * s), (x - 150 * s, y - 40 * s - 30 * s * wag)], fill=(196, 140, 84, 255),
               width=max(2, round(12 * s)))
    rnd = _r.Random(int(t // 6))                                                         # leaves drifting down
    for j in range(3):
        u = ((t + j * 2.1) % 6) / 6
        X = 150 + j * 230 + 60 * math.sin(t * 1.3 + j) + 200 * u
        if not visible(X):
            continue
        x, y = px(X, 500 + 1100 * u)
        a = t * 3 + j
        d.ellipse([x - 14 * s, y - 6 * s, x + 14 * s, y + 6 * s], fill=(110, 190, 80, 230))
    birds(d, x0, vw, t, px, s, 3, 300)


def _sabzi_mandi(im, d, P, L, PW, ps, rnd):
    _sky(d, im.width, ps, [(0, (120, 184, 236)), (1000, (220, 236, 246))])
    _buildings(d, P, L, PW, rnd, 520, 980)
    _ground(d, im, ps, 1290, (200, 186, 160), (170, 152, 124))
    d.line(P(0, 1290, PW, 1290), fill=OUT, width=L(5))
    tarps = [(40, 140, 220), (240, 140, 40), (60, 170, 120), (220, 70, 80)]
    for i, x in enumerate(range(0, PW, 650)):                                                     # tarpaulin shades
        col = tarps[i % 4]
        d.polygon([tuple(P(x - 20, 820)), tuple(P(x + 630, 800)), tuple(P(x + 610, 900)), tuple(P(x, 920))],
                  fill=col, outline=OUT)
        for k in range(4):
            d.line(P(x + 40 + k * 150, 818, x + 30 + k * 150, 912), fill=_mix(col, 0.8), width=L(4))
        for px_ in (x + 10, x + 600):
            d.rectangle(P(px_, 900, px_ + 14, 1290), fill=(110, 80, 50))
    kinds = [("tomato", "onion", "potato"), ("carrot", "brinjal", "cabbage"), ("banana", "orange", "apple"),
             ("cucumber", "lemon", "cauliflower")]
    for i, x in enumerate((60, 700, 1340, 1980)):
        _thela(d, P, L, x, kinds[i], rnd)
    for x, col in ((620, (180, 150, 100)), (1270, (176, 140, 96)), (1920, (186, 156, 110))):      # gunny sacks
        d.rounded_rectangle(P(x - 70, 1180, x + 50, 1300), radius=L(30), fill=col, outline=OUT, width=L(4))
        d.ellipse(P(x - 60, 1160, x + 40, 1200), fill=(176, 130, 80), outline=OUT, width=L(3))
    _text(d, P, ps, 1300, 760, "SABZI  MANDI", 64, (255, 255, 255), (60, 40, 30))


def _airport(im, d, P, L, PW, ps, rnd):
    d.rectangle(P(0, 0, PW, 1920), fill=(228, 232, 238))                                          # hall wall
    d.rectangle(P(0, 0, PW, 120), fill=(200, 206, 216))
    for x in range(0, PW, 200):                                                                    # ceiling lights
        d.rectangle(P(x + 60, 120, x + 140, 134), fill=(255, 250, 220))
    _sky(d, im.width, ps, [(0, (228, 232, 238)), (300, (228, 232, 238)), (301, (150, 200, 240)), (900, (210, 232, 248)),
                          (901, (228, 232, 238))])                                                # (sky only in the windows)
    d.rectangle(P(0, 0, PW, 300), fill=(228, 232, 238))
    d.rectangle(P(0, 900, PW, 1300), fill=(228, 232, 238))
    d.rectangle(P(0, 760, PW, 900), fill=(120, 130, 120))                                          # runway seen outside
    d.rectangle(P(0, 820, PW, 836), fill=(240, 240, 240))
    for x in range(0, PW, 140):
        d.rectangle(P(x, 860, x + 70, 868), fill=(250, 250, 250))
    for x, y in ((300, 700), (1900, 690)):                                                        # parked planes
        d.ellipse(P(x - 220, y - 30, x + 220, y + 30), fill=(250, 250, 252), outline=OUT, width=L(3))
        d.polygon([tuple(P(x - 40, y)), tuple(P(x + 60, y)), tuple(P(x - 10, y + 70))], fill=(220, 226, 236), outline=OUT)
        d.polygon([tuple(P(x - 200, y - 20)), tuple(P(x - 170, y - 20)), tuple(P(x - 215, y - 100))], fill=(40, 90, 180), outline=OUT)
    for x in range(0, PW + 1, 260):                                                               # window frames
        d.rectangle(P(x - 10, 300, x + 10, 900), fill=(140, 150, 166))
    d.rectangle(P(0, 290, PW, 310), fill=(140, 150, 166))
    d.rectangle(P(0, 890, PW, 910), fill=(140, 150, 166))
    bx0, bx1 = 900, 1700                                                                          # departure board
    d.rectangle(P(bx0, 960, bx1, 1240), fill=(24, 26, 34), outline=OUT, width=L(6))
    _text(d, P, ps, (bx0 + bx1) / 2, 995, "DEPARTURES", 40, (255, 210, 60))
    for k, (city, tm, st) in enumerate((("GOA", "10:30", ""), ("DELHI", "11:05", "ON TIME"), ("MUMBAI", "11:40", "ON TIME"),
                                         ("JAIPUR", "12:15", "DELAYED"))):
        y = 1050 + k * 50
        f = _font(round(30 * ps))
        d.text(tuple(P(bx0 + 40, y)), city, font=f, fill=(255, 220, 90))
        d.text(tuple(P(bx0 + 330, y)), tm, font=f, fill=(255, 220, 90))
        d.text(tuple(P(bx0 + 520, y)), st, font=f, fill=(120, 230, 120) if st == "ON TIME" else (255, 120, 90))
    d.rectangle(P(200, 980, 700, 1060), fill=(40, 90, 180), outline=OUT, width=L(4))              # signs
    _text(d, P, ps, 450, 1020, "GATE 7", 40, (255, 255, 255))
    d.rectangle(P(1900, 980, 2400, 1060), fill=(250, 200, 50), outline=OUT, width=L(4))
    _text(d, P, ps, 2150, 1020, "CHECK-IN", 40, (30, 30, 40))
    _ground(d, im, ps, 1300, (210, 214, 222), (176, 182, 194))                                   # shiny floor
    d.line(P(0, 1300, PW, 1300), fill=OUT, width=L(5))
    for x in range(-200, PW + 200, 220):
        d.line(P(x, 1300, x - 180, 1920), fill=(196, 200, 210), width=L(3))
    for gx in (120, 1960):                                                                        # rows of seats
        for k in range(5):
            sx = gx + k * 100
            d.rounded_rectangle(P(sx, 1200, sx + 86, 1300), radius=L(14), fill=(40, 110, 200), outline=OUT, width=L(4))
            d.rectangle(P(sx, 1270, sx + 86, 1300), fill=(30, 90, 170), outline=OUT, width=L(3))
        d.rectangle(P(gx, 1300, gx + 500, 1320), fill=(120, 126, 140), outline=OUT, width=L(3))


def _bus_stop(im, d, P, L, PW, ps, rnd):
    _sky(d, im.width, ps, [(0, (110, 176, 230)), (1000, (214, 234, 246))])
    _buildings(d, P, L, PW, rnd, 540, 1000)
    d.rectangle(P(0, 1000, PW, 1180), fill=(196, 190, 180), outline=OUT, width=L(4))             # pavement (back)
    d.rectangle(P(0, 1180, PW, 1440), fill=(70, 72, 80))                                          # road
    for x in range(0, PW, 220):
        d.rectangle(P(x, 1300, x + 120, 1316), fill=(240, 220, 90))
    _ground(d, im, ps, 1440, (206, 200, 190), (180, 174, 164))                                    # pavement (front)
    d.line(P(0, 1440, PW, 1440), fill=OUT, width=L(6))
    x0, x1 = 900, 1700                                                                            # shelter
    d.polygon([tuple(P(x0 - 60, 700)), tuple(P(x1 + 60, 700)), tuple(P(x1 + 30, 760)), tuple(P(x0 - 30, 760))],
              fill=(220, 60, 50), outline=OUT)
    for px_ in (x0, x1 - 20):
        d.rectangle(P(px_, 760, px_ + 20, 1180), fill=(120, 126, 140), outline=OUT, width=L(3))
    d.rectangle(P(x0 + 40, 780, x0 + 360, 1080), fill=(250, 240, 220), outline=OUT, width=L(4))   # ad poster
    d.ellipse(P(x0 + 120, 820, x0 + 280, 980), fill=(250, 180, 60))
    _text(d, P, ps, x0 + 200, 1030, "SALE 50%", 34, (200, 40, 40))
    d.rectangle(P(x0 + 420, 1090, x1 - 60, 1120), fill=(150, 100, 60), outline=OUT, width=L(4))   # bench
    for lx in (x0 + 440, x1 - 100):
        d.rectangle(P(lx, 1120, lx + 20, 1180), fill=(110, 80, 50))
    d.rectangle(P(2150, 640, 2170, 1180), fill=(120, 126, 140), outline=OUT, width=L(3))          # stop sign
    d.rounded_rectangle(P(2050, 560, 2270, 660), radius=L(16), fill=(40, 120, 200), outline=OUT, width=L(5))
    _text(d, P, ps, 2160, 610, "BUS STOP", 38, (255, 255, 255))


def _highway(im, d, P, L, PW, ps, rnd):
    """A country highway at golden hour running straight into the distance, trees on both sides, red-and-white
    marker posts, and a speed breaker (yellow and white strips) across the road just behind the characters."""
    _sky(d, im.width, ps, [(0, (246, 204, 120)), (520, (250, 226, 160)), (820, (252, 238, 196))])
    vx, vy = PW / 2, 820                                                     # vanishing point on the horizon
    d.ellipse(P(PW * 0.72 - 120, 250, PW * 0.72 + 120, 490), fill=(255, 236, 170))           # low sun
    d.ellipse(P(PW * 0.72 - 90, 280, PW * 0.72 + 90, 460), fill=(255, 246, 210))
    d.rectangle(P(0, vy, PW, 1920), fill=(214, 188, 120))                    # dry ground / fields
    for i in range(7):                                                       # field bands toward the horizon
        y = vy + 30 + i * i * 22
        d.line(P(0, y, PW, y), fill=(200, 172, 104), width=L(3))

    def edge(side, y):                                                       # road edge x at height y
        u = (y - vy) / (1920 - vy)
        return vx + side * (40 + u * (PW * 0.40))

    def poly(pts, fill, w=0):
        d.polygon([tuple(P(*p)) for p in pts], fill=fill, outline=OUT if w else None, width=L(w) if w else 0)

    for side in (-1, 1):                                                     # grass verges
        poly([(edge(side, vy), vy), (edge(side, vy) + side * 160, vy), (edge(side, 1920) + side * 700, 1920),
              (edge(side, 1920), 1920)], (150, 176, 86))
    poly([(edge(-1, vy), vy), (edge(1, vy), vy), (edge(1, 1920), 1920), (edge(-1, 1920), 1920)], (92, 96, 108))
    for side in (-1, 1):                                                     # white edge lines
        poly([(edge(side, vy) - side * 4, vy), (edge(side, vy) - side * 8, vy),
              (edge(side, 1920) - side * 60, 1920), (edge(side, 1920) - side * 22, 1920)], (236, 232, 220))
    y = vy + 6                                                               # centre dashes, longer when near
    while y < 1920:
        u = (y - vy) / (1920 - vy)
        ln, gap, w = 20 + 260 * u, 16 + 200 * u, 3 + 26 * u
        poly([(vx - w / 2, y), (vx + w / 2, y), (vx + w * 0.6, min(1920, y + ln)), (vx - w * 0.6, min(1920, y + ln))],
             (240, 236, 224))
        y += ln + gap

    def bump(y0, y1):                                                        # one speed breaker band
        xl0, xr0, xl1, xr1 = edge(-1, y0), edge(1, y0), edge(-1, y1), edge(1, y1)
        n = 14
        for i in range(n):
            a, b = i / n, (i + 1) / n
            col = (246, 196, 40) if i % 2 == 0 else (244, 242, 234)
            poly([(xl0 + (xr0 - xl0) * a, y0), (xl0 + (xr0 - xl0) * b, y0),
                  (xl1 + (xr1 - xl1) * b, y1), (xl1 + (xr1 - xl1) * a, y1)], col)
        poly([(xl1, y1), (xr1, y1), (xr1, y1 + (y1 - y0) * 0.35), (xl1, y1 + (y1 - y0) * 0.35)], (60, 62, 70))
        d.line(P(xl0, y0, xr0, y0), fill=OUT, width=L(3))
        d.line(P(xl1, y1, xr1, y1), fill=OUT, width=L(3))
    for y0 in (1300, 1352, 1404):                                            # three strips, like the real ones
        bump(y0, y0 + 30)
    for side in (-1, 1):                                                     # trees and marker posts, far to near
        for i in range(10, -1, -1):
            u = (i / 10) ** 1.8
            y = vy + 12 + u * (1500 - vy)
            k = 0.12 + 0.9 * (y - vy) / (1920 - vy)
            x = edge(side, y) + side * (120 + 260 * k)
            tw = 22 * k * 3
            d.rectangle(P(x - tw / 2, y - 260 * k * 2.2, x + tw / 2, y), fill=(120, 80, 46), outline=OUT,
                        width=L(max(1, 4 * k)))
            for dx, dy, r in ((0, -720, 190), (-140, -600, 150), (140, -600, 150), (0, -560, 170)):
                d.ellipse(P(x + dx * k - r * k, y + dy * k - r * k, x + dx * k + r * k, y + dy * k + r * k),
                          fill=(84, 150, 70) if dx else (96, 164, 78), outline=OUT, width=L(max(1, 5 * k)))
            px_ = edge(side, y) + side * 40 * k                              # red and white marker post
            ph = 150 * k
            d.rectangle(P(px_ - 12 * k, y - ph, px_ + 12 * k, y), fill=(246, 244, 236), outline=OUT,
                        width=L(max(1, 3 * k)))
            d.rectangle(P(px_ - 12 * k, y - ph, px_ + 12 * k, y - ph * 0.7), fill=(210, 50, 44))


def _bathroom(im, d, P, L, PW, ps, rnd):
    """An Indian bathroom: tiled walls, a shower curtain, a mirror over the basin, a blue bucket and mug, a towel on
    a hook, a small exhaust window, and a wooden door on the right (the one someone bangs on)."""
    d.rectangle(P(0, 0, PW, 1300), fill=(196, 222, 222))                                     # wall
    for y in range(0, 1300, 110):                                                            # wall tiles
        d.line(P(0, y, PW, y), fill=(168, 198, 198), width=L(4))
    for x in range(0, PW, 110):
        d.line(P(x, 0, x, 1300), fill=(168, 198, 198), width=L(4))
    d.rectangle(P(0, 1180, PW, 1240), fill=(92, 140, 150))                                   # border tiles
    _ground(d, im, ps, 1300, (214, 210, 200), (176, 170, 160))                               # floor
    for x in range(-400, PW + 400, 180):
        d.line(P(x, 1300, x + (x - PW / 2) * 0.6, 1920), fill=(190, 184, 172), width=L(4))
    d.line(P(0, 1300, PW, 1300), fill=OUT, width=L(6))
    # shower corner with a curtain on the left
    d.rectangle(P(60, 160, 560, 180), fill=(170, 170, 180), outline=OUT, width=L(4))           # rod
    for i in range(8):
        x0 = 70 + i * 60
        col = (120, 170, 220) if i % 2 == 0 else (150, 196, 236)
        d.polygon([tuple(P(x0, 180)), tuple(P(x0 + 60, 180)), tuple(P(x0 + 70 + 8 * (i % 3), 1260)),
                   tuple(P(x0 - 6, 1260))], fill=col, outline=OUT)
        d.ellipse(P(x0 + 20, 160, x0 + 40, 180), outline=(140, 140, 150), width=L(4))
    d.ellipse(P(600, 220, 700, 270), fill=(200, 200, 210), outline=OUT, width=L(4))           # shower head
    d.line(P(650, 270, 650, 160), fill=(170, 170, 180), width=L(10))
    # small exhaust window, high up
    d.rectangle(P(820, 140, 1060, 300), fill=(60, 70, 90), outline=OUT, width=L(6))
    for k in range(4):
        d.line(P(830, 170 + k * 36, 1050, 170 + k * 36), fill=(150, 160, 170), width=L(10))
    # mirror and basin
    d.rounded_rectangle(P(1000, 420, 1360, 820), radius=L(30), fill=(214, 236, 246), outline=OUT, width=L(8))
    d.line(P(1060, 480, 1160, 580), fill=(255, 255, 255), width=L(12))
    d.line(P(1060, 560, 1120, 620), fill=(255, 255, 255), width=L(8))
    d.rectangle(P(1150, 940, 1210, 1300), fill=(236, 236, 240), outline=OUT, width=L(5))       # basin stand
    d.chord(P(1020, 860, 1340, 1040), 0, 180, fill=(246, 246, 250), outline=OUT, width=L(6))   # basin
    d.rectangle(P(1020, 900, 1340, 950), fill=(246, 246, 250), outline=OUT, width=L(6))
    d.rectangle(P(1170, 860, 1190, 900), fill=(180, 180, 190), outline=OUT, width=L(3))       # tap
    # towel on a hook
    d.ellipse(P(1520, 520, 1550, 550), fill=(170, 170, 180), outline=OUT, width=L(3))
    d.polygon([tuple(P(1470, 545)), tuple(P(1600, 545)), tuple(P(1620, 900)), tuple(P(1450, 900))],
              fill=(250, 196, 70), outline=OUT)
    for y in (820, 850):
        d.line(P(1455, y, 1615, y), fill=(220, 110, 60), width=L(10))
    # the wooden door on the right
    d.rectangle(P(1820, 260, 2300, 1300), fill=(118, 72, 40), outline=OUT, width=L(8))         # frame
    d.rectangle(P(1860, 300, 2260, 1300), fill=(156, 98, 56), outline=OUT, width=L(6))
    for y0, y1 in ((360, 760), (840, 1240)):                                                  # panels
        d.rectangle(P(1910, y0, 2210, y1), fill=(146, 90, 50), outline=(110, 66, 34), width=L(6))
    d.rounded_rectangle(P(1890, 760, 1950, 800), radius=L(8), fill=(220, 190, 90), outline=OUT, width=L(4))  # handle
    # blue bucket and mug on the floor (beside whoever is in the middle of the view)
    d.polygon([tuple(P(1940, 1330)), tuple(P(2160, 1330)), tuple(P(2130, 1560)), tuple(P(1970, 1560))],
              fill=(40, 110, 210), outline=OUT)
    d.ellipse(P(1940, 1305, 2160, 1355), fill=(30, 90, 180), outline=OUT, width=L(5))
    d.ellipse(P(1960, 1315, 2140, 1345), fill=(150, 200, 236))
    d.arc(P(1960, 1220, 2140, 1360), 200, 340, fill=(30, 80, 160), width=L(8))                 # handle
    d.rounded_rectangle(P(2200, 1470, 2300, 1580), radius=L(10), fill=(230, 60, 60), outline=OUT, width=L(5))   # mug
    d.arc(P(2280, 1490, 2340, 1550), 270, 90, fill=(230, 60, 60), width=L(12))
    d.rectangle(P(1905, 820, 1925, 870), fill=(70, 50, 30))                                   # keyhole
    d.rectangle(P(1860, 1290, 2260, 1300), fill=(255, 236, 170))                              # light under the door


HOME_TV = (1700, 640, 2160, 900)        # the TV screen in flat_home (picture units)
HOME_FAN = (1300, 120)
HOME_WIN = (300, 300, 760, 860)


def _home(im, d, P, L, PW, ps, rnd):
    """A sunny Indian living room that moves: ceiling fan, a TV playing, curtains in the breeze (see animate)."""
    d.rectangle(P(0, 0, PW, 1300), fill=(250, 226, 196))                                      # walls
    d.rectangle(P(0, 1080, PW, 1300), fill=(236, 206, 172))                                   # lower wall
    d.line(P(0, 1080, PW, 1080), fill=(206, 170, 130), width=L(8))
    _ground(d, im, ps, 1300, (196, 150, 104), (168, 122, 82))                                  # wooden floor
    for x in range(-600, PW + 600, 160):
        d.line(P(x, 1300, x + (x - PW / 2) * 0.8, 1920), fill=(178, 132, 90), width=L(4))
    d.line(P(0, 1300, PW, 1300), fill=OUT, width=L(6))
    x0, y0, x1, y1 = HOME_WIN                                                                 # window, blue sky
    d.rectangle(P(x0, y0, x1, y1), fill=(150, 206, 246), outline=OUT, width=L(8))
    d.ellipse(P(x0 + 260, y0 + 60, x0 + 380, y0 + 180), fill=(255, 236, 140))
    for cx, cy in ((x0 + 110, y0 + 330), (x0 + 330, y0 + 420)):
        d.ellipse(P(cx - 70, cy - 30, cx + 70, cy + 30), fill=(255, 255, 255))
    d.line(P((x0 + x1) / 2, y0, (x0 + x1) / 2, y1), fill=(240, 240, 240), width=L(10))
    d.line(P(x0, (y0 + y1) / 2, x1, (y0 + y1) / 2), fill=(240, 240, 240), width=L(10))
    d.rectangle(P(x0 - 80, y0 - 50, x1 + 80, y0 - 30), fill=(150, 100, 60))                   # curtain rod
    d.rectangle(P(980, 360, 1220, 560), fill=(244, 236, 220), outline=OUT, width=L(8))        # family photo
    for i, col in enumerate(((210, 120, 90), (120, 150, 210), (230, 180, 90))):
        cx = 1030 + i * 70
        d.ellipse(P(cx - 24, 400, cx + 24, 448), fill=(236, 190, 150))
        d.rectangle(P(cx - 26, 452, cx + 26, 540), fill=col)
    d.ellipse(P(1460, 260, 1600, 400), fill=(255, 255, 255), outline=OUT, width=L(6))          # wall clock
    d.line(P(1530, 330, 1530, 285), fill=OUT, width=L(5))
    d.line(P(1530, 330, 1565, 340), fill=OUT, width=L(5))
    tx0, ty0, tx1, ty1 = HOME_TV                                                              # TV on a cabinet
    d.rounded_rectangle(P(tx0 - 24, ty0 - 24, tx1 + 24, ty1 + 24), radius=L(14), fill=(30, 30, 36))
    d.rectangle(P(tx0 - 120, 960, tx1 + 120, 1230), fill=(150, 96, 56), outline=OUT, width=L(6))
    for k in range(3):
        x = tx0 - 100 + k * 240
        d.rectangle(P(x, 990, x + 200, 1200), fill=(130, 82, 46), outline=(100, 62, 34), width=L(4))
    d.rectangle(P(tx0 + 180, 924, tx1 - 180, 960), fill=(40, 40, 46))
    d.polygon([tuple(P(2320, 1230)), tuple(P(2420, 1230)), tuple(P(2400, 1080)), tuple(P(2340, 1080))],
              fill=(190, 100, 60), outline=OUT)                                                 # plant pot
    for a in range(-60, 70, 20):
        import math as _m
        d.line(P(2370, 1080, 2370 + 160 * _m.sin(_m.radians(a)), 1080 - 220 * _m.cos(_m.radians(a))),
               fill=(70, 150, 80), width=L(14))
    d.ellipse(P(160, 1500, 1100, 1760), fill=(176, 60, 70))                                     # rug
    d.ellipse(P(230, 1540, 1030, 1720), outline=(236, 190, 110), width=L(10))


def _home_animate(d, t, px, s, visible):
    """flat_home: the fan turns, the TV plays (changing colours and a bouncing shape), the curtains sway."""
    tx0, ty0, tx1, ty1 = HOME_TV
    if visible((tx0 + tx1) / 2, 400):
        k = int(t * 1.4)
        cols = ((70, 140, 230), (230, 110, 60), (90, 190, 120), (200, 80, 160))
        a, b = px(tx0, ty0), px(tx1, ty1)
        d.rectangle([a[0], a[1], b[0], b[1]], fill=cols[k % 4] + (255,))
        bx = tx0 + 60 + (tx1 - tx0 - 120) * (0.5 + 0.5 * math.sin(t * 2.1))
        by = ty0 + 60 + (ty1 - ty0 - 120) * abs(math.sin(t * 3.3))
        c = px(bx, by)
        r = 34 * s
        d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=(255, 255, 255, 230))
        a2, b2 = px(tx0, ty1 - 50), px(tx1, ty1)
        d.rectangle([a2[0], a2[1], b2[0], b2[1]], fill=(20, 20, 30, 160))
    fx, fy = HOME_FAN
    if visible(fx, 400):
        c = px(fx, fy)
        rod = px(fx, 0)
        d.line([rod, c], fill=(90, 70, 56, 255), width=max(1, round(10 * s)))
        for i in range(3):
            ang = t * 9 + i * 2 * math.pi / 3
            dx, dy = math.cos(ang) * 260 * s, math.sin(ang) * 38 * s
            d.polygon([c, (c[0] + dx - dy * 0.3, c[1] + dy - 14 * s), (c[0] + dx + dy * 0.3, c[1] + dy + 14 * s)],
                      fill=(130, 96, 70, 255))
        r = 34 * s
        d.ellipse([c[0] - r, c[1] - 0.7 * r, c[0] + r, c[1] + 0.7 * r], fill=(96, 72, 56, 255))
    x0, y0, x1, y1 = HOME_WIN
    if visible((x0 + x1) / 2, 500):
        for side, xa in ((-1, x0 - 70), (1, x1 + 70)):                                         # swaying curtains
            sway = 26 * math.sin(t * 1.3 + side)
            inner = xa + (-side) * 170
            pts = [px(xa, y0 - 40), px(inner, y0 - 40), px(inner + sway * 0.6, (y0 + y1) / 2),
                   px(inner + sway, y1 + 120), px(xa, y1 + 120)]
            d.polygon(pts, fill=(236, 150, 60, 255), outline=OUT + (255,))
            for k in (0.33, 0.66):
                xx = xa + (inner - xa) * k
                d.line([px(xx, y0 - 30), px(xx + sway * k, y1 + 110)], fill=(210, 120, 40, 255), width=max(1, round(5 * s)))


def _fridge(im, d, P, L, PW, ps, rnd):
    """Inside a real fridge: a white moulded plastic liner lit by an LED strip at the top (brighter at the top, cooler
    and darker lower down), shelf-support ridges on the side walls, thick glass shelves with silver front trims,
    everyday things on the shelves (milk packet, ketchup, jars, a covered bowl, eggs), clear crisper drawers with
    vegetables at the bottom, and a little frost. The fruits stand on the middle glass shelf."""
    W = im.width
    for y in range(im.height):                                    # liner: warm-white near the light, cooler below
        u = y / im.height
        c = (int(246 - 40 * u), int(248 - 30 * u), int(250 - 16 * u))
        d.line([(0, y), (W, y)], fill=c)
    for x0, x1, sgn in ((0, 330, 1), (PW - 330, PW, -1)):        # side walls in perspective, with support ridges
        xa, xb = (x0, x1) if sgn > 0 else (x1, x0)
        d.polygon([tuple(P(xa, 0)), tuple(P(xb, 140)), tuple(P(xb, 1660)), tuple(P(xa, 1920))], fill=(214, 224, 232))
        for yy in range(260, 1600, 120):
            d.line(P(xa, yy - 40 * (1 if sgn > 0 else 1), xb, yy), fill=(194, 206, 216), width=L(8))
            d.line(P(xa, yy - 34, xb, yy + 6), fill=(236, 242, 246), width=L(3))
    d.rounded_rectangle(P(900, 30, 1700, 110), radius=L(30), fill=(255, 255, 246))                   # LED strip
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r, a_ in ((900, 40), (600, 50), (350, 60)):
        cx, cy = P(1300, 80)
        gd.ellipse([cx - r * ps, cy - r * 0.5 * ps, cx + r * ps, cy + r * 0.5 * ps], fill=(255, 255, 235, a_))
    im.paste(Image.alpha_composite(im.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(40 * ps))).convert(im.mode))
    d = ImageDraw.Draw(im)

    def shelf(y):                                                 # thick glass shelf with a silver front trim
        d.polygon([tuple(P(330, y - 30)), tuple(P(PW - 330, y - 30)), tuple(P(PW - 250, y + 10)),
                   tuple(P(250, y + 10))], fill=(214, 236, 242))
        d.rectangle(P(250, y + 10, PW - 250, y + 34), fill=(176, 186, 196), outline=OUT, width=L(3))
        d.line(P(260, y + 16, PW - 260, y + 16), fill=(240, 244, 248), width=L(4))                  # trim shine
        d.line(P(380, y - 22, 900, y - 22), fill=(250, 255, 255), width=L(5))                       # glass glint
    # top shelf: milk packet, ketchup, a jar of pickle, butter
    d.polygon([tuple(P(470, 560)), tuple(P(620, 560)), tuple(P(620, 300)), tuple(P(545, 250)), tuple(P(470, 300))],
              fill=(250, 250, 250), outline=OUT)
    d.rectangle(P(470, 380, 620, 470), fill=(60, 120, 210))                                                      # milk
    d.rounded_rectangle(P(700, 300, 790, 560), radius=L(30), fill=(200, 30, 30), outline=OUT, width=L(5))        # ketchup
    d.rectangle(P(725, 250, 765, 305), fill=(240, 240, 240), outline=OUT, width=L(4))
    d.rounded_rectangle(P(860, 380, 1040, 560), radius=L(20), fill=(206, 150, 60), outline=OUT, width=L(5))      # pickle
    d.rectangle(P(850, 350, 1050, 390), fill=(230, 60, 50), outline=OUT, width=L(4))
    d.rounded_rectangle(P(1700, 470, 1960, 560), radius=L(14), fill=(250, 220, 90), outline=OUT, width=L(5))     # butter
    for k in range(6):                                                                                             # eggs
        cx = 1160 + k * 85
        d.ellipse(P(cx - 34, 450, cx + 34, 545), fill=(250, 240, 222), outline=OUT, width=L(3))
    shelf(580)
    # second shelf: a covered steel bowl, a tiffin, a bottle of water
    d.chord(P(420, 960, 720, 1140), 180, 360, fill=(196, 200, 210), outline=OUT, width=L(5))
    d.rectangle(P(420, 1045, 720, 1070), fill=(220, 224, 232), outline=OUT, width=L(4))
    d.rounded_rectangle(P(1900, 940, 2140, 1110), radius=L(18), fill=(120, 190, 220), outline=OUT, width=L(5))
    d.rectangle(P(1940, 915, 2100, 950), fill=(90, 150, 190), outline=OUT, width=L(4))
    d.rounded_rectangle(P(1130, 800, 1220, 1110), radius=L(26), fill=(170, 214, 240), outline=OUT, width=L(5))
    d.rectangle(P(1150, 760, 1200, 805), fill=(40, 90, 200), outline=OUT, width=L(4))
    shelf(1130)
    shelf(1700)                                                   # the fruits stand on this one
    # crisper drawers: clear plastic with vegetables inside
    for x0, x1 in ((300, 1280), (1320, PW - 300)):
        d.rounded_rectangle(P(x0, 1750, x1, 2000), radius=L(24), fill=(206, 226, 222), outline=OUT, width=L(5))
        rr = random.Random(x0)
        for _ in range(9):
            cx, cy = rr.uniform(x0 + 80, x1 - 80), rr.uniform(1830, 1900)
            col = rr.choice(((90, 160, 70), (230, 120, 40), (200, 40, 40), (120, 180, 80)))
            d.ellipse(P(cx - 60, cy - 40, cx + 60, cy + 40), fill=col)
        d.rectangle(P(x0 + 10, 1760, x1 - 10, 2000), fill=None, outline=(240, 248, 248), width=L(3))
        d.rounded_rectangle(P((x0 + x1) / 2 - 120, 1770, (x0 + x1) / 2 + 120, 1806), radius=L(16),
                            fill=(236, 244, 244), outline=OUT, width=L(4))                     # drawer handle
    for _ in range(40):                                                                         # frost specks
        x, y = rnd.uniform(330, PW - 330), rnd.uniform(140, 300)
        d.ellipse(P(x - 6, y - 6, x + 6, y + 6), fill=(255, 255, 255))

def _night_sky(d, im, ps, top=(16, 26, 62), bottom=(54, 72, 120), y1=1100):
    _sky(d, im.width, ps, [(0, top), (y1, bottom)])


def _rooftop(im, d, P, L, PW, ps, rnd):
    """A rooftop terrace at night: moon and stars, houses with lit windows behind, the terrace wall with damp
    patches, a clothes line with a dupatta, a potted plant, a steel bucket and a water tank."""
    _night_sky(d, im, ps)
    d.ellipse(P(1900, 120, 2040, 260), fill=(250, 250, 240))                                    # moon
    for _ in range(50):
        x, y = rnd.uniform(0, PW), rnd.uniform(20, 600)
        d.ellipse(P(x - 4, y - 4, x + 4, y + 4), fill=(240, 240, 255))
    x = 0
    while x < PW:                                                                               # houses behind
        w, h = rnd.uniform(220, 380), rnd.uniform(380, 760)
        col = rnd.choice(((40, 52, 86), (52, 60, 96), (34, 44, 74)))
        d.rectangle(P(x, 1100 - h, x + w, 1100), fill=col)
        for wy in range(int(1100 - h + 60), 1060, 120):
            for wx in range(int(x + 40), int(x + w - 60), 110):
                if rnd.random() < 0.55:
                    d.rectangle(P(wx, wy, wx + 50, wy + 60), fill=(250, 210, 110))
        x += w + rnd.uniform(10, 40)
    d.rectangle(P(0, 1050, PW, 1460), fill=(222, 170, 126))                                     # terrace wall
    d.rectangle(P(0, 1030, PW, 1060), fill=(236, 190, 146), outline=OUT, width=L(5))
    for _ in range(14):                                                                         # damp patches
        x, y = rnd.uniform(0, PW), rnd.uniform(1100, 1420)
        d.ellipse(P(x - 70, y - 30, x + 70, y + 30), fill=(206, 152, 110))
    _ground(d, im, ps, 1460, (196, 150, 112), (170, 124, 90))                                   # terrace floor
    d.line(P(0, 1460, PW, 1460), fill=OUT, width=L(6))
    d.line(P(0, 260, 900, 300), fill=(60, 60, 60), width=L(4))                                  # clothes line
    d.polygon([tuple(P(250, 270)), tuple(P(380, 276)), tuple(P(400, 640)), tuple(P(230, 620))], fill=(236, 110, 150))
    d.rectangle(P(560, 280, 700, 520), fill=(240, 240, 230), outline=OUT, width=L(3))
    d.rectangle(P(80, 0, 130, 1460), fill=(200, 150, 110), outline=OUT, width=L(4))             # a pillar
    d.polygon([tuple(P(340, 1440)), tuple(P(520, 1440)), tuple(P(490, 1640)), tuple(P(370, 1640))],
              fill=(200, 100, 50), outline=OUT)                                                 # plant pot
    for a in range(-70, 80, 18):
        d.line(P(430, 1440, 430 + 200 * math.sin(math.radians(a)), 1440 - 240 * math.cos(math.radians(a))),
               fill=(70, 140, 70), width=L(14))
    d.polygon([tuple(P(600, 1520)), tuple(P(740, 1520)), tuple(P(720, 1660)), tuple(P(620, 1660))],
              fill=(180, 186, 196), outline=OUT)                                                # bucket
    d.rounded_rectangle(P(2150, 820, 2500, 1100), radius=L(40), fill=(40, 40, 46), outline=OUT, width=L(5))   # tank


FIRE_X = 1300                         # where the bonfire burns in flat_bonfire (picture units)


def _bonfire(im, d, P, L, PW, ps, rnd):
    """A village lane at night in winter: lime-washed houses, a little shop with a string of bulbs and jars of
    sweets, a motorbike parked, a street lamp, a dusty ground; the bonfire burns in the middle (see animate)."""
    _night_sky(d, im, ps, (14, 22, 52), (40, 52, 92), 700)
    for x0, x1, h, col in ((0, 700, 700, (226, 196, 150)), (700, 1150, 560, (214, 178, 132)),
                           (1500, 2000, 620, (230, 202, 160)), (2000, PW, 760, (208, 172, 128))):
        d.rectangle(P(x0, 1250 - h, x1, 1250), fill=col, outline=OUT, width=L(4))
        d.rectangle(P(x0 + 60, 1250 - h + 120, x0 + 200, 1250 - h + 260), fill=(250, 200, 100), outline=OUT, width=L(4))
    d.rectangle(P(1150, 760, 1500, 1250), fill=(120, 70, 40), outline=OUT, width=L(5))          # shop
    d.polygon([tuple(P(1110, 760)), tuple(P(1540, 760)), tuple(P(1500, 680)), tuple(P(1150, 680))], fill=(200, 80, 40),
              outline=OUT)
    for k in range(6):                                                                          # jars of sweets
        x = 1180 + k * 52
        d.rounded_rectangle(P(x, 1100, x + 40, 1170), radius=L(8), fill=(250, 170, 60), outline=OUT, width=L(3))
    d.rectangle(P(1150, 1170, 1500, 1250), fill=(150, 96, 56), outline=OUT, width=L(4))
    d.line(P(1100, 790, 1560, 800), fill=(60, 50, 40), width=L(3))                              # bulb string
    for k in range(9):
        x = 1110 + k * 55
        d.ellipse(P(x - 12, 792, x + 12, 820), fill=(255, 220, 120))
    d.rectangle(P(2300, 400, 2320, 1250), fill=(70, 70, 76))                                    # street lamp
    d.polygon([tuple(P(2250, 400)), tuple(P(2370, 400)), tuple(P(2340, 440)), tuple(P(2280, 440))], fill=(70, 70, 76))
    d.ellipse(P(2280, 430, 2340, 470), fill=(255, 230, 150))
    bx = 1850                                                                                   # motorbike
    for wx in (bx, bx + 300):
        d.ellipse(P(wx - 70, 1130, wx + 70, 1270), fill=(30, 30, 34), outline=OUT, width=L(4))
    d.polygon([tuple(P(bx, 1180)), tuple(P(bx + 300, 1180)), tuple(P(bx + 230, 1100)), tuple(P(bx + 60, 1100))],
              fill=(40, 40, 46), outline=OUT)
    _ground(d, im, ps, 1250, (150, 108, 70), (118, 80, 50))                                     # dusty ground
    d.line(P(0, 1250, PW, 1250), fill=OUT, width=L(5))
    for _ in range(60):
        x, y = rnd.uniform(0, PW), rnd.uniform(1270, 1900)
        d.ellipse(P(x - 6, y - 3, x + 6, y + 3), fill=(130, 92, 60))


def _bonfire_animate(d, t, px, s, visible):
    """The bonfire: logs, flickering flames in three layers, rising sparks, and a warm glow on the ground."""
    X, Y = FIRE_X, 1780
    if not visible(X, 600):
        return
    cx, cy = px(X, Y)
    for r, a_ in ((520, 50), (360, 70), (220, 90)):                                              # warm glow
        d.ellipse([cx - r * s, cy - r * 0.45 * s, cx + r * s, cy + r * 0.45 * s], fill=(255, 150, 60, a_))
    for ang in (-25, 25, 0):                                                                    # logs
        a = math.radians(ang)
        dx, dy = 170 * math.cos(a) * s, 30 * math.sin(a) * s
        d.line([(cx - dx, cy + 20 * s - dy), (cx + dx, cy + 20 * s + dy)], fill=(90, 56, 30, 255), width=max(2, round(36 * s)))
    for layer, (col, scale) in enumerate((((240, 80, 30), 1.0), ((255, 150, 40), 0.72), ((255, 230, 120), 0.42))):
        pts = []
        n = 9
        for i in range(n + 1):
            u = i / n
            x = (u - 0.5) * 300 * scale
            h = (330 * scale) * (0.35 + 0.65 * math.sin(math.pi * u)) * (0.8 + 0.25 * math.sin(t * 9 + i * 1.7 + layer))
            pts.append((cx + x * s, cy - h * s))
        pts += [(cx + 150 * scale * s, cy + 10 * s), (cx - 150 * scale * s, cy + 10 * s)]
        d.polygon(pts, fill=col + (255,))
    for k in range(8):                                                                          # sparks
        u = (t * 0.7 + k / 8) % 1.0
        x = cx + (60 * math.sin(k * 2.3 + t * 2) + (k - 4) * 14) * s
        y = cy - (300 + 500 * u) * s
        r = 6 * s * (1 - u)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 200, 90, int(255 * (1 - u))))


def _wine_shop(im, d, P, L, PW, ps, rnd):
    """A dusty roadside by a liquor shop in the afternoon: the shop's grille counter with bottles on the shelves and
    a red-and-yellow 'WINE SHOP' board, a brick wall, parked bikes, a tree, a dirt ground."""
    _sky(d, im.width, ps, [(0, (150, 200, 236)), (700, (226, 236, 240))])
    d.rectangle(P(0, 380, PW, 1240), fill=(222, 206, 178))                                    # building wall
    d.rectangle(P(700, 300, 1900, 470), fill=(214, 40, 36), outline=OUT, width=L(6))          # shop board
    d.rectangle(P(720, 320, 1880, 450), fill=(250, 214, 60))
    _text(d, P, ps, 1300, 385, "WINE SHOP", 96, (190, 30, 30))
    d.rectangle(P(700, 470, 1900, 1240), fill=(60, 50, 46), outline=OUT, width=L(6))          # shop inside
    for y in (560, 720, 880):                                                                # shelves of bottles
        d.rectangle(P(740, y + 120, 1860, y + 134), fill=(120, 90, 60))
        x = 760
        while x < 1840:
            h = rnd.uniform(80, 120)
            col = rnd.choice(((150, 80, 30), (60, 120, 60), (200, 160, 60), (40, 40, 44), (190, 60, 50)))
            d.rounded_rectangle(P(x, y + 120 - h, x + 34, y + 120), radius=L(6), fill=col)
            x += rnd.uniform(46, 70)
    for x in range(720, 1900, 56):                                                           # the grille
        d.line(P(x, 470, x, 1100), fill=(150, 150, 156), width=L(6))
    d.rectangle(P(700, 1040, 1900, 1240), fill=(90, 120, 160), outline=OUT, width=L(5))       # counter
    for x0 in (0, 2050):                                                                     # brick walls
        d.rectangle(P(x0, 820, x0 + 550, 1240), fill=(176, 96, 64), outline=OUT, width=L(4))
        for y in range(840, 1240, 40):
            off = 0 if (y // 40) % 2 else 40
            for xx in range(int(x0 + off), int(x0 + 550), 80):
                d.rectangle(P(xx, y, xx + 76, y + 36), outline=(140, 70, 46), width=L(2))
    d.rectangle(P(2300, 200, 2360, 820), fill=(110, 76, 50))                                 # tree
    for dx, dy, r in ((0, 160, 220), (-160, 260, 180), (150, 260, 190)):
        d.ellipse(P(2330 + dx - r, dy - r, 2330 + dx + r, dy + r), fill=(90, 150, 70), outline=OUT, width=L(4))
    for bx in (180, 2120):                                                                   # parked bikes
        for wx in (bx, bx + 240):
            d.ellipse(P(wx - 60, 1130, wx + 60, 1250), fill=(36, 36, 40), outline=OUT, width=L(4))
        d.polygon([tuple(P(bx, 1170)), tuple(P(bx + 240, 1170)), tuple(P(bx + 190, 1100)), tuple(P(bx + 40, 1100))],
                  fill=(170, 40, 40), outline=OUT)
    _ground(d, im, ps, 1240, (206, 176, 136), (176, 146, 108))                               # dirt ground
    d.line(P(0, 1240, PW, 1240), fill=OUT, width=L(5))
    for _ in range(80):
        x, y = rnd.uniform(0, PW), rnd.uniform(1260, 1900)
        d.ellipse(P(x - 7, y - 4, x + 7, y + 4), fill=(160, 130, 96))


ROAD_VX, ROAD_VY = 1300, 860          # the vanishing point of flat_road (picture units)


def _road_edge(side, y, PW):
    u = (y - ROAD_VY) / (1920 - ROAD_VY)
    return ROAD_VX + side * (30 + u * PW * 0.36)


def _road(im, d, P, L, PW, ps, rnd):
    """A straight city-outskirts road running to the horizon: blue sky, a line of trees and a boundary wall on both
    sides, footpaths with black-and-white kerbs, street lamps, a dashed centre line. Clouds, swaying trees, birds and
    traffic are drawn in _road_animate."""
    _sky(d, im.width, ps, [(0, (70, 150, 236)), (500, (130, 196, 246)), (ROAD_VY, (214, 236, 250))])
    vx, vy = ROAD_VX, ROAD_VY

    def poly(pts, fill, w=0):
        d.polygon([tuple(P(*p)) for p in pts], fill=fill, outline=OUT if w else None, width=L(w) if w else 0)
    sx, sy = 2050, 260                                                                       # the sun and its glow
    for r, col in ((260, (236, 244, 250)), (170, (250, 248, 226)), (95, (255, 246, 196))):
        d.ellipse(P(sx - r, sy - r, sx + r, sy + r), fill=col)
    for i, (h, col) in enumerate(((150, (170, 196, 214)), (90, (150, 180, 170)))):         # far hills
        pts = [tuple(P(0, vy))]
        for x in range(0, PW + 100, 100):
            pts.append(tuple(P(x, vy - h * (0.6 + 0.4 * math.sin(x / (260 + 90 * i) + i)))))
        pts.append(tuple(P(PW, vy)))
        d.polygon(pts, fill=col)
    x = 0                                                                                    # a hazy skyline
    while x < PW:
        w, h = rnd.uniform(40, 90), rnd.uniform(40, 150)
        if abs(x - vx) > 160:
            d.rectangle(P(x, vy - h, x + w, vy), fill=(176, 194, 210))
        x += w + rnd.uniform(10, 50)
    d.rectangle(P(0, vy - 6, PW, 1920), fill=(150, 176, 96))                                  # ground
    for side in (-1, 1):                                                                     # a low railing far off
        for i in range(30):
            u = (i / 30) ** 1.6
            y = vy + 4 + u * (1100 - vy)
            k = 0.05 + 0.95 * (y - vy) / (1920 - vy)
            x = _road_edge(side, y, PW) + side * (1150 * k + 60)
            d.rectangle(P(x - 4 * k, y - 120 * k, x + 4 * k, y), fill=(200, 200, 206))
        d.line([tuple(P(_road_edge(side, vy + 4, PW) + side * 64, vy - 2)),
                tuple(P(_road_edge(side, 1100, PW) + side * (1150 * (0.05 + 0.95 * (1100 - vy) / (1920 - vy)) + 60),
                        1100 - 110 * (0.05 + 0.95 * (1100 - vy) / (1920 - vy))))], fill=(200, 200, 206), width=L(4))
    for side in (-1, 1):                                                                     # footpaths and kerbs
        e_far, e_near = _road_edge(side, vy, PW), _road_edge(side, 1920, PW)
        poly([(e_far, vy), (e_far + side * 70, vy), (e_near + side * 560, 1920), (e_near, 1920)], (196, 190, 180))
        n = 26
        for i in range(n):                                                                   # kerb stones
            y0 = vy + (1920 - vy) * (i / n) ** 1.6
            y1 = vy + (1920 - vy) * ((i + 1) / n) ** 1.6
            x0, x1 = _road_edge(side, y0, PW), _road_edge(side, y1, PW)
            wd0, wd1 = 6 + 70 * (y0 - vy) / (1920 - vy), 6 + 70 * (y1 - vy) / (1920 - vy)
            poly([(x0, y0), (x0 + side * wd0, y0), (x1 + side * wd1, y1), (x1, y1)],
                 (30, 30, 34) if i % 2 else (246, 246, 240))
    for i in range(40):                                                                      # the road: lighter far
        y0 = vy + (1920 - vy) * (i / 40) ** 1.4
        y1 = vy + (1920 - vy) * ((i + 1) / 40) ** 1.4
        c = int(132 - 44 * (i / 40))
        poly([(_road_edge(-1, y0, PW), y0), (_road_edge(1, y0, PW), y0), (_road_edge(1, y1, PW), y1),
              (_road_edge(-1, y1, PW), y1)], (c, c + 4, c + 12))
    for i in range(14):                                                                      # road texture
        y = vy + (1920 - vy) * (i / 14) ** 1.5
        d.line(P(_road_edge(-1, y, PW) + 20, y, _road_edge(1, y, PW) - 20, y), fill=(100, 104, 112), width=L(2))
    y = vy + 4                                                                                # centre dashes
    while y < 1920:
        u = (y - vy) / (1920 - vy)
        ln_, gap, w = 18 + 240 * u, 14 + 190 * u, 3 + 22 * u
        poly([(vx - w / 2, y), (vx + w / 2, y), (vx + w * 0.6, min(1920, y + ln_)), (vx - w * 0.6, min(1920, y + ln_))],
             (246, 246, 240))
        y += ln_ + gap
    for side in (-1, 1):                                                                     # hedges on the verges
        for i in range(16, -1, -1):
            u = (i / 16) ** 1.7
            y = vy + 8 + u * (1880 - vy)
            k = 0.06 + 0.95 * (y - vy) / (1920 - vy)
            x = _road_edge(side, y, PW) + side * (70 + 330 * k)
            for dx, r, col in ((-110, 120, (70, 140, 64)), (0, 150, (86, 156, 74)), (110, 120, (64, 132, 58))):
                d.ellipse(P(x + dx * k - r * k, y - 2 * r * k, x + dx * k + r * k, y), fill=col)
            if i % 3 == 0 and k > 0.3:                                                       # flowers in the hedge
                for fx_, fy_ in ((-40, -110), (30, -140), (60, -80)):
                    d.ellipse(P(x + fx_ * k - 10 * k, y + fy_ * k - 10 * k, x + fx_ * k + 10 * k, y + fy_ * k + 10 * k),
                              fill=rnd.choice(((250, 90, 120), (255, 214, 60), (255, 255, 255))))
    for side in (-1, 1):                                                                     # electric poles, wires
        tops = []
        for i in range(6):
            u = (i / 6) ** 1.6
            yb = vy + 20 + u * (1400 - vy)
            k = 0.12 + 0.9 * (yb - vy) / (1920 - vy)
            x = _road_edge(side, yb, PW) + side * (300 + 380 * k)
            d.rectangle(P(x - 7 * k, yb - 900 * k, x + 7 * k, yb), fill=(110, 96, 84))
            d.rectangle(P(x - 70 * k, yb - 880 * k, x + 70 * k, yb - 866 * k), fill=(110, 96, 84))
            tops.append((x, yb - 870 * k))
        for (xa, ya), (xb, yb_) in zip(tops, tops[1:]):
            for dy in (0, 26):
                d.line([tuple(P(xa, ya + dy)), tuple(P((xa + xb) / 2, (ya + yb_) / 2 + dy + 30)), tuple(P(xb, yb_ + dy))],
                       fill=(60, 60, 66), width=L(2))
    for side in (-1, 1):                                                                     # street lamps
        for i in range(5):
            u = (i / 5) ** 1.7
            yb = vy + 30 + u * (1500 - vy)
            k = 0.15 + 0.9 * (yb - vy) / (1920 - vy)
            x = _road_edge(side, yb, PW) + side * 130 * k
            d.rectangle(P(x - 6 * k, yb - 520 * k, x + 6 * k, yb), fill=(120, 126, 136))
            d.line(P(x, yb - 520 * k, x - side * 90 * k, yb - 540 * k), fill=(120, 126, 136), width=L(max(1, 8 * k)))
            d.ellipse(P(x - side * 90 * k - 22 * k, yb - 552 * k, x - side * 90 * k + 22 * k, yb - 530 * k),
                      fill=(240, 240, 230))


def _road_trees():
    out = []
    for side in (-1, 1):
        for i in range(9, -1, -1):
            u = (i / 9) ** 1.8
            y = ROAD_VY + 10 + u * (1350 - ROAD_VY)
            k = 0.1 + 0.95 * (y - ROAD_VY) / (1920 - ROAD_VY)
            out.append((side, y, k))
    return out


def _road_animate(d, t, px, s, visible, x0, vw, PW, birds):
    """flat_road: clouds drift, the trees sway in the breeze, an auto-rickshaw drives away up the road and a car comes
    toward us in the other lane, birds fly over."""
    for j, (X, Y, sp, sc_) in enumerate(((300, 260, 14, 1.0), (900, 420, 9, 1.3), (1500, 330, 12, 0.9),
                                         (2100, 480, 10, 1.1), (2700, 300, 11, 1.2), (3300, 520, 8, 0.8))):
        Xc = (X + t * sp) % (PW + 800) - 400                                               # clouds
        if visible(Xc, 500):
            cx, cy = px(Xc, Y)
            for dx, dy, r in ((-110, 10, 80), (0, -30, 110), (110, 10, 85), (40, 30, 80), (-50, 30, 70)):
                r_ = r * sc_ * s
                d.ellipse([cx + dx * sc_ * s - r_, cy + dy * sc_ * s - r_, cx + dx * sc_ * s + r_, cy + dy * sc_ * s + r_],
                          fill=(255, 255, 255, 245))
    for side, y, k in _road_trees():                                                       # trees, swaying
        x = _road_edge(side, y, PW) + side * (260 + 300 * k)
        if not visible(x, 600):
            continue
        sway = 10 * k * math.sin(t * 1.6 + y * 0.01)
        sx_, sy_ = px(x - side * 120 * k, y + 10 * k)                                       # the tree's shadow
        d.ellipse([sx_ - 260 * k * s, sy_ - 40 * k * s, sx_ + 260 * k * s, sy_ + 40 * k * s], fill=(30, 50, 20, 60))
        tb, tt = px(x, y), px(x + sway * 0.3, y - 330 * k * 1.6)
        d.line([tb, tt], fill=(110, 74, 44, 255), width=max(1, round(30 * k * s)))
        for dx, dy, r, col in ((0, -680, 190, (84, 150, 70)), (-150, -560, 150, (70, 136, 60)),
                               (150, -560, 155, (78, 146, 66)), (0, -520, 170, (92, 160, 76))):
            cx, cy = px(x + (dx + sway * (1.4 if dy < -600 else 1.0)) * 1 * k / max(k, 1e-6) * k, y + dy * k)
            r_ = r * k * s
            d.ellipse([cx - r_, cy - r_ * 0.9, cx + r_, cy + r_ * 0.9], fill=col + (255,), outline=OUT + (255,),
                      width=max(1, round(4 * k * s)))
    u = (t * 0.09) % 1.0                                                                     # an auto, driving away
    y = 1320 - (1320 - ROAD_VY - 20) * u
    k = 0.08 + 0.9 * (y - ROAD_VY) / (1920 - ROAD_VY)
    x = ROAD_VX - 0.25 * (ROAD_VX - _road_edge(-1, y, PW))
    if visible(x, 400):
        cx, cy = px(x, y)
        w, h = 200 * k * s, 210 * k * s
        d.rounded_rectangle([cx - w / 2, cy - h, cx + w / 2, cy - h * 0.25], radius=30 * k * s, fill=(40, 40, 44, 255),
                            outline=OUT + (255,), width=max(1, round(4 * k * s)))
        d.rectangle([cx - w / 2, cy - h * 0.35, cx + w / 2, cy - h * 0.05], fill=(250, 200, 40, 255), outline=OUT + (255,))
        for wx in (-w * 0.35, w * 0.35):
            d.ellipse([cx + wx - 22 * k * s, cy - 30 * k * s, cx + wx + 22 * k * s, cy + 14 * k * s], fill=(24, 24, 26, 255))
        d.rectangle([cx - w * 0.3, cy - h * 0.8, cx + w * 0.3, cy - h * 0.5], fill=(200, 60, 40, 255))
    u = (t * 0.07 + 0.5) % 1.0                                                               # a car, coming toward us
    y = ROAD_VY + 20 + (1300 - ROAD_VY) * u * u
    k = 0.08 + 0.9 * (y - ROAD_VY) / (1920 - ROAD_VY)
    x = ROAD_VX + 0.3 * (_road_edge(1, y, PW) - ROAD_VX)
    if visible(x, 400) and u < 0.97:
        cx, cy = px(x, y)
        w, h = 300 * k * s, 200 * k * s
        d.rounded_rectangle([cx - w / 2, cy - h, cx + w / 2, cy], radius=26 * k * s, fill=(214, 50, 44, 255),
                            outline=OUT + (255,), width=max(1, round(4 * k * s)))
        d.rectangle([cx - w * 0.38, cy - h * 0.92, cx + w * 0.38, cy - h * 0.55], fill=(170, 210, 236, 255))
        for hx in (-w * 0.34, w * 0.34):
            d.ellipse([cx + hx - 18 * k * s, cy - h * 0.38, cx + hx + 18 * k * s, cy - h * 0.18], fill=(255, 246, 200, 255))
    for j in range(2):                                                                       # cloud shadows
        X = (t * 22 + j * 1500) % (PW + 1400) - 700
        cx, cy = px(X, 1500 + 160 * j)
        r = 520 * s
        d.ellipse([cx - r, cy - r * 0.18, cx + r, cy + r * 0.18], fill=(20, 30, 40, 34))
    for side, y, k in _road_trees():                                                       # falling leaves
        if k < 0.45:
            continue
        x = _road_edge(side, y, PW) + side * (260 + 300 * k)
        for q in range(3):
            uu = (t * 0.35 + q / 3 + y * 0.001) % 1.0
            lx, ly = px(x + (q - 1) * 120 * k + 50 * k * math.sin(t * 2 + q), y - 600 * k + 650 * k * uu)
            r = 9 * k * s
            d.ellipse([lx - r, ly - r * 0.5, lx + r, ly + r * 0.5], fill=(120, 170, 70, int(255 * (1 - uu))))
    u = (t * 0.06 + 0.25) % 1.0                                                              # a cyclist on the footpath
    y = 1650 - (1650 - ROAD_VY - 30) * u
    k = 0.08 + 0.9 * (y - ROAD_VY) / (1920 - ROAD_VY)
    x = _road_edge(1, y, PW) + 60 * k
    if visible(x, 300):
        cx, cy = px(x, y)
        q = k * s
        for wx in (-60, 60):
            d.ellipse([cx + wx * q - 34 * q, cy - 68 * q, cx + wx * q + 34 * q, cy], outline=(30, 30, 34, 255),
                      width=max(1, round(6 * q)))
        d.line([(cx - 60 * q, cy - 34 * q), (cx, cy - 90 * q), (cx + 60 * q, cy - 34 * q)], fill=(40, 120, 200, 255),
               width=max(1, round(7 * q)))
        d.rectangle([cx - 18 * q, cy - 220 * q, cx + 18 * q, cy - 110 * q], fill=(230, 120, 40, 255))
        d.ellipse([cx - 22 * q, cy - 270 * q, cx + 22 * q, cy - 226 * q], fill=(230, 180, 140, 255))
        leg = 30 * q * math.sin(t * 9)
        d.line([(cx, cy - 110 * q), (cx + leg, cy - 50 * q)], fill=(40, 40, 60, 255), width=max(1, round(10 * q)))
    birds(d, x0, vw, t, px, s, 4, 300)


def _white(im, d, P, L, PW, ps, rnd):
    """Plain white, the classic stickman look: only a faint floor line."""
    d.rectangle(P(0, 0, PW, 1920), fill=(252, 252, 250))
    d.rectangle(P(0, 1700, PW, 1920), fill=(244, 244, 240))
    d.line(P(0, 1700, PW, 1700), fill=(206, 206, 200), width=L(4))


def _wobbly(d, P, L, pts, width=6, color=OUT):
    d.line([tuple(P(x, y)) for x, y in pts], fill=color, width=L(width), joint="curve")


def _doodle(im, d, P, L, PW, ps, rnd):
    """Doodle paper: notebook lines, hand-drawn hills, a sun, clouds, a tree and grass."""
    d.rectangle(P(0, 0, PW, 1920), fill=(253, 249, 236))
    for y in range(160, 1920, 90):                                   # notebook lines
        d.line(P(0, y, PW, y), fill=(214, 228, 244), width=L(3))
    d.line(P(150, 0, 150, 1920), fill=(244, 190, 190), width=L(3))   # margin
    # sun with rays
    cx, cy = 2250, 330
    d.ellipse(P(cx - 110, cy - 110, cx + 110, cy + 110), fill=(255, 226, 120), outline=OUT, width=L(6))
    for i in range(12):
        a = i * math.pi / 6
        _wobbly(d, P, L, [(cx + 150 * math.cos(a), cy + 150 * math.sin(a)), (cx + 215 * math.cos(a), cy + 215 * math.sin(a))])
    # hills
    for x0, w, h, col in ((-200, 1300, 380, (196, 230, 170)), (900, 1500, 300, (176, 220, 160)), (2000, 1000, 360, (196, 230, 170))):
        pts = [(x0 + w * i / 30, 1450 - h * math.sin(math.pi * i / 30) + 8 * math.sin(i * 1.7)) for i in range(31)]
        d.polygon([tuple(P(x, y)) for x, y in pts + [(x0 + w, 1460), (x0, 1460)]], fill=col)
        _wobbly(d, P, L, pts)
    # ground
    d.rectangle(P(0, 1450, PW, 1920), fill=(232, 244, 214))
    _wobbly(d, P, L, [(x, 1450 + 6 * math.sin(x / 70)) for x in range(0, PW + 40, 40)])
    for _ in range(90):                                              # grass ticks
        x, y = rnd.uniform(0, PW), rnd.uniform(1480, 1900)
        _wobbly(d, P, L, [(x - 10, y), (x, y - 26), (x + 8, y - 4), (x + 18, y - 22)], 4, (90, 150, 80))
    # tree and a flower or two
    for tx in (480, 1750):
        d.rectangle(P(tx - 22, 1100, tx + 22, 1460), fill=(196, 150, 104), outline=OUT, width=L(6))
        for dx, dy, r in ((-90, -40, 120), (90, -40, 120), (0, -130, 140), (0, 20, 120)):
            d.ellipse(P(tx + dx - r, 1080 + dy - r, tx + dx + r, 1080 + dy + r), fill=(150, 210, 120), outline=OUT,
                      width=L(6))
        for dx, dy, r in ((-90, -40, 114), (90, -40, 114), (0, -130, 134), (0, 20, 114)):
            d.ellipse(P(tx + dx - r, 1080 + dy - r, tx + dx + r, 1080 + dy + r), fill=(150, 210, 120))
    for fx_ in (900, 1300, 2300):
        d.line(P(fx_, 1500, fx_, 1420), fill=(90, 150, 80), width=L(6))
        for i in range(5):
            a = i * 2 * math.pi / 5
            d.ellipse(P(fx_ + 22 * math.cos(a) - 16, 1410 + 22 * math.sin(a) - 16, fx_ + 22 * math.cos(a) + 16,
                        1410 + 22 * math.sin(a) + 16), fill=(250, 150, 180), outline=OUT, width=L(3))
        d.ellipse(P(fx_ - 12, 1398, fx_ + 12, 1422), fill=(255, 220, 90), outline=OUT, width=L(3))


def _restaurant(im, d, P, L, PW, ps, rnd):
    """A cosy restaurant in the evening: warm wood-panelled walls, a big window with city lights outside, hanging
    pendant lamps, framed pictures, potted plants, back tables with other diners as dark silhouettes, a tiled floor."""
    g = ImageDraw.Draw(im, "RGBA")                                                           # for the soft glows
    _sky(d, im.width, ps, [(0, (120, 66, 40)), (700, (170, 100, 60)), (1240, (150, 86, 50))])   # warm wall
    for x in range(0, PW, 140):                                                              # wood panelling
        d.line(P(x, 760, x, 1240), fill=(120, 66, 38), width=L(4))
    d.rectangle(P(0, 740, PW, 770), fill=(96, 52, 30), outline=OUT, width=L(4))               # dado rail
    wx0, wx1 = 820, 1780                                                                     # the window
    d.rectangle(P(wx0 - 30, 160, wx1 + 30, 720), fill=(80, 50, 34), outline=OUT, width=L(6))
    d.rectangle(P(wx0, 190, wx1, 690), fill=(26, 30, 60))
    x = wx0
    while x < wx1:                                                                           # city outside at night
        w, h = rnd.uniform(60, 130), rnd.uniform(120, 380)
        d.rectangle(P(x, 690 - h, min(wx1, x + w), 690), fill=(44, 46, 80))
        for yy in range(int(700 - h), 680, 40):
            for xx in range(int(x + 12), int(min(wx1, x + w) - 14), 30):
                if rnd.random() < 0.45:
                    d.rectangle(P(xx, yy, xx + 12, yy + 16), fill=(250, 210, 120))
        x += w + 8
    for mx in ((wx0 + wx1) / 2,):
        d.rectangle(P(mx - 12, 190, mx + 12, 690), fill=(80, 50, 34))
    d.rectangle(P(wx0, 420, wx1, 436), fill=(80, 50, 34))
    for fx_, fy, fw, fh, col in ((180, 260, 300, 220, (60, 120, 110)), (2120, 240, 280, 300, (170, 60, 60))):  # pictures
        d.rectangle(P(fx_ - 20, fy - 20, fx_ + fw + 20, fy + fh + 20), fill=(214, 172, 90), outline=OUT, width=L(5))
        d.rectangle(P(fx_, fy, fx_ + fw, fy + fh), fill=col)
        d.ellipse(P(fx_ + fw * 0.3, fy + fh * 0.3, fx_ + fw * 0.7, fy + fh * 0.7), fill=_mix(col, 1.5))
    for lx in (420, 1300, 2180):                                                             # pendant lamps
        d.line(P(lx, 0, lx, 300), fill=(40, 30, 26), width=L(4))
        for r, a in ((260, 40), (170, 60), (100, 90)):
            g.ellipse(P(lx - r, 380 - r, lx + r, 380 + r), fill=(255, 210, 120, a))
        d.polygon([tuple(P(lx - 30, 300)), tuple(P(lx + 30, 300)), tuple(P(lx + 110, 380)), tuple(P(lx - 110, 380))],
                  fill=(40, 40, 46), outline=OUT)
        d.ellipse(P(lx - 50, 360, lx + 50, 410), fill=(255, 236, 170))
    for px_ in (90, 2500):                                                                   # potted plants
        d.polygon([tuple(P(px_ - 70, 1080)), tuple(P(px_ + 70, 1080)), tuple(P(px_ + 50, 1240)), tuple(P(px_ - 50, 1240))],
                  fill=(176, 96, 60), outline=OUT)
        for i in range(9):
            a = -math.pi / 2 + (i - 4) * 0.3
            d.ellipse(P(px_ + 220 * math.cos(a) - 60, 1080 + 260 * math.sin(a) - 30, px_ + 220 * math.cos(a) + 60,
                        1080 + 260 * math.sin(a) + 30), fill=(70, 140, 70), outline=OUT, width=L(3))
    for tx in (520, 2000):                                                                   # back tables + diners
        for sx in (-170, 170):
            hx = tx + sx
            d.ellipse(P(hx - 60, 820, hx + 60, 940), fill=(70, 40, 30))
            d.rounded_rectangle(P(hx - 95, 930, hx + 95, 1130), radius=L(50), fill=(70, 40, 30))
        d.rectangle(P(tx - 220, 1040, tx + 220, 1070), fill=(250, 246, 236), outline=OUT, width=L(4))
        d.polygon([tuple(P(tx - 220, 1070)), tuple(P(tx + 220, 1070)), tuple(P(tx + 200, 1160)), tuple(P(tx - 200, 1160))],
                  fill=(236, 230, 216), outline=OUT)
        d.rectangle(P(tx - 10, 1160, tx + 10, 1240), fill=(60, 40, 30))
        d.rectangle(P(tx - 14, 990, tx + 14, 1040), fill=(250, 220, 150))                   # candle glow
        g.ellipse(P(tx - 40, 950, tx + 40, 1010), fill=(255, 220, 120, 80))
    tile = 120                                                                               # chequered floor
    _ground(d, im, ps, 1240, (110, 70, 50), (80, 50, 36))
    for i, y in enumerate(range(1240, 1920, tile)):
        for j, x in enumerate(range(-tile, PW + tile, tile)):
            if (i + j) % 2:
                d.rectangle(P(x, y, x + tile, y + tile), fill=(140, 96, 70))
    d.line(P(0, 1240, PW, 1240), fill=OUT, width=L(5))


def _rooftop_day(im, d, P, L, PW, ps, rnd):
    """A flat rooftop in a crowded mohalla on a sunny day: blue sky and clouds, the tops of the neighbours' houses
    with water tanks, dish antennas and a clothes line, a TV antenna, potted plants. The parapet wall in front of
    whoever stands here is drawn over them (flat._parapet)."""
    _sky(d, im.width, ps, [(0, (70, 160, 236)), (700, (150, 206, 246)), (1000, (214, 236, 250))])
    for cx_, cy_, r in ((420, 260, 80), (1700, 200, 95), (2350, 330, 70)):                      # clouds
        for dx, dy, rr in ((-r, 20, r * 0.8), (0, 0, r), (r, 20, r * 0.8), (r * 0.5, -r * 0.4, r * 0.7)):
            d.ellipse(P(cx_ + dx - rr, cy_ + dy - rr, cx_ + dx + rr, cy_ + dy + rr), fill=(255, 255, 255))
    x = -50                                                                                  # neighbours' houses
    while x < PW:
        w, top = rnd.uniform(300, 480), rnd.uniform(930, 1080)
        col = rnd.choice([(240, 200, 150), (214, 170, 160), (190, 210, 180), (230, 220, 190), (200, 190, 220)])
        d.rectangle(P(x, top, x + w, 1240), fill=col, outline=OUT, width=L(4))
        d.rectangle(P(x - 10, top - 30, x + w + 10, top), fill=_mix(col, 0.85), outline=OUT, width=L(4))
        for wy in range(int(top + 60), 1180, 140):
            for wx in range(int(x + 40), int(x + w - 80), 120):
                d.rectangle(P(wx, wy, wx + 60, wy + 80), fill=(90, 120, 150), outline=OUT, width=L(3))
        r_ = rnd.random()
        if r_ < 0.45:                                                                        # black water tank
            tx = x + rnd.uniform(40, w - 150)
            d.rounded_rectangle(P(tx, top - 170, tx + 110, top - 30), radius=L(18), fill=(40, 40, 44), outline=OUT, width=L(3))
            for yy in (top - 140, top - 100, top - 60):
                d.line(P(tx, yy, tx + 110, yy), fill=(70, 70, 76), width=L(3))
        elif r_ < 0.7:                                                                       # dish antenna
            tx = x + rnd.uniform(60, w - 100)
            d.line(P(tx, top - 30, tx, top - 110), fill=(120, 120, 126), width=L(5))
            d.ellipse(P(tx - 50, top - 170, tx + 40, top - 90), fill=(236, 236, 240), outline=OUT, width=L(3))
        x += w + rnd.uniform(-20, 30)
    d.line(P(300, 1060, 1100, 1090), fill=(80, 80, 86), width=L(3))                         # clothes line
    for i, cx_ in enumerate(range(360, 1080, 150)):
        col = ((220, 60, 60), (60, 120, 220), (250, 210, 70), (90, 170, 90), (230, 130, 200))[i % 5]
        y_ = 1065 + (cx_ - 300) * 30 / 800
        d.rectangle(P(cx_, y_, cx_ + 90, y_ + 120), fill=col, outline=OUT, width=L(3))
    d.line(P(2100, 760, 2100, 1240), fill=(110, 110, 116), width=L(6))                       # TV antenna
    for i in range(4):
        d.line(P(2030 + 10 * i, 800 + 40 * i, 2170 - 10 * i, 800 + 40 * i), fill=(110, 110, 116), width=L(4))
    _ground(d, im, ps, 1240, (196, 186, 170), (170, 160, 146))                                # roof floor
    d.line(P(0, 1240, PW, 1240), fill=OUT, width=L(5))
    for px_ in (160, 2420):                                                                  # potted plants
        d.polygon([tuple(P(px_ - 60, 1180)), tuple(P(px_ + 60, 1180)), tuple(P(px_ + 45, 1300)), tuple(P(px_ - 45, 1300))],
                  fill=(186, 96, 56), outline=OUT)
        for i in range(7):
            a = -math.pi / 2 + (i - 3) * 0.35
            d.ellipse(P(px_ + 150 * math.cos(a) - 45, 1180 + 170 * math.sin(a) - 22, px_ + 150 * math.cos(a) + 45,
                        1180 + 170 * math.sin(a) + 22), fill=(80, 150, 70), outline=OUT, width=L(3))


def _moon_field(im, d, P, L, PW, ps, rnd):
    """An open field far from town on a full-moon night: deep blue sky with stars, a huge glowing moon, a bare
    twisted tree, far hills, dry grass catching the moonlight."""
    _sky(d, im.width, ps, [(0, (10, 22, 60)), (600, (30, 60, 120)), (1100, (70, 100, 150))])
    for _ in range(140):                                                                     # stars
        x, y, r = rnd.uniform(0, PW), rnd.uniform(0, 900), rnd.uniform(2, 5)
        d.ellipse(P(x - r, y - r, x + r, y + r), fill=(230, 236, 255))
    g = ImageDraw.Draw(im, "RGBA")
    mx, my = 1650, 330                                                                       # the moon and its glow
    for r, a in ((520, 30), (400, 45), (300, 70)):
        g.ellipse(P(mx - r, my - r, mx + r, my + r), fill=(200, 220, 255, a))
    d.ellipse(P(mx - 230, my - 230, mx + 230, my + 230), fill=(246, 246, 236))
    for cx_, cy_, r in ((-70, -40, 50), (60, 50, 36), (-20, 110, 28), (100, -90, 24)):        # craters
        g.ellipse(P(mx + cx_ - r, my + cy_ - r, mx + cx_ + r, my + cy_ + r), fill=(200, 200, 196, 120))
    for i, (h, col) in enumerate(((160, (40, 56, 90)), (90, (52, 66, 88)))):               # far hills
        pts = [tuple(P(0, 1160))]
        for x in range(0, PW + 100, 100):
            pts.append(tuple(P(x, 1160 - h * (0.6 + 0.4 * math.sin(x / (300 + 120 * i) + i)))))
        pts.append(tuple(P(PW, 1160)))
        d.polygon(pts, fill=col)
    tx = 520                                                                                 # bare twisted tree
    d.polygon([tuple(P(tx - 50, 1180)), tuple(P(tx + 50, 1180)), tuple(P(tx + 25, 700)), tuple(P(tx - 30, 700))], fill=(26, 22, 30))
    def branch(x, y, ang, ln, w, depth):
        if depth == 0 or ln < 20:
            return
        x2, y2 = x + ln * math.cos(ang), y - ln * math.sin(ang)
        d.line(P(x, y, x2, y2), fill=(26, 22, 30), width=L(w))
        for da in (-0.5, 0.45):
            branch(x2, y2, ang + da + rnd.uniform(-0.2, 0.2), ln * 0.68, max(2, w * 0.65), depth - 1)
    for a0 in (1.2, 1.9, 1.55):
        branch(tx, 720, a0, 260, 26, 6)
    _ground(d, im, ps, 1160, (92, 84, 70), (60, 52, 44))                                     # dry field
    for _ in range(900):                                                                     # grass blades
        x, y = rnd.uniform(0, PW), rnd.uniform(1160, 1920)
        h = 18 + (y - 1160) * 0.06
        col = rnd.choice(((150, 136, 104), (120, 108, 84), (176, 160, 120)))
        d.line(P(x, y, x + rnd.uniform(-8, 8), y - h), fill=col, width=L(2))


def _tubewell_night(im, d, P, L, PW, ps, rnd):
    """Fields outside the village on a full-moon night: a deep blue sky with stars, a small bright moon, a dark
    tree line far off, green crop rows catching the moonlight, an electric pole, a leafy branch hanging in at the
    top and a dirt patch in front (the concrete tubewell they sit on is drawn with the people)."""
    _sky(d, im.width, ps, [(0, (8, 18, 52)), (700, (24, 48, 100)), (1080, (52, 80, 128))])
    for _ in range(120):                                                                     # stars
        x, y, r = rnd.uniform(0, PW), rnd.uniform(0, 850), rnd.uniform(1.5, 4)
        d.ellipse(P(x - r, y - r, x + r, y + r), fill=(226, 232, 255))
    g = ImageDraw.Draw(im, "RGBA")
    mx, my = 1540, 560                                                                       # the moon
    for r, a in ((260, 26), (190, 44), (140, 70)):
        g.ellipse(P(mx - r, my - r, mx + r, my + r), fill=(210, 226, 255, a))
    d.ellipse(P(mx - 95, my - 95, mx + 95, my + 95), fill=(250, 248, 230))
    for cx_, cy_, r in ((-30, -20, 22), (28, 26, 15), (-6, 48, 11)):
        g.ellipse(P(mx + cx_ - r, my + cy_ - r, mx + cx_ + r, my + cy_ + r), fill=(214, 212, 196, 120))
    pts = [tuple(P(0, 1110))]                                                                # far tree line
    for x in range(0, PW + 60, 60):
        pts.append(tuple(P(x, 1110 - 40 - 50 * abs(math.sin(x / 170.0)) - rnd.uniform(0, 30))))
    pts.append(tuple(P(PW, 1110)))
    d.polygon(pts, fill=(16, 30, 34))
    _ground(d, im, ps, 1100, (34, 70, 44), (52, 96, 52))                                     # the crop field
    for row in range(16):                                                                    # crop rows, closer = taller
        y = 1110 + row * row * 1.1 + row * 8
        hgt = 10 + row * 3.5
        col = rnd.choice(((60, 112, 60), (74, 128, 66), (48, 96, 54)))
        for x in range(-20, PW + 20, max(6, 26 - row)):
            xx = x + rnd.uniform(-6, 6)
            d.line(P(xx, y, xx + rnd.uniform(-5, 5), y - hgt), fill=col, width=L(2 + row // 6))
    px_ = 1300                                                                               # electric pole + wires
    d.rectangle(P(px_ - 14, 560, px_ + 14, 1180), fill=(40, 40, 46))
    d.rectangle(P(px_ - 90, 600, px_ + 90, 618), fill=(40, 40, 46))
    d.rectangle(P(px_ - 34, 760, px_ + 34, 860), fill=(56, 58, 64))
    for wy in (604, 612):
        d.line(P(0, wy + 60, px_, wy), fill=(30, 30, 36), width=L(2))
        d.line(P(px_, wy, PW, wy + 90), fill=(30, 30, 36), width=L(2))
    _ground(d, im, ps, 1500, (96, 76, 52), (70, 54, 38))                                     # dirt in front
    for _ in range(260):
        x, y = rnd.uniform(0, PW), rnd.uniform(1500, 1920)
        d.line(P(x, y, x + rnd.uniform(-6, 6), y - rnd.uniform(10, 24)), fill=rnd.choice(((80, 120, 60), (64, 100, 50))), width=L(2))
    d.line(P(0, 1500, PW, 1500), fill=(58, 46, 32), width=L(3))
    d.polygon([tuple(P(640, 0)), tuple(P(760, 0)), tuple(P(860, 1060)), tuple(P(790, 1070))], fill=(30, 24, 22))   # trunk at the edge
    for _ in range(170):                                                                     # leaves hanging in at the top
        x = rnd.uniform(500, 1500)
        y = rnd.uniform(-40, 560 - abs(x - 760) * 0.35)
        r = rnd.uniform(26, 60)
        d.ellipse(P(x - r, y - r * 0.6, x + r, y + r * 0.6), fill=rnd.choice(((22, 48, 30), (30, 62, 36), (18, 38, 26))))


def _sea_face(im, d, P, L, PW, ps, rnd):
    """The sea front at dusk: a violet-to-rose sky, the calm sea to the horizon with a far city skyline and its
    first lights, soft light on the water, and the promenade in front (they sit on the sea wall's ledge)."""
    _sky(d, im.width, ps, [(0, (70, 64, 140)), (600, (120, 104, 186)), (1000, (196, 150, 196))])
    g = ImageDraw.Draw(im, "RGBA")
    for _ in range(6):                                                                       # long soft clouds
        x, y = rnd.uniform(0, PW), rnd.uniform(200, 760)
        g.ellipse(P(x - 360, y - 26, x + 360, y + 26), fill=(214, 180, 220, 70))
    x = 0                                                                                    # far city on the left
    while x < 1250:
        w, h = rnd.uniform(40, 110), rnd.uniform(20, 120)
        d.rectangle(P(x, 1000 - h, x + w, 1000), fill=(84, 78, 128))
        for _ in range(int(w * h / 900)):
            lx, ly = rnd.uniform(x + 4, x + w - 6), rnd.uniform(1000 - h + 4, 996)
            d.rectangle(P(lx, ly, lx + 5, ly + 5), fill=(255, 226, 150))
        x += w + rnd.uniform(0, 30)
    _ground(d, im, ps, 1000, (110, 104, 170), (70, 70, 130))                                 # the sea
    for _ in range(320):                                                                     # light on the water
        y = rnd.uniform(1004, 1330)
        x = rnd.uniform(0, PW)
        ln = 20 + (y - 1000) * 0.25
        d.line(P(x, y, x + ln, y), fill=rnd.choice(((150, 140, 206), (178, 160, 214), (96, 92, 154))), width=L(2))
    d.line(P(0, 1000, PW, 1000), fill=(150, 130, 190), width=L(2))
    _ground(d, im, ps, 1330, (150, 138, 150), (118, 108, 122))                               # the promenade
    for x in range(0, PW, 160):
        d.line(P(x, 1330, x - 120, 1920), fill=(132, 120, 134), width=L(3))
    d.line(P(0, 1330, PW, 1330), fill=(92, 84, 100), width=L(4))


def _court(im, d, P, L, PW, ps, rnd):
    """An Indian courtroom: tall wood-panelled walls, the scales of justice on the wall, the judge's raised bench
    with the judge in a black robe and white collar bands behind it, a flag, a ceiling fan, a polished floor.
    In flat_court the witness box's rail is drawn in front of whoever stands there (flat._witness_box)."""
    d.rectangle(P(0, 0, PW, 1240), fill=(150, 92, 52))                                        # wall
    for x in range(0, PW, 260):                                                              # tall panels
        d.rectangle(P(x + 20, 140, x + 240, 1120), fill=(166, 104, 60), outline=(110, 64, 34), width=L(5))
        d.rectangle(P(x + 50, 180, x + 210, 620), outline=(130, 78, 42), width=L(4))
        d.rectangle(P(x + 50, 680, x + 210, 1080), outline=(130, 78, 42), width=L(4))
    d.rectangle(P(0, 0, PW, 120), fill=(120, 70, 38), outline=OUT, width=L(5))               # cornice
    sx, sy = 1300, 260                                                                       # scales of justice
    gold, dk = (226, 180, 70), (150, 110, 40)
    d.rectangle(P(sx - 10, sy - 60, sx + 10, sy + 200), fill=gold, outline=dk, width=L(3))
    d.line(P(sx - 200, sy, sx + 200, sy), fill=gold, width=L(14))
    d.polygon([tuple(P(sx - 60, sy + 220)), tuple(P(sx + 60, sy + 220)), tuple(P(sx + 30, sy + 190)), tuple(P(sx - 30, sy + 190))], fill=gold, outline=dk)
    for side in (-1, 1):
        px_ = sx + side * 190
        d.line(P(px_, sy, px_ - 60, sy + 150), fill=dk, width=L(3)); d.line(P(px_, sy, px_ + 60, sy + 150), fill=dk, width=L(3))
        d.chord(P(px_ - 80, sy + 110, px_ + 80, sy + 190), 0, 180, fill=gold, outline=dk, width=L(3))
    d.ellipse(P(sx - 22, sy - 82, sx + 22, sy - 38), fill=gold, outline=dk, width=L(3))
    jx = 1300                                                                                # the judge, at the bench
    d.rounded_rectangle(P(jx - 150, 540, jx + 150, 900), radius=L(30), fill=(90, 50, 30), outline=OUT, width=L(4))   # chair back
    d.polygon([tuple(P(jx - 130, 900)), tuple(P(jx + 130, 900)), tuple(P(jx + 90, 690)), tuple(P(jx - 90, 690))], fill=(24, 24, 28), outline=OUT)  # robe
    d.polygon([tuple(P(jx - 18, 700)), tuple(P(jx + 18, 700)), tuple(P(jx + 12, 770)), tuple(P(jx - 12, 770))], fill=(250, 250, 250), outline=OUT)  # bands
    d.rectangle(P(jx - 18, 650, jx + 18, 695), fill=(214, 166, 126))                        # neck
    d.ellipse(P(jx - 62, 540, jx + 62, 670), fill=(222, 172, 132), outline=OUT, width=L(4))  # head
    d.chord(P(jx - 66, 532, jx + 66, 640), 180, 360, fill=(226, 226, 230), outline=OUT, width=L(3))   # grey hair
    for ex in (-24, 24):
        d.ellipse(P(jx + ex - 9, 595, jx + ex + 9, 613), fill=(30, 24, 22))
        d.rectangle(P(jx + ex - 28, 588, jx + ex + 28, 620), outline=(40, 40, 44), width=L(3))   # spectacles
    d.arc(P(jx - 30, 620, jx + 30, 650), 200, 340, fill=(90, 40, 30), width=L(4))
    d.rectangle(P(jx - 26, 630, jx + 26, 642), fill=(220, 220, 224))                         # moustache
    d.rectangle(P(700, 860, 1900, 1240), fill=(120, 68, 34), outline=OUT, width=L(6))        # the judge's bench
    d.rectangle(P(680, 830, 1920, 880), fill=(140, 82, 42), outline=OUT, width=L(5))
    for x in range(760, 1880, 190):
        d.rectangle(P(x, 920, x + 140, 1190), outline=(90, 50, 24), width=L(4))
    d.rectangle(P(1250, 790, 1350, 830), fill=(70, 40, 20), outline=OUT, width=L(3))         # gavel block
    d.line(P(1270, 770, 1340, 800), fill=(90, 54, 26), width=L(12))
    fx_ = 2250                                                                               # flag on a pole
    d.line(P(fx_, 300, fx_, 1240), fill=(200, 170, 80), width=L(10))
    for i, col in enumerate(((255, 153, 51), (255, 255, 255), (19, 136, 8))):
        d.polygon([tuple(P(fx_, 320 + 70 * i)), tuple(P(fx_ + 220, 340 + 70 * i)), tuple(P(fx_ + 220, 410 + 70 * i)), tuple(P(fx_, 390 + 70 * i))], fill=col)
    d.ellipse(P(fx_ + 95, 395, fx_ + 125, 425), outline=(0, 0, 128), width=L(3))
    _ground(d, im, ps, 1240, (120, 76, 46), (90, 56, 34))                                    # polished floor
    for x in range(-400, PW + 400, 200):
        d.line(P(x, 1240, x - 300, 1920), fill=(104, 64, 38), width=L(3))
    d.line(P(0, 1240, PW, 1240), fill=OUT, width=L(5))


def _comedy_stage(im, d, P, L, PW, ps, rnd):
    """A stand-up comedy stage: a dark navy back wall, a big lit wooden picture frame behind the comic, small
    empty frames on the wall, a glowing blue LED strip along the stage edge, a black stage floor, footlights."""
    d.rectangle(P(0, 0, PW, 1320), fill=(14, 18, 40))
    g = ImageDraw.Draw(im, "RGBA")
    cx = PW / 2
    for r, a in ((900, 18), (650, 24), (420, 30)):                                           # the spotlight's glow
        g.ellipse(P(cx - r, 760 - r * 0.8, cx + r, 760 + r * 0.8), fill=(60, 80, 170, a))
    for x0 in range(int(cx - 1300), int(cx + 1400), 900):                                     # small frames, far
        if abs(x0 + 150 - cx) < 500:
            continue
        d.rectangle(P(x0, 720, x0 + 300, 900), outline=(150, 90, 40), width=L(10))
        d.rectangle(P(x0 + 14, 734, x0 + 286, 886), fill=(10, 12, 30))
    fw, fh = 1100, 820                                                                       # the big frame
    for i, col in enumerate(((120, 60, 22), (196, 110, 44), (236, 160, 80), (170, 90, 34))):
        o = i * 16
        d.rectangle(P(cx - fw / 2 + o, 380 + o, cx + fw / 2 - o, 380 + fh - o), outline=col, width=L(16))
    d.rectangle(P(cx - fw / 2 + 64, 444, cx + fw / 2 - 64, 380 + fh - 64), fill=(8, 10, 28))
    d.ellipse(P(cx - 240, 140, cx + 240, 300), outline=(40, 60, 150), width=L(10))          # ring light above
    _ground(d, im, ps, 1320, (20, 20, 30), (6, 6, 10))                                        # the stage floor
    for x in range(0, PW, 26):                                                               # blue LED strip
        d.rectangle(P(x, 1300, x + 18, 1316), fill=(60, 140, 255))
    g.rectangle(P(0, 1286, PW, 1330), fill=(60, 140, 255, 40))
    d.rectangle(P(0, 1760, PW, 1920), fill=(4, 4, 8))                                         # the stage's front edge
    for x in range(60, PW, 220):                                                             # footlights
        g.ellipse(P(x - 30, 1748, x + 30, 1772), fill=(255, 200, 120, 90))
        d.ellipse(P(x - 9, 1752, x + 9, 1768), fill=(255, 214, 150))


def _peaks(d, P, PW, rnd, base, top, col, snow=None, step=(260, 520)):
    x, pts = -200, [(-200, base)]
    while x < PW + 400:
        w = rnd.uniform(*step)
        pts += [(x + w / 2, rnd.uniform(top, top + 220)), (x + w, base - rnd.uniform(40, 160))]
        x += w
    pts += [(PW + 400, base)]
    d.polygon([tuple(P(*q)) for q in pts], fill=col)
    if snow:
        for i in range(1, len(pts) - 1, 2):
            px_, py_ = pts[i]
            d.polygon([tuple(P(px_, py_)), tuple(P(px_ - 70, py_ + 90)), tuple(P(px_ - 20, py_ + 70)),
                       tuple(P(px_ + 10, py_ + 100)), tuple(P(px_ + 60, py_ + 80))], fill=snow)


def _mountain_top(im, d, P, L, PW, ps, rnd):
    """A misty Himalayan hilltop: a pale foggy sky, faint far ridges fading into cloud, a green-brown slope and
    the rocky summit they sit and stand on, soft fog drifting across."""
    _sky(d, im.width, ps, [(0, (176, 196, 214)), (700, (206, 216, 224)), (1100, (226, 230, 232))])
    _peaks(d, P, PW, rnd, 1150, 640, (168, 182, 196), step=(420, 760))
    _peaks(d, P, PW, rnd, 1200, 820, (136, 154, 160), step=(360, 620))
    g = ImageDraw.Draw(im, "RGBA")
    for _ in range(9):                                                                       # fog banks
        x, y = rnd.uniform(-200, PW), rnd.uniform(700, 1150)
        g.ellipse(P(x - 420, y - 70, x + 420, y + 70), fill=(236, 238, 240, 120))
    _ground(d, im, ps, 1220, (110, 120, 74), (84, 78, 60))                                    # the slope
    d.polygon([tuple(P(-50, 1330)), tuple(P(PW * 0.2, 1200)), tuple(P(PW * 0.5, 1120)), tuple(P(PW * 0.8, 1200)),
               tuple(P(PW + 50, 1330)), tuple(P(PW + 50, 1920)), tuple(P(-50, 1920))], fill=(122, 112, 92))
    for _ in range(170):                                                                     # rocks and stones
        x, y = rnd.uniform(0, PW), rnd.uniform(1250, 1900)
        r = rnd.uniform(10, 26) * (0.6 + (y - 1250) / 900)
        sh = rnd.choice(((150, 144, 136), (124, 118, 110), (170, 164, 154), (96, 92, 88)))
        d.ellipse(P(x - r * 1.4, y - r, x + r * 1.4, y + r * 0.7), fill=sh, outline=(70, 66, 62), width=L(2))
    for _ in range(90):                                                                      # tufts of grass
        x, y = rnd.uniform(0, PW), rnd.uniform(1240, 1880)
        for k in (-1, 0, 1):
            d.line(P(x, y, x + k * 10, y - 26), fill=(96, 120, 60), width=L(3))


def _mountain_road(im, d, P, L, PW, ps, rnd):
    """A high mountain road (Ladakh-like): a deep blue sky with white clouds, bare brown mountains with snowy
    peaks, a dark rock cliff on the right, an electric pole, and the black road winding off with white dashes."""
    _sky(d, im.width, ps, [(0, (52, 110, 196)), (600, (110, 160, 222)), (1000, (176, 206, 236))])
    g = ImageDraw.Draw(im, "RGBA")
    for _ in range(7):
        x, y = rnd.uniform(0, PW), rnd.uniform(120, 560)
        for k in range(5):
            g.ellipse(P(x + k * 70 - 160, y - 50 + (k % 2) * 20, x + k * 70 + 20, y + 50), fill=(255, 255, 255, 200))
    _peaks(d, P, PW, rnd, 1060, 560, (150, 132, 120), snow=(246, 248, 252), step=(380, 640))
    _peaks(d, P, PW, rnd, 1120, 800, (176, 146, 110), step=(300, 520))
    _ground(d, im, ps, 1100, (196, 170, 128), (170, 144, 104))                                # the plain
    d.polygon([tuple(P(PW * 0.78, 1920)), tuple(P(PW * 0.86, 500)), tuple(P(PW + 40, 300)), tuple(P(PW + 40, 1920))],
              fill=(72, 66, 64))                                                             # the cliff
    for _ in range(40):
        x, y = rnd.uniform(PW * 0.84, PW), rnd.uniform(500, 1800)
        d.line(P(x, y, x + rnd.uniform(-60, 60), y + rnd.uniform(40, 140)), fill=(46, 42, 42), width=L(4))
    rx = PW * 0.5                                                                            # the road
    d.polygon([tuple(P(rx - 900, 1920)), tuple(P(rx + 700, 1920)), tuple(P(rx + 60, 1110)), tuple(P(rx - 40, 1110))],
              fill=(52, 54, 60))
    for i in range(12):
        u0, u1 = i / 12, (i + 0.5) / 12
        y0, y1 = 1110 + (1920 - 1110) * u0 ** 1.6, 1110 + (1920 - 1110) * u1 ** 1.6
        x0, x1 = rx + 10 - 110 * u0 ** 1.6, rx + 10 - 110 * u1 ** 1.6
        d.polygon([tuple(P(x0 - 2 - 10 * u0, y0)), tuple(P(x0 + 2 + 10 * u0, y0)), tuple(P(x1 + 2 + 10 * u1, y1)),
                   tuple(P(x1 - 2 - 10 * u1, y1))], fill=(240, 240, 236))
    px_ = PW * 0.3                                                                           # electric pole
    d.rectangle(P(px_ - 7, 560, px_ + 7, 1180), fill=(110, 110, 116))
    for y in (580, 620):
        d.line(P(px_ - 60, y, px_ + 60, y), fill=(110, 110, 116), width=L(6))


def _beach_shack(im, d, P, L, PW, ps, rnd):
    """A sunny beach shack: a bright blue sky, the sea along the horizon, rows of orange beach umbrellas and
    white loungers on the sand behind, and a big orange umbrella's canopy right overhead (they sit under it)."""
    _sky(d, im.width, ps, [(0, (96, 170, 236)), (700, (150, 206, 246)), (1000, (196, 228, 250))])
    _ground(d, im, ps, 960, (60, 160, 200), (90, 190, 214))                                   # the sea
    _ground(d, im, ps, 1060, (236, 214, 170), (214, 190, 146))                                # the sand
    g = ImageDraw.Draw(im, "RGBA")
    for row, (y, sz) in enumerate(((900, 0.55), (980, 0.8))):                               # umbrellas behind
        x = rnd.uniform(-100, 100)
        while x < PW + 200:
            w = 260 * sz
            d.rectangle(P(x - 5 * sz, y, x + 5 * sz, y + 230 * sz), fill=(230, 230, 230))
            d.chord(P(x - w, y - 110 * sz, x + w, y + 70 * sz), 180, 360, fill=rnd.choice(((240, 96, 30), (226, 70, 34), (250, 130, 50))),
                    outline=(170, 60, 20), width=L(3))
            d.rounded_rectangle(P(x - 130 * sz, y + 200 * sz, x + 130 * sz, y + 240 * sz), radius=L(8),
                                fill=rnd.choice(((250, 250, 250), (236, 120, 150))))
            x += w * 2 + rnd.uniform(20, 80)
    d.polygon([tuple(P(-60, 0)), tuple(P(PW + 60, 0)), tuple(P(PW + 60, 300)), tuple(P(PW * 0.5, 460)),
               tuple(P(-60, 300))], fill=(246, 84, 24))                                       # canopy overhead
    for k in range(9):
        x0 = PW * k / 8
        d.line(P(PW * 0.5, 470, x0, 0), fill=(206, 60, 14), width=L(6))
    g.polygon([tuple(P(-60, 280)), tuple(P(PW * 0.5, 440)), tuple(P(PW + 60, 280)), tuple(P(PW + 60, 320)),
               tuple(P(PW * 0.5, 480)), tuple(P(-60, 320))], fill=(255, 160, 90, 160))        # the sunlit edge


def _village_aangan(im, d, P, L, PW, ps, rnd):
    """A village courtyard (aangan): thick mud-plastered walls with wooden beam ends, a weathered double door,
    lamp niches and a small jaali window, a durrie over a mud platform, a kitchen alcove with hanging pots,
    clay planters and brass and steel pots along the wall, packed earth underfoot."""
    _sky(d, im.width, ps, [(0, (214, 222, 226)), (500, (232, 230, 222))])
    mud, mud_d, mud_l, wood, wood_d = (196, 164, 124), (160, 128, 92), (214, 186, 148), (132, 102, 72), (96, 72, 50)
    o = (60, 44, 30)
    d.polygon([tuple(P(-60, 300)), tuple(P(PW * 0.62, 240)), tuple(P(PW * 0.62, 1250)), tuple(P(-60, 1250))], fill=mud)   # the house wall
    d.rectangle(P(PW * 0.62, 470, PW + 60, 1250), fill=mud_d)                                # the kitchen side, set back
    d.rectangle(P(PW * 0.62, 430, PW + 60, 480), fill=(150, 116, 82))                       # its roof edge
    g = ImageDraw.Draw(im, "RGBA")
    for _ in range(70):                                                                      # plaster patches and cracks
        x, y = rnd.uniform(0, PW * 0.6), rnd.uniform(320, 1200)
        r = rnd.uniform(14, 60)
        g.ellipse(P(x - r, y - r * 0.6, x + r, y + r * 0.6), fill=(150, 116, 80, 40) if rnd.random() < 0.6 else (236, 210, 170, 50))
    for x0, y0 in ((380, 520), (1250, 760), (300, 980)):
        d.line([tuple(P(x0, y0)), tuple(P(x0 + 30, y0 + 50)), tuple(P(x0 + 10, y0 + 100)), tuple(P(x0 + 40, y0 + 150))], fill=mud_d, width=L(4))
    for x in range(120, int(PW * 0.6), 330):                                                # wooden beam ends (vigas)
        d.rounded_rectangle(P(x - 70, 270 + x * 0.0, x + 40, 300 + x * 0.0), radius=L(10), fill=wood, outline=o, width=L(3))
    dx = PW * 0.33                                                                           # the double door
    d.rectangle(P(dx - 190, 560, dx + 190, 1250), fill=wood_d, outline=o, width=L(6))
    d.rectangle(P(dx - 170, 580, dx - 4, 1250), fill=(150, 120, 88), outline=o, width=L(4))
    d.rectangle(P(dx + 4, 580, dx + 170, 1250), fill=(140, 110, 80), outline=o, width=L(4))
    for xx in (dx - 87, dx + 87):
        for yy in (700, 900, 1100):
            d.rectangle(P(xx - 55, yy - 70, xx + 55, yy + 70), outline=(110, 84, 58), width=L(4))
    d.ellipse(P(dx - 26, 880, dx - 10, 896), fill=(70, 70, 76)); d.ellipse(P(dx + 10, 880, dx + 26, 896), fill=(70, 70, 76))
    d.rectangle(P(dx - 220, 530, dx + 220, 565), fill=wood, outline=o, width=L(4))           # the lintel
    for nx in (dx - 420, dx + 400):                                                          # lamp niches
        d.rounded_rectangle(P(nx - 60, 680, nx + 60, 820), radius=L(50), fill=(120, 92, 62), outline=mud_d, width=L(5))
        d.ellipse(P(nx - 26, 770, nx + 26, 800), fill=(176, 120, 60), outline=o, width=L(3))
    d.rectangle(P(dx + 230, 380, dx + 360, 480), fill=(90, 70, 50), outline=o, width=L(5))   # a small jaali window
    for k in range(1, 4):
        d.line(P(dx + 230 + 32 * k, 380, dx + 230 + 32 * k, 480), fill=(150, 120, 88), width=L(4))
        d.line(P(dx + 230, 380 + 25 * k, dx + 360, 380 + 25 * k), fill=(150, 120, 88), width=L(4))
    d.rectangle(P(20, 1050, 420, 1250), fill=mud_l, outline=mud_d, width=L(5))               # a mud platform with a durrie
    d.rectangle(P(40, 980, 400, 1070), fill=(170, 50, 40), outline=o, width=L(3))
    for k in range(6):
        d.line(P(40, 995 + 13 * k, 400, 995 + 13 * k), fill=(230, 170, 70) if k % 2 else (40, 60, 120), width=L(4))
    d.rounded_rectangle(P(60, 930, 220, 990), radius=L(20), fill=(186, 60, 50), outline=o, width=L(3))     # bolsters
    d.polygon([tuple(P(60, 400)), tuple(P(190, 400)), tuple(P(200, 760)), tuple(P(50, 760))], fill=(180, 60, 48), outline=o)   # a durrie on the wall
    for k in range(7):
        d.line(P(58, 430 + 45 * k, 196, 430 + 45 * k), fill=(240, 190, 80), width=L(6))
    kx = PW * 0.62                                                                           # the kitchen alcove
    d.rectangle(P(kx + 120, 560, kx + 700, 1250), fill=(70, 52, 38))
    d.line(P(kx + 120, 640, kx + 700, 640), fill=wood, width=L(8))
    for i, col in enumerate(((180, 120, 60), (200, 200, 206), (170, 110, 56), (214, 170, 80))):   # hanging pots
        px_ = kx + 190 + i * 130
        d.line(P(px_, 640, px_, 690), fill=(40, 30, 20), width=L(3))
        d.ellipse(P(px_ - 40, 690, px_ + 40, 770), fill=col, outline=o, width=L(3))
    d.rectangle(P(kx + 200, 1050, kx + 600, 1180), fill=(120, 92, 62), outline=o, width=L(4))     # a low wooden shelf
    for i in range(4):
        d.ellipse(P(kx + 230 + i * 95, 990, kx + 300 + i * 95, 1060), fill=(196, 198, 204) if i % 2 else (190, 140, 70), outline=o, width=L(3))
    for x in (560, 820, 1460, 1600, 1720):                                                   # clay planters along the wall
        d.polygon([tuple(P(x - 60, 1150)), tuple(P(x + 60, 1150)), tuple(P(x + 45, 1250)), tuple(P(x - 45, 1250))], fill=(178, 92, 56), outline=o)
        for k in range(7):
            a = -1.3 + k * 0.43
            d.ellipse(P(x + math.sin(a) * 70 - 26, 1060 - math.cos(a) * 60 - 16, x + math.sin(a) * 70 + 26, 1060 - math.cos(a) * 60 + 16),
                      fill=(70, 130, 60) if k % 2 else (90, 150, 70))
        d.line(P(x, 1150, x, 1070), fill=(60, 110, 50), width=L(5))
    for x, col in ((1080, (200, 202, 210)), (1150, (196, 150, 70)), (1880, (200, 202, 210))):     # steel and brass pots
        d.ellipse(P(x - 55, 1150, x + 55, 1250), fill=col, outline=o, width=L(3))
        d.rectangle(P(x - 25, 1130, x + 25, 1160), fill=col, outline=o, width=L(3))
    d.line(P(kx + 40, 420, PW + 60, 520), fill=(60, 50, 40), width=L(3))                     # a washing line
    for i, col in enumerate(((60, 110, 170), (220, 200, 120), (170, 60, 70))):
        x = kx + 140 + i * 180
        y = 420 + (x - kx - 40) * 0.12
        d.rectangle(P(x, y, x + 120, y + 160), fill=col)
    _ground(d, im, ps, 1250, (206, 178, 140), (184, 154, 116))                                # packed earth
    for _ in range(40):
        x, y = rnd.uniform(0, PW), rnd.uniform(1270, 1900)
        g.ellipse(P(x - 30, y - 6, x + 30, y + 6), fill=(150, 120, 86, 50))


def _night_hall(im, d, P, L, PW, ps, rnd):
    """A grand old hall at night, all in deep blue: tall arches and pillars fading into shadow, a soft spotlight
    on the singer, small round tables in the dark and a polished floor."""
    _sky(d, im.width, ps, [(0, (8, 14, 34)), (900, (20, 38, 78)), (1300, (14, 26, 56))])
    g = ImageDraw.Draw(im, "RGBA")
    for x in range(-100, PW + 300, 420):                                                     # arches and pillars
        d.rectangle(P(x - 40, 300, x + 40, 1320), fill=(26, 44, 88))
        d.rectangle(P(x + 60, 520, x + 340, 1320), fill=(6, 10, 26))
        d.pieslice(P(x + 60, 380, x + 340, 660), 180, 360, fill=(6, 10, 26))
        d.arc(P(x + 50, 370, x + 350, 670), 180, 360, fill=(40, 64, 120), width=L(10))
    cx = PW / 2
    for r, a in ((700, 22), (480, 26), (300, 30)):                                           # the spotlight
        g.ellipse(P(cx - r, 820 - r, cx + r, 820 + r), fill=(90, 130, 220, a))
    _ground(d, im, ps, 1320, (24, 40, 80), (10, 16, 36))                                      # polished floor
    for x in range(80, PW, 520):                                                              # tables
        d.ellipse(P(x - 90, 1400, x + 90, 1440), fill=(30, 48, 92))
        d.rectangle(P(x - 8, 1420, x + 8, 1560), fill=(20, 32, 66))
        d.ellipse(P(x - 50, 1550, x + 50, 1572), fill=(20, 32, 66))

CAR_PIC = dict(name="car_interior", seat_x=400, scale=1.0, dy=0, char=1.35)


CAR_FRONT = [(0, 400), (130, 420), (225, 545), (250, 630), (420, 615), (445, 605), (525, 612), (545, 648),
             (700, 655), (780, 768), (0, 768)]      # the passenger seat, armrest, cup and console: in front of the driver


def car_front_units():
    """CAR_FRONT in world units (where the picture is painted)."""
    from PIL import Image as _I
    f = car_picture_file()
    if f is None:
        return None
    with _I.open(f) as pic:
        h = pic.height
    k = 1920 / h * CAR_PIC["scale"]
    ox = 1300 - CAR_PIC["seat_x"] * k
    return [(ox + x * k * h / 768, CAR_PIC["dy"] + y * k * h / 768) for x, y in CAR_FRONT]


def car_picture_file():
    from .backgrounds import MY_DIR, SUPPORTED
    return next((MY_DIR / (CAR_PIC["name"] + e) for e in SUPPORTED if (MY_DIR / (CAR_PIC["name"] + e)).is_file()), None)


def _car_picture(im, ps):
    """my_backgrounds/car_interior.*: an empty car picture painted in, its driver's seat at the middle of the view
    (so whoever sits there sits in it). False when there is none."""
    f = car_picture_file()
    if f is None:
        return False
    pic = Image.open(f).convert("RGB")
    k = 1920 / pic.height * CAR_PIC["scale"]                          # picture px -> world units
    W, H = round(pic.width * k * ps), round(pic.height * k * ps)
    ox = (1300 - CAR_PIC["seat_x"] * k) * ps
    oy = CAR_PIC["dy"] * ps
    big = pic.resize((W, H), Image.LANCZOS)
    im.paste(big.crop((0, 0, W, H)), (round(ox), round(oy)))
    if ox > 0:                                                         # the edges: stretch the picture's own border
        im.paste(big.crop((0, 0, 1, H)).resize((round(ox) + 1, H)), (0, round(oy)))
    if ox + W < im.width:
        im.paste(big.crop((W - 1, 0, W, H)).resize((im.width - round(ox + W) + 1, H)), (round(ox + W) - 1, round(oy)))
    return True


def _car(im, d, P, L, PW, ps, rnd):
    """Inside a car on a sunny coastal drive, seen from the passenger seat: a tan roof lining with a dome light,
    the driver's side window onto the sea and a guard rail, the slanted pillar, a wide windshield onto a winding
    road, green hills and palm trees, a rear-view mirror with fuzzy dice, and a tan dashboard with round gauges,
    vents and a radio."""
    if _car_picture(im, ps):                                                                 # the user's own picture
        return
    tan, tan_d, tan_l = (204, 170, 128), (170, 134, 94), (222, 194, 156)
    _sky(d, im.width, ps, [(0, tan_l), (260, tan)])                                           # roof lining
    d.rounded_rectangle(P(1050, 90, 1350, 150), radius=L(20), fill=(236, 220, 190), outline=OUT, width=L(4))   # dome light
    d.rounded_rectangle(P(300, 170, 520, 210), radius=L(14), fill=tan_d, outline=OUT, width=L(3))              # grab handle

    def view(x0, y0, x1, y1, road):
        """The bright day outside, clipped to a window."""
        pic = Image.new("RGB", im.size)
        w = ImageDraw.Draw(pic)
        _sky(w, im.width, ps, [(y0, (110, 180, 236)), (y1, (196, 228, 246))])
        for cx_, cy_, r in ((x0 + 260, y0 + 90, 70), (x0 + 380, y0 + 70, 90), (x1 - 300, y0 + 120, 80), (x1 - 180, y0 + 100, 60)):
            w.ellipse(P(cx_ - r * 1.4, cy_ - r * 0.6, cx_ + r * 1.4, cy_ + r * 0.6), fill=(250, 252, 255))   # clouds
        hz = y0 + (y1 - y0) * 0.55
        w.rectangle(P(x0, hz, x1, y1), fill=(46, 150, 186))                                 # the sea
        for k in range(6):
            yy = hz + 20 + k * 30
            w.line(P(x0 + 40 + k * 60, yy, x0 + 160 + k * 60, yy), fill=(140, 210, 230), width=L(4))
        if road:
            w.polygon(P(x0 + (x1 - x0) * 0.45, hz, x1, hz - 120, x1, y1, x0 + (x1 - x0) * 0.3, y1), fill=(96, 158, 80))   # hills
            w.polygon(P(x1 - 140, hz - 40, x1 - 60, hz - 40, x1 - 380, y1, x1 - 820, y1), fill=(70, 70, 78))          # the road
            for k in range(5):
                u = k / 5
                xa = x1 - 100 - u * 500
                w.line(P(xa, hz - 30 + u * (y1 - hz), xa - 30, hz + (u + 0.08) * (y1 - hz)), fill=(250, 214, 80), width=L(6))
            for px_, py_ in ((x1 - 520, hz - 30), (x1 - 260, hz - 80), (x1 - 90, hz - 60)):                       # palms
                w.line(P(px_, py_, px_ + 20, py_ - 220), fill=(120, 84, 50), width=L(12))
                for ang in range(0, 360, 60):
                    ex, ey = px_ + 20 + 110 * math.cos(math.radians(ang)), py_ - 220 + 50 * math.sin(math.radians(ang))
                    w.line(P(px_ + 20, py_ - 220, ex, ey), fill=(60, 140, 60), width=L(14))
        else:
            w.rectangle(P(x0, hz + 120, x1, hz + 150), fill=(190, 194, 200))                 # guard rail
            for x in range(int(x0), int(x1), 90):
                w.rectangle(P(x, hz + 150, x + 12, y1), fill=(170, 174, 180))
            for x in range(int(x0) - 50, int(x1), 170):                                    # bushes
                r = rnd.uniform(50, 80)
                w.ellipse(P(x - r, y1 - r, x + r, y1 + r), fill=(80, 150, 70))
        m = Image.new("L", im.size, 0)
        ImageDraw.Draw(m).rounded_rectangle(P(x0, y0, x1, y1), radius=L(50), fill=255)
        im.paste(pic, (0, 0), m)

    view(80, 320, 1330, 900, False)                                                         # driver's side window
    view(1470, 210, PW - 20, 980, True)                                                     # windshield
    d.polygon(P(1330, 300, 1490, 200, 1530, 980, 1350, 940), fill=tan_d, outline=OUT)        # the pillar
    d.rectangle(P(1470, 180, PW, 220), fill=tan_d)
    d.rectangle(P(1900, 210, 1930, 260), fill=(60, 60, 64))                                  # rear-view mirror
    d.rounded_rectangle(P(1720, 250, 2120, 350), radius=L(30), fill=(60, 60, 64), outline=OUT, width=L(5))
    d.rounded_rectangle(P(1740, 268, 2100, 332), radius=L(20), fill=(170, 196, 214))
    for (dx, col, yy) in ((1960, (230, 90, 110), 470), (2040, (90, 140, 220), 500)):        # fuzzy dice
        d.line(P(dx, 350, dx, yy - 50), fill=(60, 60, 64), width=L(3))
        d.rounded_rectangle(P(dx - 45, yy - 50, dx + 45, yy + 40), radius=L(14), fill=col, outline=OUT, width=L(4))
        for ox, oy in ((-18, -22), (18, 10), (0, -6)):
            d.ellipse(P(dx + ox - 7, yy + oy - 7, dx + ox + 7, yy + oy + 7), fill=(30, 30, 30))
    d.rectangle(P(0, 880, 1360, 1320), fill=tan)                                             # door panel
    d.rectangle(P(0, 880, 1360, 930), fill=tan_d)
    d.rounded_rectangle(P(60, 1030, 1200, 1090), radius=L(26), fill=tan_d, outline=OUT, width=L(4))
    d.rounded_rectangle(P(160, 960, 320, 1000), radius=L(14), fill=(210, 210, 214), outline=OUT, width=L(3))
    d.polygon(P(1350, 940, 1530, 960, PW, 940, PW, 1320, 1350, 1320), fill=(184, 140, 96), outline=OUT)   # dashboard
    d.rectangle(P(1530, 960, PW, 1010), fill=(160, 118, 78))
    for gx in (1640, 1800, 1950):                                                            # gauges
        d.ellipse(P(gx - 70, 1030, gx + 70, 1170), fill=(40, 40, 46), outline=OUT, width=L(5))
        d.ellipse(P(gx - 56, 1044, gx + 56, 1156), fill=(236, 236, 230))
        d.line(P(gx, 1100, gx + 36, 1070), fill=(220, 60, 50), width=L(4))
    for vx in (2120, 2270):                                                                  # vents
        d.rounded_rectangle(P(vx - 60, 1030, vx + 60, 1110), radius=L(12), fill=(60, 56, 56), outline=OUT, width=L(4))
        for k in range(4):
            d.line(P(vx - 50, 1046 + k * 18, vx + 50, 1046 + k * 18), fill=(110, 104, 100), width=L(3))
    d.rounded_rectangle(P(2080, 1150, 2360, 1260), radius=L(12), fill=(52, 52, 56), outline=OUT, width=L(4))   # radio
    d.rectangle(P(2120, 1180, 2260, 1210), fill=(120, 220, 160))
    _ground(d, im, ps, 1320, (120, 96, 72), (90, 70, 52))                                   # floor mat


DRAW = {"flat_chai_tapri": _chai_tapri, "flat_sabzi_mandi": _sabzi_mandi, "flat_airport": _airport,
        "flat_bus_stop": _bus_stop, "flat_white": _white, "flat_doodle": _doodle, "flat_highway": _highway,
        "flat_bathroom": _bathroom, "flat_home": _home, "flat_home_party": _home, "flat_fridge": _fridge,
        "flat_rooftop": _rooftop, "flat_rooftop_chill": _rooftop, "flat_wine_shop": _wine_shop, "flat_road": _road,
        "flat_bonfire": _bonfire, "flat_restaurant": _restaurant, "flat_rooftop_day": _rooftop_day, "flat_moon_field": _moon_field, "flat_court": _court, "flat_court_dock": _court,
        "flat_tubewell_night": _tubewell_night, "flat_sea_face": _sea_face, "flat_comedy_stage": _comedy_stage,
        "flat_mountain_top": _mountain_top, "flat_mountain_road": _mountain_road,
        "flat_beach_shack": _beach_shack, "flat_night_hall": _night_hall, "flat_village_aangan": _village_aangan, "flat_car": _car}


def draw(bid, im, d, P, L, PW, ps, rnd):
    DRAW[bid](im, d, P, L, PW, ps, rnd)


# ===================================================================== moving parts
def _bathroom_door(d, px, s, t, shake: float, open_: float):
    """The bathroom door when something happens to it: it rattles in its frame when banged on (shake 0..1), and
    swings open toward us, letting the light in (open_ 0..1)."""
    x0, x1, y0, y1 = 1860, 2260, 300, 1300
    if open_ > 0:
        a, b = px(x0, y0), px(x1, y1)
        d.rectangle([a[0], a[1], b[0], b[1]], fill=(255, 242, 200, 255))                     # light from outside
        a, b = px(x0, y1 - 40), px(x1, y1)
        d.rectangle([a[0], a[1], b[0], b[1]], fill=(240, 220, 170, 255))
        w = (x1 - x0) * (1 - 0.82 * open_)                                                   # swung toward the hinge
        bulge = 70 * open_
        pts = [px(x1 - w, y0 - bulge), px(x1, y0), px(x1, y1), px(x1 - w, y1 + bulge)]
        d.polygon(pts, fill=(156, 98, 56, 255), outline=OUT + (255,))
        hx = x1 - w + 30
        a, b = px(hx, 760), px(hx + 40 * (1 - open_) + 12, 800)
        d.rectangle([a[0], a[1], b[0], b[1]], fill=(220, 190, 90, 255))
        return
    jit = shake * 14 * math.sin(t * 90)                                                         # rattling
    a, b = px(x0 + jit, y0 + abs(jit) * 0.3), px(x1 + jit, y1)
    d.rectangle([a[0], a[1], b[0], b[1]], fill=(156, 98, 56, 255), outline=OUT + (255,), width=max(1, round(6 * s)))
    for p0, p1 in ((360, 760), (840, 1240)):
        a, b = px(x0 + 50 + jit, p0), px(x1 - 50 + jit, p1)
        d.rectangle([a[0], a[1], b[0], b[1]], fill=(146, 90, 50, 255), outline=(110, 66, 34, 255),
                    width=max(1, round(6 * s)))
    a, b = px(x0 + 30 + jit, 760), px(x0 + 90 + jit, 800)
    d.rounded_rectangle([a[0], a[1], b[0], b[1]], radius=8 * s, fill=(220, 190, 90, 255), outline=OUT + (255,))
    for k in range(3):                                                                         # dust shaken off
        u = (t * 3 + k / 3) % 1
        a = px(x0 - 30 + k * 220, y0 - 20 + 300 * u)
        r = 6 * s
        d.ellipse([a[0] - r, a[1] - r, a[0] + r, a[1] + r], fill=(220, 210, 190, int(200 * shake * (1 - u))))


def animate(d, bid: str, t: float, px, s: float, visible, x0: float, vw: float, PW: int, birds, items, door=None):
    if bid == "flat_bathroom" and door and (door[0] > 0.02 or door[1] > 0):
        _bathroom_door(d, px, s, t, *door)
    if bid in ("flat_home", "flat_home_party"):
        _home_animate(d, t, px, s, visible)
    if bid == "flat_bonfire":
        _bonfire_animate(d, t, px, s, visible)
    if bid == "flat_road":
        _road_animate(d, t, px, s, visible, x0, vw, PW, birds)
    if bid == "flat_chai_tapri":
        _tapri_animate(d, t, px, s, visible, x0, vw, PW, birds)
    elif bid == "flat_sabzi_mandi":
        for X, spd, col in items["walkers"]:                                             # shoppers behind the carts
            Xw = (X + t * spd) % (PW + 400) - 200
            if not visible(Xw):
                continue
            x, y = px(Xw, 1060)
            bob = abs(math.sin(t * 7 + X)) * 6 * s
            d.ellipse([x - 26 * s, y - 210 * s - bob, x + 26 * s, y - 158 * s - bob], fill=col + (255,))
            d.rounded_rectangle([x - 40 * s, y - 160 * s - bob, x + 40 * s, y - bob], radius=20 * s, fill=col + (255,))
        if visible(860):                                                                  # hanging scale (taraju)
            a = 0.18 * math.sin(t * 1.8)
            hx, hy = px(860, 930)
            ex, ey = hx + math.sin(a) * 120 * s, hy + math.cos(a) * 120 * s
            d.line([(hx, hy), (ex, ey)], fill=(60, 60, 60, 255), width=max(1, round(4 * s)))
            d.line([(ex - 70 * s, ey), (ex + 70 * s, ey)], fill=(90, 90, 96, 255), width=max(1, round(6 * s)))
            for sx in (-1, 1):
                d.line([(ex + sx * 70 * s, ey), (ex + sx * 70 * s, ey + 40 * s)], fill=(90, 90, 96, 255), width=max(1, round(2 * s)))
                d.pieslice([ex + sx * 70 * s - 40 * s, ey + 20 * s, ex + sx * 70 * s + 40 * s, ey + 60 * s], 0, 180,
                           fill=(200, 170, 80, 255), outline=OUT + (255,))
        birds(d, x0, vw, t, px, s, 2, 280)
    elif bid == "flat_airport":
        u = (t % 14) / 14                                                                # a plane taking off
        X, Y = -400 + u * (PW + 800), 720 - 380 * u
        if 0 < u < 0.95 and visible(X, 500):
            x, y = px(X, Y)
            k = s
            tilt = -0.18
            def rp(dx, dy):
                return (x + (dx * math.cos(tilt) - dy * math.sin(tilt)) * k, y + (dx * math.sin(tilt) + dy * math.cos(tilt)) * k)
            body = [rp(-170, -18), rp(150, -18), rp(190, 0), rp(150, 18), rp(-170, 18)]
            d.polygon(body, fill=(250, 250, 252, 255), outline=OUT + (255,))
            d.polygon([rp(-20, 0), rp(50, 0), rp(-30, 80)], fill=(220, 226, 236, 255), outline=OUT + (255,))
            d.polygon([rp(-160, -10), rp(-130, -10), rp(-175, -80)], fill=(40, 90, 180, 255), outline=OUT + (255,))
        if visible(1300):                                                                # GOA: BOARDING blinks
            if int(t * 2) % 2 == 0:
                x, y = px(1420, 1050)
                d.rectangle([x, y + 4 * s, x + 170 * s, y + 34 * s], fill=(60, 200, 90, 255))
                d.text((x + 10 * s, y + 4 * s), "BOARDING", fill=(255, 255, 255, 255))
    elif bid == "flat_doodle":
        for j, (X, Y, sp) in enumerate(((300, 330, 22), (1200, 250, 16), (2000, 420, 19))):   # doodle clouds
            Xc = (X + t * sp) % (PW + 600) - 300
            if not visible(Xc, 400):
                continue
            x, y = px(Xc, Y)
            for dx, dy, r in ((-90, 10, 70), (0, -30, 95), (95, 10, 70), (0, 30, 70)):
                d.ellipse([x + (dx - r) * s, y + (dy - r) * s, x + (dx + r) * s, y + (dy + r) * s],
                          fill=(255, 255, 255, 255), outline=OUT + (255,), width=max(1, round(5 * s)))
            for dx, dy, r in ((-90, 10, 64), (0, -30, 89), (95, 10, 64), (0, 30, 64)):
                d.ellipse([x + (dx - r) * s, y + (dy - r) * s, x + (dx + r) * s, y + (dy + r) * s],
                          fill=(255, 255, 255, 255))
        birds(d, x0, vw, t, px, s, 2, 560)
    elif bid == "flat_bus_stop":
        u = (t % 11) / 11                                                                # a bus driving past
        X = PW + 600 - u * (PW + 1400)
        if visible(X, 700):
            x, y = px(X, 1180)
            w, h = 620 * s, 300 * s
            d.rounded_rectangle([x - w / 2, y - h, x + w / 2, y], radius=30 * s, fill=(40, 150, 90, 255),
                                outline=OUT + (255,), width=max(1, round(5 * s)))
            for k in range(5):
                wx = x - w / 2 + 40 * s + k * 112 * s
                d.rectangle([wx, y - h + 40 * s, wx + 90 * s, y - h + 140 * s], fill=(180, 220, 240, 255),
                            outline=OUT + (255,))
            d.rectangle([x - w / 2, y - 120 * s, x + w / 2, y - 100 * s], fill=(250, 210, 60, 255))
            for wx in (x - w / 3, x + w / 3):
                d.ellipse([wx - 50 * s, y - 50 * s, wx + 50 * s, y + 50 * s], fill=(40, 40, 46, 255))
                d.ellipse([wx - 20 * s, y - 20 * s, wx + 20 * s, y + 20 * s], fill=(160, 160, 170, 255))
        birds(d, x0, vw, t, px, s, 3, 280)
