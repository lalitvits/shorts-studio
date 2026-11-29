"""Find the beats of your own audio, so the camera (and the party lights) can move on the beat.

beats(path) -> (beat times, strong beat times) in seconds. A simple onset tracker: loudness rises every ~23 ms,
the tempo from their autocorrelation (70..180 beats a minute), then the beat grid placed where the rises line up.
"""
from __future__ import annotations

import wave
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=8)
def beats(path: str) -> tuple[tuple, tuple]:
    import numpy as np
    with wave.open(str(path), "rb") as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
        if w.getnchannels() > 1:
            x = x.reshape(-1, w.getnchannels()).mean(axis=1)
    hop = 512
    n = len(x) // hop
    if n < 20:
        return (), ()
    frames = x[: n * hop].reshape(n, hop)
    rms = np.sqrt((frames ** 2).mean(axis=1) + 1e-6)
    env = np.log(rms)
    onset = np.maximum(0.0, np.diff(env, prepend=env[0]))
    onset -= onset.mean()
    fps = sr / hop
    ac = np.correlate(onset, onset, mode="full")[n - 1:]
    lo, hi = int(fps * 60 / 180), int(fps * 60 / 70)
    lag = lo + int(np.argmax(ac[lo:hi]))
    if fps * 60 / lag < 95:                       # a slow count is usually half the dance beat
        lag //= 2
    best, best_phase = -1e9, 0
    for ph in range(lag):                                  # where the beat grid fits the onsets best
        sc = onset[ph::lag].sum()
        if sc > best:
            best, best_phase = sc, ph
    idx = np.arange(best_phase, n, lag)
    times = idx / fps
    strength = np.array([onset[max(0, i - 2): i + 3].max() for i in idx])
    cut = np.quantile(strength, 0.75) if len(strength) > 3 else 1e9
    strong = times[strength >= cut]
    return tuple(float(t) for t in times), tuple(float(t) for t in strong)


def beat_times_for(tl: dict, sched: list) -> tuple[list, list]:
    """The beats of the timeline's own audio, in video time (each scene plays its own part of the audio)."""
    au = tl.get("audio") or {}
    if au.get("mode") != "file" or not au.get("id"):
        return [], []
    from .config import UPLOADS_DIR
    wav = Path(UPLOADS_DIR) / f"{au['id']}.wav"
    if not wav.exists():
        return [], []
    b, s = beats(str(wav))
    out_b, out_s = [], []
    for sc_tl, sc in zip(tl["scenes"], sched):
        if getattr(sc, "card", None) is not None:
            continue
        a0 = sc_tl.get("audio_from") or 0.0
        for src, dst in ((b, out_b), (s, out_s)):
            for t in src:
                v = sc.start + (t - a0)
                if sc.start <= v < sc.end:
                    dst.append(v)
    return out_b, out_s
