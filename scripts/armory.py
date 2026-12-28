"""Original block props. The mesh, endpoint probes and FX share one grip transform."""

from math import cos, radians, sin

# Relative mass, reach in studs, balance as fraction of reach, aerodynamic resistance, edge, trail, contrast
GEAR = {
    "knife": (0.38, 1.76, 0.32, 0.09, "CEFFF4", "14FFD5", "FFAC46"),
    "saber": (1.35, 3.34, 0.45, 0.20, "DFFFFF", "22C5FF", "FF9B29"),
    "glaive": (2.94, 5.35, 0.69, 0.37, "FFF6D1", "FF5217", "FFC635"),
    "spear": (1.74, 4.45, 0.48, 0.12, "F6EFFF", "B072FF", "46F6FF"),
    "axe": (2.56, 3.05, 0.76, 0.48, "FFEEC9", "FF582A", "FFF35C"),
    "maul": (4.40, 3.18, 0.86, 0.88, "FFF3C6", "FF8714", "FF375C"),
    "case": (3.30, 1.26, 0.70, 0.61, "E7FFF4", "67E8B0", "FFD475"),
    "none": (0, 0, 0, 0, "FFF1DE", "FF535D", "FFDD77"),
}


def equipment(name, mass=None, reach=None, balance=None, drag=None, strength=1, burden=0):
    m, r, b, d, core, color, accent = GEAR[name]
    m, r, b, d = (x if x is not None else y for x, y in zip((mass, reach, balance, drag), (m, r, b, d)))
    if name == "none" and any((m, r, b, d)):
        raise ValueError("Use burden and strength for a body action with empty hands.")
    if name == "spear" and r < 3:
        raise ValueError("Use at least 3 studs of reach for a supported spear.")
    if name == "glaive" and r < 3.5:
        raise ValueError("Use at least 3.5 studs of reach for a glaive.")
    if name != "none" and not (0.05 <= m <= 12 and 1.2 <= r <= 5.5 and 0.05 <= b <= 1 and 0 <= d <= 3):
        raise ValueError("Use mass 0.05..12, reach 1.2..5.5, balance 0.05..1, drag 0..3.")
    if not 0.25 <= strength <= 4 or not 0 <= burden <= 12:
        raise ValueError("Use strength 0.25..4 and burden 0..12.")
    return {
        "name": name,
        "mass": m,
        "reach": r,
        "balance": b,
        "drag": d,
        "strength": strength,
        "burden": burden,
        "core": core,
        "color": color,
        "accent": accent,
    }


def effort(g, move):
    """Bounded artistic response, with separate translational and rotational costs."""
    m, r = g["mass"], g["reach"] * g["balance"]
    rotate = 0.08 if move in ("thrust", "heave") else 1
    if move in ("left", "right", "duck", "backstep"):
        rotate = 0.04
    cost = (0.35 + g["burden"] + m * (0.69 + rotate * r * r * 0.49) + g["drag"] * 1.35) / g["strength"]
    return cost / (cost + 4.3)


def mount(distance, rigid, y=0, x=0):
    angle = radians(-50 if rigid else -48)
    c, s = cos(angle), sin(angle)
    return [
        x,
        (-0.72 if rigid else -0.03) + s * distance + c * y,
        -c * distance + s * y,
    ]


def offsets(distance, y=0, x=0):
    return {
        "offset": mount(distance, False, y, x),
        "r6offset": mount(distance, True, y, x),
    }


def attach(actor, g):
    name, r = g["name"], g["reach"]
    edge, hot, copper, dark, steel = g["core"], g["color"], "FFB353", "101934", "4C6484"
    weapon = name not in ("none", "case")

    def piece(label, at, size, color, y=0, glow=0, x=0):
        for rigid in (False, True):
            actor["extras"].append(
                {
                    "name": label,
                    "part": "RightHand",
                    "rig": "R6" if rigid else "R15",
                    "p": mount(at, rigid, y, x),
                    "r": [-50 if rigid else -48, 0, 0],
                    "size": size,
                    "color": color,
                    "bevel": 0.024,
                    "glow": glow,
                    "moveProp": True,
                    "role": "weapon" if weapon else "load",
                }
            )

    if name != "none":
        piece("Grip", 0, [0.18, 0.18, 1.12], dark)
        piece("Counterweight", -0.56, [0.27, 0.27, 0.19], copper)
        if name in ("knife", "saber"):
            piece("Guard", 0.50, [0.225, 0.78, 0.14], copper)
            piece("GuardInlay", 0.52, [0.24, 0.33, 0.18], dark)
            piece("Steel", 0.52 + (r - 0.65) * 0.50, [0.115, 0.295, r - 0.65], steel)
            piece(
                "LiveEdge",
                0.55 + (r - 0.58) * 0.5,
                [0.124, 0.067, r - 0.58],
                edge,
                -0.123,
                2.7,
            )
            piece("Spine", 0.6 + (r - 0.84) * 0.5, [0.125, 0.066, r - 0.84], dark, 0.118)
            piece("Tip", r - 0.11, [0.104, 0.14, 0.22], hot, -0.05, 1.8)
            piece(
                "Fuller",
                0.58 + (r - 0.76) * 0.5,
                [0.13, 0.026, r - 0.76],
                hot,
                0.04,
                2.2,
            )
        elif name == "case":
            piece("Cargo", r * 0.64, [1.22, 1.08, r * 0.72], dark)
            for s in (-1, 1):
                piece(f"Brace{s}", r * 0.64, [0.13, 1.13, r * 0.74], copper, x=s * 0.46)
            piece("Status", r * 0.64, [1.25, 0.18, r * 0.50], hot, glow=1.4)
        else:
            start = -1.08 if name in ("spear", "glaive") else -0.5
            piece("Haft", (start + r - 0.44) / 2, [0.16, 0.16, r - 0.44 - start], dark)
            for i in range(3):
                piece(
                    f"Binding{i}",
                    0.54 + (r - 0.98) * i * 0.46,
                    [0.23, 0.23, 0.11],
                    copper,
                )
            if name == "spear":
                for j, width in enumerate((0.32, 0.39, 0.27, 0.16)):
                    piece(
                        f"Lance{j}",
                        r - 0.665 + j * 0.19,
                        [0.14, width, 0.19],
                        edge if j > 1 else steel,
                        glow=0.5,
                    )
                piece("Spur", r - 0.405, [0.15, 0.069, 0.81], hot, glow=2.6)
                piece("Tail", -1.08, [0.23, 0.23, 0.2], copper)
            elif name == "glaive":
                piece("Ferrule", -1.03, [0.25, 0.25, 0.23], copper)
                piece("Socket", r - 1.48, [0.28, 0.43, 0.31], copper)
                piece("Back hook", r - 1.34, [0.23, 0.63, 0.22], steel, 0.16)
                piece("Glaive", r - 0.89, [0.168, 0.45, 1.32], steel)
                piece("Channel", r - 0.84, [0.19, 0.058, 1.41], hot, 0.06, 2.3)
                piece("Cutting edge", r - 0.88, [0.174, 0.075, 1.37], edge, -0.24, 1.86)
                piece("Point", r - 0.125, [0.14, 0.238, 0.25], edge, -0.096, 1.43)
            elif name == "axe":
                piece("Socket", r - 0.41, [0.39, 0.81, 0.49], copper)
                piece("Cheek", r - 0.46, [0.28, 0.83, 0.69], steel, -0.40)
                piece("Beard", r - 0.53, [0.20, 0.31, 1.06], dark, -0.80)
                piece("Bit", r - 0.54, [0.13, 0.10, 1.08], hot, -0.98, 3)
            else:
                piece("Anvil", r - 0.52, [0.94, 1.76, 0.97], dark)
                for s in (-1, 1):
                    piece(f"Face{s}", r - 0.52, [1.03, 0.19, 1.04], steel, s * 0.96)
                    piece(f"Forge{s}", r - 0.52, [0.98, 0.079, 1.01], hot, s * 0.78, 3.1)
                    piece(f"Band{s}", r - 0.52 + s * 0.355, [0.97, 1.49, 0.095], copper)
                piece("Core", r - 0.52, [0.98, 0.48, 0.48], copper)
                piece("Seal", r - 0.52, [1, 0.31, 0.31], edge, glow=3.4)
    actor["probes"] = {
        "grip": dict(part="RightHand", **offsets(0)),
        "tip": dict(part="RightHand", **offsets(r))
        if r
        else {"part": "RightHand", "offset": [0, -0.21, 0], "r6offset": [0, -1, 0]},
        "elbow": {
            "part": "RightLowerArm",
            "offset": [0, 0.375, 0],
            "r6offset": [0, 0, 0],
        },
        "head": {"part": "Head"},
        "chest": {"part": "UpperTorso"},
        "free": {"part": "LeftHand", "r6offset": [0, -0.72, 0]},
        "rightFoot": {"part": "RightFoot", "r6offset": [0, -1, 0]},
        "leftFoot": {"part": "LeftFoot", "r6offset": [0, -1, 0]},
    }
    if name in ("spear", "glaive"):
        actor["probes"]["support"] = dict(part="LeftHand", **offsets(0))
    if weapon:
        actor["probes"]["base"] = dict(
            part="RightHand",
            **offsets(0.55 if name in ("saber", "knife") else r - (1.58 if name == "glaive" else 0.80)),
        )
    if name in ("maul", "axe"):
        actor["probes"]["edge"] = dict(part="RightHand", **offsets(r - 0.52, -1.03))
    elif weapon:
        actor["probes"]["edge"] = dict(part="RightHand", **offsets(r - 0.06, -0.10))
