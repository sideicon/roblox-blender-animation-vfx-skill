"""Off-hand guards, supported haft poses and distinct cutting actions in torso space."""

import itertools
from math import cos, pi, sin

SHIELD_MOVES = ("block", "deflect", "bash")
POLES = ("glaive", "spear")
# rear wrist, lead wrist relative to the shoulder midpoint, torso yaw.
GUARD = ([0.83, -0.91, -0.57], [-0.88, -0.46, -1.15], -58)
HIGH = ([0.65, -0.63, -0.48], [-0.65, 0.57, -0.98], -73)
REACH = ([0.34, -0.48, -0.86], [-0.97, -0.29, -1.37], -68)
CATCH = ([0.67, -0.86, -0.51], [-0.97, -0.19, -0.98], -34)
CUT = ([0.54, -0.40, -0.82], [-0.92, -0.28, -1.31], -51)
LOW = ([0.73, -0.54, -0.65], [-0.87, -0.80, -1.11], -13)
WIND = ([0.77, -0.75, -0.69], [-0.76, 0.11, -1.02], -102)
FLAT = ([0.69, -0.93, -0.67], [-0.85, -0.81, -1.04], -102)
SPEAR = ([0.42, -0.37, -0.91], [-1.12, -0.29, -1.43], -69)
CLOSE = ([1.10, -1.11, -0.47], [-0.58, -0.70, -0.90], -57)
REVERSE = ([0.80, -0.99, -0.56], [-0.89, -0.48, -1.14], -5)
HAFT = {
    "slash": (WIND, CUT, LOW),
    "smash": (HIGH, REACH, ([0.66, -0.46, -0.68], [-0.92, -0.71, -1.1], -64)),
    "sweep": (FLAT, ([0.64, -0.84, -0.66], [-0.9, -0.79, -1.08], -58), REVERSE),
    "thrust": (CLOSE, SPEAR, REACH),
    "parry": (GUARD, HIGH, CATCH),
    "backcut": (LOW, ([0.45, -0.69, -0.67], [-1.03, -0.13, -1.29], -44), WIND),
}
# The three rows in each shield action are load, peak and follow.
SHIELD_POSES = {
    "block": (
        (-4, 24, 43, 37, 14, 0, 25, 72, -9, 3),
        (-12, 20, 45, 52, 19, -4, 56, 45, -8, 1),
        (-17, 10, 61, 64, 24, 9, 24, 73, -14, -7),
    ),
    "deflect": (
        (4, 44, 43, 31, 12, 0, 28, 73, -11, 6),
        (-15, 32, 52, 47, 20, 3, 73, 31, -6, -4),
        (-32, 23, 42, 44, 27, 5, 53, 43, -9, -7),
    ),
    "bash": (
        (-29, 18, 54, 63, 23, 9, 11, 85, -13, 6),
        (18, 13, 34, 29, 28, 6, 88, 12, -9, -6),
        (24, 22, 37, 36, 26, 9, 76, 20, -14, -8),
    ),
}
SABER = {
    "slash": (
        (-30, 69, 42, 91, 22, -22, 24, 74, 3, -4),
        (13, 87, 13, 20, 3, 2, 4, 78, -8, -5),
        (28, 57, 21, 4, -5, 26, -14, 61, -10, -8),
    ),
    "backcut": (
        (26, 53, 16, 4, -7, 28, 4, 75, -10, -5),
        (3, 77, 19, 27, 9, -8, 15, 52, -6, 3),
        (-27, 65, 42, 92, 31, -26, 25, 57, 4, 8),
    ),
    "parry": (
        (-21, 24, 46, 18, 17, 4, 23, 72, -8, 5),
        (4, 39, 40, 70, 8, 28, 12, 77, -5, -1),
        (-14, 43, 32, 44, 16, 15, 14, 63, -6, -3),
    ),
}


def lerp(a, b, t):
    return [u + (v - u) * t for u, v in zip(a, b)]


def segment(records, f):
    for (x, a), (y, b) in itertools.pairwise(records):
        if x <= f <= y:
            return a, b, (f - x) / max(1, y - x)
    return records[-1][1], records[-1][1], 0


def support(keys, move, times, g):
    load, release, hit, stop, follow, end = times
    start = keys[0]["f"]
    if g["name"] in POLES:
        prep, peak, carry = HAFT.get(move, (CLOSE, GUARD, CLOSE))
        if g["name"] == "spear" and move != "thrust" and move in HAFT:
            # Smaller rotational windup for the lighter, point-biased weapon.
            prep = (prep[0], prep[1], prep[2] * 0.65 + GUARD[2] * 0.35)
        records = [
            (start, GUARD),
            (load, prep),
            (hit, peak),
            (stop, peak),
            (follow, carry),
            (end, GUARD),
        ]
        for k in keys:
            f = k["f"]
            a, b, t = segment(records, f)
            if f == release:
                t *= 0.71
            # Earlier torso turn, later head of the weapon. Both hands stay on the shaft.
            yaw = lerp([a[2]], [b[2]], min(1, t * (1.53 if f == release else 1)))[0]
            k["pose"]["UpperTorso"][1] = yaw
            k["pose"]["Head"][1] = -yaw * 0.74
            k["staff"] = [lerp(a[j], b[j], t) for j in range(2)]
            if move == "duck" and f not in (start, end):
                k["staff"][1][1] += 0.31
    if g.get("shield"):
        sign = 1 if g["shield"] == "buckler" else 0
        ready = [26, 68, -7, 0, -6]
        carry = [34, 52, -9, -10, -6]
        if move in SHIELD_MOVES:
            data = {
                "block": (
                    [32, 54, -6, 5, -3],
                    [58, 38, 7, 12, -3],
                    [27, 66, -11, 9, -12],
                ),
                "deflect": (
                    [29, 62, -6, -10, 0],
                    [72, 29, 18, -8, 5],
                    [45, 42, -24, 34, 14],
                ),
                "bash": (
                    [13, 83, -16, 14, -8],
                    [87, 9, 11, -14, 2],
                    [70, 23, 4, -8, 0],
                ),
            }
            a, b, c = data[move]
            # Move the kite's long lower point away from the floor during a deep gather.
            if g["shield"] == "kite":
                a[0] += 18 if move == "bash" else 6 if g["name"] == "axe" else 0
        else:
            a, b, c = carry, [46, 49, 7 + 7 * sign, -9, 0], ready
        for k in keys:
            x, y, t = segment(
                [
                    (start, ready),
                    (load, a),
                    (hit, b),
                    (stop, b),
                    (follow, c),
                    (end, ready),
                ],
                k["f"],
            )
            upper, elbow, spread, face, tilt = lerp(x, y, t)
            k["pose"]["LeftUpperArm"] = [upper, 0, spread]
            k["pose"]["LeftLowerArm"] = [elbow, 0, 0]
            k["guardFace"] = [tilt, face, 0]
            k["r6"]["Left Arm"] = [min(94, upper + 0.57 * elbow), face, spread * 0.67]


def shield(actor, kind):
    """Front plane at negative local Z. Each decorative box travels with the actual off-hand."""
    large = kind == "kite"
    r = 1.04 if large else 0.70
    metal = "FFF2A2" if large else "85F6FF"

    def piece(label, x, y, z, size, color, roll=0, glow=0):
        for rigid in (False, True):
            actor["extras"].append(
                {
                    "name": label,
                    "part": "LeftHand",
                    "rig": "R6" if rigid else "R15",
                    "p": [x, -0.79 + z, -y] if rigid else [x, y, z],
                    "r": [-90 if rigid else 0, 0, roll],
                    "size": size,
                    "color": color,
                    "bevel": 0.026,
                    "glow": glow,
                    "moveProp": True,
                    "role": "shield",
                }
            )

    piece("Shield grip", 0, 0, -0.26, [0.20, 0.84, 0.46], "321D22")
    for i in range(8):
        x = (i - 3.5) / 4
        h = (1 - x * x) ** 0.5
        drop = (1 - abs(x)) * 0.78 if large else 0
        piece(
            "Shield board" + str(i),
            x * r,
            -drop * 0.5,
            -0.565,
            [r * 0.257, 2 * r * h + drop, 0.15],
            "153156" if i % 2 else "194066",
        )
    for i in range(16):
        a = i * pi / 8
        b = a + pi / 8

        def point(v):
            return r * cos(v), r * sin(v) - (0.8 * (1 - abs(cos(v))) if large and sin(v) < 0 else 0)

        x, y = point(a)
        xx, yy = point(b)
        from math import atan2, degrees, hypot

        piece(
            "Shield rim" + str(i),
            (x + xx) / 2,
            (y + yy) / 2,
            -0.638,
            [hypot(xx - x, yy - y) + 0.036, 0.093, 0.127],
            "DF944A",
            degrees(atan2(yy - y, xx - x)),
        )
        if i % 2 == 0:
            piece(
                "Shield stud" + str(i),
                x * 0.83,
                y * 0.83,
                -0.681,
                [0.079, 0.079, 0.055],
                metal,
                45,
                1.6,
            )
    piece("Shield boss", 0, 0, -0.712, [0.63, 0.63, 0.157], "F0B452", 45)
    piece("Shield seal", 0, 0, -0.824, [0.40, 0.40, 0.083], "0A1F35", 45)
    piece("Shield star", 0, 0, -0.89, [0.21, 0.21, 0.076], metal, 45, 3.4)
    actor["probes"]["shield"] = {
        "part": "LeftHand",
        "offset": [0, 0, -0.93],
        "r6offset": [0, -1.72, 0],
    }
    actor["probes"]["rim"] = {
        "part": "LeftHand",
        "offset": [r, 0, -0.64],
        "r6offset": [r, -1.43, 0],
    }
