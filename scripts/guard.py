"""Place two R15 equipment sets face to face for contact tests."""

from combat import create


def stage(a, x, z, sign):
    def place(p, advance=0):
        return [x + sign * (p[2] + advance), p[1], z - sign * p[0]]

    a["origin"] = place(a["origin"])
    a["yaw"] = sign * 90
    a["feet"] = {side: place(p) for side, p in a["feet"].items()}
    for k in a["keys"]:
        k["p"] = place(k["p"])
        k["r"] = [0, a["yaw"], 0]
        k.pop("r6p", None)
        k.pop("r6", None)
    a.pop("r6stance", None)


def pair(distance=10, offset=0, weapon="glaive", shield="kite"):
    """Return two neutral equipped actors with a shared camera and no choreography."""
    t = create(["thrust"], weapon)
    g = create(["block"], "saber", shield=shield)
    p, q = t["actors"][0], g["actors"][0]
    for a, sign, name in ((p, 1, "Lead"), (q, -1, "Guard")):
        a["id"] = name
        a["keys"] = [a["keys"][0]]
        a.pop("secondary", None)
        stage(a, sign * distance / 2, offset if sign > 0 else 0, sign)
    return dict(
        name="Pair",
        rig="R15",
        actors=[p, q],
        frames=24,
        fps=24,
        size=[1280, 720],
        camera=[dict(f=0, eye=[0, 4, -16], at=[0, 3, 0], fov=34)],
        fx=[],
        layers=[],
        sfx=[],
        marks=[],
        stage=[],
        detail=3,
        seed=42,
    )


if __name__ == "__main__":
    import argparse
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--distance", type=float, default=10)
    parser.add_argument("--weapon", choices=("glaive", "spear"), default="glaive")
    parser.add_argument("--shield", choices=("buckler", "kite"), default="kite")
    args = parser.parse_args()
    data = pair(args.distance, weapon=args.weapon, shield=args.shield)
    args.out.parent.mkdir(exist_ok=True, parents=True)
    with args.out.open("x", encoding="utf-8") as file:
        json.dump(data, file, indent=2)
