"""The 3D characters (old man, young man, young woman, Riya, Chintu).

They are real Three.js models (studio/web3d/chars.js, built like their preview pages). A hidden browser (Microsoft
Edge or Google Chrome, driven by the `playwright` package) poses each one for a video frame and renders it to a
transparent picture, which the flat-style composer pastes into the scene.

One background thread owns the browser, so video renders and preview stills from any thread can share it.
If no browser can be started, sprite() returns None and the caller draws a flat stand-in instead.
"""
from __future__ import annotations

import atexit
import base64
import io
import queue
import threading
from concurrent.futures import Future
from pathlib import Path

from PIL import Image, ImageEnhance

STAGE = Path(__file__).resolve().parent / "web3d" / "stage.html"
# Characters made in other apps (Ready Player Me avatars and other rigged .glb files), one file per model:
# assets/models/<model>.glb. They are kept local (not in the public repo). GLB_HEIGHT: their height in 3D units.
MODELS = Path(__file__).resolve().parents[1] / "assets" / "models"
# Our own characters built in Blender by tools/blender/*.py (kept in the repo): assets/built/<model>.glb
BUILT = Path(__file__).resolve().parents[1] / "assets" / "built"
GLB_HEIGHT: dict = {"rahul_hq": 1.673, "riya_hq": 1.673}


def model_file(model: str):
    """The .glb file for a model name (its outfit colour after '@' aside), or None for the built-in characters."""
    base = model.split("@")[0].split("+")[0]
    for d in (MODELS, BUILT):
        if (d / f"{base}.glb").exists():
            return d / f"{base}.glb"
    return None
# A motorbike made in another app, used in place of the built one when the file is there (kept local too).
# gripDy/gripIn: nudge the found handlebar grips up / inward (the riders' palms are placed on them).
# len: its length in 3D units; wheelMat: the material of the mesh holding both wheels (they turn when moving); seatY: how far its seat top sits above the rider's hips; dz: shift forward; flip: turn round.
BIKE_GLB = {"bike": dict(file="motorbike.glb", len=2.05, seatY=0.02, dz=0.1, flip=False, wheelMat="Backwheel1Mtl"),
            "scooter": dict(file="scooter.glb", len=1.95, seatY=-0.06, dz=-0.08, flip=True, wheelMat=None,
                            gripDy=0.035, gripIn=0.02),
            # our own, built in Blender by tools/blender/build_vehicles.py (true size, seat top at the hips)
            "bike:built": dict(file="bike_hq.glb", len=2.041, seatY=0.0, dz=0.0, flip=False, wheelMat=None),
            "scooter:built": dict(file="scooter_hq.glb", len=1.731, seatY=0.0, dz=0.0, flip=False, wheelMat=None)}
UNIT = 560          # flat-world units per 3D unit (a 3D character is about 1.75 units tall)
TOON = False        # 2.5D look: cel-shaded characters with ink outlines (set per video)
VIBRANCE = 1.2      # colour saturation of the 3D characters (1.0 = exactly the model's colours)

# app emotion -> 3D mood
MOODS = {"happy": "happy", "relieved": "happy", "laughing": "laughing", "sad": "sad", "sleepy": "sleepy",
         "angry": "angry", "surprised": "surprised", "shocked": "surprised", "excited": "excited", "proud": "proud",
         "in_love": "in_love", "crying": "crying", "worried": "worried", "bored": "bored", "embarrassed": "embarrassed",
         "disgusted": "disgusted", "scared": "scared", "confused": "confused", "thinking": "thinking",
         "neutral": "neutral"}


class _Worker:
    def __init__(self):
        self.q: queue.Queue = queue.Queue()
        self.error: str | None = None
        self.ready = threading.Event()
        self.thread = threading.Thread(target=self._run, name="3d-renderer", daemon=True)
        self.thread.start()

    def _run(self):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.error = "3D characters need the playwright package: pip install playwright"
            self.ready.set()
            return
        try:
            pw = sync_playwright().start()
            browser = None
            for kw in ({"channel": "msedge"}, {"channel": "chrome"}, {}):
                try:
                    browser = pw.chromium.launch(headless=True, args=["--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"], **kw)
                    break
                except Exception:
                    continue
            if browser is None:
                raise RuntimeError("no Edge or Chrome browser was found")
            page = browser.new_page()
            page.goto(STAGE.as_uri())
            page.wait_for_function("window.R3 !== undefined", timeout=20000)
        except Exception as e:  # noqa: BLE001
            self.error = f"3D characters could not start a browser ({e}). They are drawn flat instead."
            self.ready.set()
            return
        self.ready.set()
        while True:
            job = self.q.get()
            if job is None:
                break
            expr, args, fut = job
            try:
                fut.set_result(page.evaluate(expr, args))
            except Exception as e:  # noqa: BLE001
                fut.set_exception(e)
        try:
            browser.close()
            pw.stop()
        except Exception:  # noqa: BLE001
            pass

    def call(self, args, expr: str = "o => R3.render(o)", timeout: float = 60):
        fut: Future = Future()
        self.q.put((expr, args, fut))
        return fut.result(timeout=timeout)

    loaded: set = set()


_W: _Worker | None = None
_LOCK = threading.Lock()


def _worker() -> _Worker:
    global _W
    with _LOCK:
        if _W is None:
            _W = _Worker()
    _W.ready.wait(60)
    return _W


@atexit.register
def _shutdown():
    if _W is not None:
        _W.q.put(None)


def status() -> str | None:
    """None when 3D rendering works, else a message for the user."""
    return _worker().error


def sprite(model: str, action: str, emotion: str, t: float, mouth: float | None, blink: float, rot_y: float,
           ppu: float, below_px: float | None, furn: dict | None = None, furn_only: bool = False,
           bike: dict | None = None, vowel: float = 0.0, held: str | None = None):
    """(RGBA picture, (feet x, feet y) in it) or None when 3D rendering is not available."""
    w = _worker()
    if w.error:
        return None
    mf = model_file(model)
    if model not in w.loaded and mf:
        b64 = base64.b64encode(mf.read_bytes()).decode("ascii")
        w.call([model, b64, GLB_HEIGHT.get(model.split("@")[0], 1.68)], "a => R3.loadGLB(a[0], a[1], a[2])", 120)
        w.loaded.add(model)
    if bike:
        bike = dict(bike)
        pm = bike.get("pillion")
        pf = model_file(pm) if pm else None
        if pf and pm not in w.loaded:                          # a GLB character riding pillion
            b64 = base64.b64encode(pf.read_bytes()).decode("ascii")
            w.call([pm, b64, GLB_HEIGHT.get(pm.split("@")[0], 1.68)], "a => R3.loadGLB(a[0], a[1], a[2])", 120)
            w.loaded.add(pm)
        vk = "scooter" if bike.get("kind") == "scooter" else "bike"
        if bike.get("model"):                                   # "built": our Blender-built one
            vk += ":" + bike["model"]
        bf = next((d / BIKE_GLB[vk]["file"] for d in (MODELS, BUILT) if vk in BIKE_GLB and (d / BIKE_GLB[vk]["file"]).exists()), None)
        if bf is None and ":" not in vk:                       # no file of the user's: ours, if built
            vk += ":built"
            bf = next((d / BIKE_GLB[vk]["file"] for d in (BUILT,) if (d / BIKE_GLB[vk]["file"]).exists()), None)
        if bf is not None:
            if "#" + vk not in w.loaded:
                b64 = base64.b64encode(bf.read_bytes()).decode("ascii")
                w.call([b64, dict(BIKE_GLB[vk], kind=vk)], "a => R3.loadBikeGLB(a[0], a[1])", 120)
                w.loaded.add("#" + vk)
            bike["vkey"] = vk
    r = w.call(dict(kind=model, action=action, mood=MOODS.get(emotion, "neutral"), t=t, mouth=mouth, blink=blink,
                    rotY=rot_y, ppu=ppu, below=below_px, furn=furn, furnOnly=furn_only, bike=bike, vowel=vowel, held=held,
                    toon=TOON))
    im = Image.open(io.BytesIO(base64.b64decode(r["png"].split(",", 1)[1]))).convert("RGBA")
    if VIBRANCE != 1.0:                     # a little extra colour so they pop against the cartoon backgrounds
        a = im.getchannel("A")
        im = ImageEnhance.Color(im.convert("RGB")).enhance(VIBRANCE).convert("RGBA")
        im.putalpha(a)
    return im, (r["ax"], r["ay"])


# 3D rooms: backgrounds rendered by studio/web3d/room.js (id -> options)
ROOMS = {"3d_room": dict(night=False), "3d_room_night": dict(night=True),
         "3d_road": dict(scene="road"), "3d_road_sunset": dict(scene="road", sunset=True)}
INDOOR = {k for k, v in ROOMS.items() if v.get("scene", "room") == "room"}     # 3D sofa and bed come with 3D characters


def room(bid: str, w: int, h: int, ps: float):
    """The 3D room `bid` as a w x h RGB picture (ps pixels per picture unit), or None without a browser."""
    wk = _worker()
    if wk.error:
        return None
    url = wk.call(dict(w=w, h=h, ps=ps, **ROOMS[bid]), "o => R3room(o)", 240)
    return Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1]))).convert("RGB")
