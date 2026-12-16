"""Flat cartoon style: simple vector characters, animated backgrounds and an automatic camera.

Everything here is drawn from shapes (no picture files), in the style of flat 2D street cartoons:
outlined characters (uncle in a cap and vest, aunty, boy, dog, cat), a city street with cars and birds,
and a camera that cuts between wide shots, singles, over-the-shoulder shots and close-ups, with a slow
drift inside every shot.

A scene uses this style when its background is one of the flat backgrounds or when any of its characters
has a flat look. Older looks (Rahul, Priya, ...) are redrawn as flat people with their own colours.
"""
from __future__ import annotations

import math
import random
import re
import zlib
from collections import OrderedDict
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

from .backgrounds import get_background, stamp as bg_stamp
from .catalog import BUILD_VALUES, FLAT_BACKGROUNDS, HEIGHT_VALUES, LOOKS, OUTFIT_COLORS
from .places import PLACES, animate as animate_place, draw_static as draw_place
from .realms import REALMS, animate as animate_realm, draw_static as draw_realm
from .rig import KEEP_EMOTION, PERSISTENT, SIT_ACTIONS, blink_amount
from . import bag, cinema, kitchen, mohalla, places_more, road_side, stick
from .three_d import INDOOR as INDOOR_3D, ROOMS as ROOMS_3D

OUT = (36, 31, 32)          # outline colour
OL = 5.5                    # outline width (world units)
FW, FH = 1080, 1920         # frame in world units (FW grows to 16:9 for a horizontal video, see set_orientation)
PANO_W = 2600               # width of a flat / 3D-room background panorama (world units)
PX0 = 0.0                   # where a portrait-width (1080) layout starts inside a wider frame


def set_orientation(landscape: bool) -> None:
    """Portrait 9:16 (the default) or horizontal 16:9. A horizontal frame is the same 1920-tall world seen
    wider: the backgrounds are drawn wider and the cast is laid out as in portrait, centred in the frame."""
    global FW, PANO_W, PX0
    nfw = round(FH * 16 / 9) if landscape else 1080
    if nfw == FW:
        return
    FW, PANO_W = nfw, (nfw + 520 if landscape else 2600)
    PX0 = (FW - 1080) / 2
    _panorama.cache_clear()
STRONG = {"angry", "shocked", "surprised", "crying", "laughing", "scared", "excited"}
# where the camera looks in a place whose key part must stay in view (picture x): next to the bathroom door
VIEW_CENTRE = {"flat_car": 1300, "flat_bathroom": 1720, "flat_bonfire": 1300, "flat_road": 1300}
# the camera move that suits a line's emotion (when the line's move is "auto")
MOVE_FOR = {"scared": "push_in", "worried": "push_in", "sad": "push_in", "crying": "push_in",
            "thinking": "push_in", "shocked": "punch_in", "surprised": "punch_in", "angry": "shake",
            "happy": "pull_out", "laughing": "pull_out", "relieved": "pull_out", "proud": "low",
            "excited": "punch_in", "embarrassed": "pull_out", "confused": "dutch", "disgusted": "dutch"}
MOVE_CYCLE = ("push_in", "arc", "pan", "crane_down", "pull_out", "dolly", "tilt_up", "arc_rev", "crane_up")
# a long line is covered by several shots (like an editor cutting between angles): this long at most per shot
COVER_S = 2.6
WHIP_S = 0.16           # a whip-pan blur at a cut between two moving shots (seconds)
SHOTS = ("auto", "wide", "single", "ots", "close")
PHONE_ACTIONS = {"use_phone", "sit_phone", "phone_call", "sit_call", "squat_call", "bed_call"}
# actions a character keeps doing while someone else talks (on top of the rig's long activities)
FLAT_PERSIST = PERSISTENT | {"side_hug", "side_hug_r", "sit_floor", "squat", "warm_hands", "squat_call", "cook", "hold_jug", "lower_jug", "hand_on_shoulder", "look_camera", "go_to_bag", "dance"} | \
    stick.STAYS | stick.LOOPS
TWO_PERSON = {"grab_hand", "hand_on_shoulder"} | stick.TWO_PERSON
# actions that need the whole body in the shot (no medium shot from the knees up)
FULL_BODY = {"walk", "walk_in", "walk_out", "run_in", "run_out", "jump", "dance", "sit", "sit_phone", "sit_tea",
             "sit_read", "sit_eat", "sit_sleep", "ride_in", "ride_out", "ride_cycle", "step_back", "appear",
             "go_to_bag", "cook", "turn_off_gas", "cover_kadhai", "hold_jug", "lower_jug", "throw"} | set(stick.SLAPSTICK)
SMOOTH_ACTIONS = {"eat", "sit_eat", "drink_tea", "sit_tea", "cook"} | set(stick.SLAPSTICK)   # drawn at 15 poses a second even when silent            # the actor walks up to the nearest other character
MOVE_S = 0.5                                              # seconds that walk-up takes


def three_d_unit():
    from .three_d import UNIT
    return UNIT


def _h(*parts) -> int:
    return zlib.crc32("|".join(map(str, parts)).encode())


def _mix(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


# ===================================================================== looks
def flat_spec(look: dict) -> dict:
    """The flat drawing recipe for any look (flat looks have their own; older looks get one from their colours)."""
    if look.get("style") in ("flat", "3d"):
        return look["flat"]
    fem = bool(look.get("female"))
    if look.get("outfit") == "saree":
        return dict(kind="human", skin=(240, 192, 152), top="kurta", top_color=(236, 222, 190), accent=(150, 40, 50),
                    bottom="dress", bottom_color=(150, 40, 50), hat=None, hair="bun", hair_color=(150, 150, 160),
                    mustache=False, female=True, height=0.95, bindi=True)
    return dict(kind="human", skin=look.get("skin", (200, 140, 95)),
                top="kurta" if fem else "tshirt", top_color=look.get("shirt", (60, 120, 200)),
                accent=_mix(look.get("shirt", (60, 120, 200)), 0.7),
                bottom="dress" if fem else "pants", bottom_color=look.get("pants", (40, 50, 70)), hat=None,
                hair="long" if fem else "short", hair_color=look.get("hair", (50, 35, 28)),
                mustache=False, female=fem, height=0.97 * look.get("scale", 1.0), bindi=fem)


def char_spec(c: dict) -> dict:
    """A character's drawing recipe with their own height, build and outfit colour on top of the look's."""
    sp = dict(flat_spec(LOOKS[c["look"]]))
    if sp.get("kind") == "3d":
        sp["fallback"] = dict(sp["fallback"])
    h, b, o = c.get("height"), c.get("build"), c.get("outfit")
    base = sp.get("height", 1.0)
    if h in HEIGHT_VALUES:
        sp["height"] = HEIGHT_VALUES[h]
    elif isinstance(h, (int, float)) and h:
        sp["height"] = base * h                       # a number: relative (1.1 = 10% taller)
    if b in BUILD_VALUES:
        sp["build"] = BUILD_VALUES[b]
    elif isinstance(b, (int, float)) and b:
        sp["build"] = b
    if o and isinstance(OUTFIT_COLORS.get(o), tuple):
        sp["top_color"] = OUTFIT_COLORS[o]
        if sp.get("kind") == "3d":
            sp["fallback"]["top_color"] = OUTFIT_COLORS[o]
            sp["model"] = sp["model"].split("@")[0] + "@%02x%02x%02x" % OUTFIT_COLORS[o]   # the 3D model in that colour
    if c.get("injured") and sp.get("kind") == "3d":   # injured: a bandage round the head
        sp["model"] = sp["model"] + "+bandage"
    if c.get("vehicle") in ("bike", "scooter"):       # rides a motorbike / scooter in every scene (any look)
        sp["vehicle"] = c["vehicle"]
        if c.get("vehicle_model") in ("built",):       # our Blender-built vehicle instead of a .glb file of the user's
            sp["vehicle_model"] = c["vehicle_model"]
        vc = str(c.get("vehicle_color") or "")
        if re.fullmatch(r"#?[0-9a-fA-F]{6}", vc):
            vc = vc.lstrip("#")
            sp["vehicle_color"] = tuple(int(vc[i:i + 2], 16) for i in (0, 2, 4))
    pl = c.get("pillion")                             # someone riding behind on the vehicle: another look
    if pl and sp.get("vehicle") and LOOKS.get(pl.get("look") if isinstance(pl, dict) else pl):
        pc = pl if isinstance(pl, dict) else {"look": pl}
        psp = char_spec(pc)
        psp["vehicle"] = "seat"                         # sits on the seat: no vehicle of their own
        psp["hug"] = bool(pc.get("hug"))                # clinging to the rider, arms round them, head on their back
        if pc.get("mood"):
            psp["pmood"] = str(pc["mood"])
        sp["pillion"] = psp
    return sp


# things a character holds (PROP_LABELS): which hand pose goes with each
ONE_HAND = {"phone": ("ik", 62, -650), "glass": ("ik", 62, -640), "whisky_glass": ("ik", 62, -640), "bottle": ("ik", 62, -640), "cola": ("ik", 62, -640),
            "cup": ("ik", 50, -690),
            "flowers": ("ik", 60, -680), "thali": ("ik", 80, -690), "chappal": ("fk", 30, 20),
            "umbrella": ("ik", 36, -790), "suitcase": ("fk", 14, 4), "lathi": ("fk", 12, -6), "bag": None,
            "cutting_chai": ("ik", 56, -660), "kulhad": ("ik", 56, -660), "veg_basket": ("fk", 18, 6),
            "sabzi_bag": ("fk", 14, 4)}
FOODS = {"burger", "chips", "samosa", "jalebi", "vada_pav", "banana", "apple", "mango", "orange", "grapes", "watermelon", "tomato", "onion",
         "potato", "carrot", "brinjal", "chilli", "cabbage", "cucumber", "lemon", "cauliflower", "bhindi", "garlic", "peas",
         "bhutta", "coconut"}
for _f in FOODS:
    ONE_HAND[_f] = ("ik", 62, -660)
# (the left arm's x is mirrored: a positive x is out to the left)
TWO_HAND = {"book": (("ik", -55, -700), ("ik", 55, -700)), "newspaper": (("ik", 130, -720), ("ik", 130, -720)),
            "laptop": (("ik", 70, -690), ("ik", 70, -690)), "parcel": (("ik", -48, -610), ("ik", 48, -610)),
            "jug": (("ik", 0, -690), ("ik", 110, -720)), "plate_samosa": (("ik", 20, -640), ("ik", 80, -640)),
            "tasla": (("ik", 150, -560), ("ik", 150, -560))}
BUSY_HANDS = {"clap", "cry", "facepalm", "wipe_tears", "punch", "slap", "throw", "grab_hand", "cover_kadhai",
              "hold_jug", "lower_jug", "turn_off_gas", "cook", "use_phone", "sit_phone", "phone_call", "sit_call", "read_book",
              "sit_read", "drink_tea", "sit_tea", "eat", "sit_eat", "hold_parcel", "hide_behind", "think",
              "arms_crossed", "cheer", "dance", "jump", "stop2", "step_back", "hand_on_shoulder", "ride"}


def hold_prop(pose: dict, prop: str, action: str):
    """Put the held prop in the character's hands (keeps the action's own prop when it has one)."""
    if prop in ("glass", "whisky_glass", "bottle", "cola", "cutting_chai", "kulhad") and pose.get("prop") == "cup":
        pose["prop"] = prop
        if prop in ("bottle", "cola"):          # a bottle: tipped up to the mouth, head back, eyes shut, gulping
            sw = pose.get("lift", 0.0)
            pose["prop"] = prop + "_swig"
            pose["swig"] = sw
            pose["R"] = ("ik", 60 + 20 * sw, -700 - 200 * sw)
            if sw < 0.35:                       # not up at the mouth yet: held upright
                pose["prop"] = prop
            pose["head_dy"] = pose.get("head_dy", 0) - 22 * sw
            pose["head_dx"] = pose.get("head_dx", 0) + 8 * sw
            if sw > 0.5:
                pose["eyes"] = "closed"
                pose["chew"] = 0.18 + 0.12 * abs(math.sin(sw * 40))
        return
    if prop in FOODS and pose.get("prop") == "snack":                  # eating it
        pose["prop"] = prop
        return
    if prop == "cycle":
        if not pose.get("ride"):
            pose["cycle"] = True
            if action not in BUSY_HANDS:
                pose["R"] = ("ik", 150, -500)
        return
    if pose.get("prop") or action in BUSY_HANDS:
        if prop == "bag":
            pose["bag"] = True
        elif prop == "blanket":
            pose["blanket"] = True
        return
    if prop == "bag":
        pose["bag"] = True
    elif prop == "blanket":
        pose["blanket"] = True
    elif prop == "lathi":
        pose["lathi"] = True
    elif prop in TWO_HAND:
        pose["L"], pose["R"] = TWO_HAND[prop]
        pose["prop"] = prop
    elif ONE_HAND.get(prop):
        pose["R"] = ONE_HAND[prop]
        pose["prop"] = "phone_hand" if prop == "phone" else prop


SIT_DROP = 175            # how much lower a seated body is (character units)
# Actions that get a seated character up off the sofa for the rest of the scene
STAND_UP = {"walk", "walk_in", "walk_out", "run_in", "run_out", "jump", "dance", "step_back", "wake_jolt",
            "run_across", "cartoon_run", "chase", "sneak_in", "tiptoe", "lie_sleep", "sleep_stand", "kick",
            "fight_cloud", "crash_wall", "invisible_wall", "go_to_bag", "grab_hand", "hand_on_shoulder", "poke",
            "shake_awake", "cook", "slip_fall", "fall_face", "fly_away", "faint", "laugh_floor", "ride_in",
            "ride_out", "ride_cycle", "throw", "punch", "slap", "hold_jug", "turn_off_gas", "cover_kadhai"}


CHARPAI_BGS = {"flat_village_aangan"}                 # a village courtyard: sit on a charpai
LOG_BGS = {"flat_moon_field", "flat_tubewell_night"}            # outdoors at night: sit on a log (no daylight grading)
LEDGE_BGS = {"flat_rooftop", "flat_sea_face"}             # a rooftop terrace: sit on the parapet ledge
TUBEWELL_BGS = {"flat_tubewell_night"}   # fields at night: sit on the tubewell's concrete tank
CAR_BGS = {"flat_car"}                    # a seated character here gets a car seat
DINING_BGS = {"flat_restaurant"}         # a seated character here gets a wooden dining chair
OFFICE_BGS = {"flat_office", "office"}     # a seated character here gets a boss's chair and a desk


def _whisky_bottle(d, P, k, o, lw, x, y):
    """A square amber whisky bottle: black cap, clear shoulder, a slanted black label with gold borders and gold
    lettering (no brand), and a small black age plate."""
    amber, deep = (214, 120, 30, 240), (170, 80, 20, 245)
    d.rounded_rectangle([*P(x - 70, y - 300), *P(x + 70, y)], radius=12 * k, fill=amber, outline=o, width=lw)
    d.rectangle([*P(x - 70, y - 300), *P(x - 40, y)], fill=deep)                                       # side shade
    d.polygon([P(x - 70, y - 300), P(x + 70, y - 300), P(x + 26, y - 350), P(x - 26, y - 350)],
              fill=(230, 214, 190, 200), outline=o)                                                   # glass shoulder
    d.rectangle([*P(x - 26, y - 400), *P(x + 26, y - 350)], fill=(230, 214, 190, 200), outline=o, width=lw)
    d.rectangle([*P(x - 30, y - 450), *P(x + 30, y - 398)], fill=(24, 24, 26, 255), outline=o, width=lw)  # cap
    d.line([P(x - 22, y - 425), P(x + 22, y - 425)], fill=(212, 170, 80, 255), width=max(1, round(3 * k)))
    lab = [P(x - 70, y - 160), P(x + 70, y - 230), P(x + 70, y - 160), P(x - 70, y - 90)]              # slanted label
    d.polygon(lab, fill=(18, 18, 20, 255), outline=(212, 170, 80, 255))
    for off in (8, -8):
        d.line([P(x - 70, y - 160 + off), P(x + 70, y - 230 + off)] if off < 0 else
               [P(x - 70, y - 90 - off), P(x + 70, y - 160 - off)], fill=(212, 170, 80, 255), width=max(1, round(3 * k)))
    for i in range(3):                                                                               # gold lettering
        yy = -150 - i * 0 
        d.line([P(x - 44 + i * 2, y - 140 - i * 6), P(x + 44, y - 184 - i * 6)], fill=(224, 186, 96, 255),
               width=max(1, round((6 if i == 1 else 3) * k)))
    d.rectangle([*P(x - 34, y - 56), *P(x + 34, y - 30)], fill=(18, 18, 20, 255), outline=(212, 170, 80, 255))
    d.line([P(x - 6, y - 50), P(x - 6, y - 36)], fill=(224, 186, 96, 255), width=max(1, round(3 * k)))
    d.line([P(x + 4, y - 50), P(x + 10, y - 36)], fill=(224, 186, 96, 255), width=max(1, round(3 * k)))
    d.line([P(x + 50, y - 290), P(x + 50, y - 20)], fill=(255, 220, 160, 160), width=max(1, round(5 * k)))  # glint


def _rocks_glass(d, P, k, o, lw, x, y):
    """A cut-crystal rocks glass of whisky over ice, standing on a round wooden coaster."""
    d.ellipse([*P(x - 80, y - 14), *P(x + 80, y + 16)], fill=(92, 58, 34, 255), outline=o, width=lw)    # coaster
    d.polygon([P(x - 62, y - 150), P(x + 62, y - 150), P(x + 54, y), P(x - 54, y)], fill=(236, 242, 246, 200),
              outline=o)
    d.polygon([P(x - 58, y - 84), P(x + 58, y - 84), P(x + 54, y - 6), P(x - 54, y - 6)], fill=(214, 130, 40, 235))
    for cx_, cy_ in ((-22, -96), (18, -104), (0, -62)):
        d.polygon([P(x + cx_ - 22, y + cy_ - 18), P(x + cx_ + 18, y + cy_ - 24), P(x + cx_ + 24, y + cy_ + 14),
                   P(x + cx_ - 16, y + cy_ + 20)], fill=(250, 236, 200, 220), outline=(255, 255, 255, 255))
    for i in range(4):
        yy = y - 50 + i * 12
        d.line([P(x - 52, yy), P(x - 18, yy + 12), P(x + 18, yy), P(x + 52, yy + 12)],
               fill=(255, 230, 190, 200), width=max(1, round(2 * k)))


@lru_cache(maxsize=8)
def _prop_picture(name: str, height: int):
    """assets/props/<name>.png (a cut-out picture with transparency), scaled to this height in pixels, or None."""
    from .config import ASSETS_DIR
    p = ASSETS_DIR / "props" / f"{name}.png"
    if not p.exists() or height < 4:
        return None
    pic = Image.open(p).convert("RGBA")
    return pic.resize((max(1, round(pic.width * height / pic.height)), height), Image.LANCZOS)


def _paste_prop(im, name, x, bottom, height) -> bool:
    """Put a picture prop standing on the floor at (x, bottom); False when there is no such picture."""
    pic = _prop_picture(name, round(height))
    if pic is None:
        return False
    im.paste(pic, (round(x - pic.width / 2), round(bottom - pic.height)), pic)
    return True


def _floor_snacks(im, W, H, wide=True):
    """On the floor in front: a bottle with a plain label, two open packets of namkeen with bits spilt, a steel jug."""
    k = W / 1080 * (0.9 if wide else 1.15)
    d = ImageDraw.Draw(im, "RGBA")
    cx, fy = W / 2, H - 70 * k

    def P(x, y):
        return (cx + x * k, fy + y * k)
    o = OUT + (255,)
    lw = max(1, round(4 * k))
    for dx, ang in ((-330, -10), (160, 12)):                                                               # packets
        pts = [P(dx, -60), P(dx + 150, -80 + ang), P(dx + 160, 30), P(dx - 10, 40)]
        d.polygon(pts, fill=(236, 110, 40, 255), outline=o)
        d.ellipse([*P(dx + 40, -40), *P(dx + 110, 10)], fill=(250, 210, 60, 255), outline=o, width=lw)
        for j in range(6):
            bx = dx + 30 * j - 40
            d.ellipse([*P(bx, 50 + (j % 2) * 14), *P(bx + 18, 64 + (j % 2) * 14)], fill=(200, 140, 70, 255))
    if not _paste_prop(im, "whisky_bottle", cx - 20 * k, fy - 0 * k, 470 * k):     # your own picture, if present
        _whisky_bottle(d, P, k, o, lw, -20, -10)          # in front of the packets
    if not _paste_prop(im, "rocks_glass", cx + 150 * k, fy + 30 * k, 230 * k):
        _rocks_glass(d, P, k, o, lw, 130, 20)
    d.rounded_rectangle([*P(330, -150), *P(460, 30)], radius=12 * k, fill=(200, 206, 214, 255), outline=o, width=lw)
    d.arc([*P(430, -120), *P(500, -20)], 270, 90, fill=o, width=max(1, round(10 * k)))                   # jug handle
    d.ellipse([*P(330, -160), *P(460, -130)], fill=(150, 200, 230, 255), outline=o, width=lw)


def _party_fx(im, W, H, t, pulse=None):
    """Party effects over the room: coloured disco beams sweeping from the top corners on the beat, and ₹500 notes
    fluttering down."""
    k = W / 1080
    beat = pulse if pulse is not None else 0.5 + 0.5 * math.sin(t * 2 * math.pi * 2.0)   # flashes on the beat
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cols = ((255, 60, 160), (60, 200, 255), (255, 220, 60), (140, 255, 120))
    for i, (ox, sign) in enumerate(((0, 1), (W, -1), (W * 0.3, 1), (W * 0.7, -1))):
        ang = math.radians(60 + 25 * math.sin(t * 1.3 + i * 1.7)) * sign
        L = H * 1.3
        tip = (ox + math.sin(ang) * L, math.cos(abs(ang)) * L)
        spread = 0.12
        a2 = (ox + math.sin(ang + spread) * L, math.cos(abs(ang + spread)) * L)
        d.polygon([(ox, 0), tip, a2], fill=cols[(i + int(t * 2)) % 4] + (int(40 + 50 * beat),))
    rnd = random.Random(7)
    for n in range(12):                                   # ₹500 notes falling and turning
        x0 = rnd.uniform(0, W)
        sp = rnd.uniform(160, 260) * k
        y = ((t * sp + rnd.uniform(0, H)) % (H + 200 * k)) - 100 * k
        x = x0 + 40 * k * math.sin(t * 2 + n)
        w, h = 110 * k * abs(math.cos(t * 3 + n)) + 20 * k, 52 * k
        d.rounded_rectangle([x - w / 2, y - h / 2, x + w / 2, y + h / 2], radius=6 * k, fill=(196, 174, 150, 230),
                            outline=(110, 90, 70, 255), width=max(1, round(2 * k)))
        if w > 70 * k:
            d.text((x - 18 * k, y - 12 * k), "500", fill=(90, 70, 60, 255))
    im.alpha_composite(layer)


def _cctv_hud(d, size, t, k):
    """A security camera's screen furniture: a blinking red REC dot, CAM 02, a ticking date and time, corner marks."""
    w, h = size
    f = _hud_font(max(8, round(34 * k)))
    m = 40 * k
    if int(t * 2) % 2 == 0:
        d.ellipse([m, h * 0.13, m + 26 * k, h * 0.13 + 26 * k], fill=(230, 30, 30))
    d.text((m + 40 * k, h * 0.13 - 6 * k), "REC", font=f, fill=(255, 255, 255))
    d.text((w - m - d.textlength("CAM 02", font=f), h * 0.13 - 6 * k), "CAM 02", font=f, fill=(255, 255, 255))
    s_ = 47 * 60 + 12 + int(t)
    d.text((m, h - m - 120 * k), "12-08-2025  23:%02d:%02d" % (s_ // 60 % 60, s_ % 60), font=f, fill=(255, 255, 255))
    L_, wd = 70 * k, max(2, round(5 * k))
    for cx, cy, sx, sy in ((m, h * 0.11, 1, 1), (w - m, h * 0.11, -1, 1), (m, h - m - 40 * k, 1, -1), (w - m, h - m - 40 * k, -1, -1)):
        d.line([(cx, cy), (cx + sx * L_, cy)], fill=(255, 255, 255), width=wd)
        d.line([(cx, cy), (cx, cy + sy * L_)], fill=(255, 255, 255), width=wd)


@lru_cache(maxsize=8)
def _hud_font(px):
    for fp in ("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(fp, px)
        except Exception:  # noqa: BLE001
            pass
    return ImageFont.load_default()


def _witness_box(im, W, H, top, k):
    """The witness box in court: a polished wooden rail across the frame from `top` down, with raised panels, and a
    slim microphone on a gooseneck rising from it."""
    d = ImageDraw.Draw(im, "RGBA")
    top = max(H * 0.35, min(H * 0.92, top))
    cap = max(8, 30 * k)
    d.rectangle([0, top + cap, W, H], fill=(128, 72, 36, 255), outline=OUT + (255,), width=max(1, round(5 * k)))
    d.rectangle([-10, top, W + 10, top + cap], fill=(156, 92, 46, 255), outline=OUT + (255,), width=max(1, round(5 * k)))
    pw = W / 3
    for i in range(3):
        d.rectangle([i * pw + 30 * k, top + cap + 40 * k, (i + 1) * pw - 30 * k, H + 10], outline=(92, 50, 24, 255),
                    width=max(1, round(5 * k)))
    d.rectangle([0, top + cap, W, top + cap + 8 * k], fill=(90, 50, 24, 120))
    mx = W * 0.82                                                                           # the microphone
    d.line([(mx, top), (mx, top - 90 * k), (mx - 50 * k, top - 170 * k)], fill=(40, 40, 44, 255), width=max(2, round(7 * k)))
    d.ellipse([mx - 80 * k, top - 200 * k, mx - 30 * k, top - 150 * k], fill=(30, 30, 34, 255), outline=OUT + (255,))


def _parapet(im, W, H, top, k):
    """A rooftop's low plastered wall across the frame from `top` down: cream plaster with a darker coping on top,
    a few cracks and stains, and a potted tulsi plant on it at one side."""
    d = ImageDraw.Draw(im, "RGBA")
    top = max(H * 0.35, min(H * 0.92, top))
    cap = max(8, 34 * k)
    d.rectangle([0, top + cap, W, H], fill=(236, 222, 190, 255), outline=OUT + (255,), width=max(1, round(5 * k)))
    d.rectangle([-10, top, W + 10, top + cap], fill=(206, 186, 150, 255), outline=OUT + (255,), width=max(1, round(5 * k)))
    d.rectangle([0, top + cap, W, top + cap + 10 * k], fill=(180, 160, 128, 140))           # shadow under the coping
    for x0, y0, x1, y1 in ((0.12, 0.3, 0.18, 0.55), (0.78, 0.25, 0.83, 0.5)):             # cracks
        d.line([(W * x0, top + cap + (H - top) * y0), (W * (x0 + x1) / 2 + 6 * k, top + cap + (H - top) * (y0 + y1) / 2),
                (W * x1, top + cap + (H - top) * y1)], fill=(150, 130, 100, 255), width=max(1, round(3 * k)))
    d.ellipse([W * 0.55, top + cap + (H - top) * 0.45, W * 0.75, top + cap + (H - top) * 0.7], fill=(200, 180, 140, 90))


def _dining_table(im, W, H, wide=True):
    """A restaurant table across the bottom of the frame: white tablecloth, plates with leftovers, steel glasses of
    water, a small bowl and the black bill folder."""
    k = W / 1080 * (0.8 if wide else 1.1)
    d = ImageDraw.Draw(im, "RGBA")
    cx, top = W / 2, H - 230 * k

    def E(x0, y0, x1, y1, fill, w=4):
        d.ellipse([cx + x0 * k, top + y0 * k, cx + x1 * k, top + y1 * k], fill=fill, outline=OUT + (255,),
                  width=max(1, round(w * k)))

    def R(x0, y0, x1, y1, r, fill, w=5):
        d.rounded_rectangle([cx + x0 * k, top + y0 * k, cx + x1 * k, top + y1 * k], radius=r * k, fill=fill,
                            outline=OUT + (255,), width=max(1, round(w * k)))
    d.polygon([(cx - 560 * k, top + 60 * k), (cx + 560 * k, top + 60 * k), (cx + 640 * k, H + 10), (cx - 640 * k, H + 10)],
              fill=(246, 242, 232, 255), outline=OUT + (255,))                                # tablecloth
    d.line([(cx - 560 * k, top + 60 * k), (cx + 560 * k, top + 60 * k)], fill=OUT + (255,), width=max(1, round(5 * k)))
    for px, (food, fc) in ((-300, (1, (220, 150, 60))), (260, (1, (190, 70, 50)))):          # plates + leftovers
        E(px - 150, 90, px + 150, 190, (255, 255, 255, 255))
        E(px - 110, 105, px + 110, 175, (236, 236, 236, 255), 2)
        E(px - 60, 120, px + 40, 160, fc + (255,), 2)
    R(420, -10, 480, 120, 8, (200, 204, 212, 255), 4)                                         # steel glasses
    R(-470, 0, -410, 130, 8, (200, 204, 212, 255), 4)
    E(-80, 100, 60, 150, (210, 214, 220, 255))                                               # a small bowl
    R(40, 190, 230, 250, 6, (30, 30, 34, 255), 3)                                            # the bill folder
    d.rectangle([cx + 60 * k, top + 202 * k, cx + 120 * k, top + 212 * k], fill=(214, 180, 90, 255))


def _medicine_table(im, W, H, cx, k, top=None):
    """A low wooden table across the bottom of the frame in front of an injured friend: tablet strips, a syrup bottle,
    a pill box and a glass of water. cx: the frame x to centre it on; k: its size (1 = a close shot)."""
    d = ImageDraw.Draw(im, "RGBA")
    top = H - 250 * k if top is None else top
    o = OUT + (255,)
    lw = max(1, round(5 * k))
    d.polygon([(cx - 620 * k, top), (cx + 620 * k, top), (cx + 720 * k, top + 70 * k), (cx - 720 * k, top + 70 * k)],
              fill=(150, 96, 58, 255), outline=o, width=lw)                                      # the table top
    d.rectangle([cx - 720 * k, top + 70 * k, cx + 720 * k, max(H + 10, top + 80 * k)], fill=(118, 72, 42, 255), outline=o, width=lw)
    d.line([(cx - 700 * k, top + 110 * k), (cx + 700 * k, top + 110 * k)], fill=(96, 58, 34, 255), width=max(1, round(3 * k)))

    def strip(x, y, w, h, ang, tint):                                                            # a blister strip of tablets
        s = Image.new("RGBA", (int(w * k) + 8, int(h * k) + 8), (0, 0, 0, 0))
        sd = ImageDraw.Draw(s)
        sd.rounded_rectangle([2, 2, w * k + 2, h * k + 2], radius=6 * k, fill=(214, 218, 226, 255), outline=o, width=max(1, round(3 * k)))
        sd.rectangle([2, 2, w * k + 2, 2 + h * k * 0.22], fill=tint + (255,))
        for i in range(2):
            for j in range(4):
                bx, by = 2 + w * k * (0.2 + 0.6 * i), 2 + h * k * (0.36 + 0.17 * j)
                sd.ellipse([bx - 11 * k, by - 9 * k, bx + 11 * k, by + 9 * k], fill=(250, 250, 252, 255), outline=(150, 156, 166, 255), width=max(1, round(2 * k)))
        s = s.rotate(ang, expand=True, resample=Image.BICUBIC)
        im.paste(s, (int(x - s.width / 2), int(y - s.height / 2)), s)
    strip(cx - 120 * k, top + 10 * k, 90, 190, 62, (200, 40, 50))
    strip(cx + 10 * k, top + 20 * k, 90, 190, -70, (40, 110, 200))
    d.rounded_rectangle([cx - 470 * k, top - 140 * k, cx - 380 * k, top + 20 * k], radius=14 * k,
                        fill=(120, 58, 24, 235), outline=o, width=lw)                            # syrup bottle
    d.rectangle([cx - 455 * k, top - 175 * k, cx - 395 * k, top - 138 * k], fill=(246, 246, 246, 255), outline=o, width=lw)
    d.rectangle([cx - 465 * k, top - 90 * k, cx - 385 * k, top - 20 * k], fill=(246, 238, 220, 255))
    d.line([(cx - 455 * k, top - 60 * k), (cx - 395 * k, top - 60 * k)], fill=(200, 40, 50, 255), width=max(1, round(5 * k)))
    d.rectangle([cx - 340 * k, top - 60 * k, cx - 200 * k, top + 25 * k], fill=(250, 250, 250, 255), outline=o, width=lw)   # pill box
    d.line([(cx - 340 * k, top - 30 * k), (cx - 200 * k, top - 30 * k)], fill=(40, 150, 90, 255), width=max(1, round(8 * k)))
    d.polygon([(cx + 300 * k, top - 160 * k), (cx + 420 * k, top - 160 * k), (cx + 410 * k, top + 25 * k), (cx + 310 * k, top + 25 * k)],
              fill=(214, 234, 244, 120), outline=o, width=lw)                                    # a glass of water
    d.polygon([(cx + 306 * k, top - 90 * k), (cx + 414 * k, top - 90 * k), (cx + 410 * k, top + 22 * k), (cx + 310 * k, top + 22 * k)],
              fill=(150, 200, 230, 110))
    d.line([(cx + 325 * k, top - 145 * k), (cx + 330 * k, top + 10 * k)], fill=(255, 255, 255, 170), width=max(1, round(6 * k)))


def _feast_table(im, W, H, cx, k, top):
    """A low wooden table loaded for guests: a stack of rotis, bowls of dal, paneer, sabzi and raita, a mound of
    rice, pakoras on a plate and glasses of lassi."""
    d = ImageDraw.Draw(im, "RGBA")
    o = OUT + (255,)
    lw = max(1, round(4 * k))
    d.polygon([(cx - 520 * k, top), (cx + 520 * k, top), (cx + 600 * k, top + 80 * k), (cx - 600 * k, top + 80 * k)],
              fill=(176, 130, 86, 255), outline=o, width=lw)
    d.rectangle([cx - 600 * k, top + 80 * k, cx + 600 * k, top + 130 * k], fill=(140, 100, 62, 255), outline=o, width=lw)
    for lx in (-560, 520):
        d.rectangle([cx + lx * k, top + 130 * k, cx + (lx + 40) * k, max(H + 10, top + 140 * k)], fill=(120, 84, 50, 255), outline=o, width=lw)

    def bowl(x, y, r, food, steel=(210, 212, 218)):
        d.ellipse([cx + (x - r) * k, top + (y - r * 0.45) * k, cx + (x + r) * k, top + (y + r * 0.45) * k], fill=steel + (255,), outline=o, width=lw)
        d.ellipse([cx + (x - r * 0.8) * k, top + (y - r * 0.32) * k, cx + (x + r * 0.8) * k, top + (y + r * 0.28) * k], fill=food + (255,))
    for i in range(4):                                               # the stack of rotis
        d.ellipse([cx - 470 * k, top + (8 - i * 9) * k, cx - 270 * k, top + (58 - i * 9) * k], fill=(222, 182, 120, 255), outline=(150, 110, 60, 255), width=lw)
    d.ellipse([cx - 120 * k, top + 0 * k, cx + 80 * k, top + 70 * k], fill=(240, 240, 236, 255), outline=o, width=lw)   # rice
    d.ellipse([cx - 90 * k, top - 20 * k, cx + 50 * k, top + 40 * k], fill=(250, 250, 246, 255))
    bowl(-200, 70, 62, (226, 170, 40))                               # dal
    bowl(150, 20, 60, (200, 90, 40))                                 # paneer gravy
    bowl(300, 70, 55, (120, 150, 50))                                # sabzi
    bowl(40, 95, 50, (240, 236, 220))                                # raita
    d.ellipse([cx + 330 * k, top - 30 * k, cx + 500 * k, top + 30 * k], fill=(210, 212, 218, 255), outline=o, width=lw)   # pakoras
    for i in range(5):
        px_ = cx + (360 + (i % 3) * 40) * k
        py_ = top + (-14 + (i // 3) * 22) * k
        d.ellipse([px_ - 22 * k, py_ - 14 * k, px_ + 22 * k, py_ + 14 * k], fill=(196, 130, 50, 255), outline=(140, 80, 30, 255), width=max(1, lw // 2))
    for gx in (-540, 470):                                           # glasses of lassi
        d.polygon([(cx + gx * k, top - 110 * k), (cx + (gx + 70) * k, top - 110 * k), (cx + (gx + 62) * k, top + 20 * k), (cx + (gx + 8) * k, top + 20 * k)],
                  fill=(246, 240, 226, 235), outline=o)


def _party_table(im, W, H, t, wide=True, pulse=None):
    """A low wooden coffee table at the bottom of the frame with a Bluetooth speaker on it that pulses to the beat
    (glowing purple ring, little music notes), a steel glass and a remote."""
    k = W / 1080 * (0.8 if wide else 1.1)
    d = ImageDraw.Draw(im, "RGBA")
    cx, top = W / 2, H - 150 * k                        # low, at the bottom edge (in front of the knees)

    def R(x0, y0, x1, y1, r, fill, w=5):
        d.rounded_rectangle([cx + x0 * k, top + y0 * k, cx + x1 * k, top + y1 * k], radius=r * k, fill=fill,
                            outline=OUT + (255,), width=max(1, round(w * k)))
    R(-420, 40, 420, 90, 12, (150, 92, 52, 255))                                    # table top
    R(-400, 86, 400, 130, 8, (120, 72, 40, 255))
    for lx in (-380, 330):
        R(lx, 126, lx + 50, 320, 6, (110, 64, 34, 255))
    beat = pulse if pulse is not None else 0.5 + 0.5 * math.sin(t * 2 * math.pi * 2.0)   # the real beat, or ~120 bpm
    pump = 1.0 + 0.08 * beat
    sw, sh = 210 * pump, 140 * pump
    R(-sw / 2, 40 - sh, sw / 2, 40, 34, (34, 30, 44, 255))                          # the speaker
    rcx, rcy = cx, top + (40 - sh / 2) * k
    for rr_, col in ((46, (150, 80, 230, int(140 + 110 * beat))), (30, (40, 36, 52, 255)), (14, (190, 120, 255, 255))):
        d.ellipse([rcx - rr_ * pump * k, rcy - rr_ * pump * k, rcx + rr_ * pump * k, rcy + rr_ * pump * k], fill=col)
    for i in range(3):                                                              # music notes floating up
        u = (t * 0.6 + i / 3) % 1.0
        nx = cx + (-120 + 120 * i + 30 * math.sin(t * 3 + i)) * k
        ny = top + (-180 - 260 * u) * k
        a_ = int(255 * (1 - u))
        d.ellipse([nx - 14 * k, ny - 10 * k, nx + 14 * k, ny + 10 * k], fill=(150, 80, 230, a_))
        d.line([(nx + 12 * k, ny), (nx + 12 * k, ny - 50 * k)], fill=(150, 80, 230, a_), width=max(1, round(6 * k)))
    R(250, -60, 300, 40, 6, (200, 204, 212, 255), 4)                                # steel glass
    R(-330, 20, -220, 40, 6, (40, 40, 46, 255), 3)                                  # remote


def _fridge_frame(im, W, H, t, open_=1.0):
    """The inside of a fridge around the edges of the frame (we look out of it at the person in the kitchen), its
    cold light, and the door that swings open at the start (open_ 0..1)."""
    k = W / 1080
    d = ImageDraw.Draw(im, "RGBA")

    def P(pts):
        return [(x * k, y * k) for x, y in pts]
    wall, edge = (226, 236, 242, 255), (196, 210, 220, 255)
    d.polygon(P([(0, 0), (150, 150), (150, 1640), (0, 1920)]), fill=wall, outline=OUT + (255,))        # left wall
    d.polygon(P([(1080, 0), (930, 150), (930, 1640), (1080, 1920)]), fill=wall, outline=OUT + (255,))  # right wall
    d.polygon(P([(0, 0), (1080, 0), (930, 150), (150, 150)]), fill=edge, outline=OUT + (255,))         # top
    d.rounded_rectangle(P([(440, 40), (640, 100)]), radius=14 * k, fill=(255, 252, 226, 255))             # light
    d.polygon(P([(0, 1920), (150, 1640), (930, 1640), (1080, 1920)]), fill=(206, 224, 234, 255), outline=OUT + (255,))
    d.line(P([(150, 1640), (930, 1640)]), fill=OUT + (255,), width=max(1, round(6 * k)))                 # shelf edge
    for i, (x, h, col) in enumerate(((60, 300, (60, 150, 220)), (1000, 340, (230, 70, 60)))):            # bottles
        d.rounded_rectangle(P([(x - 40, 1640 - h), (x + 40, 1640)]), radius=16 * k, fill=col + (255,),
                            outline=OUT + (255,), width=max(1, round(4 * k)))
    for cx, col in ((330, (214, 40, 36)), (470, (170, 200, 70)), (620, (250, 176, 40)), (760, (214, 40, 36))):
        d.ellipse(P([(cx - 70, 1700), (cx + 70, 1850)]), fill=col + (255,), outline=OUT + (255,),
                  width=max(1, round(5 * k)))                                                         # fruit tops
    glow = Image.new("RGBA", im.size, (220, 240, 255, 40))                                            # cold light
    im.alpha_composite(glow)
    if open_ < 1.0:                              # the door swinging open toward the left, light pouring in
        w = 1080 * (1 - open_)
        d.polygon(P([(0, -60 * open_), (w, 60 * open_), (w, 1920 - 60 * open_), (0, 1920 + 60 * open_)]),
                  fill=(244, 246, 250, 255), outline=OUT + (255,))
        if w > 120:
            d.rounded_rectangle(P([(w - 90, 760), (w - 60, 1160)]), radius=12 * k, fill=(170, 176, 186, 255))
        if open_ > 0:
            flash = Image.new("RGBA", im.size, (255, 255, 240, int(120 * (1 - open_))))
            im.alpha_composite(flash)


def draw_office_chair(im, x, ground, u, width=1.0):
    """A tall red leather office chair (a boss's chair), drawn before the character who sits in it."""
    pen = Pen(im, x, ground, u)
    hw = 300 * width
    red, dark, light = (168, 36, 34), (120, 22, 24), (200, 70, 60)

    def rr(x0, y0, x1, y1, r, fill):
        pen.d.rounded_rectangle(pen.box(x0, y0, x1, y1), radius=max(1, round(r * u)), fill=fill,
                                outline=OUT, width=pen.wd(OL))
    rr(-hw + 40, -820, hw - 40, -230, 90, red)                       # high back
    for yy in (-700, -560, -420):                                    # buttoned leather
        for xx in (-hw * 0.45, 0, hw * 0.45):
            pen.circle(xx, yy, 9, dark, 0)
    pen.arc(-hw + 80, -800, -hw + 220, -600, 200, 260, 10, light)
    rr(-hw + 20, -320, hw - 20, -210, 30, dark)                      # seat
    for ax in (-hw - 10, hw - 70):                                   # arm rests
        rr(ax, -420, ax + 80, -250, 26, red)
    pen.limb([(0, -210), (0, -70)], 34, (70, 70, 76))               # stem and base
    pen.limb([(-180, -40), (180, -40)], 24, (70, 70, 76))


def draw_desk(im, x, ground, u):
    """A big wooden office desk with files, drawn in front of the character sitting behind it."""
    pen = Pen(im, x, ground, u)
    wood, dark, top = (128, 72, 40), (96, 52, 28), (150, 88, 50)

    def rr(x0, y0, x1, y1, r, fill, w=OL):
        pen.d.rounded_rectangle(pen.box(x0, y0, x1, y1), radius=max(1, round(r * u)), fill=fill,
                                outline=OUT, width=pen.wd(w))
    for k, (dx, n) in enumerate(((-420, 5), (-300, 3), (330, 6), (450, 4))):     # stacks of files
        for i in range(n):
            col = (250, 248, 240) if (i + k) % 3 else (236, 232, 216)
            rr(dx - 70, -402 - (i + 1) * 26, dx + 70, -402 - i * 26, 4, col, 3)
    rr(-560, -410, 560, -364, 10, top)                               # desk top
    rr(-540, -368, 540, 0, 6, wood)                                  # front
    for x0 in (-500, 40):                                            # panels
        rr(x0, -330, x0 + 460, -40, 8, dark, 3)
    pen.circle(0, -200, 10, (230, 196, 90), 3)


SOFA_HW = 285            # half width of the armchair (character units, times the sitter's build)
SEAT_TOP = -300          # top of the seat cushion: the sitter's hips rest here


def _sofa_pen(im, x, ground, u):
    pen = Pen(im, x, ground, u)

    def rr(x0, y0, x1, y1, r, fill):
        pen.d.rounded_rectangle(pen.box(x0, y0, x1, y1), radius=max(1, round(r * u)), fill=fill,
                                outline=OUT, width=pen.wd(OL))
    return pen, rr


def draw_sofa(im, x, ground, u, width=1.0):
    """An armchair (cream cushions, wooden frame), centred at pixel x on the floor at pixel `ground`, in character
    units of u pixels: the back, the seat and the base, drawn before the character who sits in it. The arms are
    drawn after the character (draw_sofa_front), so the sitter is inside the chair."""
    pen, rr = _sofa_pen(im, x, ground, u)
    hw = SOFA_HW * width
    cream, dark, light = (238, 222, 182), (222, 200, 152), (250, 238, 206)
    wood_d = (112, 64, 28)
    for lx in (-hw + 30, hw - 60):                                   # short wooden legs
        rr(lx, -46, lx + 30, 0, 4, wood_d)
    rr(-hw + 10, -760, hw - 10, -260, 70, cream)                     # tall backrest, behind the shoulders
    rr(-hw + 60, -700, hw - 60, -330, 50, light)                     # back cushion
    rr(-hw + 20, SEAT_TOP + 40, hw - 20, -52, 22, dark)              # seat base (seen between the shins)
    rr(-hw + 40, SEAT_TOP - 26, hw - 40, SEAT_TOP + 56, 30, light)   # seat cushion: the hips rest on it
    pen.line([(-hw + 60, SEAT_TOP + 44), (hw - 60, SEAT_TOP + 44)], (206, 184, 140), 6)


def draw_dining_chair(im, x, ground, u, width=1.0):
    """In a restaurant: a wooden dining chair with a slatted back and a red seat pad."""
    pen, rr = _sofa_pen(im, x, ground, u)
    hw = SOFA_HW * width * 0.8
    wood, wood_d, pad = (150, 92, 50), (112, 64, 28), (170, 50, 46)
    for lx in (-hw + 10, hw - 50):                                   # legs and back posts
        rr(lx, -800, lx + 40, 0, 10, wood_d)
    rr(-hw + 10, -800, hw - 10, -730, 20, wood)                      # top rail
    for sx in (-0.45, 0.0, 0.45):                                    # slats
        rr(sx * hw - 18, -730, sx * hw + 18, SEAT_TOP - 20, 8, wood)
    rr(-hw, SEAT_TOP - 20, hw, SEAT_TOP + 50, 14, wood)              # seat frame
    rr(-hw + 20, SEAT_TOP - 40, hw - 20, SEAT_TOP + 10, 18, pad)     # seat pad


def draw_car_seat(im, x, ground, u, width=1.0):
    """In a car: a tan leather bucket seat, its stitched back and a headrest behind the head."""
    pen, rr = _sofa_pen(im, x, ground, u)
    hw = SOFA_HW * width * 0.8
    tan, tan2, sew = (190, 140, 92), (206, 158, 108), (160, 114, 72)
    for sx in (-0.16, 0.16):                                         # headrest posts
        rr(sx * hw - 8, -700, sx * hw + 8, -600, 4, (170, 170, 176))
    rr(-hw * 0.4, -840, hw * 0.4, -680, 50, tan)                    # headrest
    rr(-hw, -640, hw, SEAT_TOP + 10, 60, tan)                       # the back
    for sx in (-0.5, 0.0, 0.5):
        rr(sx * hw - 6, -590, sx * hw + 6, SEAT_TOP - 30, 4, sew)
    rr(-hw * 1.05, SEAT_TOP - 40, hw * 1.05, SEAT_TOP + 70, 30, tan2)  # the cushion


def draw_car_front(im, x, ground, u):
    """In front of the driver: the steering column and the wheel, seen at an angle, over the sitter's knees."""
    pen = Pen(im, x, ground, u)
    blk, blk2 = (40, 40, 44), (64, 64, 70)
    cx, cy = 300, -580
    pen.poly([(cx, cy - 20), (cx + 420, cy + 40), (cx + 420, cy + 110), (cx, cy + 40)], blk2)      # the column
    pen.ellipse(cx - 95, cy - 230, cx + 95, cy + 230, None, 38, blk)                                 # the rim
    pen.ellipse(cx - 95, cy - 230, cx + 95, cy + 230, None, 6, OUT)
    pen.ellipse(cx - 60, cy - 192, cx + 60, cy + 192, None, 6, OUT)
    pen.poly([(cx - 30, cy - 40), (cx + 30, cy - 40), (cx + 30, cy + 40), (cx - 30, cy + 40)], blk)  # the hub
    for dy in (-110, 110):
        pen.line([(cx, cy), (cx, cy + dy)], blk, 22)


def _doorway(im, w, h, u):
    """Looking at a door from the hallway: the wall round the doorway, its wooden frame, and the door swinging
    open away from us (u: 0 shut .. 1 open), so whoever stands behind it is revealed."""
    d = ImageDraw.Draw(im)
    o = (30, 22, 18)
    L, R, T, B = round(w * 0.17), round(w * 0.83), round(h * 0.1), round(h * 0.93)
    wall = (186, 168, 150)
    d.rectangle([0, 0, w, T], fill=wall); d.rectangle([0, 0, L, h], fill=wall); d.rectangle([R, 0, w, h], fill=wall)
    d.rectangle([0, B, w, h], fill=(120, 92, 66))                            # the floor at the threshold
    fw = max(3, round(w * 0.035))
    d.rectangle([L - fw, T - fw, R + fw, B], outline=(120, 78, 44), width=fw)   # the wooden door frame
    # (a switch board beside the door)
    sx = round(w * 0.06); d.rounded_rectangle([sx, round(h * 0.45), sx + round(w * 0.06), round(h * 0.5)], radius=3,
                                              fill=(236, 232, 224), outline=o, width=1)
    a = u * math.radians(82)
    c, sn = math.cos(a), math.sin(a)
    if c < 0.03:
        return
    W = R - L
    far = L + W * c                                                          # the free edge, swinging away
    dy = (B - T) * 0.07 * sn                                                 # (it shrinks as it moves away)
    leaf = [(L, T), (far, T + dy), (far, B - dy), (L, B)]
    shade = 1 - 0.35 * sn
    d.polygon(leaf, fill=tuple(round(v * shade) for v in (150, 98, 58)), outline=o)
    for (y1, y2) in ((0.08, 0.45), (0.55, 0.92)):                            # two raised panels
        pts = []
        for fx, fy in ((0.14, y1), (0.86, y1), (0.86, y2), (0.14, y2)):
            x = L + (far - L) * fx
            top, bot = T + dy * fx, B - dy * fx
            pts.append((x, top + (bot - top) * fy))
        d.polygon(pts, outline=tuple(round(v * shade) for v in (110, 70, 40)), width=max(1, fw // 3))
    kx = L + (far - L) * 0.86; ky = T + (B - T) * 0.52
    r = max(2, round(w * 0.012))
    d.ellipse([kx - r, ky - r, kx + r, ky + r], fill=(214, 176, 72), outline=o)   # the knob


def draw_ledge(im, x, ground, u, width=1.0):
    """A rooftop: the concrete parapet ledge to sit on (a lighter cap slab, plaster seams, a few cracks)."""
    pen, rr = _sofa_pen(im, x, ground, u)
    hw = SOFA_HW * width * 1.7
    wall, wall_d, cap = (150, 142, 160), (118, 110, 130), (196, 190, 204)
    rr(-hw, SEAT_TOP + 10, hw, 0, 6, wall)                           # the wall
    for xx in (-hw * 0.5, 0, hw * 0.5):                                # plaster seams
        pen.line([(xx, SEAT_TOP + 40), (xx, -10)], wall_d, 6)
    pen.line([(-hw * 0.72, SEAT_TOP + 90), (-hw * 0.64, SEAT_TOP + 170), (-hw * 0.68, SEAT_TOP + 230)], wall_d, 5)
    pen.line([(hw * 0.3, SEAT_TOP + 60), (hw * 0.36, SEAT_TOP + 140)], wall_d, 5)
    rr(-hw - 30, SEAT_TOP - 30, hw + 30, SEAT_TOP + 20, 8, cap)       # the cap slab they sit on


def draw_tubewell(im, x, ground, u, width=1.0):
    """Fields: a tubewell's concrete tank to sit on (weathered plaster, a step, moss at the foot) with its thick
    black pipe rising behind and bending over into the tank."""
    pen, rr = _sofa_pen(im, x, ground, u)
    hw = SOFA_HW * width * 1.9
    wall, wall_d, cap, pipe = (132, 130, 124), (100, 98, 94), (164, 160, 150), (34, 36, 40)
    rr(hw * 0.35, SEAT_TOP - 520, hw * 0.35 + 70, SEAT_TOP - 10, 30, pipe)          # the pipe, up from behind
    rr(hw * 0.35, SEAT_TOP - 560, hw + 140, SEAT_TOP - 490, 34, pipe)               # bending over
    rr(hw + 70, SEAT_TOP - 560, hw + 140, SEAT_TOP - 300, 30, pipe)                 # and down into the tank
    rr(hw * 0.35 - 14, SEAT_TOP - 300, hw * 0.35 + 84, SEAT_TOP - 270, 8, (54, 56, 60))   # a flange
    rr(-hw, SEAT_TOP + 10, hw, 0, 6, wall)                                          # the tank wall
    rr(-hw - 60, SEAT_TOP + 200, -hw + 40, 0, 6, wall_d)                            # a step at the side
    for xx in (-hw * 0.4, hw * 0.25):                                               # seams and cracks
        pen.line([(xx, SEAT_TOP + 40), (xx + 20, -10)], wall_d, 6)
    pen.line([(-hw * 0.75, SEAT_TOP + 80), (-hw * 0.66, SEAT_TOP + 160), (-hw * 0.7, SEAT_TOP + 220)], wall_d, 5)
    rr(-hw, -60, hw, 0, 6, (84, 100, 70))                                           # damp moss at the foot
    rr(-hw - 26, SEAT_TOP - 30, hw + 26, SEAT_TOP + 20, 8, cap)                     # the edge they sit on


def draw_charpai(im, x, ground, u, width=1.0):
    """A village charpai to sit on: a wooden frame, criss-cross woven jute rope, turned legs."""
    pen, rr = _sofa_pen(im, x, ground, u)
    hw = SOFA_HW * width * 1.35
    wood, wood_d, rope, rope_d = (146, 100, 58), (104, 68, 38), (206, 178, 120), (164, 134, 82)
    for lx in (-hw + 10, hw - 50):                                   # the legs (turned, thicker in the middle)
        rr(lx, SEAT_TOP + 10, lx + 40, 0, 10, wood_d)
        rr(lx - 8, SEAT_TOP + 70, lx + 48, SEAT_TOP + 150, 20, wood)
    rr(-hw - 10, SEAT_TOP - 40, hw + 10, SEAT_TOP + 30, 10, rope)    # the woven bed, seen edge-on
    for i in range(int(hw * 2 / 40)):                                # the criss-cross weave
        xx = -hw + i * 40
        pen.line([(xx, SEAT_TOP - 34), (xx + 34, SEAT_TOP + 24)], rope_d, 4)
        pen.line([(xx + 34, SEAT_TOP - 34), (xx, SEAT_TOP + 24)], rope_d, 4)
    rr(-hw - 20, SEAT_TOP + 10, hw + 20, SEAT_TOP + 50, 8, wood)     # the side rail


def draw_log(im, x, ground, u, width=1.0):
    """Outdoors: a fallen log lying across the ground to sit on (bark, rings on the cut end, a little moss)."""
    pen, rr = _sofa_pen(im, x, ground, u)
    hw = SOFA_HW * width * 1.25
    bark, bark_d, moss = (124, 84, 50), (92, 60, 34), (110, 150, 70)
    rr(-hw, SEAT_TOP - 20, hw, 0, 150, bark)                         # the trunk, lying sideways
    for i, yy in enumerate((SEAT_TOP + 40, SEAT_TOP + 120, SEAT_TOP + 200)):   # bark grooves
        pen.line([(-hw + 90 + 30 * i, yy), (hw - 160 + 20 * i, yy + 10)], bark_d, 8)
    pen.d.ellipse(pen.box(hw - 150, SEAT_TOP - 20, hw + 20, 0), fill=(206, 160, 104), outline=OUT, width=pen.wd(OL))
    for r_ in (90, 55, 22):                                          # growth rings on the cut end
        cx_, cy_ = hw - 65, (SEAT_TOP - 20) / 2
        pen.d.ellipse(pen.box(cx_ - r_ * 0.55, cy_ - r_, cx_ + r_ * 0.55, cy_ + r_), outline=(160, 112, 66), width=pen.wd(5))
    rr(-hw + 60, SEAT_TOP - 30, -hw + 260, SEAT_TOP + 10, 20, moss)   # moss on top


def draw_sofa_front(im, x, ground, u, width=1.0):
    """The armchair's wooden arms, drawn over the sides of the character sitting in it."""
    pen, rr = _sofa_pen(im, x, ground, u)
    hw = SOFA_HW * width
    wood, wood_d = (150, 88, 40), (112, 64, 28)
    for ax in (-hw - 6, hw - 78):
        rr(ax, -470, ax + 84, -46, 32, wood)
        pen.line([(ax + 16, -444), (ax + 66, -444)], wood_d, 8)


def is_flat_look(look_id: str) -> bool:
    return LOOKS.get(look_id, {}).get("style") in ("flat", "3d")


# ===================================================================== pen
class Pen:
    """Draws in character units: origin at the feet, y up is negative. s = pixels per unit."""

    def __init__(self, im, ox, oy, s):
        self.img = im
        self.d = ImageDraw.Draw(im)
        self.ox, self.oy, self.s = ox, oy, s

    def p(self, x, y):
        return (self.ox + x * self.s, self.oy + y * self.s)

    def box(self, x0, y0, x1, y1):
        a, b = self.p(x0, y0), self.p(x1, y1)
        return [min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]) + 0.01, max(a[1], b[1]) + 0.01]

    def wd(self, w):
        return max(1, round(w * self.s))

    def ellipse(self, x0, y0, x1, y1, fill, ol=OL, color=OUT):
        self.d.ellipse(self.box(x0, y0, x1, y1), fill=fill, outline=color if ol else None, width=self.wd(ol) if ol else 0)

    def circle(self, cx, cy, r, fill, ol=OL, color=OUT):
        self.ellipse(cx - r, cy - r, cx + r, cy + r, fill, ol, color)

    def poly(self, pts, fill, ol=OL, color=OUT):
        q = [self.p(*a) for a in pts]
        self.d.polygon(q, fill=fill)
        if ol:
            self.d.line(q + [q[0], q[1]], fill=color, width=self.wd(ol), joint="curve")

    def line(self, pts, fill, w):
        q = [self.p(*a) for a in pts]
        self.d.line(q, fill=fill, width=self.wd(w), joint="curve")
        r = w * self.s / 2
        for x, y in (q[0], q[-1]):
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=fill)

    def limb(self, pts, w, fill, ol=OL):
        """A thick outlined stroke with round ends (arms, legs, tails)."""
        self.line(pts, OUT, w + 2 * ol)
        self.line(pts, fill, w)

    def arc(self, x0, y0, x1, y1, a0, a1, w, color=OUT):
        self.d.arc(self.box(x0, y0, x1, y1), a0, a1, fill=color, width=self.wd(w))

    def pie(self, x0, y0, x1, y1, a0, a1, fill, ol=OL):
        self.d.pieslice(self.box(x0, y0, x1, y1), a0, a1, fill=fill, outline=OUT if ol else None,
                        width=self.wd(ol) if ol else 0)


def _sup(cx, cy, a, b, n=2.6, steps=56):
    pts = []
    for i in range(steps):
        th = 2 * math.pi * i / steps
        c, s = math.cos(th), math.sin(th)
        pts.append((cx + a * math.copysign(abs(c) ** (2 / n), c), cy + b * math.copysign(abs(s) ** (2 / n), s)))
    return pts


def _ik(sx, sy, tx, ty, l1, l2, side, down=False):
    """Elbow position for a two-bone arm reaching (tx, ty); the elbow bends outward (or down, for hand-to-mouth:
    the elbow drops in front of the chest and the forearm comes up from below, not across the face)."""
    dx, dy = tx - sx, ty - sy
    d = max(abs(l1 - l2) + 1, min(l1 + l2 - 0.5, math.hypot(dx, dy)))
    base = math.atan2(dy, dx)
    a = math.acos(max(-1, min(1, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d))))
    c1 = (sx + l1 * math.cos(base + a), sy + l1 * math.sin(base + a))
    c2 = (sx + l1 * math.cos(base - a), sy + l1 * math.sin(base - a))
    e = (c1 if c1[1] > c2[1] else c2) if down else (c1 if c1[0] * side > c2[0] * side else c2)
    k = d / max(1e-6, math.hypot(dx, dy))
    return e, (sx + dx * k, sy + dy * k)


def _fk(sx, sy, a_deg, e_deg, l1, l2, side):
    a = math.radians(a_deg)
    ex, ey = sx + l1 * side * math.sin(a), sy + l1 * math.cos(a)
    b = math.radians(a_deg + e_deg)
    return (ex, ey), (ex + l2 * side * math.sin(b), ey + l2 * math.cos(b))


# ===================================================================== poses
HIP_T = ("ik", 126, -520)


# gestures a talking character cycles through, by emotion
TALK_CYCLE = {
    "neutral": ("explain", "point", "hips", "explain", "shrug"), "happy": ("explain", "wave", "hips", "explain"),
    "angry": ("hips_point", "wag_finger", "point", "hips_point", "explain"),
    "worried": ("explain", "stop2", "shrug", "explain"), "excited": ("explain", "point", "cheer", "explain"),
    "proud": ("hips", "point", "hips", "thumbs_up"), "confused": ("shrug", "think", "shrug", "explain"),
    "relieved": ("explain", "hips", "explain"), "surprised": ("stop2", "explain", "point"),
    "shocked": ("stop2", "explain", "stop2"), "sad": ("explain", "shrug", "explain"),
    "embarrassed": ("shrug", "explain", "facepalm"),
}


def _talk_style(key: str) -> str:
    return ["hips_point", "hips_point", "hips", "explain", "point", "hips"][_h(key) % 6]


FLAT_ALIAS = {"scratch_head": "think", "forehead_slap": "facepalm", "jump_joy": "cheer", "drag": "grab_hand", "point_laugh": "point", "chest_laugh": "explain", "open_sway": "shrug", "hair_swipe": "think", "croon": "explain"}


def pose_for(action: str, emotion: str, t: float, speaking: bool, key: str = "") -> dict:
    """Arms, body offsets and prop for a flat human. Arm specs are for the right arm (side +1)."""
    s = math.sin
    p = dict(L=("fk", 12, -6), R=("fk", 12, -6), dx=0.0, dy=3 * s(t * 2.3), head_dx=0.0, head_dy=0.0,
             walk=0.0, prop=None, eyes_dir=0.0)
    action = FLAT_ALIAS.get(action, action)          # 3D-only reactions: the nearest flat pose
    if action == "talk":
        cycle = TALK_CYCLE.get(emotion)
        if speaking and cycle:                      # a new gesture every ~1.2 s while talking (lively, not frozen)
            action = cycle[(int(t / 1.2) + _h(key)) % len(cycle)]
        else:
            action = {"angry": "hips_point", "laughing": "hips", "crying": "cry", "scared": "stop2",
                      "proud": "hips", "thinking": "think", "confused": "shrug", "excited": "explain"}.get(
                emotion, _talk_style(key))
    elif action == "idle":
        action = {"angry": "hips", "proud": "hips", "crying": "cry", "thinking": "think", "scared": "stop2",
                  "laughing": "hips", "bored": "arms_crossed"}.get(emotion, "rest")
    if action == "rest":
        pass
    elif action == "hips":
        p["L"] = p["R"] = HIP_T
    elif action == "hips_point":
        p["L"] = HIP_T
        p["R"] = ("fk", 96 + 5 * s(t * 5), -6 + 6 * s(t * 3))
    elif action == "point":
        p["R"] = ("fk", 96 + 5 * s(t * 5), -6 + 6 * s(t * 3))
    elif action == "punch":                 # same rhythm as the 3D punch and its hit sound
        out = (t * 2.4) % 1 < 0.4
        p["R"] = ("fk", 92, -4) if out else ("fk", 50, -118)
        p["L"] = ("fk", 45, -122)
        p["dx"] = 22.0 if out else 0.0
    elif action == "slap":
        swung = (t * 1.3) % 1 >= 0.45
        p["R"] = ("fk", 72, -25) if swung else ("fk", 140, 15)
        p["L"] = HIP_T
        p["dx"] = 12.0 if swung else 0.0
    elif action == "explain":
        w = 12 * s(t * 4.5)
        p["L"] = ("fk", 40, 62 + w)
        p["R"] = ("fk", 40, 62 - w)
    elif action == "wave":
        p["R"] = ("fk", 150, 22 + 28 * s(t * 9))
        p["L"] = HIP_T
    elif action in ("think",):
        p["R"] = ("ik", 32, -812)
        p["L"] = ("ik", 60, -650)
        p["eyes_dir"] = 1.0
    elif action == "facepalm":
        p["R"] = ("ik", 18, -905)
        p["head_dy"] = 10
    elif action in ("thumbs_up", "ok_sign"):
        p["R"] = ("fk", 70, 70)
        p["L"] = HIP_T
    elif action == "stop":
        p["R"] = ("fk", 85, 70)
    elif action == "stop2":
        p["L"] = p["R"] = ("fk", 70, 80 + 5 * s(t * 14))
    elif action == "arms_crossed":
        p["L"] = ("ik", -50, -640)
        p["R"] = ("ik", -40, -660)
    elif action == "shrug":
        p["L"] = p["R"] = ("fk", 48, 85)
        p["head_dx"] = 6 * s(t * 3)
    elif action == "look_around":
        p["head_dx"] = 14 * s(t * 2.2)
        p["eyes_dir"] = s(t * 2.2)
    elif action == "walk":
        p["walk"] = t
        p["L"] = ("fk", 10 + 18 * s(t * 8), -10)
        p["R"] = ("fk", 10 - 18 * s(t * 8), -10)
        p["dy"] = -6 * abs(s(t * 8))
    elif action == "jump":
        p["dy"] = -110 * abs(s(t * 4.5))
        p["L"] = p["R"] = ("fk", 150, 10)
    elif action in ("cheer", "dance"):
        p["L"] = ("fk", 150 + 10 * s(t * 7), 15)
        p["R"] = ("fk", 150 - 10 * s(t * 7), 15)
        if action == "dance":
            p["dx"] = 22 * s(t * 5)
            p["dy"] = -18 * abs(s(t * 10))
    elif action == "clap":
        g = 18 + 24 * abs(s(t * 9))
        p["L"] = ("ik", -g, -660)
        p["R"] = ("ik", g, -660)
    elif action == "cry":
        p["L"] = ("ik", -38, -890)
        p["R"] = ("ik", 38, -890)
        p["head_dy"] = 8
        p["dy"] += 4 * s(t * 16)
    elif action in ("use_phone", "sit_phone"):
        p["sit"] = action == "sit_phone"
        p["R"] = ("ik", 30, -700)
        p["L"] = ("ik", -10, -690)
        p["prop"] = "phone"
        p["head_dy"] = 10
    elif action == "sit_floor":            # sitting on the floor, back to the wall, a glass resting on one knee
        p["floorsit"] = True
        p["R"] = ("ik", 120, -470)
        p["L"] = ("fk", 40, 30)
        p["head_dx"] = 10 * s(t * 0.9)
        p["head_dy"] = 6
    elif action in ("squat", "warm_hands", "squat_call"):   # squatting on the ground (by a fire, on the phone)
        p["squat"] = True
        if action == "warm_hands":           # both palms held out toward the fire, rubbed now and then
            rub = 10 * math.sin(t * 6) if (t % 3) < 1.0 else 0.0
            p["L"] = ("ik", 46 + rub, -600)          # both hands out in front, palms to the fire
            p["R"] = ("ik", 46 - rub, -600)
        elif action == "squat_call":
            p["R"] = ("ik", 104, -878)
            p["L"] = ("ik", 150, -470)        # forearm resting on the knee
            p["prop"] = "phone_ear"
        else:
            p["L"] = p["R"] = ("ik", 150, -470)
    elif action == "wag_finger":            # scolding: the index finger up, wagging side to side
        p["R"] = ("fk", 150 + 14 * s(t * 13), 25)
        p["L"] = HIP_T
        p["head_dx"] = 5 * s(t * 13)
    elif action == "folded_hands":          # hands joined in front of the chest: pleading, namaste
        p["L"] = ("ik", 8, -700 + 6 * s(t * 5))
        p["R"] = ("ik", 8, -700 + 6 * s(t * 5))
        p["head_dy"] = 6
    elif action == "wipe_sweat":            # wiping the forehead with the back of the hand
        p["R"] = ("ik", -10 + 60 * s(t * 4), -960)
        p["L"] = ("fk", 14, -8)
        p["fx"] = {"sweat"}
    elif action == "wipe_tears":            # rubbing an eye with the back of the hand
        p["R"] = ("ik", 40 + 10 * s(t * 9), -900)
        p["L"] = ("fk", 14, -8)
        p["head_dy"] = 8
    elif action == "hold_parcel":
        p["L"] = ("ik", -48, -610)
        p["R"] = ("ik", 48, -610)
        p["prop"] = "parcel"
    elif action == "hide_behind":           # hands (and the parcel) hidden behind the back
        p["L"] = ("fk", 28, -55)
        p["R"] = ("fk", 28, -55)
        p["arms_behind"] = True
        p["prop"] = "parcel_behind"
        p["dx"] = 4 * s(t * 3)
    elif action == "throw":                 # wind up with a chappal, then throw it at the camera
        if t < 0.5:
            p["R"] = ("fk", 165, 35)
            p["prop"] = "chappal"
        else:
            p["R"] = ("fk", 82, -8)
        p["L"] = HIP_T
    elif action in ("phone_call", "sit_call"):
        p["R"] = ("ik", 104, -878)
        p["L"] = HIP_T
        p["prop"] = "phone_ear"
    elif action in ("drink_tea", "sit_tea"):
        lift = 0.5 + 0.5 * s(t * 1.3)
        p["R"] = ("ikd", 40, -700 - 110 * lift ** 6)       # elbow down: the cup comes up to the mouth from below
        p["prop"] = "cup"
        p["lift"] = lift ** 6
    elif action in ("read_book", "sit_read"):
        p["L"] = ("ik", -55, -700)
        p["R"] = ("ik", 55, -700)
        p["prop"] = "book"
        p["head_dy"] = 10
    elif action in ("eat", "sit_eat"):     # lift to the mouth, open wide, bite, lower it, chew (a 2.4 s cycle)
        per = 2.4
        u, n = (t % per) / per, int(t // per)
        sm = lambda v: v * v * (3 - 2 * v)          # noqa: E731
        if u < 0.28:
            e = sm(u / 0.28)
            x, y = 72 - 32 * e, -640 - 136 * e
        elif u < 0.48:
            x, y = 40, -776
        elif u < 0.7:
            e = sm((u - 0.48) / 0.22)
            x, y = 40 + 32 * e, -776 + 136 * e
        else:
            x, y = 72, -640
        p["R"] = ("ikd", x, y)                          # elbow down: the hand comes up to the mouth from below
        p["prop"] = "snack"
        p["bite"] = n + (1 if u >= 0.42 else 0)        # the food gets smaller with every bite
        p["chew"] = (0.62 if 0.2 <= u < 0.42 else 0.0 if u < 0.48 else 0.24 * abs(s((u - 0.48) * per * 13)))
        p["head_dy"] = 6 if 0.28 <= u < 0.48 else 0
    elif action in ("sit", "sit_sleep"):
        p["L"] = p["R"] = HIP_T if action == "sit" else ("fk", 12, -6)
        p["sit"] = True
    elif action == "cook":                  # stirring the kadhai with a jhara
        p["R"] = ("fk", 64 + 7 * s(t * 4), 28 + 8 * s(t * 4 + 1))
        p["L"] = ("fk", 16, -10)
        p["prop"] = "ladle"
        p["head_dy"] = 8
        p["eyes_dir"] = 0.6
    elif action == "step_back":             # jumps back from the fire, hands up
        e = min(1.0, t / 0.35)
        p["L"] = p["R"] = ("fk", 72, 84 + 6 * s(t * 15))
        p["dx"] = -80 * (1 - (1 - e) ** 2)
        p["dy"] = -18 * math.sin(math.pi * e)
    elif action == "hold_jug":              # a water jug lifted, about to throw it
        p["L"] = ("ik", 0, -690 - 10 * s(t * 6))
        p["R"] = ("ik", 110, -720 - 10 * s(t * 6))
        p["prop"] = "jug"
    elif action == "lower_jug":             # the jug pushed down, water slopping out
        p["L"] = ("ik", -6, -560)
        p["R"] = ("ik", 70, -560)
        p["prop"] = "jug_low"
        p["head_dy"] = 6
    elif action == "grab_hand":             # grabs someone's hand to stop them
        p["R"] = ("fk", 86, -2)
        p["L"] = ("fk", 40, 30)
        p["dx"] = 12.0
    elif action == "turn_off_gas":          # leans over and turns the knob
        p["R"] = ("fk", 58 + 4 * s(t * 6), 18)
        p["L"] = HIP_T
        p["dy"] = 10.0
        p["head_dy"] = 10
        p["eyes_dir"] = 0.6
    elif action == "cover_kadhai":          # puts a steel thali on the kadhai
        e = min(1.0, t / 0.6)
        p["R"] = ("fk", 110 - 40 * e, 20 - 10 * e)
        p["L"] = ("ik", 50, -700)
        p["prop"] = "thali" if t < 0.65 else None
        p["eyes_dir"] = 0.6
    elif action == "hand_on_shoulder":      # a calm hand on someone's shoulder
        p["R"] = ("fk", 100, -10)
        p["L"] = ("fk", 40, 55 + 6 * s(t * 3))
    elif action in ("ride", "ride_cycle"):  # on a cycle, pedalling
        p["ride"] = t
        p["dy"] = 110 + 4 * s(t * 14)
        p["R"] = ("ik", 150, -600)
        p["L"] = ("ik", -120, -590)          # (left arm: a negative x reaches across to the handlebar)
    elif action == "look_camera":           # looks straight at the camera
        p["L"] = p["R"] = ("fk", 12, -6)
        p["eyes_dir"] = 0.0
    elif action == "go_to_bag":            # walks up to the mystery bag and bends toward it
        p["R"] = ("fk", 62, 38)
        p["L"] = HIP_T
        p["head_dy"] = 12
        p["eyes_dir"] = 0.7
    elif action in stick.SLAPSTICK:         # slip, fall, fly off, faint, chase... (stick.py)
        stick.slapstick_pose(p, action, emotion, t)
    if emotion == "laughing":
        p["dy"] += 6 * s(t * 22)
    if emotion in ("sad", "bored", "sleepy"):
        p["head_dy"] += 8
    if speaking and action not in ("look_around", "dance", "jump"):
        p["head_dx"] += 3 * s(t * 3.1)
    if speaking and action not in stick.SLAPSTICK and action not in ("dance", "jump", "walk"):
        p["dx"] = p.get("dx", 0.0) + 9 * s(t * 1.7)                      # sways while talking
        p["head_dx"] += 5 * s(t * 2.3)
        if emotion in ("angry", "excited", "shocked", "scared"):
            p["dy"] += 5 * abs(s(t * 5.5))                                # bounces with energy
    elif not speaking and action in ("rest", "idle", "hips", "arms_crossed", "sit", "sit_phone"):
        ph = (_h(key) % 100) / 16
        p["head_dx"] += 5 * s(t * 0.9 + ph)                               # listening: small head moves
        p["head_dy"] += 4 * max(0.0, s(t * 1.6 + ph))                     # and nods
    if action in SIT_ACTIONS:
        p["sit"] = True
    if action == "sit_sleep":               # dozing on the sofa: head drops to one side, slow breathing
        p["head_dx"] += 22
        p["head_dy"] += 30
        p["dy"] = 4 * s(t * 1.6)
    return p


# ===================================================================== faces
def _face_cfg(emotion: str) -> dict:
    c = dict(eyes="open", brow=0, mouth="smile_s", fx=())
    m = {
        "happy": dict(eyes="open", mouth="smile"), "sad": dict(eyes="half", brow=-1, mouth="frown"),
        "worried": dict(brow=-1, mouth="flat", fx=("sweat",)), "angry": dict(brow=1.2, mouth="frown", fx=("vein",)),
        "surprised": dict(eyes="wide", brow=-1.4, mouth="o"), "shocked": dict(eyes="wide", brow=-1.6, mouth="o"),
        "laughing": dict(eyes="happy", mouth="laugh"), "crying": dict(eyes="closed", brow=-1.2, mouth="cry", fx=("tears",)),
        "scared": dict(eyes="wide", brow=-1.2, mouth="o", fx=("sweat",)), "excited": dict(eyes="wide", brow=-1, mouth="laugh"),
        "sleepy": dict(eyes="closed", mouth="flat", fx=("zzz",)), "embarrassed": dict(eyes="happy", mouth="smile_s", fx=("blush", "sweat")),
        "confused": dict(brow="confused", mouth="flat"), "bored": dict(eyes="half", mouth="flat"),
        "in_love": dict(eyes="happy", mouth="smile", fx=("blush",)), "proud": dict(eyes="happy", mouth="smile"),
        "disgusted": dict(eyes="half", brow=1, mouth="frown"), "thinking": dict(eyes="up", mouth="flat"),
        "relieved": dict(eyes="happy", mouth="smile"),
    }.get(emotion, {})
    c.update(m)
    return c


def _eye(pen, x, y, kind, blink, look):
    if blink > 0.5 and kind not in ("happy", "closed"):
        kind = "closed"
    lx = look * 5
    if kind == "open" or kind == "up":
        dy = -6 if kind == "up" else 0
        pen.ellipse(x - 9 + lx, y - 13 + dy, x + 9 + lx, y + 13 + dy, (28, 24, 24), 0)
        pen.circle(x - 3 + lx, y - 6 + dy, 3.2, (255, 255, 255), 0)
    elif kind == "wide":
        pen.circle(x, y, 17, (255, 255, 255), 4)
        pen.circle(x + lx, y + 1, 8, (28, 24, 24), 0)
    elif kind == "happy":
        pen.arc(x - 16, y - 4, x + 16, y + 22, 200, 340, 6)
    elif kind == "closed":
        pen.arc(x - 16, y - 18, x + 16, y + 6, 25, 155, 6)
    elif kind == "half":
        pen.pie(x - 10 + lx, y - 10, x + 10 + lx, y + 14, 0, 180, (28, 24, 24), 0)
        pen.line([(x - 13, y - 1), (x + 13, y - 1)], OUT, 5)


def _brows(pen, cx, y, brow):
    for side in (-1, 1):
        x = cx + side * 38
        if brow == "confused":
            d_in, d_out = (-14, -8) if side < 0 else (4, 2)
        else:
            d_in, d_out = 12 * brow, -6 * brow
        pen.line([(x + side * 20, y + d_out), (x - side * 18, y + d_in)], OUT, 8)


def _mouth(pen, cx, cy, kind, m, t):
    if kind == "laugh" and m < 0.35:
        m = 0.45 + 0.25 * abs(math.sin(t * 11))
    if kind == "cry" and m < 0.2:
        m = 0.25
    if m > 0.08:
        w = 32 + 8 * m
        h = 7 + 30 * m
        pen.ellipse(cx - w, cy - h, cx + w, cy + h, (110, 26, 34), 4.5)
        pen.ellipse(cx - w * 0.55, cy + h * 0.05, cx + w * 0.55, cy + h * 0.85, (232, 110, 120), 0)
        if h > 18:
            pen.ellipse(cx - w * 0.6, cy - h * 0.92, cx + w * 0.6, cy - h * 0.55, (250, 250, 245), 0)
        return
    if kind in ("smile", "laugh"):
        pen.arc(cx - 30, cy - 24, cx + 30, cy + 12, 25, 155, 6)
    elif kind == "smile_s":
        pen.arc(cx - 22, cy - 16, cx + 22, cy + 6, 30, 150, 5.5)
    elif kind in ("frown", "cry"):
        pen.arc(cx - 26, cy - 2, cx + 26, cy + 26, 205, 335, 6)
    elif kind == "o":
        pen.ellipse(cx - 12, cy - 14, cx + 12, cy + 14, (110, 26, 34), 4.5)
    else:
        pen.line([(cx - 20, cy), (cx + 20, cy)], OUT, 5.5)


def _effects(pen, fx, hx, hy, r, t, sides=(-1, 1)):
    if "tears" in fx:
        for side in sides:
            for k in range(2):
                ph = (t * 1.6 + k * 0.5 + (0.25 if side > 0 else 0)) % 1.0
                x, y = hx + side * (40 + 18 * ph), hy - 5 + 140 * ph
                pen.ellipse(x - 7, y - 9, x + 7, y + 9, (110, 180, 240), 2.5, (60, 120, 190))
            pen.line([(hx + side * 40, hy + 8), (hx + side * 44, hy + 50)], (140, 200, 245), 7)
    if "sweat" in fx:
        y = hy - r * 0.6 + 8 * math.sin(t * 3)
        pen.poly([(hx + r * 0.95, y - 26), (hx + r * 0.95 + 13, y + 2), (hx + r * 0.95 - 13, y + 2)], (150, 205, 245), 3)
        pen.circle(hx + r * 0.95, y + 4, 13, (150, 205, 245), 3, (60, 120, 190))
    if "vein" in fx:
        x, y = hx + r * 0.75, hy - r * 0.95
        k = 1 + 0.12 * math.sin(t * 12)
        red = (220, 40, 40)
        for ax, ay in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            pen.arc(x + ax * 14 * k - 12, y + ay * 14 * k - 12, x + ax * 14 * k + 12, y + ay * 14 * k + 12,
                    {(-1, -1): 0, (1, -1): 90, (-1, 1): 270, (1, 1): 180}[(ax, ay)],
                    {(-1, -1): 90, (1, -1): 180, (-1, 1): 360, (1, 1): 270}[(ax, ay)], 6, red)
    if "blush" in fx:
        for side in (-1, 1):
            pen.ellipse(hx + side * 62 - 20, hy + 30, hx + side * 62 + 20, hy + 46, (240, 140, 140), 0)
    if "zzz" in fx:
        for k in range(3):
            ph = (t * 0.6 + k / 3) % 1.0
            x, y, z = hx + r * 0.9 + 60 * ph, hy - r - 100 * ph, 10 + 10 * ph
            pen.line([(x - z, y - z), (x + z, y - z), (x - z, y + z), (x + z, y + z)], (60, 60, 90), 5)


# ===================================================================== humans
# ===================================================================== realistic hair
REAL_HAIR = {"real_side", "real_quiff", "real_crop"}


def _smooth(pts, n=6):
    """A closed outline through the points, rounded (Catmull-Rom)."""
    out = []
    m = len(pts)
    for i in range(m):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % m], pts[(i + 2) % m]
        for k in range(n):
            u = k / n
            u2, u3 = u * u, u * u * u
            out.append(tuple(0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * u + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * u2
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * u3) for j in (0, 1)))
    return out


def _strand(pen, pts, col, w):
    """A curved strand of hair through the points (open curve)."""
    if len(pts) < 3:
        pen.line(pts, col, w)
        return
    ext = [pts[0]] + pts + [pts[-1]]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for k in range(6):
            u = k / 6
            u2, u3 = u * u, u * u * u
            out.append(tuple(0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * u + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * u2
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * u3) for j in (0, 1)))
    out.append(pts[-1])
    pen.d.line([pen.p(*q) for q in out], fill=col, width=pen.wd(w), joint="curve")


def _real_hair(pen, sp, hx, hy, r, back, skin):
    """Natural-looking hair: a real hairline with temples and sideburns, volume above the head, strands of light and
    shade following the way it is combed."""
    hc = sp["hair_color"]
    dark, light = _mix(hc, 0.5), tuple((a + b) // 2 for a, b in zip(hc, (176, 132, 96)))
    style = sp["hair"]
    P = lambda a, b: (hx + a * r, hy + b * r)                  # noqa: E731
    if back:
        cap = [P(-1.0, 0.25), P(-1.08, -0.4), P(-0.85, -1.0), P(-0.2, -1.2), P(0.5, -1.14), P(1.02, -0.6), P(1.04, 0.2),
               P(0.6, 0.62), P(0.0, 0.7), P(-0.6, 0.62)]
        pen.poly(_smooth(cap), hc, 4)
        for k in range(-3, 4):
            _strand(pen, [P(k * 0.18, -1.12), P(k * 0.24, -0.4), P(k * 0.26, 0.45)], dark, 3)
        return
    if style == "real_quiff":                                  # faded sides first
        fade = tuple((a + b) // 2 for a, b in zip(hc, skin))
        side = [P(-1.02, -0.05), P(-1.06, -0.55), P(-0.8, -0.95), P(0.8, -0.95), P(1.06, -0.55), P(1.02, -0.05),
                P(0.9, -0.05), P(0.86, -0.5), P(-0.86, -0.5), P(-0.9, -0.05)]
        pen.poly(_smooth(side, 4), fade, 0)
        mass = [P(-0.86, -0.52), P(-0.9, -0.95), P(-0.55, -1.3), P(0.0, -1.52), P(0.5, -1.66), P(0.92, -1.42),
                P(1.0, -0.98), P(0.84, -0.66), P(0.55, -0.74), P(0.25, -0.68), P(-0.1, -0.74), P(-0.45, -0.62)]
        pen.poly(_smooth(mass), hc, 4.5)
        for k in range(6):                                     # swept up and back
            u = k / 5
            _strand(pen, [P(0.85 - 0.15 * u, -0.8 - 0.05 * u), P(0.55 - 0.3 * u, -1.35 - 0.1 * u),
                          P(-0.1 - 0.4 * u, -1.25 + 0.15 * u), P(-0.6 - 0.2 * u, -0.85 + 0.2 * u)], dark, 3.5)
        _strand(pen, [P(0.7, -1.4), P(0.2, -1.42), P(-0.3, -1.18)], light, 6)
        _strand(pen, [P(0.55, -1.2), P(0.0, -1.22)], light, 4)
        for sgn in (-1, 1):                                    # sideburns
            pen.poly([P(sgn * 0.98, -0.45), P(sgn * 0.88, -0.45), P(sgn * 0.9, 0.05), P(sgn * 0.98, 0.05)], fade, 0)
        return
    if style == "real_side":
        mass = [P(-0.98, 0.02), P(-1.08, -0.5), P(-0.86, -1.0), P(-0.3, -1.26), P(0.4, -1.24), P(0.92, -0.98),
                P(1.07, -0.5), P(0.98, 0.02), P(0.88, 0.0), P(0.84, -0.42),                 # right temple
                P(0.62, -0.34), P(0.42, -0.5), P(0.2, -0.36), P(-0.02, -0.56),                # fringe locks
                P(-0.22, -0.46), P(-0.42, -0.64), P(-0.72, -0.52), P(-0.86, -0.42), P(-0.88, 0.0)]
        pen.poly(_smooth(mass, 5), hc, 4.5)
        _strand(pen, [P(-0.38, -1.22), P(-0.36, -0.95)], dark, 4)                     # the parting
        for k in range(6):                                     # combed across from the parting
            u = k / 5
            _strand(pen, [P(-0.34, -1.16 + 0.1 * u), P(0.1, -1.06 + 0.22 * u), P(0.55, -0.8 + 0.3 * u),
                          P(0.75, -0.55 + 0.25 * u)], dark, 3.2)
        for k in range(3):
            _strand(pen, [P(-0.42, -1.12 + 0.08 * k), P(-0.75, -0.9 + 0.15 * k), P(-0.92, -0.5 + 0.2 * k)], dark, 3)
        _strand(pen, [P(-0.2, -1.12), P(0.3, -1.05), P(0.66, -0.82)], light, 6)
        return
    # real_crop: short and textured, a small uneven fringe
    mass = [P(-0.98, 0.0), P(-1.06, -0.5), P(-0.88, -0.98), P(-0.35, -1.2), P(0.35, -1.2), P(0.88, -0.98), P(1.06, -0.5),
            P(0.98, 0.0), P(0.88, 0.0), P(0.86, -0.46), P(0.6, -0.56), P(0.45, -0.46), P(0.28, -0.6), P(0.1, -0.5),
            P(-0.08, -0.62), P(-0.26, -0.5), P(-0.45, -0.6), P(-0.62, -0.5), P(-0.86, -0.46), P(-0.88, 0.0)]
    pen.poly(_smooth(mass, 4), hc, 4.5)
    for k in range(-4, 5):                                      # short tufts
        x = k * 0.19
        _strand(pen, [P(x * 0.8, -1.12), P(x * 0.95, -0.9), P(x * 1.05, -0.68)], dark, 3)
    _strand(pen, [P(-0.45, -1.06), P(0.1, -1.12), P(0.5, -1.0)], light, 6)


def _real_hair_profile(pen, sp, hx, hy, r):
    """The same hair from the side (facing +x)."""
    hc = sp["hair_color"]
    dark, light = _mix(hc, 0.5), tuple((a + b) // 2 for a, b in zip(hc, (176, 132, 96)))
    style = sp["hair"]
    P = lambda a, b: (hx + a * r, hy + b * r)                  # noqa: E731
    top = {"real_quiff": -1.6, "real_side": -1.24, "real_crop": -1.18}[style]
    front = P(*{"real_quiff": (0.95, -1.15), "real_side": (0.88, -0.55), "real_crop": (0.82, -0.6)}[style])
    mass = [P(-0.3, 0.1), P(-0.98, 0.3), P(-1.08, -0.3), P(-0.9, -0.95), P(-0.3, -1.22), P(0.3, top), front,
            P(0.62, -0.72), P(0.3, -0.62), P(0.05, -0.45), P(-0.08, -0.1)]
    pen.poly(_smooth(mass, 5), hc, 4.5)
    for k in range(5):
        u = k / 4
        _strand(pen, [P(0.7 - 0.1 * u, -1.0 + 0.1 * u), P(0.1 - 0.2 * u, -1.15 + 0.15 * u),
                      P(-0.6 - 0.2 * u, -0.9 + 0.25 * u), P(-0.95, -0.3 + 0.3 * u)], dark, 3.2)
    _strand(pen, [P(0.5, top + 0.12), P(-0.1, -1.18), P(-0.6, -1.02)], light, 6)


def _hair_back(pen, sp, hx, hy, r):
    hc = sp["hair_color"]
    if sp["hair"] == "long":
        pen.ellipse(hx - r * 1.18, hy - r * 1.05, hx + r * 1.18, hy + r * 1.75, hc)
    if sp["hair"] == "bun":
        pen.circle(hx, hy - r * 1.02, r * 0.45, hc)
    if sp["hair"] == "braid":                              # the hair behind the head (the plait is drawn later)
        pen.ellipse(hx - r * 1.1, hy - r * 1.06, hx + r * 1.1, hy + r * 0.45, hc)


def _hair_front(pen, sp, hx, hy, r, back):
    hc = sp["hair_color"]
    if sp["hair"] in REAL_HAIR:
        _real_hair(pen, sp, hx, hy, r, back, sp["skin"])
        return
    if sp["hair"] in ("quiff", "side", "spiky"):          # young styles: short sides, styled top
        if back:
            pen.pie(hx - r * 1.02, hy - r * 1.06, hx + r * 1.02, hy + r * 0.95, 180, 360, hc)
            pen.ellipse(hx - r * 1.02, hy - r * 0.35, hx + r * 1.02, hy + r * 0.55, hc, 0)
            return
        pen.pie(hx - r * 1.04, hy - r * 1.08, hx + r * 1.04, hy + r * 0.42, 180, 360, hc)
        hl = _mix(hc, 1.6)
        if sp["hair"] == "quiff":                           # swept up and back at the front
            pen.poly([(hx - r * 0.75, hy - r * 0.62), (hx - r * 0.45, hy - r * 1.32), (hx + r * 0.1, hy - r * 1.55),
                      (hx + r * 0.7, hy - r * 1.38), (hx + r * 0.98, hy - r * 0.86), (hx + r * 0.35, hy - r * 0.95),
                      (hx - r * 0.2, hy - r * 0.78)], hc)
            pen.arc(hx - r * 0.3, hy - r * 1.5, hx + r * 0.7, hy - r * 0.9, 200, 300, 5, hl)
        elif sp["hair"] == "side":                          # a fringe swept to one side
            pen.poly([(hx - r * 1.0, hy - r * 0.42), (hx - r * 0.55, hy - r * 1.18), (hx + r * 0.3, hy - r * 1.25),
                      (hx + r * 1.0, hy - r * 0.78), (hx + r * 0.72, hy - r * 0.32), (hx + r * 0.05, hy - r * 0.58),
                      (hx - r * 0.62, hy - r * 0.2)], hc)
            pen.arc(hx - r * 0.6, hy - r * 1.15, hx + r * 0.9, hy - r * 0.4, 210, 320, 4.5, hl)
        else:                                               # spiky
            for k in range(-3, 4):
                a = math.radians(-90 + k * 24)
                bx, by = hx + r * 0.78 * math.cos(a), hy + r * 0.78 * math.sin(a)
                tx, ty = hx + r * 1.42 * math.cos(a), hy + r * 1.42 * math.sin(a)
                nx, ny = -math.sin(a) * r * 0.22, math.cos(a) * r * 0.22
                pen.poly([(bx - nx, by - ny), (tx, ty), (bx + nx, by + ny)], hc)
        return
    if sp["hair"] == "short":
        if back:
            pen.pie(hx - r * 1.02, hy - r * 1.06, hx + r * 1.02, hy + r * 0.95, 180, 360, hc)
            pen.ellipse(hx - r * 1.02, hy - r * 0.35, hx + r * 1.02, hy + r * 0.55, hc, 0)
        else:
            pen.pie(hx - r * 1.04, hy - r * 1.1, hx + r * 1.04, hy + r * 0.5, 180, 360, hc)
            for k in range(-2, 3):
                pen.poly([(hx + k * 30 - 22, hy - r * 0.32), (hx + k * 30 + 22, hy - r * 0.32),
                          (hx + k * 30 + 4, hy - r * 0.05)], hc, 0)
    elif sp["hair"] == "bald":                              # bald on top, grey tufts above the ears
        for side in (-1, 1):
            pen.ellipse(hx + side * r * 0.98 - r * 0.2, hy - r * 0.42, hx + side * r * 0.98 + r * 0.2, hy + r * 0.12, hc, 3.5)
    elif sp["hair"] in ("long", "bun", "braid"):
        if back:
            pen.circle(hx, hy, r * 1.02, hc)
            if sp["hair"] == "bun":
                pen.circle(hx, hy - r * 0.55, r * 0.42, _mix(hc, 0.85))
        else:
            pen.pie(hx - r * 1.05, hy - r * 1.08, hx + r * 1.05, hy + r * 0.62, 180, 360, hc)


def _cap(pen, sp, hx, hy, r, back):
    c = sp.get("hat_color", (214, 60, 45))
    dark = _mix(c, 0.8)
    if back:
        pen.pie(hx - r * 1.07, hy - r * 1.18, hx + r * 1.07, hy + r * 0.38, 180, 360, c)
        pen.ellipse(hx - r * 1.12, hy - r * 0.5, hx + r * 1.12, hy - r * 0.18, dark)
        pen.poly([(hx - r * 0.38, hy - r * 0.38), (hx + r * 0.38, hy - r * 0.38), (hx + r * 0.26, hy - r * 0.05),
                  (hx - r * 0.26, hy - r * 0.05)], _mix(c, 0.62), 4)
    else:
        pen.pie(hx - r * 1.06, hy - r * 1.2, hx + r * 1.06, hy + r * 0.2, 180, 360, c)
        pen.ellipse(hx - r * 1.14, hy - r * 0.62, hx + r * 1.14, hy - r * 0.34, dark)
        pen.circle(hx, hy - r * 1.18, r * 0.08, dark, 3)


def _hardhat(pen, sp, hx, hy, r, back):
    """A construction worker's hard hat: a shiny dome with a ridge and a brim all round."""
    c = sp.get("hat_color", (230, 80, 40))
    dark, light = _mix(c, 0.78), _mix(c, 1.25)
    pen.ellipse(hx - r * 1.3, hy - r * 0.52, hx + r * 1.3, hy - r * 0.22, dark)                      # brim
    pen.pie(hx - r * 1.04, hy - r * 1.42, hx + r * 1.04, hy + r * 0.2, 180, 360, c)                  # dome
    pen.poly([(hx - r * 0.12, hy - r * 1.4), (hx + r * 0.12, hy - r * 1.4), (hx + r * 0.16, hy - r * 0.62),
              (hx - r * 0.16, hy - r * 0.62)], dark, 3)                                               # ridge
    if not back:
        pen.arc(hx - r * 0.8, hy - r * 1.25, hx + r * 0.1, hy - r * 0.2, 200, 250, 7, light)            # shine


def _helmet(pen, sp, hx, hy, r, back):
    """An open-face motorcycle helmet (white with a red stripe) that covers the top and the sides of the head."""
    c = sp.get("hat_color", (246, 246, 240))
    stripe = sp.get("hat_stripe", (210, 40, 40))
    pen.pie(hx - r * 1.2, hy - r * 1.42, hx + r * 1.2, hy + r * 0.9, 180, 360, c)                    # shell top
    for side in (-1, 1):                                                                             # ear flaps
        pen.poly([(hx + side * r * 1.2, hy - r * 0.28), (hx + side * r * 0.86, hy - r * 0.28),
                  (hx + side * r * 0.8, hy + r * 0.52), (hx + side * r * 1.1, hy + r * 0.62)], c, 4)
    pen.poly([(hx - r * 0.2, hy - r * 1.42), (hx + r * 0.2, hy - r * 1.42), (hx + r * 0.24, hy - r * 0.3),
              (hx - r * 0.24, hy - r * 0.3)], stripe, 3)                                              # stripe
    pen.line([(hx - r * 1.16, hy - r * 0.28), (hx + r * 1.16, hy - r * 0.28)], _mix(c, 0.75), 6)       # rim
    if not back:
        pen.arc(hx - r * 0.95, hy - r * 1.3, hx + r * 0.2, hy - r * 0.1, 200, 245, 8, (255, 255, 255))


def _pagdi(pen, sp, hx, hy, r, back):
    """A village turban (pagdi): wrapped cloth over the top of the head, with its folds and a tail at the back."""
    c = sp.get("hat_color", (240, 140, 30))
    dark = _mix(c, 0.8)
    pen.ellipse(hx - r * 1.12, hy - r * 1.58, hx + r * 1.12, hy - r * 0.42, c)
    for k in range(3):                                      # folds
        y = hy - r * (1.32 - 0.22 * k)
        pen.arc(hx - r * 0.95, y - r * 0.22, hx + r * 0.95, y + r * 0.22, 200 if k % 2 else 340, 340 if k % 2 else 200, 5, dark)
    pen.ellipse(hx - r * 1.16, hy - r * 0.78, hx + r * 1.16, hy - r * 0.5, dark)
    if back:
        pen.poly([(hx - r * 0.3, hy - r * 0.5), (hx + r * 0.3, hy - r * 0.5), (hx + r * 0.2, hy + r * 0.9),
                  (hx - r * 0.1, hy + r * 0.95)], c)


def _police_cap(pen, sp, hx, hy, r, back):
    """Peaked police cap: crown, coloured band, black visor and a badge."""
    c = sp.get("hat_color", (196, 170, 112))
    band = sp.get("band_color", (196, 40, 40))
    pen.ellipse(hx - r * 1.18, hy - r * 1.42, hx + r * 1.18, hy - r * 0.86, c)            # crown (top)
    pen.poly([(hx - r * 1.02, hy - r * 1.12), (hx + r * 1.02, hy - r * 1.12), (hx + r * 0.98, hy - r * 0.62),
              (hx - r * 0.98, hy - r * 0.62)], c)
    pen.ellipse(hx - r * 1.16, hy - r * 1.4, hx + r * 1.16, hy - r * 0.94, _mix(c, 1.06), 0)
    pen.poly([(hx - r * 1.0, hy - r * 0.9), (hx + r * 1.0, hy - r * 0.9), (hx + r * 0.99, hy - r * 0.62),
              (hx - r * 0.99, hy - r * 0.62)], band)                                          # band
    if not back:
        pen.pie(hx - r * 1.04, hy - r * 0.86, hx + r * 1.04, hy - r * 0.34, 0, 180, (34, 32, 36))   # visor
        pen.circle(hx, hy - r * 0.96, r * 0.17, (236, 196, 70), 4)                                # badge
        pen.circle(hx, hy - r * 0.96, r * 0.07, (196, 40, 40), 0)


def _beret(pen, sp, hx, hy, r, back):
    c = sp.get("hat_color", (40, 70, 150))
    pen.poly([(hx - r * 1.0, hy - r * 0.72), (hx - r * 0.9, hy - r * 1.18), (hx - r * 0.4, hy - r * 1.42),
              (hx + r * 0.3, hy - r * 1.44), (hx + r * 0.95, hy - r * 1.22), (hx + r * 1.42, hy - r * 0.9),
              (hx + r * 1.5, hy - r * 0.55), (hx + r * 1.2, hy - r * 0.5), (hx + r * 0.95, hy - r * 0.7)], c)  # floppy top
    pen.arc(hx - r * 0.2, hy - r * 1.3, hx + r * 1.3, hy - r * 0.6, 290, 20, 4, _mix(c, 0.7))            # fold
    pen.poly([(hx - r * 1.0, hy - r * 0.86), (hx + r * 1.0, hy - r * 0.86), (hx + r * 0.98, hy - r * 0.6),
              (hx - r * 0.98, hy - r * 0.6)], _mix(c, 0.65))                                  # leather rim
    if not back:
        pen.circle(hx - r * 0.5, hy - r * 0.86, r * 0.16, (236, 196, 70), 4)


def _uniform(pen, sp, back, t):
    """Khaki police shirt (tucked in), belt, pockets, badge, name tag, whistle cord; belly 0..1."""
    tc, belly = sp["top_color"], sp.get("belly", 0.0)
    slim = sp.get("slim", 0.0)                         # 0..1: narrower shirt
    a, b, cy = 135 + 62 * belly - 18 * slim, 168 + 22 * belly, -615 + 18 * belly
    body = _sup(0, cy, a, b, n=2.6 - 0.5 * belly)      # rounder with a belly
    pen.poly(body, tc)
    dark = _mix(tc, 0.78)
    if belly:                                          # the shirt stretches over the belly
        pen.arc(-a * 0.7, cy - 20, a * 0.7, cy + b * 0.98, 20, 160, 4, dark)
    if not back:
        pen.line([(0, -770), (0, -485)], dark, 6)                                           # button placket
        for y in (-730, -670, -610, -550):
            pen.circle(4 * belly * (y + 600) / 100, y, 7, (236, 196, 70), 2.5)
        for side in (-1, 1):                                                                 # collar
            pen.poly([(side * 6, -770), (side * 62, -792), (side * 52, -728)], tc, 4)
            px_ = side * 72                                                                  # chest pockets
            pen.d.rounded_rectangle(pen.box(px_ - 34, -700, px_ + 34, -628), radius=6 * pen.s, fill=tc,
                                    outline=OUT, width=pen.wd(3.5))
            pen.poly([(px_ - 36, -706), (px_ + 36, -706), (px_ + 36, -684), (px_, -676), (px_ - 36, -684)], dark, 3.5)
        pen.poly([(-86, -748), (-60, -760), (-34, -748), (-38, -724), (-60, -714), (-82, -724)], (236, 196, 70), 3)  # badge
        pen.circle(-60, -737, 6, (196, 40, 40), 0)
        pen.d.rounded_rectangle(pen.box(40, -738, 108, -718), radius=3 * pen.s, fill=(30, 30, 34),
                                outline=OUT, width=pen.wd(2))                                 # name tag
        pen.line([(48, -728), (98, -728)], (240, 240, 240), 4)
        pen.line([(-104, -744), (-94, -700), (-72, -666)], (200, 40, 40), 5)                   # whistle cord
        pen.line([(-104, -744), (-90, -704), (-70, -670)], (245, 245, 245), 2.5)
    yb = -484 + 6 * belly                                                                     # belt
    w = a * (1 - min(1.0, abs((yb - cy) / b)) ** 2.6) ** (1 / 2.6) + 2
    pen.poly([(-w, yb - 16), (w, yb - 16), (w * 0.98, yb + 14), (-w * 0.98, yb + 14)], (110, 70, 40), 4)
    if not back:
        pen.d.rounded_rectangle(pen.box(-24, yb - 20, 24, yb + 18), radius=4 * pen.s, fill=(236, 196, 70),
                                outline=OUT, width=pen.wd(3.5))


def _lathi(pen, elbow, hand):
    """The constable's bamboo stick, held in the hand and pointing along the forearm."""
    dx, dy = hand[0] - elbow[0], hand[1] - elbow[1]
    n = math.hypot(dx, dy) or 1.0
    ux, uy = dx / n, dy / n
    a = (hand[0] - ux * 60, hand[1] - uy * 60)
    b = (hand[0] + ux * 330, hand[1] + uy * 330)
    pen.limb([a, b], 18, (176, 124, 64), 4)
    for k in (0.2, 0.45, 0.7, 0.92):                                                          # bamboo rings
        x, y = a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k
        pen.line([(x - uy * 10, y + ux * 10), (x + uy * 10, y - ux * 10)], (120, 80, 40), 4)


def _cycle(pen, bx, f, t, spin, color=(214, 60, 52)):
    """A bicycle seen from the side (f = 1: front wheel to the right), wheels turning with spin."""
    rh, fh = (bx - 170 * f, -100), (bx + 170 * f, -100)
    crank, seat, head, bar = (bx + 10 * f, -130), (bx - 40 * f, -360), (bx + 150 * f, -300), (bx + 140 * f, -480)
    for cx, cy in (rh, fh):
        pen.circle(cx, cy, 100, None, 14, (40, 40, 46))
        pen.circle(cx, cy, 86, None, 3, (170, 170, 180))
        for k in range(4):
            a = spin + k * math.pi / 4
            pen.line([(cx - 84 * math.cos(a), cy - 84 * math.sin(a)), (cx + 84 * math.cos(a), cy + 84 * math.sin(a))],
                     (170, 170, 180), 2.5)
        pen.circle(cx, cy, 10, (120, 120, 130), 2)
    for a_, b_ in ((rh, crank), (crank, seat), (seat, rh), (seat, head), (crank, head), (head, fh), (head, bar)):
        pen.limb([a_, b_], 13, color, 3)
    pen.ellipse(seat[0] - 42, seat[1] - 18, seat[0] + 36, seat[1] + 8, (40, 40, 46), 3)          # seat
    pen.limb([(bar[0] - 30 * f, bar[1] + 6), (bar[0] + 20 * f, bar[1] - 4)], 12, (40, 40, 46), 3)   # handlebar
    pen.circle(crank[0], crank[1], 22, (90, 90, 100), 3)
    for k in (0, math.pi):                                                                  # pedals
        a = spin * 1.4 + k
        px, py = crank[0] + 46 * math.cos(a), crank[1] + 46 * math.sin(a)
        pen.line([crank, (px, py)], (90, 90, 100), 6)
        pen.line([(px - 18, py), (px + 18, py)], (40, 40, 46), 9)


def _vehicle_front(pen, kind, color, t, jit=0.0):
    """A scooter (kind "scooter") or a motorbike ("bike") coming straight at the camera, drawn in front of the
    rider (feet origin on the road). The rider's hands go on the grips at (+-180, -470)."""
    dark, light = _mix(color, 0.72), _mix(color, 1.3)
    pen.d.rounded_rectangle(pen.box(-40, -250, 40, 0), radius=30 * pen.s, fill=(34, 34, 38), outline=OUT,
                            width=pen.wd(OL))                                                        # tyre
    pen.line([(-30, -170 + 40 * math.sin(t * 20)), (30, -170 + 40 * math.sin(t * 20))], (70, 70, 76), 5)
    if kind == "scooter":
        pen.poly([(-62, -300), (62, -300), (50, -190), (-50, -190)], color)                           # mudguard
        pen.poly([(-152, -540), (152, -540), (128, -250), (-128, -250)], color)                       # leg shield
        pen.poly([(-96, -510), (96, -510), (80, -290), (-80, -290)], light, 0)
        pen.d.rounded_rectangle(pen.box(-50, -282, 50, -238), radius=6 * pen.s, fill=(250, 250, 246),
                                outline=OUT, width=pen.wd(3))                                       # number plate
        bar_y, lamp_y, lamp_r = -470, -520, 60
    else:
        for side in (-1, 1):                                                                        # fork legs
            pen.limb([(side * 46, -380), (side * 38, -140)], 18, (190, 192, 200), 3)
        pen.poly([(-120, -600), (120, -600), (86, -380), (-86, -380)], color)                         # fairing
        pen.poly([(-70, -650), (70, -650), (100, -600), (-100, -600)], (150, 190, 220), 3)            # windscreen
        pen.d.rounded_rectangle(pen.box(-44, -300, 44, -262), radius=6 * pen.s, fill=(250, 250, 246),
                                outline=OUT, width=pen.wd(3))
        bar_y, lamp_y, lamp_r = -470, -500, 48
    for side in (-1, 1):
        pen.line([(side * 150, bar_y - 20), (side * 200, bar_y - 170)], (150, 152, 160), 7)          # mirror stalks
        pen.ellipse(side * 205 - 34, bar_y - 210, side * 205 + 34, bar_y - 150, (200, 210, 222))
        pen.circle(side * 112, lamp_y + 14, 15, (250, 160, 40), 3)                                    # indicators
    pen.limb([(-215, bar_y), (215, bar_y)], 16, (60, 62, 70), 3)                                      # handlebar
    for side in (-1, 1):
        pen.limb([(side * 168, bar_y), (side * 222, bar_y)], 24, (28, 28, 32), 3)                     # grips
    pen.circle(0, lamp_y, lamp_r + 12, dark)                                                          # headlight
    pen.circle(0, lamp_y, lamp_r, (255, 248, 206), 4)
    pen.circle(-lamp_r * 0.3, lamp_y - lamp_r * 0.3, lamp_r * 0.28, (255, 255, 255), 0)


def _vehicle_side(pen, kind, color, f, t):
    """A motorbike or scooter seen from the side (f = 1: front to the right), wheels turning."""
    dark = _mix(color, 0.72)
    spin = t * 30
    for cx in (-260 * f, 270 * f):
        pen.circle(cx, -112, 112, (34, 34, 38))
        pen.circle(cx, -112, 58, (170, 172, 180), 4)
        for k in range(3):
            a = spin + k * math.pi / 3
            pen.line([(cx - 54 * math.cos(a), -112 - 54 * math.sin(a)), (cx + 54 * math.cos(a), -112 + 54 * math.sin(a))],
                     (120, 122, 130), 4)
    pen.limb([(-60 * f, -210), (-330 * f, -170)], 22, (196, 198, 206), 3)                             # exhaust
    pen.d.rounded_rectangle(pen.box(-90 * f, -330, 120 * f, -170), radius=24 * pen.s, fill=(90, 92, 100),
                            outline=OUT, width=pen.wd(OL))                                         # engine
    pen.limb([(250 * f, -560), (275 * f, -112)], 20, (190, 192, 200), 3)                               # fork
    pen.poly([(-40 * f, -440), (200 * f, -470), (240 * f, -380), (60 * f, -330), (-60 * f, -360)], color)  # tank
    pen.poly([(-330 * f, -300), (-60 * f, -350), (-60 * f, -300), (-300 * f, -260)], dark)               # tail
    pen.d.rounded_rectangle(pen.box(-240 * f, -380, 20 * f, -334), radius=18 * pen.s, fill=(30, 30, 34),
                            outline=OUT, width=pen.wd(4))                                          # seat
    pen.limb([(230 * f, -560), (170 * f, -600)], 16, (40, 40, 46), 3)                                  # handlebar
    pen.circle(290 * f, -500, 36, (255, 248, 206), 4)                                                  # headlight


def draw_human(im, ox, oy, s, sp, view, pose, emotion, mouth, blink, t):
    bw = sp.get("build", 1.0)                       # 0.86 thin .. 1.5 very fat
    if pose.get("cloud"):                            # fighting inside a dust cloud: only the cloud shows
        stick.cartoon_fx(Pen(im, ox, oy, s), set(pose.get("fx", ())), 0, -890, 104, t, sp["skin"])
        return
    veh = sp.get("vehicle") if pose.get("ride") is not None and view != "back" else None
    if veh and sp.get("pillion"):                    # the passenger sits behind: drawn first, peeking over a shoulder
        pp = dict(pose, L=("fk", 12, -6), R=("ik", 90, -690), dx=pose["dx"] + 130, dy=pose["dy"] - 150)
        draw_human(im, ox, oy, s * 0.92, sp["pillion"], view, pp, "happy", 0.0, blink, t)
    if veh == "seat":                                # a passenger: no vehicle or pedals of their own, legs hidden
        veh = None
        pose = dict(pose, ride=None, hide_legs=True)
    if veh:                                          # riding a scooter / motorbike: hands on the grips
        pose = dict(pose, L=("ik", 180, -580), R=("ik", 180, -580))
    if pose.get("cycle") and view != "back" and not sp.get("vehicle"):   # standing with a cycle: it is beside them
        _cycle(Pen(im, ox + pose["dx"] * s, oy, s), 300, -1, t, 0.0, sp.get("cycle_color", (214, 60, 52)))
    if pose.get("ride") is not None and not veh:     # riding: the cycle under them
        _cycle(Pen(im, ox + pose["dx"] * s, oy, s), 0, 1, t, pose["ride"] * 7, sp.get("cycle_color", (214, 60, 52)))
    back = view == "back"
    female = sp.get("female")
    dress = sp["bottom"] == "dress"
    sit = bool(pose.get("sit")) and pose.get("ride") is None and not back
    squat = bool(pose.get("squat")) and not back
    floorsit = bool(pose.get("floorsit")) and not back
    drop = SIT_DROP if sit else 300.0 if squat else 420.0 if floorsit else 0.0   # seated / squatting / on the floor
    pen = Pen(im, ox + pose["dx"] * s, oy + (pose["dy"] + drop) * s, s)
    skin, sk_d = sp["skin"], _mix(sp["skin"], 0.85)
    hx, hy, r = pose["head_dx"], -890 + pose["head_dy"], 104
    if back:
        hy = -890

    if not back and not pose.get("nohead"):
        _hair_back(pen, sp, hx, hy, r)

    # legs and shoes
    hip_y = -260 if dress else -470
    wk = pose["walk"]
    lw = 1 + 0.6 * (bw - 1)                          # legs further apart on a wider body
    if pose.get("ride") is not None and not veh:     # pedalling: feet on the pedals, knees bent forward
        for side in (-1, 1):
            a = pose["ride"] * 7 * 1.4 + (0 if side > 0 else math.pi)
            foot = (10 + 46 * math.cos(a), -130 + 46 * math.sin(a) - pose["dy"])
            hip = (side * 30, -300 if dress else hip_y)
            knee, foot = _ik(hip[0], hip[1], foot[0], foot[1], 230, 230, 1)
            col = sp["bottom_color"] if not dress else _mix(sp["bottom_color"], 1.1)
            pen.limb([hip, knee, foot], 38 * lw ** 0.5, col if sp["bottom"] != "shorts" else skin)
            pen.ellipse(foot[0] - 30, foot[1] - 18, foot[0] + 44, foot[1] + 14, sp.get("shoe", (44, 40, 42)))
    if sit:                                         # seated: thighs come toward us over the seat, knees, shins down
        col = sp["bottom_color"] if not dress else _mix(sp["bottom_color"], 1.1)
        floor = 30 - drop - pose["dy"]             # feet a little in front of the chair (lower on the screen)
        ky = hip_y + 120                            # knees: lower than the hips, over the front of the seat
        kx = 82 * lw
        for side in (-1, 1):
            knee, foot = (side * kx, ky), (side * (kx - 4), floor - 30)
            if not dress:                           # the thigh, foreshortened: from the hip forward to the knee
                pen.limb([(side * 52 * lw, hip_y + 10), knee], 74 * lw ** 0.5, col)
            if sp["bottom"] == "shorts":
                pen.limb([knee, foot], 30, skin)
            else:
                pen.limb([knee, foot], (36 if dress else 40) * lw ** 0.5, col)
            pen.ellipse(foot[0] - 44 + side * 6, floor - 54, foot[0] + 44 + side * 6, floor - 4,
                        sp.get("shoe", (44, 40, 42)))
        if not dress:                               # round knee caps, a little lighter (they are nearest to us)
            for side in (-1, 1):
                pen.ellipse(side * kx - 42, ky - 40, side * kx + 42, ky + 34, _mix(col, 1.12))
            pen.line([(0, hip_y + 4), (0, hip_y + 60)], _mix(col, 0.8), 5)
    if floorsit:                                    # on the floor: one knee up, the other leg stretched out
        col = sp["bottom_color"] if not dress else _mix(sp["bottom_color"], 1.1)
        floor = -34 - drop - pose["dy"]
        for side, knee, foot in ((-1, (-150 * lw, hip_y - 60), (-120 * lw, floor)),
                                 (1, (160 * lw, hip_y + 150), (300 * lw, floor + 10))):
            hip = (side * 50 * lw, hip_y + 10)
            if sp["bottom"] == "shorts":
                pen.limb([hip, knee], 56, col)
                pen.limb([knee, foot], 30, skin)
            else:
                pen.limb([hip, knee, foot], 40 * lw ** 0.5, col)
            pen.ellipse(foot[0] - 30, floor - 50, foot[0] + 40, floor + 10, skin)                # bare feet
    if squat:                                       # squatting: knees up high and wide, shins down to flat feet
        col = sp["bottom_color"] if not dress else _mix(sp["bottom_color"], 1.1)
        floor = -34 - drop - pose["dy"]
        for side in (-1, 1):
            hip, knee, foot = (side * 50 * lw, hip_y + 10), (side * 150 * lw, hip_y - 40), (side * 110 * lw, floor)
            if sp["bottom"] == "shorts":
                pen.limb([hip, knee], 56, col)
                pen.limb([knee, foot], 30, skin)
            else:
                pen.limb([hip, knee, foot], (40 if not dress else 36) * lw ** 0.5, col)
            pen.ellipse(foot[0] - 50 + side * 10, floor - 18, foot[0] + 50 + side * 10, floor + 18,
                        sp.get("shoe", (44, 40, 42)))
    for side in ((-1, 1) if pose.get("ride") is None and not sit and not squat and not floorsit
                 and not pose.get("hide_legs") else ()):   # (a vehicle hides the legs)
        sw = 26 * math.sin(wk * 8) * side if wk else 0
        top, foot = (side * 44 * lw, hip_y), (side * 50 * lw + sw, -34)
        if side > 0 and pose.get("kick"):              # a kick: the right leg swings forward
            ka = math.radians(100 * pose["kick"])
            ll = -34 - hip_y
            foot = (top[0] + ll * math.sin(ka), hip_y + ll * math.cos(ka))
        if sp["bottom"] == "shorts":
            mid = (side * 47 + sw * 0.4, -330)
            pen.limb([mid, foot], 30, skin)
            pen.limb([top, mid], 48, sp["bottom_color"])
        else:
            pen.limb([top, foot], (36 if dress else 40) * lw ** 0.5,
                     sp["bottom_color"] if not dress else _mix(sp["bottom_color"], 1.1))
        if side > 0 and pose.get("kick"):
            pen.ellipse(foot[0] - 34, foot[1] - 20, foot[0] + 50, foot[1] + 20, sp.get("shoe", (44, 40, 42)))
            continue
        pen.ellipse(side * 50 + sw - 42 + side * 8, -46, side * 50 + sw + 42 + side * 8, -6, sp.get("shoe", (44, 40, 42)))

    def _arms():
        sleeve = sp["top"] in ("tshirt", "kurta", "uniform", "hoodie", "open_shirt", "tee_print")
        stc = sp.get("shirt_color", tc) if sp["top"] == "open_shirt" else tc      # sleeve colour
        hands = {}
        for side, key in ((-1, "L"), (1, "R")):
            spec = pose[key]
            sx, sy = side * 110 * (1 + 0.5 * (bw - 1)), -742
            if spec[0] in ("ik", "ikd"):
                elbow, hand = _ik(sx, sy, side * spec[1], spec[2], 150, 142, side, down=spec[0] == "ikd")
            else:
                elbow, hand = _fk(sx, sy, spec[1], spec[2], 150, 142, side)
            aw = 1 + 0.6 * max(0.0, bw - 1)                  # fuller arms on a bigger build
            pen.limb([(sx, sy), elbow, hand], 30 * aw, skin)
            if sleeve:
                k = {"tshirt": 0.42, "uniform": 0.55, "tee_print": 0.42}.get(sp["top"], 0.95)
                mid = (sx + (elbow[0] - sx) * k, sy + (elbow[1] - sy) * k)
                pen.limb([(sx, sy), mid], 44 * aw, stc)
                if sp["top"] == "uniform":                     # folded cuff and shoulder strap
                    pen.limb([(sx + (mid[0] - sx) * 0.82, sy + (mid[1] - sy) * 0.82), mid], 46, _mix(tc, 0.85))
                    pen.d.rounded_rectangle(pen.box(sx - 30, sy - 18, sx + 30, sy + 4), radius=5 * pen.s,
                                            fill=_mix(tc, 0.78), outline=OUT, width=pen.wd(3))
                if sp["top"] in ("kurta", "hoodie", "open_shirt"):
                    f = {"hoodie": 0.8, "open_shirt": 0.45}.get(sp["top"], 0.55)       # hoodie: long; shirt: rolled up
                    pen.limb([elbow, (elbow[0] + (hand[0] - elbow[0]) * f, elbow[1] + (hand[1] - elbow[1]) * f)],
                             (40 if sp["top"] != "open_shirt" else 44) * aw, stc)
                    if sp["top"] == "open_shirt":                    # the rolled cuff
                        cx_, cy_ = elbow[0] + (hand[0] - elbow[0]) * f, elbow[1] + (hand[1] - elbow[1]) * f
                        pen.circle(cx_, cy_, 23, _mix(stc, 0.8), 3)
            if key == "R" and (sp.get("holds") == "lathi" or pose.get("lathi")) and not pose["prop"]:
                _lathi(pen, elbow, hand)
            if key == "R" and sp.get("holds") == "cane" and not pose["prop"] and not back and hand[1] < -600:
                _lathi(pen, elbow, hand)                    # arm raised: the stick is held along it
            elif key == "R" and sp.get("holds") == "cane" and not pose["prop"] and not back:   # a walking stick
                brown = (140, 92, 52)
                pen.limb([(hand[0] + 4, hand[1] - 6), (hand[0] + 40, -6)], 11, brown, 3)
                pen.arc(hand[0] - 40, hand[1] - 34, hand[0] + 8, hand[1] + 14, 180, 360, 11, OUT)
                pen.arc(hand[0] - 40, hand[1] - 34, hand[0] + 8, hand[1] + 14, 180, 360, 7, brown)
            if key == "R" and not back and pose["prop"] == "phone_ear":      # the phone goes behind the hand
                _prop(pen, "phone_ear", hand)
            hands[key] = hand
            if female:
                bx, by = elbow[0] + (hand[0] - elbow[0]) * 0.8, elbow[1] + (hand[1] - elbow[1]) * 0.8
                pen.circle(bx, by, 14, (226, 180, 60), 3)
            if key == "L" and sp.get("watch"):                   # a wristwatch
                wx, wy = elbow[0] + (hand[0] - elbow[0]) * 0.8, elbow[1] + (hand[1] - elbow[1]) * 0.8
                pen.circle(wx, wy, 17, (40, 40, 48), 3)
                pen.circle(wx, wy, 9, (210, 230, 246), 0)
            pen.circle(hand[0], hand[1], 24, skin)
            if key == "R" and spec[0] == "fk" and 80 < spec[1] < 120 and spec[2] < 20 and not back:   # pointing finger
                ang = math.atan2(hand[1] - elbow[1], hand[0] - elbow[0])
                pen.limb([hand, (hand[0] + 40 * math.cos(ang), hand[1] + 40 * math.sin(ang))], 11, skin, 4)
            if key == "R" and not back and pose["prop"] and pose["prop"] != "phone_ear":
                _prop(pen, pose["prop"], hand, hands.get("L"), skin, pose.get("bite", 0))


    # body (arms hidden behind the back are drawn first)
    tc = sp["top_color"]
    if pose.get("arms_behind"):
        _arms()
        if pose.get("prop") == "parcel_behind" and not back:
            _parcel(pen, 150, -560, 0.9)
    tc = sp["top_color"]
    if sp["top"] == "kurta":
        body = [(-92, -772), (92, -772), (110, -650), (118, -520), (160, -250), (-160, -250), (-118, -520), (-110, -650)]
        body = [(x * (1 + 0.85 * (bw - 1) * (1 if y > -700 else 0.5)), y) for x, y in body]
        pen.poly(body, tc)
        if not back and not sp.get("plain"):               # a sash / pallu / dupatta across the front
            pen.poly([(-88, -770), (-50, -770), (150, -330), (122, -300)], sp.get("accent", _mix(tc, 0.7)), 4)
            pen.line([(-150, -262), (150, -262)], sp.get("accent", _mix(tc, 0.7)), 14)
    elif sp["top"] == "uniform":
        _uniform(pen, dict(sp, belly=max(sp.get("belly", 0.0), min(1.6, (bw - 1) * 2.4)),
                           slim=max(sp.get("slim", 0.0), (1 - bw) * 5)), back, t)
    else:
        fat = max(0.0, bw - 1)
        pen.poly(_sup(0, -615 + 30 * fat, 135 * bw, 168 + 40 * fat, n=max(2.0, 2.6 - 0.9 * fat)), tc)
        if sp["top"] == "vest" and not back:
            pen.pie(-40, -812, 40, -742, 0, 180, skin, 4)
        if sp.get("stripes"):
            for yy in range(-735, -470, 52):
                half = 135 * max(0.0, 1 - abs((yy + 615) / 168) ** 2.6) ** (1 / 2.6) - 10
                if half > 20:
                    pen.line([(-half, yy), (half, yy)], sp["stripes"], 18)
        if sp["top"] == "tshirt" and not back:
            pen.pie(-38, -812, 38, -752, 0, 180, skin, 4)
        if sp["top"] == "tee_print" and not back:          # a graphic tee
            pen.pie(-38, -812, 38, -752, 0, 180, skin, 4)
            ac = sp.get("accent", (250, 250, 250))
            pen.circle(0, -640, 50 * bw, ac, 4)
            pen.poly([(-12, -676), (16, -676), (2, -646), (20, -646), (-14, -598), (-4, -634), (-20, -634)],
                     sp.get("accent2", (230, 60, 60)), 2.5)
        if sp["top"] == "hoodie":                           # hood at the neck, kangaroo pocket, strings
            hood = _mix(tc, 0.82)
            if back:
                pen.poly([(-90, -800), (90, -800), (70, -690), (0, -650), (-70, -690)], hood, 4)
            else:
                pen.ellipse(-104, -830, 104, -742, hood, 4)
                pen.pie(-50, -816, 50, -760, 0, 180, skin, 3)
                for sx_ in (-24, 24):
                    pen.line([(sx_, -770), (sx_ * 1.1, -680)], (245, 245, 245), 5)
                    pen.circle(sx_ * 1.1, -676, 6, (245, 245, 245), 2)
                pen.poly([(-86 * bw, -560), (86 * bw, -560), (104 * bw, -470), (-104 * bw, -470)], hood, 4)
        if sp["top"] == "open_shirt":                       # an open check shirt over the tee
            shc, dark = sp.get("shirt_color", (200, 50, 50)), _mix(sp.get("shirt_color", (200, 50, 50)), 0.6)
            if back:
                pen.poly(_sup(0, -615 + 30 * max(0.0, bw - 1), 138 * bw, 170, n=2.6), shc)
                for x in range(-110, 120, 44):
                    pen.line([(x, -760), (x, -470)], dark, 5)
            else:
                pen.pie(-38, -812, 38, -752, 0, 180, skin, 4)
                for side in (-1, 1):
                    ax = 138 * bw
                    panel = [(side * 60, -776), (side * (ax - 4), -742), (side * ax, -620), (side * (ax - 14), -470),
                             (side * 46, -452), (side * 40, -620)]
                    pen.poly(panel, shc, 4)
                    for x in (side * 70, side * 98):                         # checks
                        pen.line([(x, -750), (x, -470)], dark, 5)
                    for y in (-700, -640, -580, -520):
                        pen.line([(side * 44, y), (side * (ax - 10), y)], dark, 5)
                    pen.poly([(side * 30, -790), (side * 72, -800), (side * 76, -730)], shc, 4)     # collar


    if sp.get("buttons") and sp["top"] == "kurta" and not back:
        for by_ in (-730, -680, -630):
            pen.circle(4, by_, 7, _mix(tc, 0.75), 2.5)
    if sp.get("gamchha"):                                   # a checked gamchha round the neck, ends hanging in front
        gc, gl = sp["gamchha"]
        if not back:
            strips = ([(-78, -796), (-30, -790), (-44, -430), (-92, -440)], [(30, -790), (76, -796), (86, -650), (40, -644)])
            for pts in strips:
                pen.poly(pts, gc, 4)
                (x0_, y0_), (x1_, _y1), (x2_, y2_), (x3_, _y3) = pts
                for k in range(1, 9):
                    u = k / 9
                    ya, yb = y0_ + (y2_ - y0_) * u, y0_ + (y2_ - y0_) * u
                    if yb > y2_ - 6:
                        break
                    pen.line([(x0_ + (x3_ - x0_) * u + 5, ya), (x1_ + (x2_ - x1_) * u - 5, yb)], gl, 4)
                mx = (x0_ + x1_) / 2
                pen.line([(mx, y0_ + 8), ((x2_ + x3_) / 2, y2_ - 8)], gl, 4)
        pen.ellipse(-70, -812, 70, -770, gc, 4)
    if sp["hair"] == "braid" and not pose.get("nohead"):    # a long plait brought forward over the left shoulder
        hc = sp["hair_color"]
        pts = [(-80 + 5 * i, -800 + 40 * i) for i in range(7)] if not back else [(10 + 4 * i, -800 + 40 * i) for i in range(7)]
        for i, (x, y) in enumerate(pts):
            pen.ellipse(x - 21 + (4 if i % 2 else -4), y - 24, x + 21 + (4 if i % 2 else -4), y + 24, hc, 3.5)
            pen.arc(x - 18, y - 14, x + 18, y + 14, 200 if i % 2 else 340, 320 if i % 2 else 100, 3, _mix(hc, 1.8))
        rib = sp.get("ribbon", (220, 40, 60))
        x, y = pts[-1][0], pts[-1][1] + 26
        pen.poly([(x, y), (x - 32, y + 34), (x + 4, y + 26)], rib, 3)
        pen.poly([(x, y), (x + 32, y + 34), (x - 4, y + 26)], rib, 3)
        pen.limb([(x, y + 10), (x + 3, y + 54)], 12, hc, 3)

    if sp.get("tie") and not back:                          # a necktie
        tc_ = sp["tie"]
        pen.poly([(-16, -786), (16, -786), (10, -760), (-10, -760)], _mix(tc_, 0.8), 3)
        pen.poly([(-10, -760), (10, -760), (24, -560), (0, -526), (-24, -560)], tc_, 3.5)
    # head (drawn before arms, so hands can touch the face)
    tn = 0.0 if back else pose.get("turn", 0.0)             # turned toward where they face (3/4 view)
    if pose.get("nohead"):                                  # side view: the head is drawn in profile afterwards
        if not pose.get("arms_behind"):
            _arms()
        return
    chub = sp.get("chubby", 0.0)                            # a round, full face
    rx, ry = r * (1 + 0.14 * chub), r * (1 + 0.06 * chub)
    if not back:
        pen.ellipse(hx - rx - 22 + 16 * tn, hy - 24, hx - rx + 18 + 16 * tn, hy + 22, skin)
        if tn < 0.25:
            pen.ellipse(hx + rx - 18, hy - 24, hx + rx + 22, hy + 22, skin)
    pen.ellipse(hx - rx, hy - ry, hx + rx, hy + ry * (1 + 0.08 * chub), skin)
    if chub and not back:                                   # double chin and full cheeks
        pen.arc(hx - r * 0.5 + 20 * tn, hy + r * 0.78, hx + r * 0.5 + 20 * tn, hy + r * 1.1, 20, 160, 4, _mix(skin, 0.7))
        for side in (-1, 1):
            cx_ = hx + side * r * 0.62 + 24 * tn
            pen.ellipse(cx_ - 24, hy + 26, cx_ + 24, hy + 52, _mix(skin, 0.96), 0)
    if back:
        pen.ellipse(hx - r - 22, hy - 4, hx - r + 18, hy + 40, skin)
        pen.ellipse(hx + r - 18, hy - 4, hx + r + 22, hy + 40, skin)
    if sp["hair"] != "none":
        _hair_front(pen, sp, hx - 14 * tn, hy, r, back)
    if sp.get("hat") == "cap":
        _cap(pen, sp, hx, hy, r, back)
    elif sp.get("hat") == "police_cap":
        _police_cap(pen, sp, hx, hy, r, back)
    elif sp.get("hat") == "beret":
        _beret(pen, sp, hx, hy, r, back)
    elif sp.get("hat") == "pagdi":
        _pagdi(pen, sp, hx, hy, r, back)
    elif sp.get("hat") == "hardhat":
        _hardhat(pen, sp, hx, hy, r, back)
    elif sp.get("hat") == "helmet":
        _helmet(pen, sp, hx, hy, r, back)
    if sp.get("halo"):                                      # a glowing halo above the head
        pen.ellipse(hx - r * 0.85, hy - r * 1.75, hx + r * 0.85, hy - r * 1.35, None, 14, (250, 214, 70))
        pen.ellipse(hx - r * 0.85, hy - r * 1.75, hx + r * 0.85, hy - r * 1.35, None, 5, (255, 246, 190))
    if sp["hair"] == "bald" and not sp.get("hat"):          # the shine on a bald head
        pen.arc(hx - r * 0.82, hy - r * 0.92, hx + r * 0.32, hy + r * 0.12, 200, 245, 9, (255, 252, 240))
    if sp.get("earrings") and not back:
        for side in ((-1,) if tn >= 0.25 else (-1, 1)):
            pen.circle(hx + side * (r + 2) + (16 * tn if side < 0 else 0), hy + 34, 10, (240, 196, 60), 3)

    if not back and "tipsy" in pose.get("fx", ()):          # tipsy: rosy cheeks
        for side in (-1, 1):
            cxk = hx + side * r * 0.55 + 20 * tn
            pen.ellipse(cxk - 30, hy + 18, cxk + 30, hy + 44, (240, 120, 120), 0)
    if not back and sp.get("stubble"):                      # a light beard shadow
        pen.pie(hx - r * 0.8 + 24 * tn, hy - r * 0.02, hx + r * 0.8 + 16 * tn, hy + r * 1.0, 0, 180, _mix(skin, 0.86), 0)
        pen.ellipse(hx - r * 0.5 + 30 * tn, hy + r * 0.48, hx + r * 0.5 + 30 * tn, hy + r * 0.92, _mix(skin, 0.8), 0)
    if not back:
        cfg = _face_cfg(pose.get("emo") or emotion)
        if "tipsy" in pose.get("fx", ()) and cfg["eyes"] in ("open", "happy", "wide"):
            cfg["eyes"] = "half"                             # tipsy: heavy, half-closed eyes
        if pose.get("eyes"):
            cfg["eyes"] = pose["eyes"]
        look = pose.get("eyes_dir", 0.0)
        fx_ = hx + 6 + 40 * tn
        ey = hy - 4
        popping = "eyes_pop" in pose.get("fx", ())
        for ex, k_ in ((fx_ - 38 + 8 * tn, 1 - 0.2 * tn), (fx_ + 38 - 2 * tn, 1.0)):    # the far eye a bit smaller
            q = _scaled(pen, ex, ey, k_) if k_ != 1.0 else pen
            if popping:
                pen.circle(ex, ey, 12, (40, 30, 30), 0)
            elif not stick.eye_extra(q, ex, ey, cfg["eyes"], t):
                _eye(q, ex, ey, cfg["eyes"], blink, look if not tn else max(look, 0.5 * tn))
        _brows(pen, fx_, ey - 36 - (8 if cfg["eyes"] == "wide" else 0), cfg["brow"])
        if tn >= 0.25:                                      # a turned nose: its outline shows on the near side
            pen.poly([(fx_ + 8, hy + 8), (fx_ + 30, hy + 32), (fx_ + 8, hy + 38)], skin, 0)
            pen.line([(fx_ + 12, hy + 10), (fx_ + 30, hy + 32), (fx_ + 10, hy + 38)], _mix(skin, 0.55), 4.5)
        else:
            pen.arc(fx_ - 12, hy + 8, fx_ + 14, hy + 34, 300, 110, 4.5, _mix(skin, 0.6))
        if sp.get("bindi"):
            pen.circle(fx_, hy - 52, 6, (200, 30, 40), 0)
        if pose.get("chew") is not None and mouth < 0.05:     # eating: open for the bite, then chewing
            mouth = pose["chew"]
        if pose.get("jaw"):                                  # jaw drop: a huge open mouth
            h = 30 + 80 * pose["jaw"]
            pen.ellipse(fx_ - 40, hy + 46, fx_ + 40, hy + 46 + h, (110, 26, 34), 4.5)
            pen.ellipse(fx_ - 22, hy + 46 + h * 0.55, fx_ + 22, hy + 46 + h * 0.95, (232, 110, 120), 0)
        else:
            _mouth(pen, fx_, hy + 72, cfg["mouth"], mouth, t)
        if sp.get("mustache") == "big":                     # a big bushy mustache
            mc = sp.get("hair_color", (60, 38, 30))
            pen.poly([(fx_ - 70, hy + 66), (fx_ - 50, hy + 34), (fx_ - 16, hy + 30), (fx_, hy + 38), (fx_ + 16, hy + 30),
                      (fx_ + 50, hy + 34), (fx_ + 70, hy + 66), (fx_ + 38, hy + 60), (fx_, hy + 56), (fx_ - 38, hy + 60)],
                     mc, 3.5)
            for dx in (-40, -20, 20, 40):
                pen.line([(fx_ + dx, hy + 40), (fx_ + dx * 1.2, hy + 54)], _mix(mc, 0.82), 3)
        elif sp.get("mustache"):
            mc = sp.get("hair_color", (60, 38, 30))
            pen.poly([(fx_ - 50, hy + 54), (fx_ - 30, hy + 36), (fx_, hy + 42), (fx_ + 30, hy + 36), (fx_ + 50, hy + 54),
                      (fx_ + 28, hy + 52), (fx_, hy + 56), (fx_ - 28, hy + 52)], mc, 3)
        if sp.get("glasses"):                               # round spectacles
            gcol = (70, 46, 34)
            fl, nr = fx_ - 38 + 8 * tn, fx_ + 38 - 2 * tn
            pen.ellipse(fl - 29 * (1 - 0.25 * tn), ey - 29, fl + 29 * (1 - 0.25 * tn), ey + 29, None, 5, gcol)
            pen.circle(nr, ey, 29, None, 5, gcol)
            pen.arc(fx_ - 12, ey - 12, fx_ + 12, ey + 6, 200, 340, 5, gcol)
            pen.line([(fl - 29 * (1 - 0.25 * tn), ey - 6), (hx - r + 4 + 16 * tn, ey - 12)], gcol, 4.5)
            if tn < 0.25:
                pen.line([(fx_ + 67, ey - 6), (hx + r - 4, ey - 12)], gcol, 4.5)
        if sp.get("shades"):                                # dark sunglasses over the eyes
            fl, nr = fx_ - 38 + 8 * tn, fx_ + 38 - 2 * tn
            for ex_, w_ in ((fl, 34 * (1 - 0.25 * tn)), (nr, 34)):
                pen.d.rounded_rectangle(pen.box(ex_ - w_, ey - 24, ex_ + w_, ey + 22), radius=14 * pen.s,
                                        fill=(24, 24, 30), outline=OUT, width=pen.wd(4))
                pen.line([(ex_ - w_ * 0.5, ey - 12), (ex_ - w_ * 0.1, ey - 16)], (120, 130, 150), 4)
            pen.line([(fl + 30, ey - 8), (nr - 30, ey - 8)], (24, 24, 30), 6)
        if female and cfg["mouth"] in ("smile", "smile_s", "flat") and mouth <= 0.08:
            pass
        _effects(pen, cfg["fx"], fx_, hy, r, t)
        if popping:
            stick.eyes_pop(pen, fx_, ey, t)

    if not pose.get("arms_behind"):
        _arms()
    if pose.get("bag") and not back:                 # shoulder bag on the left hip, strap across the chest
        pen.line([(-70, -770), (110 * bw, -470)], (110, 70, 40), 12)
        pen.d.rounded_rectangle(pen.box(-170 * bw, -520, -60 * bw, -400), radius=12 * pen.s, fill=(150, 96, 56),
                                outline=OUT, width=pen.wd(4))
        pen.line([(-160 * bw, -490), (-70 * bw, -490)], (110, 70, 40), 5)
    if pose.get("blanket") and not back:            # a quilted blanket over the body, up to the chin
        bc_, bd_ = (110, 120, 200), (86, 94, 170)
        top = -790
        pen.d.rounded_rectangle(pen.box(-190 * bw, top, 190 * bw, 20), radius=60 * pen.s, fill=bc_,
                                outline=OUT, width=pen.wd(OL))
        for yy in range(top + 120, 0, 140):
            pen.line([(-180 * bw, yy), (180 * bw, yy)], bd_, 5)
        for xx in (-90 * bw, 0, 90 * bw):
            pen.line([(xx, top + 20), (xx, 10)], bd_, 5)
        pen.d.rounded_rectangle(pen.box(-196 * bw, top - 10, 196 * bw, top + 60), radius=30 * pen.s,
                                fill=(240, 240, 250), outline=OUT, width=pen.wd(4))      # the folded top edge
    if veh:                                          # the scooter / motorbike in front, hands on its grips
        jit = 7 * math.sin(t * 61) if "shiver" in pose.get("fx", ()) else 0.0
        vp = Pen(im, ox + (pose["dx"] + jit) * s, oy, s)
        _vehicle_front(vp, veh, sp.get("vehicle_color", (210, 40, 36)), t)
        for side in (-1, 1):
            vp.circle(side * 190, -484, 26, skin)
    if pose.get("fx"):
        stick.cartoon_fx(pen, set(pose["fx"]), hx, hy, r, t, sp["skin"])

def _side_arm(spec, wk, side_sign):
    """(shoulder angle, elbow bend) in degrees for an arm seen from the side: 0 = hanging down, 90 = straight forward."""
    if wk:
        return 22 * math.sin(wk * 8) * side_sign, 18
    if spec[0] == "fk":
        return max(-30, min(170, spec[1])), max(0, spec[2])
    # a hand target near the body (hips, phone, face...): reach forward to that height
    ty = spec[2]
    up = max(0.0, min(1.0, (-ty - 480) / 420))
    return 25 + 95 * up, 60 + 40 * up


def draw_human_side(im, ox, oy, s, sp, pose, emotion, mouth, blink, t):
    """A person seen from the side, facing +x: the body in profile, the far arm and leg behind it (a little
    darker), legs striding front to back, arms swinging, and the head in profile."""
    pen = Pen(im, ox + pose["dx"] * s, oy + pose["dy"] * s, s)
    bw = sp.get("build", 1.0)
    skin, tc, bc = sp["skin"], sp["top_color"], sp["bottom_color"]
    dress = sp["bottom"] == "dress"
    kurta = sp["top"] in ("kurta",)
    shoe = sp.get("shoe", (44, 40, 42))
    wk = pose.get("walk", 0.0)
    hip = (0, -260 if dress else -470)
    sh = (4, -742)
    stc = sp.get("shirt_color", tc) if sp["top"] == "open_shirt" else tc
    long_sleeve = sp["top"] in ("kurta", "hoodie", "uniform")

    def leg(sign, far):
        a = math.radians(26 * math.sin(wk * 8) * sign) if wk else math.radians(6 * sign)
        ln = -34 - hip[1]
        foot = (hip[0] + ln * math.sin(a), hip[1] + ln * math.cos(a))
        lift = max(0.0, math.cos(wk * 8) * sign) * 26 if wk else 0
        foot = (foot[0], foot[1] - lift)
        knee, foot = _ik(hip[0], hip[1], foot[0], foot[1], ln * 0.5 + 6, ln * 0.5 + 6, 1)
        col = bc if not dress else _mix(bc, 1.1)
        if sp["bottom"] == "shorts":
            col = skin
        c = _mix(col, 0.8) if far else col
        pen.limb([hip, knee, foot], 40 * bw ** 0.5, c)
        if sp["bottom"] == "shorts":
            pen.limb([hip, (hip[0] + (knee[0] - hip[0]) * 0.8, hip[1] + (knee[1] - hip[1]) * 0.8)], 50,
                     _mix(bc, 0.8) if far else bc)
        sc_ = _mix(shoe, 0.8) if far else shoe
        pen.ellipse(foot[0] - 22, foot[1] - 22, foot[0] + 58, foot[1] + 14, sc_)

    def arm(sign, far):
        spec = pose["L" if far else "R"]
        a_deg, e_deg = _side_arm(spec, wk, sign)
        a = math.radians(a_deg)
        el = (sh[0] + 150 * math.sin(a), sh[1] + 150 * math.cos(a))
        b = math.radians(a_deg + e_deg)
        hand = (el[0] + 140 * math.sin(b), el[1] + 140 * math.cos(b))
        k = 0.8 if far else 1.0
        pen.limb([sh, el, hand], 30, _mix(skin, k))
        if sp["top"] in ("tshirt", "tee_print", "vest", "uniform", "kurta", "hoodie", "open_shirt"):
            f = 1.0 if long_sleeve else 0.45
            mid = (sh[0] + (el[0] - sh[0]) * f, sh[1] + (el[1] - sh[1]) * f)
            if sp["top"] != "vest":
                pen.limb([sh, mid], 44, _mix(stc, k))
            if long_sleeve:
                fm = (el[0] + (hand[0] - el[0]) * 0.6, el[1] + (hand[1] - el[1]) * 0.6)
                pen.limb([el, fm], 40, _mix(stc, k))
        pen.circle(hand[0], hand[1], 24, _mix(skin, k))
        return el, hand

    veh = sp.get("vehicle") if pose.get("ride") is not None else None
    if veh:                                           # on the motorbike: the bike under them, legs bent onto it
        if veh != "seat":
            _vehicle_side(Pen(im, ox + pose["dx"] * s, oy, s), veh, sp.get("vehicle_color", (30, 30, 34)), 1, t)
        if sp.get("pillion"):                         # the passenger behind, a little higher on the back seat
            pp = dict(pose, L=("ik", 140, -600), R=("ik", 140, -600))   # hands forward, on the rider's waist
            draw_human_side(im, ox + (pose["dx"] - 200) * s, oy - 30 * s, s, sp["pillion"], pp, "happy", 0.0, 0.0, t)

        def leg(sign, far):                           # noqa: F811
            col = bc if sp["bottom"] != "shorts" else skin
            c = _mix(col, 0.8) if far else col
            knee, foot = (hip[0] + 190, hip[1] + 40), (hip[0] + 130, -150 - pose["dy"])
            pen.limb([hip, knee, foot], 40 * bw ** 0.5, c)
            sc_ = _mix(shoe, 0.8) if far else shoe
            pen.ellipse(foot[0] - 22, foot[1] - 22, foot[0] + 58, foot[1] + 14, sc_)
    # far leg and far arm, behind the body
    leg(-1, True)
    if not pose.get("ride"):
        arm(-1, True)
    # the body in profile: back curve behind, chest and belly in front
    fat = max(0.0, bw - 1)
    front, back_ = 66 + 120 * fat, -64 - 40 * fat
    if kurta or dress:
        hem = -250 if kurta else -260
        body = [(back_ + 8, -790), (front - 10, -790), (front + 6, -700), (front + 10 + 30 * fat, -560),
                (front + 30, hem), (back_ - 30, hem), (back_ - 6, -560), (back_, -700)]
    else:
        body = [(back_ + 8, -790), (front - 10, -790), (front + 6, -700), (front + 14 + 36 * fat, -580),
                (front + 4, -470), (back_ + 4, -470), (back_ - 4, -600), (back_, -700)]
    leg(1, False)
    if not (kurta or dress):
        pen.limb([(back_ + 20, -470), (front - 20, -470)], 50, bc)                              # hips / belt line
    if sp["top"] == "open_shirt":                         # the open shirt from the side, the tee showing in front
        pen.poly(body, stc)
        pen.poly([(front - 26, -786), (front - 8, -786), (front + 8, -690), (front + 10, -480), (front - 20, -480)], tc, 3)
        dark = _mix(stc, 0.62)
        for x in (back_ + 30, back_ + 70, front - 40):
            pen.line([(x, -770), (x, -490)], dark, 5)
        for y in (-700, -620, -540):
            pen.line([(back_ + 6, y), (front - 26, y)], dark, 5)
    else:
        pen.poly(body, tc)
    if kurta and not sp.get("plain"):                       # the pallu / dupatta seen from the side
        pen.poly([(back_ + 6, -790), (back_ + 40, -790), (back_ + 30, -420), (back_ - 4, -440)], sp.get("accent", _mix(tc, 0.7)), 4)
    if sp.get("gamchha"):                                   # the gamchha over the near shoulder
        gc, gl = sp["gamchha"]
        pen.poly([(-10, -800), (34, -800), (48, -560), (8, -560)], gc, 4)
        for y in (-760, -720, -680, -640, -600):
            pen.line([(-6 + (y + 800) * 0.06, y), (36 + (y + 800) * 0.06, y)], gl, 4)
    if sp.get("stripes"):
        for yy in range(-735, -480, 52):
            pen.line([(back_ + 6, yy), (front - 4, yy)], sp["stripes"], 16)
    el, hand = arm(1, False)
    if pose.get("prop") and pose["prop"] not in ("phone_ear",):
        _prop(pen, pose["prop"], hand, None, skin, pose.get("bite", 0))
    draw_profile_head(pen, sp, pose, emotion, mouth, blink, t)


def draw_profile_head(pen, sp, pose, emotion, mouth, blink, t):
    """A person's head seen from the side (facing +x): one eye, the nose sticking out, the ear in the middle,
    hair at the back. Used for people walking past and walking in or out."""
    skin, hc, hair = sp["skin"], sp["hair_color"], sp["hair"]
    r = 104
    hx, hy = pose["head_dx"] + 16, -890 + pose["head_dy"]
    if hair == "long":
        pen.ellipse(hx - r * 1.15, hy - r * 1.0, hx + r * 0.3, hy + r * 1.75, hc)
    elif hair == "bun":
        pen.circle(hx - r * 0.98, hy - r * 0.3, r * 0.42, hc)
    elif hair == "braid":                                   # the plait hangs down the back
        for i in range(8):
            x, y = hx - r * 0.88 - 3 * i, hy + 18 + 42 * i
            pen.ellipse(x - 22, y - 25, x + 22, y + 25, hc, 3.5)
        rib = sp.get("ribbon", (220, 40, 60))
        x, y = hx - r * 0.88 - 24, hy + 18 + 42 * 8 - 10
        pen.poly([(x, y), (x - 30, y + 32), (x + 4, y + 24)], rib, 3)
        pen.poly([(x, y), (x + 30, y + 32), (x - 4, y + 24)], rib, 3)
    pen.limb([(hx - 14, hy + r * 0.75), (hx - 20, hy + r * 1.3)], 52, skin)                        # neck
    pen.circle(hx, hy, r, skin)
    pen.poly([(hx + r * 0.84, hy - 22), (hx + r * 1.18, hy + 22), (hx + r * 0.88, hy + 36)], skin, 4.5)   # nose
    pen.poly([(hx + r * 0.76, hy - 16), (hx + r * 1.08, hy + 21), (hx + r * 0.8, hy + 30)], skin, 0)
    if hair in REAL_HAIR:
        _real_hair_profile(pen, sp, hx, hy, r)
    elif hair in ("short", "quiff", "side", "spiky", "long", "braid", "bun"):
        pen.pie(hx - r * 1.06, hy - r * 1.12, hx + r * 1.02, hy + r * 0.8, 135, 338, hc)
        if hair == "spiky":
            for k in range(5):
                a_ = math.radians(-160 + k * 26)
                bx, by = hx + r * 0.8 * math.cos(a_), hy + r * 0.8 * math.sin(a_)
                pen.poly([(bx - 14, by), (hx + r * 1.38 * math.cos(a_), hy + r * 1.38 * math.sin(a_)), (bx + 14, by)], hc)
    elif hair == "bald":
        pen.ellipse(hx - r * 1.0, hy - r * 0.4, hx - r * 0.5, hy + r * 0.25, hc, 3.5)
        if not sp.get("hat"):
            pen.arc(hx - r * 0.6, hy - r * 0.95, hx + r * 0.6, hy + r * 0.2, 215, 260, 9, (255, 252, 240))
    pen.ellipse(hx - r * 0.3, hy - 26, hx + r * 0.06, hy + 30, skin)                              # ear
    pen.arc(hx - r * 0.22, hy - 14, hx, hy + 18, 100, 260, 3.5, _mix(skin, 0.6))
    if sp.get("hat") == "cap":
        _cap(pen, sp, hx, hy, r, False)
    elif sp.get("hat") == "police_cap":
        _police_cap(pen, sp, hx, hy, r, False)
    elif sp.get("hat") == "pagdi":
        _pagdi(pen, sp, hx, hy, r, False)
    elif sp.get("hat") == "hardhat":
        _hardhat(pen, sp, hx, hy, r, False)
    elif sp.get("hat") == "helmet":
        _helmet(pen, sp, hx, hy, r, False)
        c_ = sp.get("hat_color", (240, 140, 30))                    # its tail hangs at the back
        pen.poly([(hx - r * 0.95, hy - r * 0.6), (hx - r * 0.6, hy - r * 0.6), (hx - r * 0.75, hy + r * 0.8),
                  (hx - r * 1.05, hy + r * 0.75)], c_)
    if sp.get("earrings"):
        pen.circle(hx - r * 0.12, hy + 38, 10, (240, 196, 60), 3)
    cfg = _face_cfg(pose.get("emo") or emotion)
    ex, ey = hx + r * 0.52, hy - 8
    _eye(pen, ex, ey, cfg["eyes"], blink, 0.6)
    b = cfg["brow"] if isinstance(cfg["brow"], (int, float)) else 0
    pen.line([(ex - 20, ey - 38 + 6 * b), (ex + 20, ey - 38 - 6 * b)], OUT, 8)
    if sp.get("glasses"):
        pen.circle(ex + 4, ey, 27, None, 5, (70, 46, 34))
        pen.line([(ex - 23, ey - 6), (hx - r * 0.12, ey - 10)], (70, 46, 34), 4.5)
    mx, my = hx + r * 0.66, hy + 64
    if mouth > 0.08 or pose.get("chew"):
        m = max(mouth, pose.get("chew") or 0)
        pen.ellipse(mx - 18, my - 6 - 10 * m, mx + 18, my + 8 + 22 * m, (110, 26, 34), 4)
    elif cfg["mouth"] in ("smile", "laugh", "smile_s"):
        pen.arc(mx - 22, my - 18, mx + 16, my + 8, 20, 120, 5)
    elif cfg["mouth"] in ("frown", "cry"):
        pen.arc(mx - 20, my, mx + 14, my + 22, 220, 330, 5)
    elif cfg["mouth"] == "o":
        pen.ellipse(mx - 10, my - 10, mx + 10, my + 12, (110, 26, 34), 4)
    else:
        pen.line([(mx - 14, my), (mx + 12, my)], OUT, 5)
    if sp.get("mustache"):
        big = sp["mustache"] == "big"
        pen.poly([(hx + r * 0.48, hy + 40), (hx + r * 0.98, hy + 36), (hx + r * (1.02 if big else 0.94), hy + (58 if big else 50)),
                  (hx + r * 0.52, hy + (58 if big else 52))], sp.get("hair_color", (60, 38, 30)), 3)
    if sp.get("bindi"):
        pen.circle(hx + r * 0.78, hy - 52, 6, (200, 30, 40), 0)
    _effects(pen, cfg["fx"], hx + r * 0.4, hy, r, t, sides=(1,))


PHONE_W, PHONE_H = 82, 160      # one phone size for every action (using it, holding it, a call at the ear)


def _phone_back(pen, cx, cy, w, h, skin=None):
    """A real-sized smartphone seen from the back (what you see when someone looks at their phone):
    dark body, camera module with three lenses and a flash, and the screen's light spilling around the edges."""
    pen.d.rounded_rectangle(pen.box(cx - w / 2 - 7, cy - h / 2 - 7, cx + w / 2 + 7, cy + h / 2 + 7),
                            radius=22 * pen.s, fill=(150, 200, 255))                      # screen light spill
    pen.d.rounded_rectangle(pen.box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), radius=16 * pen.s,
                            fill=(46, 50, 62), outline=OUT, width=pen.wd(4))
    pen.d.rounded_rectangle(pen.box(cx - w / 2 + 6, cy - h / 2 + 6, cx + w / 2 - 6, cy + h / 2 - 6),
                            radius=12 * pen.s, outline=(78, 84, 100), width=pen.wd(2.5))  # edge highlight
    mx, my = cx - w / 2 + 10, cy - h / 2 + 10                                            # camera module
    pen.d.rounded_rectangle(pen.box(mx, my, mx + 40, my + 46), radius=9 * pen.s, fill=(30, 32, 40),
                            outline=(90, 96, 110), width=pen.wd(2))
    for lx, ly in ((mx + 12, my + 13), (mx + 12, my + 33), (mx + 29, my + 23)):
        pen.circle(lx, ly, 7.5, (14, 16, 22), 2, (120, 126, 140))
        pen.circle(lx - 2, ly - 2, 2, (180, 200, 240), 0)
    pen.circle(mx + 30, my + 9, 3, (250, 240, 200), 0)                                  # flash
    pen.circle(cx, cy + 6, 9, (70, 76, 90), 0)                                          # logo
    if skin:                                                                            # fingers around the sides
        for side in (-1, 1):
            for k in range(3):
                fy = cy + h * 0.05 + k * 22
                pen.ellipse(cx + side * (w / 2) - 13, fy - 9, cx + side * (w / 2) + 13, fy + 9, skin, 3)


def _label_text(pen, text, cx, cy, ang_deg, size):
    """White bold letters centred at (cx, cy) in character units, rotated by ang_deg (for a label)."""
    from PIL import ImageFont
    px = max(6, round(size * pen.s))
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", px)
    except OSError:
        font = ImageFont.load_default()
    tw = pen.d.textlength(text, font=font)
    tile = Image.new("RGBA", (int(tw) + 4, int(px * 1.3) + 4), (0, 0, 0, 0))
    ImageDraw.Draw(tile).text((2, 0), text, font=font, fill=(255, 255, 255, 255))
    if ang_deg:
        tile = tile.rotate(ang_deg, expand=True, resample=Image.BICUBIC)
    X, Y = pen.p(cx, cy)
    _paste_on(pen, tile, X, Y)


def _paste_on(pen, tile, X, Y):
    img = pen.img
    img.alpha_composite(tile, (max(0, round(X - tile.width / 2)), max(0, round(Y - tile.height / 2))))


def _fingers(pen, x, y, ang, width, skin):
    """A right hand gripping something round (a glass, a bottle), centred at (x, y), as you would see it: the back
    of the hand and the wrist on the right side of the object, the thumb resting up its front, and four short
    fingers curling round the front from the right, each a little shorter than the one above, with rounded tips
    and small nails. `ang` turns it with the object; `width` is the object's width."""
    skin = skin or (200, 140, 95)
    shade, crease, nail = _mix(skin, 0.86), _mix(skin, 0.72), _mix(skin, 1.15)
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))

    def R(u, v):                                   # u across the object (+ = to the right), v along it (+ = down)
        return (x + u * ca - v * sa, y + u * sa + v * ca)
    h = width / 2
    # wrist and the back of the hand, on the right side of the object
    pen.poly([R(h - 4, -30), R(h + 30, -36), R(h + 58, -8), R(h + 62, 46), R(h + 34, 62), R(h - 2, 44)], skin, 3.5)
    pen.line([R(h + 26, -20), R(h + 36, 40)], shade, 3)
    # four fingers across the front, from the right edge, curling slightly down; index on top, little finger last
    for i, (reach, th) in enumerate(((0.62, 15), (0.66, 15.5), (0.56, 14.5), (0.40, 13))):
        v0 = -20 + i * 15.5
        start, mid, tip = R(h + 6, v0), R(h - width * reach * 0.55, v0 + 2), R(h - width * reach, v0 + 5)
        pen.line([start, mid, tip], OUT, th + 4)
        pen.line([start, mid, tip], skin if i % 2 == 0 else shade, th)
        kx, ky = R(h - width * reach * 0.45, v0 + 1.5)                                   # knuckle crease
        nx, ny = R(h - width * reach * 0.45, v0 + 1.5 + th * 0.4)
        pen.line([(kx, ky - th * 0.35), (kx + 1, ky + th * 0.35)], crease, 1.8)
        pen.ellipse(tip[0] - 5, tip[1] - 4, tip[0] + 4, tip[1] + 4, nail, 1.2)             # nail at the tip
    # the thumb: from the base of the hand up the front, tip pointing up-left
    base, knuckle, tipt = R(h + 4, -26), R(h - 8, -44), R(h - 22, -58)
    pen.line([base, knuckle, tipt], OUT, 19)
    pen.line([base, knuckle, tipt], skin, 15)
    pen.ellipse(tipt[0] - 6, tipt[1] - 5, tipt[0] + 5, tipt[1] + 5, nail, 1.2)


def _swig_bottle(pen, kind, x, y, skin):
    """A bottle tipped up to the lips: the neck at the mouth, the bottom up and out, fingers round its middle."""
    body, label = ((52, 30, 24), (214, 36, 40)) if kind == "cola_swig" else ((150, 205, 245), (60, 130, 220))
    nx, ny = x - 46, y + 58
    dx_, dy_ = 0.62, -0.78
    px_, py_ = -dy_, dx_

    def R(u, v):
        return (nx + dx_ * u + px_ * v, ny + dy_ * u + py_ * v)
    pen.poly([R(0, -12), R(0, 12), R(50, 28), R(50, -28)], body, 4)
    pen.poly([R(50, -28), R(50, 28), R(230, 28), R(230, -28)], body, 4)
    pen.poly([R(150, -27), R(150, 27), R(215, 27), R(215, -27)], label, 0)
    if kind == "cola_swig":
        lx, ly = R(182, 0)
        _label_text(pen, "COLA", lx, ly, math.degrees(math.atan2(-dy_, dx_)), 30)
    pen.line([R(60, -14), R(140, -14)], _mix(body, 1.6), 4)
    for k_ in range(3):
        bx, by = R(120 - 25 * k_, 8 - 6 * k_)
        pen.circle(bx, by, 5, (255, 255, 255), 0)
    hx, hy = R(95, 0)
    _fingers(pen, hx, hy, math.degrees(math.atan2(dy_, dx_)) + 90, 56, skin)


def _parcel(pen, x, y, k=1.0):
    """A food-delivery parcel: brown box with tape and an orange label."""
    w, h = 150 * k, 110 * k
    pen.d.rounded_rectangle(pen.box(x - w / 2, y - h / 2, x + w / 2, y + h / 2), radius=8 * pen.s,
                            fill=(196, 150, 96), outline=OUT, width=pen.wd(4))
    pen.d.rectangle(pen.box(x - 10 * k, y - h / 2, x + 10 * k, y + h / 2), fill=(222, 196, 140))   # tape
    pen.d.rounded_rectangle(pen.box(x + 22 * k, y - 10 * k, x + 64 * k, y + 26 * k), radius=4 * pen.s,
                            fill=(252, 98, 44), outline=OUT, width=pen.wd(2))                   # label


def _chappal(pen, x, y, ang=0.0, k=1.0):
    """A blue rubber chappal (flip-flop) seen from above."""
    ca, sa = math.cos(ang), math.sin(ang)
    rot = lambda px, py: (x + (px * ca - py * sa) * k, y + (px * sa + py * ca) * k)   # noqa: E731
    sole = [rot(28 * math.cos(u) * (1 + 0.15 * math.sin(u)), 70 * math.sin(u)) for u in
            [i * 2 * math.pi / 24 for i in range(24)]]
    q = [pen.p(*pt) for pt in sole]
    pen.d.polygon(q, fill=(60, 120, 210))
    pen.d.line(q + [q[0]], fill=OUT, width=pen.wd(4), joint="curve")
    pen.line([rot(0, -40), rot(-24, 10)], (240, 240, 240), 9)                            # strap
    pen.line([rot(0, -40), rot(24, 10)], (240, 240, 240), 9)


def _jug(pen, x, y, tilt=0.0, k=1.0):
    """A plastic water jug (blue, see-through, water inside) with a handle."""
    ca, sa = math.cos(tilt), math.sin(tilt)
    rot = lambda px, py: (x + (px * ca - py * sa) * k, y + (px * sa + py * ca) * k)   # noqa: E731
    body = [rot(-52, -70), rot(52, -70), rot(60, 70), rot(-60, 70)]
    pen.poly(body, (150, 200, 240), 4)
    pen.poly([rot(-56, -10), rot(56, -10), rot(60, 70), rot(-60, 70)], (90, 160, 230), 0)
    pen.d.line([pen.p(*rot(-52, -70)), pen.p(*rot(52, -70))], fill=OUT, width=pen.wd(6))
    pen.poly([rot(40, -70), rot(78, -96), rot(56, -60)], (150, 200, 240), 3)             # spout
    pen.arc(*[v for v in (x - 110 * k, y - 50 * k, x - 30 * k, y + 50 * k)], 90, 270, 7, OUT)


def _food(pen, kind, x, y):
    """A food / fruit / vegetable, about hand-sized, centred at (x, y)."""
    if kind == "burger":                    # a big burger: bun, lettuce, cheese, patty
        pen.pie(x - 62, y - 70, x + 62, y + 6, 180, 360, (226, 160, 70), 4)                  # top bun
        for dx in (-30, 0, 26):
            pen.ellipse(x + dx - 5, y - 50, x + dx + 5, y - 42, (255, 244, 210), 0)          # sesame
        pen.d.rounded_rectangle(pen.box(x - 64, y - 34, x + 64, y - 18), radius=6 * pen.s, fill=(110, 190, 70),
                                outline=OUT, width=pen.wd(3))                                 # lettuce
        pen.poly([(x - 60, y - 20), (x + 60, y - 20), (x + 44, y - 4), (x - 50, y - 6)], (250, 200, 40), 3)   # cheese
        pen.d.rounded_rectangle(pen.box(x - 60, y - 10, x + 60, y + 12), radius=10 * pen.s, fill=(110, 60, 36),
                                outline=OUT, width=pen.wd(3))                                 # patty
        pen.d.rounded_rectangle(pen.box(x - 58, y + 10, x + 58, y + 34), radius=10 * pen.s, fill=(226, 160, 70),
                                outline=OUT, width=pen.wd(3))                                 # bottom bun
        return
    if kind == "chips":                     # a crinkly packet of chips, open at the top
        pen.poly([(x - 48, y - 70), (x + 48, y - 74), (x + 54, y + 60), (x - 54, y + 62)], (250, 196, 30), 4)
        for k in range(5):
            pen.line([(x - 48 + k * 24, y - 72), (x - 44 + k * 24, y - 62)], (200, 150, 20), 3)
        pen.ellipse(x - 30, y - 30, x + 30, y + 22, (214, 40, 40), 3)                        # brand blob
        pen.line([(x - 18, y - 4), (x + 18, y - 4)], (255, 255, 255), 6)
        for dx, dy in ((-20, -84), (6, -92), (26, -80)):                                     # chips poking out
            pen.ellipse(x + dx - 16, y + dy - 10, x + dx + 16, y + dy + 10, (246, 214, 120), 2.5)
        return
    if kind == "samosa":
        pen.poly([(x - 44, y + 26), (x + 44, y + 26), (x, y - 56)], (226, 172, 84), 4)
        pen.line([(x - 30, y + 14), (x + 30, y + 14)], (196, 140, 60), 4)
        for dx, dy in ((-10, -4), (8, 4), (0, -24)):
            pen.circle(x + dx, y + dy, 3, (180, 120, 50), 0)
    elif kind == "jalebi":
        pts = [(x + (4 + 2.6 * a) * math.cos(a), y + (4 + 2.6 * a) * math.sin(a)) for a in [i * 0.35 for i in range(48)]]
        pen.line(pts, (176, 90, 20), 13)
        pen.line(pts, (246, 150, 40), 8)
    elif kind == "vada_pav":
        pen.pie(x - 46, y - 46, x + 46, y + 20, 180, 360, (214, 160, 90), 4)
        pen.ellipse(x - 44, y - 16, x + 44, y + 6, (150, 110, 40), 3)
        pen.line([(x - 40, y + 2), (x + 40, y + 2)], (90, 170, 70), 6)
        pen.ellipse(x - 46, y + 2, x + 46, y + 30, (214, 160, 90), 4)
    elif kind == "banana":
        pen.poly([(x - 50, y - 30), (x - 30, y + 10), (x + 10, y + 26), (x + 50, y + 16), (x + 52, y + 6),
                  (x + 10, y + 8), (x - 26, y - 8), (x - 40, y - 34)], (246, 208, 60), 4)
        pen.circle(x - 46, y - 34, 6, (90, 70, 40), 0)
    elif kind == "apple":
        pen.circle(x, y, 32, (204, 40, 50), 4)
        pen.line([(x, y - 30), (x + 4, y - 48)], (100, 70, 40), 5)
        pen.ellipse(x + 4, y - 50, x + 26, y - 38, (80, 160, 70), 2)
        pen.circle(x - 12, y - 10, 6, (240, 120, 120), 0)
    elif kind == "mango":
        pen.ellipse(x - 30, y - 40, x + 34, y + 34, (250, 184, 50), 4)
        pen.ellipse(x - 6, y - 46, x + 14, y - 34, (90, 160, 60), 2)
        pen.circle(x + 12, y + 10, 10, (240, 120, 50), 0)
    elif kind == "orange":
        pen.circle(x, y, 32, (246, 150, 40), 4)
        for dx, dy in ((-10, -8), (8, 4), (-4, 12), (12, -14)):
            pen.circle(x + dx, y + dy, 2.5, (220, 120, 30), 0)
        pen.ellipse(x - 4, y - 36, x + 10, y - 26, (80, 150, 60), 0)
    elif kind == "grapes":
        for k, (dx, dy) in enumerate(((-20, -24), (0, -26), (20, -24), (-12, -6), (10, -6), (0, 12), (-22, -8), (22, -8))):
            pen.circle(x + dx, y + dy, 13, (120, 60, 140), 2.5)
        pen.line([(x, y - 40), (x + 6, y - 56)], (90, 120, 50), 4)
    elif kind == "watermelon":
        pen.pie(x - 54, y - 50, x + 54, y + 58, 180, 360, (70, 150, 70), 4)
        pen.pie(x - 46, y - 42, x + 46, y + 50, 180, 360, (236, 70, 70), 0)
        for dx in (-22, 0, 22):
            pen.ellipse(x + dx - 3, y - 20, x + dx + 3, y - 10, (30, 30, 30), 0)
    elif kind == "tomato":
        pen.circle(x, y, 30, (214, 52, 44), 4)
        pen.poly([(x - 12, y - 30), (x, y - 38), (x + 12, y - 30), (x, y - 24)], (70, 150, 60), 2)
    elif kind == "onion":
        pen.poly([(x, y - 46), (x + 30, y - 4), (x + 22, y + 26), (x - 22, y + 26), (x - 30, y - 4)], (186, 90, 130), 4)
        pen.line([(x, y - 40), (x, y + 22)], (150, 60, 100), 3)
    elif kind == "potato":
        pen.ellipse(x - 36, y - 26, x + 36, y + 26, (184, 140, 86), 4)
        for dx, dy in ((-14, -6), (10, 6), (16, -10)):
            pen.circle(x + dx, y + dy, 3, (140, 100, 60), 0)
    elif kind == "carrot":
        pen.poly([(x - 18, y - 40), (x + 18, y - 40), (x + 2, y + 50)], (240, 130, 40), 4)
        for dx in (-10, 0, 10):
            pen.line([(x + dx * 0.5, y - 40), (x + dx, y - 64)], (70, 150, 60), 5)
    elif kind == "brinjal":
        pen.ellipse(x - 26, y - 34, x + 26, y + 46, (110, 60, 140), 4)
        pen.poly([(x - 18, y - 30), (x + 18, y - 30), (x, y - 48)], (80, 140, 60), 2)
    elif kind == "chilli":
        pen.line([(x - 8, y - 46), (x + 6, y - 10), (x - 2, y + 30), (x - 16, y + 44)], (60, 160, 60), 10)
        pen.line([(x - 8, y - 46), (x - 4, y - 58)], (90, 120, 50), 4)
    elif kind == "cucumber":                # kheera: long, dark green, light stripes
        pen.ellipse(x - 22, y - 62, x + 22, y + 52, (60, 140, 60), 4)
        for dx in (-9, 0, 9):
            pen.line([(x + dx, y - 44), (x + dx * 1.1, y + 36)], (130, 196, 110), 3)
        pen.ellipse(x - 8, y - 66, x + 8, y - 54, (200, 210, 120), 0)
    elif kind == "lemon":
        pen.ellipse(x - 30, y - 24, x + 30, y + 24, (246, 226, 70), 4)
        pen.circle(x + 30, y, 5, (220, 200, 50), 0)
        pen.circle(x - 30, y, 5, (220, 200, 50), 0)
    elif kind == "cauliflower":             # gobhi: white florets in green leaves
        pen.pie(x - 52, y - 30, x + 52, y + 50, 0, 180, (90, 160, 80), 4)
        for dx, dy in ((-24, -6), (0, -16), (24, -6), (-12, 10), (12, 10)):
            pen.circle(x + dx, y + dy, 18, (246, 242, 226), 3)
    elif kind == "bhindi":                  # lady finger: thin, ridged, green
        pen.poly([(x - 8, y - 58), (x + 10, y - 50), (x + 6, y + 40), (x, y + 52), (x - 6, y + 40)], (100, 170, 70), 4)
        pen.line([(x - 6, y - 60), (x - 2, y - 72)], (80, 120, 50), 5)
        pen.line([(x + 2, y - 46), (x + 1, y + 40)], (70, 140, 50), 2)
    elif kind == "garlic":
        pen.poly([(x, y - 46), (x + 30, y - 4), (x + 26, y + 24), (x - 26, y + 24), (x - 30, y - 4)], (246, 240, 226), 4)
        for dx in (-12, 0, 12):
            pen.line([(x + dx * 0.4, y - 36), (x + dx, y + 20)], (210, 200, 186), 3)
    elif kind == "peas":                    # a matar pod, opened a little
        pen.ellipse(x - 52, y - 20, x + 52, y + 20, (110, 180, 80), 4)
        for dx in (-30, -10, 10, 30):
            pen.circle(x + dx, y, 9, (150, 210, 100), 2)
    elif kind == "bhutta":                  # roasted corn on the cob
        pen.ellipse(x - 20, y - 64, x + 20, y + 44, (232, 190, 70), 4)
        for k in range(6):
            yy = y - 50 + k * 16
            pen.line([(x - 14, yy), (x + 14, yy)], (200, 150, 50), 3)
        for dx, dy in ((-6, -30), (8, -4), (-4, 20)):
            pen.circle(x + dx, y + dy, 6, (110, 70, 40), 0)                       # roasted spots
        pen.poly([(x - 20, y + 30), (x + 20, y + 30), (x + 30, y + 64), (x - 30, y + 64)], (190, 210, 120), 3)  # husk
    elif kind == "coconut":
        pen.circle(x, y, 40, (130, 90, 50), 4)
        for dx, dy in ((-10, -14), (8, -16), (0, -2)):
            pen.circle(x + dx, y + dy, 5, (70, 46, 30), 0)
    elif kind == "cabbage":
        pen.circle(x, y, 40, (130, 196, 100), 4)
        pen.arc(x - 30, y - 30, x + 30, y + 30, 200, 340, 3, (90, 150, 70))
        pen.arc(x - 20, y - 14, x + 20, y + 26, 200, 340, 3, (90, 150, 70))


def _scaled(pen, cx, cy, k):
    """The same pen drawing k times bigger around (cx, cy)."""
    q = Pen.__new__(Pen)
    q.d, q.s = pen.d, pen.s * k
    q.ox, q.oy = pen.ox + cx * pen.s * (1 - k), pen.oy + cy * pen.s * (1 - k)
    return q


def _prop(pen, kind, hand, other=None, skin=None, bite=0):
    x, y = hand
    k = max(0.45, 1 - 0.14 * bite)          # eaten a bit more with every bite
    if kind == "snack" and bite:
        pen.circle(x, y - 18, 22 * k, (230, 180, 80), 4)
        return
    if kind == "burger":                    # each bite takes a scalloped bite out of the right side
        bt = min(bite, 3)
        xr = x + 62 - 24 * bt                        # the bitten edge moves left with every bite
        yc = y - 44
        crumb = (250, 232, 180)
        bun = []                                     # the top bun: a half dome that ends at the bitten edge
        for i in range(25):
            a_ = math.pi * i / 24
            bx = x - 62 * math.cos(a_)
            bun.append((min(bx, xr), yc - 32 - 38 * math.sin(a_)))
        bun += [(xr, yc - 32), (x - 62, yc - 32)]
        pen.poly(bun, (226, 160, 70), 4)
        for y0, y1, col in ((yc - 34, yc - 18, (110, 190, 70)), (yc - 20, yc - 4, (250, 200, 40)),
                            (yc - 10, yc + 12, (110, 60, 36)), (yc + 10, yc + 34, (226, 160, 70))):
            pen.d.rounded_rectangle(pen.box(x - 62, y0, xr, y1), radius=8 * pen.s, fill=col, outline=OUT,
                                    width=pen.wd(3))
        for dx in (-30, 0, 26):
            if x + dx < xr - 10:
                pen.ellipse(x + dx - 5, yc - 54, x + dx + 5, yc - 46, (255, 244, 210), 0)
        if bt:                                       # the bite: the top bun ends at xr too, with scalloped bread
            for k_ in range(4):
                cy_ = yc - 60 + k_ * 26
                pen.ellipse(xr - 16, cy_ - 15, xr + 12, cy_ + 15, crumb, 3)
        pen.circle(x, y, 24, skin or (200, 140, 95), 4)
        return
    if kind in FOODS:                       # held up in the fingers
        _food(_scaled(pen, x, y - 44, k) if k < 1 else pen, kind, x, y - 44)
        pen.circle(x, y, 24, skin or (200, 140, 95), 4)
        return
    if kind in ("cutting_chai", "kulhad"):
        if kind == "cutting_chai":          # a small glass of chai
            pen.poly([(x - 20, y - 60), (x + 20, y - 60), (x + 15, y + 6), (x - 15, y + 6)], (236, 244, 248), 4)
            pen.poly([(x - 17, y - 44), (x + 17, y - 44), (x + 14, y + 4), (x - 14, y + 4)], (176, 110, 56), 0)
            pen.line([(x - 16, y - 44), (x + 16, y - 44)], (236, 214, 180), 4)
        else:                               # a clay cup
            pen.poly([(x - 24, y - 56), (x + 24, y - 56), (x + 16, y + 8), (x - 16, y + 8)], (178, 92, 58), 4)
            pen.ellipse(x - 22, y - 62, x + 22, y - 50, (176, 110, 56), 2)
        pen.circle(x, y - 4, 22, skin or (200, 140, 95), 4)
        return
    if kind == "tasla" and other is not None:    # an iron pan of wet cement, held by its rim in both hands
        cx, cy = (hand[0] + other[0]) / 2, (hand[1] + other[1]) / 2 + 10
        pen.pie(cx - 190, cy - 110, cx + 190, cy + 90, 0, 180, (70, 72, 78))                    # bowl
        pen.ellipse(cx - 200, cy - 34, cx + 200, cy + 24, (96, 98, 104))                         # rim
        pen.ellipse(cx - 172, cy - 26, cx + 172, cy + 14, (150, 150, 146), 0)                    # cement
        pen.ellipse(cx - 120, cy - 52, cx + 90, cy + 4, (166, 166, 160), 3)                      # heaped up
        pen.arc(cx - 90, cy - 46, cx + 20, cy - 10, 200, 300, 4, (196, 196, 190))
        return
    if kind == "plate_samosa" and other is not None:
        cx, cy = (hand[0] + other[0]) / 2, (hand[1] + other[1]) / 2
        pen.ellipse(cx - 110, cy - 20, cx + 110, cy + 16, (226, 230, 236), 4)
        for dx, dy in ((-50, -6), (0, -14), (50, -6), (-24, -40), (24, -40)):
            _food(pen, "samosa", cx + dx, cy + dy - 16)
        return
    if kind in ("veg_basket", "sabzi_bag"):  # carried at the side
        bx, by = x + 40, y + 70
        if kind == "veg_basket":
            pen.arc(bx - 70, by - 110, bx + 70, by + 20, 180, 360, 7, (130, 90, 50))
            for dx, dy, col in ((-40, -20, (214, 52, 44)), (0, -26, (240, 130, 40)), (40, -18, (120, 190, 90)),
                                (-18, -38, (110, 60, 140)), (22, -40, (186, 90, 130))):
                pen.circle(bx + dx, by + dy, 20, col, 2.5)
            pen.poly([(bx - 80, by - 20), (bx + 80, by - 20), (bx + 60, by + 70), (bx - 60, by + 70)], (196, 150, 90), 4)
            for k in range(4):
                pen.line([(bx - 70 + k * 46, by - 16), (bx - 50 + k * 40, by + 66)], (160, 116, 66), 3)
        else:
            pen.line([(x, y), (bx - 40, by - 20)], (120, 90, 60), 6)
            pen.line([(x, y), (bx + 40, by - 20)], (120, 90, 60), 6)
            pen.circle(bx + 30, by - 30, 18, (90, 160, 60), 2)                       # leaves sticking out
            pen.line([(bx - 20, by - 20), (bx - 30, by - 60)], (240, 130, 40), 10)    # a carrot
            pen.poly([(bx - 60, by - 20), (bx + 60, by - 20), (bx + 52, by + 90), (bx - 52, by + 90)], (226, 214, 180), 4)
        return
    if kind == "whisky_glass":              # your own glass picture (assets/props/rocks_glass.png) in the hand
        pic = _prop_picture("rocks_glass_hand", max(4, round(130 * pen.s)))
        if pic is not None:
            X, Y = pen.p(x, y + 30)
            pen.img.paste(pic, (round(X - pic.width / 2), round(Y - pic.height)), pic)
            _fingers(pen, x, y - 38, 0, pic.width / pen.s * 0.78, skin)
            return
    if kind == "whisky_glass":              # a cut-crystal rocks glass: amber whisky over ice cubes
        gl, wh, ice = (236, 242, 246), (214, 130, 40), (250, 236, 200)
        y -= 30                                                                                     # held low
        pen.poly([(x - 38, y - 84), (x + 38, y - 84), (x + 32, y + 20), (x - 32, y + 20)], gl, 4)     # the glass
        pen.poly([(x - 35, y - 44), (x + 35, y - 44), (x + 31, y + 16), (x - 31, y + 16)], wh, 0)     # whisky
        pen.poly([(x - 35, y - 44), (x + 35, y - 44), (x + 34, y - 36), (x - 34, y - 36)], (240, 170, 70), 0)
        for cx_, cy_ in ((-14, -48), (12, -56), (2, -28)):                                           # ice cubes
            pen.poly([(x + cx_ - 14, y + cy_ - 12), (x + cx_ + 12, y + cy_ - 16), (x + cx_ + 16, y + cy_ + 10),
                      (x + cx_ - 10, y + cy_ + 14)], ice, 2)
        for k_ in range(3):                                                                         # crystal cuts
            yy = y - 16 + k_ * 12
            pen.line([(x - 30, yy), (x - 6, yy + 10), (x + 18, yy), (x + 30, yy + 8)], (255, 236, 200), 2)
        pen.line([(x - 28, y - 78), (x - 24, y + 10)], (255, 255, 255), 4)                         # glint
        _fingers(pen, x + 2, y + 34, 0, 72, skin)
        return
    if kind == "glass":                     # a glass of water
        pen.poly([(x - 26, y - 70), (x + 26, y - 70), (x + 20, y + 16), (x - 20, y + 16)], (225, 240, 250), 4)
        pen.poly([(x - 23, y - 40), (x + 23, y - 40), (x + 19, y + 12), (x - 19, y + 12)], (130, 190, 240), 0)
        pen.circle(x, y - 6, 24, skin or (200, 140, 95), 4)
        return
    if kind in ("cola_swig", "bottle_swig"):  # a bottle tipped up: the neck at the lips, the bottom up and out
        _swig_bottle(pen, kind, x, y, skin)
        return
    if kind in ("cola_swig_old",):
        body, label = ((52, 30, 24), (214, 36, 40)) if kind == "cola_swig" else ((150, 205, 245), (60, 130, 220))
        nx, ny = x - 46, y + 58                     # the neck, at the mouth (below-left of the hand)
        dx_, dy_ = 0.62, -0.78                      # along the bottle, toward its bottom (up and out)
        px_, py_ = -dy_, dx_                        # across the bottle

        def R(u, v):
            return (nx + dx_ * u + px_ * v, ny + dy_ * u + py_ * v)
        pen.poly([R(0, -12), R(0, 12), R(50, 28), R(50, -28)], body, 4)                # neck and shoulder
        pen.poly([R(50, -28), R(50, 28), R(230, 28), R(230, -28)], body, 4)            # body
        pen.poly([R(110, -27), R(110, 27), R(160, 27), R(160, -27)], label, 0)         # label
        pen.line([R(60, -14), R(220, -14)], _mix(body, 1.6), 4)                        # shine
        for k_ in range(3):                                                             # bubbles
            bx, by = R(200 - 45 * k_, 8 - 6 * k_)
            pen.circle(bx, by, 5, (255, 255, 255), 0)
        pen.circle(x, y + 4, 24, skin or (200, 140, 95), 4)
        return
    if kind == "cola":                      # a big bottle of cola (COLA on the red label, fingers round it)
        pen.d.rounded_rectangle(pen.box(x - 26, y - 130, x + 26, y + 44), radius=14 * pen.s, fill=(52, 30, 24),
                                outline=OUT, width=pen.wd(4))
        pen.d.rectangle(pen.box(x - 25, y - 118, x + 25, y - 30), fill=(214, 36, 40))
        _label_text(pen, "COLA", x, y - 74, 90, 30)            # written up the bottle
        pen.d.rounded_rectangle(pen.box(x - 13, y - 156, x + 13, y - 128), radius=4 * pen.s, fill=(220, 40, 40),
                                outline=OUT, width=pen.wd(3))
        pen.line([(x - 15, y - 120), (x - 15, y - 100)], (130, 90, 80), 4)
        _fingers(pen, x, y + 2, 0, 60, skin)
        return
    if kind == "cola_old":                  # a big bottle of cola
        pen.d.rounded_rectangle(pen.box(x - 26, y - 130, x + 26, y + 44), radius=14 * pen.s, fill=(52, 30, 24),
                                outline=OUT, width=pen.wd(4))
        pen.d.rectangle(pen.box(x - 25, y - 70, x + 25, y - 26), fill=(214, 36, 40))       # red label
        pen.line([(x - 16, y - 48), (x + 16, y - 48)], (255, 255, 255), 5)
        pen.d.rounded_rectangle(pen.box(x - 13, y - 156, x + 13, y - 128), radius=4 * pen.s, fill=(220, 40, 40),
                                outline=OUT, width=pen.wd(3))
        pen.line([(x - 14, y - 112), (x - 14, y + 30)], (110, 70, 60), 4)                     # shine
        pen.circle(x, y + 4, 24, skin or (200, 140, 95), 4)
        return
    if kind == "bottle":                    # a plastic water bottle
        pen.d.rounded_rectangle(pen.box(x - 22, y - 110, x + 22, y + 40), radius=12 * pen.s, fill=(150, 205, 245),
                                outline=OUT, width=pen.wd(4))
        pen.d.rectangle(pen.box(x - 21, y - 60, x + 21, y - 20), fill=(60, 130, 220))      # label
        pen.d.rounded_rectangle(pen.box(x - 12, y - 132, x + 12, y - 108), radius=4 * pen.s, fill=(40, 90, 200),
                                outline=OUT, width=pen.wd(3))
        pen.circle(x, y + 4, 24, skin or (200, 140, 95), 4)
        return
    if kind == "phone_hand":                # a mobile held in one hand: the same big phone as when using it
        _phone_back(pen, x, y - 62, PHONE_W, PHONE_H)
        pen.circle(x, y + 2, 24, skin or (200, 140, 95), 4)
        return
    if kind == "flowers":
        for k, (dx, dy, col) in enumerate(((-30, -110, (230, 70, 90)), (10, -130, (250, 200, 60)),
                                           (40, -100, (230, 110, 170)), (0, -90, (240, 240, 240)))):
            pen.line([(x, y), (x + dx * 0.6, y + dy + 30)], (70, 150, 70), 6)
            pen.circle(x + dx, y + dy, 24, col, 3)
        return
    if kind == "umbrella":                  # an open umbrella over the head
        pen.line([(x, y + 40), (x - 10, y - 380)], (60, 50, 50), 8)
        pen.arc(x - 24, y + 20, x + 24, y + 64, 0, 180, 6, (60, 50, 50))
        pen.pie(x - 250, y - 500, x + 230, y - 260, 180, 360, (40, 90, 170), 5)
        for k in range(5):
            pen.line([(x - 10, y - 390), (x - 250 + k * 120, y - 380)], (30, 70, 140), 3)
        return
    if kind == "suitcase":                  # a rolling suitcase next to the leg, pulled by the handle
        cx, top = x + 90, -330
        pen.line([(x, y), (cx, top)], (70, 70, 80), 8)
        pen.d.rounded_rectangle(pen.box(cx - 80, top, cx + 80, -40), radius=16 * pen.s, fill=(60, 120, 190),
                                outline=OUT, width=pen.wd(5))
        for dx in (-40, 0, 40):
            pen.line([(cx + dx, top + 20), (cx + dx, -60)], (40, 90, 160), 4)
        for dx in (-55, 55):
            pen.circle(cx + dx, -26, 14, (40, 40, 46), 3)
        return
    if kind == "newspaper" and other is not None:
        (x0_, y0_), (x1_, y1_) = other, hand
        pen.poly([(x0_ - 40, y0_ - 190), (x1_ + 40, y1_ - 190), (x1_ + 40, y1_ + 40), (x0_ - 40, y0_ + 40)],
                 (236, 234, 226), 4)
        pen.line([(x0_ + (x1_ - x0_) / 2, y0_ - 190), (x0_ + (x1_ - x0_) / 2, y0_ + 40)], (190, 190, 190), 3)
        for k in range(6):
            yy = y0_ - 160 + k * 32
            pen.line([(x0_ - 10, yy), (x1_ + 10, yy)], (150, 150, 150), 5)
        return
    if kind == "laptop" and other is not None:
        cx_, cy_ = (hand[0] + other[0]) / 2, (hand[1] + other[1]) / 2
        pen.poly([(cx_ - 120, cy_ - 150), (cx_ + 120, cy_ - 150), (cx_ + 120, cy_ - 10), (cx_ - 120, cy_ - 10)],
                 (60, 64, 76), 4)
        pen.poly([(cx_ - 104, cy_ - 136), (cx_ + 104, cy_ - 136), (cx_ + 104, cy_ - 24), (cx_ - 104, cy_ - 24)],
                 (140, 190, 240), 0)
        pen.poly([(cx_ - 140, cy_ - 10), (cx_ + 140, cy_ - 10), (cx_ + 120, cy_ + 16), (cx_ - 120, cy_ + 16)],
                 (180, 184, 196), 4)
        return
    if kind == "jug" and other is not None:
        x, y = (hand[0] + other[0]) / 2, (hand[1] + other[1]) / 2
        _jug(pen, x, y + 30, 0.25)
        return
    if kind == "ladle":                     # a jhara: long handle, round slotted end
        pen.line([(x, y), (x + 70, y + 150)], (150, 150, 160), 9)
        pen.circle(x + 82, y + 170, 30, (170, 170, 180), 4)
        for dx, dy in ((-10, -6), (8, -8), (0, 8)):
            pen.circle(x + 82 + dx, y + 170 + dy, 4, (90, 90, 100), 0)
        return
    if kind in ("jug", "jug_low"):
        if other is not None:
            x, y = (hand[0] + other[0]) / 2, (hand[1] + other[1]) / 2
        _jug(pen, x, y + (30 if kind == "jug" else 50), 0.25 if kind == "jug" else 0.7)
        if kind == "jug_low":               # water slopping out of the spout
            for j, (dx, dy, r) in enumerate(((120, 10, 12), (150, 60, 9), (110, 90, 11), (170, 120, 7))):
                pen.circle(x + dx, y + dy, r, (110, 180, 245), 2, (60, 120, 200))
        return
    if kind == "thali":                     # a steel plate held flat
        pen.ellipse(x - 20, y - 30, x + 210, y + 14, (200, 206, 216), 4)
        pen.ellipse(x + 20, y - 20, x + 170, y + 4, (224, 230, 238), 2)
        return
    if kind == "parcel":
        if other is not None:
            x, y = (hand[0] + other[0]) / 2, (hand[1] + other[1]) / 2
        _parcel(pen, x, y - 20)
        return
    if kind == "chappal":
        _chappal(pen, x, y - 40, 0.3)
        return
    if kind == "phone":                     # looking at it: held in front, about two-thirds of a head tall
        if other is not None:
            x, y = (hand[0] + other[0]) / 2, (hand[1] + other[1]) / 2
        _phone_back(pen, x, y + 6, PHONE_W, PHONE_H, skin)  # top of the phone just under the chin
    elif kind == "phone_ear":               # a call: the same phone pressed to the ear, the hand holds it there
        _phone_back(pen, x + 14, y - 16, PHONE_W, PHONE_H)
    elif kind == "cup":
        pen.poly([(x - 26, y - 34), (x + 26, y - 34), (x + 20, y + 22), (x - 20, y + 22)], (245, 245, 240), 4)
        pen.line([(x - 22, y - 26), (x + 22, y - 26)], (170, 110, 60), 6)
    elif kind == "book":
        pen.poly([(x - 120, y - 70), (x + 6, y - 60), (x + 6, y + 30), (x - 120, y + 20)], (200, 60, 60), 4)
    elif kind == "snack":
        pen.circle(x, y - 18, 22, (230, 180, 80), 4)


# ===================================================================== animals
def draw_animal(im, ox, oy, s, sp, pose, emotion, mouth, blink, t, speaking):
    cat = sp["kind"] == "cat"
    pen = Pen(im, ox, oy + pose["dy"] * s, s)
    col, dark, light = sp["color"], _mix(sp["color"], 0.72), sp.get("light", _mix(sp["color"], 1.25))
    walk = pose["walk"]
    happy = emotion in ("happy", "excited", "laughing", "in_love", "proud", "relieved")
    sad = emotion in ("sad", "crying", "scared", "worried")
    k = 0.8 if cat else 1.0
    by0, by1 = -265 * k, -140 * k
    # tail
    wag = math.sin(t * (14 if happy else 5)) * (0.5 if happy else 0.18)
    base = (-140 * k, -222 * k)
    up = -1 if cat or happy else (0.35 if sad else -0.4)
    pts = [base]
    for i in range(1, 6):
        u = i / 5
        a = math.pi + wag * u * 2 + up * 1.1 * u
        pts.append((base[0] + math.cos(a) * 120 * k * u, base[1] + math.sin(a) * 120 * k * u - (60 * u * u if cat else 0)))
    pen.limb(pts, 18 * k if not cat else 15, col)
    # legs (far legs first, darker)
    legs = [(-95, 0.0, True), (105, 0.5, True), (-120, 0.5, False), (82, 0.0, False)]
    for lx, ph, far in legs:
        sw = 22 * math.sin((walk * 8 + ph * math.pi * 2)) if walk else 0
        lx *= k
        top, foot = (lx, by1 + 20), (lx + sw, -24)
        pen.limb([top, foot], 22 * k, dark if far else col)
        pen.ellipse(lx + sw - 18, -34, lx + sw + 20, -8, (40, 34, 34), 3)
        if far:
            pass
    pen.ellipse(-152 * k, by0, 152 * k, by1, col)
    pen.ellipse(-60 * k, by0 + 70 * k, 90 * k, by1 - 6, light, 0)
    # head
    hb = 6 * math.sin(t * 9) if speaking else 2 * math.sin(t * 2)
    hx, hy, r = 168 * k, -292 * k + hb + (14 if sad else 0), 62 * k
    if cat:
        for ex in (-30, 25):
            pen.poly([(hx + ex - 26, hy - r * 0.6), (hx + ex + 26, hy - r * 0.6), (hx + ex + 4, hy - r * 1.55)], col)
            pen.poly([(hx + ex - 12, hy - r * 0.75), (hx + ex + 12, hy - r * 0.75), (hx + ex + 3, hy - r * 1.3)], (240, 160, 170), 0)
    pen.circle(hx, hy, r, col)
    if not cat:
        pen.ellipse(hx - 62, hy - 48, hx - 18, hy + 42, dark)
    # snout and mouth
    sx0, sy0 = hx + 18, hy - 6
    pen.ellipse(sx0, sy0 - 22, sx0 + 70 * k, sy0 + 26, light)
    if mouth > 0.08 or emotion == "laughing":
        m = max(mouth, 0.4 if emotion == "laughing" else 0)
        pen.ellipse(sx0 + 12, sy0 + 12, sx0 + 64 * k, sy0 + 24 + 34 * m, (150, 30, 40), 4)
        pen.ellipse(sx0 + 22, sy0 + 20 + 14 * m, sx0 + 52 * k, sy0 + 22 + 30 * m, (235, 110, 120), 0)
    else:
        pen.arc(sx0 + 20, sy0 + 2, sx0 + 58 * k, sy0 + 26, 20 if happy else 200, 160 if happy else 340, 4.5)
    pen.ellipse(sx0 + 54 * k, sy0 - 16, sx0 + 78 * k, sy0 + 4, (36, 30, 30), 0)
    if cat:
        for dy in (-4, 8):
            pen.line([(sx0 + 50, sy0 + dy), (sx0 + 110, sy0 + dy * 2.2)], OUT, 2.5)
    # eye and brow
    ex, ey = hx + 6, hy - 22
    cfg = _face_cfg(emotion)
    if blink > 0.5 or cfg["eyes"] in ("closed", "happy"):
        pen.arc(ex - 12, ey - 12 if cfg["eyes"] == "closed" else ey - 4, ex + 12,
                ey + 6 if cfg["eyes"] == "closed" else ey + 16, 25 if cfg["eyes"] == "closed" else 200,
                155 if cfg["eyes"] == "closed" else 340, 5)
    else:
        rr = 11 if cfg["eyes"] == "wide" else 8
        if cfg["eyes"] == "wide":
            pen.circle(ex, ey, 14, (255, 255, 255), 3)
        pen.ellipse(ex - rr * 0.8, ey - rr, ex + rr * 0.8, ey + rr, (28, 24, 24), 0)
    b = cfg["brow"]
    if isinstance(b, (int, float)) and b and not sp.get("shades"):
        pen.line([(ex - 16, ey - 20 - 8 * b), (ex + 16, ey - 20 + 8 * b)], OUT, 6)
    if sp.get("chain"):                                     # a gold chain with a big medallion
        for i in range(11):
            a = math.pi * (0.15 + 0.7 * i / 10)
            cx_, cy_ = hx - 6 + 62 * math.cos(a), hy + 18 + 50 * math.sin(a)
            pen.circle(cx_, cy_, 9, (246, 196, 50), 2.5)
        pen.circle(hx - 6, hy + 82, 22, (246, 196, 50), 4)
        pen.circle(hx - 6, hy + 82, 11, (210, 150, 30), 0)
    if sp.get("shades"):                                    # black sunglasses
        pen.d.rounded_rectangle(pen.box(ex - 26, ey - 15, ex + 30, ey + 14), radius=10 * pen.s, fill=(20, 20, 26),
                                outline=OUT, width=pen.wd(3))
        pen.line([(ex - 12, ey - 7), (ex + 6, ey - 7)], (120, 130, 150), 4)
        pen.line([(ex - 26, ey - 6), (hx - r * 0.85, ey - 12)], (20, 20, 26), 6)
    if sp.get("cap"):                                       # a cap worn backwards
        c = sp["cap"]
        pen.pie(hx - r * 0.95, hy - r * 1.3, hx + r * 0.95, hy + r * 0.05, 180, 360, c)
        pen.ellipse(hx - r * 1.65, hy - r * 0.68, hx - r * 0.55, hy - r * 0.38, _mix(c, 0.75))
        pen.circle(hx, hy - r * 1.28, 8, _mix(c, 0.75), 3)
    _effects(pen, tuple(f for f in cfg["fx"] if f in ("tears", "sweat", "vein")), ex - 40, ey + 5, r, t, sides=(1,))


def draw_dog_front(im, ox, oy, s, sp, pose, emotion, mouth, blink, t, speaking):
    """The dog sitting and looking at the camera: big head with floppy ears, snout, chest, front paws, a wagging
    tail; with its sunglasses, backwards cap and gold chain when the look has them."""
    pen = Pen(im, ox, oy + pose.get("dy", 0.0) * s, s)
    col, dark, light = sp["color"], _mix(sp["color"], 0.72), sp.get("light", _mix(sp["color"], 1.25))
    happy = emotion in ("happy", "excited", "laughing", "in_love", "proud", "relieved")
    sad = emotion in ("sad", "crying", "scared", "worried")
    wag = math.sin(t * (14 if happy else 5)) * (0.6 if happy else 0.2)
    pts = [(60, -60)]                                       # tail, sweeping on the ground behind
    for i in range(1, 6):
        u = i / 5
        a = -0.4 - wag * u
        pts.append((60 + math.cos(a) * 150 * u, -60 + math.sin(a) * 110 * u))
    pen.limb(pts, 20, col)
    pen.ellipse(-150, -180, 150, 0, dark)                   # haunches
    pen.ellipse(-110, -330, 110, -40, col)                  # chest and body, sitting up
    pen.ellipse(-60, -300, 60, -90, light, 0)
    for lx in (-58, 58):                                    # front legs and paws
        pen.limb([(lx, -200), (lx * 0.9, -26)], 40, col)
        pen.ellipse(lx * 0.9 - 30, -40, lx * 0.9 + 30, -4, light)
    hb = 6 * math.sin(t * 9) if speaking else 2 * math.sin(t * 2)
    hx, hy, r = 0, -420 + hb + (12 if sad else 0), 105
    for side in (-1, 1):                                    # floppy ears
        swing = 6 * math.sin(t * 3 + side)
        pen.ellipse(hx + side * r * 0.72 - 36 + swing, hy - r * 0.6, hx + side * r * 0.72 + 36 + swing, hy + r * 0.85, dark)
    pen.circle(hx, hy, r, col)
    if sp.get("chain"):                                     # gold chain round the neck
        for i in range(13):
            a = math.pi * (0.12 + 0.76 * i / 12)
            pen.circle(hx + 78 * math.cos(a), hy + r * 0.62 + 34 * math.sin(a), 9, (246, 196, 50), 2.5)
        pen.circle(hx, hy + r * 1.08, 24, (246, 196, 50), 4)
        pen.circle(hx, hy + r * 1.08, 12, (210, 150, 30), 0)
    pen.ellipse(hx - 52, hy + 4, hx + 52, hy + 80, light)  # snout
    cfg = _face_cfg(emotion)
    m = max(mouth, 0.4 if emotion == "laughing" else 0.0)
    if m > 0.08:
        pen.ellipse(hx - 30, hy + 44, hx + 30, hy + 60 + 44 * m, (150, 30, 40), 4)
        pen.ellipse(hx - 16, hy + 52 + 18 * m, hx + 16, hy + 58 + 40 * m, (235, 110, 120), 0)
    else:
        pen.arc(hx - 30, hy + 30, hx, hy + 62, 20 if happy else 200, 160 if happy else 340, 4.5)
        pen.arc(hx, hy + 30, hx + 30, hy + 62, 20 if happy else 200, 160 if happy else 340, 4.5)
    pen.ellipse(hx - 22, hy + 12, hx + 22, hy + 38, (36, 30, 30), 0)                    # nose
    ey = hy - 26
    if sp.get("shades"):
        for side in (-1, 1):
            pen.d.rounded_rectangle(pen.box(hx + side * 40 - 32, ey - 20, hx + side * 40 + 32, ey + 18), radius=12 * pen.s,
                                    fill=(20, 20, 26), outline=OUT, width=pen.wd(3))
            pen.line([(hx + side * 40 - 16, ey - 10), (hx + side * 40 + 4, ey - 10)], (120, 130, 150), 4)
        pen.line([(hx - 10, ey - 6), (hx + 10, ey - 6)], (20, 20, 26), 7)
    else:
        for side in (-1, 1):
            _eye(pen, hx + side * 36, ey, cfg["eyes"], blink, 0.0)
        b = cfg["brow"]
        if isinstance(b, (int, float)) and b:
            for side in (-1, 1):
                pen.line([(hx + side * 52, ey - 30 - 6 * b), (hx + side * 20, ey - 30 + 6 * b)], OUT, 6)
    if sp.get("cap"):                                       # cap worn backwards: the brim shows above, at the back
        c = sp["cap"]
        pen.ellipse(hx - r * 0.75, hy - r * 1.32, hx + r * 0.75, hy - r * 1.02, _mix(c, 0.75))
        pen.pie(hx - r * 0.86, hy - r * 1.22, hx + r * 0.86, hy - r * 0.2, 180, 360, c)
        pen.circle(hx, hy - r * 1.2, 8, _mix(c, 0.75), 3)
    _effects(pen, tuple(f for f in cfg["fx"] if f in ("tears", "sweat", "vein")), hx, hy, r, t)


DOG_FRONT_BOX = (-280, -600, 300, 30)


# ===================================================================== sprites
HUMAN_BOX = (-560, -1300, 660, 40)        # wide enough for a cycle beside them and an umbrella above
BRAIN_BOX = (-330, -1130, 330, 40)


def draw_sutta(im, ox, oy, s, sp, view, pose, emotion, mouth, blink, t, speaking):
    """A talking cigarette standing on its filter: white paper, a cork-orange filter, a glowing tip with a curl of
    smoke, thin stick arms and a face with long lashes and red lips."""
    sway = 0.0
    if emotion == "laughing":
        sway = 10 * math.sin(t * 11)
    elif emotion == "angry":
        sway = 4 * math.sin(t * 40)
    elif speaking:
        sway = 6 * math.sin(t * 5)
    pen = Pen(im, ox + sway * s * 0.4, oy, s)
    hw, top, bot = 78, -1000 - (8 * math.sin(t * 2.0)), -6
    fil = bot - 300                                       # where the filter meets the paper
    # thin stick arms from the sides (body language per emotion)
    for side, key in ((-1, "L"), (1, "R")):
        spec = pose.get(key, ("fk", 20, -10))
        sx, sy = side * hw, -560
        a, e = (spec[1], spec[2]) if spec[0] == "fk" else ((40, 70) if speaking else (22, -10))
        wave = 22 if speaking else 4
        if emotion == "laughing":
            a, e, wave = 25, 125 + 10 * math.sin(t * 20), 6
        elif emotion == "angry":
            a, e, wave = 95, 100, 12
        elif emotion in ("shocked", "surprised", "scared"):
            a, e, wave = 150, 20, 8
        elif emotion in ("sad", "crying"):
            a, e, wave = 8, 12, 3
        elif emotion in ("proud", "bored"):
            a, e, wave = 35, 140, 0
        elif emotion in ("embarrassed", "in_love"):
            a, e, wave = 55, 135, 3
        a += wave * math.sin(t * (14 if emotion == "angry" else 6) + side)
        elbow, hand = _fk(sx, sy, min(160, a), e, 150, 130, side)
        pen.line([(sx, sy), elbow, hand], OUT, 9)
        for f in (-1, 0, 1):                               # three little stick fingers
            ang = math.atan2(hand[1] - elbow[1], hand[0] - elbow[0]) + f * 0.5
            pen.line([hand, (hand[0] + 34 * math.cos(ang), hand[1] + 34 * math.sin(ang))], OUT, 6)
    # the filter (cork orange, speckled, a gold band) and the white paper
    pen.poly([(-hw, fil), (hw, fil), (hw, bot), (-hw, bot)], (236, 150, 46), 6)
    for i, (dx, dy) in enumerate(((-40, 60), (20, 110), (-10, 200), (45, 240), (-50, 160), (30, 40), (-25, 270))):
        pen.circle(dx, fil + dy, 7, (196, 112, 30), 0)
    pen.poly([(-hw, fil - 18), (hw, fil - 18), (hw, fil + 6), (-hw, fil + 6)], (226, 190, 90), 4)
    pen.poly([(-hw, top + 40), (hw, top + 40), (hw, fil - 18), (-hw, fil - 18)], (250, 250, 248), 6)
    pen.poly([(hw - 34, top + 44), (hw - 6, top + 44), (hw - 6, fil - 22), (hw - 34, fil - 22)], (222, 224, 228), 0)  # shade
    # the burning tip: grey ash, an orange glow, and a curl of smoke
    pen.poly([(-hw, top), (hw, top), (hw, top + 40), (-hw, top + 40)], (120, 118, 116), 5)
    gl = 0.6 + 0.4 * abs(math.sin(t * 3))
    pen.ellipse(-hw + 10, top - 14, hw - 10, top + 16, (255, int(120 + 60 * gl), 40), 4)
    for i in range(3):
        ph = (t * 0.6 + i / 3) % 1.0
        sy = top - 40 - ph * 300
        sx = 30 * math.sin(ph * 7 + i * 2)
        v = int(215 + 30 * ph)
        pen.circle(sx, sy, 22 + 40 * ph, (v, v, v + 4 if v < 251 else 255), 0)
    if view == "back":
        return
    cfg = _face_cfg(emotion)
    fy0 = top + 260
    look = pose.get("eyes_dir", 0.0) or 0.3 * math.sin(t * 0.7)
    if blink < 0.5 and cfg["eyes"] not in ("closed", "happy", "sleepy"):
        for ex in (-36, 36):
            pen.ellipse(ex - 30, fy0 - 36, ex + 30, fy0 + 34, (255, 255, 255))
    _eye(pen, -36, fy0, cfg["eyes"], blink, look)
    _eye(pen, 36, fy0, cfg["eyes"], blink, look)
    if blink < 0.5 and cfg["eyes"] not in ("closed", "happy", "sleepy"):
        for side in (-1, 1):                               # long lashes
            for j in range(3):
                x0 = side * (36 + 18 + j * 6)
                pen.line([(x0, fy0 - 26 + j * 8), (x0 + side * 22, fy0 - 40 + j * 10)], OUT, 4)
    _brows(pen, 0, fy0 - 48, cfg["brow"])
    my = fy0 + 120
    lip = (226, 48, 70)
    if emotion == "laughing" or mouth > 0.08 or cfg["mouth"] in ("o", "laugh"):
        op = max(mouth, 0.5 + 0.3 * abs(math.sin(t * 11)) if emotion == "laughing" else 0.35 if cfg["mouth"] == "o" else 0)
        h = 14 + 60 * op
        pen.ellipse(-46, my - h / 2, 46, my + h / 2, lip, 5)
        pen.ellipse(-32, my - h / 2 + 9, 32, my + h / 2 - 9, (110, 20, 34), 0)
        if op > 0.3:
            pen.poly([(-28, my - h / 2 + 9), (28, my - h / 2 + 9), (24, my - h / 2 + 20), (-24, my - h / 2 + 20)],
                     (255, 255, 255), 0)
    else:                                                  # closed red lips: smile, frown or flat
        curve = {"smile": 14, "smile_s": 8, "frown": -14, "cry": -18}.get(cfg["mouth"], 0)
        up = [(-48, my - curve * 0.6), (-22, my - 16), (0, my - 8), (22, my - 16), (48, my - curve * 0.6)]
        lo = [(48, my - curve * 0.6), (20, my + 16 - curve * 0.3), (-20, my + 16 - curve * 0.3)]
        pen.poly(up + lo, lip, 5)
        pen.line([(-44, my - curve * 0.6), (0, my - curve * 0.2 + 2), (44, my - curve * 0.6)], (150, 20, 40), 4)
    if cfg["fx"]:
        _effects(pen, cfg["fx"], 0, fy0 - 20, 120, t)


def draw_brain(im, ox, oy, s, sp, view, pose, emotion, mouth, blink, t, speaking):
    """'My brain': a floating pink cartoon brain with a face, little devil horns, tiny arms and a soft glow."""
    if sp.get("shape") == "sutta":
        return draw_sutta(im, ox, oy, s, sp, view, pose, emotion, mouth, blink, t, speaking)
    bob = 18 * math.sin(t * 2.4) + (6 * math.sin(t * 9) if speaking else 0)
    if sp.get("shape") in ("apple", "pear", "mango"):  # fruits stand on the shelf (feet on the ground), little hops
        oy += 470 * s
        bob = -abs(10 * math.sin(t * (6 if speaking else 2.4)))
    if emotion == "laughing":                         # bouncing with laughter
        bob += 14 * abs(math.sin(t * 11))
    elif emotion == "angry":                          # trembling with rage
        bob += 4 * math.sin(t * 40)
    pen = Pen(im, ox, oy + bob * s, s)
    col, dark = sp.get("color", (244, 150, 172)), _mix(sp.get("color", (244, 150, 172)), 0.8)
    cx, cy, rx, ry = 0, -830, 205, 160               # floats at head height
    # soft glow and a faint shadow far below (it floats)
    glow = Image.new("L", im.size, 0)
    gd = ImageDraw.Draw(glow)
    gr = 290 * s
    gx, gy = ox + cx * s, oy + (cy + bob) * s
    gd.ellipse([gx - gr, gy - gr * 0.85, gx + gr, gy + gr * 0.85], fill=70)
    glow = glow.filter(ImageFilter.GaussianBlur(40 * s))
    tint = Image.new("RGBA", im.size, sp.get("glow", (255, 110, 140)) + (255,))
    tint.putalpha(glow)
    im.alpha_composite(tint)
    heart = sp.get("shape") in ("heart", "apple", "pear", "mango")
    if heart:                                         # a talking heart: beats (lub-dub), faster while it talks
        bpm = 2.2 if speaking else 1.3
        ph = (t * bpm) % 1.0
        beat = max(0.0, math.sin(ph * math.pi / 0.18)) if ph < 0.18 else \
            0.6 * max(0.0, math.sin((ph - 0.24) * math.pi / 0.16)) if 0.24 <= ph < 0.4 else 0.0
        k = 1.0 + 0.09 * beat
        for side in (-1, 1):                          # little legs dangling below
            hip = (side * 46, cy + 120)
            knee = (side * 58, cy + 230 + 10 * math.sin(t * 3 + side))
            foot = (side * 64, cy + 330)
            pen.limb([hip, knee, foot], 15, OUT, 0)
            pen.ellipse(foot[0] - 30 + side * 10, foot[1] - 14, foot[0] + 30 + side * 10, foot[1] + 16, (40, 36, 40))
        for side, key in ((-1, "L"), (1, "R")):       # little arms: body language for each emotion
            spec = pose.get(key, ("fk", 20, -10))
            sx, sy = side * 190 * k, cy - 10
            if spec[0] in ("ik", "ikd"):
                spec = ("fk", 40, 70) if speaking else ("fk", 25, -10)
            a, e = spec[1], spec[2]
            wave = 25 if speaking else 0
            if emotion == "laughing":                 # holding its belly, shaking with laughter
                a, e, wave = 20, 120 + 10 * math.sin(t * 20), 6
            elif emotion == "angry":                  # fists up, shaking
                a, e, wave = 95, 95, 12
            elif emotion in ("shocked", "surprised", "scared"):   # arms flung up
                a, e, wave = 150, 20, 8
            elif emotion in ("sad", "crying"):        # drooping
                a, e, wave = 5, 10, 3
            elif emotion == "proud":                  # hands on its hips
                a, e, wave = 30, 140, 0
            a += wave * math.sin(t * (14 if emotion == "angry" else 7) + side)
            elbow, hand = _fk(sx, sy, min(160, a), e, 80, 70, side)
            pen.limb([(sx, sy), elbow, hand], 15, OUT, 0)
            pen.circle(hand[0], hand[1], 17, (250, 250, 250), 4)
        shape = sp.get("shape")
        pts = []
        for i in range(72):
            a = 2 * math.pi * i / 72
            if shape == "heart":                      # the classic heart curve
                x = 16 * math.sin(a) ** 3
                y = 13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)
                pts.append((cx + x * 13.5 * k, cy - 30 - y * 13.5 * k))
            elif shape == "apple":                    # round, a dip at the top and a flatter bottom
                r = 205 * (1 - 0.12 * math.cos(a) ** 8 * (1 if math.cos(a) > 0 else 0.4))
                pts.append((cx + r * math.sin(a) * 1.05 * k, cy - 20 - r * math.cos(a) * 0.95 * k))
            elif shape == "pear":                     # narrow top, wide bottom
                w = 120 + 90 * (1 - math.cos(a)) / 2
                pts.append((cx + w * math.sin(a) * k, cy - 10 - 230 * math.cos(a) * k))
            else:                                     # mango: a tilted oval with a bulge
                pts.append((cx + (190 + 25 * math.sin(2 * a)) * math.sin(a) * k,
                            cy - 20 - 220 * math.cos(a) * k))
        pen.poly(pts, col, 6)
        if shape == "mango":                          # the green shoulder of a ripening mango
            pen.pie(cx - 190 * k, cy - 240 * k, cx + 190 * k, cy + 200 * k, 200, 300, (130, 180, 60), 0)
        pen.arc(cx - 170 * k, cy - 190 * k, cx - 40 * k, cy - 20 * k, 200, 260, 14, _mix(col, 1.35))   # shine
        if shape in ("apple", "pear", "mango"):       # stem and a leaf
            top = cy - (220 if shape == "apple" else 245) * k
            pen.line([(cx, top + 20), (cx + 12, top - 50)], (110, 70, 40), 12)
            pen.poly([(cx + 14, top - 30), (cx + 90, top - 70), (cx + 40, top - 10)], (90, 170, 70), 4)
        if shape == "pear":
            for dx, dy in ((-90, 60), (60, 110), (-20, 150), (100, 20)):
                pen.circle(cx + dx, cy + dy, 6, _mix(col, 0.8), 0)                              # speckles
        if sp.get("broken"):                          # a broken heart: a jagged crack down the middle, and a plaster
            crack = [(cx - 4, cy - 160 * k), (cx + 30, cy - 105 * k), (cx - 22, cy - 50 * k), (cx + 26, cy + 10 * k),
                     (cx - 14, cy + 70 * k), (cx + 4, cy + 120 * k)]
            pen.line(crack, (70, 10, 20), 12)
            pen.line(crack, (250, 236, 236), 3)
            bx, by = cx + 95 * k, cy - 115 * k
            band = [(bx - 62, by - 6), (bx + 40, by - 42), (bx + 52, by - 12), (bx - 50, by + 24)]
            pen.poly(band, (244, 206, 160), 3)
            for dx in (-10, 8):
                pen.circle(bx + dx, by - 9 + dx * 0.3, 4, (200, 150, 110), 0)
        pen.circle(cx - 120 * k, cy - 120 * k, 12, (255, 220, 225), 0)
        if view == "back":
            return
        cfg = _face_cfg(emotion)
        fy0 = cy - 40
        look = pose.get("eyes_dir", 0.0) or 0.3 * math.sin(t * 0.7)
        if blink < 0.5 and cfg["eyes"] not in ("closed", "happy", "sleepy"):
            for ex in (cx - 56, cx + 56):                 # big white eyes, readable on the red
                pen.ellipse(ex - 36, fy0 - 42, ex + 36, fy0 + 40, (255, 255, 255))
        _eye(pen, cx - 56, fy0, cfg["eyes"], blink, look)
        _eye(pen, cx + 56, fy0, cfg["eyes"], blink, look)
        _brows(pen, cx, fy0 - 44, cfg["brow"])
        if emotion == "laughing":                     # a wide open laugh, with tears of joy
            op = 0.75 + 0.25 * abs(math.sin(t * 11))
            pen.pie(cx - 62, fy0 + 30, cx + 62, fy0 + 30 + 110 * op, 0, 180, (110, 20, 34), 5)
            pen.pie(cx - 30, fy0 + 52 + 40 * op, cx + 30, fy0 + 30 + 110 * op, 180, 360, (236, 110, 120), 0)
            pen.line([(cx - 50, fy0 + 36), (cx + 50, fy0 + 36)], (255, 255, 255), 10)        # teeth
            for side in (-1, 1):
                ty = fy0 + 10 + (t * 60 % 50)
                pen.ellipse(cx + side * 96 - 9, ty - 12, cx + side * 96 + 9, ty + 12, (120, 190, 250), 2)
        else:
            _mouth(pen, cx + 2, fy0 + 78, cfg["mouth"], mouth, t)
        _effects(pen, cfg["fx"], cx, fy0 - 30, 180, t)
        return
    # horns (devil)
    if sp.get("horns", True):
        for side in (-1, 1):
            pen.poly([(side * 70, cy - ry * 0.82), (side * 140, cy - ry * 0.62), (side * 150, cy - ry * 1.45)],
                     (214, 40, 40), 4.5)
    # tiny arms
    for side, key in ((-1, "L"), (1, "R")):
        spec = pose.get(key, ("fk", 20, -10))
        sx, sy = side * (rx - 10), cy + 40
        if spec[0] in ("ik", "ikd"):
            spec = ("fk", 35, 60) if speaking else ("fk", 20, -10)
        a, e = spec[1], spec[2]
        elbow, hand = _fk(sx, sy, min(150, a), e, 70, 62, side)
        pen.limb([(sx, sy), elbow, hand], 16, col, 4)
        pen.circle(hand[0], hand[1], 15, col, 4)
    # brain body: two hemispheres made of lobes
    lobes = [(-120, -40, 95), (-60, -95, 100), (40, -100, 100), (120, -45, 95), (-150, 40, 80), (150, 40, 80),
             (-70, 70, 95), (70, 70, 95), (0, 10, 120)]
    for lx, ly, r in lobes:
        pen.ellipse(cx + lx - r, cy + ly - r * 0.85, cx + lx + r, cy + ly + r * 0.85, col)
    for lx, ly, r in lobes:                                   # cover inner outlines, keep the outer edge
        r2 = r - 8
        pen.ellipse(cx + lx - r2, cy + ly - r2 * 0.85, cx + lx + r2, cy + ly + r2 * 0.85, col, 0)
    pen.line([(cx, cy - ry * 0.95), (cx + 6, cy - 60)], dark, 6)                             # middle groove
    for fx_, fy, a0, a1 in ((-130, -70, 200, 320), (-90, 20, 160, 300), (120, -60, 220, 340), (95, 30, 240, 20),
                            (-40, -120, 180, 300), (60, -125, 220, 340)):
        pen.arc(cx + fx_ - 45, cy + fy - 30, cx + fx_ + 45, cy + fy + 30, a0, a1, 5, dark)  # folds
    if view == "back":
        return
    # face
    cfg = _face_cfg(emotion)
    fy0 = cy + 30
    _eye(pen, cx - 52, fy0, cfg["eyes"], blink, pose.get("eyes_dir", 0.0) or 0.3 * math.sin(t * 0.7))
    _eye(pen, cx + 52, fy0, cfg["eyes"], blink, pose.get("eyes_dir", 0.0) or 0.3 * math.sin(t * 0.7))
    brow = cfg["brow"] if cfg["brow"] != 0 else (0.9 if sp.get("horns", True) else 0)        # sly look
    _brows(pen, cx, fy0 - 40, brow)
    mk = cfg["mouth"] if (cfg["mouth"] != "smile_s" or not sp.get("horns", True)) else "smirk"
    if mk == "smirk" and mouth <= 0.08:
        pen.arc(cx - 40, fy0 + 40, cx + 50, fy0 + 90, 10, 150, 6)
        pen.line([(cx + 40, fy0 + 66), (cx + 56, fy0 + 52)], OUT, 6)
    else:
        _mouth(pen, cx + 4, fy0 + 70, mk if mk != "smirk" else "smile", mouth, t)
    _effects(pen, cfg["fx"], cx, fy0 - 20, ry, t)
ANIMAL_BOX = (-270, -470, 330, 30)


class SpriteCache:
    def __init__(self, n=220):
        self.n, self.d = n, OrderedDict()

    def get(self, key, make):
        if key in self.d:
            self.d.move_to_end(key)
            return self.d[key]
        v = make()
        self.d[key] = v
        if len(self.d) > self.n:
            self.d.popitem(last=False)
        return v


@lru_cache(maxsize=4)
def _vignette(size):
    """Darker towards the corners (for dim lighting)."""
    w, h = size
    m = Image.new("L", (64, 114), 0)
    d = ImageDraw.Draw(m)
    for i in range(30):
        v = int(255 * (0.35 + 0.65 * i / 29))
        d.ellipse([-30 + i * 1.6, -40 + i * 2.8, 94 - i * 1.6, 154 - i * 2.8], fill=v)
    return m.filter(ImageFilter.GaussianBlur(6)).resize((w, h), Image.BILINEAR).convert("RGB")


@lru_cache(maxsize=16)
def _shade_grad(w, h):
    g = Image.linear_gradient("L").rotate(90, expand=True).resize((w, h))   # 255 at left -> 0 at right
    return g.point(lambda v: int((255 - v) * 0.16))


def _rim(im: Image.Image, k: float) -> Image.Image:
    """A warm rim of sunlight along the top-right edges (the sun is up and to the right)."""
    a = im.getchannel("A")
    d = max(2, round(k))
    lit = ImageChops.subtract(a, ImageChops.offset(a, -d, d)).filter(ImageFilter.GaussianBlur(max(1, d * 0.6)))
    lit = lit.point(lambda v: int(v * 0.55))
    glow = Image.new("RGBA", im.size, (255, 226, 168, 0))
    glow.putalpha(ImageChops.multiply(lit, a))
    return Image.alpha_composite(im, glow)


def render_sprite(sp, view, face_dir, scale_px, pose, emotion, mouth, blink, t, speaking, below_px=None, rim=False):
    """RGBA picture of one character and the pixel position of its feet inside it.
    below_px: pixels from the feet down to the frame bottom (negative when the feet are below the frame);
    the part of the character outside the frame is not drawn."""
    ss = 2
    s = scale_px * ss * sp.get("height", 1.0)
    animal = sp["kind"] in ("dog", "cat")
    dog_front = sp["kind"] == "dog" and view == "front"
    x0, y0, x1, y1 = DOG_FRONT_BOX if dog_front else ANIMAL_BOX if animal else BRAIN_BOX if sp["kind"] == "brain" else \
        stick.STICK_BOX if sp["kind"] == "stick" else HUMAN_BOX
    turned = any(pose.get(q) for q in ("rot", "tx", "ty", "sq"))
    if turned:                              # falling over / rolling: room all round
        x0, y0, x1, y1 = stick.TURN_BOX
    elif pose.get("fx"):                    # effects above the head and beside the body
        x0, y0, x1, y1 = min(x0, -720), min(y0, -1480), max(x1, 760), y1
    if below_px is not None:
        y1 = min(y1, below_px * ss / s + 8)
    W, H = max(4, int((x1 - x0) * s) // 2 * 2), max(4, int((y1 - y0) * s) // 2 * 2)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ox, oy = -x0 * s, -y0 * s
    if sp["kind"] == "brain":
        draw_brain(im, ox, oy, s, sp, view, pose, emotion, mouth, blink, t, speaking)
    elif dog_front:
        draw_dog_front(im, ox, oy, s, sp, pose, emotion, mouth, blink, t, speaking)
    elif animal:
        draw_animal(im, ox, oy, s, sp, pose, emotion, mouth, blink, t, speaking)
    elif sp["kind"] == "human" and view == "side":          # seen from the side: body and head in profile
        draw_human_side(im, ox, oy, s, sp, pose, emotion, mouth, blink, t)
    elif sp["kind"] == "stick":
        stick.draw_stick(im, ox, oy, s, sp, view, pose, emotion, mouth, blink, t)
    else:
        draw_human(im, ox, oy, s, sp, view, pose, emotion, mouth, blink, t)
    if pose.get("sq"):                      # squashed (hit on the head, splat on a wall): around the feet
        kx, ky = pose["sq"]
        small = im.resize((max(1, round(W * kx)), max(1, round(H * ky))), Image.BICUBIC)
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        im.alpha_composite(small, (max(0, round(ox - ox * kx)), max(0, round(oy - oy * ky))))
    if pose.get("rot") or pose.get("tx") or pose.get("ty"):
        im = im.rotate(pose.get("rot", 0.0), resample=Image.BICUBIC, center=(ox, oy + pose.get("piv", -450) * s),
                       translate=(pose.get("tx", 0.0) * s, pose.get("ty", 0.0) * s))
    im = im.reduce(ss)                      # fast 2x box filter = smooth edges
    W, H = im.size
    ox, oy = ox / ss, oy / ss
    a = im.getchannel("A")
    shade = ImageChops.multiply(_shade_grad(W, H), a)
    dark = Image.new("RGBA", (W, H), (20, 10, 30, 0))
    dark.putalpha(shade)
    im = Image.alpha_composite(im, dark)
    if rim and sp["kind"] in ("human", "dog", "cat"):
        im = _rim(im, scale_px * 6)
    if face_dir < 0:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
        ox = W - ox
    return _trim(im, ox, oy)


def _trim(im, ox, oy):
    """Cut away the empty border of a sprite (pasting transparent pixels costs time); keeps the feet anchor."""
    bb = im.getbbox()
    if not bb or bb == (0, 0, im.width, im.height):
        return im, (ox, oy)
    return im.crop(bb), (ox - bb[0], oy - bb[1])


@lru_cache(maxsize=32)
def _shadow(wpx, hpx):
    pad = max(2, hpx)
    im = Image.new("L", (wpx + 2 * pad, hpx + 2 * pad), 0)
    ImageDraw.Draw(im).ellipse([pad, pad, pad + wpx, pad + hpx], fill=85)
    im = im.filter(ImageFilter.GaussianBlur(max(1, hpx * 0.35)))
    sh = Image.new("RGBA", im.size, (20, 18, 30, 0))
    sh.putalpha(im)
    return sh


# ===================================================================== backgrounds
GROUND = {"flat": 1690, "picture": 1500}


def _building_colors(night):
    cols = [(132, 182, 160), (214, 150, 120), (152, 142, 196), (112, 166, 176), (228, 176, 122), (196, 132, 132)]
    return [_mix(c, 0.55) for c in cols] if night else cols


def panorama(bid: str, k: float):
    """The whole wide background picture (sky, buildings, street), drawn once. Returns (image, px per unit, width units, ground y)."""
    return _panorama(bid, k, bg_stamp(bid))


@lru_cache(maxsize=6)
def _panorama(bid: str, k: float, _stamp: float):
    if bid not in FLAT_BACKGROUNDS:
        ps = k * 1.25
        im = get_background(bid, round(FW * ps), round(FH * ps)).copy()
        return im, ps, FW, GROUND["picture"]
    ps = k * 1.3
    PW = PANO_W
    night = bid == "flat_city_night"
    park = bid == "flat_park"
    W, H = round(PW * ps), round(FH * ps)
    im = Image.new("RGB", (W, H))
    if bid in mohalla.BIDS:                # the layered mohalla street (its layers move apart in _bg_image)
        mohalla.draw(im, ps, bid)
        return im, ps, PW, GROUND["flat"]
    if bid == road_side.BID:               # the side-on road: its repeating scenery (it scrolls in frame())
        far, near = road_side.layers(ps, GROUND["flat"], FH)
        for x in range(0, W, far.width):
            im.paste(far, (x, 0)); im.paste(near, (x, 0), near)
        return im, ps, PW, GROUND["flat"]
    if bid in REALMS:                      # Swarg / Nark: drawn in realms.py
        draw_realm(bid, im, ps, PW)
        return im, ps, PW, GROUND["flat"]
    if bid in ROOMS_3D:                    # 3D rooms: rendered by the hidden browser (web3d/room.js)
        from . import three_d
        pic = three_d.room(bid, W, H, ps)
        if pic is not None:
            return pic, ps, PW, GROUND["flat"]
        draw_place("flat_home", im, ps, PW)    # no browser: the flat living room stands in
        return im, ps, PW, GROUND["flat"]
    if bid in PLACES:                      # village, school, kitchen, office, market: places.py
        draw_place(bid, im, ps, PW)
        return im, ps, PW, GROUND["flat"]
    d = ImageDraw.Draw(im)
    top, bot = ((22, 30, 72), (66, 76, 130)) if night else ((96, 160, 214), (206, 228, 242))
    horizon = 1240 if not park else 1290
    for y in range(H):
        u = min(1.0, y / (horizon * ps))
        d.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * u) for a, b in zip(top, bot)))
    P = lambda *v: [x * ps for x in v]     # noqa: E731
    L = lambda w: max(1, round(w * ps))     # noqa: E731
    rnd = random.Random(_h(bid))
    if night:
        for _ in range(140):
            x, y = rnd.uniform(0, PW), rnd.uniform(0, 900)
            rr = rnd.uniform(1.5, 3.5)
            d.ellipse(P(x - rr, y - rr, x + rr, y + rr), fill=(240, 240, 220))
        d.ellipse(P(1850, 240, 2030, 420), fill=(245, 242, 222))
        d.ellipse(P(1900, 210, 2080, 390), fill=top)
    else:
        d.ellipse(P(1800, 235, 1990, 425), fill=(250, 214, 108))
    if park:
        for cx, cy, rw, col in ((500, 1330, 900, (150, 196, 130)), (1500, 1350, 1000, (132, 186, 118)),
                                (2400, 1330, 800, (150, 196, 130))):
            d.ellipse(P(cx - rw, cy - 330, cx + rw, cy + 330), fill=col, outline=OUT, width=L(5))
        d.rectangle(P(0, 1290, PW, FH), fill=(118, 178, 96))
        for y in range(round(1290 * ps), H):
            u = (y / ps - 1290) / (FH - 1290)
            d.line([(0, y), (W, y)], fill=(int(118 - 30 * u), int(180 - 40 * u), int(96 - 20 * u)))
        d.line(P(0, 1290, PW, 1290), fill=OUT, width=L(5))
        d.polygon([tuple(P(x, y)) for x, y in ((0, 1560), (PW, 1560), (PW, 1800), (0, 1800))], fill=(214, 190, 140))
        d.line(P(0, 1560, PW, 1560), fill=_mix((214, 190, 140), 0.75), width=L(5))
        d.line(P(0, 1800, PW, 1800), fill=_mix((214, 190, 140), 0.75), width=L(5))
        for _ in range(160):
            x, y = rnd.uniform(0, PW), rnd.choice([rnd.uniform(1320, 1540), rnd.uniform(1830, 1910)])
            c = rnd.choice([(240, 90, 90), (250, 220, 90), (250, 250, 250), (220, 120, 220)])
            d.ellipse(P(x - 7, y - 7, x + 7, y + 7), fill=c)
        for x in range(60, PW, 90):                                       # fence
            d.rectangle(P(x - 8, 1180, x + 8, 1300), fill=(240, 236, 226), outline=OUT, width=L(3))
        d.rectangle(P(0, 1205, PW, 1222), fill=(240, 236, 226), outline=OUT, width=L(3))
        trees = range(200, PW, 520)
        tree_r, foliage_y = 150, 900
        for bx in (900, 2050):                                            # benches
            d.rectangle(P(bx - 140, 1250, bx + 140, 1275), fill=(170, 110, 60), outline=OUT, width=L(4))
            d.rectangle(P(bx - 140, 1205, bx + 140, 1228), fill=(170, 110, 60), outline=OUT, width=L(4))
            for lx in (bx - 120, bx + 110):
                d.rectangle(P(lx, 1275, lx + 12, 1320), fill=(60, 60, 64))
    else:
        cols = _building_colors(night)
        x = -60
        while x < PW + 60:
            w = rnd.randint(190, 300)
            topy = rnd.randint(560, 960)
            c = rnd.choice(cols)
            d.rectangle(P(x, topy, x + w, 1240), fill=c, outline=OUT, width=L(6))
            nc = rnd.choice([2, 3])
            ww, wh = 38, 50
            gap = (w - nc * ww) / (nc + 1)
            for row in range(int((1240 - topy - 70) // 100)):
                wy = topy + 50 + row * 100
                for cix in range(nc):
                    wx = x + gap + cix * (ww + gap)
                    lit = rnd.random() < (0.6 if night else 0.45)
                    wc = ((250, 222, 120) if lit else (50, 60, 90)) if night else ((238, 226, 150) if lit else (112, 162, 212))
                    d.rounded_rectangle(P(wx, wy, wx + ww, wy + wh), radius=L(5), fill=wc, outline=_mix(OUT, 1.6), width=L(3))
            x += w + rnd.randint(-30, 6)
        d.rectangle(P(0, 1240, PW, 1372), fill=_mix((214, 207, 196), 0.6 if night else 1.0))
        d.line(P(0, 1240, PW, 1240), fill=OUT, width=L(6))
        d.line(P(0, 1372, PW, 1372), fill=OUT, width=L(5))
        for y in range(round(1372 * ps), H):
            u = (y / ps - 1372) / (FH - 1372)
            base = (86, 88, 98) if not night else (52, 54, 66)
            d.line([(0, y), (W, y)], fill=_mix(base, 1.0 - 0.18 * u))
        dash = (228, 196, 92)
        for x in range(-40, PW, 230):
            d.rounded_rectangle(P(x, 1708, x + 130, 1726), radius=L(4), fill=dash)
        trees = range(150, PW, 640)
        tree_r, foliage_y = 118, 800
        for lx in range(470, PW, 1280):                                   # street lamps
            if night:
                glow = Image.new("L", (round(500 * ps), round(500 * ps)), 0)
                ImageDraw.Draw(glow).ellipse([glow.width * 0.22, glow.height * 0.22, glow.width * 0.78,
                                              glow.height * 0.78], fill=110)
                glow = glow.filter(ImageFilter.GaussianBlur(60 * ps))
                im.paste((255, 226, 140), (round((lx - 250) * ps), round((720 - 250) * ps)), glow)
                d = ImageDraw.Draw(im)
            d.rectangle(P(lx - 8, 740, lx + 8, 1250), fill=(34, 34, 40))
            d.rounded_rectangle(P(lx - 38, 696, lx + 38, 746), radius=L(10), fill=(252, 226, 140), outline=OUT, width=L(5))
    tc = (78, 150, 84) if not night else (40, 86, 52)
    for tx in trees:
        tx += rnd.randint(-60, 60)
        d.rectangle(P(tx - 12, foliage_y, tx + 12, (1250 if not park else 1300)), fill=(110, 74, 46), outline=OUT, width=L(4))
        d.ellipse(P(tx - tree_r, foliage_y - tree_r, tx + tree_r, foliage_y + tree_r), fill=tc, outline=OUT, width=L(6))
    return im, ps, PW, GROUND["flat"]


def _blurred(bid: str, k: float):
    return _blurred_s(bid, k, bg_stamp(bid))


@lru_cache(maxsize=6)
def _blurred_s(bid: str, k: float, _stamp: float):
    im, ps, *_ = panorama(bid, k)
    return im.filter(ImageFilter.GaussianBlur(7 * ps))


def _soft(bid: str, k: float):
    return _soft_s(bid, k, bg_stamp(bid))


@lru_cache(maxsize=6)
def _soft_s(bid: str, k: float, _stamp: float):
    im, ps, *_ = panorama(bid, k)
    return im.filter(ImageFilter.GaussianBlur(2.6 * ps))


def _car_draw(color, s):
    W, H = round(260 * s), round(130 * s)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pen = Pen(im, 15 * s, 10 * s, s)
    pen.poly([(55, 10), (165, 10), (195, 52), (35, 52)], color)
    pen.poly([(68, 20), (108, 20), (108, 48), (52, 48)], (170, 214, 240), 4)
    pen.poly([(118, 20), (158, 20), (180, 48), (118, 48)], (170, 214, 240), 4)
    pen.d.rounded_rectangle(pen.box(0, 48, 230, 92), radius=16 * s, fill=color, outline=OUT, width=pen.wd(5))
    pen.d.rectangle(pen.box(212, 58, 228, 70), fill=(250, 230, 140))
    for wx in (50, 180):
        pen.circle(wx, 92, 22, (40, 38, 40))
        pen.circle(wx, 92, 9, (190, 190, 196), 0)
    return im


@lru_cache(maxsize=24)
def car_sprite(color, s_q, blur, flip):
    s = s_q / 100
    im = _car_draw(color, s * 2).resize((round(260 * s), round(130 * s)), Image.LANCZOS)
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(max(1, 3 * s)))
    return im


# people walking past in the background: (look, speed in picture units a second, start offset)
PASSERS = {"flat_village": (("flat_aunty", 60, 0), ("flat_kid", -85, 900)),
           "flat_chai_tapri": (("flat_girl", 55, 300), ("flat_uncle", -45, 1500)),
           "flat_park": (("flat_girl", 65, 200), ("flat_man", -70, 1300)),
           "flat_bus_stop": (("flat_aunty", 50, 600),),
           "flat_city_street": (("flat_man", 75, 100), ("flat_aunty", -55, 1200))}


# ===================================================================== camera
class FlatComposer:
    """Draws the frames of flat-style scenes."""

    def __init__(self, tl: dict, sched: list, w: int, h: int):
        self.tl, self.sched, self.w, self.h = tl, sched, w, h
        self.k = w / FW
        self.chars = {c["id"]: c for c in tl["characters"]}
        self.specs = {cid: char_spec(c) for cid, c in self.chars.items()}
        self.sprites = SpriteCache()
        self.warnings: list = []
        self.segs: dict = {}
        self.bgs: dict = {}
        self.kev = kitchen.events(sched)                  # the kadhai: frying, fire, covered (kitchen.py)
        self.bagplan = bag.plan(sched)                    # the mystery bag (bag.py)
        self.cinema = bool(tl.get("cinematic", True))     # warm grade, depth, passers-by (cinema.py)
        self.whip = bool(tl.get("whip", True))             # a whip-pan blur at cuts between moving shots
        self.one_take = bool(tl.get("one_take"))           # one fixed frame per scene; the camera glides to each speaker
        self.beats, self.strong = [], []                  # the camera bumps on the beat of your own audio
        if tl.get("beat_sync"):
            try:
                from .beat import beat_times_for
                self.beats, self.strong = beat_times_for(tl, sched)
            except Exception:  # noqa: BLE001  (no numpy, unreadable audio: no beat camera)
                self.beats, self.strong = [], []

    def beat_pulse(self, t: float, strong: bool = False) -> float:
        """1 right on a beat, fading to 0 within about 0.2 s."""
        import bisect
        src = self.strong if strong else self.beats
        i = bisect.bisect_right(src, t) - 1
        if i < 0:
            return 0.0
        dt = t - src[i]
        return math.exp(-dt / 0.09) if dt < 0.35 else 0.0

    def handles(self, sc) -> bool:
        return sc.bg in FLAT_BACKGROUNDS or any(is_flat_look(self.chars[c]["look"]) for c in sc.cast)

    def _animal(self, cid):
        return self.specs[cid]["kind"] in ("dog", "cat")

    # ------------------------------------------------------------- shot list
    def segments(self, sc):
        key = id(sc)
        if key in self.segs:
            return self.segs[key]
        cast, lines = sc.cast, sc.lines
        segs = []
        last_close: dict = {}
        if not lines:
            segs.append((sc.start, sc.end, dict(type="wide" if len(cast) > 1 else "single", subj=cast[0])))
        for i, ln in enumerate(lines):
            a = sc.start if i == 0 else ln.start
            b = lines[i + 1].start if i + 1 < len(lines) else sc.end
            subj = ln.char
            narr = subj not in cast                               # a narrator line: show who acts meanwhile
            if narr:
                subj = ln.actor if getattr(ln, "actor", "") in cast else cast[0]
            others = [c for c in cast if c != subj]
            partner = others[0] if others else None
            kind = getattr(ln, "shot", "auto") or "auto"
            if kind == "stove" and sc.bg != "flat_kitchen":
                kind = "auto"
            if kind == "bag" and not self._bag_scene(sc):
                kind = "auto"
            if kind == "auto" and getattr(ln, "bag", "") == "open" and self._bag_scene(sc):
                kind = "bag"                                  # the bag popping open: the camera goes to it
            if kind == "auto" and getattr(ln, "bag", "") == "shake" and self._bag_scene(sc) and len(cast) > 1:
                kind = "wide"                                 # the bag shaking by itself: everyone and the bag in view
            auto = kind == "auto"
            acts = {ln.action, getattr(ln, "actor_action", "")}
            far = False
            if auto and self._stick_scene(sc):              # stickman comedy: a tight two-shot of everyone,
                react = acts & stick.REACTIONS or getattr(ln, "effect", "") == "eyes_pop"   # a big reaction: close
                if react and last_close.get(subj, -9) < i - 2:
                    kind = "close"
                else:                                        # pulled back when someone lies, runs or flies
                    far = bool(acts & stick.FAR_MOVES) or self._anyone_down(sc, a, b)
                    kind = "wide" if len(cast) > 1 else "single"
                auto = False
            if auto and acts & stick.NEED_WIDE:              # slapstick needs the whole body (and the floor) in view
                kind = "wide" if len(cast) > 1 else "single"
                auto = False
            if auto:
                if len(cast) > 1 and (narr and not getattr(ln, "actor", "") or acts & TWO_PERSON
                                      or acts & (kitchen.STOVE_ACTIONS | {"look_camera"})):
                    kind = "wide"
                elif narr:
                    kind = "single"
                elif len(cast) > 1 and i == 0:
                    kind = "wide"
                elif ln.emotion in STRONG and last_close.get(subj, -9) < i - 2:
                    kind = "close"
                elif partner and len(cast) == 2 and not self._animal(partner) and                         self.specs[partner]["kind"] not in ("brain", "stick"):     # a stickman's back is just a circle
                    kind = "ots"
                else:
                    kind = "single"
            if kind == "close":
                last_close[subj] = i
            if kind in ("ots",) and not partner:
                kind = "single"
            if kind == "ots" and narr:
                kind = "single"
            medium = (kind == "single" and self.cinema and not self._stick_scene(sc) and not self._animal(subj)
                      and not (acts & FULL_BODY) and self.specs[subj]["kind"] in ("human", "3d"))
            spec = dict(type=kind, subj=subj, partner=partner, far=far, medium=medium,
                        move=self._move_for(sc, ln, i, segs), t0=ln.start)
            dur = ln.end - ln.start
            if auto and partner and dur > 5.5 and kind not in ("wide", "stove") and not narr:   # a reaction shot
                cut = ln.start + dur * 0.58
                segs.append((a, cut, spec))
                if self._animal(subj):
                    react = dict(type="single", subj=partner, partner=subj)
                else:
                    react = dict(type="ots", subj=partner, partner=subj)
                segs.append((cut, b, react))
            else:
                for piece in self._coverage(sc, ln, a, b, spec, auto, narr, partner, segs, i):
                    segs.append(piece)
        self.segs[key] = segs
        return segs

    def _coverage(self, sc, ln, a, b, spec, auto, narr, partner, segs, i):
        """Cut a long line into shots of at most COVER_S seconds: the framing changes (wide, then on the speaker,
        then a close-up, or onto the listener) when the shot was automatic, and the camera move always changes, so
        nothing is held still for long."""
        n = int((b - a) // COVER_S) + 1
        if n <= 1 or self._stick_scene(sc) or spec["type"] in ("stove", "bag"):
            return [(a, b, dict(spec, t0=a))]
        out, step = [], (b - a) / n
        frames = ("single", "close", "single", "wide") if spec["type"] != "wide" else ("wide", "single", "close", "wide")
        for j in range(n):
            sp = dict(spec)
            if j:
                if auto:
                    kind = frames[j % len(frames)]
                    if kind == "close" and spec["type"] == "wide" and len(sc.cast) > 1:
                        kind = "single"
                    if kind == "wide" and len(sc.cast) < 2:
                        kind = "single"
                    sp["type"] = kind
                    sp["medium"] = spec.get("medium") if kind == "single" else False
                    if partner and not narr and j == n - 1 and n >= 3 and not self._animal(partner):
                        sp.update(type="ots", subj=partner, partner=spec["subj"], medium=False)   # a reaction
                prev = out[-1][2]["move"]
                choices = [m for m in MOVE_CYCLE if m != prev]
                sp["move"] = choices[(i * 3 + j * 2) % len(choices)]
            sp["t0"] = a + j * step
            out.append((a + j * step, a + (j + 1) * step, sp))
        return out

    def _fridge_door(self, sc, t):
        """How far the fridge door has swung open (0 shut .. 1 open); 1 when no line opens it in this scene."""
        for ln in sc.lines:
            if getattr(ln, "sound_id", "") == "door_open":
                return max(0.0, min(1.0, (t - ln.start - 0.1) / 0.7))
        return 1.0

    def _floor_at(self, sc, cid, t) -> bool:
        """Sitting on the floor at time t (their action then, or the latest one before it, is sit_floor)."""
        acts = self._acts(sc, cid)
        if t is None:
            return any(m[2] == "sit_floor" for m in acts)
        cur = [m for m in acts if m[0] <= t + 0.01]
        return bool(cur) and cur[-1][2] == "sit_floor"

    def _squat_at(self, sc, cid, t) -> bool:
        """Squatting at time t (their action then, or the latest one before it, is a squat)."""
        cur = [m for m in self._acts(sc, cid) if m[0] <= t + 0.01]
        return bool(cur) and cur[-1][2] in ("squat", "squat_call", "warm_hands")

    def _door_state(self, sc, t):
        """(shake 0..1, open 0..1) of the bathroom door: banged on during a "knock" line, opening on "door_open"."""
        shake, open_ = 0.0, 0.0
        for ln in sc.lines:
            snd = getattr(ln, "sound_id", "")
            dt = t - ln.start
            if snd == "knock" and 0 <= dt < 2.4:
                for h in (0.0, 0.42, 1.15, 1.5):                  # the four bangs of the knock sound
                    if dt >= h:
                        shake = max(shake, math.exp(-(dt - h) * 7))
            elif snd == "door_open" and dt >= 0.1:
                open_ = max(open_, min(1.0, (dt - 0.1) / 0.8))
        return shake, open_

    def _move_for(self, sc, ln, i, segs):
        """The camera move for a line: the one it asks for, or (auto) one that suits its emotion, never the same
        move twice in a row."""
        mv = getattr(ln, "move", "auto") or "auto"
        if mv != "auto":
            return mv
        if self._stick_scene(sc):                   # stickman comedy has its own camera
            return "static"
        emo = ln.emotion if ln.char in sc.cast else (getattr(ln, "actor_emotion", "") or ln.emotion)
        prev = segs[-1][2].get("move") if segs else None
        mv = MOVE_FOR.get(emo) or MOVE_CYCLE[(i * 4) % len(MOVE_CYCLE)]
        if mv == prev and mv not in ("punch_in", "shake"):
            mv = {"push_in": "dutch", "pull_out": "pan", "pan": "push_in", "dutch": "push_in",
                  "low": "pull_out"}.get(mv, "push_in")
        return mv

    def layout(self, sc, spec):
        """Background view and where each character stands for one shot (in frame units)."""
        bid = sc.bg
        _, _, PW, G = panorama(bid, self.k)
        si = self.sched.index(sc) if sc in self.sched else 0
        base = PW / 2 + ((_h(bid, si) % 7) - 3) * 120
        if bid in VIEW_CENTRE:                                  # a place whose key part must be in view (a door)
            base = VIEW_CENTRE[bid] + ((_h(bid, si) % 3) - 1) * 40
        stove = self._stove_scene(sc)
        if stove:
            base = kitchen.KX - 300
        if bid in CAR_BGS:                                      # the driver's seat right behind the driver
            base = VIEW_CENTRE[bid]
        cast = sc.cast
        subj, partner = spec["subj"], spec.get("partner")
        side = 1 if partner and cast.index(partner) > cast.index(subj) else -1 if partner else 1
        actors = []
        low = {c: (420 if self._floor_at(sc, c, spec.get("t0")) else
                   300 if spec.get("t0") is not None and self._squat_at(sc, c, spec.get("t0")) else 0) for c in cast}
        t = spec["type"]
        if t == "stove":                                       # close on the kadhai, nobody in the shot
            return dict(bg=(kitchen.KX, 2.1, False, kitchen.KY - 70), actors=[], ground=G)
        if t == "bag":                                         # close on the mystery bag
            return dict(bg=(self._bag_x(sc), 2.0, False, G - 230), actors=[], ground=G, type="bag")
        crowd = [c for c in getattr(sc, "crowd", []) if c in cast] if t == "wide" else []
        if crowd:                                              # the onlookers stand in a row at the back
            cast = [c for c in cast if c not in crowd]
        if t == "wide":
            n = len(cast)
            sc_ = 0.82 if n <= 2 else max(0.55, 0.82 - 0.09 * (n - 2))
            xs = [540] if n == 1 else [1080 * (0.2 + 0.6 * i / (n - 1)) for i in range(n)]
            if self._stick_scene(sc):                           # stickmen: big in the frame (faces readable on a
                if spec.get("far"):                             # phone); pulled back when someone lies or runs
                    sc_ = 0.68 if n <= 2 else max(0.5, 0.68 - 0.07 * (n - 2))
                    xs = [540] if n == 1 else [1080 * 0.2, 1080 * 0.86] if n == 2 else xs
                else:
                    sc_ = 1.0 if n <= 2 else max(0.72, 0.9 - 0.06 * (n - 3))
                    xs = [540] if n == 1 else [1080 * 0.29, 1080 * 0.71] if n == 2 else \
                        [1080 * (0.16 + 0.68 * i / (n - 1)) for i in range(n)]
            if bid in CAR_BGS and n == 1 and places_more.car_picture_file():
                sc_ = places_more.CAR_PIC["char"]               # the driver sized to the seat in the picture
            if n == 2 and self._hugs(sc):                      # an arm around the other: sitting side by side
                xs = [540 - 125, 540 + 125]
            hugger = self._side_hugger(sc) if n == 2 else None
            if hugger:                                         # an arm round the friend: shoulder to shoulder
                xs = [540 - 92, 540 + 92]
            if self._interview(sc):                            # the interviewer's mic reaches the other's mouth
                xs = [540 - 115, 540 + 115]
            elif n == 2 and any(getattr(l, "prop", "") == "flowers" for l in sc.lines):   # a proposal: face to face, the rose between
                xs = [540 - 170, 540 + 170]
            hurt = [i for i, cid in enumerate(cast) if self.chars[cid].get("injured")]
            if bid in CHARPAI_BGS and hurt and n >= 3:         # the patient on his own charpai, the guests together on another
                rest = [i for i in range(n) if i not in hurt]
                xs = [0.0] * n
                for j, i in enumerate(hurt):
                    xs[i] = 1080 * (0.14 + 0.12 * j)
                for j, i in enumerate(rest):
                    xs[i] = 1080 * (0.55 + 0.32 * j / max(1, len(rest) - 1))
                sc_ = min(sc_, 0.52)
            if stove:                                          # everyone to the left of the stove
                xs = [400] if n == 1 else [1080 * (0.13 + 0.47 * i / (n - 1)) for i in range(n)]
            elif self._bag_scene(sc):                          # everyone to the left of the bag
                xs = [380] if n == 1 else [1080 * (0.13 + 0.5 * i / (n - 1)) for i in range(n)]
            for j, cid in enumerate(crowd):                   # behind everyone: smaller, further back, turned in
                cx_ = 1080 * (0.08, 0.92, 0.5, 0.22, 0.78, 0.36, 0.64)[j % 7]   # in the gaps, not behind the two in front
                actors.append(dict(cid=cid, view="front", x=cx_, g=G - 270, scale=sc_ * 0.66, face=1 if cx_ < 540 else -1))
            if crowd and n == 2:                              # the two in front stand together
                xs = [540 - 150, 540 + 150]
            for i, cid in enumerate(cast):
                fd = 1 if xs[i] < 540 else -1 if n > 1 else 1
                actors.append(dict(cid=cid, view="front", x=xs[i], g=G, scale=sc_, face=fd))
            if self._interview(sc):                            # the one answering a step back, the reporter in front
                rep = next(l.char for l in sc.lines if getattr(l, "prop", "") == "mic")
                for q in actors:
                    if q["cid"] != rep:
                        q.update(g=G - 45, scale=sc_ * 0.93)
                actors.sort(key=lambda q: q["cid"] == rep)
            if bid == road_side.BID and n == 2 and all(self.specs[c].get("vehicle") for c in cast):
                first = {c: (self._acts(sc, c)[0][0] if self._acts(sc, c) else 0.0) for c in cast}
                later = max(cast, key=lambda c: first[c])      # riding side by side: the one who rides in later
                alone = spec.get("t0", 0.0) < first[later] - 0.01   # before they come: the first ones alone, centred
                for q in actors:                               # passes in the near lane, the other in the far lane
                    if q["cid"] == later:
                        q.update(x=450, g=G, scale=sc_, face=1)
                    elif q["cid"] in cast:
                        q.update(x=540, g=G, scale=sc_, face=1) if alone else \
                            q.update(x=790, g=G - 190, scale=sc_ * 0.8, face=1,
                                     slide=(first[later], 1.4, dict(x=540, g=G, scale=sc_)))   # drifting back as they come
                actors.sort(key=lambda q: q["g"])
            if n == 2 and hugger:                             # the one hugging a step behind, the arm behind the
                for q in actors:                              # friend's neck (only the hand shows, over the shoulder)
                    if q["cid"] == hugger:
                        q.update(g=G - 18, hug=True)
                    elif q["g"] == G:
                        q["hugged"] = True
                actors.sort(key=lambda q: 0 if q["g"] < G - 100 else 1 if q.get("hug") else 2)
            bg = (base, 1.0, False)
        elif t == "single":
            fd = side
            if self._animal(subj):
                actors.append(dict(cid=subj, view="side", x=520, g=G + 40, scale=1.45, face=fd))
            elif spec.get("medium"):                            # from the knees up, a little off-centre
                actors.append(dict(cid=subj, view="front", x=540 - 70 * fd, g=G + 360 - low[subj] * 1.36, scale=1.36,
                                   face=fd))
            else:
                big = 1.18 if self._stick_scene(sc) and not spec.get("far") else 0.8 if spec.get("far") else 1.05
                actors.append(dict(cid=subj, view="front", x=540, g=G, scale=big, face=fd))
            bg = (base + 260 * fd, 1.12, "soft" if self.cinema and not self._stick_scene(sc) else False)
        elif t == "close":
            fd = side
            if self._animal(subj):
                actors.append(dict(cid=subj, view="side", x=200, g=1660, scale=2.2, face=1))
            else:
                hgt = self.specs[subj].get("height", 1.0)       # a short character: the camera goes lower
                actors.append(dict(cid=subj, view="front", x=540, g=G + 820 - (1 - hgt) * 890 * 1.75 - low[subj] * 1.75,
                                   scale=1.75, face=fd))
            bg = (base + 260 * fd, 1.3, True)
        else:  # over the shoulder: the partner's back big in front, the speaker further away
            if self._animal(subj):
                actors.append(dict(cid=subj, view="side", x=300, g=G + 100, scale=1.05, face=1))
            else:
                actors.append(dict(cid=subj, view="front", x=380, g=G + 420 - low[subj] * 1.2, scale=1.2, face=1))
            if partner:
                if self._animal(partner):
                    actors.append(dict(cid=partner, view="side", x=760, g=G + 820, scale=2.4, face=-1, back=True))
                else:
                    actors.append(dict(cid=partner, view="back", x=930, g=G + 1490, scale=2.1, face=1, back=True))
            bg = (base - 380, 1.0, True)
        for a in actors:                                       # a wider (16:9) frame: the same layout, centred
            a["x"] += PX0
        return dict(bg=bg, actors=actors, ground=G, type=t)

    EASE = 0.18

    def _ease(self, sc, cid, mine, now, recent, t, pose, key):
        """Blend the arms and body from the pose shown just before (a new line starting, or a line just ended).
        Returns a cache tag for the blend, or None."""
        if any(pose.get(q) for q in ("rot", "move", "cloud", "sq", "ride", "sit")):
            return None
        if now is not None:
            i = mine.index(now)
            since = t - now[0]
            if since >= self.EASE:
                return None
            if i > 0 and mine[i - 1][1] >= now[0] - 0.05:          # straight from their previous line
                pa, pe, pt = mine[i - 1][2], mine[i - 1][3], mine[i - 1][1] - mine[i - 1][0]
            elif i > 0 and mine[i - 1][2] in FLAT_PERSIST:
                pa, pe, pt = mine[i - 1][2], mine[i - 1][3], 9.0
            else:
                pa, pe, pt = "idle", "neutral", t - sc.start
            if pa == now[2]:
                return None
        elif recent is not None and recent[2] not in FLAT_PERSIST and 0 <= t - recent[1] < self.EASE:
            since = t - recent[1]                                   # their line just ended: back to standing
            pa, pe, pt = recent[2], recent[3], recent[1] - recent[0]
        else:
            return None
        if pa in stick.SLAPSTICK or pa in ("walk_in", "walk_out", "run_in", "run_out", "ride_in", "ride_out"):
            return None
        prev = pose_for(pa, pe, round(pt * 15) / 15, False, key)
        if any(prev.get(q) for q in ("rot", "move", "cloud", "sq", "ride", "sit")):
            return None
        w = since / self.EASE
        w = w * w * (3 - 2 * w)
        for arm in ("L", "R"):
            ax_, ay_ = stick.hand_target(prev[arm])
            bx_, by_ = stick.hand_target(pose[arm])
            pose[arm] = ("ik", ax_ + (bx_ - ax_) * w, ay_ + (by_ - ay_) * w)
        for q in ("dx", "dy", "head_dx", "head_dy", "crouch"):
            pose[q] = prev.get(q, 0.0) + (pose.get(q, 0.0) - prev.get(q, 0.0)) * w
        return (pa, round(w, 2))

    def _passersby(self, im, bid, t, x0, y0, z, k, G, blur):
        """Villagers walking past far behind the characters (smaller, hazy, out of focus in a shot on one person)."""
        _, _, PW, _G = panorama(bid, k)
        vw = FW / z
        for j, (look, speed, off) in enumerate(PASSERS[bid]):
            span = PW + 900
            X = (off + speed * t) % span - 450 if speed > 0 else span - ((off - speed * t) % span) - 450
            if not (x0 - 300 < X < x0 + vw + 300):
                continue
            face = 1 if speed > 0 else -1
            ph = int((t % 0.785) / 0.785 * 8)                  # 8 drawings of the walk, used over and over
            scale_px = 0.5 * z * k
            ck = ("passer", look, face, round(scale_px, 3), ph, blur == "soft")

            def make(look=look, face=face, ph=ph, scale_px=scale_px):
                sp = char_spec({"look": look})
                pose = pose_for("walk", "neutral", ph * 0.785 / 8, False, look)
                spr, anchor = render_sprite(sp, "side", face, scale_px, pose, "neutral", 0.0, 0.0, 0.0, False)
                hz = Image.new("RGBA", spr.size, cinema.HAZE + (255,))
                hz.putalpha(spr.getchannel("A"))
                spr = Image.blend(spr, hz, 0.3)                    # far away: hazy
                if blur:
                    spr = spr.filter(ImageFilter.GaussianBlur(1.6 if blur == "soft" else 3))
                return spr, anchor
            spr, (ax, ay) = self.sprites.get(ck, make)
            px_, py_ = (X - x0) * z * k, (G - 250 - y0) * z * k
            im.paste(spr, (round(px_ - ax), round(py_ - ay)), spr)

    def _bag_scene(self, sc) -> bool:
        return id(sc) in self.bagplan

    def _bag_x(self, sc) -> float:
        """Where the bag lies in the background picture (right of the middle of the scene's wide shot)."""
        _, _, PW, _G = panorama(sc.bg, self.k)
        si = self.sched.index(sc) if sc in self.sched else 0
        return PW / 2 + ((_h(sc.bg, si) % 7) - 3) * 120 + bag.BAG_DX

    def _last_scene(self):
        return next((x for x in reversed(self.sched) if x.card is None), None)

    def _stick_scene(self, sc) -> bool:
        return bool(sc.cast) and all(self.specs[c]["kind"] == "stick" for c in sc.cast)

    def _latest(self, sc, cid, t):
        last = None
        for m in self._acts(sc, cid):
            if m[0] > t:
                break
            last = m[2]
        return last

    def _anyone_down(self, sc, a, b) -> bool:
        """Someone lies on the floor (or is out running) between a and b: the camera pulls back."""
        for cid in sc.cast:
            for tt in (a + 0.01, (a + b) / 2, b - 0.01):
                if self._latest(sc, cid, tt) in stick.DOWN:
                    return True
        return False

    def _sleeping(self, sc, cid, t) -> bool:
        """Lying asleep on the floor right now (their latest action is lie_sleep)."""
        last = None
        for m in self._acts(sc, cid):
            if m[0] > t:
                break
            last = m[2]
        return last in ("lie_sleep",)

    def _lie_place(self, a, sp):
        """Where someone asleep on the floor lies: feet near the frame edge, head toward the middle."""
        su = a["scale"] * sp.get("height", 1.0)
        if a["x"] < FW / 2:
            return PX0 + 32 + 450 * su, -1, PX0 + 32 + 1040 * su           # (feet anchor x, face, head x)
        return PX0 + 1048 - 450 * su, 1, PX0 + 1048 - 1040 * su

    LIE_ACTIONS = ("lie_sleep", "wake_jolt", "bed_call")

    def _lies(self, sc, cid) -> bool:
        """Lies down to sleep at some point in this scene (a 3D room then has a bed for them)."""
        return any(m[2] in self.LIE_ACTIONS for m in self._acts(sc, cid))

    def _lie_actor(self, a, sp, lay):
        """Where and how big someone lying asleep is drawn in a wide or single shot."""
        lx, lf, _hx = self._lie_place(a, sp)           # asleep: head toward the middle, room for the alarm
        a = dict(a, x=lx, face=lf)
        if lay.get("type") == "single" and len(lay["actors"]) == 1:   # alone on screen: big and centred
            a = dict(a, scale=0.72, x=PX0 + 1080 * 0.66, g=a["g"] - 160)
        return a

    @staticmethod
    def _hand_over(im, hug, spr, fx, fy, fcx):
        """Put the hugger's hand back on top of the friend drawn over them: only what lies past the friend's
        neck on the far side, at shoulder height (the arm itself stays hidden behind the friend's head)."""
        hs, hx, hy, hcx = hug
        fb = spr.getchannel("A").getbbox()
        if not fb:
            return
        hh = fb[3] - fb[1]
        d = 1 if fcx > hcx else -1
        x0 = fcx + d * 0.04 * hh                       # past the friend's neck, toward the far shoulder
        top, bot = fy + fb[1] + 0.12 * hh, fy + fb[1] + 0.36 * hh
        L, R = (x0, x0 + 0.3 * hh) if d > 0 else (x0 - 0.3 * hh, x0)
        box = tuple(round(v) for v in (L - hx, top - hy, R - hx, bot - hy))
        box = (max(0, box[0]), max(0, box[1]), min(hs.width, box[2]), min(hs.height, box[3]))
        if box[2] <= box[0] or box[3] <= box[1]:
            return
        part = hs.crop(box)
        w = part.width
        ramp = Image.linear_gradient("L").rotate(90 if d > 0 else -90).resize((w, part.height))   # the sleeve fades
        ramp = ramp.point(lambda v: min(255, v * 2.2))                                              # in from the neck
        al = ImageChops.multiply(part.getchannel("A"), ramp)
        im.paste(part, (hx + box[0], hy + box[1]), al)

    def _side_hugger(self, sc):
        """Who puts an arm round the friend standing beside them in this scene (None: nobody)."""
        return next((c for c in sc.cast for m in self._acts(sc, c) if m[2] in ("side_hug", "side_hug_r")), None)

    def _hugs(self, sc) -> bool:
        """Someone in this scene sits with an arm around the one beside them."""
        return any(m[2] == "sit_hug" for c in sc.cast for m in self._acts(sc, c))

    def _sits(self, sc, cid) -> bool:
        """Sits on a sofa in this scene: has a sit_* line (own or meanwhile)."""
        return any(m[2] in SIT_ACTIONS for m in self._acts(sc, cid))

    def _seated(self, sc, cid, t) -> bool:
        """On the sofa at time t: from the start of the scene until an action that gets them up."""
        if not self._sits(sc, cid):
            return False
        return not any(m[0] <= t and m[2] in STAND_UP for m in self._acts(sc, cid))

    def _stove_scene(self, sc) -> bool:
        """A kitchen scene where the kadhai matters: the camera keeps the stove in view."""
        if sc.bg != "flat_kitchen":
            return False
        key = ("stove", id(sc))
        if key not in self.segs:
            self.segs[key] = kitchen.state_at(self.kev, sc.end) is not None or any(
                getattr(l, "shot", "") == "stove" or {l.action, getattr(l, "actor_action", "")} & kitchen.STOVE_ACTIONS
                for l in sc.lines)
        return self.segs[key]

    def _acts(self, sc, cid):
        """What a character does in a scene: their own lines, and lines where they act while someone else speaks."""
        key = ("acts", id(sc), cid)
        if key not in self.segs:
            out = []
            for l in sc.lines:
                if l.char == cid:
                    out.append((l.start, l.end, l.action, l.emotion, l, True))
                elif l.char not in sc.cast and l.action == "look_camera":   # narrator: "everyone looks at us"
                    out.append((l.start, l.end, "look_camera", l.emotion if l.emotion != "neutral" else "relieved",
                                l, False))
                elif getattr(l, "actor", "") == cid or (getattr(l, "group", False) and getattr(l, "actor", "")
                                                         and l.char not in sc.cast):
                    out.append((l.start, l.end, l.actor_action, l.actor_emotion, l, False))   # (group: all of them)
            self.segs[key] = out
        return self.segs[key]

    def _held(self, sc, cid, t):
        """What the character carries at time t: the prop of their latest line that set one (in this scene, or
        carried over from earlier scenes); "none" puts it away. Riding in on a cycle means they have one."""
        prop = None
        for scx in self.sched:
            if scx.start > t:
                break
            for l in scx.lines:
                if l.start > t:
                    break
                if getattr(l, "prop", "") and (l.char == cid or (getattr(l, "actor", "") == cid
                                                                   and l.char not in scx.cast)):
                    prop = None if l.prop == "none" else l.prop     # (a narrator's line gives it to the actor)
                elif (l.char == cid and l.action in ("ride_in", "ride_out", "ride_cycle")) or \
                        (getattr(l, "actor", "") == cid and l.actor_action in ("ride_in", "ride_out", "ride_cycle")):
                    prop = "cycle"
        return prop

    def _mic_turn(self, sc, cid, t):
        """Someone else in the scene is talking now (or the gap since their line is short): the mic goes to them."""
        for l in sc.lines:
            if l.char != cid and l.char in sc.cast and l.start - 0.15 <= t < l.end + 0.2:
                return True
        return False

    def _interview(self, sc):
        """Two people and one of them holds a mic: they stand close, the mic between them."""
        return len(sc.cast) == 2 and any(getattr(l, "prop", "") == "mic" for l in sc.lines)

    def _moved_x(self, sc, cid, a, lay, x0, z, t):
        """Where a character stands after walking up to the stove or to someone (None: where the shot puts them)."""
        if lay.get("type") not in ("wide", "single"):
            return None
        x, moved = a["x"], False
        for start, _end, action, _em, _l, _sp in self._acts(sc, cid):
            if start > t:
                break
            tgt = None
            if action in kitchen.STOVE_ACTIONS and self._stove_scene(sc):
                tgt, face = (kitchen.KX - x0) * z - 300 * a["scale"], 1
            elif action == "go_to_bag" and self._bag_scene(sc):
                bfx = (self._bag_x(sc) - x0) * z
                side = 1 if bfx > a["x"] else -1
                tgt, face = bfx - side * (170 * z + 150 * a["scale"]), side
            elif action in TWO_PERSON:
                others = [o for o in lay["actors"] if o["cid"] != cid and not o.get("back")]
                if others:
                    o = min(others, key=lambda o: abs(o["x"] - a["x"]))
                    ox_ = o["x"]
                    if self._sleeping(sc, o["cid"], t):          # asleep on the floor: go to their head
                        ox_ = self._lie_place(o, self.specs[o["cid"]])[2]
                    side = 1 if ox_ > a["x"] else -1
                    dist = (300 if action == "grab_hand" or ox_ != o["x"] else 250) * max(a["scale"], o["scale"])
                    if self.specs[cid].get("kind") == "3d":         # 3D bodies are wider: stand beside, not in front
                        dist *= 1.55
                    tgt, face = ox_ - side * dist, side
            if tgt is None:
                continue
            e = min(1.0, (t - start) / MOVE_S)
            e = 1 - (1 - e) ** 2
            x = x + (tgt - x) * e
            moved = True
            last_face = face
        return (x, last_face) if moved else None

    def _bg_image(self, bid, bg):
        cx, z, blur = bg[:3]
        key = (bid, round(cx), z, blur, bg[3] if len(bg) > 3 else None)
        if key in self.bgs:
            return self.bgs[key]
        im, ps, PW, G = panorama(bid, self.k)
        if bid in mohalla.BIDS:                                   # 2.5D: separate layers, moved apart in frame()
            vw, vh = FW / z, FH / z
            x0 = min(max(0.0, cx - vw / 2), PW - vw)
            y0 = G - G / z if len(bg) < 4 else min(max(0.0, bg[3] - vh / 2), FH - vh)
            ly = mohalla.view(bid, ps, cx, z, y0, G, FW, FH, self.w, self.h,
                              blur=(7 if blur and blur != "soft" else 2.6 if blur else 0) * self.w * z / FW)
            if self.cinema:                                       # more air in front of what is further away
                ly["far"] = cinema.haze(ly["far"], 0.16)
                a_ = ly["mid"].getchannel("A")
                ly["mid"] = cinema.haze(ly["mid"].convert("RGB"), 0.08).convert("RGBA")
                ly["mid"].putalpha(a_)
            out = ly["far"].copy()
            out.paste(ly["mid"], (0, 0), ly["mid"])
            out.paste(ly["near"], (0, 0), ly["near"])
            if len(self.bgs) > 24:
                self.bgs.clear()
            self.bgs[key] = (out, x0, y0, z)
            self._mohl = getattr(self, "_mohl", {})
            if len(self._mohl) > 24:
                self._mohl.clear()
            self._mohl[key] = ly
            return self.bgs[key]
        src = _soft(bid, self.k) if blur == "soft" else _blurred(bid, self.k) if blur else im
        vw, vh = FW / z, FH / z
        x0 = min(max(0.0, cx - vw / 2), PW - vw)
        y0 = G - G / z if len(bg) < 4 else min(max(0.0, bg[3] - vh / 2), FH - vh)
        box = (x0 * ps, y0 * ps, min(src.width, (x0 + vw) * ps), min(src.height, (y0 + vh) * ps))  # rounding
        out = src.resize((self.w, self.h), Image.LANCZOS, box=box)
        if self.cinema and bid in cinema.OUTDOOR | set(PLACES) and bid not in cinema.NO_GRADE:
            out = cinema.haze(out, 0.1 if blur else 0.06)           # the air between us and the background
        if len(self.bgs) > 24:
            self.bgs.clear()
        self.bgs[key] = (out, x0, y0, z)
        return self.bgs[key]

    WALK_S = 1.6     # seconds a walk in / walk out takes
    RUN_S = 0.75     # ... and a run in

    def lighting_at(self, sc, t):
        """The room's light at time t: the scene's lighting, changed by lines that switch the lights on / off.
        Returns (mode, seconds since the last switch)."""
        mode, since = getattr(sc, "lighting", "day") or "day", 99.0
        for ln in sc.lines:
            sw = getattr(ln, "lights", "")
            if sw and ln.start <= t:
                mode = "day" if sw == "on" else ("phone" if getattr(sc, "lighting", "") == "phone" else "dark")
                since = t - ln.start
        return mode, since

    def _light(self, sc, t, im, glows):
        mode, since = self.lighting_at(sc, t)
        if mode == "dim":                                  # lights low: a dim, cold room with dark corners
            dim = ImageChops.multiply(im, Image.new("RGB", im.size, (150, 156, 186)))
            return ImageChops.multiply(dim, _vignette(im.size))
        if mode == "snow":                                 # a cold night: a frosty tint and snow falling in front of everything
            w, h = im.size
            im = ImageChops.multiply(im, Image.new("RGB", im.size, (208, 218, 242)))
            d = ImageDraw.Draw(im, "RGBA")
            rnd = random.Random(7)
            for i in range(170):
                x0, y0, sp, r = rnd.random() * w, rnd.random() * h, 0.05 + rnd.random() * 0.12, 1.2 + rnd.random() * 3.2
                y = (y0 + t * sp * h) % (h + 20) - 10
                x = (x0 + math.sin(t * 1.3 + i) * 18 * self.k + t * 14 * self.k) % w
                rr = r * self.k * (1.6 if r > 3.6 else 1)
                d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(255, 255, 255, 150 + int(r * 25)))
            return im
        if mode in ("bw", "bw_mark"):                      # black and white (a shocked freeze, a flashback)
            im = ImageOps.autocontrast(ImageOps.grayscale(im), cutoff=1).convert("RGB")
            if mode == "bw_mark":                          # CCTV style: a red ring round each face, drawn in
                d = ImageDraw.Draw(im)
                _cctv_hud(d, im.size, t, self.k)
                u = min(1.0, since if since < 90 else (t - sc.start) / 0.35)
                for gx, gy, r, kind in glows:
                    if kind == "mark":
                        d.arc([gx - r, gy - r, gx + r, gy + r], -90, -90 + 360 * u, fill=(226, 30, 36),
                              width=max(2, round(r * 0.07)))
            return im
        if mode == "day":
            if since < 0.18:                               # the light just came on: a short flash
                return Image.blend(im, Image.new("RGB", im.size, (255, 255, 245)), 0.45 * (1 - since / 0.18))
            return im
        w, h = im.size
        q = 4                                              # light map at quarter size, smoothed when enlarged
        lm = Image.new("RGB", (w // q + 1, h // q + 1), (52, 58, 96))       # dark blue night
        d = ImageDraw.Draw(lm)
        for gx, gy, sc_, kind in glows:
            if (kind == "phone" and mode != "phone") or kind == "mark":
                continue
            flick = 1 + 0.04 * math.sin(t * 13)
            rings = ((520, (96, 112, 170)), (380, (150, 170, 230)), (240, (210, 225, 255)), (130, (255, 255, 255)))                 if kind == "phone" else ((380, (150, 110, 150)), (270, (230, 190, 220)), (190, (255, 255, 255)))
            for r, col in rings:
                rr = r * sc_ * flick / q
                d.ellipse([gx / q - rr, gy / q - rr, gx / q + rr, gy / q + rr], fill=col)
        lm = lm.filter(ImageFilter.GaussianBlur(28 * self.k / q * 4)).resize((w, h), Image.BILINEAR)
        return ImageChops.multiply(im, lm)

    def _walk(self, sc, cid, a, t):
        """None (not walking), "hidden" (not in the frame yet / any more) or (x, direction) while walking."""
        mine = self._acts(sc, cid)
        off = -330 if a["x"] < FW / 2 else FW + 330           # leave / enter on the nearer side of the frame
        for i, (start, _end, action, _em, _l, _sp) in enumerate(mine):
            if i + 1 < len(mine) and mine[i + 1][0] <= t and action in ("run_across", "chase", "fly_away"):
                continue                                      # came back for a later line
            dur = self.RUN_S if action in ("run_in", "run_out") else self.WALK_S * (0.8 if "ride" in action else 1.0)
            u = (t - start) / dur
            kind = "run" if action.startswith("run") else "ride" if action.startswith("ride") else "walk"
            if action == "appear" and u < 0 and i == 0:            # not there yet, then simply there
                return "hidden"
            if action in ("run_across", "chase"):                 # dashes across the whole screen, left to right
                u = (t - start - (0.3 if action == "chase" else 0.0)) / 1.3
                if u < 0:
                    if i == 0:
                        return "hidden"
                    continue
                if u >= 1:
                    return "hidden"
                return (-330 + (FW + 660) * u, 1, "dash")
            if action == "fly_away" and u >= 0 and t - start >= 1.15:   # thrown off the screen: gone
                return "hidden"
            if action == "sneak_in":
                u = (t - start) / 2.6
                if u < 0 and i == 0:
                    return "hidden"
                if 0 <= u < 1:
                    return (off + (a["x"] - off) * u, 1 if a["x"] > off else -1, "sneak")
            if action in ("walk_in", "run_in", "ride_in"):
                if u < 0 and i == 0:
                    return "hidden"
                if 0 <= u < 1:
                    e = 1 - (1 - u) ** 2                          # slow down when arriving
                    return (off + (a["x"] - off) * e, 1 if a["x"] > off else -1, kind)
            elif action in ("walk_out", "run_out", "ride_out"):
                if u >= 1:
                    return "hidden"
                if u >= 0:
                    e = u * u                                     # speed up when leaving
                    return (a["x"] + (off - a["x"]) * e, 1 if off > a["x"] else -1, kind)
        return None

    def _furniture_3d(self, im, sc, a, sp, lay, t, k):
        """Draw a 3D character's sofa or bed where it stands in a 3D room (behind everyone; when they are on it,
        their own picture brings it again, so they sit in it or lie under the blanket)."""
        from . import three_d
        if three_d.status():
            return
        cid = a["cid"]
        if self._sits(sc, cid):
            furn, home = dict(type="sofa"), a
        elif self._lies(sc, cid) and lay.get("type") in ("wide", "single"):
            home = self._lie_actor(a, sp, lay)
            furn = dict(type="bed", face=home["face"], call=any(m[2] == "bed_call" for m in self._acts(sc, cid)))
        else:
            return
        ppu = home["scale"] * k * three_d.UNIT * sp.get("height", 1.0)
        below = (FH - home["g"]) * k if home["g"] > FH * 0.9 else None
        ck = ("3dfurn", cid, furn["type"], furn.get("face"), furn.get("call"), round(ppu, 1), round(below) if below is not None else None)
        def make():
            r = three_d.sprite(sp["model"], "idle", "neutral", 0.0, 0.0, 0.0, 0.0, ppu, below, furn, True)
            return _trim(r[0], *r[1]) if r else r
        r = self.sprites.get(ck, make)
        if r:
            spr, (ax, ay) = r
            im.paste(spr, (round(home["x"] * k - ax), round(home["g"] * k - ay)), spr)

    def _sprite_3d(self, a, sp, action, emotion, speaking, still, mq, blink, tq, k, furn=None, vq=0.0, pil=False):
        """A 3D character's picture for this frame, or None (then a flat stand-in is drawn)."""
        from . import three_d
        msg = three_d.status()
        if msg:
            if msg not in self.warnings:
                self.warnings.append(msg)
            return None
        back = a["view"] == "back"
        rot = math.pi + 0.25 if back else (1.3 * a["travel"] if a.get("travel") else 0.42 * a["face"])
        if not back and not a.get("travel") and getattr(self, "_sc", None) is not None and len(self._sc.cast) == 1 \
                and action not in ("walk", "run", "walk_in", "walk_out", "run_in", "run_out"):
            rot = 0.0                              # alone in the scene: talking straight to the camera
        if not back and furn and furn.get("type") == "car":
            rot = 0.6                              # in the driver's seat, turned round to talk to us
        if not back and sp.get("vehicle") and getattr(self, "_bid", "") == road_side.BID:
            rot = 1.45                             # riding along the side-on road: seen from the side
            if action in ("idle", "talk", "explain", "ride_cycle"):
                action = "ride"                    # hands stay on the bars, wheels turning
        elif not back and not a.get("travel") and sp.get("pillion") and sp.get("vehicle"):
            rot = 0.8 * a["face"]                  # two on the bike: turned more side-on, so the one behind shows
        if back:
            action, tq, mq, blink = ("idle" if action in ("idle", "talk") else action), 0.0, 0.0, 0.0
        mouth = mq if speaking and not still else 0.0
        pmouth, pmood = 0.0, "happy"
        if pil and sp.get("pillion"):           # the pillion rider is the one talking: their lips move instead
            pmouth, pmood, mouth, vq, emotion = mouth, three_d.MOODS.get(emotion, "happy"), 0.0, 0.0, "happy"
            if action == "talk":
                action = "ride"
        ppu = a["scale"] * k * three_d.UNIT * sp.get("height", 1.0)
        below = (FH - a["g"]) * k if a["g"] > FH * 0.9 else None
        bike = None                         # on a motorbike: the 3D bike under them (and whoever rides pillion)
        if sp.get("vehicle") in ("bike", "scooter"):
            pl = sp.get("pillion")
            bike = dict(kind=sp["vehicle"], model=sp.get("vehicle_model"), color="#%02x%02x%02x" % tuple(sp.get("vehicle_color", (192, 57, 43))),
                        moving=action == "ride", pillion=pl["model"] if pl and pl.get("kind") == "3d" else None,
                        pmouth=pmouth, pmood=(pl or {}).get("pmood") or pmood, phug=bool(pl and pl.get("hug")),
                        look=-0.75 if getattr(self, "_bid", "") == road_side.BID else 0)
        held = self._held(self._sc, a["cid"], self._t) if getattr(self, "_sc", None) is not None else None
        if not back and getattr(self, "_sc", None) is not None and self._side_hugger(self._sc):
            rot = 0.0                              # a side hug: both facing us, like a photo
            if action in ("side_hug", "side_hug_r"):
                action = "side_hug" if a["face"] > 0 else "side_hug_r"   # the arm on the friend's side
        if action == "turn_away" and not back:
            rot = -1.15 * a["face"]                # sulking: turned away from them, arms crossed
        if held == "mic" and not speaking and self._mic_turn(self._sc, a["cid"], self._t):
            held = "mic_out"                    # an interviewer: the mic held out to whoever is answering
            rot = 1.05 * a["face"]                 # turned to them, the arm reaching across
        if held == "flowers" and len(self._sc.cast) >= 2 and action in ("idle", "talk", "explain", "look_around"):
            rot = 0.85 * a["face"]                 # proposing: turned to them, the rose held out
        ck = ("3d", a["cid"], round(rot, 2), round(ppu, 1), action, emotion, mouth, vq, round(blink, 1), tq, str(bike), held,
              round(below) if below is not None else None, furn and tuple(sorted(furn.items())))
        def make():
            r = three_d.sprite(sp["model"], action, emotion, tq, mouth, blink, rot, ppu, below, furn, bike=bike, vowel=vq,
                               held=held)
            return _trim(r[0], *r[1]) if r else r
        return self.sprites.get(ck, make)

    # ------------------------------------------------------------- frame
    def _cam_box(self, sc, segs, si, seg, lay, t):
        """The camera's crop of the composed frame at t: (box, x0, y0, w, h, seconds into the shot, roll)."""
        k = self.k
        a0, b0 = seg[0], seg[1]
        u = min(1.0, max(0.0, (t - a0) / max(0.5, b0 - a0)))
        u = u * u * (3 - 2 * u)
        dt = t - a0
        mv = seg[2].get("move", "static")
        W, H = self.w, self.h
        fx_, fy_ = W / 2, H * 0.56                       # what the camera looks at: the subject's face
        subj = seg[2].get("subj")
        act = next((a for a in lay["actors"] if a["cid"] == subj and not a.get("back")), None)
        if act is not None:
            hk = act["scale"] * self.specs[subj].get("height", 1.0)
            drop = SIT_DROP if self._seated(sc, subj, t) else 0
            if self._floor_at(sc, subj, t):
                drop = 420                               # sitting on the floor: the face is much lower
            elif self._squat_at(sc, subj, t):
                drop = 300                               # squatting: the face is lower too
            fx_ = act["x"] * k
            fy_ = (act["g"] - (870 - drop) * hk) * k
        rot, jx, jy, pan, low = 0.0, 0.0, 0.0, 0.0, 0.0
        if mv == "push_in":
            zoom = 1.0 + 0.24 * u
        elif mv == "pull_out":
            zoom = 1.24 - 0.22 * u
        elif mv == "punch_in":
            e = min(1.0, dt / 0.2)
            zoom = 1.0 + 0.22 * (1 - (1 - e) ** 3) + 0.03 * u
        elif mv == "crash":                              # a crash zoom: slammed in tight on the face, then creeping closer
            e = min(1.0, dt / 0.25)
            zoom = 1.0 + 0.9 * (1 - (1 - e) ** 3) + 0.12 * u
        elif mv == "punch_out":
            e = min(1.0, dt / 0.25)
            zoom = 1.25 - 0.23 * (1 - (1 - e) ** 3)
        elif mv == "dutch":
            rot = -6.5 * (0.5 + 0.5 * u)
            zoom = 1.05 + 0.1 * u
        elif mv == "low":
            rot, low = 3.0, 0.07
            zoom = 1.12 + 0.1 * u
        elif mv == "pan":
            zoom, pan = 1.2, -0.07 + 0.14 * u
        elif mv == "shake":
            zoom = 1.12 + 0.08 * u
        elif mv in ("arc", "arc_rev"):                   # orbit round the subject: slide sideways, roll a little
            sg = 1 if mv == "arc" else -1
            zoom, pan = 1.16 + 0.06 * u, sg * (-0.06 + 0.12 * u)
            rot = sg * (-2.2 + 4.4 * u)
        elif mv in ("crane_up", "crane_down"):           # the camera rises (or sinks) while easing in
            sg = 1 if mv == "crane_down" else -1
            zoom, low = 1.14 + 0.08 * u, sg * (-0.05 + 0.1 * u)
        elif mv == "tilt_up":                            # starts low on the body, tilts up to the face
            zoom, low = 1.22, 0.12 * (1 - u)
        elif mv == "dolly":                              # a slow forward move with a hint of sideways drift
            zoom, pan = 1.04 + 0.2 * u, 0.03 * math.sin(u * math.pi)
        elif mv == "roll":                               # a dreamy roll from one tilt to the other
            zoom, rot = 1.1, -4 + 8 * u
        elif mv == "descend":                            # from the rooftops down to the street, settling on the face
            ed = min(1.0, dt / max(2.5, 0.9 * (b0 - a0)))
            ed = ed * ed * (3 - 2 * ed)
            zoom = 2.3 - 0.8 * ed
        else:                                            # static: a slow drift (never completely still)
            zoom = 1.0 + 0.06 * u
            jx += k * 10 * math.sin(t * 0.5)
            zoom = 1.0 + 0.045 * u
            if self._stick_scene(sc) and sc is self._last_scene() and si == len(segs) - 1:
                zoom = 1.0 + 0.16 * u                    # the punchline: push in
        if mv in ("shake",) or (mv == "crash" and dt < 0.7):
            amp = 10 * k * (1.0 if mv == "shake" else 0.8 * (1 - dt / 0.7))
            jx = amp * (math.sin(t * 47) + 0.6 * math.sin(t * 83 + 1))
            jy = amp * (math.sin(t * 59 + 2) + 0.5 * math.sin(t * 97))
        if self.beats:                                   # on the beat: a zoom bump; a kick of shake on strong beats
            zoom *= 1 + 0.045 * self.beat_pulse(t)
            sp_ = self.beat_pulse(t, True)
            jx += k * 14 * sp_ * math.sin(t * 61)
            jy += k * 10 * sp_ * math.sin(t * 53 + 1)
        if self.cinema and not self._stick_scene(sc):      # a gentle handheld sway
            zoom = max(zoom, 1.03)
            jx += k * (6 * math.sin(t * 0.83) + 3 * math.sin(t * 1.9 + 1.0))
            jy += k * (4 * math.sin(t * 0.67 + 2.0) + 2 * math.sin(t * 1.6))
        wide_group = lay.get("type") == "wide" and len(lay["actors"]) > 1
        face_zoom = mv in ("push_in", "pull_out", "punch_in", "punch_out", "crash") and seg[2].get("face_zoom", True)
        if wide_group and face_zoom and act is not None:  # a zoom in a group shot: in onto (or out from) the face
            zoom = 1.0 + (zoom - 1.0) * 1.9
        elif wide_group:                                 # a group shot: move gently and keep everyone in the frame
            zoom = 1.0 + (zoom - 1.0) * 0.35
            fx_, fy_ = W / 2, H * 0.56
        cw, ch = W / zoom, H / zoom
        f = min(1.0, max(0.0, (zoom - 1.0) / 0.3)) * 0.9  # the closer in, the more the face is centred
        cx = W / 2 + (fx_ - W / 2) * f + pan * W + jx
        cy = H * 0.56 + (fy_ - H * 0.56) * f * 0.8 + low * H + jy
        if mv == "descend":                              # starts with the top of the frame on the rooftops and sky
            cy = (ch * 0.42) * (1 - ed) + cy * ed
            cx = W / 2 + (cx - W / 2) * ed
        if mv == "crash" and act is not None and not wide_group:   # the face itself in the middle of the frame
            cy = H * 0.56 + (fy_ - H * 0.56) * min(1.0, (zoom - 1.0) / 0.5) + jy
        x0b = min(max(0.0, cx - cw / 2), W - cw)
        y0b = min(max(0.0, cy - ch * (0.5 - 0.12 * f)), H - ch)       # zoomed in: room above the head
        box = (x0b, y0b, x0b + cw, y0b + ch)
        return box, x0b, y0b, cw, ch, dt, rot

    def frame(self, sc, t: float) -> Image.Image:
        segs = self.segments(sc)
        si = next((i for i, s in enumerate(segs) if s[0] <= t < s[1]), 0 if t < segs[0][0] else len(segs) - 1)
        seg = segs[si]
        lkey = ("lay", id(sc), 0 if self.one_take else si)
        if lkey not in self.segs:
            self.segs[lkey] = self.layout(sc, (segs[0] if self.one_take else seg)[2])
        lay = self.segs[lkey]
        bid = sc.bg
        flat_bg = bid in FLAT_BACKGROUNDS
        base, x0, y0, z = self._bg_image(bid, lay["bg"])
        self._bid, self._sc, self._t = bid, sc, t
        if bid == road_side.BID:                 # riding along: the road slides past
            moving = any(self.specs.get(c, {}).get("vehicle") for c in sc.cast) or \
                any(getattr(l, "action", "") in ("ride", "ride_cycle") for l in sc.lines)
            base = road_side.view(self.k * 1.3, GROUND["flat"], FW, FH, t, z, self.w, self.h, moving)
        im = base.copy()
        cam = None
        if bid in mohalla.BIDS and not self.one_take:          # 2.5D: each layer moves its own amount with the camera
            bg_ = lay["bg"]
            ly = getattr(self, "_mohl", {}).get((bid, round(bg_[0]), bg_[1], bg_[2], bg_[3] if len(bg_) > 3 else None))
            if ly is not None:
                cam = self._cam_box(sc, segs, si, seg, lay, t)[0]
                im = mohalla.warp(ly["far"], cam, "far", self.w, self.h)
                m_ = mohalla.warp(ly["mid"], cam, "mid", self.w, self.h)
                im.paste(m_, (0, 0), m_)
                im.paste(ly["near"], (0, 0), ly["near"])
        k = self.k
        blur = lay["bg"][2]
        d = ImageDraw.Draw(im)

        def to_px(X, Y):
            return ((X - x0) * z * k, (Y - y0) * z * k)

        kst = kitchen.state_at(self.kev, t) if bid == "flat_kitchen" else None
        if bid in REALMS:
            animate_realm(im, bid, t, x0, y0, z, k, panorama(bid, k)[2], blur)
        elif bid in PLACES:
            animate_place(im, bid, t, x0, y0, z, k, panorama(bid, k)[2], blur, kadhai=kst is not None,
                          door=self._door_state(sc, t) if bid == "flat_bathroom" else None)
            if kst is not None:
                kitchen.draw(im, kst, t, x0, y0, z, k)
        elif bid in ROOMS_3D:
            pass
        elif flat_bg:
            vw = FW / z
            # birds
            for j in range(3):
                bx = x0 - 100 + ((t * 38 + j * 70 + _h(bid) % 300) % (vw + 260))
                by = 330 + j * 22 + 10 * math.sin(t * 1.3 + j)
                flap = math.sin(t * 9 + j * 1.7)
                px, py = to_px(bx, by)
                ws = 22 * z * k
                d.line([(px - ws, py - ws * 0.5 * flap), (px, py), (px + ws, py - ws * 0.5 * flap)],
                       fill=(30, 30, 40) if bid != "flat_city_night" else (200, 200, 220), width=max(1, round(3.5 * z * k)))
            # cars (street only)
            if bid != "flat_park" and bid not in mohalla.BIDS:
                for j, (col, spd, lane) in enumerate((((214, 58, 50), 300, 1478), ((60, 120, 210), -360, 1560))):
                    span = vw + 700
                    off = (t * abs(spd) + j * span * 0.5 + 200) % (span + 900)
                    if off > span:
                        continue
                    cx = x0 - 350 + off if spd > 0 else x0 + vw + 350 - off
                    s_q = round(z * k * 100 * (1.0 if j == 0 else 1.08))
                    spr = car_sprite(col, s_q, blur, spd < 0)
                    px, py = to_px(cx - 130, lane - 120 * (1.08 if j else 1.0))
                    im.paste(spr, (round(px), round(py)), spr)

        bst, bag_px = None, None
        if self._bag_scene(sc):                  # the mystery bag lies on the floor
            bst = bag.state_at(self.bagplan[id(sc)], t)
            if bst:
                bag_px = to_px(self._bag_x(sc), lay["ground"])
                bag.draw_bag(im, bag_px[0], bag_px[1], z * k, bst[0], bst[1])
        if self.cinema and bid in PASSERS and lay.get("type") in ("wide", "single"):
            self._passersby(im, bid, t, x0, y0, z, k, lay["ground"], blur)
        line = next((l for l in sc.lines if l.start <= t < l.end), None)
        room3d = bid in INDOOR_3D
        group_seat = bid in CHARPAI_BGS and any(self.chars[q["cid"]].get("injured") for q in lay["actors"])
        if group_seat:                           # the guests share one long charpai (the patient has his own)
            gs = [q for q in lay["actors"] if not q.get("back") and self._sits(sc, q["cid"])
                  and not self.chars[q["cid"]].get("injured") and self.specs[q["cid"]]["kind"] in ("human", "stick", "3d")]
            if gs:
                u_ = min(q["scale"] for q in gs) * k
                xs_ = [q["x"] * k for q in gs]
                hw_units = (max(xs_) - min(xs_)) / 2 / u_ + SOFA_HW * 0.7
                draw_charpai(im, (max(xs_) + min(xs_)) / 2, max(q["g"] for q in gs) * k, u_, width=hw_units / (SOFA_HW * 1.35))
                for q in gs:
                    q["_chair"] = (u_, 1.0)
        for a in lay["actors"]:                  # a sofa under everyone who sits in this scene
            sp_ = self.specs[a["cid"]]
            if group_seat and not self.chars[a["cid"]].get("injured"):
                continue
            if room3d and sp_["kind"] == "3d" and not a.get("back"):
                self._furniture_3d(im, sc, a, sp_, lay, t, k)        # their 3D sofa or bed, in its place
                continue
            if sp_["kind"] in ("human", "stick", "3d") and not a.get("back") and self._sits(sc, a["cid"]):
                u = a["scale"] * k * sp_.get("height", 1.0)
                seat = draw_office_chair if bid in OFFICE_BGS else draw_charpai if bid in CHARPAI_BGS else draw_ledge if bid in LEDGE_BGS \
                    else draw_tubewell if bid in TUBEWELL_BGS \
                    else draw_log if bid in cinema.OUTDOOR | LOG_BGS \
                    else draw_dining_chair if bid in DINING_BGS else (draw_car_seat if not places_more.car_picture_file() else (lambda *q, **kw: None)) if bid in CAR_BGS else draw_sofa
                seat(im, a["x"] * k, a["g"] * k, u * 1.04 * sp_.get("build", 1.0) ** 0.25,
                     width=(0.8 if group_seat else 1.0) * max(1.0, sp_.get("build", 1.0) ** 0.8))
                a["_chair"] = (u * 1.04 * sp_.get("build", 1.0) ** 0.25, max(1.0, sp_.get("build", 1.0) ** 0.8))
        glows = []                               # faces lit by a phone screen (for the dark lighting)
        figs = []                                # waist heights of the 3D people (for the rooftop parapet)
        hug_hand = None                          # the hugger's picture: the hand goes back on top of the friend
        for a in lay["actors"]:
            cid = a["cid"]
            if a.get("slide"):                    # moving from one place in the frame to another
                s0, sd, frm = a["slide"]
                u = min(1.0, max(0.0, (t - s0) / sd))
                e = u * u * (3 - 2 * u)
                a = dict(a, **{key: frm[key] + (a[key] - frm[key]) * e for key in frm})
            sp = self.specs[cid]
            speaking = bool(line and line.char == cid)
            mine = self._acts(sc, cid)
            now = next((m for m in mine if m[0] <= t < m[1]), None)       # acting right now (own line or meanwhile)
            recent = next((m for m in reversed(mine) if m[0] <= t), mine[0] if mine else None)
            if now is not None:
                action, emotion = now[2], now[3]
                t_act = t - now[0]
                key = now[4].text + cid
            elif recent is None:
                action, emotion, t_act, key = "idle", "neutral", t - sc.start, cid
            else:
                action = recent[2] if recent[2] in FLAT_PERSIST else "idle"
                emotion = recent[3] if recent[3] in KEEP_EMOTION or recent[2] == "look_camera" else "neutral"
                t_act, key = t - sc.start, cid
            if action in ("step_back", "lower_jug") + tuple(stick.STAYS) and now is None:
                t_act = 9.0                            # stays stepped back / jug down
            walk = self._walk(sc, cid, a, t)          # walking in or out of the frame
            if walk == "hidden":
                continue
            if walk:
                a = dict(a, x=walk[0], face=walk[1], travel=walk[1])
                action = {"ride": "ride", "dash": "cartoon_run", "sneak": "tiptoe"}.get(walk[2], "walk")
                t_act = (t - sc.start) * (2.2 if walk[2] == "run" else 1.0)
            elif action in ("walk_in", "walk_out", "appear", "run_in", "run_out", "ride_out", "sneak_in"):
                action = "talk" if speaking else "idle"
            elif action == "ride_in":                  # arrived on the cycle: stands with it
                action = "ride_cycle" if sp.get("vehicle") else ("talk" if speaking else "idle")   # a motorbike: stays on
            mv = self._moved_x(sc, cid, a, lay, x0, z, t)       # walked up to the stove / to someone
            if mv is not None and not walk:
                a = dict(a, x=mv[0], face=mv[1])
            if action in ("lie_sleep", "wake_jolt") and not walk and lay.get("type") in ("wide", "single"):
                a = self._lie_actor(a, sp, lay)
            reach_down = action in stick.TWO_PERSON and any(  # poking / shaking someone asleep on the floor
                self._sleeping(sc, o["cid"], t) for o in lay["actors"] if o["cid"] != cid)
            still = speaking and line.action == "idle"
            mouth = line.clip.mouth_at(t - line.start) if speaking and not still else 0.0
            if not speaking:
                still = False
            phase = (_h(cid) % 100) / 30
            blink = blink_amount(t, phase)
            # quantize so repeated drawings come from the cache
            mq = round(mouth * 6) / 6
            vq = round(line.clip.shape_at(t - line.start) * 2) / 2 if speaking and not still and mq > 0 else 0.0
            fq = 15 if speaking or action in SMOOTH_ACTIONS or sp["kind"] == "stick" else 6
            tq = round(t_act * fq) / fq
            if sp["kind"] == "3d":                  # real 3D model, rendered by the hidden browser
                furn = None                           # in a 3D room: the sofa or bed they are on right now
                if bid in INDOOR_3D and not walk and not a.get("back"):
                    if self._seated(sc, cid, t) and mv is None:
                        furn = dict(type="sofa")
                    elif action in self.LIE_ACTIONS:
                        furn = dict(type="bed", face=a["face"], call=action == "bed_call")
                elif bid in CAR_BGS and not walk and not a.get("back") and self._seated(sc, cid, t):
                    furn = dict(type="car")               # on the drawn car seat: no stool under the hips
                elif not walk and not a.get("back") and mv is None and action not in self.LIE_ACTIONS \
                        and self._seated(sc, cid, t) and (action not in SIT_ACTIONS or bid in cinema.OUTDOOR | LOG_BGS | LEDGE_BGS | CHARPAI_BGS):
                    furn = dict(type="seat")              # stays on the flat seat while talking, laughing, ...
                    if bid in cinema.OUTDOOR | LOG_BGS | LEDGE_BGS | CHARPAI_BGS:
                        furn["bare"] = True               # straight on the log: no block under the hips
                if action in ("walk", "idle", "talk") and self._held(sc, cid, t) == "cigarette":
                    action = "walk_smoke" if action == "walk" else "smoke"      # a cigarette in hand all along
                spr3 = self._sprite_3d(a, sp, action, emotion, speaking, still, mq, blink, tq, k, furn, vq,
                                       pil=bool(speaking and line is not None and getattr(line, "pillion", False)))
                if spr3 is not None:
                    spr, (ax, ay) = spr3
                    im.paste(spr, (round(a["x"] * k - ax), round(a["g"] * k - ay)), spr)
                    if bid in CAR_BGS and places_more.car_picture_file():    # the console in front of the driver's legs
                        poly = places_more.car_front_units()
                        mk = Image.new("L", im.size, 0)
                        ImageDraw.Draw(mk).polygon([to_px(X, Y) for X, Y in poly], fill=255)
                        im.paste(base, (0, 0), mk)
                    if bid in CAR_BGS and a.get("_chair") and self._seated(sc, cid, t) and not a.get("back") \
                            and not places_more.car_picture_file():
                        draw_car_front(im, a["x"] * k, a["g"] * k, a["_chair"][0])   # the steering wheel
                    if a.get("hug"):
                        hug_hand = (spr, round(a["x"] * k - ax), round(a["g"] * k - ay), a["x"] * k)
                    elif hug_hand is not None and a.get("hugged"):
                        self._hand_over(im, hug_hand, spr, round(a["x"] * k - ax), round(a["g"] * k - ay), a["x"] * k)
                        hug_hand = None
                    if bid in ("flat_rooftop_day", "flat_court"):          # where the parapet / rail goes in front
                        fb = spr.getchannel("A").getbbox()
                        if fb:
                            top_ = round(a["g"] * k - ay) + fb[1]          # (close-ups crop the legs: use the feet)
                            figs.append(top_ + 0.5 * (a["g"] * k - top_))
                    if getattr(sc, "lighting", "") == "bw_mark":          # caught on camera: ring the face
                        al = spr.getchannel("A")
                        bb = al.getbbox()
                        if bb:
                            hh = bb[3] - bb[1]                         # the head: the top of the figure (not
                            hb = al.crop((0, bb[1], al.width, bb[1] + round(0.2 * hh))).getbbox()   # its shadow)
                            hx = (hb[0] + hb[2]) / 2 if hb else (bb[0] + bb[2]) / 2
                            glows.append((round(a["x"] * k - ax) + hx,
                                          round(a["g"] * k - ay) + bb[1] + 0.12 * hh, 0.17 * hh, "mark"))
                    if action in PHONE_ACTIONS:
                        glows.append((a["x"] * k, (a["g"] - 1.45 * three_d_unit()) * k, a["scale"] * k, "phone"))
                    continue
                sp = sp["fallback"]
            if sp["kind"] in ("human", "brain", "stick"):
                pose = pose_for(action, emotion, tq, speaking, key)
                if sp["kind"] == "human" and not walk and self._seated(sc, cid, t):
                    pose["sit"] = True             # stays on the sofa while talking, gesturing or listening
            else:
                pose = dict(dy=0.0, walk=tq if action == "walk" else 0.0)
            eff = ""                                   # the line's cartoon effect (dizzy stars, "!", hearts...)
            if now is not None and getattr(now[4], "effect", "") and (now[5] or now[4].char not in sc.cast):
                eff = now[4].effect
                if sp["kind"] in ("human", "stick"):
                    pose["fx"] = set(pose.get("fx", ())) | {eff}
                    if eff == "tipsy":           # swaying slowly, the head lolling
                        pose["dx"] = pose.get("dx", 0.0) + 14 * math.sin(t * 1.3)
                        pose["head_dx"] = pose.get("head_dx", 0.0) + 12 * math.sin(t * 1.1 + 1)
            held = self._held(sc, cid, t) if sp["kind"] in ("human", "stick") else None
            if reach_down and sp["kind"] in ("human", "stick"):     # bend down to the one on the floor
                pose["crouch"] = 0.55
                pose["rot"], pose["piv"] = -12, -20
                pose["R"] = ("ik", 250 + pose["dx"] * 1.5, -330)
                if action == "shake_awake":
                    pose["L"] = ("ik", -150 - pose["dx"], -300)
                pose["dx"] = 0.0
            if held:                                   # something they carry (a line's "prop")
                hold_prop(pose, held, action)
            blend = None
            if sp["kind"] == "stick" and not walk and not a.get("back"):   # ease from the last pose (0.18 s)
                blend = self._ease(sc, cid, mine, now, recent, t, pose, key)
            if sp["kind"] == "human" and not a.get("back"):   # people turn toward who they talk to (3/4 view)
                if walk and lay.get("type") in ("wide", "single"):
                    a = dict(a, view="side")                      # walking: seen from the side
                elif action not in ("look_camera",):
                    pose["turn"] = {"close": 0.3, "ots": 0.5}.get(lay.get("type"), 0.55)
            if sp["kind"] == "dog" and lay.get("type") in ("single", "close") and not walk:
                a = dict(a, view="front", x=540)                  # a shot on the dog: it faces us
            elif sp["kind"] == "dog" and (walk or action == "walk"):
                a = dict(a, view="side")                          # walking: seen from the side
            if a.get("back"):                    # big foreground back: hardly moves, so it is drawn once
                tq, mq, blink = (round(t_act * 6) / 6 if sp["kind"] not in ("human", "stick") else 0.0), 0.0, 0.0
                if sp["kind"] in ("human", "stick"):
                    pose = pose_for("rest" if action in ("idle", "talk") else action, "neutral", 0.0, False, key)
                    pose["dy"] = 0.0
            scale_px = a["scale"] * k
            ck = (cid, a["view"], a["face"], round(scale_px, 3), action, emotion, mq, round(blink, 1), tq, speaking, key,
                  held, eff, reach_down, blend, pose.get("turn", 0.0), bool(pose.get("sit")))
            below = (FH - a["g"]) * k
            rim = self.cinema and not self._stick_scene(sc) and bid not in cinema.NO_GRADE
            spr, (ax, ay) = self.sprites.get(ck, lambda: render_sprite(sp, a["view"], a["face"], scale_px, pose,
                                                                     emotion, mq, blink, tq, speaking, below, rim))
            fx, fy = a["x"] * k, a["g"] * k
            rot = pose.get("rot", 0.0)
            if rot and not pose.get("move"):          # lying down: keep the head and the feet inside the frame
                hk = scale_px * sp.get("height", 1.0)
                sr = math.sin(math.radians(rot)) * a["face"]
                ends = (fx - 590 * sr * hk, fx + 450 * sr * hk)
                lo, hi = 0.05 * self.w, 0.95 * self.w
                if min(ends) < lo:
                    fx += lo - min(ends)
                elif max(ends) > hi:
                    fx -= max(ends) - hi
            if action in ("lie_sleep", "wake_jolt") and bid in ("flat_bedroom", "flat_home") and not walk:
                hk_ = scale_px * sp.get("height", 1.0)   # asleep indoors: a mattress and a pillow under them
                d_ = ImageDraw.Draw(im)
                x0m, x1m = min(fx - 1150 * hk_, fx + 1150 * hk_), max(fx - 1150 * hk_, fx + 1150 * hk_)
                d_.rounded_rectangle([x0m, fy - 210 * hk_, x1m, fy + 70 * hk_], radius=40 * hk_, fill=(120, 140, 200),
                                     outline=OUT, width=max(1, round(5 * hk_)))
                d_.rounded_rectangle([x0m + 20 * hk_, fy - 240 * hk_, x1m - 20 * hk_, fy - 150 * hk_], radius=40 * hk_,
                                     fill=(236, 236, 246), outline=OUT, width=max(1, round(4 * hk_)))
                hx_ = fx - a["face"] * 960 * hk_ * -1
                d_.ellipse([hx_ - 190 * hk_, fy - 330 * hk_, hx_ + 190 * hk_, fy - 150 * hk_], fill=(250, 250, 250),
                           outline=OUT, width=max(1, round(4 * hk_)))
            if a["g"] < FH and not pose.get("cloud"):   # feet in the frame: soft shadow on the ground
                wpx = round((300 if sp["kind"] in ("human", "stick") else 360) * scale_px)
                sh = _shadow(wpx, max(2, round(wpx * 0.12)))
                im.paste(sh, (round(fx - sh.width / 2), round(fy - sh.height / 2)), sh)
            if action == "slip_fall" and t_act < 3 and not sp.get("vehicle"):  # the banana peel that did it
                stick.draw_peel(im, fx, fy, scale_px * sp.get("height", 1.0), a["face"], t_act)
            if eff == "alarm":                        # a ringing alarm clock beside them (by the head when lying)
                hk = scale_px * sp.get("height", 1.0)
                lying = abs(math.sin(math.radians(pose.get("rot", 0.0)))) > 0.7
                sr = math.sin(math.radians(pose.get("rot", 0.0))) * a["face"]
                ax_ = fx - 590 * sr * hk - (130 if sr > 0 else -130) * hk if lying else fx - a["face"] * 300 * hk
                ax_ = min(max(ax_, 90 * hk), self.w - 90 * hk)
                stick.draw_alarm(im, ax_, fy, hk, t)
            if action == "invisible_wall" and 0.42 < t_act < 1.5:     # the invisible wall shows for a moment
                hk = scale_px * sp.get("height", 1.0)
                stick.draw_glass(im, fx + a["face"] * (180 + 70) * hk, fy, hk, (t_act - 0.42) / 1.08)
            if action == "crash_wall":               # the wall they run into
                hk = scale_px * sp.get("height", 1.0)
                stick.draw_wall(im, fx + a["face"] * 330 * hk, fy, hk, a["face"])
            if pose.get("move"):                     # thrown off the screen / running at a wall
                hk = scale_px * sp.get("height", 1.0)
                fx += a["face"] * pose["move"][0] * hk
                fy += pose["move"][1] * hk
            im.paste(spr, (round(fx - ax), round(fy - ay)), spr)
            if a.get("_chair") and bid not in OFFICE_BGS | DINING_BGS | LOG_BGS and bid not in cinema.OUTDOOR and self._seated(sc, cid, t) and not walk:
                draw_sofa_front(im, a["x"] * k, a["g"] * k, *a["_chair"])      # the chair's arms, over the sitter
            if bid in OFFICE_BGS and sp["kind"] == "human" and self._sits(sc, cid) and self._seated(sc, cid, t):
                draw_desk(im, fx, fy, scale_px * sp.get("height", 1.0))      # behind a desk in the office
            if action in PHONE_ACTIONS and sp.get("kind") in ("human", "stick"):
                glows.append((fx, fy - (900 - 120) * a["scale"] * k * sp.get("height", 1.0), a["scale"] * k, "phone"))
            if sp.get("kind") == "brain":                   # the inner voice glows on its own in the dark
                glows.append((fx, fy - 830 * a["scale"] * k, a["scale"] * k, "self"))

        if bst and bst[0] == "photo":            # the photo flies out of the bag and is held up big
            inview = bag_px if bag_px and 0 <= bag_px[0] <= self.w else None
            bag.draw_photo(im, (inview[0], inview[1] - 120 * z * k) if inview else None, bst[1], t)
        if bid in mohalla.BIDS and cam is not None:      # the bunting and the things right in front of the camera
            fr_ = mohalla.warp(mohalla.front(bid, self.w, self.h), cam, "front", self.w, self.h)
            im.paste(fr_, (0, 0), fr_)
        elif self.cinema and bid in cinema.OUTDOOR and lay.get("type") in ("wide", "single", "ots", "close") \
                and not self._stick_scene(sc):           # out-of-focus grass right in front of the camera
            h_ = _h(bid, round(seg[0], 2))
            cinema.foreground(im, h_ % 97, (-1, 1, 0, -1)[h_ % 4])
        if bid in ("flat_rooftop_chill", "flat_wine_shop", "flat_moon_field") and lay.get("type") == "wide":
            _floor_snacks(im, self.w, self.h, True)
        if bid == "flat_rooftop_day":            # the rooftop's parapet wall, in front of them up to the waist
            _parapet(im, self.w, self.h, min(figs) if figs else self.h * 0.78, k)
        if bid == "flat_court":                  # the witness box's wooden rail and microphone
            _witness_box(im, self.w, self.h, min(figs) if figs else self.h * 0.78, k)
        if bid == "flat_restaurant" and lay.get("type") in ("wide", "single"):   # the dinner table in front
            _dining_table(im, self.w, self.h, lay.get("type") == "wide")
        if getattr(sc, "table", "") == "feast" and lay.get("type") in ("wide", "single"):
            guests = [q for q in lay["actors"] if not q.get("back") and self._sits(sc, q["cid"])
                      and not self.chars[q["cid"]].get("injured")]
            if guests:                           # the guests' spread on a low table in front of them
                fh = max(900 * q["scale"] * k * self.specs[q["cid"]].get("height", 1.0) for q in guests)
                gx = sum(q["x"] for q in guests) / len(guests) * k
                _feast_table(im, self.w, self.h, gx, fh / 1500 * (1 + 0.25 * (len(guests) - 1)), max(q["g"] for q in guests) * k - fh * 0.2)
        if getattr(sc, "table", "") == "medicine" and lay.get("type") in ("wide", "single", "close"):
            sitter = next((q for q in lay["actors"] if not q.get("back") and self._sits(sc, q["cid"])), None)
            if sitter:                           # the medicines on a low table in front of the injured friend
                fig_h = 900 * sitter["scale"] * k * self.specs[sitter["cid"]].get("height", 1.0)
                _medicine_table(im, self.w, self.h, sitter["x"] * k + sitter.get("face", 1) * fig_h * 0.12, fig_h / 1500,
                                top=sitter["g"] * k - fig_h * 0.26)
        if bid == "flat_home_party" and lay.get("type") in ("wide", "close"):   # coffee table + speaker in front
            _party_table(im, self.w, self.h, t, lay.get("type") == "wide", self.beat_pulse(t) if self.beats else None)
        if bid == "flat_home_party":
            im = im.convert("RGBA") if im.mode != "RGBA" else im
            _party_fx(im, self.w, self.h, t, self.beat_pulse(t) if self.beats else None)
            im = im.convert("RGB")
        if bid == "flat_kitchen_fridge":         # looking out from inside the fridge: its walls frame the shot
            im = im.convert("RGBA") if im.mode != "RGBA" else im
            _fridge_frame(im, self.w, self.h, t, self._fridge_door(sc, t))
            im = im.convert("RGB")
        if bid != "flat_bathroom":               # a door swinging open on "door_open": seen through the doorway
            dl = next((l for l in sc.lines if getattr(l, "sound_id", "") == "door_open" and l.start <= t < l.end), None)
            if dl is not None:
                _doorway(im, self.w, self.h, min(1.0, max(0.0, (t - dl.start - 0.1) / min(1.8, max(0.6, (dl.end - dl.start) * 0.7)))) ** 1.3)   # creaking open (quicker on a short line)
        im = self._light(sc, t, im, glows)
        if kst is not None:
            im = kitchen.glow(im, kst, t, x0, y0, z, k)
        if self.cinema and bid not in cinema.NO_GRADE and not self._stick_scene(sc):
            im = cinema.grade(im, t, bid in cinema.OUTDOOR)   # warm colour, sun glow, rays, dust, vignette, grain

        # the camera inside the shot: a move (zoom in or out, snap zoom, tilt, low angle, pan, shake) or a slow drift
        if self.one_take:                                # one take: glide between framings on each speaker's face
            W, H = self.w, self.h

            def framing(sg, tt):
                subj_ = sg[2].get("subj")
                act_ = next((q for q in lay["actors"] if q["cid"] == subj_ and not q.get("back")), None)
                if sg[2].get("move") not in ("push_in", "punch_in", "crash") or act_ is None:
                    return 1.0, W / 2, H * 0.56
                hk_ = act_["scale"] * self.specs[subj_].get("height", 1.0)
                drop_ = SIT_DROP if self._seated(sc, subj_, tt) else 0
                zm_ = 1.95 if sg[2].get("move") == "crash" else 1.55   # a crash zoom: tight on the face
                return zm_, act_["x"] * k, (act_["g"] - (870 - drop_) * hk_) * k

            def box_of(zm, fx2, fy2):
                cw_, ch_ = W / zm, H / zm
                f_ = min(1.0, max(0.0, (zm - 1.0) / 0.3)) * 0.9
                cx_ = W / 2 + (fx2 - W / 2) * f_
                cy_ = H * 0.56 + (fy2 - H * 0.56) * f_ * 0.8
                bx = min(max(0.0, cx_ - cw_ / 2), W - cw_)
                by = min(max(0.0, cy_ - ch_ * (0.5 - 0.12 * f_)), H - ch_)
                return (bx, by, bx + cw_, by + ch_)
            zc, fxc, fyc = framing(seg, t)
            zc += 0.06 * min(1.0, (t - seg[0]) / max(0.5, seg[1] - seg[0]))        # a slow creep in while they talk
            cur = box_of(zc, fxc, fyc)
            if si > 0:
                e_ = min(1.0, (t - seg[0]) / 0.7)
                e_ = e_ * e_ * (3 - 2 * e_)
                pz, pfx, pfy = framing(segs[si - 1], seg[0])
                prev = box_of(pz + 0.06, pfx, pfy)
                cur = tuple(p_ + (c_ - p_) * e_ for p_, c_ in zip(prev, cur))
            return im.resize((self.w, self.h), Image.BILINEAR, box=cur)
        box, x0b, y0b, cw, ch, dt, rot = self._cam_box(sc, segs, si, seg, lay, t)
        W, H = self.w, self.h
        if si > 0 and dt < WHIP_S and self.cinema and self.whip and not self._stick_scene(sc) and \
                segs[si - 1][2].get("move") not in ("static", None):         # whip pan into the new shot
            e = 1 - dt / WHIP_S
            sgn = 1 if si % 2 else -1
            frames_ = []
            for q in range(4):
                off = sgn * e * (0.12 + 0.05 * q) * W
                bx0 = min(max(0.0, x0b + off), W - cw)
                frames_.append(im.resize((self.w, self.h), Image.BILINEAR, box=(bx0, y0b, bx0 + cw, y0b + ch)))
            out_ = frames_[0]
            for q, fr in enumerate(frames_[1:], 2):
                out_ = Image.blend(out_, fr, 1 / q)
            return out_
        if rot:                                          # tilt the framed shot about its centre, then crop in just
            fr = im.resize((self.w, self.h), Image.BILINEAR, box=box)   # enough that no corner is ever empty
            fr = fr.rotate(rot, resample=Image.BILINEAR, center=(W / 2, H / 2))
            ar = math.radians(abs(rot))
            sr = math.cos(ar) + max(H / W, W / H) * math.sin(ar) + 0.01
            cw2, ch2 = W / sr, H / sr
            return fr.resize((self.w, self.h), Image.BILINEAR,
                             box=((W - cw2) / 2, (H - ch2) / 2, (W + cw2) / 2, (H + ch2) / 2))
        return im.resize((self.w, self.h), Image.BILINEAR, box=box)
