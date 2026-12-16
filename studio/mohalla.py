"""A layered mohalla street (flat cartoon, 2.5D): two layers that move at different speeds as the camera moves.

Far layer:  the sky (night: stars and a moon; day: sun and clouds), a temple spire with a flag, rooftops of the
            houses further back with water tanks and dish antennas, a few trees.
Near layer: a row of colourful houses (pink, purple, teal, yellow, blue) with lit windows, shutters, grills,
            balconies with railings, AC units and potted plants; electric poles and sagging wires; clotheslines
            with a yellow saree, a white kurta, striped towels; then a low brick wall and the paved street.

flat_mohalla is the night street, flat_mohalla_day the same street by day. Picture units: 2600 x 1920 (the
characters stand on y = 1690). FAR_K says how much slower the far layer moves than the near one.
"""
from __future__ import annotations

import math
import random
from functools import lru_cache

from PIL import Image, ImageDraw

BIDS = ("flat_mohalla", "flat_mohalla_day")
PW, PH = 2600, 1920
FAR_K = 0.45                  # the far layer moves 45% as much as the near one (pan) ...
FAR_Z = 0.5                   # ... and zooms half as much
OUT = (44, 30, 52)
WALL_TOP, WALL_BOT = 1330, 1590

HOUSE_COLS = [(236, 124, 172), (156, 116, 214), (64, 178, 176), (246, 202, 86), (96, 156, 232), (246, 146, 82),
              (124, 200, 120), (226, 96, 110)]


def _tint(c, night, k=1.0):
    """Night colours: darker and bluer, but still bright (a cartoon night, not a dark one)."""
    if not night:
        return tuple(min(255, int(v * k)) for v in c)
    r, g, b = c
    return (min(255, int((r * 0.8 + 8) * k)), min(255, int((g * 0.74 + 12) * k)), min(255, int((b * 0.8 + 46) * k)))


def _ctx(im, ps):
    d = ImageDraw.Draw(im)
    P = lambda *v: [x * ps for x in v]      # noqa: E731
    L = lambda w: max(1, round(w * ps))      # noqa: E731
    return d, P, L


# --------------------------------------------------------------------------------------------- far layer
def _far(ps: float, night: bool) -> Image.Image:
    W, H = round(PW * ps), round(PH * ps)
    im = Image.new("RGB", (W, H))
    d, P, L = _ctx(im, ps)
    top, bot = ((34, 30, 96), (110, 86, 170)) if night else ((92, 168, 236), (196, 230, 250))
    for y in range(H):
        u = min(1.0, y / (1250 * ps))
        d.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * u) for a, b in zip(top, bot)))
    rnd = random.Random(7)
    if night:
        for _ in range(170):
            x, y, r = rnd.uniform(0, PW), rnd.uniform(0, 820), rnd.uniform(1.6, 3.6)
            d.ellipse(P(x - r, y - r, x + r, y + r), fill=(248, 244, 220))
        d.ellipse(P(560, 170, 760, 370), fill=(250, 244, 214))                       # a crescent moon
        d.ellipse(P(610, 140, 810, 340), fill=top)
    else:
        d.ellipse(P(520, 150, 720, 350), fill=(255, 220, 110))
        for cx, cy, w in ((1100, 260, 260), (1900, 200, 320), (2400, 330, 220)):
            for dx, r in ((-0.35, 0.3), (0, 0.42), (0.35, 0.3)):
                d.ellipse(P(cx + dx * w - r * w, cy - r * w * 0.7, cx + dx * w + r * w, cy + r * w * 0.5),
                          fill=(255, 255, 255))
    # a temple spire with a flag
    tc = _tint((236, 150, 90), night, 0.9)
    tx, ty = 1830, -250                                                             # (raised above the near roofs)
    d.polygon([tuple(P(tx - 130, 1000 + ty)), tuple(P(tx - 75, 560 + ty)), tuple(P(tx, 470 + ty)), tuple(P(tx + 75, 560 + ty)),
               tuple(P(tx + 130, 1000 + ty))], fill=tc, outline=OUT, width=L(5))
    for y in range(600, 1000, 70):
        d.line(P(tx - 110 + (1000 - y) * 0.05, y + ty, tx + 110 - (1000 - y) * 0.05, y + ty), fill=_tint((200, 116, 66), night), width=L(4))
    d.ellipse(P(tx - 24, 440 + ty, tx + 24, 488 + ty), fill=_tint((250, 200, 80), night), outline=OUT, width=L(4))
    d.line(P(tx, 440 + ty, tx, 330 + ty), fill=OUT, width=L(5))
    d.polygon([tuple(P(tx, 330 + ty)), tuple(P(tx + 110, 360 + ty)), tuple(P(tx, 395 + ty))], fill=(250, 120, 30), outline=OUT)
    d.rectangle(P(tx - 150, 1000 + ty, tx + 150, 1340), fill=tc, outline=OUT, width=L(5))
    # rooftops further back: flat blocks, water tanks, dish antennas, a few trees
    x = -60
    while x < PW + 100:
        w = rnd.randint(220, 380)
        h = rnd.randint(400, 600)
        col = _tint(rnd.choice(HOUSE_COLS), night, 0.72 if night else 0.86)
        d.rectangle(P(x, h, x + w, 1340), fill=col, outline=_tint(OUT, False), width=L(4))
        for wy in range(h + 50, 1300, 110):                                        # small windows
            for wx in range(x + 30, x + w - 50, 90):
                lit = night and rnd.random() < 0.45
                d.rectangle(P(wx, wy, wx + 42, wy + 52),
                            fill=(255, 214, 120) if lit else tuple(int(v * 0.72) for v in col), outline=OUT, width=L(2))
        if rnd.random() < 0.55:                                                     # a water tank
            tx0 = x + rnd.randint(30, max(31, w - 120))
            d.rounded_rectangle(P(tx0, h - 70, tx0 + 80, h), radius=L(10), fill=(40, 40, 48), outline=OUT, width=L(3))
        elif rnd.random() < 0.5:                                                    # a dish antenna
            ax = x + w * 0.6
            d.chord(P(ax - 40, h - 70, ax + 40, h + 10), 200, 340, fill=(220, 220, 226), outline=OUT, width=L(3))
            d.line(P(ax, h - 30, ax, h), fill=OUT, width=L(3))
        x += w - rnd.randint(0, 40)
    for cx in (330, 1500, 2480):                                                    # trees between the roofs
        g = _tint((70, 150, 80), night, 0.9)
        for dx, dy, r in ((0, 0, 110), (-80, 50, 80), (80, 50, 80), (0, -60, 80)):
            d.ellipse(P(cx + dx - r, 640 + dy - r, cx + dx + r, 640 + dy + r), fill=g, outline=OUT, width=L(4))
    return im


# --------------------------------------------------------------------------------------------- near layer
def _window(d, P, L, x, y, w, h, wall, night, lit, rnd):
    d.rectangle(P(x - 10, y - 10, x + w + 10, y + h + 10), fill=tuple(int(v * 0.8) for v in wall), outline=OUT, width=L(4))
    glass = (255, 216, 120) if (night and lit) else ((70, 70, 110) if night else (150, 210, 240))
    d.rectangle(P(x, y, x + w, y + h), fill=glass, outline=OUT, width=L(4))
    if night and lit:                                                               # a soft glow round it
        d.rectangle(P(x + 8, y + 8, x + w - 8, y + h * 0.45), fill=(255, 236, 170))
    for gx in range(int(x + w / 4), int(x + w), int(w / 4)):                        # the grill
        d.line(P(gx, y, gx, y + h), fill=OUT, width=L(3))
    d.line(P(x, y + h / 2, x + w, y + h / 2), fill=OUT, width=L(3))
    sh = (60, 150, 90) if rnd.random() < 0.5 else (60, 120, 190)                    # shutters
    sh = _tint(sh, night)
    d.rectangle(P(x - 44, y - 6, x - 12, y + h + 6), fill=sh, outline=OUT, width=L(3))
    d.rectangle(P(x + w + 12, y - 6, x + w + 44, y + h + 6), fill=sh, outline=OUT, width=L(3))
    d.polygon([tuple(P(x - 30, y - 14)), tuple(P(x + w + 30, y - 14)), tuple(P(x + w + 10, y - 50)),
               tuple(P(x - 10, y - 50))], fill=_tint((210, 90, 70), night), outline=OUT)   # a little sunshade


def _cloth(d, P, L, x, y, kind, night):
    """A piece of clothing hanging from a line at (x, y)."""
    if kind == "saree":
        w, h = 360, 330
        base, edge = _tint((250, 204, 52), night), _tint((236, 40, 130), night)
        d.polygon([tuple(P(x, y)), tuple(P(x + w, y)), tuple(P(x + w - 10, y + h)), tuple(P(x + 10, y + h))],
                  fill=base, outline=OUT, width=L(5))
        d.rectangle(P(x + 10, y + h - 60, x + w - 10, y + h), fill=edge, outline=OUT, width=L(4))
        for i in range(12):                                                         # the scalloped edge
            sx = x + 14 + i * (w - 28) / 12
            d.pieslice(P(sx, y + h - 22, sx + (w - 28) / 12, y + h + 18), 0, 180, fill=edge, outline=OUT)
        rnd = random.Random(int(x))
        for _ in range(26):                                                         # red dots
            dx, dy = rnd.uniform(25, w - 25), rnd.uniform(25, h - 90)
            d.ellipse(P(x + dx - 7, y + dy - 7, x + dx + 7, y + dy + 7), fill=_tint((214, 36, 60), night))
        d.rectangle(P(x + w - 70, y, x + w - 30, y + h - 60), fill=_tint((236, 40, 130), night))
    elif kind == "kurta":
        c = _tint((250, 250, 246), night)
        d.polygon([tuple(P(x + 40, y)), tuple(P(x + 180, y)), tuple(P(x + 260, y + 60)), tuple(P(x + 220, y + 120)),
                   tuple(P(x + 190, y + 90)), tuple(P(x + 190, y + 300)), tuple(P(x + 30, y + 300)), tuple(P(x + 30, y + 90)),
                   tuple(P(x, y + 120)), tuple(P(x - 40, y + 60))], fill=c, outline=OUT, width=L(5))
        d.line(P(x + 110, y, x + 110, y + 140), fill=OUT, width=L(3))
    elif kind == "towel":
        d.rectangle(P(x, y, x + 170, y + 230), fill=_tint((250, 250, 250), night), outline=OUT, width=L(4))
        for k, col in enumerate(((220, 40, 50), (40, 80, 200), (220, 40, 50))):
            d.rectangle(P(x, y + 40 + k * 62, x + 170, y + 66 + k * 62), fill=_tint(col, night))
    elif kind == "shirt":
        c = _tint((90, 180, 230), night)
        d.polygon([tuple(P(x + 30, y)), tuple(P(x + 130, y)), tuple(P(x + 190, y + 50)), tuple(P(x + 160, y + 90)),
                   tuple(P(x + 140, y + 70)), tuple(P(x + 140, y + 200)), tuple(P(x + 20, y + 200)), tuple(P(x + 20, y + 70)),
                   tuple(P(x, y + 90)), tuple(P(x - 30, y + 50))], fill=c, outline=OUT, width=L(4))
    d.line(P(x + 6, y - 8, x + 6, y + 14), fill=(240, 180, 40), width=L(6))        # pegs


def _line(d, P, L, x0, x1, y, sag, items, night):
    pts = [tuple(P(x0 + (x1 - x0) * i / 20, y + sag * math.sin(math.pi * i / 20))) for i in range(21)]
    d.line(pts, fill=(60, 50, 60), width=L(4))
    for xx, kind in items:
        u = (xx - x0) / (x1 - x0)
        _cloth(d, P, L, xx, y + sag * math.sin(math.pi * max(0.0, min(1.0, u))), kind, night)


def _near(ps: float, night: bool) -> Image.Image:
    W, H = round(PW * ps), round(PH * ps)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d, P, L = _ctx(im, ps)
    rnd = random.Random(11)
    # the houses: (left, width, roof y, colour)
    houses, x, i = [], -40, 0
    order = [0, 3, 1, 2, 5, 4, 7, 6]
    while x < PW + 60:
        w = rnd.choice((430, 480, 520))
        houses.append((x, w, (300, 560, 380, 620, 330, 520)[i % 6], HOUSE_COLS[order[i % len(order)]]))
        x += w + (150 if i % 3 == 1 else 0)            # now and then a gali between two houses (the far layer shows)
        i += 1
    for hx, w, top, col in houses:
        wall = _tint(col, night)
        d.rectangle(P(hx, top, hx + w, WALL_TOP + 40), fill=wall, outline=OUT, width=L(6))
        d.rectangle(P(hx - 10, top - 40, hx + w + 10, top + 10), fill=tuple(int(v * 0.85) for v in wall),
                    outline=OUT, width=L(5))                                        # parapet
        for k in range(int(w / 70)):                                                # parapet pattern
            cx = hx + 35 + k * 70
            d.ellipse(P(cx - 12, top - 28, cx + 12, top - 4), fill=tuple(int(v * 0.7) for v in wall))
        floors = [top + 120, top + 120 + 330] if top < 400 else [top + 110]
        for fy in floors:
            for k in range(2 if w < 500 else 3):
                wx = hx + 70 + k * ((w - 140) / (2 if w < 500 else 3)) + 20
                _window(d, P, L, wx, fy, 110, 150, wall, night, rnd.random() < 0.7, rnd)
        if top < 400:                                                               # a balcony with a railing
            by = top + 300
            d.rectangle(P(hx + 30, by, hx + w - 30, by + 26), fill=tuple(int(v * 0.75) for v in wall), outline=OUT, width=L(4))
            d.line(P(hx + 30, by - 90, hx + w - 30, by - 90), fill=OUT, width=L(5))
            for rx in range(int(hx + 40), int(hx + w - 30), 34):
                d.line(P(rx, by - 90, rx, by), fill=OUT, width=L(3))
            for k in range(2):                                                      # potted plants on it
                px_ = hx + 80 + k * (w - 200)
                d.polygon([tuple(P(px_, by - 60)), tuple(P(px_ + 60, by - 60)), tuple(P(px_ + 50, by)), tuple(P(px_ + 10, by))],
                          fill=_tint((200, 100, 60), night), outline=OUT)
                for a in (-40, 0, 40):
                    d.ellipse(P(px_ + 30 + a * 0.8 - 28, by - 120, px_ + 30 + a * 0.8 + 28, by - 64), fill=_tint((80, 170, 80), night), outline=OUT)
        if rnd.random() < 0.6:                                                      # an AC unit
            ax = hx + w - 150
            ay = (floors[-1] + 40)
            d.rectangle(P(ax, ay, ax + 110, ay + 80), fill=_tint((232, 232, 236), night), outline=OUT, width=L(4))
            for gy in range(int(ay + 14), int(ay + 70), 14):
                d.line(P(ax + 12, gy, ax + 98, gy), fill=(150, 150, 160), width=L(2))
        dx = hx + w / 2 - 70                                                        # a door at street level
        d.rectangle(P(dx, WALL_TOP - 260, dx + 140, WALL_TOP + 40), fill=_tint((150, 90, 50), night), outline=OUT, width=L(5))
        d.rectangle(P(dx - 18, WALL_TOP - 290, dx + 158, WALL_TOP - 260), fill=_tint((210, 90, 70), night), outline=OUT, width=L(4))
        if night:                                                                   # the bulb over the door
            d.ellipse(P(dx + 50, WALL_TOP - 340, dx + 90, WALL_TOP - 300), fill=(255, 236, 160), outline=OUT, width=L(3))
    # electric poles and sagging wires
    poles = [380, 1320, 2260]
    for px_ in poles:
        d.rectangle(P(px_ - 16, 260, px_ + 16, WALL_TOP + 40), fill=(110, 110, 120), outline=OUT, width=L(4))
        d.rectangle(P(px_ - 90, 290, px_ + 90, 312), fill=(90, 90, 100), outline=OUT, width=L(3))
        d.rectangle(P(px_ - 50, 400, px_ + 30, 470), fill=(70, 74, 84), outline=OUT, width=L(3))   # a meter box
    for a, b in zip(poles, poles[1:]):
        for k, yy in enumerate((300, 300, 330)):
            off = (-80, 80, 0)[k]
            pts = [tuple(P(a + off + (b - a) * i / 20, yy + 70 * math.sin(math.pi * i / 20))) for i in range(21)]
            d.line(pts, fill=(30, 26, 36), width=L(3))
    # clotheslines with the washing
    _line(d, P, L, 520, 1220, 720, 40, [(560, "saree"), (950, "kurta"), (1100, "towel")], night)
    _line(d, P, L, 1620, 2500, 640, 50, [(1680, "shirt"), (1900, "towel"), (2120, "saree")], night)
    mid = im                                                                    # the houses: the middle layer
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))                                 # the wall and street: the near one
    d, P, L = _ctx(im, ps)
    # the low brick wall
    brick, mortar = _tint((206, 84, 56), night, 1.05), _tint((150, 60, 46), night)
    d.rectangle(P(0, WALL_TOP, PW, WALL_BOT), fill=mortar)
    bh, bw = 44, 120
    for r, y in enumerate(range(WALL_TOP + 30, WALL_BOT, bh)):
        off = 0 if r % 2 == 0 else bw / 2
        for bx in range(int(-bw + off), PW + bw, bw):
            shade = 0.9 + 0.2 * ((bx * 7 + r * 13) % 5) / 5
            d.rectangle(P(bx + 4, y + 4, bx + bw - 4, y + bh - 4), fill=tuple(min(255, int(v * shade)) for v in brick))
    d.rectangle(P(0, WALL_TOP - 10, PW, WALL_TOP + 30), fill=_tint((224, 214, 196), night), outline=OUT, width=L(5))
    d.line(P(0, WALL_BOT, PW, WALL_BOT), fill=OUT, width=L(5))
    # the street: paved, a drain along the wall, a few stones
    for y in range(round(WALL_BOT * ps), H):
        u = (y / ps - WALL_BOT) / (PH - WALL_BOT)
        c = _tint((196, 170, 140), night, 1.0 - 0.15 * u) if not night else _tint((176, 150, 130), night, 1.0 - 0.1 * u)
        d.line([(0, y), (W, y)], fill=c)
    d.rectangle(P(0, WALL_BOT, PW, WALL_BOT + 24), fill=_tint((120, 110, 110), night))
    for k in range(60):
        sx, sy = rnd.uniform(0, PW), rnd.uniform(WALL_BOT + 60, PH - 20)
        r = rnd.uniform(6, 14)
        d.ellipse(P(sx - r * 1.6, sy - r, sx + r * 1.6, sy + r), fill=_tint((150, 130, 116), night))
    return mid, im


# how much each layer moves with the camera (1 = with the people), and how much it zooms
DEPTH = {"far": (0.1, 0.15), "mid": (0.5, 0.55), "near": (1.0, 1.0), "front": (2.2, 1.8)}


@lru_cache(maxsize=4)
def layers(bid: str, ps: float):
    """(far RGB, mid RGBA, near RGBA) at ps pixels a unit."""
    night = bid == "flat_mohalla"
    mid, near = _near(ps, night)
    return _far(ps, night), mid, near


def draw(im: Image.Image, ps: float, bid: str):
    """The whole street flattened into one picture (for anything that wants a still)."""
    far, mid, near = layers(bid, ps)
    im.paste(far, (0, 0))
    im.paste(mid, (0, 0), mid)
    im.paste(near, (0, 0), near)


def view(bid: str, ps: float, cx: float, z: float, y0: float, G: float, FW: float, FH: float, w: int, h: int,
         blur: float = 0.0):
    """The shot's framing of each layer: {far: RGB, mid: RGBA, near: RGBA} at w x h. Further layers are framed
    a little wider and nearer the middle (they move less), and are more out of focus."""
    from PIL import ImageFilter
    out = {}
    for name, img in zip(("far", "mid", "near"), layers(bid, ps)):
        kx, kz = DEPTH[name]
        zz = 1 + (z - 1) * kz
        vw, vh = FW / zz, FH / zz
        cc = PW / 2 + (cx - PW / 2) * kx
        x0 = min(max(0.0, cc - vw / 2), PW - vw)
        yy = min(max(0.0, (G - G / zz) if name != "near" else y0), PH - vh)
        v = img.resize((w, h), Image.LANCZOS, box=(x0 * ps, yy * ps, (x0 + vw) * ps, (yy + vh) * ps))
        r = blur * {"far": 1.8, "mid": 1.3, "near": 1.0}[name] + (1.2 if name == "far" else 0)
        if r > 0.3:
            v = v.filter(ImageFilter.GaussianBlur(r))
        out[name] = v
    return out


def warp(img: Image.Image, box, kind: str, W: int, H: int) -> Image.Image:
    """Pre-shift a layer so that, once the camera crops the frame to `box`, the layer looks as if it had been
    cropped with less (far) or more (front) movement than the people: parallax."""
    kx, kz = DEPTH[kind]
    bx0, by0, bx1, by1 = box
    cw, ch = bx1 - bx0, by1 - by0
    zoom = W / cw
    zf = max(0.5, 1 + (zoom - 1) * kz)
    cwf, chf = W / zf, H / zf
    ccx = W / 2 + ((bx0 + bx1) / 2 - W / 2) * kx
    ky = 1 - (1 - kx) * 0.35                                    # up and down: less apart (so a crane shows the roofs)
    ccy = H / 2 + ((by0 + by1) / 2 - H / 2) * ky
    fx0 = min(max(0.0, ccx - cwf / 2), W - cwf) if cwf <= W else ccx - cwf / 2
    fy0 = min(max(0.0, ccy - chf / 2), H - chf) if chf <= H else ccy - chf / 2
    a, e = cwf / cw, chf / ch
    return img.transform((W, H), Image.AFFINE, (a, 0, fx0 - bx0 * a, 0, e, fy0 - by0 * e), resample=Image.BILINEAR)


@lru_cache(maxsize=4)
def front(bid: str, W: int, H: int) -> Image.Image:
    """The foreground, right in front of the camera and out of focus: paper bunting strung across the top and a
    tulsi pot and a bicycle wheel in the bottom corners. It moves more than everything else."""
    from PIL import ImageFilter
    night = bid == "flat_mohalla"
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    k = W / 1080
    lw = max(2, round(5 * k))
    pts = [(-0.1 * W + 1.2 * W * i / 30, 0.15 * H + 0.07 * H * math.sin(math.pi * i / 30)) for i in range(31)]
    d.line(pts, fill=(40, 30, 40, 255), width=lw)
    cols = [(236, 60, 90), (250, 200, 40), (60, 170, 220), (120, 200, 90), (240, 120, 40), (180, 90, 210)]
    for i in range(1, 30, 2):                                             # paper flags hanging from the string
        x, y = pts[i]
        c = _tint(cols[i % len(cols)], night) + (255,)
        fw, fh = 0.05 * W, 0.075 * H
        d.polygon([(x - fw / 2, y), (x + fw / 2, y), (x, y + fh)], fill=c, outline=(40, 30, 40, 255))
    # bottom left: a big clay matka on the ground, very close
    mx, my, mr = 0.02 * W, 1.02 * H, 0.17 * W
    d.ellipse([mx - mr, my - mr * 1.1, mx + mr, my + mr * 0.6], fill=_tint((196, 96, 52), night) + (255,), outline=(40, 30, 40, 255), width=lw)
    d.ellipse([mx - mr * 0.5, my - mr * 1.25, mx + mr * 0.5, my - mr * 0.95], fill=_tint((150, 70, 40), night) + (255,), outline=(40, 30, 40, 255), width=lw)
    d.arc([mx - mr * 0.8, my - mr * 0.7, mx + mr * 0.8, my - mr * 0.2], 200, 340, fill=_tint((240, 200, 150), night) + (255,), width=round(6 * k))
    # bottom right: the front wheel of a parked bicycle
    wx, wy, r = 1.0 * W, 0.95 * H, 0.2 * W
    d.ellipse([wx - r, wy - r, wx + r, wy + r], outline=(30, 30, 36, 255), width=round(16 * k))
    for j in range(12):
        a = math.radians(j * 30)
        d.line([(wx, wy), (wx + r * math.cos(a), wy + r * math.sin(a))], fill=(190, 190, 200, 255), width=max(1, round(3 * k)))
    d.line([(wx, wy), (wx - 0.08 * W, wy - 0.3 * H)], fill=_tint((200, 40, 50), night) + (255,), width=round(14 * k))
    return im.filter(ImageFilter.GaussianBlur(4 * k))
