"""Bake a bounded, offline WebGL review of sampled world-space poses and effects."""

import array
import base64
import json
import math
import sys
from collections import defaultdict

from mathutils import Vector
from motion import aim, decor, matrix, reference, r6name

# A 3 x 4 affine transform, RGB and emission. All groups share the same GPU buffer.
STRIDE = 16
MAX_BYTES = 64 * 1024 * 1024


def point_bounds(points):
    lo, hi = (Vector(tuple(fn(xs) for xs in zip(*points))) for fn in (min, max))
    return lo, hi


def compact(point):
    return [round(x, 4) for x in point]


def ball(points):
    lo, hi = point_bounds(points)
    return [*compact((lo + hi) * 0.5), round(max(2.8, (hi - lo).length * 0.5), 4)]


def steady(rows, fps):
    """Smooth orbit distance and center in take time so seeking is deterministic."""
    n = max(1, min(12, round(fps * 0.16)))
    out = []
    for f, row in enumerate(rows):
        area = rows[max(0, f - n) : f + n + 1]
        middle = [sum(p[k] for p in area) / len(area) for k in range(3)]
        radius = max(sum(p[3] for p in area) / len(area), row[3] + math.dist(row[:3], middle))
        out.append([*compact(middle), round(radius, 4)])
    return out


def active(take):
    flag = take.get("replay", {}).get("orbit", True)
    if type(flag) is not bool:
        raise ValueError("replay.orbit must be true or false")
    return flag


def pack(t, parts, samples, tracks, limit=MAX_BYTES):
    """Derive every instance from the same sample stream used by Blender and Studio."""
    n = len(samples)
    config = t.get("replay", {})
    cast = [dict(a) for a in t["actors"]]
    stage = [dict(p) for p in t.get("stage", []) if not p.get("filmOnly")]
    decor(dict(actors=cast, stage=stage), t["rig"])
    names = [a["id"] for a in cast]
    sockets = reference(t["rig"])["sockets"]
    actor_views = [[] for _ in names]
    action = []
    room = []
    # A long shot must still produce a playable movie if its inspection data would be too large.
    capacity = limit // (STRIDE * 4)
    core = len(stage) + n * sum(len(parts) + len(a["extras"]) for a in cast)
    if core > capacity:
        return None
    fixed = [d for d in tracks if d["name"].startswith(("RX.Face_", "RX.Cloth"))]
    optional = [d for d in tracks if not d["name"].startswith(("RX.Face_", "RX.Cloth"))]
    chosen = []
    for d in fixed + sorted(optional, key=lambda d: d.get("quality", 1)):
        if len(d["keys"]) + core <= capacity:
            core += len(d["keys"])
            chosen.append(d)
    trail_budget = capacity - core
    frames = defaultdict(lambda: [None] * n)
    values = array.array("f")
    colors = {}
    history = defaultdict(list)
    view_points = config.get("orbitTargets", [])
    if not isinstance(view_points, list) or any(
        not isinstance(p, dict)
        or not isinstance(p.get("name"), str)
        or not p["name"].strip()
        or not isinstance(p.get("at"), list)
        or len(p["at"]) != 3
        or not all(type(v) in (int, float) and math.isfinite(v) for v in p["at"])
        or type(p.get("radius", 4)) not in (int, float)
        or not 0 < p.get("radius", 4) < 1e5
        for p in view_points
    ):
        raise ValueError("Use orbitTargets with a name, at [x,y,z] and optional positive radius.")
    targets = [[q["name"], [*q["at"], q.get("radius", 4)]] for q in view_points]
    for _, target in targets:
        room.append(Vector(target[:3]))
    for f, frame in enumerate(samples):
        batches = defaultdict(list)
        points = []

        def add(group, shape, m, size, color, power=0):
            if min(size) < 0.001 or max(size) < 0.007:
                return
            if color not in colors:
                colors[color] = tuple(c / 255.0 for c in bytes.fromhex(color))
            if len(colors[color]) != 3:
                raise ValueError("Orbit colors must be six hexadecimal digits.")
            batches[group + "-" + shape].append((m, size, colors[color], power))

        def path(name, pos, color):
            nonlocal trail_budget
            h = history[name]
            if h and h[-1][0] != f - 1:
                h.clear()
            h.append((f, pos))
            del h[:-7]
            for i, ((_, a), (_, b)) in enumerate(zip(h, h[1:])):
                dist = (b - a).length
                if dist > 0.018 and trail_budget:
                    w = 0.064 * (i + 1) / len(h)
                    add("paths", "box", aim((a + b) * 0.5, b), [w, w, dist + 0.005], color, 1.9)
                    trail_budget -= 1

        if f == 0:
            for d in stage:
                add(
                    "stage", d.get("shape", "box"), matrix(d["cf"]), d["size"], d["color"], d.get("glow", 0)
                )
        for j, actor in enumerate(cast):
            who = actor["id"]
            b = frame["actors"][who]["body"]
            pts = []
            for part in parts:
                m = b[part["name"]]
                add("body", "box", m, part["size"], actor["palette"][part["color"]])
                r = Vector(part["size"]) * 0.5
                pts.extend((m.translation - r, m.translation + r))
            for d in actor["extras"]:
                m = b[d["part"]] @ matrix(d["cf"])
                add("body", d.get("shape", "box"), m, d["size"], d["color"], d.get("glow", 0))
                if d.get("role") in ("weapon", "shield", "load"):
                    pts.append(m.translation)
            probes = actor.get("probes", {})
            rig = t["rig"]
            for side in ["tip"] if "tip" in probes else ["LeftGrip", "RightGrip"]:
                if side == "tip":
                    p = probes["tip"]
                    part = p["part"]
                    off = p.get("offset", [0, 0, 0])
                    if rig == "R6":
                        part = r6name(part)
                        off = p.get("r6offset", off)
                else:
                    part, off = sockets[side]
                tip = b[part] @ Vector(off)
                pts.append(tip)
                path((j, side), tip, "FFC16B" if j % 2 == 0 else "6FF0FF")
            actor_views[j].append(ball(pts))
            points.extend(pts)
        for d in chosen:
            k = f - d["start"]
            if not 0 <= k < len(d["keys"]):
                continue
            cf, size = d["keys"][k]
            m = matrix(cf)
            if d.get("follow"):
                m = frame["actors"][d["owner"]]["body"][d["follow"]] @ m
            # Paired beam keys are already in world coordinates.
            name = d["name"]
            group = "body" if name.startswith(("RX.Face_", "RX.Cloth")) else "fx"
            if d.get("trail"):
                group = "paths"
            add(group, d["shape"], m, size, d["color"], d.get("glow", 0))
            if name.endswith(".Front") or name.endswith(".beam.core") or "orbitTip" in d:
                at = (
                    m @ Vector((0, 0, -size[2] * 0.5))
                    if "orbitTip" in d or name.endswith(".beam.core")
                    else m.translation
                )
                points.append(at)
                path(name, at, d["color"])
        action.append(ball(points))
        room.extend(point_bounds(points))
        for key, items in batches.items():
            first = len(values) // STRIDE
            for m, size, col, glow in items:
                for i in range(3):
                    values.extend((m[i][0] * size[0], m[i][1] * size[1], m[i][2] * size[2], m[i][3]))
                values.extend(col)
                values.append(glow)
            entry = [first, len(items)]
            if key.startswith("stage-"):
                frames[key] = [entry] * n
            else:
                frames[key][f] = entry

    if sys.byteorder != "little":
        values.byteswap()
    return dict(
        version=1,
        count=n,
        fps=t["fps"],
        frames=dict(frames),
        buffer=base64.b64encode(values).decode("ascii"),
        cast=names,
        actors=[steady(view, t["fps"]) for view in actor_views],
        targets=targets,
        action=steady(action, t["fps"]),
        wide=ball(room),
        limited=len(chosen) != len(tracks) or not trail_budget,
    )


def bake(project, t, parts, samples, tracks):
    if not active(t):
        return
    data = pack(t, parts, samples, tracks)
    if data is None:
        print("Orbit exceeds the geometry budget. Keeping the film and its 2D replay.")
        return
    (project / "orbit.json").write_text(
        json.dumps(data, separators=(",", ":"), allow_nan=False), encoding="utf8"
    )
    if data["limited"]:
        print("Orbit preview simplified for the geometry budget.")
