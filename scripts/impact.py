"""Material responses driven by measured exchange paths. Geometry is in Roblox axes."""

import itertools
import math
import random

from mathutils import Matrix, Vector
from motion import aim, cf, rot, tr, r6name
from exchange import clamp, ease

PALETTES = {
    "steel": ("FFF7C8", "FF942B", "854AED"),
    "ward": ("D8FFFF", "12DCDC", "2674F7"),
    "glass": ("EBFFFF", "54EDFF", "6966FF"),
    "stone": ("FFEFB4", "FF752D", "A52C36"),
}
TAU = math.tau
UP = Vector((0, 1, 0))


def seed(t, name):
    return t.get("seed", 58) + sum((i + 1) * ord(c) for i, c in enumerate(name))


def specs(t, samples):
    events = {r["id"]: r for r in samples[0].get("direction", {}).get("events", [])}
    for q in t.get("exchanges", []):
        yield q, events[q["id"]]


def palette(q):
    return q.get("colors", PALETTES[q.get("material", "steel")])


def score(t, samples):
    """Schedule separately editable transients and reflections at the projected strike."""
    tier = t["detail"].get("sfx", 3)
    if t.get("blocking"):
        return
    cues = t.setdefault("sfx", [])
    for q, r in specs(t, samples):
        if not q.get("sound", True):
            continue
        name = q["id"]
        pan = clamp((r["screen"][0][0] - 0.5) * 1.5, -0.83, 0.83)
        pitch = clamp(q.get("weight", 1) ** -0.35, 0.65, 1.35)
        gain = q.get("db", -8) + min(3.0, 10 * math.log10(r["strength"]))

        def cue(tag, kind, f, duration, db, p, stereo):
            label = "RX_" + name + "_" + tag
            if not 0 <= f < t["frames"]:
                return
            cues.append(
                dict(
                    name=label,
                    kind=kind,
                    actor=q["actor"],
                    f=f,
                    duration=duration,
                    db=round(gain + db, 3),
                    pan=round(stereo, 4),
                    pitch=round(p, 4),
                    dry=True,
                    _seed=seed(t, label),
                )
            )

        f = q["f"]
        material = q.get("material", "steel")
        if q["kind"] == "evade":
            if tier >= 2:
                cue("Air", "pass", max(0, f - 3), 0.36, -6, 1.1 * pitch, pan * 0.45)
            continue
        cue("Strike", "contact_" + material, f, 0.73, 0, pitch, pan)
        if tier >= 2:
            cue(
                "Body",
                "hit" if material in ("steel", "stone") else "aftershock",
                f,
                0.46,
                -3,
                pitch * 0.83,
                pan * 0.55,
            )
        if tier >= 3:
            echo = (
                "debris" if material in ("stone", "glass") else "steel" if material == "steel" else "tail"
            )
            cue("Fall", echo, f + max(1, round(0.092 * t["fps"])), 0.66, -8, pitch * 1.13, -pan * 0.54)
        if tier >= 4:
            if r["end"] - f >= 4:
                cue("Drag", "scuff", f + 1, (r["end"] - f + 1) / t["fps"], -7, pitch * 0.74, pan)
            cue("Room", "tail", f + max(1, round(0.14 * t["fps"])), 0.81, -8, pitch * 0.67, -pan * 0.78)


class Tracks:
    def __init__(self, t, group, actor):
        self.group, self.actor = group, actor
        self.tracks = {}
        self.t = t

    def add(self, name, f, m, size, color, power, shape="box", tier=1, cost=1, **options):
        if not 0 <= f < self.t["frames"]:
            return
        d = self.tracks.setdefault(
            name,
            dict(
                name="RX." + self.group + "." + name,
                owner=self.actor,
                start=f,
                color=color,
                glow=power,
                shape=shape,
                budget=[tier, cost],
                keys=[],
                **options,
            ),
        )
        if f != d["start"] + len(d["keys"]):
            raise ValueError(f"Gap in impact track {name}")
        d["keys"].append([cf(m), [round(max(0.002, x), 5) for x in size]])


def strike(t, q, r, bank):
    strength = q.get("power", 1)
    if q["kind"] == "evade" or not strength:
        return
    rng = random.Random(seed(t, q["id"]))
    core, color, edge = palette(q)
    f = r["f"]
    fps = t["fps"]
    floor = q.get("floor", 0.0)
    origin = Vector(r["path"][0])
    surface = q["kind"] == "ground"
    scale = strength * math.sqrt(r["strength"])
    velocity = Vector(r["direction"])
    life = max(5, round(fps * 0.48))
    for j in range(life):
        x = j / life
        center = Vector(r["path"][min(j, len(r["path"]) - 1)])
        w = scale * (0.13 + 1.14 * math.exp(-x * 10)) * (1 - x)
        bank.add("light", f + j, tr(center), (0.6 * w,) * 3, core, 5, "ball", spill=390, light=True)
        if surface or q["kind"] == "pulse":
            width = (1 - (1 - x) ** 2) * 6.8 * scale
            bank.add(
                "wave",
                f + j,
                tr((origin.x, floor + 0.06, origin.z)) @ rot((90, 0, 0)),
                (width, width, 0.05),
                color,
                2.6,
                "arc",
                2,
                2,
            )
    count = int(q.get("shards", 28 if surface else 19))
    if not 0 <= count <= 96:
        raise ValueError("Choose 0 to 96 fragments per exchange.")
    for j in range(count):
        angle = TAU * (j + rng.random()) / count
        size = rng.uniform(0.044, 0.145) * scale
        delay = rng.randint(0, max(0, min(6, r["end"] - f))) if j % 3 else 0
        pt = Vector(r["path"][delay])
        d = (
            Vector((math.cos(angle), rng.uniform(0.25, 1.3), math.sin(angle)))
            if surface
            else Vector((math.cos(angle), math.sin(angle) + 0.13, rng.uniform(-0.75, 0.75)))
        )
        impulse = d.normalized() * rng.uniform(4.2, 12.4) * min(1.65, math.sqrt(scale))
        if not surface:
            impulse += velocity * rng.uniform(0.8, 5.8)
        axis = Vector((rng.random(), rng.random(), rng.random())).normalized()
        lifetime = rng.uniform(0.45, 0.93)
        speed = rng.uniform(3, 13)
        tier, cost = (1, 1) if j % 6 == 0 else (2, 2) if j % 2 == 0 else (3, 3)
        faceted = surface or q.get("material") == "glass"
        for k in range(round(fps * lifetime) + 1):
            age = k / fps
            u = clamp(age / lifetime)
            p, v = flight(pt, impulse, age, floor + 0.018, 29.0)
            if faceted:
                transform = tr(p) @ Matrix.Rotation(speed * age + j, 4, axis)
                dim = (size * 0.84, size * 1.65, size * 0.56)
            else:
                transform = aim(p, p + (v.normalized() if v.length > 0.001 else UP))
                dim = (0.5 * size, 0.42 * size, size * (2 + v.length * 0.65))
            shrink = (1 - u * u) ** 1.3
            hue = (color if j % 3 else core) if not surface or j % 3 else "292036"
            bank.add(
                f"fleck{j}",
                f + delay + k,
                transform,
                [x * shrink for x in dim],
                hue,
                0.03 if hue == "292036" else 3.4,
                "gem" if faceted else "needle",
                tier,
                cost,
            )


def flight(point, velocity, age, level, g):
    """An analytic first collision and a damped second arc on a horizontal plane."""
    land = (velocity.y + math.sqrt(velocity.y**2 + 2 * g * max(0.0, point.y - level))) / g
    if age <= land:
        return point + velocity * age - UP * (0.5 * g * age**2), velocity - UP * (g * age)
    time = age - land
    rebound = (g * land - velocity.y) * 0.29
    horizontal = Vector((velocity.x, 0, velocity.z))
    p = point + horizontal * (land + 0.21 * (1 - math.exp(-time * 3.4)))
    p.y = level + max(0.0, rebound * time - 0.5 * g * time**2)
    return p, horizontal * (0.714 * math.exp(-time * 3.4)) + UP * (rebound - g * time if p.y > level else 0)


def debris(t, r, b, bank, index):
    """Break an authored cuboid by wave arrival and settle the pieces on the stage."""
    rng = random.Random(seed(t, r["id"] + str(index)))
    n = b["split"]
    if len(n) != 3 or any(type(x) != int or x < 1 for x in n) or math.prod(n) > 72:
        raise ValueError("Split a breakable along three axes into 1..72 pieces.")
    speed = b.get("waveSpeed", 32)
    floor = b.get("floor", 0)
    if speed <= 0 or min(b["size"]) <= 0:
        raise ValueError("Breakables require positive dimensions and wave speed.")
    base = tr(b["p"]) @ rot(b.get("r", [0, 0, 0]))
    size = Vector([v / a for v, a in zip(b["size"], n)])
    origin = Vector(r["path"][0])
    for j, xyz in enumerate(itertools.product(*(range(a) for a in n))):
        start = base @ tr([(i + 0.5 - num * 0.5) * s for i, num, s in zip(xyz, n, size)])
        pos = start.translation
        d = pos - origin
        first = r["f"] + math.ceil(d.length / speed * t["fps"])
        radial = Vector((d.x, 0, d.z)).normalized()
        kick = radial * rng.uniform(2, 6) + Vector(
            (rng.uniform(-1.8, 1.8), rng.uniform(4, 9), rng.uniform(-1.8, 1.8))
        )
        kick *= b.get("force", 1)
        baseRot = start.to_3x3().to_4x4()
        axis = Vector((rng.random(), rng.random(), rng.random())).normalized()
        spin = rng.uniform(3, 11)
        rest = rot((0, j * 141, 0))
        # A single owner keeps the fracture intact even at mobile quality.
        for f in range(t["frames"]):
            m = start
            if f > first:
                age = (f - first) / t["fps"]
                p, v = flight(pos, kick, age, floor + 0.5 * size.y, 27.0)
                rotation = Matrix.Rotation(spin * age, 4, axis) @ baseRot
                basis = (
                    rotation.to_quaternion()
                    .slerp(rest.to_quaternion(), ease((age - 0.55) / 0.75))
                    .to_matrix()
                )
                p.y = max(p.y, floor + 0.5 * sum(abs(basis[1][k]) * size[k] for k in range(3)))
                m = tr(p) @ basis.to_4x4()
            bank.add(
                f"wall{index}_{j}",
                f,
                m,
                size * 0.989,
                b.get("color", "413954"),
                b.get("glow", 0),
                scenery=True,
            )


def halo(t, d, bank, samples):
    """Compact parallel version of the socket dial for the Studio player."""
    owner = d["actor"]
    part = d["part"] if t["rig"] == "R15" else r6name(d["part"])
    off = d.get("offset", [0, 0, 0])
    if t["rig"] == "R6":
        off = d.get("r6offset", off)
    from layers import interval, PALETTES as mesh_palettes

    core, hue, *_ = d.get("palette", mesh_palettes["dial"])
    for f in range(d["f"], d["end"] + 1):
        gain = interval(d, f)
        m = tr(off) @ rot(d.get("r", [0, 0, 0])) @ rot((0, 0, (f - d["f"]) * d.get("spin", 4)))
        if d.get("world"):
            source = samples[f]["actors"][owner]["body"][part]
            m = source.to_3x3().inverted().to_4x4() @ m
        radius = d["radius"] * gain
        bank.add("dial", f, m, (2 * radius, 2 * radius, 0.08), hue[0], 2.8, "hoop", 2, 2, follow=part)
        for j in range(12):
            g = m @ rot((0, 0, 30 * j)) @ tr((0, radius, 0)) @ rot((0, 0, 35))
            bank.add(
                f"cog{j}",
                f,
                g,
                (0.052 * radius, 0.185 * radius, 0.035 * radius),
                core[0],
                2.5,
                "gem",
                3,
                3 if j % 2 else 2,
                follow=part,
            )


def tracks(t, samples):
    if t.get("blocking"):
        return []
    result = []
    linked = set()
    for q, r in specs(t, samples):
        bank = Tracks(t, q["id"], q["actor"])
        strike(t, q, r, bank)
        for index, b in enumerate(t.get("breakables", [])):
            if b["event"] == r["id"]:
                linked.add(index)
                debris(t, r, b, bank, index)
        result.extend(bank.tracks.values())
    if len(linked) != len(t.get("breakables", [])):
        raise ValueError("Each breakable must refer to an existing exchange.")
    for d in t.get("layers", []):
        if d["kind"] == "dial":
            bank = Tracks(t, "Dial_" + d["id"], d["actor"])
            halo(t, d, bank, samples)
            result.extend(bank.tracks.values())
    return result


def contour(mesh, base, points, slot):
    """A two-edge tapered strip in the local XY plane."""
    rows = []
    for angle, radius, half_width, z in points:
        direction = Vector((math.cos(angle), math.sin(angle), 0))
        center = Vector((0, 0, z))
        rows.append([base @ (center + direction * (radius + side * half_width)) for side in (-1, 1)])
    mesh.rows(rows, [slot])


def draw_dial(mesh, m, radius, n, age):
    # Interleaved split rings, hour marks, a reverse-running diamond register and rays.
    for ring, (r, width, slot) in enumerate(
        ((1, 0.006, 1), (0.955, 0.0025, 0), (0.705, 0.008, 2), (0.69, 0.004, 1), (1.109, 0.0025, 0))
    ):
        for j in range(6):
            a = TAU * j / 6 + (age * 0.037 * (-1) ** ring)
            contour(
                mesh,
                m,
                [(a + i * 0.050, r * radius, width * radius, 0.006 * ring) for i in range(20)],
                slot,
            )
    for j in range(n):
        t = TAU * j / n
        major = j % 3 == 0
        big = j % 6 == 0

        def point(a, r, z=0.0):
            return m @ Vector((math.cos(a) * radius * r, math.sin(a) * radius * r, z))

        width = (0.015 if major else 0.006) * radius
        mesh.tube([point(t, 0.965), point(t, 1.12 if major else 1.03)], [width, 0.002], 0)
        if major:
            a = t - age * 0.094
            mesh.rows(
                [
                    [point(a, 0.712), point(a, 0.712)],
                    [point(a - 0.055, 0.823), point(a + 0.055, 0.823)],
                    [point(a, 0.946), point(a, 0.946)],
                ],
                [0 if big else 1],
            )
            top = 1.55 if big else 1.245
            mesh.rows(
                [
                    [point(t - 0.052, 1.01), point(t + 0.052, 1.01)],
                    [point(t - 0.024, 1.13), point(t + 0.018, 1.13)],
                    [point(t + 0.03, top), point(t + 0.03, top)],
                ],
                [1],
            )
            for sign in (-1, 1):
                mesh.tube(
                    [point(t, 1.07), point(t + sign * 0.065, 1.167), point(t + 0.03, top + 0.09)],
                    [0, 0.009 * radius, 0],
                    0,
                )


def rupture(mesh, d, origin, f, gain, seed, dt):
    rng = random.Random(seed)
    count = d.get("count", 23)
    radius = d["radius"]
    for j in range(count):
        a = TAU * (j + rng.uniform(-0.13, 0.13)) / count
        start = rng.uniform(0.15, 0.39)
        outer = rng.uniform(0.62, 1.08)
        t = clamp((dt - 0.18 * start - rng.uniform(0, 0.05)) / 0.53)
        lift = math.sin(math.pi * t) ** 1.3 * rng.uniform(0.12, 0.43) * radius * gain
        extent = (0.9 + 0.13 * lift) * radius
        w = math.pi * rng.uniform(0.69, 1.10) / count
        local = origin + Vector((0, 0.001 * j / count, 0))

        # The plate starts as floor, heaves up, and settles with the dark seam exposed.
        def point(angle, r, h):
            return local + Vector((math.cos(angle) * r * extent, h, math.sin(angle) * r * extent))

        rim = point(a, start, lift * 0.9)
        deep = point(a, start, -0.024)
        c = point(a + w, outer, lift * 0.06)
        e = point(a - w, outer, lift * 0.09)
        mid = point(a + w * 0.23, outer * 0.68, lift * 0.77)
        mesh.rows([[rim, rim], [mid, e], [c, c]], [j % 2])
        mesh.rows([[rim, mid], [c, c]], [j % 2])
        mesh.rows(
            [[deep, rim], [point(a - w, outer, -0.024), e], [point(a + w, outer, -0.024), c], [deep, rim]],
            [0],
        )
        for idx, (a1, b1) in enumerate(((rim, e), (rim, c), (c, e))):
            k = radius * 0.007 * (0.23 + 0.77 * gain) * (1 - ease((dt - 0.3) / 0.85))
            mesh.tube([a1, (a1 + b1) * 0.5, b1], [0, k, 0], 2 if idx else 3)
        # A thin, branching radial fault stays visible as the emissive edge cools.
        ray = [
            point(a + rng.uniform(-0.079, 0.079), (0.1 + 0.225 * i) * outer * ease(dt * 6), 0.012)
            for i in range(7)
        ]
        mesh.tube(ray, [radius * 0.009 * (1 - i / 6) for i in range(7)], 0)
        mesh.tube([p + UP * 0.015 for p in ray], [radius * 0.004 * gain * (1 - i / 6) for i in range(7)], 2)


def pressure(mesh, d, m, age, gain, seed):
    # A broad angular compression front with tapered, curved speed marks.
    rng = random.Random(seed)
    for j in range(d.get("count", 27)):
        a = rng.uniform(0, TAU)
        scale = d["radius"] * rng.uniform(0.54, 1.18)
        angle = rng.uniform(0.12, 0.56)
        z = rng.uniform(-0.34, 0.34)
        v = clamp(age * rng.uniform(0.95, 1.45))
        radius = scale * (0.18 + 0.96 * (1 - (1 - v) ** 2))
        width = scale * rng.uniform(0.007, 0.037) * gain * (1 - v)
        if j % 3:
            contour(
                mesh,
                m,
                [
                    (
                        a + angle * x / 12 + age * 0.6,
                        radius * (1 - 0.1 * math.sin(x * 0.18)),
                        width * math.sin(math.pi * x / 12) ** 1.5,
                        z,
                    )
                    for x in range(13)
                ],
                j % 3,
            )
        else:
            axis = Vector((math.cos(a), math.sin(a), z))
            mesh.tube([m @ (axis * radius * k) for k in (0.44, 0.74, 1.23)], [0, width * 1.4, 0], 0)


def mesh_pass(d, t, samples, seed):
    kind = d["kind"]
    if d.get("radius", 0) <= 0 or not 1 <= d.get("count", 24) <= 128:
        raise ValueError("A dial, rupture or pressure layer needs a radius and a count of 1..128.")
    if kind == "dial":
        part = d["part"] if t["rig"] == "R15" else r6name(d["part"])
        offset = d.get("offset", [0, 0, 0])
        if t["rig"] == "R6":
            offset = d.get("r6offset", offset)
    else:
        row = next(
            (r for r in samples[0].get("direction", {}).get("events", []) if r["id"] == d["event"]), None
        )
        if row is None or row["f"] != d["f"]:
            raise ValueError("Impact layers must begin on their named exchange.")
        direction = samples[d["f"]]["cam"].to_3x3().to_4x4()

    def draw(mesh, f, gain):
        age = f - d["f"]
        if kind == "dial":
            body = samples[f]["actors"][d["actor"]]["body"]
            frame = body[part]
            if d.get("world"):
                frame = tr(frame.translation)
            m = frame @ tr(offset) @ rot(d.get("r", [0, 0, 0])) @ rot((0, 0, age * d.get("spin", 4)))
            draw_dial(mesh, m, gain * d["radius"], d.get("count", 36), age)
        elif kind == "rupture":
            origin = Vector(row["path"][0])
            origin.y = d.get("floor", 0) + 0.009
            rupture(mesh, d, origin, f, gain, seed, age / t["fps"])
        else:
            origin = Vector(row["path"][min(age, len(row["path"]) - 1)])
            pressure(mesh, d, tr(origin) @ direction, age / (d["end"] - d["f"]), gain, seed)

    return draw
