"""Bound the actual sampled avatars and props in camera space without changing timing."""

from itertools import pairwise, product
from math import atan, atan2, degrees, radians, tan

from mathutils import Vector
from motion import I, r6name, rot, sample, tr


def bounds(take, parts):
    rig = take["rig"]

    def box(part, size, role, m=I):
        points = [
            m @ Vector([s * x * 0.5 for s, x in zip(sign, size)]) for sign in product((-1, 1), repeat=3)
        ]
        return part, points, role

    all_actors = {}
    for actor in take["actors"]:
        boxes = [box(p["name"], p["size"], "body") for p in parts]
        for d in actor.get("extras", []):
            if d.get("rig", rig) != rig:
                continue
            name, pos = d["part"], d["p"]
            if rig == "R6":
                name, pos = r6name(name), d.get("r6p", pos)
            boxes.append(
                box(
                    name,
                    d["size"],
                    d.get("role", "outfit"),
                    tr(pos) @ rot(d.get("r", [0, 0, 0])),
                )
            )
        all_actors[actor["id"]] = boxes
    return all_actors


def extent(frame, boxes, aspect):
    cam = frame["cam"].inverted()
    x, y, clearance = 0, 0, None
    for name, parts in boxes.items():
        body = frame["actors"][name]["body"]
        for part, pts, role in parts:
            mat = body[part]
            view = cam @ mat
            for p in pts:
                q = view @ p
                if q.z >= -0.03:
                    return float("inf"), None
                x = max(x, abs(q.x / q.z))
                y = max(y, abs(q.y / q.z))
                if role in ("weapon", "load", "shield"):
                    ground = (mat @ p).y
                    clearance = ground if clearance is None else min(clearance, ground)
    return max(x / aspect, y) / tan(radians(frame["fov"]) / 2), clearance


def fit_shots(take, parts, samples):
    """One lens multiplier per shot, measured over all frames. Never chase the blade with the lens."""
    if take.pop("guardEyes", False):
        protect_eyes(take, samples)
        samples = sample(take, take["rig"])[2]
    safe = take["fitFrame"]
    if type(safe) not in (int, float) or not 0.4 <= safe <= 1:
        raise ValueError("fitFrame is the usable fraction of the full frame from 0.4 to 1.")
    boxes = bounds(take, parts)
    field = "r6fov" if take["rig"] == "R6" else "fov"
    aspect = take["size"][0] / take["size"][1]
    groups = []
    for k in take["camera"]:
        if not groups or k.get("cut"):
            groups.append([])
        groups[-1].append(k)
    for i, keys in enumerate(groups):
        end = groups[i + 1][0]["f"] if i + 1 < len(groups) else len(samples)
        scale = max(extent(s, boxes, aspect)[0] / safe for s in samples[keys[0]["f"] : end])
        if scale > 1:
            for k in keys:
                k[field] = degrees(2 * atan(tan(radians(k.get(field, k["fov"])) / 2) * scale * 1.002))
                if k[field] > 120:
                    raise ValueError("Move the camera farther back before fitting the shot.")
    take.pop("fitFrame")


def intersects(origin, target, half):
    lo, hi = 0.0, 1.0
    for start, delta, radius in zip(origin, target - origin, half):
        if abs(delta) < 1e-8:
            if abs(start) > radius:
                return False
        else:
            a, b = (-radius - start) / delta, (radius - start) / delta
            lo = max(lo, min(a, b))
            hi = min(hi, max(a, b))
            if lo > hi:
                return False
    return True


def eye_test(actor, rig):
    """Cast camera-to-eye segments through each prop box. Bevels may produce conservative warnings."""
    blockers = []
    targets = []
    for d in actor.get("extras", []):
        if d.get("rig", rig) != rig:
            continue
        part, pos = d["part"], d["p"]
        if rig == "R6":
            part, pos = r6name(part), d.get("r6p", pos)
        if d.get("role") in ("weapon", "load", "shield"):
            blockers.append(
                (
                    part,
                    (tr(pos) @ rot(d.get("r", [0, 0, 0]))).inverted(),
                    Vector(d["size"]) * 0.5,
                )
            )
        if d.get("role") == "eye" or d["name"] in ("Eye-1", "Eye1"):
            targets.append((part, Vector(pos), d["name"]))

    def test(frame, eye=None):
        if not targets or not blockers:
            return []
        cam = frame["cam"].translation if eye is None else eye
        body = frame["actors"][actor["id"]]["body"]
        invs = [(local @ body[part].inverted(), half) for part, local, half in blockers]
        result = []
        for part, pos, name in targets:
            p = body[part] @ pos
            if any(intersects(m @ cam, m @ p, half) for m, half in invs):
                result.append(name)
        return result

    return test


def protect_eyes(take, samples):
    """Opt-in orbit adjustment for original studies centered on the origin. Use one angle for a whole shot."""
    tests = [eye_test(a, take["rig"]) for a in take["actors"]]
    cuts = [0] + [k["f"] for k in take["camera"] if k.get("cut") and k["f"]] + [len(samples)]
    for start, end in pairwise(cuts):
        keys = [key for key in take["camera"] if start <= key["f"] < end]
        angles = [degrees(atan2(k["eye"][0], -k["eye"][2])) for k in keys]

        def cost(offset, frames=samples[start:end]):
            orbit = rot((0, -offset, 0))
            hidden = [len(test(s, orbit @ s["cam"].translation)) for s in frames for test in tests]
            # A brief crossing can be natural. Prioritize an unobstructed face through a sustained hold.
            return sum(6 if count > 1 else count * 0.50 for count in hidden) + abs(offset) * 0.13

        if cost(0) < 5:
            continue
        choices = [0] + [
            d
            for d in (8, -8, 16, -16, 24, -24, 33, -33, 42, -42, 50, -50, 60, -60)
            if min(angles) + d >= 6 and max(angles) + d <= 83
        ]
        best = min(choices, key=cost)
        if best:
            for key in keys:
                key["eye"] = list(rot((0, -best, 0)) @ Vector(key["eye"]))
