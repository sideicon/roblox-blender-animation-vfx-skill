"""Head-local expression tracks and length-constrained costume streamers for block rigs."""

import math

from mathutils import Vector
from impact import Tracks
from motion import tr, rot, aim, r6name, reference
from beam import smooth


def windows(keys, n, fields):
    if (
        not keys
        or any(type(k.get("f")) is not int or not 0 <= k["f"] < n for k in keys)
        or any(b["f"] <= a["f"] for a, b in zip(keys, keys[1:]))
    ):
        raise ValueError("Use increasing performance keys inside the take.")
    for k in keys:
        if set(k) - {"f", *fields}:
            raise ValueError(f"Unknown performance channel in {k}.")
        for name, x in k.items():
            if name == "f":
                continue
            lo, hi = fields[name]
            if type(x) not in (int, float) or not lo <= x <= hi:
                raise ValueError(f"{name} must be in {lo}..{hi}.")


def channel(keys, name, f, initial=0):
    last = None
    for k in keys:
        if name not in k:
            continue
        if f < k["f"]:
            if not last:
                return initial + (k[name] - initial) * smooth(f / max(1, k["f"]))
            return last[name] + (k[name] - last[name]) * smooth((f - last["f"]) / (k["f"] - last["f"]))
        last = k
    return last[name] if last else initial


def gaze(t, a, d, s):
    target = d.get("target")
    if target is None:
        return 0.0, 0.0
    if isinstance(target, list):
        if len(target) != 3:
            raise ValueError("Choose a world point or an actor socket for the gaze.")
        point = Vector(target)
    else:
        part, off = reference(t["rig"])["sockets"][target.get("socket", "Gaze")]
        point = s["actors"][target["actor"]]["body"][part] @ Vector(off)
    head = s["actors"][a["id"]]["body"]["Head"]
    v = head.inverted() @ point
    return (
        max(-1, min(1, math.atan2(v.x, max(0.01, -v.z)) / 0.73)),
        max(-1, min(1, math.atan2(v.y, max(0.01, math.hypot(v.x, v.z))) / 0.53)),
    )


def face(t, a, samples):
    d = a["expression"]
    keys = d.get("keys", [dict(f=0)])
    fields = {key: (0, 1) for key in ("blink", "focus", "open", "light", "track", "grit")}
    fields.update(x=(-1, 1), y=(-1, 1), brow=(-1, 1))
    windows(keys, len(samples), fields)
    bank = Tracks(t, "Face_" + a["id"], a["id"])
    ink = d.get("ink", "180F2A")
    iris = d.get("iris", "0ED2CE")
    shine = d.get("shine", "B0FFFF")
    origin = Vector(d.get("offset", [0, 0, -0.57]))
    scale = d.get("scale", 1)
    if not 0.2 <= scale <= 3:
        raise ValueError("Face scale must be in 0.2..3.")

    def mark(name, x, y, z, w, h, depth, color, angle=0, light=0, quality=1):
        # Retract darkened glints through the closed eyelid.
        if min(w, h) < 0.0035 and color != ink:
            z = -0.045
        m = tr(origin + Vector((x, y, -z)) * scale) @ rot((0, 0, angle))
        bank.add(
            name,
            f,
            m,
            [w * scale, h * scale, depth * scale],
            color,
            light,
            cost=quality,
            follow="Head",
            scenery=not d.get("onMove", False),
        )

    for f, s in enumerate(samples):

        def val(k, default=0):
            return channel(keys, k, f, default)

        focus = val("focus")
        blink = val("blink")
        energy = val("light") * (1 - blink)
        tx, ty = gaze(t, a, d, s)
        weight = val("track", 1 if "target" in d else 0)
        x = val("x") * (1 - weight) + tx * weight
        y = val("y") * (1 - weight) + ty * weight
        aperture = (1 - blink) * (1 - 0.44 * focus)
        for sign, side in ((-1, "L"), (1, "R")):
            slant = sign * (3 + 9 * focus)
            cx = 0.279 * sign
            cy = 0.007 - blink * 0.021
            px = cx - 0.016 * sign + x * 0.061
            py = cy + aperture * y * 0.027 + math.tan(math.radians(slant)) * (px - cx)
            mark(side + "Socket", cx, cy, 0.012, 0.327, 0.035 + 0.149 * aperture, 0.03, ink, slant)
            mark(
                side + "White",
                cx,
                cy,
                0.035,
                0.256 * (1 - blink * 0.35),
                0.134 * aperture,
                0.016,
                "FFF6E1",
                slant,
                0.27,
            )
            mark(
                side + "Iris",
                px,
                py,
                0.052,
                0.103 * (1 - blink),
                0.137 * aperture,
                0.014,
                iris,
                slant,
                0.47,
            )
            mark(
                side + "Pupil",
                px,
                py,
                0.063,
                0.052 * (1 - blink) * (1 - 0.57 * energy),
                0.124 * aperture,
                0.009,
                ink,
                slant,
            )
            mark(
                side + "Flare",
                px,
                py - 0.018 * aperture,
                0.071,
                0.083 * energy,
                0.072 * energy,
                0.006,
                shine,
                slant,
                3.6,
            )
            mark(
                side + "Glint",
                px - 0.025,
                py + 0.027 * aperture,
                0.078,
                0.034 * (1 - blink),
                0.042 * aperture,
                0.005,
                "FFFFFF",
                0,
                2.3,
            )
            mark(
                side + "Lash",
                cx + sign * 0.018,
                cy + 0.077 * aperture,
                0.085,
                0.349,
                0.027,
                0.007,
                ink,
                slant,
            )
            mark(
                side + "Brow",
                cx + 0.01 * sign,
                0.189 - 0.046 * focus + 0.046 * val("brow") - 0.022 * blink,
                0.098,
                0.397,
                0.065 + 0.02 * focus,
                0.016,
                ink,
                sign * (5 + 17 * focus),
            )
            mark(
                side + "BrowTip",
                cx + 0.229 * sign,
                0.205 + 0.028 * focus + 0.046 * val("brow") - 0.022 * blink,
                0.096,
                0.072,
                0.037,
                0.016,
                ink,
                -sign * 5,
                0,
                2,
            )
            mark(side + "Ray", px, py, 0.092, 0.47 * energy**3, 0.009 * energy, 0.007, shine, slant, 5.8, 2)
            mark(
                side + "Star",
                px,
                py,
                0.093,
                0.009 * energy,
                0.22 * energy**4,
                0.007,
                "FFFFFF",
                slant,
                6.3,
                2,
            )
        mouth = val("open")
        grit = val("grit")
        mark(
            "Mouth",
            0,
            -0.244 - mouth * 0.031,
            0.021,
            0.238 + 0.06 * focus,
            0.026 + 0.13 * mouth + 0.04 * grit,
            0.02,
            ink,
            -3 + focus * 3,
        )
        mark(
            "Teeth",
            0,
            -0.239 + mouth * 0.013,
            0.038,
            (0.253 + 0.009 * focus) * grit,
            (0.032 + 0.017 * mouth) * grit,
            0.009,
            "FFF4D8",
            0,
            0.12,
        )
    return list(bank.tracks.values())


def simulate(t, a, d, samples):
    """Verlet prediction in world space, then enforce link lengths from the moving pin."""
    rig = t["rig"]
    part = d["part"] if rig == "R15" else r6name(d["part"])
    off = Vector(d.get("r6offset", d["offset"]) if rig == "R6" else d["offset"])
    n = d.get("links", 8)
    length = d.get("length", 2.4)
    if (
        type(n) != int
        or not 2 <= n <= 20
        or not 0.15 <= length <= 15
        or not 0.01 <= d.get("width", 0.26) <= 2
    ):
        raise ValueError("Use 2..20 cloth links, 0.15..15 studs of length and 0.01..2 of width.")
    keys = d.get("keys", [{"f": 0}])
    windows(keys, len(samples), {k: (-250, 250) for k in ("x", "y", "z")})
    pins = [s["actors"][a["id"]]["body"][part] @ off for s in samples]
    ds = length / n
    fps = t["fps"]
    sub = max(2, math.ceil(132 / fps))
    dt = 1 / (fps * sub)
    wind = Vector(d.get("wind", [0, 0, 8]))
    g = d.get("gravity", 18)
    if not 0 <= g <= 150:
        raise ValueError("Use gravity from 0 to 150.")
    start = Vector(d.get("axis", [0.1, -0.7, 0.65])).normalized()
    if start.length < 0.999:
        raise ValueError("Cloth needs a nonzero rest axis.")
    nodes = [pins[0] + start * (ds * i) for i in range(n + 1)]
    last = [u.copy() for u in nodes]
    out = []
    for f in range(-round(0.35 * fps), len(samples)):
        idx = max(f, 0)
        chest = "UpperTorso" if rig == "R15" else "Torso"
        collider = samples[idx]["actors"][a["id"]]["body"][chest]
        inv = collider.inverted()
        for step in range(sub):
            alpha = (step + 1) / sub
            pin = pins[max(0, idx - 1)].lerp(pins[idx], alpha)
            time = f - 1 + alpha
            gust = wind + Vector([channel(keys, k, max(0, time)) for k in ("x", "y", "z")])
            p = [pin]
            for i in range(1, n + 1):
                phase = 14 * time / fps - 3.5 * i / n + d.get("phase", 0)
                turbulence = Vector((math.sin(phase * 0.74), math.sin(phase), math.cos(phase))) * d.get(
                    "flutter", 5
                )
                acc = gust + Vector((0, -g, 0)) + turbulence
                p.append(nodes[i] + (nodes[i] - last[i]) * math.exp(-dt * 4.1) + acc * (dt * dt))
            for _ in range(6):
                for i in range(1, n + 1):
                    delta = p[i] - p[i - 1]
                    diff = delta.normalized() * (delta.length - ds)
                    if i == 1:
                        p[i] -= diff
                    else:
                        p[i - 1] += diff * 0.5
                        p[i] -= diff * 0.5
                    local = inv @ p[i]
                    side = d.get("backstop")
                    if side is not None and abs(local.x) < 1.05 and abs(local.y) < 1.18:
                        local.z = max(side, local.z)
                        p[i] = collider @ local
                    p[i].y = max(d.get("floor", 0) + 0.03, p[i].y)
            # Strict projection suppresses stretch on single-frame direction changes.
            for i in range(1, n + 1):
                v = p[i] - p[i - 1]
                p[i] = p[i - 1] + (v.normalized() if v.length > 1e-6 else start) * ds
            last, nodes = nodes, p
        if f >= 0:
            out.append([u.copy() for u in nodes])
    return part, out


def stream(t, a, d, samples, index):
    part, frames = simulate(t, a, d, samples)
    bank = Tracks(t, "Cloth" + str(index) + "_" + a["id"], a["id"])
    for f, pts in enumerate(frames):
        inv = samples[f]["actors"][a["id"]]["body"][part].inverted()
        for i, (p, q) in enumerate(zip(pts, pts[1:])):
            u = i / (len(pts) - 1)
            width = d.get("width", 0.26) * (1 - 0.64 * u * u)
            m = inv @ aim((p + q) * 0.5, q, d.get("roll", 0) + 18 * math.sin(f / t["fps"] * 8 - 4 * u))
            color = d["tip"] if "tip" in d and i == len(pts) - 2 else d.get("color", "D73022")
            bank.add(
                "Link" + str(i),
                f,
                m,
                [width, 0.047, (p - q).length + 0.041],
                color,
                d.get("glow", 0.14),
                follow=part,
                scenery=not d.get("onMove", True),
            )
    return list(bank.tracks.values())


def attachments(t, samples):
    for a in t["actors"]:
        if "expression" in a:
            yield from face(t, a, samples)
        for index, d in enumerate(a.get("streamers", [])):
            yield from stream(t, a, d, samples, index)


def report(t, samples, tracks):
    """Measure the exported guides, including attachment errors after matrix rounding."""
    from motion import matrix
    from resonance import core_at, path

    bank = {q["name"]: q for q in tracks}
    curves = []
    markers = []
    audit = {}

    def add(name, unit, values):
        curves.append(dict(name=name, unit=unit, values=[round(v, 3) for v in values]))

    for a in t["actors"]:
        name = a["id"]
        if "expression" in a:
            d = a["expression"]
            keys = d.get("keys", [])
            for channel_name, label in (("blink", "eyelid closure"), ("light", "eye light")):
                levels = [channel(keys, channel_name, i) for i in range(len(samples))]
                if max(levels) > 0:
                    add(name + " " + label, "%", [v * 100 for v in levels])
                    markers.append(
                        [
                            levels.index(max(levels)),
                            name + " · " + ("Blink" if channel_name == "blink" else "Glint"),
                        ]
                    )
        for index, d in enumerate(a.get("streamers", [])):
            links = d.get("links", 8)
            ds = d.get("length", 2.4) / links
            pieces = [bank[f"RX.Cloth{index}_{name}.Link{k}"] for k in range(links)]
            bone = pieces[0]["follow"]
            off = Vector(d.get("r6offset", d["offset"]) if t["rig"] == "R6" else d["offset"])
            tips = []
            err = gap = stretch = 0.0
            for f, s in enumerate(samples):
                joint = s["actors"][name]["body"][bone]
                anchor = joint @ off
                for i, piece in enumerate(pieces):
                    values, scale = piece["keys"][f]
                    m = joint @ matrix(values)
                    start = m @ Vector((0, 0, ds * 0.5))
                    stop = m @ Vector((0, 0, -ds * 0.5))
                    if i == 0:
                        err = max(err, (start - anchor).length)
                    else:
                        gap = max(gap, (start - anchor).length)
                    stretch = max(stretch, abs((start - stop).length - ds), abs(scale[2] - 0.041 - ds))
                    anchor = stop
                tips.append(anchor)
            speeds = [0] + [(b - a).length * t["fps"] for a, b in zip(tips, tips[1:])]
            add(name + f" cloth {index + 1} tip", "studs/s", speeds)
            if index == 0:
                markers.append([speeds.index(max(speeds)), name + " · Cloth peak"])
            audit[name + f".streamer{index + 1}"] = dict(
                pinError=round(err, 7), maxGap=round(gap, 7), lengthError=round(stretch, 7)
            )
            if max(err, gap, stretch) > 0.00025:
                raise ValueError(f"Check cloth pin and spacing on {name}")
    for j, e in enumerate(t.get("fx", []), 1):
        prefix = f"{j:02d}.beam."
        if "resonance" not in e or prefix + "core" not in bank:
            continue
        owner = e.get("actor", t["actors"][0]["id"])
        core = bank[prefix + "core"]
        heart = bank[prefix + "heart"]
        size = [0.0] * len(samples)
        distance = [0.0] * len(samples)
        gap = drift = 0.0
        for i, (_, scale) in enumerate(heart["keys"], heart["start"]):
            size[i] = scale[0]
        for f in range(e["fire"], e["stop"] + 1):
            start, tip, _, _ = core_at(core, f)
            center = matrix(heart["keys"][f - heart["start"]][0]).translation
            gap = max(gap, (start - center).length)
            if f >= e["hit"]:
                drift = max(drift, (tip - Vector(e["to"])).length)
            distance[f] = (tip - start).length
        if max(gap, drift) > 0.00025:
            raise ValueError("Beam detached from the orb or target.")
        row = dict(emitterGap=round(gap, 7), targetDrift=round(drift, 7))
        if "water" in e["resonance"]:
            times = path(e, core, 20)[3]
            row["waterArrival"] = [round(f, 4) for f in times]
        audit[prefix + "core"] = row
        add(owner + " charge", "studs", size)
        add(owner + " beam length", "studs", distance)
        for key in ("fire", "hit", "boost", "stop"):
            markers.append([e[key], owner + " · " + key.title()])
    if t.get("strikes") and not t.get("blocking"):
        from kinetic import measure

        measure(t, samples, bank, add, markers, audit)
    if t.get("volleys") and not t.get("blocking"):
        from volley import measure as measure_volleys

        measure_volleys(t, samples, bank, add, markers, audit)
    return dict(frames=len(samples), fps=t["fps"], audit=audit, curves=curves, markers=sorted(markers))
