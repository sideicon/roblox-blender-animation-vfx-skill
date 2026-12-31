"""A sampled two-grip energy beam, including an optional breakable target and wind response."""

import math
import random
from math import cos, pi, sin

from mathutils import Vector
from motion import aim, cf, reference, rot, tr


def clamp(x):
    return min(1.0, max(0.0, x))


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def eye_guard(frame, target, margin=0.63):
    """Evaluate projected clearance in studs on the eye plane."""
    inv = frame["cam"].inverted()
    eye = inv @ target

    def visibility(p):
        q = inv @ p
        if q.z >= 0 or eye.z >= 0:
            return 1
        projected = q * (eye.z / q.z)
        distance = math.hypot(projected.x - eye.x, 1.42 * (projected.y - eye.y))
        return smooth((distance - margin) / 0.42)

    return visibility


def beam(e, index, take, kind, samples, tracks):
    showcase = take.get("detail", {}).get("vfx") == 4
    owner = e.get("actor", take["actors"][0]["id"])
    rng = random.Random(take.get("seed", 25) + index)
    first, fire, hit, boost, stop, last = [e[k] for k in ("f", "fire", "hit", "boost", "stop", "end")]
    if not (0 <= first < fire < hit <= boost < stop < last < len(samples)):
        raise ValueError("Check charge, fire, hit, boost, stop and end frames.")
    goal = Vector(e["to"])
    main = e.get("color", "00BFFF")
    core = e.get("core", "D4FFFF")
    accent = e.get("accent", "FFAC32")
    scale = e.get("scale", 1)
    sockets = reference(kind)["sockets"]
    grips = [sockets[k] for k in e.get("sockets", ["LeftGrip", "RightGrip"])]
    if len(grips) != 2:
        raise ValueError("Choose two rig sockets for a beam.")
    chest = "UpperTorso" if kind == "R15" else "Torso"
    cache = {}
    prefix = f"{index + 1:02}.beam."

    def add(
        name,
        m,
        d,
        c,
        glow=0,
        shape="box",
        attach=None,
        light=0,
        pair=False,
        scene=False,
    ):
        if name not in cache:
            item = {
                "name": prefix + name,
                "owner": owner,
                "start": f,
                "shape": shape,
                "color": c,
                "glow": glow,
                "keys": [],
            }
            if c == "06C7FD":
                item["surface"] = "plasma"
            if name.startswith("ember."):
                item["surface"] = "flare"
            if attach:
                item["follow"] = attach
            if pair:
                item["pair"] = grips
                item["pairNames"] = e.get("sockets", ["LeftGrip", "RightGrip"])
            if light:
                item["light"] = True
                item["spill"] = light
            if scene:
                item["scenery"] = True
            tracks.append(item)
            cache[name] = item
        item = cache[name]
        if item["start"] + len(item["keys"]) != f:
            raise ValueError("Non-contiguous beam track " + name)
        if isinstance(d, (float, int)):
            d = (d, d, d)
        item["keys"].append([cf(m), [round(max(0.002, v), 5) for v in d]])

    def ray(n, a, b, width, c, power=3, shape="shaft", **extra):
        dist = (b - a).length
        m = aim((a + b) * 0.5, b) if dist > 0.001 else tr(a)
        add(n, m, [width, width, dist], c, power, shape, **extra)

    def rad(angle, z=0):
        return Vector((cos(angle), sin(angle), z))

    def origin_for(frame):
        body = frame["actors"][owner]["body"]
        return sum((body[p] @ Vector(offset) for p, offset in grips), Vector()) * 0.5

    if "focus" in e and not any(a["id"] == owner and "expression" in a for a in take["actors"]):
        begin, end = e["focus"]
        for f in range(begin, end + 1):
            w = smooth((f - begin) / (end - begin))
            for side in (-1, 1):
                p = Vector((0.246 * side, 0.014, -0.627))
                add(
                    "flare" + str(side),
                    tr(p),
                    [0.087 * w, 0.103 * w, 0.023],
                    main,
                    2.7,
                    "box",
                    attach="Head",
                )
                for axis in range(2):
                    size = (0.03 + 0.29 * w**3) * (1.5 if axis == 0 else 0.51)
                    add(
                        "flares" + str(side) + str(axis),
                        tr(p + Vector((0, 0, -0.022))) @ rot((0, 0, axis * 90)),
                        [size * w, 0.009 * w, 0.009],
                        core,
                        5.3,
                        "needle",
                        attach="Head",
                    )
    # Stable seeds keep sparks on trajectories as the source and camera move.
    specks = [
        (
            rng.random() * 2 * pi,
            rng.uniform(0.65, 1.65),
            rng.random(),
            rng.uniform(-0.38, 0.45),
        )
        for k in range(24)
    ]
    chips = [
        (
            rad(k * 2.4, rng.uniform(-0.86, 1.04)).normalized(),
            rng.uniform(0.55, 1.55),
            rng.uniform(0.16, 0.81),
        )
        for k in range(42)
    ]
    impactBasis = aim(goal, goal + (goal - origin_for(samples[fire])).normalized()).to_3x3()
    if e.get("wind"):
        for f in range(len(samples)):
            # Wind-swept cloth strips in the upper torso's local space.
            power = (
                0.2
                + 0.44 * smooth((f - first) / max(1, fire - first))
                + 0.57 * smooth((f - fire + 2) / 5) * (1 - smooth((f - stop) / 16))
            )
            neck = 0.68 if kind == "R15" else 0.94
            for j in range(2):

                def knot(i, j=j, f=f, neck=neck, power=power):
                    t = i / 8
                    return Vector(
                        (
                            0.63 - j * 0.2 + t * (0.43 + 0.3 * sin(f * 0.13 - 3 * t + j)),
                            neck
                            + t * (-1.9 + power * 1.58 + 0.18 * j + 0.32 * sin(f * 0.4 - 6 * t + j * 3)),
                            0.4 + t * (1.62 + 0.75 * power - j * 0.63),
                        )
                    )

                for i in range(8):
                    a, b = knot(i), knot(i + 1)
                    add(
                        f"streamer{j}.{i}",
                        aim((a + b) * 0.5, b),
                        [0.09, 0.29 * (1 - i * 0.069), (a - b).length + 0.048],
                        "FF2E16" if j == 0 else "FF8B19",
                        0.24,
                        attach=chest,
                    )
        for i, (d, speed, sz) in enumerate(chips[:18]):
            p = Vector((1.4 * cos(2.4 * i), 0.1, 1.4 * sin(2.4 * i)))
            for f in range(max(0, first + int(speed * 6)), min(last, fire + 17)):
                lift = smooth((f - first) / (fire - first))
                flight = clamp((f - fire) / 15)
                q = p * (1 + 0.75 * speed + flight * 2.2)
                q.y += lift * (0.29 + sz * 1.86 + 0.16 * sin(f * 0.27 + i)) - flight**2 * 2.8
                q.z += flight * 3
                q.y = max(q.y, 0.07)
                add(
                    f"float.{i}",
                    tr(q) @ rot((f * speed * 3, i * 11, f * 1.9)),
                    sz * 0.33 * (1 - flight) * lift,
                    "382D40",
                    0.11,
                    "crag",
                )
    # Both wrists drive the orb. The projectile direction settles onto a world-space target.
    for f in range(first, stop + 1):
        g = origin_for(samples[f])
        front = samples[f]["actors"][owner]["body"][chest].to_3x3() @ Vector((0, 0, -1))
        lock = smooth((f - fire + 6) / 6)
        vector = front.lerp((goal - g).normalized(), lock).normalized()
        center = g + vector * (0.35 + 0.22 * lock)
        frame = aim(center, center + vector)
        spin = f * 18
        warm = clamp((f - first) / (fire - first))
        flare = math.exp(-(((f - fire) / 2.7) ** 2))
        boostPower = smooth((f - boost + 3) / 4) * (1 - 0.52 * smooth((f - boost - 3) / 8))
        envelope = 1 - smooth((f - stop + 3) / 4)
        diameter = (
            (
                0.13
                + warm * 1.12
                + 0.06 * sin(f * 1.22)
                - 0.5 * math.exp(-(((f - fire + 4) / 2.7) ** 2))
                + flare * 0.93
                + boostPower * 0.44
            )
            * scale
            * envelope
        )
        add("heart", tr(center), diameter, "06C7FD", 4.7, "ball", light=145, pair=True)
        for i in range(3):
            a = frame @ rot((i * 57 + spin * 0.37, spin * (-1) ** i * 0.46, spin * (i + 1) + i * 80))
            add(
                "field." + str(i),
                a,
                diameter * (1.23 + 0.21 * i),
                main if i != 1 else core,
                3.42,
                "arc",
                pair=True,
            )
        if f < fire:
            close_up = "focus" in e and e["focus"][0] <= f <= e["focus"][1]
            guard = None
            if e.get("guardEyes"):
                part, off = sockets["Gaze"]
                guard = eye_guard(samples[f], samples[f]["actors"][owner]["body"][part] @ Vector(off))
            if showcase:
                # Mechanical iris behind the energy, opening during load, contracting at release.
                power = smooth(warm * 2.7) * (1 - smooth((warm - 0.89) / 0.11))
                if "focus" in e:
                    lo, hi = e["focus"]
                    power *= smooth(max(lo - f, f - hi) / 4)
                for j in range(16):
                    az = j * 22.5 + spin * 0.26
                    radial = 1.34 + 0.29 * cos(warm * 9 + pi * (j % 2))
                    blade = frame @ rot((0, 0, az)) @ tr((radial * scale, 0, -0.26)) @ rot((0, 0, 31))
                    pos = blade.translation
                    w = power * scale * (guard(pos) if guard else 1)
                    add(
                        f"iris{j}",
                        blade,
                        [w * (0.4 if j % 2 else 0.86), w * 0.064, w * 0.029],
                        accent if j % 4 == 0 else core,
                        3.8,
                        "needle",
                        pair=True,
                    )
            for i, (angle, speed, phase, depth) in enumerate(specks):
                u = (phase + (f - first) * speed * 0.049) % 1
                d = rad(angle + warm * 4.87 + u * 0.53, depth)
                radius = (1 - u) ** 2 * (0.23 if close_up else 1.9 + warm * 1.45) + diameter * 0.53
                tip = frame @ (d * radius)
                start = frame @ (
                    rad(angle + warm * 4.87 + u * 0.53 - 0.074, depth)
                    * (radius + (0.082 if close_up else 0.377) * (1 - u))
                )
                clearance = min(guard(start), guard(tip), guard((start + tip) / 2)) if guard else 1
                ray(
                    f"gather.{i}",
                    start,
                    tip,
                    0.033 * scale * sin(u * pi) * clearance,
                    accent if i % 4 == 0 else main,
                    3.5,
                    "dart",
                    pair=True,
                )
            for j in range(3):
                prev = center
                for i in range(5):
                    phase = f * 0.22 + j * 2.1
                    p = frame @ (
                        rad(phase + 0.18 * sin(i * 18 + f * 3), 0.12 * sin(i * 4 + f))
                        * diameter
                        * (0.46 + 0.153 * i)
                    )
                    ray(
                        f"arc{j}.{i}",
                        prev,
                        p,
                        0.032 * warm * (0.8 + 0.4 * cos(f * 5 + i + j)),
                        core if j == 0 else main,
                        3.5,
                        pair=True,
                    )
                    prev = p
            continue
        # The leading edge travels independently of the grip tracking at the near end.
        progress = clamp((f - fire) / (hit - fire))
        travel = 0.08 + 0.47 * (1 - (1 - progress) ** 3) + 0.45 * progress**3
        tip = center.lerp(goal, travel)
        direction = (tip - center).normalized()
        dist = (tip - center).length
        mid = (center + tip) * 0.5
        m = aim(mid, tip)
        r = scale * (1.09 + 0.56 * flare + 0.17 * sin(f * 0.84) ** 2 + 0.62 * boostPower) * envelope
        ray("core", center, tip, r, "06C7FD", 4.75, "shaft", light=45)
        if showcase:
            # Advected filaments share a phase along the entire beam, so no disconnected links.
            basis = m.to_3x3()
            for j in range(2):
                prev = center
                for i in range(1, 21):
                    h = i / 20
                    phase = h * 10.7 - (f - fire) * 0.46 + j * pi
                    jitter = sin(i * 2.51 - f * 0.79 + j * 24) * 0.17
                    offset = (
                        (basis @ rad(phase + jitter)) * r * (0.96 + 0.39 * cos(12 * h - f * 0.31) + jitter)
                    )
                    point = center.lerp(tip, h) + offset * (sin(pi * h) ** 0.43)
                    ray(
                        f"filament{j}.{i}",
                        prev,
                        point,
                        scale * envelope * (0.033 + 0.037 * (1 + jitter) * sin(pi * h)),
                        "65F7FF" if not j else "BC93FF",
                        4.4,
                    )
                    prev = point
            # Leading compression ring and a second faster pressure front on the surge.
            burst = smooth((f - boost + 1) / 10)
            pulse = center.lerp(tip, burst if f >= boost else 1)
            wavefront = aim(pulse, pulse + direction)
            width = (
                smooth((f - fire) / 3) * (1 - smooth((f - hit) / 7))
                if f < boost
                else smooth((f - boost) / 3) * (1 - smooth((f - boost - 9) / 6))
            )
            for j in range(3):
                dia = r * (2.8 + j * 1.25) * width
                add(
                    f"bow{j}",
                    wavefront @ tr((0, 0, j * 0.55)) @ rot((0, 0, spin * 2 + j * 120)),
                    [dia, dia, 0.53 * width * scale],
                    core if j == 1 else main,
                    3.5,
                    "arc",
                )
        if f < hit:
            add("leader", tr(tip), r * 1.83, "06C7FD", 5, "ball", light=94)
        for i in range(3):
            dd = r * (1.19 + i * 0.196)
            add(
                "twist." + str(i),
                m @ rot((0, 0, 120 * i + 22 * f)),
                (dd, dd, dist),
                core if i == 0 else main,
                3.5,
                "spiral",
            )
        for i in range(4):
            u = ((f - fire) * 0.073 + i * 0.25) % 1
            p = center.lerp(tip, u)
            spread = r * (1.91 + 0.51 * sin(pi * u)) + u * 0.32
            add(
                f"band.{i}",
                aim(p, p + direction) @ rot((0, 0, i * 46 - spin)),
                spread,
                main if i % 2 else core,
                2.9,
                "arc",
            )
        for j, (angle, speed, phase, depth) in enumerate(specks[:19]):
            u = (phase + (f - fire) * 0.061 * speed) % 1
            p = (m.to_3x3() @ rad(angle + f * 0.026)) * r * (0.59 + 0.27 * speed)
            ray(
                f"streak.{j}",
                center.lerp(tip, u) + p,
                center.lerp(tip, min(1, u + 0.18)) + p,
                0.037 * sin(pi * u) * scale,
                core if j % 3 else main,
                4.2,
                "dart",
            )
        for j in range(2):
            add(
                f"muzzle.{j}",
                frame @ tr((0, 0, -0.53 - j * 0.23)) @ rot((0, 0, spin + j * 130)),
                r * (2.4 + j * 0.61),
                main if j else core,
                4.15,
                "arc",
                pair=True,
            )
    for pulse, start in enumerate([fire, boost]):
        base = origin_for(samples[start])
        axis = aim(base, goal)
        for f in range(start, min(last + 1, start + 16)):
            t = (f - start) / 15
            for i in range(3):
                a = axis @ tr((0, 0, -0.26 - i * 0.3 - t * 1.8)) @ rot((0, 0, i * 132 + t * 77))
                add(
                    f"wake{pulse}.{i}",
                    a,
                    (1.5 + 8 * t**0.67) * scale,
                    core if i == 1 else main,
                    3.3,
                    "arc",
                )
            for j, (d, speed, sz) in enumerate(chips[:23]):
                p = axis @ (d * (0.7 + t * (2.6 + speed)))
                ray(
                    f"flash{pulse}.{j}",
                    p,
                    p + axis.to_3x3() @ d * speed * (1 - t) * 1.67,
                    0.096 * (1 - t),
                    accent if j % 3 == 0 else main,
                    4,
                    "dart",
                )
        for f in range(start, min(start + 18, last + 1)):
            t = (f - start) / 18
            for i in range(2):
                a = tr((base.x, 0.024 + i * 0.03, base.z)) @ rot((90, 0, t * 100 + i * 180))
                add(f"dust{pulse}.{i}", a, 1.6 + t * 9, main, 2.6, "arc")
    # Break an amber lock into individual rotating stone segments on contact.
    if e.get("gate"):
        gate = aim(goal, origin_for(samples[fire]))
        for f in range(len(samples)):
            t = max(0, (f - hit) / take["fps"])
            for i in range(15):
                angle = 2 * pi * i / 15
                d, speed, sz = chips[i]
                v = rad(angle)
                v.z = 0.32 * sin(i * 6)
                p = v * (3.34 + speed * t * 4.1)
                p.z += t * (2 + speed * 1.65) * sin(i * 87)
                p.y += t * (3 + sz * 5) - 6.6 * t * t
                p.y = max(-5.3, p.y)
                a = gate @ tr(p) @ rot((t * 107 * speed, t * 142 * sz, 24 * i + t * 93 * speed))
                add(
                    f"seal.{i}",
                    a,
                    [0.79, 1.25, 1.12],
                    "281F40",
                    0.24,
                    "box",
                    scene=True,
                )
                add(
                    f"rune.{i}",
                    a @ tr((0.07, 0, -0.59)),
                    [0.137, 0.79, 0.077],
                    "FF7123",
                    3.12,
                    "box",
                    scene=True,
                )
            if f < hit:
                add(
                    "amber",
                    gate @ rot((90, 0, 3 * f)),
                    [2.3, 2.3, 4.8],
                    "FF7120",
                    1.7,
                    "gem",
                    light=135,
                    scene=True,
                )
                for i in range(3):
                    add(
                        f"lock.{i}",
                        gate @ rot((i * 22, 33 * sin(f * 0.047 + i), i * 28 + f * 4)),
                        6.3 - i * 0.79,
                        accent,
                        2.84,
                        "hoop",
                        scene=True,
                    )
    # World-space detonation blooms twice and then resolves into embers.
    for f in range(hit, last + 1):
        dt = (f - hit) / take["fps"]
        u = (f - hit) / (last - hit)
        fade = 1 - smooth((f - stop + 3) / (last - stop + 3))
        wave = math.exp(-(((f - hit - 5) / 6.5) ** 2)) + 1.2 * math.exp(-(((f - boost - 5) / 6.6) ** 2))
        size = (1.67 + wave * 4.1 + 0.3 * sin(f * 0.81)) * fade * scale
        add("impact", tr(goal), size, "06C7FD", 5.1, "ball", light=48)
        if take.get("detail", {}).get("vfx") == 4:
            for j in range(5):
                w = ((f - hit) * 0.043 + j * 0.2) % 1
                r = (1.15 + 2.7 * w) * size
                m = tr(goal) @ rot((j * 71 + 13 * f, 25 * j, 420 * w))
                add(
                    f"crown{j}",
                    m,
                    [r, 0.67 * r, r * 0.2],
                    accent if j % 3 == 1 else core,
                    2.3,
                    "arc",
                )
            for j in range(30):
                w = ((f - hit) * 0.039 + j * 0.37) % 1
                m = tr(goal) @ rot((37 * j, 85 * j + 55 * w, 30 * j)) @ tr(((0.5 + 2.8 * w) * size, 0, 0))
                add(
                    f"shear{j}",
                    m,
                    [0.39 * size * (1 - w), 0.02 * size, 0.023 * size],
                    accent if j % 2 else core,
                    3,
                    "needle",
                )
        for j, (d, speed, sz) in enumerate(chips):
            unit = impactBasis @ d
            point = goal + unit * (0.6 + speed * min(1.8, dt) * 6.9)
            point.y += dt * 4.73 - 5.49 * dt**2
            point.y = max(-1.1, point.y)
            if j % 3:
                add(
                    f"stone.{j}",
                    tr(point) @ rot((dt * 125, dt * 153 * speed, dt * 139 * j)),
                    sz * (1 - u * 0.85),
                    "421F39" if j % 2 else "FF5016",
                    0 if j % 2 else 2.76,
                    "crag",
                )
            else:
                ray(
                    f"firefly.{j}",
                    point,
                    point - unit * max(0.002, 1 - u) * 1.23,
                    0.14 * (1 - u),
                    accent,
                    3.8,
                    "dart",
                )
            if j < 30:
                w = (f - hit) * 0.068 * speed
                q = w % 1
                inner = goal + unit * (size * 0.4 + q * 5.8)
                ray(
                    f"spike.{j}",
                    inner,
                    inner + unit * speed * (1 - q) * 5.87,
                    fade * (0.21 + 0.27 * wave) * (1 - q),
                    main if j % 3 else accent,
                    3.4,
                    "dart",
                )
            if j < 16:
                q = goal + unit * size * (0.31 + 0.32 * sz)
                add(
                    f"ember.{j}",
                    tr(q) @ rot((f * 2.8 + j * 13, f * 2, 9 * j)),
                    size * (0.18 + 0.34 * sz),
                    "FF6C10",
                    3.4,
                    "fume",
                )
    for pulse, start in enumerate([hit, boost]):
        for f in range(start, min(last + 1, start + 29)):
            t = (f - start) / 29
            for j in range(3):
                size = 1.1 + (12 + 3 * j) * (1 - (1 - t) ** 2)
                add(
                    f"shock{pulse}.{j}",
                    tr(goal) @ rot((j * 60, -24 + 24 * j, f * 9 + j * 88)),
                    size,
                    main if j else accent,
                    3.24,
                    "arc",
                )
            for j in range(2):
                add(
                    f"surf{pulse}.{j}",
                    tr((goal.x, -1.14 + j * 0.08, goal.z)) @ rot((90, 0, f * 3 + j * 180)),
                    3 + t * 24,
                    core,
                    2.72,
                    "arc",
                )
    if e.get("wind"):
        for j, (d, speed, sz) in enumerate(chips[:31]):
            start = hit + j % 11
            for f in range(start, len(samples)):
                t = (f - start) / (len(samples) - start)
                p = Vector(
                    (
                        d.x * 7 + sin(f * 0.14 + j),
                        0.4 + sz * 8 + t * 1.75,
                        d.z * 4.4 + 2 * t,
                    )
                )
                ray(
                    f"ash.{j}",
                    p,
                    p + Vector((0.02, 0.1, 0.085)) * speed,
                    0.044 * sz,
                    accent,
                    3.7,
                    "dart",
                )
