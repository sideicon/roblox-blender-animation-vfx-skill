"""Art-directed Blender detail passes. All deformation is stored in the .blend."""

import itertools
import math
import random
from math import cos, pi, sin

import bpy
from beam import clamp, eye_guard, smooth
from mathutils import Vector
from motion import TO_BLENDER as B
from motion import matrix, reference
import resonance
import kinetic

UP = Vector((0, 1, 0))
X = Vector((1, 0, 0))
Z = Vector((0, 0, 1))


class Drawing:
    """One mesh sample. Topology and material slots must stay constant over time."""

    def __init__(self):
        self.points = []
        self.faces = []
        self.slots = []

    def rows(self, rows, colors, closed=False):
        base = len(self.points)
        count = len(rows[0])
        for j, row in enumerate(rows):
            self.points.extend(row)
            if j:
                for i in range(count if closed else count - 1):
                    a = base + i
                    b = base + (i + 1) % count
                    self.faces.append((a, b, b + count, a + count))
                    self.slots.append(colors[i % len(colors)])
                base += count

    def tube(self, points, widths, slot=0, flat=False):
        axis = (points[-1] - points[0]).normalized()
        side = axis.cross(UP if abs(axis.y) < 0.94 else X).normalized()
        up = side.cross(axis)
        if flat:
            axes = [side, -side]
        else:
            axes = [side, up, -side, -up]
        self.rows(
            [[p + a * w for a in axes] for p, w in zip(points, widths)],
            [slot],
            not flat,
        )


def interval(d, f):
    # Envelope values are keyed in absolute take frames.
    keys = d.get("gain")
    if not keys:
        return 1
    for (a, x), (b, y) in itertools.pairwise(keys):
        if a <= f <= b:
            return x + (y - x) * smooth((f - a) / (b - a))
    return keys[0][1] if f < keys[0][0] else keys[-1][1]


def anchor(d, take):
    if "socket" in d:
        return d.get("actor", take["actors"][0]["id"]) + ".Socket." + d["socket"]
    return d.get("track")


def socket_position(rig, sample, actor, name):
    part, off = reference(rig)["sockets"][name]
    return sample["actors"][actor]["body"][part] @ Vector(off)


def eye_mask(d, take, frame, f, tracks):
    """Taper a fork before it enters the projected eye region, including through cuts."""
    if "protect" not in d:
        return None
    guard = eye_guard(
        frame,
        socket_position(take["rig"], frame, d["protect"], "Gaze"),
        d.get("margin", 0.63),
    )
    if "point" in d:
        root = Vector(d["point"])
    elif "socket" in d:
        root = socket_position(take["rig"], frame, d.get("actor", take["actors"][0]["id"]), d["socket"])
    else:
        tr = tracks[d["track"]]
        m = matrix(tr["keys"][f - tr["start"]][0])
        if tr.get("follow"):
            m = frame["actors"][tr["owner"]]["body"][tr["follow"]] @ m
        root = m.translation

    def attenuate(path, widths):
        factor = 1
        for i, p in enumerate(path):
            factor = min(factor, guard(p + root))
            widths[i] *= factor

    return attenuate


def arcs(d, f, mesh, tracks, seed, mask):
    """Asynchronous arcs. Individual forks stay on their parent even between redraws."""
    t = f - d["f"]
    amount = interval(d, f)
    r = d.get("radius", 1.8)
    width = d.get("width", 0.028) * amount
    n = d.get("count", 4)
    life = d.get("hold", 4)
    start = 0
    if d.get("track"):
        track = tracks[d["track"]]
        start = track["keys"][f - track["start"]][1][0] * 0.41
    for i in range(n):
        phase, step = divmod(t + i * 3, life)
        age = (step + 0.5) / life
        rng = random.Random(seed + i * 3911 + phase * 41)
        theta = 2 * pi * (i + rng.uniform(-0.28, 0.28)) / n + t * 0.063
        bend = rng.uniform(-0.51, 0.51)
        depth = rng.uniform(-0.64, 0.64)
        flat = Vector((cos(theta), sin(theta), depth)).normalized()
        lateral = Vector((-sin(theta), cos(theta), 0))
        outward = flat.cross(lateral)
        length = r * rng.uniform(0.56, 1.04) * (0.65 + 0.35 * amount) * (0.66 + 0.46 * age)
        scale = width * (0.28 + 0.95 * sin(age * pi))
        points, radii = [], []
        for j in range(13):
            u = j / 12
            jitter = (sin(u * pi) ** 0.5) * length
            p = flat * (start + u * length)
            p += lateral * (
                jitter * (rng.uniform(-0.152, 0.152) + 0.093 * sin(10 * u + age * 2)) + length * bend * u**2
            )
            p += outward * jitter * rng.uniform(-0.12, 0.12)
            points.append(p)
            radii.append(scale * (1 - u**1.3) * rng.uniform(0.75, 1.38))
        if mask:
            mask(points, radii)
        mesh.tube(points, radii, 0 if i % 3 else 1)
        for j in (4, 7):
            fork = [points[j]]
            offset = (flat * 0.65 + lateral * (1 if j == 4 else -1) * rng.uniform(0.5, 1.15)) * 0.35
            for k in range(1, 6):
                fork.append(
                    points[j]
                    + length
                    * (
                        offset * k / 5
                        + lateral * rng.uniform(-0.058, 0.058)
                        + outward * rng.uniform(-0.076, 0.076)
                    )
                )
            widths = [0.59 * radii[j] * (1 - u / 5) for u in range(6)]
            if mask:
                mask(fork, widths)
            mesh.tube(fork, widths, 1)


def fissures(d, f, mesh, seed):
    """Branching fractures with a traveling glow front and a persistent dark bed."""
    t = f - d["f"]
    n = d.get("count", 9)
    radius = d.get("radius", 3.8)
    width = d.get("width", 0.068)
    power = interval(d, f)
    rng = random.Random(seed)
    for i in range(n):
        theta = 2 * pi * (i + rng.uniform(-0.35, 0.35)) / n
        direction = X * cos(theta) + Z * sin(theta)
        side = direction.cross(UP)
        length = radius * rng.uniform(0.63, 1.03)
        u = 1 - (1 - clamp((t + 1) / (d.get("grow", 8) * rng.uniform(0.84, 1.31)))) ** 2
        path = [
            direction * (j / 10) * length + side * length * rng.uniform(-0.074, 0.074) * min(1, j)
            for j in range(11)
        ]
        paths = [(path, 0, 1)]
        for j in (3, 6):
            sub = [path[j]]
            for k in range(1, 5):
                sub.append(
                    path[j]
                    + length
                    * (
                        direction * k * 0.033
                        + side * ((1 if j == 3 else -1) * k * 0.061 + rng.uniform(-0.044, 0.044))
                    )
                )
            paths.append((sub, j, 0.47))
        for pts, j, weight in paths:
            grow = clamp((u * 10 - j) / (len(pts) - 1))
            coords, widths = [], []
            for k in range(len(pts)):
                pos = min(grow * (len(pts) - 1), k)
                a = min(int(pos), len(pts) - 2)
                coords.append(pts[a].lerp(pts[a + 1], pos - a))
                widths.append(weight * width * (1 - k / (len(pts) - 1)) ** 0.64 * rng.uniform(0.48, 1.31))
            mesh.tube(coords, [w * 1.55 for w in widths], 2, flat=True)
            mesh.tube(
                [p + UP * 0.008 for p in coords],
                [w * power for w in widths],
                i % 2,
                flat=True,
            )


def ribbon(d, f, mesh, history, guard=None):
    """Build a tapered sweep from subframes of a world-space socket path."""
    life = d.get("length", 6)
    width = d.get("width", 0.32) * interval(d, f)
    rows = []
    edge = []
    strands = [[] for _ in range(d.get("filaments", 0))]
    widths = []
    for k in range(3 * life + 1):
        ix = max(0, f - d["f"] - k / 3)
        a = int(ix)
        b = min(len(history) - 1, a + 1)
        if d.get("smoothPath"):
            u = ix - a

            def cubic(j, a=a, b=b, u=u):
                left, c0, c1, right = (
                    history[i][j] for i in (max(0, a - 1), a, b, min(len(history) - 1, b + 1))
                )
                return c0.lerp(c1, u * u * (3 - 2 * u)) + 0.5 * u * (1 - u) * (
                    (1 - u) * (c1 - left) - u * (right - c0)
                )

            p, v = cubic(0), cubic(1).normalized()
        else:
            p, v = (history[a][j].lerp(history[b][j], ix - a) for j in (0, 1))
        w = width * (1 - k / (3 * life)) ** 1.25
        if d.get("velocity"):
            step = (history[b][0] - history[a][0]).length
            if a > 0:
                step = max(step, (history[a][0] - history[a - 1][0]).length)
            w *= min(1, step / d["velocity"])
        if guard:
            w *= min(guard(p), guard(p + v * w * 0.5), guard(p - v * w * 0.5))
        widths.append(w)
        for j, path in enumerate(strands):
            phase = ix * 1.53 + j * 2.0 + f * 0.32
            side = v.cross(history[b][0] - history[max(0, a - 1)][0]).normalized()
            path.append(p + v * w * (1.21 + j * 0.21 + 0.12 * sin(phase)) + side * w * 0.12 * cos(phase))
        rows.append([p + v * w, p + v * w * 0.62, p - v * w * 0.35, p - v * w])
        edge.append(p + v * w)
    mesh.rows(rows, [0, 1, 2])
    for j, path in enumerate(strands):
        mesh.tube(path, [v * (0.052 - 0.006 * j) for v in widths], j % 2)
    if d.get("velocity"):
        mesh.tube(edge, [v * 0.08 for v in widths], 0)
        return
    mesh.tube(edge, [width * 0.08 * (1 - i / (len(edge) - 1)) for i in range(len(edge))], 0)


def water(d, f, mesh, arrivals, seed):
    """Diverging wakes and radial splash crowns share a faceted wave cross-section."""
    ring = d["kind"] == "splash"
    n = d.get("count", 86)
    height = d.get("height", 3.5 if ring else 1.55) * interval(d, f)
    life = d.get("life", 36 if ring else 24)
    reach = d.get("radius", 8 if ring else 3.6)
    start = Vector(d["point"])
    if not ring:
        span = Vector(d["to"]) - start
        side = span.normalized().cross(UP)
    for sign in [1] if ring else [1, -1]:
        rows, foam = [], []
        for j in range(n + 1):
            rng = random.Random(seed + (j % n if ring else j) * 137 + sign * 5)
            u = j / n
            if ring:
                a = 2 * pi * u
                base = start
                outward = cos(a) * X + sin(a) * Z
                age = (f - d["f"] + 1) / life
                limit = 1
            else:
                base = start + span * u
                outward = side * sign
                age = (f - arrivals[j] + 1) / life
                limit = smooth(min(1, u * 16, (1 - u) * 12))
            phase = 2 * pi * u * (8 if ring else 6) + 0.71 * sign
            t = clamp(age)
            wave = sin(pi * t**0.72) ** 0.88 * limit
            surge = 1 - (1 - t) ** 1.55
            wiggle = 0.16 * sin(phase * 1.9 + 8 * t) + 0.15 * cos(phase * 0.91 - 2 * t)
            distance = 0.43 + reach * surge + wave * (0.24 * wiggle + rng.uniform(-0.124, 0.124))
            h = height * wave * (0.215 + wiggle * 0.38 + rng.uniform(-0.046, 0.082))
            h *= 1 - 0.59 * t
            lip = (0.5 + 0.5 * cos(phase * 1.4 + 3 * t)) ** 3
            foot = base + outward * distance
            curl = (0.65 + 0.71 * t) * h
            # Thin forward crest with a dark back, two midtones, and a white edge.
            profile = []
            for x, y in [
                (-0.9, 0),
                (-0.34, 0.21),
                (-0.09, 0.65),
                (0.03, 0.89),
                (0.17, 1),
                (0.22, 0.87),
                (0.32, 0.58),
                (0.71, 0.16),
                (1.27, 0.018),
                (1.42, 0),
            ]:
                profile.append(foot + outward * (x * wave + curl * y * y) + UP * (h * y - 0.055))
            rows.append(profile)
            foam.append(foot + outward * 1.71 * wave + UP * (0.068 * wave - 0.019))
            if j % 3 != 0:
                # Separated curling sheets lean outwards and break into trailing spindrift.
                cross = outward.cross(UP)
                lift = height * wave * (0.11 + 0.82 * lip + rng.uniform(0.03, 0.33)) * (1 - t**1.6)
                off = rng.uniform(-0.17, 0.17)
                span_width = (0.16 + 0.38 * lip) * wave
                spray = []
                for y in (0.0, 0.26, 0.52, 0.77, 0.93, 1):
                    delta = outward * ((0.24 * t + y * y * 0.47 + 0.5 * t * y) * lift - 0.24 * wave)
                    p = foot + delta + UP * (lift * y - 0.041) + cross * off * y * lift
                    w = (1 - y) ** 1.3 * span_width
                    spray.append(
                        [
                            p + cross * w,
                            p + cross * w * 0.62 + outward * w * 0.4,
                            p - cross * w * 0.83,
                            p - cross * w,
                        ]
                    )
                mesh.rows(spray, [3, 2, 4])
            if j % 2:
                for k in range(3):
                    # Spray detaches at the lip and follows a separate ballistic arc.
                    flight = clamp((age - rng.uniform(0.045, 0.26)) / rng.uniform(0.6, 0.9))
                    a = 4 * flight * (1 - flight) * limit
                    widen = reach * (1 - (1 - flight) ** 1.3) * rng.uniform(0.78, 1.33)
                    lift = height * rng.uniform(0.34, 1.13)
                    p = base + outward * (0.45 + widen) + UP * (lift * a - 0.036)
                    tangent = (outward * reach + UP * (1 - 2 * flight) * 4 * lift).normalized()
                    size = a * rng.uniform(0.024, 0.087)
                    mesh.tube(
                        [p - tangent * size * 3.2, p, p + tangent * size * 2.8],
                        [0, size, 0],
                        4 if k else 3,
                    )
        mesh.rows(rows, [0, 1, 2, 3, 4, 2, 1, 0, 3])
        mesh.tube(foam, [max(0, (p.y - start.y) * 0.88) for p in foam], 3)


def arrivals_for(d, tracks):
    """Project the actual beam tip onto the water path, allowing nonuniform speed."""
    start, end = Vector(d["point"]), Vector(d["to"])
    path = end - start
    if path.length < 0.01 or abs(path.y) > 0.0001:
        raise ValueError("The wake needs two distinct endpoints on the same water plane.")
    curve = []
    if d.get("track"):
        t = tracks[d["track"]]
        for i, (pose, size) in enumerate(t["keys"]):
            tip = matrix(pose) @ Vector((0, 0, -0.5 * size[2]))
            dist = (tip - start).dot(path) / path.length_squared
            if not curve or dist > curve[-1][0]:
                curve.append((dist, i + t["start"]))
        if curve[-1][0] < 0.9999:
            raise ValueError("Wake extends beyond the beam tip.")
    else:
        curve = [(0, d["f"]), (1, d["arrive"])]
    n = d.get("count", 86)
    result = []
    for j in range(n + 1):
        u = j / n
        time = curve[0][1]
        for (x, a), (y, b) in itertools.pairwise(curve):
            if u >= x:
                time = a + clamp((u - x) / (y - x)) * (b - a)
        result.append(time + d.get("delay", 0))
    return result


PALETTES = {
    "arcs": [("9BF8FF", 7.1), ("018BFF", 4.7)],
    "fissures": [("00ACFF", 2.4), ("64FCFF", 3.4), ("0B0C25", 0)],
    "ribbon": [("C6FFFF", 4.8), ("0098FF", 2.8), ("113C9B", 1.1)],
    "wake": [
        ("12386C", 0.34),
        ("046C9D", 0.52),
        ("16B6EA", 0.85),
        ("7AE4FF", 1.45),
        ("DDFFFF", 1.95),
    ],
}
PALETTES["salvo"] = [("63EEFF", 2.8), ("FF3976", 2.6), ("FFF2C4", 4), ("E6A44D", 1.8)]
PALETTES["blade"] = PALETTES["ribbon"]
PALETTES["splash"] = PALETTES["wake"]
PALETTES["dial"] = [("FBFFFF", 3.6), ("1EEFFF", 2.8), ("3855EA", 1.7)]
PALETTES["rupture"] = [("272035", 0), ("40314E", 0), ("F4541F", 2.5), ("FFC98A", 3.6)]
PALETTES["pressure"] = [("EFFFFF", 4.1), ("69EDFF", 2.5), ("306FFF", 1.9)]
PALETTES.update(resonance.PALETTES)
PALETTES.update({k: kinetic.palette({}) for k in kinetic.KINDS})


def sampler(d, take, tracks, samples):
    kind, name = d["kind"], d["id"]
    if kind not in PALETTES:
        raise ValueError(f"{name}: unknown Blender layer {kind}.")
    for field in ("f", "end", "count", "length", "hold"):
        if field in d and type(d[field]) is not int:
            raise ValueError(f"{name}: {field} must be an integer.")
    if not 0 <= d["f"] < d["end"] < len(samples):
        raise ValueError(f"{name}: layer must span at least two frames inside the take.")
    if "gain" in d:
        keys = d["gain"]
        if (
            not keys
            or any(a >= b for (a, _), (b, _) in itertools.pairwise(keys))
            or any(v < 0 for _, v in keys)
        ):
            raise ValueError(f"{name}: gain keys need increasing frames and nonnegative values.")
    if any(
        d.get(k, 1) <= 0
        for k in (
            "count",
            "width",
            "height",
            "length",
            "life",
            "grow",
            "hold",
            "radius",
        )
    ):
        raise ValueError(f"{name}: dimensions, counts and durations must be positive.")
    if "track" in d and d["track"] not in tracks:
        raise ValueError(f"{name}: missing effect track {d['track']}.")
    if kind == "wake":
        if ("arrive" in d) == ("track" in d):
            raise ValueError(f"{name}: supply one of track or arrive for a wake.")
        if "arrive" in d and not d["f"] < d["arrive"] <= d["end"]:
            raise ValueError(f"{name}: arrival must follow the wake start and fall within its range.")
        if "track" in d and not d["track"].endswith(".beam.core"):
            raise ValueError(f"{name}: choose a beam core track for tip-driven timing.")
    if kind == "fissures" and ("socket" in d) == ("point" in d):
        raise ValueError(f"{name}: choose one of point or socket for the fracture center.")
    if kind == "arcs":
        if sum(k in d for k in ("point", "track", "socket")) != 1:
            raise ValueError(f"{name}: choose one of point, track or socket.")
        if "track" in d:
            t = tracks[d["track"]]
            if d["f"] < t["start"] or d["end"] >= t["start"] + len(t["keys"]):
                raise ValueError(f"{name}: arcs must stay inside the source track's lifetime.")
        if anchor(d, take) and anchor(d, take) not in bpy.data.objects:
            raise ValueError(f"{name}: missing anchor {anchor(d, take)}.")
    history = []
    if kind == "blade":
        from blades import study

        edge_at = study(d, take, samples)
        if (
            type(d.get("filaments", 0)) is not int
            or not 0 <= d.get("filaments", 0) <= 6
            or d.get("velocity", 0.37) <= 0
        ):
            raise ValueError("Invalid blade filaments or speed gate.")
    if kind == "ribbon":
        if (
            type(d.get("filaments", 0)) is not int
            or not 0 <= d.get("filaments", 0) <= 6
            or d.get("velocity", 1) <= 0
        ):
            raise ValueError(f"{name}: use 0..6 filaments and a positive velocity threshold.")
        actor = d.get("actor", take["actors"][0]["id"])
        part, off = reference(take["rig"])["sockets"][d["socket"]]
        reduced = take["rig"] == "R6"
        axis = Vector(d.get("r6axis" if reduced else "axis", d.get("axis", [1, 0, 0]))).normalized()
        off = d.get("r6offset" if reduced else "offset", d.get("offset", off))
        if axis.length < 0.99:
            raise ValueError(f"{name}: set a nonzero ribbon axis.")
        for sample in samples[d["f"] : d["end"] + 1]:
            body = sample["actors"][actor]["body"][part]
            history.append((body @ Vector(off), body.to_3x3() @ axis))
    times = arrivals_for(d, tracks) if kind == "wake" else None
    if times and (times[0] < d["f"] - 1 or times[-1] > d["end"]):
        raise ValueError(f"{name}: extend the layer range to cover the moving tip.")
    seed = d.get("seed", take.get("seed", 0) + sum((j + 1) * ord(c) for j, c in enumerate(name)))
    if kind in ("dial", "rupture", "pressure"):
        from impact import mesh_pass

        render = mesh_pass(d, take, samples, seed)
    if kind in resonance.PALETTES:
        render = resonance.sampler(d, take, tracks, samples)
    if kind in kinetic.KINDS:
        from kinetic_mesh import sampler as strike_sampler

        render = strike_sampler(d, take, samples)

    if kind == "salvo":
        from volley import sampler as volley_sampler

        render = volley_sampler(d, take, tracks)

    def draw(f):
        mesh = Drawing()
        if (
            kind in ("dial", "rupture", "pressure", "salvo")
            or kind in resonance.PALETTES
            or kind in kinetic.KINDS
        ):
            render(mesh, f, interval(d, f))
        elif kind == "arcs":
            arcs(d, f, mesh, tracks, seed, eye_mask(d, take, samples[f], f, tracks))
        elif kind == "fissures":
            fissures(d, f, mesh, seed)
        elif kind in ("ribbon", "blade"):
            guard = None
            if d.get("protect"):
                gaze = socket_position(take["rig"], samples[f], d["protect"], "Gaze")
                guard = eye_guard(samples[f], gaze, d.get("margin", 0.47))
            if kind == "blade":
                from blades import sweep

                sweep(d, f, mesh, edge_at, interval(d, f), guard)
            else:
                ribbon(d, f, mesh, history, guard)
        else:
            water(d, f, mesh, times, seed)
        return mesh

    return draw


def build_layers(take, tracks, samples, collection, material, obj):
    root = collection("Detail layers")
    bank = {t["name"]: t for t in tracks}
    names = set()
    for d in take["layers"]:
        name, kind = d["id"], d["kind"]
        if not name or name == "all" or name in names or len(name.encode("utf-8")) > 45:
            raise ValueError("Use unique layer ids of 1–45 bytes. The word all is reserved.")
        names.add(name)
        draw = sampler(d, take, bank, samples)
        group = collection("Detail · " + name, root)
        group["layer_id"] = name
        first, end = d["f"], d["end"]
        base = draw(first)
        mesh = bpy.data.meshes.new("Pass · " + name)
        mesh.from_pydata(base.points, [], base.faces)
        palette = d.get("palette", PALETTES[kind])
        if len(palette) != len(PALETTES[kind]):
            raise ValueError(f"{name}: expected {len(PALETTES[kind])} color-strength pairs.")
        for color, glow in palette:
            mesh.materials.append(material(color, glow))
        if kind == "blade":
            from blades import shade

            shade(mesh, base)
        mesh.polygons.foreach_set("material_index", base.slots)
        mesh.update()
        ob = obj("Pass · " + name, mesh, group)
        ob.visible_shadow = ob.visible_diffuse = ob.visible_glossy = False
        ob.matrix_world = B
        if kind == "arcs" and anchor(d, take):
            c = ob.constraints.new("COPY_LOCATION")
            c.target = bpy.data.objects[anchor(d, take)]
        elif kind == "fissures" and "socket" in d:
            p = socket_position(
                take["rig"],
                samples[first],
                d.get("actor", take["actors"][0]["id"]),
                d["socket"],
            )
            if "offset" in d:
                part, _ = reference(take["rig"])["sockets"][d["socket"]]
                owner = d.get("actor", take["actors"][0]["id"])
                off = d.get("r6offset", d["offset"]) if take["rig"] == "R6" else d["offset"]
                p = samples[first]["actors"][owner]["body"][part] @ Vector(off)
            p.y = d.get("floor", 0.019)
            ob.location = B @ p
        elif kind in ("arcs", "fissures"):
            ob.location = B @ Vector(d["point"])
        for i, s in [(first, 0), (first + 1, 1), (end + 1, 1), (end + 2, 0)]:
            ob.scale = (s, s, s)
            ob.keyframe_insert("scale", frame=i)
        for f in range(first, end + 1):
            geom = base if f == first else draw(f)
            if f != first and (
                len(geom.points) != len(base.points) or geom.faces != base.faces or geom.slots != base.slots
            ):
                raise ValueError(f"{name}: topology changed at {f}.")
            key = ob.shape_key_add(name=f"Frame {f:04}", from_mix=False)
            if f == first:
                keys = mesh.shape_keys
                keys.use_relative = False
            else:
                key.data.foreach_set("co", [v for point in geom.points for v in point])
            key.interpolation = "KEY_LINEAR"
            keys.eval_time = key.frame
            keys.keyframe_insert("eval_time", frame=f + 1)


def inspect_layers(take, samples):
    """Check independently saved timing, topology, render state and live constraints."""
    layers = {c["layer_id"]: c for c in bpy.data.collections if "layer_id" in c}
    if set(layers) != {d["id"] for d in take.get("layers", [])}:
        raise ValueError("Saved detail collections disagree with the take.")
    tests = []
    for d in take.get("layers", []):
        group = layers[d["id"]]
        ob = group.objects[0]
        keys = ob.data.shape_keys
        if (
            group.hide_render
            or ob.hide_render
            or keys.use_relative
            or len(keys.key_blocks) != d["end"] - d["f"] + 1
        ):
            raise ValueError(f"Invalid saved layer {d['id']}.")
        source = anchor(d, take) if d["kind"] == "arcs" else None
        if source and (not ob.constraints or ob.constraints[0].target != bpy.data.objects[source]):
            raise ValueError(f"Detached effect {ob.name}.")
        tests.append((d, ob, keys, source))

    def check_frame(f):
        for d, ob, keys, source in tests:
            live = d["f"] <= f <= d["end"]
            if live != (max(ob.scale) > 0.001):
                raise ValueError(f"{ob.name}: wrong visibility on {f}.")
            if live:
                key = keys.key_blocks[f - d["f"]]
                if abs(keys.eval_time - key.frame) > 0.001 or key.name != f"Frame {f:04}":
                    raise ValueError(f"{ob.name}: timing mismatch on {f}.")
                if (
                    source
                    and (
                        ob.matrix_world.translation - bpy.data.objects[source].matrix_world.translation
                    ).length
                    > 0.00025
                ):
                    raise ValueError(f"{ob.name}: detached anchor on {f}.")
                if d["kind"] == "blade":
                    from blades import definition

                    spec = definition(d, take)
                    limb = samples[f]["actors"][spec["actor"]]["body"][spec["part"]]
                    for j, name in ((0, "near"), (4, "far")):
                        point = ob.matrix_world @ key.data[j].co
                        expected = B @ limb @ Vector(spec[name])
                        if (point - expected).length > 0.00025:
                            raise ValueError(f"{ob.name}: detached {name} edge on {f}.")
                if not math.isfinite(key.data[0].co.length):
                    raise ValueError(f"{ob.name}: invalid mesh on {f}.")

    return check_frame
