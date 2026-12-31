"""Opt-in R15 support, foot arcs and coupled staff IK. All distances in studs."""

from itertools import pairwise
from math import isfinite, radians, sqrt

from mathutils import Matrix, Vector

SIDES = ("Left", "Right")
REACH = 1.5298


def scalar(n):
    return type(n) in (int, float) and isfinite(n)


def xyz(v):
    return isinstance(v, list) and len(v) == 3 and all(map(scalar, v))


def smooth(u):
    return u**3 * (10 + u * (6 * u - 15))


def phase(f, start, end, peak):
    """Zero velocity and acceleration on entry, apex and exit."""
    if not start < f < end:
        return 0.0
    return smooth((f - start) / (peak - start) if f <= peak else (end - f) / (end - peak))


def prepare(actor, kind, count):
    cfg = actor.get("polish")
    if "polish" not in actor:
        return
    if kind != "R15" or not isinstance(cfg, dict) or not cfg:
        raise ValueError("Use a nonempty polish block on R15. For R6 author r6stance.")
    unknown = set(cfg) - {
        "plants",
        "loads",
        "heels",
        "shinFloor",
        "rollRate",
        "transfer",
        "maxDrop",
        "staffSpan",
        "maxGripShift",
        "pins",
    }
    if unknown:
        raise ValueError(f"Unknown polish options {sorted(unknown)}")
    for opt in ("transfer", "maxDrop", "maxGripShift"):
        x = cfg.get(opt, 0)
        if not scalar(x) or x < 0 or (opt == "transfer" and x > 1):
            raise ValueError(f"Invalid {opt}")
    if "maxGripShift" in cfg and "staffSpan" not in cfg:
        raise ValueError("maxGripShift requires staffSpan.")
    if "staffSpan" in cfg:
        span = cfg["staffSpan"]
        if not scalar(span) or span < 0.52 or not all("staff" in k for k in actor["keys"]):
            raise ValueError("staffSpan requires a length >= 0.52 and staff pairs on every key.")

    def valid(f):
        return type(f) is int and 0 <= f < count

    if not all(map(valid, cfg.get("pins", []))):
        raise ValueError("Root pins must be frames within this take.")
    for q in cfg.get("loads", []):
        if not (
            all(valid(q.get(k)) for k in ("f", "peak", "end"))
            and q["f"] < q["peak"] < q["end"]
            and xyz(q.get("offset"))
        ):
            raise ValueError("Loads need f < peak < end and a world-space offset.")
    if "shinFloor" in cfg and not scalar(cfg["shinFloor"]):
        raise ValueError("Specify the world Y of the shin floor.")
    if "rollRate" in cfg and (
        "shinFloor" not in cfg or not scalar(cfg["rollRate"]) or cfg["rollRate"] <= 0
    ):
        raise ValueError("rollRate requires a shinFloor and a positive degrees per second limit.")
    if "plants" not in cfg:
        if any(x in cfg for x in ("transfer", "maxDrop", "heels", "shinFloor")):
            raise ValueError("transfer and maxDrop require plants.")
        return
    if (
        not isinstance(cfg["plants"], dict)
        or set(cfg["plants"]) != set(SIDES)
        or any("feet" in k for k in actor["keys"])
    ):
        raise ValueError("Supply both plant tracks and remove per-key feet overrides.")
    for spans in cfg["plants"].values():
        prev = -2
        for s in spans:
            start, end = s.get("f"), s.get("end")
            if not (
                valid(start)
                and valid(end)
                and prev + 1 < start <= end
                and xyz(s.get("at"))
                and scalar(s.get("yaw", 0))
                and scalar(s.get("lift", 0.2))
                and s.get("lift", 0.2) >= 0
            ):
                raise ValueError(
                    "Use ordered, separated plant windows with ankle at, optional yaw and lift."
                )
            prev = end
        if not spans or spans[0]["f"] != 0 or prev != count - 1:
            raise ValueError("Each foot track must start and finish planted.")
    for q in cfg.get("heels", []):
        spans = cfg["plants"].get(q.get("side"), [])
        if not (
            all(valid(q.get(k)) for k in ("f", "peak", "end"))
            and q["f"] < q["peak"] < q["end"]
            and scalar(q.get("degrees"))
            and 0 < q["degrees"] <= 45
            and any(s["f"] <= q["f"] and s["end"] >= q["end"] for s in spans)
        ):
            raise ValueError("Heel rolls need one planted side, f < peak < end and 0 < degrees <= 45.")


def step(spans, f, default_yaw):
    for i, s in enumerate(spans):
        if s["f"] <= f <= s["end"]:
            return Vector(s["at"]), s.get("yaw", default_yaw), True, 0.0
        if f < s["f"]:
            a = spans[i - 1]
            u = (f - a["end"]) / (s["f"] - a["end"])
            h = smooth(u)
            arc = 16 * (u * (1 - u)) ** 2
            v = Vector(a["at"]).lerp(Vector(s["at"]), h)
            v.y += arc * s.get("lift", 0.2)
            yaw = a.get("yaw", default_yaw)
            angle = (s.get("yaw", default_yaw) - yaw + 180) % 360 - 180
            return v, yaw + angle * h, False, arc
    raise ValueError("Frame outside plant windows.")


def support(actor, root, pelvis, f):
    cfg = actor["polish"]
    planted = {s: step(spans, f, actor.get("yaw", 0)) for s, spans in cfg.get("plants", {}).items()}
    locked = f in cfg.get("pins", [])
    pos = root.translation.copy()
    if not locked:
        for q in cfg.get("loads", []):
            pos += Vector(q["offset"]) * phase(f, q["f"], q["end"], q["peak"])
        fixed = [v[0] for v in planted.values() if v[2]]
        if len(fixed) == 1:
            shift = fixed[0] - pos
            shift.y = 0
            pos += shift * (max(v[3] for v in planted.values()) * cfg.get("transfer", 0))
    root.translation = pos
    goals = {}
    for side, (at, yaw, fixed, _) in planted.items():
        pitch = max(
            (
                q["degrees"] * phase(f, q["f"], q["end"], q["peak"])
                for q in cfg.get("heels", [])
                if q["side"] == side
            ),
            default=0.0,
        )
        pivot = Vector((0, -0.35, -0.72))
        heading = Matrix.Rotation(radians(yaw), 3, "Y")
        toe = at + heading @ pivot
        ankle = toe - heading @ Matrix.Rotation(radians(-pitch), 3, "X") @ pivot
        goals[side] = (ankle, yaw, fixed, pitch, toe)
    drop = 0.0
    for side, (at, *_) in goals.items():
        leg = (root @ pelvis) @ Vector((0.5 if side == "Right" else -0.5, -0.98, 0)) - at
        free = 1.6698**2 - leg.x**2 - leg.z**2
        if free < 0:
            raise ValueError(f"{actor['id']} {side} ankle too far sideways at {f}")
        drop = max(drop, leg.y - sqrt(free))
    if drop > (0 if locked else cfg.get("maxDrop", 0.25)) + 1e-6:
        raise ValueError(
            f"{actor['id']} at {f} needs {drop:.4f} studs of root drop. Revise the stance or pins."
        )
    root.translation.y -= drop
    for side, (at, *_) in goals.items():
        leg = (root @ pelvis) @ Vector((0.5 if side == "Right" else -0.5, -0.98, 0)) - at
        if not 0.151 <= leg.length <= 1.6699 or leg.y <= 0:
            raise ValueError(f"{actor['id']} {side} ankle outside supported leg range at {f}")
    return goals, drop


def clear_shin(actor, root, pelvis, side, goal, f, ik, minimum=0):
    """Use the smallest additional toe roll needed to clear the R15 lower-leg box."""
    floor = actor["polish"].get("shinFloor")
    ankle, yaw, fixed, pitch, toe = goal
    if floor is None:
        return goal, ik(root, pelvis, side, ankle, yaw, pitch)
    parent = root @ pelvis
    hip = parent @ Vector((0.5 if side == "Right" else -0.5, -0.98, 0))
    heading = Matrix.Rotation(radians(yaw), 3, "Y")

    def solve(angle):
        at = toe - heading @ Matrix.Rotation(radians(-angle), 3, "X") @ Vector((0, -0.35, -0.72))
        if not 0.151 <= (hip - at).length <= 1.6699 or hip.y <= at.y:
            return None
        legs = ik(root, pelvis, side, at, yaw, angle)
        m = parent @ legs[side + "UpperLeg"] @ legs[side + "LowerLeg"]
        bottom = at.y + min(0.0, 0.76 * m[1][1]) - 0.46 * abs(m[1][0]) - 0.465 * abs(m[1][2])
        if bottom >= floor:
            return (at, yaw, fixed, angle, toe), legs

    lo = max(pitch, minimum)
    result = solve(lo)
    if result:
        return result
    while lo < 45:
        hi = min(lo + 3, 45.0)
        result = solve(hi)
        if result:
            for _ in range(10):
                mid = (lo + hi) / 2
                better = solve(mid)
                if better:
                    hi, result = mid, better
                else:
                    lo = mid
            return result
        lo = hi
    raise ValueError(f"{actor['id']} {side} shin cannot clear the floor on {f}. Change the plant or load.")


def refine(take, samples, parts, ik):
    """Propagate clearance back through anticipation and forward through recovery. Never average below the floor."""
    layout = {p["name"]: p for p in parts}
    for actor in take["actors"]:
        rate = actor.get("polish", {}).get("rollRate")
        if not rate:
            continue
        limit = rate / take["fps"]
        actor_frames = [s["actors"][actor["id"]] for s in samples]
        cuts = {k["f"] for k in actor["keys"] if k.get("cut")}
        for side in SIDES:
            values = [a["polish"]["feet"][side][3] for a in actor_frames]
            for i in range(1, len(values)):
                if i not in cuts:
                    values[i] = max(values[i], values[i - 1] - limit)
            for i in reversed(range(1, len(values))):
                if i not in cuts:
                    values[i - 1] = max(values[i - 1], values[i] - limit)
            for i, (angle, record) in enumerate(zip(values, actor_frames)):
                goals = record["polish"]["feet"]
                if angle <= goals[side][3]:
                    continue
                goals[side], chain = clear_shin(
                    actor, record["root"], record["pose"]["LowerTorso"], side, goals[side], i, ik, angle
                )
                if goals[side][3] > angle + 0.005:
                    raise ValueError(f"Infeasible rollRate for {actor['id']} {side} on {i}")
                record["pose"].update(chain)
                b = record["body"]
                for name, local in chain.items():
                    p = layout[name]
                    joint = Vector(p["joint"])
                    parent = p["parent"]
                    b[name] = (
                        b[parent]
                        @ Matrix.Translation(joint - Vector(layout[parent]["center"]))
                        @ local
                        @ Matrix.Translation(Vector(p["center"]) - joint)
                    )


def staff(rear, front, span, limit):
    """Project the rear wrist onto the intersection of both shoulder reach balls."""
    offset = (front - rear).normalized() * span
    a = Vector((1.475, 0, 0))
    b = Vector((-1.475, 0, 0)) - offset
    axis = b - a
    if axis.length > REACH * 2:
        raise ValueError("Infeasible shaft angle and grip separation.")

    def clamp(c):
        v = rear - c
        return c + v.normalized() * REACH if v.length > REACH else rear.copy()

    p = clamp(a)
    if (p - b).length > REACH:
        p = clamp(b)
        if (p - a).length > REACH:
            mid = (a + b) * 0.5
            v = rear - mid
            lateral = v - v.project(axis) if axis.length > 1e-6 else v
            p = mid + lateral.normalized() * sqrt(max(0, REACH**2 - axis.length_squared * 0.25))
    if (p - rear).length > limit + 1e-6:
        raise ValueError(f"Rear wrist requires {(p - rear).length:.4f} studs of correction.")
    if any(not 0.031 <= (p - c).length <= 1.5299 for c in (a, b)):
        raise ValueError("Grip outside arm reach. Move the wrists or change staffSpan.")
    return p, p + offset


def hull(points):
    def half(points):
        row = []
        for x, y in points:
            while len(row) > 1:
                (a, b), (c, d) = row[-2:]
                if (c - a) * (y - b) > (d - b) * (x - a):
                    break
                row.pop()
            row.append((x, y))
        return row[:-1]

    p = sorted(set(points))
    return half(p) + half(reversed(p))


def margin(points, center):
    """Signed perpendicular distance to the nearest supporting line of the convex hull."""
    poly = hull(points)
    if len(poly) == 2:
        a, b = map(Vector, poly)
        delta = b - a
        pos = Vector((center.x, center.z)) - a
        return -(pos - delta * max(0.0, min(1.0, pos.dot(delta) / delta.length_squared))).length
    return min(
        ((b - a) * (center.z - u) - (v - u) * (center.x - a)) / sqrt((b - a) ** 2 + (v - u) ** 2)
        for (a, u), (b, v) in pairwise(poly + poly[:1])
    )


def audit(take, parts, samples):
    """Check the solved FK, independently of the IK goals and viewport."""
    actors = {}
    for actor in take["actors"]:
        if "polish" not in actor:
            continue
        cfg = actor["polish"]
        rows = []
        aid = actor["id"]
        for f, frame in enumerate(samples):
            record = frame["actors"][aid]
            b = record["body"]
            note = record["polish"]
            row = {"f": f, "drop": note["drop"], "support": [], "plantError": 0.0}
            points = []
            for side, (target, _, fixed, pitch, toe) in note["feet"].items():
                foot = b[side + "Foot"]
                ankle = foot @ Vector((0, 0.175, 0.12))
                err = (ankle - target).length
                row[side + "AnkleError"] = err
                row[side + "HeelDegrees"] = pitch
                if err > 0.0001:
                    raise ValueError(f"{aid} {side} missed its ankle goal on {f}")
                if fixed:
                    touch = (foot @ Vector((0, -0.175, -0.6)) - toe).length
                    if touch > 0.0001:
                        raise ValueError(f"{aid} {side} toe slipped on {f}")
                    row["plantError"] = max(row["plantError"], touch)
                    row["support"].append(side)
                    for x in (-0.48, 0.48):
                        for z in (-0.6,) if pitch > 0.01 else (-0.6, 0.6):
                            v = foot @ Vector((x, -0.175, z))
                            points.append((v.x, v.z))
            if points:
                weighted = Vector()
                total = 0
                for part in parts:
                    x, y, z = part["size"]
                    weighted += b[part["name"]].translation * (x * y * z)
                    total += x * y * z
                row["balanceMargin"] = margin(points, weighted / total)
            if "staffSpan" in cfg:
                span = (b["RightHand"].translation - b["LeftHand"].translation).length
                row["gripError"] = abs(span - cfg["staffSpan"])
                row["rearShift"] = note["rearShift"]
                if row["gripError"] > 0.0001:
                    raise ValueError(f"{aid} lost its support grip on {f}")
            rows.append({key: round(v, 6) if isinstance(v, float) else v for key, v in row.items()})
        actors[aid] = {
            "frames": rows,
            "worst": {
                k: max((r.get(k, 0) for r in rows), default=0)
                for k in ("plantError", "gripError", "drop", "rearShift")
            },
            "outsideSupport": [r["f"] for r in rows if r.get("balanceMargin", 0) < 0],
        }
    return {
        "units": "stud",
        "balance": "Signed margin of volume-weighted body centers over planted sole hull. Excludes props and inertia.",
        "actors": actors,
    }
