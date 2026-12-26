"""Deterministic, non-musical Foley layers and external PCM WAV cues, all at 48 kHz."""

import re
import wave

import numpy as np

RATE = 48000


def noise(rng, n, hz):
    m = max(2, int(n * hz / RATE) + 1)
    return np.interp(np.arange(n), np.linspace(0, n - 1, m), rng.standard_normal(m))


def design(cue, seed, folder):
    pitch = float(cue.get("pitch", 1))
    if pitch <= 0:
        raise ValueError("Pitch must be positive")
    if "file" in cue:
        with wave.open(str(folder / cue["file"]), "rb") as w:
            if w.getsampwidth() != 2 or w.getnchannels() not in (1, 2):
                raise ValueError("Use a mono or stereo 16-bit PCM WAV.")
            raw = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, w.getnchannels()) / 32768.0
            idx = np.arange(0, len(raw), w.getframerate() * pitch / RATE)
            stereo = np.column_stack([np.interp(idx, np.arange(len(raw)), c) for c in raw.T])
            return np.repeat(stereo, 2, axis=1) if raw.shape[1] == 1 else stereo
    rng = np.random.default_rng(seed)
    n = round(RATE * cue["duration"])
    if n < 240:
        raise ValueError("Use a duration of at least 0.005 seconds.")
    t = np.arange(n) / RATE
    u = t / t[-1]
    low, mid, air = [noise(rng, n, h * pitch) for h in (240, 1600, 12000)]
    kind = cue["kind"]
    if kind == "rush":
        peak = cue.get("peak", 0.69)
        env = np.exp(-(((u - peak) / 0.205) ** 2))
        v = env * (0.63 * low + 0.18 * mid + 0.045 * air) + 0.09 * mid * np.sin(np.pi * u) ** 2
    elif kind == "charge":
        v = (
            (low * 0.33 + air * 0.06) * (0.5 + 0.5 * np.sin((8 + 14 * u) * np.pi * u) ** 2)
            + 0.28 * np.sin(2 * np.pi * pitch * (48 + 85 * u**2) * t)
            + 0.15 * mid
        ) * u**1.25
    elif kind in ("hit", "step"):
        k = pitch * (1.55 if kind == "step" else 1)
        body = np.sin(2 * np.pi * k * (48 * t + 5.6 * (1 - np.exp(-t * 40)))) * np.exp(-t * 11 * k)
        v = (
            0.98 * body
            + 0.84 * air * np.exp(-t * 154)
            + 0.61 * mid * np.exp(-t * 36)
            + 0.41 * low * np.exp(-t * 9 * k)
        )
    elif kind == "crack":
        v = (0.85 * mid + 0.4 * air) * np.exp(-t * 52) + 0.5 * low * np.exp(-t * 25)
        for a in [0.011, 0.027, 0.046]:
            v += (t > a) * air * 0.35 * np.exp(-np.maximum(t - a, 0) * 95)
    elif kind == "debris":
        v = 0.12 * mid * np.exp(-4 * u)
        for start in rng.uniform(0.01, 0.9, 24):
            dt = np.maximum(0, t - t[-1] * start)
            v += (dt > 0) * (0.7 * mid + 0.23 * air) * np.exp(-dt * rng.uniform(60, 280)) * (1 - start)
    elif kind == "tail":
        v = (0.75 * low + 0.17 * mid + 0.06 * air) * np.exp(-4 * u) * (1 - np.exp(-60 * t))
    else:
        from energy_sound import energy

        return energy(kind, rng, n, pitch, RATE)
    v *= np.minimum(t / 0.0009, 1) * np.minimum((t[-1] - t) / min(0.04, t[-1] * 0.17), 1)
    delay = min(int(0.026 * RATE), n - 1)
    return np.column_stack([v, v + np.pad(v[:-delay], (delay, 0)) * 0.125])


def write_wav(path, data):
    with wave.open(str(path), "wb") as w:
        w.setparams((2, 2, RATE, 0, "NONE", "not compressed"))
        w.writeframes(np.rint(data.clip(-1, 1) * 32767).astype("<i2").tobytes())


def mix(take, source, out):
    if not take.get("sfx"):
        return []
    audio = out / "audio"
    audio.mkdir(exist_ok=True)
    total = round(RATE * take["frames"] / take["fps"])
    master = np.zeros((total, 2))
    layers = {}
    for i, cue in enumerate(take["sfx"]):
        name = cue["name"]
        if (
            not re.fullmatch("[a-zA-Z][a-zA-Z0-9_-]*", name)
            or name.lower() in layers
            or name.lower() == "mix"
        ):
            raise ValueError("Use unique cue names with letters, digits, underscores or dashes.")
        start = round(cue["f"] * RATE / take["fps"])
        if not 0 <= start < total:
            raise ValueError(f"Sound outside timeline: {name}")
        data = design(cue, take.get("seed", 58) + i, source)[: total - start].copy()
        peak = np.max(abs(data)) if len(data) else 0
        if peak < 1e-8:
            raise ValueError(f"Empty or silent cue: {name}")
        pan = float(cue.get("pan", 0))
        if abs(pan) > 1:
            raise ValueError("Pan must be between -1 and 1")
        data *= 10 ** (cue.get("db", -6) / 20) / peak
        data *= [min(1, 1 - pan), min(1, 1 + pan)]
        fade = min(len(data), round(0.009 * RATE))
        data[-fade:] *= np.linspace(1, 0, fade)[:, None]
        master[start : start + len(data)] += data
        layers[name.lower()] = (cue, data)
    peak = max([np.max(abs(master))] + [np.max(abs(d)) for _, d in layers.values()])
    gain = 0.84 / peak
    write_wav(audio / "mix.wav", master * gain)
    for cue, d in layers.values():
        write_wav(audio / (cue["name"] + ".wav"), d * gain)
    return [c for c, d in layers.values()]
