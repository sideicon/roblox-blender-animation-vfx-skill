"""Build sparse visual tracks. Attached keys are part-local, released keys are world-space."""

import math
import random

from detail import level, trim
from mathutils import Vector
from motion import aim, cf, layout, r6name, rot, tr


def build(take, kind, samples):
    tracks = []
    rng = random.Random(take.get("seed", 58))

    def add_effect(index, e):
        if e["kind"] == "beam":
            from beam import beam

            beam(e, index, take, kind, samples, tracks)
            if "resonance" in e:
                from resonance import response

                response(take, e, index, samples, tracks)
            return
        owner = e.get("actor", take["actors"][0]["id"])
        part = e.get("part", "RightHand")
        offset = e.get("offset", [0, 0, 0])
        if kind == "R6":
            if part.endswith("Hand"):
                offset = [offset[0], offset[1] - 0.78, offset[2]]
            part, offset = r6name(part), e.get("r6offset", offset)
        first, last = e["f"], e["end"]
        if not 0 <= first < last < len(samples):
            raise ValueError("Each FX range must lie within the take and include at least two frames.")

        def anchor(f):
            return samples[f]["actors"][owner]["body"][part] @ tr(offset)

        color = e.get("color", "24E7FF")
        core = e.get("core", "D8FCFF")
        accent = e.get("accent", "FF972D")
        scale = e.get("scale", 1)
        style = e["kind"]
        bucket = {}

        def key(name, mat, size, c, glow=3, shape="box", follow=False):
            if name not in bucket:
                item = {
                    "name": f"{index + 1:02}.{style}.{name}",
                    "owner": owner,
                    "start": f,
                    "shape": shape,
                    "color": c,
                    "glow": glow,
                    "keys": [],
                }
                if follow:
                    item["follow"] = part
                if name in ("spark", "flash") and e.get("light"):
                    item["light"] = True
                bucket[name] = item
                tracks.append(item)
            item = bucket[name]
            if item["start"] + len(item["keys"]) != f:
                raise ValueError(f"Non-contiguous FX track {name}")
            item["keys"].append([cf(mat), [round(max(0.002, x), 5) for x in size]])

        def line(name, a, b, width, c, glow=3, follow=False):
            a, b = Vector(a), Vector(b)
            d = (b - a).length
            m = aim((a + b) * 0.5, b) if d > 0.0001 else tr(a)
            key(name, m, (width, width, d + width * 0.22), c, glow, "box", follow)

        def ring(name, base, radius, thickness, c, follow=False, segments=22):
            for j in range(segments):
                v = 360 * j / segments
                m = base @ rot((0, 0, v)) @ tr((radius, 0, 0))
                key(
                    name + str(j),
                    m,
                    (
                        thickness,
                        2 * radius * math.tan(math.pi / segments) * 1.03,
                        thickness,
                    ),
                    c,
                    4,
                    "box",
                    follow,
                )

        showcase = take.get("detail", {}).get("vfx") == 4
        origin = tr(e["point"]) if "point" in e else tr(anchor(first).translation)
        shards = []
        for j in range(e.get("count", 18)):
            angle = 2 * math.pi * (j + rng.random() * 0.6) / e.get("count", 18)
            d = Vector((math.cos(angle), math.sin(angle), rng.uniform(-0.6, 0.6))).normalized()
            shards.append((d, rng.uniform(1.3, 4.5) * scale, rng.uniform(0.45, 1)))
        # Each spark inherits its release velocity and then travels independently in world space.
        sparks = []
        if style == "embers":
            for born in range(first + 1, min(e.get("emitEnd", last), last) + 1):
                p = anchor(born).translation
                velocity = (p - anchor(born - 1).translation) * take["fps"]
                if velocity.length < 2:
                    continue
                for j in range(min(9, 1 + round(velocity.length / 8))):
                    drift = Vector((rng.uniform(-4, 4), rng.uniform(-1, 7), rng.uniform(-4, 4)))
                    speed = velocity * rng.uniform(0.065, 0.24) + drift
                    sparks.append((born, p, speed, rng.uniform(0.15, 0.42)))
        echo_parts = layout(kind) if style == "echo" else []
        for f in range(first, last + 1):
            u = (f - first) / (last - first)
            if style == "silk":
                # Animate the two scarf tails under gravity and a crosswind. Each
                # joint follows its previous world position, constrained by its neighbor.
                knot = anchor(f).translation
                count = e["count"]
                pitch = scale / count
                phase = f * 0.32 + scale * 6.2
                if f == first:
                    silk = [knot + Vector((-j * pitch, -j * pitch * 0.21, 0)) for j in range(count + 1)]
                    speed = [Vector((0, 0, 0)) for _ in silk]
                silk[0] = knot
                for j in range(1, count + 1):
                    breeze = math.sin(phase - 0.74 * j)
                    start = silk[j - 1]
                    prev = silk[j]
                    pull = Vector(
                        (
                            -0.14,
                            -0.058 + breeze * 0.054 + 0.04 * math.sin(f * 0.115),
                            0.033 * math.cos(phase - j * 0.46),
                        )
                    )
                    v = prev + speed[j] * 0.72 + pull - start
                    v.x = min(v.x, -0.117)
                    end = start + v.normalized() * pitch
                    speed[j] = (end - prev) * 0.85
                    silk[j] = end
                    twist = 16 * math.cos(phase * 0.82 - 0.76 * j)
                    frame = aim((start + end) * 0.5, end) @ rot((0, 0, twist))
                    key(
                        f"knot{j}",
                        frame,
                        [0.058, e["width"] * (1 - 0.21 * j / count), pitch + 0.034],
                        accent if j == count - 1 else color,
                        0.42,
                    )
            elif style == "petals":
                air = min(
                    1,
                    (last - f) / 7 if last < take["frames"] - 1 else 1,
                    (f - first) / 7 if first else 1,
                )
                for j, (d, length, speed) in enumerate(shards):
                    h = 2 * math.pi * (u * speed + j * 0.254)
                    dx = (j * 11.481) % 29 - 14.5 + (0.5 - u) * length * 4
                    y = 8.9 * ((j * 0.316 + 1.3 - u * 1.08 * speed) % 1)
                    z = -2.1 - (1 + d.z) * 4.5 + math.sin(h) * 1.8
                    p = Vector((dx, y + 0.39 * math.cos(2 * h), z))
                    w = 0.057 * (1 + speed) * air * max(0, min(1, y, 8.9 - y))
                    key(
                        f"petal{j}",
                        tr(p) @ rot((h * 50, j * 62 + u * 88, h * 70)),
                        [w * 0.76, w * 0.19, w * 1.74],
                        accent if j % 3 == 1 else color,
                        1.32,
                        "gem",
                    )
            elif style == "bind":
                # Both players share this track. Slide the source along the blades,
                # then release each spark with the instantaneous motion of the lock.
                path = e["path"]
                tick = f - first
                if tick < len(path):
                    at = Vector(path[tick])
                    power = scale * (0.71 + 0.29 * math.cos(tick * 1.63))
                    key("ember", tr(at), [power * 0.32] * 3, core, 11, "ball")
                    for k, angle in enumerate((3, 65, 138)):
                        key(
                            f"glint{k}",
                            tr(at) @ rot((0, 0, angle + 15 * math.sin(tick / 6))),
                            [
                                power * (2.18 if k == 0 else 0.85),
                                0.029 * power,
                                0.036 * power,
                            ],
                            core if k == 0 else accent,
                            7,
                            "needle",
                        )
                for j, (d, length, speed) in enumerate(shards):
                    born = int(j * len(path) / len(shards))
                    dt = tick - born
                    life = 5 + round(speed * 6)
                    if 0 <= dt < life:
                        start = Vector(path[born])
                        drift = start - Vector(path[max(0, born - 1)])
                        v = (d + Vector((0, 0.38, 0))) * length * 0.13 + drift * 0.48
                        g = Vector((0, -0.029, 0))
                        spot = start + v * dt + g * dt * dt
                        fade = (1 - dt / life) ** 0.83
                        line(
                            f"filing{j}",
                            spot,
                            spot + (v + 2 * dt * g) * fade * 1.33,
                            (0.047 + 0.014 * (j % 2)) * fade * scale,
                            (accent, core, color, "FF972A")[j % 4],
                            5.2,
                        )
            elif style == "ascend":
                center = anchor(f).translation
                center.y = 0.04
                for j, (d, extent, speed) in enumerate(shards):
                    rise = (u * 1.67 * speed + j * 0.41) % 1
                    phase = j * 2.39996 + u * 3.65 * speed
                    v = Vector((math.cos(phase), 0, math.sin(phase)))
                    here = center + v * (1.3 + 0.35 * extent) * (1 - 0.23 * rise)
                    here.y += 6 * rise * rise
                    w = (math.sin(math.pi * rise) * min(1, u * 5, (1 - u) * 7)) ** 0.8
                    line(
                        f"cinder{j}",
                        here,
                        here + Vector((0, w * rise * 1.05, 0)),
                        w * 0.046,
                        core if j % 4 == 0 else color,
                        4,
                    )
                for j in range(3):
                    rise = (u * 2.8 + j / 3) % 1
                    power = scale * math.sin(math.pi * rise) * min(1, u * 5, (1 - u) * 5)
                    m = tr(center + Vector((0, rise * 1.02, 0))) @ rot(
                        (89, 7 * math.sin(j), u * 400 + j * 120)
                    )
                    r = 2.93 - 1.46 * rise
                    key(
                        f"spiral{j}",
                        m,
                        [r, r, 0.4 * power],
                        accent if j == 1 else color,
                        3.5,
                        "arc",
                    )
            elif style == "ward":
                # Moving rim and boss, independent released sparks via the paired burst.
                base = tr(offset)
                if kind == "R6":
                    base = base @ rot((-90, 0, 0))
                for j in range(2):
                    t = max(0, (u - j * 0.16) / (1 - j * 0.16))
                    radius = scale * (0.23 + 1.95 * (1 - (1 - t) ** 3))
                    m = base @ tr((0, 0, -0.12 * t)) @ rot((0, 0, 156 * t + 180 * j))
                    key(
                        f"shock{j}",
                        m,
                        [radius, radius, 0.4 * scale * (1 - t) ** 2],
                        core if j == 0 else accent,
                        3.7,
                        "arc",
                        True,
                    )
                for j in range(12):
                    m = (
                        base
                        @ rot((0, 0, 30 * j + 22 * u))
                        @ tr(((0.17 + 0.94 * u**0.56) * scale, 0, -0.24 * u))
                    )
                    key(
                        f"glint{j}",
                        m,
                        [0.33 * (1 - u) ** 2, 0.044 * (1 - u), 0.024],
                        color if j % 2 else core,
                        4,
                        "needle",
                        True,
                    )
            elif style == "charge":
                base = tr(offset)
                power = scale * (0.12 + 0.88 * u**0.6)
                ring(
                    "orbit",
                    base @ rot((40 * math.sin(u * 6), u * 230, 0)),
                    0.79 * power,
                    0.045 * power,
                    color,
                    True,
                    16,
                )
                ring(
                    "halo",
                    base @ rot((u * 245, 30, -22)),
                    0.61 * power,
                    0.022 * power,
                    core,
                    True,
                    14,
                )
                key(
                    "spark",
                    base @ tr((0, -0.24, -0.19)),
                    [0.73 * power] * 3,
                    color,
                    4,
                    "ball",
                    True,
                )
                for j, (d, length, speed) in enumerate(shards[:10]):
                    frac = (u * 2 * speed + j * 0.13) % 1
                    p = Vector(offset) + d * (0.37 + 1.35 * (1 - frac)) * scale
                    line(
                        f"wisp{j}",
                        p,
                        p + d * 0.23 * power,
                        0.04 * power,
                        accent if j % 4 == 0 else color,
                        3,
                        True,
                    )
                if showcase:
                    # Dual counter-rotating crescents tied to the moving wrist.
                    for j in range(3):
                        phase = 120 * j + u * 240
                        m = base @ rot((17, -18 + 32 * math.sin(u * 5), phase)) @ tr((0, 0, 0.17 * power))
                        radius = power * (2.24 - 0.26 * j)
                        key(
                            f"crown{j}",
                            m,
                            [radius, radius * 0.75, 0.7 * power],
                            accent if j == 0 else core,
                            3.1,
                            "arc",
                            True,
                        )
                    for j in range(15):
                        t = (j / 15 + u * 0.77) % 1
                        m = (
                            base
                            @ rot((u * 170 + 35 * j, 41 * j, 360 * t))
                            @ tr((power * (1.64 - 1.21 * t), 0, 0))
                        )
                        key(
                            f"comet{j}",
                            m,
                            [0.045 * power, 0.2 * power, 0.038 * power],
                            core if j % 3 else accent,
                            3,
                            "gem",
                            True,
                        )
            elif style == "trail":
                for j in range(min(f - first, e.get("length", 5))):
                    prev = anchor(f - j - 1).translation
                    now = anchor(f - j).translation
                    w = scale * (1 - j / e.get("length", 5)) * (1 - u**4)
                    if e.get("velocity"):
                        w *= min(1, (now - prev).length / e["velocity"])
                    line(f"streak{j}", prev, now, w * 0.35, core if j == 0 else color, 4)
                    line(
                        f"edge{j}",
                        prev + Vector((0, 0.35 * w, 0)),
                        now + Vector((0, 0.32 * w, 0)),
                        0.065 * w,
                        accent,
                        3,
                    )
                    for line_type in ("streak", "edge"):
                        bucket[line_type + str(j)]["history"] = {
                            "part": part,
                            "offset": offset,
                            "lag": j,
                            "edge": line_type == "edge",
                        }
            elif style == "embers":
                for j, (born, pos, vel, life) in enumerate(sparks):
                    dt = (f - born) / take["fps"]
                    if 0 <= dt < life:
                        power = scale * (1 - dt / life) ** 0.72 * (1 - u**5)
                        start = pos + dt * vel - Vector((0, 9 * dt * dt, 0))
                        start.y = max(0.035, start.y)
                        direction = (vel - Vector((0, 18 * dt, 0))).normalized()
                        name = f"ember{j}"
                        line(
                            name,
                            start,
                            start + direction * power * (0.13 + 0.021 * vel.length),
                            0.049 * power,
                            (accent, core, color)[j % 3],
                            4.1,
                        )
                        bucket[name]["release"] = {
                            "part": part,
                            "frame": born,
                            "offset": offset,
                            "origin": list(pos),
                        }
            elif style == "echo":
                for j, lag in enumerate((2, 4)):
                    if f < first + lag:
                        continue
                    bodies = samples[f - lag]["actors"][owner]["body"]
                    power = (1 - u**2) ** 0.6 * (0.72 if j else 0.86)
                    for k, d in enumerate(echo_parts):
                        name = d["name"]
                        tag = f"echo{j * len(echo_parts) + k}"
                        key(
                            tag,
                            bodies[name],
                            Vector(d["size"]) * power,
                            color if not j else "7367FF",
                            1.83 if not j else 0.82,
                        )
                        bucket[tag].update(surface="echo", transparency=0.79 if not j else 0.89)
            elif style == "quake":
                # Freeze at the contact frame. Project onto the floor, leaving the hand free to recoil.
                base = origin.translation.copy()
                base.y = e.get("floor", 0.023)
                rise = 1 - (1 - u) ** 3
                for j in range(2):
                    radius = scale * (0.30 + (5.4 - 1.1 * j) * rise)
                    if u < 0.68 + 0.15 * j:
                        key(
                            f"shock{j}",
                            tr(base + Vector((0, 0.05 * j, 0))) @ rot((90, 0, 0)),
                            [radius, radius, 0.28 * scale],
                            core if j == 0 else color,
                            1.7 if j else 2.8,
                            "hoop",
                        )
                for j, (direction, length, rate) in enumerate(shards):
                    drift = Vector((direction.x, 0, direction.y)).normalized()
                    point = base + drift * length * 0.87 * rise
                    lift = scale * (0.35 + rate) * math.sin(math.pi * u) ** 0.7 * (1 - u)
                    if j % 2:
                        key(
                            f"shale{j}",
                            tr(point + Vector((0, lift, 0))) @ rot((u * 290, 53 * j, u * 344)),
                            [scale * (1 - u) * n for n in (0.17, 0.25, 0.18)],
                            "37213A",
                            0,
                            "gem",
                        )
                    else:
                        line(
                            f"ember{j}",
                            point,
                            point + drift * 0.1 + Vector((0, lift * 1.6, 0)),
                            scale * 0.035 * (1 - u),
                            accent if j % 4 else color,
                            3,
                        )
            elif style == "burst":
                t = 1 - (1 - u) ** 3
                radius = (0.22 + 2.69 * t) * scale
                base = origin @ rot(e.get("r", [0, 0, 0]))
                ring(
                    "wave",
                    base,
                    radius,
                    0.115 * (1 - u) ** 2 * scale,
                    color,
                    segments=30,
                )
                if u < 0.49:
                    key(
                        "flash",
                        origin,
                        [1.45 * scale * (1 - u / 0.49)] * 3,
                        core,
                        7,
                        "ball",
                    )
                for j, (d, length, speed) in enumerate(shards):
                    h = min(1, u / speed)
                    p = d * length * (0.08 + 1 - (1 - h) ** 2)
                    v = (0.08 + 0.78 * (1 - h)) * scale
                    if h < 1:
                        line(
                            f"ray{j}",
                            base @ p,
                            base @ (p + d * v),
                            (0.062 + 0.042 * (j % 2)) * scale * (1 - h),
                            accent if j % 3 == 1 else (core if j % 3 == 2 else color),
                            4,
                        )
                if showcase:
                    for j in range(4):
                        a = (
                            base
                            @ rot((22 * (-1) ** j, 32 * math.sin(j * 4), j * 90 + 190 * u))
                            @ tr((0, 0, (j - 2) * u))
                        )
                        r = (0.6 + 3.9 * (1 - (1 - u) ** (3 + j))) * scale * (1 - j * 0.109)
                        key(
                            f"crown{j}",
                            a,
                            [r, r, 0.36 * scale * min(1, (1 - u) * 3.2)],
                            core if j % 2 else accent,
                            3.1,
                            "arc",
                        )
                    for j in range(28):
                        a = base @ rot((0, 0, j * 360 / 28 + 23 * u)) @ rot((0, ((j * 13) % 76) - 38, 0))
                        rr = (0.4 + (0.74 + 0.17 * (j % 5)) * 3.7 * (1 - (1 - u) ** 2)) * scale
                        w = scale * (1 - u) ** 2
                        key(
                            f"shear{j}",
                            a @ tr((rr, 0, 0)),
                            [w * (0.48 + 0.27 * (j % 4)), 0.074 * w, 0.038 * w],
                            core if j % 4 else accent,
                            4.0,
                            "needle",
                        )
            elif style == "footfall":
                # Sample once on landing. Dust should stay on the floor as the boot lifts.
                for j, (d, length, speed) in enumerate(shards):
                    direction = Vector((d.x, 0, d.y))
                    distance = 0.48 + length * 0.34 * (1 - (1 - u) ** 3)
                    p = origin.translation + direction * distance
                    p.y += 0.018 + scale * 0.54 * speed * u * (1 - u)
                    if j % 3:
                        width = 0.027 * scale * (1 - u) ** 2
                        line(f"skid{j}", p - direction * (0.31 * scale * (1 - u)), p, width, color, 2.3)
                    else:
                        w = 0.1 * scale * speed * (1 - u * u)
                        key(
                            f"grit{j}",
                            tr(p) @ rot((270 * u, j * 41, u * 140)),
                            [w, w * 0.48, w * 1.8],
                            accent,
                            0.3,
                        )
            elif style == "debris":
                for j, (d, length, speed) in enumerate(shards):
                    p = Vector((d.x, abs(d.y), d.z)) * length * u * speed * 1.45
                    p.y -= 4.905 * ((f - first) / take["fps"]) ** 2
                    p += origin.translation
                    p.y = max(0.055, p.y)
                    size = scale * (1 - u**3) * (0.07 + 0.07 * speed)
                    key(
                        f"chip{j}",
                        tr(p) @ rot((550 * u * speed, 98 * j, u * 300)),
                        [size, size * 0.8, size * 1.5],
                        color,
                        0,
                    )
            elif style == "bolt":
                p = origin.translation.lerp(Vector(e["to"]), u)
                key("ball", tr(p), [0.65 * scale] * 3, core, 6, "ball")
                line(
                    "tail",
                    p,
                    origin.translation.lerp(p, max(0, 1 - 0.22 / max(0.001, u))),
                    0.26 * scale,
                    color,
                    3,
                )
            else:
                raise ValueError(f"Unknown effect {style}")
        if style in ("burst", "debris", "bolt", "quake", "footfall") and "point" not in e:
            for item in bucket.values():
                item["release"] = {
                    "part": part,
                    "frame": first,
                    "offset": offset,
                    "origin": list(origin.translation),
                }

    for index, effect in enumerate(take.get("fx", [])):
        if level(effect.get("minTier", 1)) <= take.get("detail", {}).get("vfx", 3):
            add_effect(index, effect)
    if (
        take.get("exchanges")
        or take.get("breakables")
        or any(d["kind"] == "dial" for d in take.get("layers", []))
    ):
        from impact import tracks as reactions

        tracks.extend(reactions(take, samples))
    if any("expression" in a or a.get("streamers") for a in take["actors"]):
        from performance import attachments

        tracks.extend(attachments(dict(take, rig=kind), samples))
    if take.get("strikes") and not take.get("blocking"):
        from kinetic import tracks as strike_tracks

        tracks.extend(strike_tracks(take, samples))
    if take.get("volleys") and not take.get("blocking"):
        from volley import tracks as volley_tracks

        tracks.extend(volley_tracks(take, samples))
    return trim(take, tracks)
