"""Write an editable original R15/R6 take. All animation channels remain editable after a build."""

import argparse
import json
import math
from pathlib import Path

MOVES = ("idle", "guard", "transition", "walk", "run", "jab", "slash", "combo")
ASSETS = Path(__file__).resolve().parents[1] / "assets"


def weapon(actor):
    # The blade runs down the grip's local -Z axis. The R6 hilt is tilted in its rigid palm.
    for name, y, z, wide, high, length, color, light in (
        ("Pommel", 0, 0.65, 0.23, 0.24, 0.18, "F87929", 0),
        ("Hilt", 0, 0, 0.16, 0.16, 1.26, "172340", 0),
        ("Guard", 0, -0.56, 0.26, 0.86, 0.15, "F79B38", 0),
        ("Ferrule", 0, -0.73, 0.19, 0.34, 0.25, "26324F", 0),
        ("Blade", 0, -2.05, 0.095, 0.245, 2.55, "A4D8F5", 0.3),
        ("Edge", -0.111, -2.09, 0.105, 0.058, 2.59, "67E9FF", 2.5),
        ("Spine", 0.093, -2, 0.112, 0.067, 2.5, "26324F", 0),
        ("Tip", -0.056, -3.39, 0.08, 0.132, 0.21, "A4D8F5", 0.4),
    ):
        for rig, angle, drop in (("R15", 0, -0.03), ("R6", -36, -0.69)):
            s, c = math.sin(math.radians(angle)), math.cos(math.radians(angle))
            actor["extras"].append(
                {
                    "name": name,
                    "part": "RightHand",
                    "p": [0, drop + c * y - s * z, s * y + c * z],
                    "r": [angle, 0, 0],
                    "rig": rig,
                    "size": [wide, high, length],
                    "color": color,
                    "bevel": 0.012,
                    "glow": light,
                    "moveProp": True,
                    "role": "weapon",
                }
            )


def stance(f, torso, right, left, pos, rigid, lean=-5, roll=0, ease="smooth"):
    shoulder, elbow, wrist, spread = right
    return {
        "f": f,
        "p": pos,
        "r6p": [pos[0], 3, pos[2] * 0.55],
        "ease": ease,
        "pose": {
            "UpperTorso": [lean, torso, roll],
            "Head": [-lean * 0.61, -torso * 0.88, -roll * 0.55],
            "RightUpperArm": [shoulder, 0, spread],
            "RightLowerArm": [elbow, 0, 0],
            "RightHand": [wrist, 0, 0],
            "LeftUpperArm": [left[0], 0, -12],
            "LeftLowerArm": [left[1], 0, 0],
        },
        "r6": {
            "Torso": [0, torso * 0.65, 0],
            "Head": [0, -torso * 0.61, 0],
            "Right Arm": [rigid, 0, spread * 0.64],
            "Left Arm": [left[0] + left[1] * 0.41, 0, -11],
        },
    }


def walk(t, a, run):
    n = 18 if run else 30
    t.update(frames=n, loop=True)
    a.pop("r6stance")
    a["feet"] = {side: [sign * 0.5, 0.35, 0] for side, sign in (("Right", 1), ("Left", -1))}
    a["secondary"] = {"mode": "move", "period": n / t["fps"], "amount": 0.78}
    a["keys"] = []
    for i in range(n):
        u = i / n
        phase = 2 * math.pi * u
        stride = 0.74 if run else 0.57
        contact = 0.38 if run else 0.5
        feet = {}
        for side, sg in (("Right", 1), ("Left", -1)):
            v = (u + (0 if sg == 1 else 0.5)) % 1
            swing = max(0, (v - contact) / (1 - contact))
            z = (2 * v / contact - 1) if v < contact else math.cos(math.pi * swing)
            feet[side] = [
                sg * 0.53,
                0.35 + (0.55 if run else 0.31) * math.sin(math.pi * swing) ** 2,
                stride * z,
            ]
        bob = (0.151 if run else 0.085) * math.sin(phase * 2 - 1.4)
        axis = math.cos(phase)
        swing = axis * (40 if run else 24)
        k = stance(
            i,
            axis * 6,
            (-swing - 14, 64 if run else 22, 0, 9),
            (swing - 14, 64 if run else 22),
            [0.081 * math.sin(phase), 2.68 + bob, 0],
            -swing + 6,
            -17 if run else -6,
            0,
            "linear",
        )
        k["feet"] = feet
        k["r6"]["Torso"] = [0, 0, 0]
        k["r6"]["Head"] = [0, 0, 0]
        angle = axis * (36 if run else 23)
        # Align one corner of the longer projected R6 leg to the ground.
        h = math.radians(abs(angle))
        k["r6p"][1] = 1 + 2 * math.cos(h) + 0.5 * math.sin(h) + 0.026
        for side, sg in (("Right", 1), ("Left", -1)):
            k["r6"][side + " Leg"] = [angle * sg, 0, 0]
        a["keys"].append(k)
    for side, frame in (("Right", 0), ("Left", n // 2)):
        t["marks"].append({"f": frame, "name": side + "Plant"})
        t["sfx"].append(
            {
                "kind": "step",
                "name": side + "Step",
                "f": frame,
                "pitch": 1.05 if run else 0.83,
                "duration": 0.22,
                "db": -9,
                "pan": 0.12 if side == "Right" else -0.12,
            }
        )


def make(name):
    t = json.loads((ASSETS / "template.json").read_text(encoding="utf-8"))
    t.update(
        name="Movement " + name,
        marks=[],
        fx=[],
        sfx=[],
        layers=[],
        frames=72,
        detail=3,
    )
    a = t["actors"][0]
    a["origin"] = [0, 2.78, 0]
    t["camera"] = [{"f": 0, "eye": [9.7, 4.45, -8.4], "at": [0.55, 2.85, -0.93], "fov": 35}]
    if name in ("walk", "run"):
        walk(t, a, name == "run")
        return t
    relaxed = stance(0, -8, (1, 15, -30, 10), (1, 14), [0, 2.8, 0], 13, -2)
    ready = stance(0, -24, (22, 42, -20, 6), (21, 69), [0.07, 2.64, 0.05], 54, -9, 3)
    if name in ("idle", "guard"):
        t["loop"] = True
        base = relaxed if name == "idle" else ready
        inhale = (
            stance(34, -11, (5, 14, -35, 11), (5, 16), [0.028, 2.76, 0], 16, -1)
            if name == "idle"
            else stance(34, -28, (24, 45, -20, 7), (24, 72), [0.092, 2.61, 0.09], 58, -7, 2)
        )
        a["keys"] = [base, inhale, dict(base, f=71)]
        a["secondary"] = {"mode": name, "period": 3, "amount": 1.2}
        return t
    wind = stance(0, -15, (-16, 33, -11, 18), (-4, 38), [0.12, 2.58, 0.14], 6, -4, -3)
    if name == "transition":
        a["keys"] = [relaxed, dict(wind, f=20), dict(ready, f=33), dict(ready, f=58)]
        a["secondary"] = {
            "mode": "idle",
            "period": 3,
            "changes": [{"f": 13, "mode": "guard", "blend": 21}],
        }
        t["frames"] = 60
        t["marks"] = [{"f": 33, "name": "Ready"}]
        t["sfx"] = [{"name": "Cloth", "kind": "rush", "duration": 0.49, "f": 19, "db": -13}]
        return t
    if name == "jab":
        t["frames"] = 34
        punch = stance(10, 26, (95, 4, 0, 1), (-25, 87), [0.01, 2.67, -0.24], 84, -10, -6, "hold")
        a["keys"] = [
            ready,
            dict(wind, f=6, ease="in"),
            punch,
            dict(punch, f=12, ease="out"),
            dict(ready, f=23),
            dict(ready, f=33),
        ]
        a["secondary"] = {"mode": "attack", "pins": [10, 12]}
        t["marks"] = [{"f": 10, "name": "Impact"}]
        t["fx"] = [{"kind": "trail", "f": 6, "end": 15, "length": 4, "scale": 0.45}]
        t["sfx"] = [
            {"name": "Swing", "kind": "rush", "f": 4, "duration": 0.3, "db": -9},
            {"name": "Impact", "kind": "hit", "f": 10, "duration": 0.37, "db": -6},
        ]
        return t
    weapon(a)
    lead = 57 if name == "combo" else 0
    t["frames"] = lead + 56
    keys = []
    if lead:
        keys = [relaxed, dict(relaxed, f=21), dict(wind, f=29), dict(ready, f=42)]
        t["sfx"].append({"name": "Draw", "kind": "rush", "f": 25, "duration": 0.56, "db": -13})
        t["marks"] = [{"f": 0, "name": "Rest"}, {"f": 42, "name": "Ready"}]
    a["keys"] = keys + [
        dict(ready, f=lead),
        stance(lead + 9, -32, (53, 67, -12, 23), (17, 73), [0.13, 2.57, 0.19], 122, 3, -5),
        stance(
            lead + 15,
            -38,
            (72, 59, -13, 29),
            (18, 74),
            [0.14, 2.49, 0.14],
            135,
            3,
            -5,
            "in",
        ),
        stance(
            lead + 18,
            -6,
            (99, 16, -36, 10),
            (-18, 75),
            [0.05, 2.62, -0.09],
            107,
            -5,
            0,
            "linear",
        ),
        stance(
            lead + 20,
            14,
            (89, 7, -67, 0),
            (-28, 70),
            [-0.03, 2.57, -0.22],
            74,
            -10,
            -7,
            "out",
        ),
        stance(
            lead + 23,
            25,
            (53, 6, -65, -7),
            (-35, 65),
            [-0.09, 2.49, -0.27],
            34,
            -14,
            -9,
        ),
        stance(
            lead + 28,
            24,
            (46, 10, -61, -8),
            (-27, 57),
            [-0.08, 2.53, -0.25],
            31,
            -12,
            -8,
        ),
        stance(lead + 37, -3, (32, 18, -48, 8), (8, 66), [0.01, 2.62, -0.04], 33, -8, -2),
        dict(ready, f=lead + 47),
        dict(ready, f=t["frames"] - 1),
    ]
    a["secondary"] = {
        "mode": "idle" if lead else "guard",
        "period": 2.65,
        "locks": [[lead + 23, lead + 35]],
        "pins": [lead + 18, lead + 20, lead + 23],
        "changes": ([{"f": 17, "mode": "guard", "blend": 23}] if lead else [])
        + [
            {"f": lead, "mode": "attack", "blend": 9},
            {"f": lead + 33, "mode": "guard", "blend": 15},
        ],
    }
    t["marks"] += [
        {"f": lead + 15, "name": "Load"},
        {"f": lead + 20, "name": "Cut"},
        {"f": lead + 47, "name": "Recover"},
    ]
    for d, offset in enumerate((3.42, 2.85, 2.24)):
        t["fx"].append(
            {
                "kind": "trail",
                "f": lead + 16,
                "end": lead + 29,
                "length": 5 - d,
                "core": "DDFFFF" if not d else "24A5EF",
                "color": "38CEFF",
                "accent": "FFD682",
                "offset": [0, -0.03, -offset],
                "r6offset": [0, -0.69 - offset * 0.587785, -offset * 0.809017],
                "scale": 0.52 - d * 0.14,
                "minTier": 1 + d,
            }
        )
    t["sfx"] += [
        {
            "name": "Lift",
            "kind": "rush",
            "f": lead + 2,
            "duration": 0.45,
            "db": -15,
            "pitch": 1.22,
        },
        {"name": "Plant", "kind": "step", "f": lead + 14, "duration": 0.26, "db": -11},
        {
            "name": "Blade",
            "kind": "pass",
            "f": lead + 13,
            "duration": 0.53,
            "db": -5,
            "minTier": 1,
        },
        {"name": "Snap", "kind": "crack", "f": lead + 20, "duration": 0.21, "db": -11},
        {"name": "After", "kind": "tail", "f": lead + 21, "duration": 0.49, "db": -12},
        {"name": "Settle", "kind": "rush", "f": lead + 33, "duration": 0.43, "db": -14},
    ]
    t["layers"] = [
        {
            "id": "Moonstroke",
            "kind": "ribbon",
            "actor": a["id"],
            "socket": "RightGrip",
            "offset": [0, -0.03, -3.00],
            "r6offset": [0, -2.453, -2.427],
            "axis": [0, 0, -1],
            "r6axis": [0, -0.5878, -0.809],
            "width": 0.44,
            "length": 5,
            "smoothPath": True,
            "f": lead + 16,
            "end": lead + 28,
            "palette": [["DCFFFF", 3.6], ["12C7FF", 2.1], ["1564CD", 1.35]],
            "gain": [[lead + 16, 0], [lead + 19, 1], [lead + 22, 1], [lead + 28, 0]],
        }
    ]
    t["camera"] = [
        {
            "f": 0,
            "eye": [11.8, 4.7, -8.2],
            "at": [0.7, 3.44, -1.4],
            "fov": 40,
            "r6fov": 45,
        }
    ]
    return t


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("move", choices=MOVES)
    p.add_argument("out", type=Path)
    p.add_argument("--rig", choices=["R15", "R6"], default="R15")
    a = p.parse_args()
    t = make(a.move)
    t["rig"] = a.rig
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("x", encoding="utf-8") as file:
        json.dump(t, file, indent=2)


if __name__ == "__main__":
    main()
