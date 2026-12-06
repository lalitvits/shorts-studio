"""A side-on road that scrolls past: sky and clouds, a tree line, a white picket fence, a footpath and the road
(dashed lines). Two layers that repeat every TW units, so a rider can travel along it for as long as needed;
the far layer moves slower than the near one."""
from __future__ import annotations

import random
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

BID = "flat_road_side"
TW = 1600                    # one repeat of the scenery (world units)
FAR_SPEED, NEAR_SPEED = 320, 1000  # units a second the scenery slides by while riding
FPS = 15                     # (the blur matches how far it moves in one frame)
OUT = (40, 34, 40, 255)


def _hblur(im: Image.Image, n: int) -> Image.Image:
    """Horizontal motion blur over n pixels, wrapping round (the tile repeats)."""
    if n < 2:
        return im
    a = np.asarray(im.convert("RGBA"), dtype=np.float32)
    a[..., :3] *= a[..., 3:4] / 255.0                   # premultiplied, so the clear sky does not darken edges
    c = np.cumsum(np.concatenate([a[:, -n:], a], axis=1), axis=1)
    out = (c[:, n:] - c[:, :-n]) / n
    rgb = np.where(out[..., 3:4] > 0, out[..., :3] * 255.0 / np.maximum(out[..., 3:4], 1e-3), 0)
    res = np.concatenate([np.clip(rgb, 0, 255), out[..., 3:4]], axis=2).astype(np.uint8)
    return Image.fromarray(res, "RGBA").convert(im.mode)


@lru_cache(maxsize=4)
def layers(ps: float, G: int, FH: int, blurred: bool = False):
    if blurred:                                         # riding: smeared by the speed, as a camera sees it
        far, near = layers(ps, G, FH)
        return (_hblur(far, round(FAR_SPEED / FPS * ps * 0.8)),
                _hblur(near, round(NEAR_SPEED / FPS * ps * 0.8)))
    return _layers(ps, G, FH)


def _layers(ps: float, G: int, FH: int):
    """(far RGB, near RGBA) tiles, TW units wide, FH tall, at ps px per unit."""
    W, H = round(TW * ps), round(FH * ps)

    def P(x, y):
        return (round(x * ps), round(y * ps))

    far = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(far)
    for y in range(H):                                   # sky: deeper blue at the top
        u = y / max(1, H * 0.7)
        u = min(1.0, u)
        d.line([(0, y), (W, y)], fill=(round(92 + 120 * u), round(168 + 66 * u), round(232 + 20 * u)))
    rnd = random.Random(11)
    for i in range(5):                                   # clouds
        cx, cy = 160 + i * 320 + rnd.randint(-40, 40), 200 + rnd.randint(0, 360)
        for j in range(5):
            r = rnd.randint(40, 75)
            ox = (j - 2) * 55
            for dx in (0, TW, -TW):
                d.ellipse([*P(cx + ox - r + dx, cy - r * 0.8), *P(cx + ox + r + dx, cy + r * 0.8)], fill=(255, 255, 255))
    for i in range(14):                                  # distant bushes, two rows
        for row, (yb, col) in enumerate(((G - 600, (92, 160, 70)), (G - 560, (70, 140, 56)))):
            x = i * (TW / 14) + row * 50
            r = 95 + (i * 37 % 40)
            for dx in (0, TW, -TW):
                d.ellipse([*P(x - r + dx, yb - r * 0.75), *P(x + r + dx, yb + r * 0.75)], fill=col)
    for x in (230, 980, 1380):                           # a few big trees behind the fence
        for dx in (0, TW, -TW):
            d.rectangle([*P(x - 26 + dx, G - 900), *P(x + 26 + dx, G - 540)], fill=(116, 84, 58))
            for (ox, oy, r) in ((0, -960, 150), (-110, -880, 110), (110, -890, 115)):
                d.ellipse([*P(x + ox - r + dx, G + oy - r * 0.8), *P(x + ox + r + dx, G + oy + r * 0.8)],
                          fill=(64, 138, 58))
    d.rectangle([*P(0, G - 560), *P(TW, G - 420)], fill=(80, 150, 64))    # the grass strip by the fence
    far = far.filter(ImageFilter.GaussianBlur(1.2 * ps))

    near = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(near)
    lw = max(1, round(3 * ps))
    d.rectangle([*P(0, G - 470), *P(TW, G - 452)], fill=(250, 250, 250, 255), outline=OUT, width=lw)   # fence rails
    d.rectangle([*P(0, G - 540), *P(TW, G - 522)], fill=(250, 250, 250, 255), outline=OUT, width=lw)
    for i in range(0, TW, 40):                           # pickets
        d.polygon([P(i + 6, G - 420), P(i + 6, G - 575), P(i + 17, G - 592), P(i + 28, G - 575), P(i + 28, G - 420)],
                  fill=(255, 255, 255, 255), outline=OUT)
    d.rectangle([*P(0, G - 425), *P(TW, G - 300)], fill=(214, 168, 158, 255))   # the footpath wall
    d.rectangle([*P(0, G - 425), *P(TW, G - 410)], fill=(170, 128, 120, 255))
    for i in range(0, TW, 200):
        d.line([P(i, G - 410), P(i, G - 300)], fill=(190, 146, 138, 255), width=lw)
    d.rectangle([*P(0, G - 300), *P(TW, G - 268)], fill=(150, 150, 156, 255))   # the kerb
    d.rectangle([*P(0, G - 268), *P(TW, FH)], fill=(104, 104, 112, 255))        # the road
    rnd = random.Random(5)
    for _ in range(260):                                 # a little grit in the tarmac
        x, y = rnd.uniform(0, TW), rnd.uniform(G - 260, FH)
        d.line([P(x, y), P(x + rnd.uniform(6, 24), y)], fill=(118, 118, 126, 255), width=lw)
    d.rectangle([*P(0, G - 250), *P(TW, G - 242)], fill=(236, 236, 236, 255))   # edge line
    for i in range(0, TW, 260):                          # centre dashes
        d.rectangle([*P(i, G + 150), *P(i + 150, G + 166)], fill=(240, 240, 240, 255))
    return far, near


def view(ps: float, G: int, FW: int, FH: int, t: float, z: float, out_w: int, out_h: int, moving: bool = True):
    """The picture for time t at zoom z (centred like the other backgrounds), out_w x out_h pixels."""
    far, near = layers(ps, G, FH, moving)
    vw, vh = FW / z, FH / z
    y0 = G - G / z
    pic = Image.new("RGB", (round(vw * ps), round(vh * ps)))
    for layer, speed in ((far, FAR_SPEED), (near, NEAR_SPEED)):
        off = ((speed * t if moving else 0) % TW) * ps
        strip_w = round(vw * ps)
        x = round(off)
        top, bot = round(y0 * ps), round((y0 + vh) * ps)
        piece = Image.new(layer.mode, (strip_w, bot - top))
        done = 0
        while done < strip_w:                            # wrap round the repeat
            xs = (x + done) % layer.width
            take = min(strip_w - done, layer.width - xs)
            piece.paste(layer.crop((xs, top, xs + take, bot)), (done, 0))
            done += take
        if layer.mode == "RGBA":
            pic.paste(piece, (0, 0), piece)
        else:
            pic.paste(piece, (0, 0))
    return pic.resize((out_w, out_h), Image.LANCZOS)
