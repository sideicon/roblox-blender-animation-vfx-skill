"""Coupled beam events. Mesh and Studio responses use the same sampled core and travel times."""

import math
from math import sin, cos, pi, tau
from mathutils import Vector
from beam import clamp, smooth
from motion import aim, matrix, rot, tr
from impact import Tracks

UP = Vector((0, 1, 0))
SURFACE = [("051E4E", 0.17), ("02678F", 0.32), ("00B9B2", 0.67), ("50FCE2", 1.44), ("D6FFFF", 2.42)]
PLASMA = [("1136AA", 0.93), ("00EBDD", 2.37), ("CAFFFF", 3.35), ("FFA327", 3.04)]
PALETTES = {
    "mantle": PLASMA,
    "conduit": PLASMA,
    "breaker": SURFACE,
    "nova": [("B82741", 0.95), ("FF6426", 2.1), ("FFE5A2", 3.2), ("15FFE2", 2.84)],
}


def score(t, e, j, cfg):
    tier = t["detail"].get("sfx", 3)

    def add(tag, f, kind, sec, db, pan=0, pitch=1, level=1):
        if level > tier or f < 0 or f >= t["frames"]:
            return
        t.setdefault("sfx", []).append(
            dict(
                name=f"Field{j:02d}_{tag}",
                kind=kind,
                f=f,
                actor=e.get("actor", t["actors"][0]["id"]),
                duration=sec,
                pan=pan,
                pitch=pitch,
                db=cfg.get("db", 0) + db,
                dry=True,
                _seed=17000 + j * 100 + len(t.get("sfx", [])),
            )
        )

    fps = t["fps"]
    fire, hit, boost, stop = [e[k] for k in ("fire", "hit", "boost", "stop")]
    add("draw", e["f"], "induction", (fire - e["f"]) / fps, -12, -0.13, level=2)
    add("pinch", fire - round(0.25 * fps), "pinch", 0.34, -10, 0.16, level=3)
    add("rip", fire, "pressure", 0.63, -8)
    add("rush", fire, "flyby", (hit - fire + 1) / fps, -10, level=2)
    add("strike", hit, "contact_glass", 0.68, -10, 0.31, 0.82, 2)
    add("echo", hit + round(0.126 * fps), "pressure", 0.95, -14, -0.44, 0.64, 3)
    add("return", boost, "pressure", 0.58, -9, 0.2, 1.28, 2)
    add("fall", stop, "induction", 0.88, -14, -0.1, 0.58, 4)
    if "water" in cfg:
        for n, start in enumerate((hit, boost)):
            for sign in (-1, 1):
                add(
                    f"surf{n}_{sign + 1}",
                    start + round((0.14 + 0.035 * sign) * fps),
                    "whitewater",
                    1.35,
                    -12,
                    sign * 0.74,
                    1.1 + sign * 0.18,
                    3,
                )
        add("foam", stop, "whitewater", 1.42, -14, 0, 0.74, 4)


def compile_fields(t):
    from detail import level

    tier = t["detail"].get("vfx", 3)
    for j, e in enumerate(t.get("fx", []), 1):
        if "resonance" not in e or level(e.get("minTier", 1)) > tier:
            continue
        cfg = e["resonance"]
        if e["kind"] != "beam" or not isinstance(cfg, dict):
            raise ValueError("Use a resonance settings object on a beam.")
        if set(cfg) - {
            "water",
            "shore",
            "height",
            "radius",
            "scale",
            "sound",
            "db",
            "palette",
            "oceanPalette",
            "novaPalette",
            "mantle",
            "conduit",
            "nova",
            "surgeFrames",
            "scenery",
        }:
            raise ValueError("Unknown resonance option.")
        for key in ("scale", "radius", "height"):
            if not 0.01 <= cfg.get(key, 1) <= 30:
                raise ValueError(f"Check resonance {key}.")
        if "water" in cfg and (
            type(cfg["water"]) not in (float, int)
            or not math.isfinite(cfg["water"])
            or cfg.get("shore", 0) < 0
        ):
            raise ValueError("Provide a water height and nonnegative shoreline distance.")
        if type(cfg.get("surgeFrames", 9)) != int or cfg.get("surgeFrames", 9) < 1:
            raise ValueError("Use positive surgeFrames.")
        start, fire, hit, boost, stop, end = [e[k] for k in ("f", "fire", "hit", "boost", "stop", "end")]
        if not 0 <= start < fire < hit <= boost < stop < end < t["frames"]:
            raise ValueError("Check the resonance beam timing.")
        actor = e.get("actor", t["actors"][0]["id"])

        def layer(kind, track, f, last, minimum=3):
            if f >= last or tier < minimum:
                return
            label = f"Field{j:02d}{kind.title()}"
            d = dict(
                id=label,
                kind=kind,
                actor=actor,
                track=f"{j:02d}.beam.{track}",
                f=f,
                end=last,
                source=j - 1,
                minTier=minimum,
            )
            palette = {"nova": "novaPalette", "breaker": "oceanPalette"}.get(kind, "palette")
            if palette in cfg:
                d["palette"] = cfg[palette]
            t.setdefault("layers", []).append(d)

        if cfg.get("mantle", True):
            layer("mantle", "heart", start, stop, 2)
        if cfg.get("conduit", True):
            layer("conduit", "core", fire, stop)
        if cfg.get("nova", True):
            layer("nova", "impact", hit, end)
        if "water" in cfg:
            layer("breaker", "core", fire, min(t["frames"] - 1, end + round(0.4 * t["fps"])), 2)
        if cfg.get("sound", True):
            score(t, e, j, cfg)


def core_at(track, f):
    m, size = track["keys"][f - track["start"]]
    base = matrix(m)
    v = base.to_3x3() @ Vector((0, 0, 0.5 * size[2]))
    return base.translation + v, base.translation - v, base.to_3x3(), size[0]


def path(e, core, n):
    from layers import arrivals_for

    cfg = e["resonance"]
    start, _, _, _ = core_at(core, e["fire"])
    end = Vector(e["to"])
    start.y = end.y = cfg["water"]
    delta = end - start
    offset = cfg.get("shore", 0)
    if delta.length <= offset + 0.1:
        raise ValueError("Shore must leave a horizontal stretch of water before the impact.")
    start += delta.normalized() * offset
    side = (end - start).normalized().cross(UP)
    times = arrivals_for(dict(track="core", point=start, to=end, count=n), dict(core=core))
    return start, end, side, times


def surface(e, layout, f, j, fps, sign):
    """Return a common wave sample for both the Studio crest and the Blender cross section."""
    cfg = e["resonance"]
    a, b, side, times = layout
    u = j / (len(times) - 1)
    lead = (f - times[j]) / fps
    second = (f - e["boost"] - cfg.get("surgeFrames", 9) * u) / fps

    def shape(dt):
        return smooth(dt / 0.36) * (1 - smooth((dt - 0.38) / 1.07))

    first, again = shape(lead), shape(second)
    phase = sign * 0.98 + u * 27 + lead * 4.4
    noise = (
        0.77
        + 0.14 * sin(phase)
        + 0.09 * cos(phase * 2.13)
        + 0.073 * sin(phase * 4.43)
        + 0.048 * sin(phase * 8.39)
    )
    mag = min(1.24, first + 0.93 * again) * smooth(min(u, 1 - u) * 10)
    height = cfg.get("height", 3.2) * noise * mag * (1 + 0.2 * sin(11.74 * u + sign + lead * 4.2))
    distance = (
        (0.45 + cfg.get("radius", 4.4) * smooth(lead / 1.1)) * (1 - 0.53 * again)
        + 0.35 * sin(phase * 1.51)
        + 0.13 * cos(phase * 3.9)
    )
    return a.lerp(b, u) + sign * side * distance, sign * side, height, mag, phase


def response(t, e, j, samples, tracks):
    """Keep the inexpensive shared energy and water cues on the gameplay rig."""
    from detail import ranks

    cfg = e["resonance"]
    name = f"{j + 1:02d}.beam."
    actor = e.get("actor", t["actors"][0]["id"])
    group = Tracks(t, "Field" + str(j + 1), actor)
    # Trade dense segmented curves for the new coherent front.
    tracks[:] = [
        r
        for r in tracks
        if not (
            r["name"].startswith(name)
            and r["name"][len(name) :].startswith(
                (
                    "band.",
                    "twist.1",
                    "twist.2",
                    "shock0.2",
                    "shock1.2",
                    "bow1",
                    "filament1",
                    "shock0.1",
                    "shock1.1",
                    "crown3",
                    "crown4",
                    "wake0.2",
                    "wake1.2",
                )
            )
        )
    ]
    # Mobile keeps the charge field and both impact rings. Reserve parts for the
    # face, connected cloth and three pairs of wakes before filling in small rays.
    for track in tracks:
        if not track["name"].startswith(name):
            continue
        tag = track["name"][len(name) :]
        if tag in ("muzzle.0", "crown0") or tag.startswith(("shear", "streak.")):
            tier, cost = ranks(track)
            if cost == 1:
                track["budget"] = [tier, 2]
    bank = {r["name"]: r for r in tracks}
    core = bank[name + "core"]
    if "water" in cfg:
        n = 20
        layout = path(e, core, n)
        for f in range(e["fire"], min(t["frames"], e["end"] + 1 + round(0.4 * t["fps"]))):
            for sign in (-1, 1):
                for i in range(1, n):
                    p, side, h, _, phase = surface(e, layout, f, i, t["fps"], sign)
                    q = p + side * h * 0.47 + UP * h
                    size = (p - q).length
                    m = aim((p + q) * 0.5, q) if size > 0.001 else tr(p)
                    tier = 2 if i % 3 == 0 else 3
                    group.add(
                        f"Foam{sign}_{i}",
                        f,
                        m,
                        [0.13 * h, 0.32 * h, size],
                        "30EDCB" if i % 2 else "ADFFFB",
                        1.78,
                        "dart",
                        tier,
                        1 if i in (3, 9, 15) else tier,
                        scenery=cfg.get("scenery", True),
                    )
    if cfg.get("conduit", True):
        for f in range(e["fire"], e["stop"] + 1):
            a, b, basis, w = core_at(core, f)
            u = clamp((f - e["boost"]) / cfg.get("surgeFrames", 9))
            gain = sin(pi * u) ** 0.5 + 0.02
            center = a.lerp(b, u)
            size = (2.8 + gain * 2) * w * gain
            group.add(
                "Front",
                f,
                tr(center) @ basis.to_4x4(),
                [size, size, 0.086 * size],
                "64FFF6",
                2.9,
                "hoop",
                2,
                2,
            )
    if cfg.get("mantle", True):
        body = "UpperTorso" if t["rig"] == "R15" else "Torso"
        for f in range(e["f"], e["stop"] + 1):
            power = charge(e, f) * cfg.get("scale", 1)
            for sign in (-1, 1):
                for i in range(4):
                    p = Vector((sign * (0.66 + 0.075 * i), -0.32, 0.46))
                    q = (
                        p
                        + Vector(
                            (sign * (0.5 + i * 0.51), 2.84 - 0.5 * i, 0.62 + sin(i * 2 + f * 0.36) * 0.23)
                        )
                        * power
                    )
                    m = aim((p + q) * 0.5, q) if (p - q).length > 0.001 else tr(p)
                    group.add(
                        f"Flare{sign}_{i}",
                        f,
                        m,
                        [0.076 * power, 0.16 * power, (p - q).length],
                        "11BFCB" if i % 2 else "00EFC7",
                        2.3,
                        "dart",
                        2,
                        2,
                        follow=body,
                    )
    visible = {d["kind"] for d in t.get("layers", []) if d.get("source") == j}
    for k, r in group.tracks.items():
        layer = "breaker" if k.startswith("Foam") else "mantle" if k.startswith("Flare") else "conduit"
        if layer in visible:
            r["studioProxy"] = True
        tracks.append(r)


def charge(e, f):
    warm = smooth((f - e["f"]) / (e["fire"] - e["f"]))
    boost = smooth((f - e["boost"] + 3) / 4)
    last = 1 - smooth((f - e["stop"] + 6) / 6)
    pulse = math.exp(-(((f - e["fire"]) / 3.4) ** 2))
    return (0.93 * warm - 0.56 * smooth((f - e["fire"]) / 9) + 0.31 * boost + 0.26 * pulse) * last


def filament(mesh, path, width, axis, slot=1, edge=2):
    rows = []
    for j, point in enumerate(path):
        tangent = path[min(j + 1, len(path) - 1)] - path[max(0, j - 1)]
        v = tangent.cross(axis).normalized() * width[j]
        rows.append([point - v, point + v * 0.42, point + v])
    mesh.rows(rows, [slot, edge])


def mantle(mesh, t, e, tracks, samples, d, f, gain):
    """Paired vanes bloom behind the shoulders, with threads flowing into the grip midpoint."""
    body = samples[f]["actors"][d["actor"]]["body"]
    m = body["UpperTorso" if t["rig"] == "R15" else "Torso"]
    center = matrix(tracks[d["track"]]["keys"][f - e["f"]][0]).translation
    cfg = e["resonance"]
    scale = cfg.get("scale", 1) * gain
    k = charge(e, f) * scale
    n = 8 if t.get("optimize") != "mobile" else 4
    phase = f * 7.8 / t["fps"]
    for sign in (-1, 1):
        for i in range(n):
            edge = i / (n - 1)
            angle = 0.4 * phase + 1.4 * i + sign
            height = (3.78 - 2.68 * edge + 0.32 * sin(angle * 2.4)) * k
            points = []
            widths = []
            for j in range(16):
                u = j / 15
                radius = (
                    0.68
                    + 0.23 * edge
                    + (0.37 + 2.92 * edge) * k * (1 - (1 - u) ** 1.43)
                    + 0.18 * k * sin(angle + u * 6) * u
                )
                y = -0.38 + u * height + 0.41 * k * sin(u * pi)
                z = 0.44 + (0.51 + edge) * u + 0.33 * k * sin(4.1 * u + angle)
                points.append(m @ Vector((sign * radius, y, z)))
                widths.append(k * (0.083 + 0.22 * (i % 3 == 0)) * sin(pi * u) ** 0.75 * (1 - 0.72 * u))
            filament(mesh, points, widths, m.to_3x3().col[2], 0 if i % 2 else 1, 3 if i % 4 == 1 else 2)
            # Smaller free arcs slide outward along the same trajectories.
            mesh.tube(
                [p + Vector((sign * 0.11 * k, 0.19, 0)) for p in points], [v * 0.113 for v in widths], 2
            )
    # Long intake ribbons are tapered near the face and collapse before release.
    from beam import eye_guard

    guard = eye_guard(samples[f], body["Head"] @ Vector((0, 0.02, -0.57)), 0.61)
    collect = smooth((f - e["f"]) / 13) * (1 - smooth((f - e["fire"] + 6) / 6)) * scale
    if "focus" in e:
        l, r = e["focus"]
        collect *= smooth(max(l - f, f - r) / 4)
    direction = samples[f]["cam"].to_3x3().col[2]
    for i in range(6):
        pts = []
        widths = []
        for j in range(30):
            u = j / 29
            angle = i * tau / 6 - phase * 0.93 + 3.5 * u
            rad = (0.23 + u**1.54 * 2.21) * collect
            p = center + Vector(
                (rad * cos(angle), rad * sin(angle), u**2 * 1.75 + 0.46 * rad * sin(2 * angle + i))
            )
            pts.append(p)
            widths.append(0.031 * collect * sin(pi * u) ** 1.2 * guard(p))
        filament(mesh, pts, widths, direction, 1 if i % 3 else 3, 2)


def conduit(mesh, t, e, core, f, gain):
    a, b, basis, w = core_at(core, f)
    seconds = (f - e["fire"]) / t["fps"]
    second = clamp((f - e["boost"]) / e["resonance"].get("surgeFrames", 9))
    # The casing is open along its length. Short luminous ribs form a moving compression front.
    for strand in range(6):
        rows = []
        for j in range(73):
            u = j / 72
            compression = math.exp(-(((u - second) / 0.103) ** 2)) * sin(pi * second)
            angle = tau * strand / 6 + tau * (u * 1.62 - seconds * 1.1) + sin(u * 19 - seconds * 16) * 0.25
            body = 0.66 + 0.11 * sin(phase := u * tau * 3 - seconds * 11)
            radius = w * (body + compression * 0.61)
            omega = (0.086 + 0.07 * cos(phase)) * sin(pi * u) ** 0.57 * gain
            rows.append(
                [
                    a.lerp(b, u)
                    + basis @ Vector((radius * cos(angle + delta), radius * sin(angle + delta), 0))
                    for delta in (-omega * 1.66, omega * 0.78, omega)
                ]
            )
        mesh.rows(rows, [1 if strand % 2 else 0, 2])
    # Articulated vanes ride the forward face, then fold into the impact.
    fly = clamp((f - e["fire"]) / (e["hit"] - e["fire"]))
    open_w = sin(pi * fly) ** 0.73 * w * gain
    for j in range(14):
        a0 = tau * j / 14 + seconds * 3.8
        rows = []
        for k in range(9):
            v = k / 8
            angle = a0 + 0.28 * v * v
            rad = (0.67 + v * (1.28 + 0.31 * (j % 2))) * open_w
            rows.append(
                [
                    b
                    + basis
                    @ Vector((rad * cos(angle + u), rad * sin(angle + u), (0.18 + v * v * 1.62) * open_w))
                    for u in (-0.095 * sin(pi * v), 0.056 * sin(pi * v), 0.086 * sin(pi * v))
                ]
            )
        mesh.rows(rows, [1 if j % 2 else 3, 2])
    for ring in range(7):
        p = clamp(second - 0.044 * ring)
        center = a.lerp(b, p)
        growth = sin(pi * p) ** 0.5 * w * gain
        radius = (2.32 - 0.17 * ring) * growth
        for j in range(3):
            pts = []
            for k in range(14):
                angle = j * tau / 3 + k * 0.114 + seconds * 4 + ring * 0.341
                pts.append(
                    center
                    + basis
                    @ Vector((radius * cos(angle), radius * sin(angle), 0.1 * radius * sin(k * 0.21)))
                )
            mesh.tube(pts, [growth * 0.023 * sin(pi * k / 13) for k in range(14)], 2 if ring % 2 else 3)


def nova(mesh, t, e, track, f, gain):
    pose, size = track["keys"][f - track["start"]]
    center = matrix(pose).translation
    orient = rot((0, 31, 0)).to_3x3()
    for pulse, start in enumerate((e["hit"], e["boost"])):
        age = clamp((f - start) / (t["fps"] * 1.09))
        power = sin(pi * age**0.74) ** 1.38 * gain
        spin = age * 1.75 + pi * pulse * 0.45
        for j in range(19):
            a = j * tau / 19 + spin
            scale = power * (5.37 + 1.76 * sin(j * 8.62) + 0.38 * pulse)
            cols = []
            for k in range(12):
                u = k / 11
                radius = size[0] * 0.41 + u * scale
                angle = a + 0.67 * u * u + 0.23 * cos(pi * age + 2 * u)
                width = 0.133 * sin(pi * u) * power
                cols.append(
                    [
                        center
                        + orient
                        @ Vector(
                            (
                                radius * cos(angle + v),
                                radius * sin(angle + v),
                                scale * (0.22 + u * 0.64) * cos(j * 4.72 + age * 3),
                            )
                        )
                        for v in (-width, width * 0.47, width)
                    ]
                )
            mesh.rows(cols, [1 if j % 3 else 0, 2 if j % 4 else 3])
            outer = [p[-1] for p in cols]
            mesh.tube(outer, [scale * 0.006 * sin(pi * k / 11) for k in range(12)], 2)


def breaker(mesh, t, e, layout, f, gain):
    n = len(layout[3]) - 1
    for sign in (-1, 1):
        rows = []
        tips = []
        trail = []
        envelope = []
        for j in range(n + 1):
            p, side, h, mag, phase = surface(e, layout, f, j, t["fps"], sign)
            h *= gain
            p.y -= 0.076
            # A tall hollow, overhanging lip. Profile thickness falls as the wave drains.
            curl = 0.64 + 0.29 * sin(phase * 1.41)
            roof = 0.12 * mag * (0.4 + 0.6 * cos(phase * 1.8))
            section = [
                (-1, 0),
                (-0.59, 0.09),
                (-0.25, 0.33),
                (-0.12, 0.61),
                (-0.21, 0.825),
                (-0.52 * curl, 0.99),
                (-0.77 * curl, 1 + roof),
                (-0.97 * curl, 0.88 + roof),
                (-0.91 * curl, 0.78 + roof),
                (-0.78 * curl, 0.85),
                (-0.38 * curl, 0.74),
                (-0.1, 0.68),
                (0.15, 0.49),
                (0.37, 0.22),
                (0.73, 0.071),
                (1, 0),
            ]
            row = [p + (side * x + UP * y) * h for x, y in section]
            rows.append(row)
            tips.append(row[6] + UP * 0.03)
            trail.append(row[2] + UP * 0.024 - side * 0.061)
            envelope.append(h)
            for k in range(4):
                v = (0.37 * j + k * 0.29 + f / t["fps"] * (1.28 + k * 0.14)) % 1
                spray = (
                    row[6]
                    - side * (h * ((0.42 + 0.22 * k) * v + 0.08))
                    + UP * h * (0.06 + (1.24 + k * 0.31) * v - 2.13 * v * v)
                )
                ray = UP * (0.26 - v * 0.65) - 0.185 * side
                r = h * (0.006 + 0.003 * k) * sin(pi * v) ** 0.8
                mesh.tube([spray - ray * 4 * r, spray, spray + ray * 5 * r], [0, r, 0], 4)
            if j % 4 == 0:
                pts = []
                for k in range(7):
                    u = k / 6
                    off = h * (0.07 + 0.18 * sin(phase + j) ** 2) * u
                    pts.append(row[6] - side * h * (u * 0.34) + UP * (off + h * 0.36 * sin(u * 2.71)))
                mesh.tube(pts, [h * 0.032 * (1 - k / 6) for k in range(7)], 3 if j % 2 else 4)
        mesh.rows(rows, [0, 1, 1, 2, 2, 3, 4, 3, 2, 2, 1, 1, 0, 1, 0])
        for j in range(2, n - 2):
            w = envelope[j]
            p = rows[j]
            points = []
            for k in range(5):
                s = k / 4
                v = p[13 - k].lerp(rows[j + (1 if j % 2 else -1)][13 - k], 0.48 * s)
                points.append(v + layout[2] * sign * 0.021)
            amount = (0.41 + 0.39 * sin(2.31 * j + f * 0.22)) ** 2
            mesh.tube(points, [0.011 * w * amount * sin(pi * k / 4) for k in range(5)], 2 if j % 3 else 3)
        for line, slot in ((tips, 4), (trail, 3)):
            mesh.tube(line, [x * 0.013 for x in envelope], slot)
        for k in (2, 4, 6):
            # Veins along the inner wall move through the crest without fresh random seeds.
            path = [
                r[k].lerp(r[k + 1], 0.45 + 0.4 * sin(j * 0.45 + f * 0.28 + k)) - layout[2] * sign * 0.017
                for j, r in enumerate(rows)
            ]
            mesh.tube(path, [x * 0.0055 for x in envelope], 3)
        # Thin reflected streaks spread laterally across the water after the front passes.
        for j in range(1, n):
            p, side, _, mag, phase = surface(e, layout, f, j, t["fps"], sign)
            a, b = layout[:2]
            v = a.lerp(b, j / n) + UP * 0.025 + side * (0.28 + 0.72 * (1 + sin(phase * 2.71)))
            extent = mag * gain * (0.36 + 0.18 * cos(phase))
            mesh.tube([v - side * extent, v, v + side * extent], [0, extent * 0.092, 0], 3)


def sampler(d, t, bank, samples):
    e = t["fx"][d["source"]]
    track = bank[d["track"]]
    kind = d["kind"]
    if kind == "breaker":
        count = {"mobile": 44, "balanced": 70}.get(
            t.get("optimize"), 110 if t["detail"].get("vfx", 3) == 4 else 74
        )
        layout = path(e, track, count)

    def draw(mesh, f, gain):
        if kind == "mantle":
            mantle(mesh, t, e, bank, samples, d, f, gain)
        if kind == "conduit":
            conduit(mesh, t, e, track, f, gain)
        if kind == "nova":
            nova(mesh, t, e, track, f, gain)
        if kind == "breaker":
            breaker(mesh, t, e, layout, f, gain)

    return draw
