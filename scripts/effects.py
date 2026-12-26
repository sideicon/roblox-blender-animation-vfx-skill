"""Build sparse visual tracks. Attached keys are part-local, released keys are world-space."""

import math
import random

from mathutils import Vector
from motion import aim, cf, r6name, rot, tr


def build(take, kind, samples):
    tracks = []
    rng = random.Random(take.get("seed", 58))

    def add_effect(index, e):
        if e["kind"] == "beam":
            from beam import beam

            beam(e, index, take, kind, samples, tracks)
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
                    (thickness, 2 * radius * math.tan(math.pi / segments) * 1.03, thickness),
                    c,
                    4,
                    "box",
                    follow,
                )

        origin = tr(e["point"]) if "point" in e else tr(anchor(first).translation)
        shards = []
        for j in range(e.get("count", 18)):
            angle = 2 * math.pi * (j + rng.random() * 0.6) / e.get("count", 18)
            d = Vector((math.cos(angle), math.sin(angle), rng.uniform(-0.6, 0.6))).normalized()
            shards.append((d, rng.uniform(1.3, 4.5) * scale, rng.uniform(0.45, 1)))
        for f in range(first, last + 1):
            u = (f - first) / (last - first)
            if style == "charge":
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
                ring("halo", base @ rot((u * 245, 30, -22)), 0.61 * power, 0.022 * power, core, True, 14)
                key("spark", base @ tr((0, -0.24, -0.19)), [0.73 * power] * 3, color, 4, "ball", True)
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
            elif style == "trail":
                for j in range(min(f - first, e.get("length", 5))):
                    prev = anchor(f - j - 1).translation
                    now = anchor(f - j).translation
                    w = scale * (1 - j / e.get("length", 5)) * (1 - u**4)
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
            elif style == "burst":
                t = 1 - (1 - u) ** 3
                radius = (0.22 + 2.69 * t) * scale
                base = origin @ rot(e.get("r", [0, 0, 0]))
                ring("wave", base, radius, 0.115 * (1 - u) ** 2 * scale, color, segments=30)
                if u < 0.49:
                    key("flash", origin, [1.45 * scale * (1 - u / 0.49)] * 3, core, 7, "ball")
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
        if style in ("burst", "debris", "bolt") and "point" not in e:
            for item in bucket.values():
                item["release"] = {
                    "part": part,
                    "frame": first,
                    "offset": offset,
                    "origin": list(origin.translation),
                }

    for index, effect in enumerate(take.get("fx", [])):
        add_effect(index, effect)
    return tracks
