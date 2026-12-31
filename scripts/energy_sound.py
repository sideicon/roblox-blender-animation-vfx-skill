"""Deterministic stereo sound design for high-energy effects, with separate envelopes."""

import numpy as np


def energy(kind, rng, n, pitch, rate):
    t = np.arange(n) / rate
    u = t / t[-1]
    tau = 2 * np.pi

    def band(hz):
        count = max(3, int(n * hz * pitch / rate))
        return np.interp(np.arange(n), np.linspace(0, n - 1, count), rng.standard_normal(count))

    def chirp(freq):
        return np.sin(tau * np.cumsum(np.broadcast_to(freq * pitch, t.shape)) / rate)

    def clicks(speed):
        v = np.zeros(n)
        for moment in rng.uniform(0, t[-1], max(1, int(speed * t[-1]))):
            first = int(moment * rate)
            count = min(n - first, int(rate * rng.uniform(0.009, 0.055)))
            local = t[:count]
            tone = np.cos(local * tau * rng.uniform(460, 4200))
            v[first : first + count] += (
                np.exp(-local * rng.uniform(80, 350))
                * (tone + 0.69 * rng.standard_normal(count))
                * rng.uniform(0.2, 1)
            )
        return v

    sub, low, grain, hiss = band(95), band(360), band(2350), band(15100)
    width = 0.17
    if kind == "ratchet":
        width = 0.32
        phase = u * 6 + 11 * u**3
        rattle = np.exp(-6 * (phase % 1))
        v = (
            (chirp(68 + 162 * u**2) * 0.49 + grain * 0.48 + hiss * 0.16 + chirp(471 + 96 * u) * 0.17)
            * (0.3 + rattle)
            * np.sqrt(u)
            * (1 - u**12)
        )
    elif kind == "knuckle":
        width = 0.19
        weight = chirp(41 + 159 * np.exp(-49 * t)) * 0.84 + chirp(73 + 394 * np.exp(-92 * t)) * 0.46
        v = np.tanh(1.6 * weight + 0.53 * sub) * np.exp(-10 * t)
        v += 0.89 * (0.72 * hiss + grain + 0.51 * chirp(2110 - 1490 * u**0.14)) * np.exp(-124 * t)
        v += 0.66 * low * np.exp(-22 * np.abs(t - 0.037))
    elif kind == "slipstream":
        width = 0.74
        v = (grain * 0.61 + hiss * 0.18 + chirp(89 + 258 * (1 - u) ** 3) * 0.32 + low * 0.68) * np.maximum(
            0, np.sin(np.pi * u)
        ) ** 0.61
        v *= 0.84 + 0.16 * np.sin(19 * t + 11 * t * u)
    elif kind == "flagstone":
        width = 0.36
        v = (0.87 * low + 0.58 * grain + chirp(224 + 36 * np.exp(-42 * t)) * 0.41) * np.exp(-24 * t)
        v += 0.6 * clicks(32) * np.exp(-7 * t)
    elif kind == "induction":
        width = 0.63
        ramp = u if pitch > 0.65 else 1 - u
        v = (
            0.26 * chirp(43 + 154 * ramp * ramp)
            + 0.27 * chirp(89 + 276 * ramp**3)
            + 0.19 * grain
            + 0.12 * hiss
        )
        v *= (0.41 + 0.59 * ramp) * (0.46 + 0.54 * np.sin(21 * t + 13 * t * u) ** 2)
    elif kind == "pinch":
        v = (0.35 * hiss + chirp(2200 - 2100 * u**0.38) * 0.54) * np.exp(-u * 6)
        v += 0.41 * clicks(65) * np.exp(-u * 5)
    elif kind == "pressure":
        width = 0.49
        v = (
            0.92 * low
            + 0.92 * sub
            + 0.54 * hiss * np.exp(-31 * t)
            + 1.02 * chirp(31 + 311 * np.exp(-56 * t))
        ) * np.exp(-6.6 * t)
        v = np.tanh(v * 1.04) + 0.34 * grain * np.exp(-5 * t)
    elif kind == "flyby":
        v = (0.7 * grain + 0.5 * hiss + 0.61 * chirp(630 - 448 * u**0.72)) * (
            0.15 + np.exp(-(((u - 0.48) / 0.19) ** 2))
        )
    elif kind == "whitewater":
        width = 0.68
        v = (
            (0.53 * grain + 0.58 * low + 0.31 * hiss + 0.77 * clicks(225))
            * np.minimum(u * 11, 1)
            * np.exp(-2.25 * u)
        )
    elif kind.startswith("contact_"):
        # A short noisy contact excites independent inharmonic material modes.
        freq, life, weight = {
            "contact_steel": ((476, 1143, 2739, 4821), 0.19, 0.43),
            "contact_glass": ((1102, 2554, 4327, 7259), 0.12, 0.21),
            "contact_stone": ((93, 177, 329, 647), 0.062, 1.1),
            "contact_ward": ((207, 492, 1284, 2227), 0.30, 0.83),
        }[kind]
        v = (hiss * 0.43 + grain * 0.85) * np.exp(-76 * t)
        v += weight * (low + 0.64 * sub + chirp(44 + 175 * np.exp(-31 * t))) * np.exp(-12 * t)
        for j, hz in enumerate(freq):
            hz *= rng.uniform(0.97, 1.03)
            v += 0.48 * chirp(hz * (1 + 0.037 * np.exp(-t * 53))) * np.exp(-t * (1 + 0.58 * j) / life)
        if kind in ("contact_stone", "contact_glass"):
            v += clicks(84) * 0.44 * np.exp(-3.1 * t)
        if kind == "contact_ward":
            v += 0.33 * chirp(2050 - 1740 * u**0.24) * np.exp(-4.6 * t)
        width = 0.44
    elif kind == "tide":
        width = 0.63
        v = (0.29 * sub + 0.42 * low + 0.13 * grain + 0.041 * hiss) * (
            0.46 + 0.16 * np.sin(9 * u) + 0.09 * band(3)
        )
        v *= np.minimum(1, u * 13) * (1 - u**3)
    elif kind == "surf":
        # A breaking lip gives way to aerated water and scattered droplets.
        width = 0.69
        crest = (1 - np.exp(-29 * t)) * np.exp(-4.1 * u)
        wash = np.sin(np.pi * u**0.68) ** 1.28
        v = (0.68 * low + 0.43 * sub + 0.23 * grain) * crest + (0.34 * grain + 0.23 * hiss + 0.28 * low) * (
            0.72 + 0.19 * band(11)
        ) * wash
        for onset in rng.uniform(0, 0.94 * t[-1], max(1, round(185 * t[-1]))):
            i = round(onset * rate)
            m = min(n - i, round(rate * rng.uniform(0.016, 0.079)))
            dt = t[:m]
            freq = pitch * rng.uniform(340, 2480)
            shape = np.exp(-dt * rng.uniform(55, 165)) * (1 - np.exp(-dt * 2300))
            bubble = np.sin(tau * freq * dt * (1 + dt * 6.8))
            v[i : i + m] += (
                shape * (0.42 * bubble + 0.15 * hiss[i : i + m]) * wash[i] * rng.uniform(0.18, 1.2)
            )
    elif kind == "reactor":
        pulses = chirp(3 + u**2 * 17)
        flutter = 0.6 + 0.4 * pulses
        f = (50 + 223 * u**2.6) * (1 + 0.018 * band(14))
        energy = chirp(f) + 0.53 * chirp(f * 1.041) + 0.42 * chirp(f * 3.136)
        v = (0.33 * energy + 0.36 * low * flutter + 0.17 * grain + 0.071 * hiss + 0.19 * sub) * (
            0.4 + 0.6 * flutter
        )
        v *= np.minimum(1, u * 9) * (0.28 + 0.72 * u**0.8) * (1 - u**26)
    elif kind == "static":
        width = 0.57
        v = clicks(47) + (0.08 * hiss + 0.23 * grain) * np.maximum(0, band(25)) ** 2
        v *= 0.38 + 0.62 * u
    elif kind == "lock":
        v = chirp(1600 * np.exp(-t * 34) + 221) * np.exp(-t * 11) + 0.68 * grain * np.exp(-t * 22)
        v += 0.22 * chirp(2700 - 870 * u) * np.exp(-t * 5)
    elif kind == "vacuum":
        v = (0.35 * chirp(50 + 1317 * u**4) + 0.61 * grain + 0.28 * hiss + 0.69 * low) * u**1.82
    elif kind == "cannon":
        drop = chirp(34 + 118 * np.exp(-13 * t) + 1230 * np.exp(-94 * t))
        top = chirp(72 + 941 * np.exp(-28 * t) + 17 * band(11))
        v = (1.54 * drop + 0.72 * sub + 0.89 * low) * np.exp(-4.6 * t)
        v += 1.21 * (0.7 * top + 0.85 * grain + 0.46 * hiss) * np.exp(-14 * t) + 0.23 * grain * np.exp(
            -4 * t
        )
        v = np.tanh(v * 1.18) * np.exp(-1.15 * t)
    elif kind == "jet":
        width = 0.48
        tremor = 0.86 + 0.14 * chirp(12 + 3 * band(2))
        v = (
            0.62 * low + 0.46 * sub + 0.22 * grain + 0.062 * hiss + 0.23 * chirp(64 + 12 * band(7))
        ) * tremor
        v += 0.092 * chirp(378 + 57 * band(8)) + 0.07 * clicks(38)
        v = (
            np.tanh(v)
            * np.minimum(1, t * 31)
            * np.minimum(1, (1 - u) * 19)
            * (0.61 + 0.21 * np.cos(4 * np.pi * u))
        )
    elif kind == "plume":
        width = 0.37
        motion = chirp(6.7 + 2.4 * band(4))
        whine = chirp(520 + 45 * motion + 39 * band(8) + 630 * np.exp(-10 * t))
        grit = 0.19 * hiss + 0.26 * grain + 0.32 * low
        v = 0.39 * whine + 0.37 * chirp(93 + 11 * motion + 7 * band(17)) + 0.31 * chirp(217 + 41 * band(10))
        v = np.tanh((v + grit) * 1.4) * (0.78 + 0.19 * motion)
        v *= np.minimum(1, t * 21) * np.minimum(1, (1 - u) * 28) * (0.84 + 0.16 * np.cos(2 * np.pi * u))
    elif kind == "pass":
        wheel = 1 / (1 + np.exp((u - 0.52) * 18))
        v = (0.48 * chirp(78 + 730 * wheel) + 0.98 * low + 0.31 * grain + 0.18 * hiss) * np.sin(
            np.pi * u
        ) ** 2
    elif kind == "collapse":
        width = 0.53
        v = (
            1.28 * sub + 0.54 * low + 0.28 * grain + 0.13 * hiss + 0.65 * chirp(31 + 62 * np.exp(-12 * t))
        ) * np.exp(-2.31 * t)
        v += 0.53 * clicks(83) * np.exp(-1.66 * t)
        v = np.tanh(v * 1.56) * np.exp(-0.6 * t)
    elif kind == "aftershock":
        width = 0.62
        v = (0.7 * sub + 0.3 * low + 0.09 * grain + 0.15 * chirp(1320 - 1100 * u**0.24)) * np.exp(-2.65 * u)
        v += 0.17 * clicks(22) * np.exp(-4 * u)
    else:
        raise ValueError(f"Unknown sound {kind}")
    v *= np.minimum(1, t / 0.0006) * np.minimum(1, (t[-1] - t) / 0.035)
    stereo = np.column_stack((v, v))
    for i, delay in enumerate([0.019, 0.031, 0.049, 0.078, 0.121, 0.186, 0.267, 0.39]):
        lag = int(rate * delay)
        if lag < n:
            stereo[lag:, i % 2] += v[:-lag] * width * (0.74**i)
    if kind in ("pass", "flyby"):
        stereo[:, 0] *= np.sqrt(1 - u)
        stereo[:, 1] *= np.sqrt(u)
    return stereo
