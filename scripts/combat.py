"""Generate editable, load-sensitive movement studies for both Roblox rigs."""

import argparse
import json
from copy import deepcopy
from math import cos, pi, sin
from pathlib import Path

from armory import GEAR, attach, effort, equipment
from moves import make as base_take
from moves import stance
from technique import SABER, SHIELD_MOVES, SHIELD_POSES, support
from technique import shield as mount_shield

# Chest yaw, upper arm pitch, elbow flex, blade pitch before chest lean,
# arm spread, wrist yaw, off-arm pitch/flex, lean and roll. Separate path for each gesture.
PATHS = {
    "slash": (
        (-39, 74, 63, 87, 31, -13, 20, 79, 4, -6),
        (12, 93, 8, 14, 5, 4, -23, 72, -10, -7),
        (36, 56, 9, 6, -5, 23, -43, 64, -15, -10),
    ),
    "backcut": (
        (34, 52, 17, 4, -9, 32, -27, 62, -15, -8),
        (-2, 83, 24, 25, 19, -9, 15, 54, -4, 3),
        (-39, 90, 44, 66, 38, -21, 35, 66, 6, 9),
    ),
    "thrust": (
        (-33, 7, 80, 14, 16, 6, 35, 68, -3, 6),
        (23, 96, 4, 13, 0, -14, -42, 40, -13, -5),
        (27, 99, 3, 12, -3, -18, -56, 39, -16, -7),
    ),
    "smash": (
        (-26, 124, 47, 118, 24, 0, 54, 88, 10, 6),
        (9, 76, 6, -8, 10, 0, -29, 81, -15, -4),
        (18, 59, 8, 0, 5, 0, -49, 70, -18, -5),
    ),
    "sweep": (
        (-51, 40, 37, 16, 42, -31, 10, 82, -5, -3),
        (1, 74, 15, 10, 22, 1, -24, 65, -9, -1),
        (51, 64, 19, 18, -4, 36, -50, 59, -10, -1),
    ),
    "parry": (
        (-28, 13, 57, 26, 20, -14, 31, 79, -10, 3),
        (18, 51, 71, 78, 1, 28, -6, 75, -3, -6),
        (-5, 42, 73, 69, 22, -10, -19, 66, -8, 5),
    ),
    "hook": (
        (-42, 10, 69, 0, 50, -21, 36, 90, -5, 4),
        (23, 74, 40, 0, 14, 0, -9, 82, -10, -3),
        (41, 62, 58, 0, -19, 0, -43, 64, -13, -6),
    ),
    "uppercut": (
        (-32, -26, 55, 0, 17, 0, 42, 78, -24, -15),
        (12, 45, 66, 0, 9, 0, 0, 77, 0, 5),
        (34, 85, 53, 0, 1, 0, -18, 74, 9, 8),
    ),
    "palm": (
        (-25, 5, 85, 0, 11, 0, 32, 84, -5, 3),
        (25, 97, 5, 0, 0, 0, -11, 75, -11, -4),
        (30, 100, 5, 0, -3, 0, -29, 75, -14, -2),
    ),
    "heave": (
        (-29, -8, 17, -28, 17, 0, 54, 41, -24, -13),
        (-2, 30, 41, 7, 24, 0, 27, 58, 1, 3),
        (19, 74, 67, 68, 21, 0, -25, 72, 9, 10),
    ),
}
EVADES = ("left", "right", "backstep", "duck")
BARE = ("hook", "uppercut", "palm")
ACTIONS = tuple(PATHS) + EVADES + SHIELD_MOVES
RUSH = [0.32, 0.06, 0.71, 0.52]
CATCH = [0.22, 0.58, 0.58, 0.97]


def guard(g):
    if g["name"] == "none":
        return (-20, 24, 85, 0, 9, 0, 37, 82, -10, 3)
    if g["name"] == "case":
        return (-12, 12, 32, -13, 13, 0, 13, 49, -6, -3)
    return (-21, 28, 39, 30, 12, 0, 24, 71, -7, 3)


def pose(f, angles, pos, g, ease="sine", tier=1):
    yaw, arm, elbow, pitch, spread, twist, left, bend, lean, roll = angles
    # The grip has a mounting angle so an extended forearm can aim straight forward.
    wrist = max(-59, min(55, pitch + 48 - arm - elbow))
    rigid = pitch + 50
    if g["name"] == "none":
        wrist, rigid = -6, arm + elbow * 0.54
    k = stance(
        f,
        yaw,
        (arm, elbow, wrist, spread),
        (left, bend),
        list(pos),
        rigid,
        lean,
        roll,
        ease,
    )
    k["pose"]["RightHand"][1] = twist * 0.68
    k["pose"]["RightUpperArm"][1] = twist * 0.32
    k["r6"]["Right Arm"][1] = twist * 0.68
    k["r6"]["Torso"][0] = lean * 0.53
    k["r6"]["Torso"][2] = roll * 0.39
    k["r6"]["Head"][0] = -lean * 0.36
    # Allow for the rigid torso's hip travel and smaller turning radius.
    k["r6p"] = [pos[0] * 0.88, 3, pos[2] * 0.84]
    if tier > 1:
        k["minTier"] = tier
    return k


def between(a, b, t):
    return [x * (1 - t) + y * t for x, y in zip(a, b)]


def attack(move, start, g, w):
    family = (
        SHIELD_POSES if move in SHIELD_MOVES else SABER if g["name"] == "saber" and move in SABER else PATHS
    )
    a, b, c = (list(x) for x in family[move])
    lift = move == "heave"
    reverse = move == "backcut"
    axial = move in ("thrust", "palm", "bash")
    heavy = move == "smash" or lift
    deflect = move in ("parry", "deflect", "block")
    sign = -1 if reverse else 1
    # A high moment of inertia changes the preparation and braking more than the snap.
    ready = guard(g)
    load = start + round((6 if deflect else 9 if heavy else 7) + (13 if heavy else 10) * w)
    drive = load + round((4 if axial or deflect else 5) + w * (9 if lift else 5))
    stop = drive + (0 if lift or move in ("sweep", "backcut") else 1 + int(heavy and w > 0.55))
    follow = stop + round(3 + w * (8 if lift else 5))
    recover = follow + round((12 if heavy else 9) + (19 if heavy else 13) * w)
    a[0] -= sign * w * 12
    a[1] -= w * 9
    a[7] += w * 6
    a[9] -= sign * w * 4
    c[0] += sign * w * (4 if axial else 8)
    c[8] -= w * (3 if heavy else 5)
    c[6] -= w * 12
    if move == "smash":
        # Keep the broad hammer face clear on the low pass. Aim at an imaginary waist-high target.
        safe = max(0, g["reach"] - 2.6) * 6
        b[3] += safe
        c[3] += safe
    if g["name"] in ("maul", "axe"):
        # Give the low corner of a broad head its own clearance, including the recovery.
        extra = max(0, g["reach"] - 3) * 4
        if move == "backcut":
            a[3] += 14 + extra
        if move in ("slash", "thrust", "smash"):
            b[3] += 8 + extra
            c[3] += 20 + extra
            c[1] += 7
    if lift:
        a[3] += 27
        a[1] += 14
        a[8] += 6
    rest = [0, 2.68 - 0.10 * w, 0]
    loaded = [
        sign * (0.13 + w * 0.14),
        (2.50 if lift else 2.28 if move == "uppercut" else 2.60) - 0.28 * w,
        0.18 + w * 0.11,
    ]
    contact = [
        -0.06 * sign,
        (2.70 if move == "uppercut" else 2.54) - 0.14 * w,
        -(0.40 if axial else 0.24),
    ]
    carried = [
        -sign * (0.12 + 0.14 * w),
        (2.70 if move in ("uppercut", "backcut", "heave") else 2.49) - 0.21 * w,
        -(0.47 if axial else 0.29),
    ]
    if deflect:
        carried = [0.13, 2.44, 0.27]
    prime = between(ready, a, 0.48)
    prime[0] += sign * 6
    prime[1] -= (9 + 10 * w) if not reverse else -10
    prime[2] += 7
    prime[3] -= 9 * w
    start_pose = pose(start, ready, rest, g, "smoother")
    prep = pose(
        start + round((load - start) * 0.48),
        prime,
        between(rest, loaded, 0.7),
        g,
        "sine",
        3,
    )
    prep["pose"]["Head"][1] -= sign * 8
    if lift:
        prep["p"][1] += 0.09
    # Release the trunk before the hand. Linear on the final approach avoids easing to zero at contact.
    lead = between(a, b, 0.44)
    lead[0] = a[0] * 0.36 + b[0] * 0.64
    lead[2] += 10 * w
    lead[3] = a[3] * 0.65 + b[3] * 0.35
    lead[8] += 3 * w
    release = drive - max(2, round((drive - load) * 0.41))
    keys = [
        start_pose,
        prep,
        pose(load, a, loaded, g, RUSH),
        pose(release, lead, between(loaded, contact, 0.67), g, "linear"),
        pose(drive, b, contact, g, "hold" if stop > drive else CATCH),
    ]
    if stop > drive:
        keys.append(pose(stop, b, contact, g, CATCH))
    keys.append(pose(follow, c, carried, g, "sine"))
    settle = between(c, ready, 0.36)
    settle[1] -= 6 * w
    settle[2] += 7 * w
    settle[3] -= 7 * w
    settle[8] -= 3 * w
    keys.append(
        pose(
            follow + round((recover - follow) * 0.41),
            settle,
            between(carried, rest, 0.40),
            g,
            "smoother",
            2,
        )
    )
    rebound = between(c, ready, 0.965)
    rebound[2] += 4 + 3 * w
    rebound[8] += 1 + 2 * w
    keys += [
        pose(recover - 3, rebound, between(carried, rest, 0.96), g, "sine", 4),
        pose(recover, ready, rest, g),
    ]
    return keys, [load, release, drive, stop, follow, recover]


def evade(move, start, g, w):
    side = -1 if move == "left" else 1
    duck, back = move == "duck", move == "backstep"
    load = start + round(4 + 5 * w)
    drive = load + round(5 + 5 * w)
    follow = drive + round(3 + 3 * w)
    recover = follow + round(12 + 10 * w)
    ready = guard(g)
    rest = [0, 2.68 - w * 0.1, 0]
    step = 0 if duck else (1 - 0.20 * w)
    dx = 0 if back else 1.28 * side * step
    dz = 1.24 * step if back else 0
    dip = 0.26 * w
    loaded = [0.11 if duck else -dx * 0.12, 2.43 - dip, -0.11 if back else 0]
    end = [dx if not duck else -0.32, (2.16 if duck else 2.48) - dip, dz]
    over = [end[0] * 1.12, end[1] + (0.06 if duck else -0.07), dz * 1.05]
    coil = [-30, 16, 64, 35, 11, 0, 32, 78, -18, -side * 5]
    dodge = [
        -32 if back else -8,
        55,
        45,
        31,
        18,
        -10,
        26,
        89,
        17 if back else -17,
        -side * 17,
    ]
    if duck:
        dodge = [14, 31, 72, 31, 14, -6, 12, 94, -39, -18]
    past = between(dodge, ready, 0.14)
    past[0] += 18 * side
    past[9] *= 0.6
    if duck and g["reach"]:
        dodge[3] = 62
        past[3] = 55
        dodge[4] = 22
        past[4] = 23
    if g["name"] == "case":
        for row in (coil, dodge, past):
            row[1:6] = [50, 35, 52, 33, 0] if duck else [22, 36, 10, 24, 0]
    if duck and g["name"] == "case":
        dodge[8] = -26
        past[8] = -22
    keys = []

    # Separate lead and trailing plants. The support ankle stays still while the other foot lifts.
    def key(f, angles, pos, travel, lift, ease):
        k = pose(f, angles, pos, g, ease)
        k["feet"], k["r6stance"] = {}, {}
        for s, name in ((1, "Right"), (-1, "Left")):
            i = 0 if s == side else 1
            x = s * 0.69 + dx * travel[i]
            z = s * 0.43 + dz * travel[i]
            k["feet"][name] = [x, 0.35 + lift[i] * step, z]
            k["r6stance"][name] = [
                s * 0.68 + dx * travel[i] * 0.88,
                s * 0.47 + dz * travel[i] * 0.84,
            ]
        keys.append(k)

    none = (0, 0)
    key(start, ready, rest, none, none, "sine")
    key(load, coil, loaded, none, none, "in")
    key(
        load + (drive - load) // 2,
        between(coil, dodge, 0.54),
        between(loaded, end, 0.43),
        (0.54, 0),
        (0.37, 0),
        "linear",
    )
    key(drive, dodge, end, (1, 0.51), (0, 0.36), "brake")
    key(follow, past, over, (1, 1), none, "sine")
    key(
        follow + round((recover - follow) * 0.33),
        between(past, coil, 0.45),
        between(end, rest, 0.32),
        (1, 0.5),
        (0, 0.29),
        "linear",
    )
    key(
        follow + round((recover - follow) * 0.65),
        between(past, ready, 0.73),
        between(end, rest, 0.72),
        (0.52, 0),
        (0.25, 0),
        "smoother",
    )
    key(recover, ready, rest, none, none, "sine")
    return keys, [load, drive - 2, drive, drive, follow, recover]


def arena(t):
    # Indigo stone, a low ember horizon, and a sparse gold inlay for foot placement.
    t.update(
        sky="55597F",
        horizon=["FF8D57", "874472", "24214B", "060C21"],
        stage=[],
        bloom=0.43,
    )

    def block(name, p, size, color, r=(0, 0, 0), glow=0, shape="box"):
        t["stage"].append(
            {
                "name": name,
                "p": p,
                "size": size,
                "r": r,
                "color": color,
                "glow": glow,
                "shape": shape,
            }
        )

    block("Court", [0, -0.26, 0], [34, 0.52, 34], "24203C")
    for i in range(-5, 6):
        block("Stone joint", [3 * i, 0.001, 0], [0.03, 0.004, 34], "0B0D21")
        block("Stone joint", [0, 0.001, 3 * i], [34, 0.004, 0.03], "0B0D21")
    for i in range(48):
        a = i * pi / 24
        x, z = sin(a), cos(a)
        block(
            "Dial",
            [x * 5.8, 0.008, z * 5.8],
            [0.075, 0.009, 0.49 if i % 4 == 0 else 0.15],
            "FEB757",
            [0, 7.5 * i, 0],
            1.1,
        )
        if i % 4:
            block(
                "Inlay",
                [x * 6.24, 0.006, z * 6.24],
                [0.80, 0.01, 0.035],
                "E16D3D",
                [0, 7.5 * i, 0],
                0.88,
            )
    for i in range(16):
        a = i * pi / 8
        x, z = sin(a) * 13, cos(a) * 13
        if z < -1 or (x > 0 and z < 4):
            continue
        h = 2.6 if i % 2 else 4.8
        for label, y, w, thickness, c, g in (
            ("Obsidian", h / 2, 0.71, h, "201D39", 0),
            ("Crown", h, 0.96, 0.18, "110F23", 0),
            ("Lantern", h + 0.47, 0.6, 0.78, "FF6830", 2.6),
            ("Cap", h + 0.9, 0.86, 0.12, "15152F", 0),
        ):
            block(label, [x, y, z], [w, thickness, w], c, [0, 22.5 * i, 0], g)
        block(
            "Rail",
            [15 * sin(a + pi / 16), 0.55, 15 * cos(a + pi / 16)],
            [6, 1.1, 0.27],
            "151128",
            [0, 22.5 * i + 11.25, 0],
        )
    t["lights"] = [
        {"name": n, "at": p, "power": power, "size": s, "color": c}
        for n, p, power, s, c in (
            ("Amber", [4, 8, -6], 1170, 5, "FFDAAC"),
            ("Sky", [-6, 6, -3], 620, 6, "959BFF"),
            ("Dusk", [-2, 5, 6], 1950, 3, "FF5429"),
            ("Kick", [4, 3, 4], 590, 3, "45CFFF"),
        )
    ]


def create(sequence, weapon=None, rig="R15", shield=None, **settings):
    if not sequence or any(m not in ACTIONS for m in sequence):
        raise ValueError("Choose comma-separated actions from " + ", ".join(ACTIONS))
    main = next((m for m in sequence if m not in EVADES), sequence[0])
    choice = {"smash": "maul", "thrust": "spear", "heave": "case"}
    default = "none" if main in BARE + EVADES else choice.get(main, "saber")
    if not weapon and shield:
        default = "saber"
    g = equipment(weapon or default, **settings)
    if shield or any(m in SHIELD_MOVES for m in sequence):
        if g["name"] not in ("knife", "saber", "axe") or shield not in (
            None,
            "buckler",
            "kite",
        ):
            raise ValueError("Choose a buckler or kite with a one-handed saber, knife or axe.")
        g["shield"] = shield or "buckler"
        g["burden"] += 0.35 if g["shield"] == "buckler" else 1.14
    for m in sequence:
        if m in EVADES:
            continue
        if (m == "heave") != (g["name"] == "case") or (m in BARE) != (g["name"] == "none"):
            raise ValueError("Use a single load per take. Split armed, bare-handed and cargo actions.")
    t = base_take("idle")
    t.pop("loop", None)
    t.update(
        name="Combat study " + main,
        rig=rig,
        detail=4,
        gear=g,
        beats=[],
        camera=[],
        fitFrame=0.91,
        guardEyes=bool(g.get("shield")) or g["name"] in ("maul", "axe", "case", "glaive", "spear"),
    )
    arena(t)
    a = t["actors"][0]
    a.update(
        keys=[],
        feet={"Right": [0.69, 0.35, 0.43], "Left": [-0.69, 0.35, -0.43]},
        secondary={"mode": "attack", "amount": 0.48, "pins": [], "locks": []},
    )
    a["palette"].update(shirt="1B457C", sleeve="142141", legs="141A32", shoe="E7F9FF")
    attach(a, g)
    if g.get("shield"):
        mount_shield(a, g["shield"])
    base = 0
    for j, m in enumerate(sequence):
        w = effort(g, m)
        keys, times = (evade if m in EVADES else attack)(m, base, g, w)
        load, release, hit, stop, follow, end = times
        support(keys, m, times, g)
        a["keys"].extend(keys)
        a["secondary"]["pins"].extend((base, load, follow, end))
        a["secondary"]["locks"].append([release - 1, stop + 1])
        beat = {
            "action": m,
            "effort": round(w, 4),
            "start": base,
            "load": load,
            "release": release,
            "contact": hit,
            "holdEnd": stop,
            "follow": follow,
            "ready": end,
        }
        t["beats"].append(beat)
        for label in ("load", "release", "contact", "follow", "ready"):
            if label == "contact":
                title = "Clear" if m in EVADES else "Lift" if m == "heave" else "Contact"
            else:
                title = label.capitalize()
            t["marks"].append({"name": f"{m.capitalize()}{j + 1}{title}", "f": beat[label]})
        # A small tracking move. Leave the action axis and the target on the same side.
        dist = max(0, g["reach"] - 1.7)
        height = 2.74 + 0.39 * dist
        if m in ("backcut", "slash", "parry", "smash", "heave"):
            height += 0.39 if m != "smash" else 0.70
        elif m in EVADES + ("sweep", "thrust"):
            height -= 0.28 * dist
        angle = (
            24
            if m in EVADES
            else 72
            if m == "heave"
            else 59
            if m in ("thrust", "smash", "slash", "palm", "uppercut")
            else 42
        )
        if m in SHIELD_MOVES:
            angle = {"block": -27, "deflect": -11, "bash": -38}[m]
        for f, pan, lens in (
            (base, -5, 35),
            (load, -3, 36),
            (hit, 3, 34),
            (end, 7, 35),
        ):
            theta = (angle + pan) * pi / 180
            radius = 11.6 + dist * 1.35
            slam = m == "smash" and f in (hit, end)
            elevation = 5.25 if slam else (3.8 if m in EVADES else 3.2)
            t["camera"].append(
                {
                    "f": f,
                    "eye": [sin(theta) * radius, elevation, -cos(theta) * radius],
                    "at": [
                        0.36 if g["reach"] else 0,
                        2.52 if slam else height,
                        -1.83 if slam else -0.52 - dist * 0.39,
                    ],
                    "fov": lens,
                    "r6fov": lens + 2,
                    "ease": "sine",
                    "cut": bool(j and f == base),
                }
            )
        base = end + 2
    t["frames"] = base + 4
    a["keys"].append(dict(deepcopy(a["keys"][-1]), f=t["frames"] - 1))
    from combat_fx import score

    score(t)
    return t


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("actions", help="Comma-separated sequence of " + ", ".join(ACTIONS))
    p.add_argument("out", type=Path)
    p.add_argument("--weapon", choices=GEAR)
    p.add_argument("--shield", choices=("buckler", "kite"))
    p.add_argument("--rig", choices=("R15", "R6"), default="R15")
    for key in ("mass", "reach", "balance", "drag", "burden", "strength"):
        p.add_argument("--" + key, type=float)
    a = p.parse_args()
    t = create(
        a.actions.split(","),
        **{k: v for k, v in vars(a).items() if k not in ("actions", "out") and v is not None},
    )
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("x", encoding="utf-8") as f:
        json.dump(t, f, indent=2)


if __name__ == "__main__":
    main()
