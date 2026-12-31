"""Actor-local strike timing, socket release, travelling pressure fronts and impact Foley."""

import math
from math import sin, cos, pi
from mathutils import Vector
from motion import aim, tr, rot, reference, r6name, matrix
from beam import smooth, clamp
from impact import Tracks

UP = Vector((0, 1, 0))
COLORS = ["0C1853", "1946CA", "00BFED", "54FFF0", "FFF5C8", "FF9437", "E43E23", "2C3357"]
KINDS = ("coil", "gauntlet", "slipstream", "paving")


def palette(e):
    colors = e.get("colors", COLORS)
    if len(colors) != 8 or any(
        not isinstance(c, str) or len(c) != 6 or any(a not in "abcdefABCDEF0123456789" for a in c)
        for c in colors
    ):
        raise ValueError("A strike uses eight six-digit RGB colors.")
    return list(zip(colors, [0.3, 0.82, 1.48, 2.56, 3.8, 2.3, 0.84, 0.025]))


def compile_strikes(t):
    seen = set()
    spans = {}
    for i, e in enumerate(t.get("strikes", [])):
        if set(e) - {
            "actor",
            "id",
            "socket",
            "part",
            "offset",
            "r6offset",
            "f",
            "drive",
            "hit",
            "recover",
            "end",
            "hold",
            "snap",
            "form",
            "floor",
            "travel",
            "direction",
            "radius",
            "roll",
            "colors",
            "sound",
            "db",
            "kick",
            "duration",
            "scenery",
        }:
            raise ValueError("Unknown strike parameter.")
        e.setdefault("id", f"Strike{i + 1}")
        e.setdefault("actor", t["actors"][0]["id"])
        e.setdefault("form", "pulse")
        n = e["id"]
        if not n.isascii() or not n.isalnum() or not n[0].isalpha() or len(n) > 23 or n in seen:
            raise ValueError("Give strikes distinct short alphanumeric ids.")
        seen.add(n)
        name = e["actor"]
        if name not in [a["id"] for a in t["actors"]]:
            raise ValueError("Unknown strike actor.")
        if e["form"] not in ("fist", "pulse"):
            raise ValueError("Choose fist or pulse.")
        if "part" in e and "socket" in e:
            raise ValueError("Choose part or socket.")
        e.setdefault("hold", 0)
        e.setdefault("snap", 0)
        if any(type(e.get(k)) != int for k in ("f", "drive", "hit", "recover", "end", "hold")):
            raise ValueError("Use integer strike frames.")
        a, b, c, d, z = [e[k] for k in ("f", "drive", "hit", "recover", "end")]
        if (
            not 0 <= a <= b < c < d <= z < t["frames"]
            or not 0 <= e["hold"] < d - c
            or not 0 <= e["snap"] <= 1
        ):
            raise ValueError("Check strike start, drive, hit, hold, recover and end.")
        if any(max(x, b) < min(y, d) for x, y in spans.setdefault(name, [])):
            raise ValueError("A character's timing windows cannot overlap.")
        spans[name].append((b, d))
        if "direction" in e and (
            len(e["direction"]) != 3 or not 0.001 < Vector(e["direction"]).length < 1e6
        ):
            raise ValueError("Use a nonzero direction.")
        if (
            not 0 < e.get("radius", 1) <= 8
            or not 0 < e.get("travel", 6) <= 300
            or not 0 <= e.get("kick", 0) <= 2
        ):
            raise ValueError("Check strike radius, travel or camera kick.")
        e.setdefault("duration", max(2, round((z - c) * 0.76)))
        if type(e["duration"]) != int or not 2 <= e["duration"] <= z - c:
            raise ValueError("Duration must fit inside the strike tail.")
        if "floor" in e and not math.isfinite(e["floor"]):
            raise ValueError("Floor must be a height.")
        for kind, first, last, tier in [
            ("coil", a, c + 2, 2),
            ("gauntlet", c, c + e["duration"], 2),
            ("slipstream", b, z, 3),
            ("paving", c, z, 3),
        ]:
            if kind == "paving" and "floor" not in e:
                continue
            t.setdefault("layers", []).append(
                dict(
                    id=n + kind.title(),
                    kind=kind,
                    source=i,
                    f=first,
                    end=last,
                    minTier=tier,
                    actor=name,
                    palette=palette(e),
                )
            )


def clock(e, f):
    a, b, c = e["drive"], e["hit"], e["recover"]
    if a < f < b:
        u = (f - a) / (b - a)
        return a + (b - a) * u * (1 - e.get("snap", 0) * (1 - u))
    if b < f < c:
        hold = e.get("hold", 0)
        if f <= b + hold:
            return b
        # Return to a real-time slope at recovery. Neither boundary moves.
        u = (f - b - hold) / (c - b - hold)
        return b + (c - b) * u + hold * u * u * (1 - u)
    return f


def timing(t, actor, f):
    for e in t.get("strikes", []):
        if e["actor"] == actor and e["drive"] <= f <= e["recover"]:
            return clock(e, f)
    return f


def mount(e, rig):
    if "part" in e:
        part = e["part"] if rig == "R15" else r6name(e["part"])
        offset = [0, 0, 0]
    else:
        part, offset = reference(rig)["sockets"][e.get("socket", "RightPalm")]
    return part, Vector(e.get("r6offset" if rig == "R6" else "offset", e.get("offset", offset)))


def path(t, e, samples):
    part, off = mount(e, t["rig"])
    hit = e["hit"]
    m = [s["actors"][e["actor"]]["body"][part] for s in samples]
    p = [k @ off for k in m]
    speed = [0.0] + [(b - a).length * t["fps"] for a, b in zip(p, p[1:])]
    vector = Vector(e.get("direction", p[hit] - p[e["drive"]]))
    if vector.length < 0.001:
        vector = m[hit].to_3x3() @ Vector((0, -1, 0))
    return p, speed, vector.normalized()


def distance(e, f):
    u = clamp((f - e["hit"]) / e["duration"])
    return e.get("travel", 6) * (0.25 * u + 0.75 * (1 - (1 - u) ** 1.45))


def flight(e, origin, v, f):
    u = clamp((f - e["hit"]) / e["duration"])
    gain = (0.38 + 0.73 * smooth(u / 0.25)) * (1 - smooth((u - 0.64) / 0.36))
    p = origin + v * distance(e, f)
    return aim(p, p + v, e.get("roll", 0) + 22 * sin(pi * u)), e.get("radius", 1) * gain, u


def camera(t, samples):
    for e in t.get("strikes", []):
        if not e.get("kick"):
            continue
        for i in range(e["hit"], e["end"] + 1):
            s = samples[i]
            if i > e["hit"] and s["cut"]:
                break
            dt = (i - e["hit"]) / t["fps"]
            a = e["kick"] * math.exp(-11 * dt) * (1 - smooth((i - e["hit"]) / max(1, e["end"] - e["hit"])))
            s["cam"] = (
                s["cam"]
                @ tr((0.05 * sin(47 * dt) * a, 0.069 * cos(41 * dt) * a, 0.38 * cos(30 * dt) * a))
                @ rot((0.2 * a, 0, -1.45 * cos(33 * dt) * a))
            )


def axes(v):
    front = Vector((v.x, 0, v.z))
    if front.length < 0.001:
        front = Vector((0, 0, -1))
    front.normalize()
    return front, front.cross(UP)


def ground(e, origin, v, f, i, sign):
    # An expanding chevron of raised plates. Travel is in studs and time in frames.
    front, side = axes(v)
    u = i / 11
    wait = e["duration"] * (0.04 + 0.68 * u)
    age = clamp((f - e["hit"] - wait) / max(1, (e["end"] - e["hit"] - wait) * 0.79))
    power = sin(pi * age) ** 1.35
    radius = e.get("radius", 1)
    center = origin.copy()
    center.y = e["floor"]
    at = center + front * (u * e.get("travel", 6)) + side * sign * (0.54 + 0.41 * u + power * 0.59) * radius
    at.y += (-0.14 + (0.53 + 0.22 * sin(3 * i + sign)) * power) * radius
    return aim(at, at + front) @ rot(
        (power * (18 + 14 * sin(i * 3)), sign * 8, sign * power * (24 + 8 * i % 17))
    ), power


def wave(e, index, f):
    a = (f - e["hit"]) / (e["end"] - e["hit"])
    q = clamp((a - 0.11 * index) / (0.56 + 0.13 * index))
    size = (0.46 + 1.57 * (1 - (1 - q) ** 2)) * e.get("radius", 1)
    z = distance(e, f) * (0.81 - 0.36 * index)
    return q, size, z


def tracks(t, samples):
    for j, e in enumerate(t.get("strikes", [])):
        group = Tracks(t, e["id"], e["actor"])
        layers = {q["kind"] for q in t.get("layers", []) if q.get("source") == j}
        p, speed, v = path(t, e, samples)
        b = e["hit"]
        c = e.get("colors", COLORS)
        origin = p[b]
        r = e.get("radius", 1)
        part, off = mount(e, t["rig"])
        release = dict(part=part, offset=list(off), frame=b, origin=list(origin))
        for f in range(e["f"], b + 1):
            power = smooth((f - e["f"]) / max(1, b - e["f"]))
            size = 0.11 + 0.39 * power + 0.19 * clamp(speed[f] / 30)
            group.add(
                "Source", f, tr(off), [size] * 3, c[3], 2.8, "ball", follow=part, light=True, spill=158
            )
            for i in range(2):
                m = tr(off) @ rot((64, -42 + 25 * i, 16 * f + 130 * i))
                group.add(
                    f"Coil{i}",
                    f,
                    m,
                    [1.97 * size, 2.5 * size, 0.62 * size],
                    c[3 + 2 * i],
                    2.6,
                    "arc",
                    2,
                    2,
                    follow=part,
                    studioProxy="coil" in layers,
                )
        for f in range(b, e["end"] + 1):
            m, g, u = flight(e, origin, v, f)
            dt = (f - b) / max(1, e["end"] - b)
            if f <= b + e["duration"]:
                proxy = "gauntlet" in layers
                group.add(
                    "Front",
                    f,
                    m,
                    [0.89 * g, 0.84 * g, 1.15 * g],
                    c[2],
                    1.95,
                    "box" if e["form"] == "fist" else "ball",
                    release=release,
                    light=True,
                    spill=66,
                    studioProxy=proxy,
                )
                if e["form"] == "fist":
                    for i in range(4):
                        group.add(
                            f"Plate{i}",
                            f,
                            m @ tr(((i - 1.5) * 0.36 * g, 0.21 * g, -0.51 * g)),
                            [0.33 * g, 0.68 * g, 0.5 * g],
                            c[3],
                            2.2,
                            "box",
                            2,
                            1,
                            release=release,
                            studioProxy=proxy,
                        )
                    group.add(
                        "Brace",
                        f,
                        m @ tr((0, 0, 0.67 * g)),
                        [1.25 * g, 1.12 * g, 0.23 * g],
                        c[5],
                        2.13,
                        "box",
                        2,
                        1,
                        release=release,
                        studioProxy=proxy,
                    )
                for i in range(2):
                    size = (1.9 + i * 0.4) * g
                    group.add(
                        f"Swirl{i}",
                        f,
                        m @ tr((0, 0, g * (0.68 + i * 0.77))) @ rot((0, 0, 121 * i + 16 * f)),
                        [size, size * 0.95, g * 0.64],
                        c[3 + i],
                        2.45,
                        "arc",
                        2,
                        2,
                        release=release,
                        studioProxy="slipstream" in layers,
                    )
            for i in range(2):
                q, radius, z = wave(e, i, f)
                size = radius * 2 * min(1, q * 8, (1 - q) * 7)
                a = origin + v * z
                group.add(
                    f"Wave{i}",
                    f,
                    aim(a, a + v, f * 13),
                    [size, size, size * 0.08],
                    c[5 if i == 0 else 3],
                    2.02,
                    "hoop",
                    i + 1,
                    i + 1,
                    release=release,
                    studioProxy="slipstream" in layers,
                )
            if dt < 0.34:
                for i in range(14):
                    a = i * 2.4
                    u = clamp(dt / 0.34)
                    radial = aim(origin, origin + v).to_3x3() @ Vector((cos(a), sin(a), 0))
                    mid = origin + radial * (0.82 + 2.1 * u) * r + v * u * r
                    size = r * (1 - u) * (0.67 + 0.49 * abs(sin(92 * i)))
                    group.add(
                        f"Star{i}",
                        f,
                        aim(mid, mid + radial),
                        [0.052 * size, 0.065 * size, size],
                        c[4 + i % 2],
                        2.64,
                        "dart",
                        2,
                        2 if i % 2 else 3,
                        release=release,
                        studioProxy="slipstream" in layers,
                    )
            if "floor" in e:
                for sign in (-1, 1):
                    for i in range(12):
                        base, power = ground(e, origin, v, f, i, sign)
                        cost = 1 if i % 3 == 1 else 2 if i % 2 else 3
                        group.add(
                            f"Slate{sign}_{i}",
                            f,
                            base,
                            [0.77 * r * power, 0.27 * r * power, 0.81 * e.get("travel", 6) / 11 * power],
                            c[7],
                            0,
                            "box",
                            2,
                            cost,
                            studioProxy="paving" in layers,
                            scenery=e.get("scenery", True),
                        )
        yield from group.tracks.values()


def pan(frame, p):
    q = frame["cam"].inverted() @ p
    return round(max(-0.81, min(0.81, 0.93 * q.x / max(0.5, -q.z))), 4)


def score(t, samples):
    for j, e in enumerate(t["strikes"]):
        if not e.get("sound", True):
            continue
        h = e["hit"]
        p, speed, v = path(t, e, samples)
        peak = max(speed[e["drive"] : h + 1])
        pitch = 0.82 + 0.37 * clamp(peak / 38)
        gain = 3.8 * clamp(peak / 34) - 3.8 + e.get("db", 0)
        fps = t["fps"]

        def add(label, frame, kind, length, level, volume, tune=1, point=None, move=None):
            if not 0 <= frame < t["frames"] or level > t["detail"].get("sfx", 3):
                return
            q = dict(
                name=e["id"] + "_" + label,
                actor=e["actor"],
                kind=kind,
                f=frame,
                duration=max(0.03, length),
                db=volume + gain,
                pitch=tune,
                pan=pan(samples[frame], p[frame] if point is None else point),
                _seed=31000 + 100 * j + len(t["sfx"]),
                dry=True,
            )
            if move:
                q["panKeys"] = move
            t["sfx"].append(q)

        t.setdefault("sfx", [])
        add("Windup", e["f"], "ratchet", (h - e["f"]) / fps, 2, -13, pitch)
        add("Breath", max(e["f"], h - round(0.2 * fps)), "vacuum", 0.21, 3, -9, 1.37)
        add("Rush", e["drive"], "swish", (h - e["drive"] + 1) / fps, 1, -8, pitch)
        add("Drive", h, "knuckle", 0.47, 1, -3, pitch)
        add("Crack", h, "crack", 0.29, 2, -8, 0.87)
        add("Thump", h + 1, "pressure", 0.67, 3, -8, 0.74)
        end = h + e["duration"]
        route = [[i, pan(samples[i], p[h] + v * distance(e, i))] for i in range(h, end + 1)]
        add("Transit", h, "slipstream", e["duration"] / fps, 2, -9, pitch, move=route)
        add("Reflected", h + round(0.17 * fps), "knuckle", 0.54, 4, -15, 0.68, p[h] - v * 3)
        add("Tail", end - 2, "tail", 0.74, 3, -12, 0.8, p[h] + v * distance(e, end))
        if "floor" in e:
            for k, i in enumerate((1, 5, 9)):
                f = h + round(e["duration"] * (0.04 + 0.68 * i / 11)) + 1
                m, _ = ground(e, p[h], v, f, i, 1 if k % 2 else -1)
                add(
                    f"Tile{k}",
                    f,
                    "flagstone",
                    0.33,
                    3 if k != 1 else 4,
                    -13,
                    0.94 + 0.14 * k,
                    m.translation,
                )
                add(
                    f"Settle{k}",
                    f + round((e["end"] - f) * 0.68),
                    "flagstone",
                    0.24,
                    4,
                    -18,
                    1.25 - 0.12 * k,
                    m.translation,
                )


def measure(t, samples, bank, add, markers, audit):
    for e in t["strikes"]:
        n = e["id"]
        h = e["hit"]
        p, speed, v = path(t, e, samples)
        part, _ = mount(e, t["rig"])
        prefix = "RX." + n + "."
        source = bank[prefix + "Source"]
        front = bank[prefix + "Front"]
        pos = [matrix(m).translation for m, _ in front["keys"]]
        drift = max((q - p[h] - v * distance(e, i)).length for i, q in enumerate(pos, front["start"]))
        err = max(
            ((samples[i]["actors"][e["actor"]]["body"][part] @ matrix(m)).translation - p[i]).length
            for i, (m, _) in enumerate(source["keys"], source["start"])
        )
        if (
            max(drift, err) > 0.00025
            or front["start"] != h
            or source["start"] + len(source["keys"]) - 1 != h
        ):
            raise ValueError("Strike detached from socket or trajectory.")
        peak = max(range(e["drive"], h + 1), key=lambda i: speed[i])
        label = n + " · "
        add(label + "speed", "studs/s", speed)
        add(label + "travel", "studs", [distance(e, i) for i in range(len(samples))])
        add(label + "pose time", "frames", [clock(e, i) for i in range(len(samples))])
        for f, text in [
            (e["drive"], "Drive"),
            (peak, "Top speed"),
            (h, "Release"),
            (h + e["duration"], "Arrival"),
            (e["recover"], "Recover"),
        ]:
            markers.append([f, label + text])
        audit[n] = dict(
            actor=e["actor"],
            hit=h,
            peakFrame=peak,
            peakSpeed=round(speed[peak], 4),
            sourceError=round(err, 7),
            flightError=round(drift, 7),
            holdDrift=round(max((p[i] - p[h]).length for i in range(h, h + 1 + e["hold"])), 6),
            direction=[round(x, 5) for x in v],
        )
