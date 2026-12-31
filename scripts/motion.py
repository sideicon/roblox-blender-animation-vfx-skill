"""Rig layout, exact-frame sampling and camera math. Work in Roblox studs and axes."""

import json
from itertools import pairwise
from math import cos, pi, radians, sqrt
from pathlib import Path

import polish
from mathutils import Euler, Matrix, Vector
from secondary import offset, state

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
        (
            (*values[3:6], values[0]),
            (*values[6:9], values[1]),
            (*values[9:12], values[2]),
            (0, 0, 0, 1),
        )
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


def ease(mode, u):
    """Outgoing timing per segment, shared by the camera and all limbs."""
    if isinstance(mode, list):
        # Invert the time component. Sampling the Y curve directly changes the timing.
        if len(mode) != 4 or any(type(n) not in (int, float) or not 0 <= n <= 1 for n in mode):
            raise ValueError("Bezier easing needs [x1, y1, x2, y2] in the unit square.")
        if u == 0 or u == 1:
            return u

        def cubic(a, b, t):
            return 3 * (1 - t) ** 2 * t * a + 3 * (1 - t) * t * t * b + t**3

        lo, hi = 0.0, 1.0
        for _ in range(24):
            t = (lo + hi) / 2
            if cubic(mode[0], mode[2], t) < u:
                lo = t
            else:
                hi = t
        return cubic(mode[1], mode[3], (lo + hi) / 2)
    modes = {
        "smooth": u * u * (3 - 2 * u),
        "linear": u,
        "hold": 0,
        "in": u * u,
        "out": 1 - (1 - u) ** 2,
        "sine": (1 - cos(pi * u)) / 2,
        "smoother": u**3 * (10 - 15 * u + 6 * u * u),
        "accelerate": u**3,
        "brake": 1 - (1 - u) ** 3,
    }
    if mode not in modes:
        raise ValueError(f"Unknown ease {mode!r}")
    return modes[mode]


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
                u = ease(a.get("ease", "smooth"), u)
            return a, b, u
    return keys[-1], keys[-1], 0


def lerp(a, b, u):
    return Vector(a).lerp(Vector(b), u)


def turn(a, b, u):
    return a.to_quaternion().slerp(b.to_quaternion(), u).to_matrix().to_4x4()


def leg_ik(root, lower, side, target, yaw, heel=0):
    """Two-link leg, knee pointing forward and an optional toe pivot."""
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
        side + "Foot": low.inverted() @ face @ rot((-heel, 0, 0)),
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


def arm_ik(kind, side, point, forearm_length=0.96):
    """Place the grip relative to the shoulder midpoint. Keep rigid hands aligned with forearms."""
    sign = 1 if side == "Right" else -1
    if kind == "R6":
        reach = Vector((0.5 * sign, -1.28, 0))
        goal = point - Vector((sign, 0, 0))
        return {side + " Arm": reach.rotation_difference(goal).to_matrix().to_4x4()}
    x = Vector((1, 0, 0))
    delta = point - Vector((1.475 * sign, 0, 0))
    dist = max(
        abs(0.78 - forearm_length) + 0.001,
        min(0.78 + forearm_length - 0.0001, delta.length),
    )
    axis = delta.normalized()
    pole = Vector((sign, -0.82, 0.52))
    bend = (pole - axis * axis.dot(pole)).normalized()
    if bend.length < 0.01:
        raise ValueError("Arm aligned with the elbow pole. Offset the grip slightly.")
    along = (0.78**2 - forearm_length**2 + dist**2) / (2 * dist)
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


def decor(take, kind):
    for a in take["actors"]:
        a["palette"] = {
            "skin": "FFBE87",
            "shirt": "2666CA",
            "sleeve": "182345",
            "legs": "202746",
            "shoe": "F2FCFF",
            **a.get("palette", {}),
        }
        a["extras"] = [dict(d) for d in a.get("extras", []) if d.get("rig", kind) == kind]
        for d in a["extras"]:
            # Carry held equipment into PlayMove unless the author explicitly opts out.
            if d.get("role") in ("weapon", "shield"):
                d.setdefault("moveProp", True)
            if kind == "R6":
                d["part"] = r6name(d["part"])
                d["p"] = d.get("r6p", d["p"])
    for d in take.get("stage", []) + [d for a in take["actors"] for d in a["extras"]]:
        d["cf"] = cf(tr(d["p"]) @ rot(d.get("r", [0, 0, 0])))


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
        polish.prepare(a, kind, take["frames"])
        origins[a["id"]] = tr(a.get("origin", a["keys"][0]["p"])) @ rot((0, a.get("yaw", 0), 0))
    samples = []
    if take.get("strikes"):
        from kinetic import timing, camera as kick_camera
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
        frame = {
            "cam": camera,
            "fov": fov,
            "cut": bool(a.get("cut") and a["f"] == f),
            "actors": {},
        }
        for actor in take["actors"]:
            pose_time = timing(take, actor["id"], f) if take.get("strikes") else f
            a, b, u = blend(actor["keys"], pose_time)
            pos_key = "r6p" if kind == "R6" else "p"
            root = tr(lerp(a.get(pos_key, a["p"]), b.get(pos_key, b["p"]), u)) @ turn(
                rot(a.get("r", [0] * 3)), rot(b.get("r", [0] * 3)), u
            )
            body, local = {"HumanoidRootPart": root}, {}
            note = {"rearShift": 0.0}
            for side in ("Left", "Right"):
                if side in a.get("grips", {}) and side in b.get("grips", {}):
                    start = a["grips"][side]
                    end = b["grips"][side]
                    if kind == "R6":
                        start = a.get("r6grips", {}).get(side, start)
                        end = b.get("r6grips", {}).get(side, end)
                    local.update(arm_ik(kind, side, lerp(start, end, u)))
            if kind == "R15" and "staff" in a and "staff" in b:
                if local:
                    raise ValueError("Choose staff or independent grips on an interval.")
                rear, front = [lerp(a["staff"][j], b["staff"][j], u) for j in range(2)]
                if (rear - front).length < 0.52:
                    raise ValueError("The polearm needs separated wrists.")
                cfg = actor.get("polish", {})
                if "staffSpan" in cfg:
                    previous = rear
                    try:
                        rear, front = polish.staff(
                            rear, front, cfg["staffSpan"], cfg.get("maxGripShift", 0.15)
                        )
                    except ValueError as exc:
                        raise ValueError(f"{actor['id']} frame {f}: {exc}") from exc
                    note["rearShift"] = (previous - rear).length
                axis = aim(rear, front).to_3x3().to_4x4() @ rot([48, 0, 0])
                for side, point, sign in (("Right", rear, 1), ("Left", front, -1)):
                    if (point - Vector((1.475 * sign, 0, 0))).length > 1.53:
                        raise ValueError(f"{side} support wrist out of reach at frame {f}")
                    chain = arm_ik(kind, side, point, 0.75)
                    fore = chain[side + "UpperArm"] @ chain[side + "LowerArm"]
                    chain[side + "Hand"] = fore.inverted() @ axis
                    local.update(chain)
            motion = state(actor, f, take["fps"], take.get("detail", {}).get("animation"))

            def rotation(name, a=a, b=b, u=u, f=f, motion=motion):
                start, end = pose(a, name, kind), pose(b, name, kind)
                fraction, extra = offset(
                    motion,
                    name,
                    start,
                    end,
                    a,
                    b,
                    u,
                    f,
                    take["fps"],
                    bool(a.get("grips") or b.get("grips")),
                )
                return turn(start, end, fraction) @ rot(extra) if motion else turn(start, end, u)

            if kind == "R6" and actor.get("r6stance"):
                torso = rotation("Torso")
                stance = dict(actor["r6stance"])
                for side in ("Left", "Right"):
                    stance[side] = lerp(
                        a.get("r6stance", {}).get(side, stance[side]),
                        b.get("r6stance", {}).get(side, stance[side]),
                        u,
                    )
                local.update(rigid_stance(root, torso, stance))
            if kind == "R15":
                pelvis = turn(pose(a, "LowerTorso", kind), pose(b, "LowerTorso", kind), u)
                if "polish" in actor:
                    note["feet"], note["drop"] = polish.support(actor, root, pelvis, f)
                    for side, goal in note["feet"].items():
                        note["feet"][side], legs = polish.clear_shin(
                            actor, root, pelvis, side, goal, f, leg_ik
                        )
                        local.update(legs)
                for side, default in ({} if note.get("feet") else actor.get("feet", {})).items():
                    target = lerp(
                        a.get("feet", {}).get(side, default),
                        b.get("feet", {}).get(side, default),
                        u,
                    )
                    local.update(leg_ik(root, pelvis, side, target, actor.get("yaw", 0)))
            corrections = actor.get("corrections", {})
            if corrections and corrections.get("rig") != kind:
                raise ValueError("Refit screen-space corrections for the selected rig.")
            delta = corrections.get("frames", {}).get(str(f), {})
            if set(delta) - set(by_name):
                raise ValueError("Unknown correction joint.")
            for p in parts:
                name, parent = p["name"], p["parent"]
                base = by_name[parent]["center"] if parent in by_name else (0, 0, 0)
                if name not in local:
                    local[name] = rotation(name)
                if name == "LeftHand" and "guardFace" in a and "guardFace" in b:
                    face = turn(rot(a["guardFace"]), rot(b["guardFace"]), u)
                    local[name] = (local["LeftUpperArm"] @ local["LeftLowerArm"]).inverted() @ face
                if name in delta:
                    if (
                        name in ("UpperTorso", "Torso", "LowerTorso")
                        or not any(x in name for x in ("Arm", "Hand", "Head"))
                        or (
                            a.get("grips")
                            or b.get("grips")
                            or (kind == "R15" and ("staff" in a or "staff" in b))
                        )
                        and name != "Head"
                    ):
                        raise ValueError("Screen corrections require a free arm or head.")
                    local[name] = local[name] @ rot(delta[name])
                body[name] = (
                    body[parent]
                    @ tr(Vector(p["joint"]) - Vector(base))
                    @ local[name]
                    @ tr(Vector(p["center"]) - Vector(p["joint"]))
                )
            frame["actors"][actor["id"]] = {"root": root, "body": body, "pose": local}
            if "polish" in actor:
                frame["actors"][actor["id"]]["polish"] = note
        samples.append(frame)
    polish.refine(take, samples, parts, leg_ik)
    if take.get("strikes"):
        kick_camera(take, samples)
    if take.get("volleys") and not take.get("blocking"):
        from volley import camera as volley_camera

        volley_camera(take, samples)
    if take.get("exchanges"):
        from exchange import direct

        direct(dict(take, rig=kind), parts, samples)
    return parts, origins, samples
