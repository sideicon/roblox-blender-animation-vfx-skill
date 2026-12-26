"""Rig layout, exact-frame sampling and camera math. Work in Roblox studs and axes."""

import json
from itertools import pairwise
from math import radians, sqrt
from pathlib import Path

from mathutils import Euler, Matrix, Vector

I = Matrix.Identity(4)
TO_BLENDER = Matrix.Rotation(radians(90), 4, "X")


def tr(p):
    return Matrix.Translation(Vector(p))


def rot(degrees):
    # Intrinsic XYZ, equivalent to CFrame.Angles(x,y,z).
    return Euler(tuple(map(radians, degrees)), "ZYX").to_matrix().to_4x4()


def cf(m):
    return [round(float(x), 6) for x in (*m.translation, *m[0][:3], *m[1][:3], *m[2][:3])]


def matrix(values):
    return Matrix(
        ((*values[3:6], values[0]), (*values[6:9], values[1]), (*values[9:12], values[2]), (0, 0, 0, 1))
    )


def aim(p, at, roll=0):
    z = (Vector(p) - Vector(at)).normalized()
    if z.length < 0.9:
        raise ValueError("A camera or beam needs distinct endpoints.")
    x = Vector((0, 1, 0)).cross(z)
    if x.length < 0.0001:
        x = Vector((1, 0, 0)).cross(z)
    x.normalize()
    y = z.cross(x)
    return tr(p) @ Matrix((x, y, z)).transposed().to_4x4() @ rot((0, 0, roll))


RIG_DIR = Path(__file__).resolve().parent.parent / "assets" / "rigs"


def reference(kind):
    if kind not in ("R6", "R15"):
        raise ValueError(f"Unknown rig {kind}")
    return json.loads((RIG_DIR / (kind + ".json")).read_text(encoding="utf-8"))


def layout(kind):
    return reference(kind)["parts"]


def r6name(part):
    if part in ("UpperTorso", "LowerTorso"):
        return "Torso"
    for s in ("Left", "Right"):
        if part in (s + "UpperArm", s + "LowerArm", s + "Hand"):
            return s + " Arm"
        if part in (s + "UpperLeg", s + "LowerLeg", s + "Foot"):
            return s + " Leg"
    return part


def r6basis(part):
    if part in ("Head", "Torso"):
        return rot((-90, 0, 180))
    return rot((0, 90 if part.startswith("Right") else -90, 0))


def pose(k, part, kind):
    angles = k.get("pose", {})
    if kind == "R6":
        override = k.get("r6", {})
        if part in override:
            return rot(override[part])
        if part == "Torso" and part not in angles:
            return rot(angles.get("LowerTorso", [0] * 3)) @ rot(angles.get("UpperTorso", [0] * 3))
        alt = part.replace(" Arm", "UpperArm").replace(" Leg", "UpperLeg")
        return rot(angles.get(part, angles.get(alt, [0] * 3)))
    return rot(angles.get(part, [0] * 3))


def blend(keys, f):
    if f <= keys[0]["f"]:
        return keys[0], keys[0], 0
    for a, b in pairwise(keys):
        if f == b["f"]:
            return b, b, 0
        if f < b["f"]:
            u = (f - a["f"]) / (b["f"] - a["f"])
            if b.get("cut"):
                u = 0
            else:
                u = {
                    "smooth": u * u * (3 - 2 * u),
                    "linear": u,
                    "hold": 0,
                    "in": u * u,
                    "out": 1 - (1 - u) ** 2,
                }[a.get("ease", "smooth")]
            return a, b, u
    return keys[-1], keys[-1], 0


def lerp(a, b, u):
    return Vector(a).lerp(Vector(b), u)


def turn(a, b, u):
    return a.to_quaternion().slerp(b.to_quaternion(), u).to_matrix().to_4x4()


def leg_ik(root, lower, side, target, yaw):
    """Two-link leg, knee pointing forward and the sole flat at the specified ankle."""
    parent = root @ lower
    hip = parent @ Vector((0.5 if side == "Right" else -0.5, -0.98, 0))
    v = Vector(target) - hip
    d = max(0.151, min(1.66999, v.length))
    axis = v.normalized()
    face = rot((0, yaw, 0))
    pole = face.to_3x3() @ Vector((0, 0, -1))
    across = axis.cross(pole).normalized()
    if across.length < 0.5:
        raise ValueError("Knee pole aligned with leg. Change the foot target or yaw.")
    bend = across.cross(axis).normalized()
    along = (0.91**2 - 0.76**2 + d * d) / (2 * d)
    thigh = axis * along + bend * sqrt(max(0, 0.91**2 - along**2))
    shin = axis * d - thigh

    def basis(direction):
        up = -direction.normalized()
        return Matrix((across, up, across.cross(up))).transposed().to_4x4()

    upper, low = basis(thigh), basis(shin)
    return {
        side + "UpperLeg": parent.to_quaternion().inverted().to_matrix().to_4x4() @ upper,
        side + "LowerLeg": upper.inverted() @ low,
        side + "Foot": low.inverted() @ face,
    }


def rigid_stance(root, torso, stance):
    """Aim six-part legs at a planted stance and align the lowest sole with the floor."""
    parent = root @ torso
    local = {}
    lowest = float("inf")
    for s, side in ((1, "Right"), (-1, "Left")):
        hip = parent @ Vector((s, -1, 0))
        x, z = stance[side]
        dx, dz = x - hip.x, z - hip.z
        reach = 4.25 - dx * dx - dz * dz
        if reach <= 0:
            raise ValueError("R6 stance beyond reach. Move the pelvis closer or release the foot.")
        v = Vector((dx, -sqrt(reach), dz))
        basis = Vector((-0.5 * s, -2, 0)).rotation_difference(v).to_matrix()
        local[side + " Leg"] = (parent.to_3x3().inverted() @ basis).to_4x4()
        for x in (0, -s):
            for z in (-0.5, 0.5):
                lowest = min(lowest, (hip + basis @ Vector((x, -2, z))).y)
    root[1][3] += stance.get("floor", 0) - lowest
    return local


def arm_ik(kind, side, point):
    """Place the grip relative to the shoulder midpoint. Keep rigid hands aligned with forearms."""
    sign = 1 if side == "Right" else -1
    if kind == "R6":
        reach = Vector((0.5 * sign, -1.28, 0))
        goal = point - Vector((sign, 0, 0))
        return {side + " Arm": reach.rotation_difference(goal).to_matrix().to_4x4()}
    x = Vector((1, 0, 0))
    delta = point - Vector((1.475 * sign, 0, 0))
    dist = max(0.181, min(1.7399, delta.length))
    axis = delta.normalized()
    pole = Vector((sign, -0.82, 0.52))
    bend = (pole - axis * axis.dot(pole)).normalized()
    if bend.length < 0.01:
        raise ValueError("Arm aligned with the elbow pole. Offset the grip slightly.")
    along = (0.78**2 - 0.96**2 + dist**2) / (2 * dist)
    upper = axis * along + bend * sqrt(max(0, 0.78**2 - along**2))
    forearm = axis * dist - upper

    def frame(v):
        y = -v.normalized()
        z = x.cross(y)
        if z.length < 0.01:
            z = Vector((0, 0, 1))
        z.normalize()
        return Matrix((y.cross(z), y, z)).transposed().to_4x4()

    a, b = frame(upper), frame(forearm)
    return {side + "UpperArm": a, side + "LowerArm": a.inverted() @ b, side + "Hand": I}


def sample(take, kind):
    parts = layout(kind)
    by_name = {p["name"]: p for p in parts}
    names = {p["name"] for p in layout("R15") + layout("R6")}
    ids = [a["id"] for a in take["actors"]]
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("Use distinct actor IDs.")
    for keys in [take["camera"]] + [a["keys"] for a in take["actors"]]:
        frames = [k["f"] for k in keys]
        if not frames or frames[0] != 0 or frames != sorted(set(frames)) or frames[-1] >= take["frames"]:
            raise ValueError("Start tracks at frame 0, with strictly increasing frames inside the take.")
        for key in keys:
            unknown = (set(key.get("pose", {})) | set(key.get("r6", {}))) - names
            if unknown:
                raise ValueError(f"Unknown joints: {unknown}")
    origins = {}
    for a in take["actors"]:
        origins[a["id"]] = tr(a.get("origin", a["keys"][0]["p"])) @ rot((0, a.get("yaw", 0), 0))
    samples = []
    for f in range(take["frames"]):
        a, b, u = blend(take["camera"], f)
        target = "r6at" if kind == "R6" else "at"
        camera = aim(
            lerp(a["eye"], b["eye"], u),
            lerp(a.get(target, a["at"]), b.get(target, b["at"]), u),
            (1 - u) * a.get("roll", 0) + u * b.get("roll", 0),
        )
        lens = "r6fov" if kind == "R6" else "fov"
        fov = a.get(lens, a["fov"]) * (1 - u) + b.get(lens, b["fov"]) * u
        if not 1 <= fov <= 120:
            raise ValueError("Use a vertical FOV between 1 and 120 degrees.")
        frame = {"cam": camera, "fov": fov, "cut": bool(a.get("cut") and a["f"] == f), "actors": {}}
        for actor in take["actors"]:
            a, b, u = blend(actor["keys"], f)
            pos_key = "r6p" if kind == "R6" else "p"
            root = tr(lerp(a.get(pos_key, a["p"]), b.get(pos_key, b["p"]), u)) @ turn(
                rot(a.get("r", [0] * 3)), rot(b.get("r", [0] * 3)), u
            )
            body, local = {"HumanoidRootPart": root}, {}
            for side in ("Left", "Right"):
                if side in a.get("grips", {}) and side in b.get("grips", {}):
                    start = a["grips"][side]
                    end = b["grips"][side]
                    if kind == "R6":
                        start = a.get("r6grips", {}).get(side, start)
                        end = b.get("r6grips", {}).get(side, end)
                    local.update(arm_ik(kind, side, lerp(start, end, u)))
            if kind == "R6" and actor.get("r6stance"):
                torso = turn(pose(a, "Torso", kind), pose(b, "Torso", kind), u)
                local.update(rigid_stance(root, torso, actor["r6stance"]))
            if kind == "R15":
                pelvis = turn(pose(a, "LowerTorso", kind), pose(b, "LowerTorso", kind), u)
                for side, default in actor.get("feet", {}).items():
                    target = lerp(
                        a.get("feet", {}).get(side, default), b.get("feet", {}).get(side, default), u
                    )
                    local.update(leg_ik(root, pelvis, side, target, actor.get("yaw", 0)))
            for p in parts:
                name, parent = p["name"], p["parent"]
                base = by_name[parent]["center"] if parent in by_name else (0, 0, 0)
                if name not in local:
                    local[name] = turn(pose(a, name, kind), pose(b, name, kind), u)
                body[name] = (
                    body[parent]
                    @ tr(Vector(p["joint"]) - Vector(base))
                    @ local[name]
                    @ tr(Vector(p["center"]) - Vector(p["joint"]))
                )
            frame["actors"][actor["id"]] = {"root": root, "body": body, "pose": local}
        samples.append(frame)
    return parts, origins, samples
