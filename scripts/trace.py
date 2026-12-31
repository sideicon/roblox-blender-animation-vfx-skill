"""Project part-local landmarks from a built take or fit a free limb to observed pixels."""

import argparse
import json
import sys
from copy import deepcopy
from math import radians, tan
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import numpy as np
from framing import bounds, extent, eye_test
from landmarks import read
from mathutils import Vector
from motion import r6name, rot, sample, tr


def camera(frame, size):
    view = frame["cam"].inverted()
    w, h = size
    focal = h / (2 * tan(radians(frame["fov"]) * 0.5))

    def project(world):
        p = view @ world
        if p.z >= -0.03:
            raise ValueError("A probe passed behind the camera. Move it or trim the shot.")
        return [w / 2 - focal * p.x / p.z, h / 2 + focal * p.y / p.z]

    return project


def resolve(actor, kind, custom):
    d = custom or actor.get("probes")
    if not d:
        d = {
            "grip": {"part": "RightHand", "r6offset": [0, -0.78, 0]},
            "tip": {
                "part": "RightHand",
                "offset": [0, -0.21, 0],
                "r6offset": [0, -1, 0],
            },
            "head": {"part": "Head"},
        }
    data = {}
    for name, s in d.items():
        part = s["part"]
        offset = s.get("offset", [0, 0, 0])
        if kind == "R6":
            part, offset = r6name(part), s.get("r6offset", offset)
        data[name] = (part, Vector(offset))
    return data


def export(take, actor, parts, samples, probes, size):
    boxes = bounds(take, parts)
    peak, prev = 0, None
    eyes = eye_test(actor, take["rig"])
    result = {
        "size": size,
        "fps": take["fps"],
        "actor": actor["id"],
        "rig": take["rig"],
        "frames": [],
    }
    for f, s in enumerate(samples):
        project = camera(s, size)
        body = s["actors"][actor["id"]]["body"]
        world = {n: body[part] @ p for n, (part, p) in probes.items()}
        points = {n: [round(v, 4) for v in project(p)] for n, p in world.items()}
        ratio, clear = extent(s, {actor["id"]: boxes[actor["id"]]}, size[0] / size[1])
        if not np.isfinite(ratio):
            raise ValueError(f"Frame {f} includes a box crossing the near plane.")
        speeds = {n: round((p - prev[n]).length * take["fps"], 4) for n, p in world.items()} if prev else {}
        prev = world
        peak = max(peak, ratio)
        hidden = eyes(s)
        if hidden:
            result.setdefault("propEyeOcclusion", []).append({"f": f, "eyes": hidden})
        result["frames"].append(
            {
                "f": f,
                "points": points,
                "cut": s["cut"],
                "speed": speeds,
                "propFloor": clear,
                "frameFraction": round(ratio, 6),
            }
        )
    lows = [r["propFloor"] for r in result["frames"] if r["propFloor"] is not None]
    result["minPropFloor"] = min(lows, default=None)
    result["maxFrameFraction"] = peak
    result["croppedFrames"] = [r["f"] for r in result["frames"] if r["frameFraction"] > 1]
    return result


def joint_axes(kind, limb):
    if limb == "Head":
        return {"Head": (0, 1, 2)}
    if kind == "R6":
        return {limb + " Arm": (0, 1, 2)}
    # Keep the elbow a hinge. The wrist and shoulder can rotate on all three axes.
    return {
        limb + "UpperArm": (0, 1, 2),
        limb + "LowerArm": (0,),
        limb + "Hand": (0, 1, 2),
    }


def solve_frame(project, sample_actor, parts, axes, goals, cap, prior):
    # Compose the changed limb around its true joint pivots in the sampled pose.
    base = sample_actor["body"]
    local = sample_actor["pose"]
    defs = {p["name"]: p for p in parts}
    pairs = [(name, j) for name, indices in axes.items() for j in indices]

    def angles(x):
        values = {n: [0.0] * 3 for n in axes}
        for (n, j), v in zip(pairs, x):
            values[n][j] = round(float(v), 6)
        return values

    chain = []
    for n in axes:
        p = defs[n]
        parent = p["parent"]
        pivot = Vector(p["joint"])
        chain.append(
            (
                n,
                parent,
                tr(pivot - Vector(defs[parent]["center"])) @ local[n],
                tr(Vector(p["center"]) - pivot),
            )
        )

    def residual(x):
        body = dict(base)
        delta = angles(x)
        for n, parent, start, end in chain:
            body[n] = body[parent] @ start @ rot(delta[n]) @ end
        return np.asarray(
            [np.asarray(project(body[part] @ off)) - target for part, off, target in goals]
        ).flatten()

    x = np.zeros(len(pairs))
    initial = residual(x)
    if prior is None:
        prior = x.copy()

    def cost(v):
        err = residual(v)
        return err @ err + 0.015 * (v @ v) + 0.054 * np.sum((v - prior) ** 2)

    for _ in range(14):
        r = residual(x)
        if max(abs(r)) < 0.03:
            break
        basis = np.eye(len(x))
        jac = np.stack([(residual(x + v * 0.05) - r) / 0.05 for v in basis], axis=1)
        update = np.linalg.solve(jac.T @ jac + 0.084 * basis, -jac.T @ r + 0.054 * prior - 0.069 * x)
        trials = [x] + [np.clip(x + step * update, -cap, cap) for step in (1, 0.5, 0.25, 0.125)]
        best = min(trials, key=cost)
        if np.linalg.norm(best - x) < 0.0001:
            break
        x = best
    if np.linalg.norm(residual(x)) > np.linalg.norm(initial):
        x *= 0
    return angles(x), x


def fit(take, actor, parts, samples, probes, size, observed, args):
    if "corrections" in actor:
        raise ValueError("Fit from the original project, or clear existing corrections before refitting.")
    if args.limb != "Head" and any(
        k.get("grips") or (take["rig"] == "R15" and "staff" in k) for k in actor["keys"]
    ):
        raise ValueError("This arm uses grip IK. Correct the grip or staff keys instead.")
    if not 0 < args.limit <= 35:
        raise ValueError("Select a per-axis correction limit above 0 and at most 35 degrees.")
    axes = joint_axes(take["rig"], args.limb)
    selected = args.names or [name for name, (part, p) in probes.items() if part in axes]
    if any(n not in probes or probes[n][0] not in axes for n in selected):
        raise ValueError("Use probes on the selected free limb only.")
    if any(f >= len(samples) for f in observed):
        raise ValueError("Align the annotation frames with the built project timeline first.")
    previous = None
    delta = {}
    # Treat explicitly keyed stop frames as one pose. A pinned frame freezes its entire hold.
    holds = {}
    for k, b in zip(actor["keys"], actor["keys"][1:]):
        if k.get("ease") == "hold":
            same = all(k.get(n) == b.get(n) for n in ("p", "pose", "r6", "r6p", "r"))
            holds[k["f"]] = b["f"] if same and not b.get("cut") else b["f"] - 1
    f = 0
    while f < len(samples):
        row = observed.get(f, {})
        view = samples[f]
        if row.get("cut") or view["cut"]:
            previous = None
        end = holds.get(f, f)
        goals = [
            (*probes[n], row["points"][n]) for n in selected if row.get("points", {}).get(n) is not None
        ]
        if not goals or any(i in args.pin for i in range(f, end + 1)):
            previous = None
        else:
            angles, previous = solve_frame(
                camera(view, size),
                view["actors"][actor["id"]],
                parts,
                axes,
                goals,
                args.limit,
                previous,
            )
            for index in range(f, end + 1):
                delta[str(index)] = angles
        f = end + 1
    if not delta:
        raise ValueError("No visible, unpinned observations match the selected probes.")
    outcome = deepcopy(take)
    target = next(a for a in outcome["actors"] if a["id"] == actor["id"])
    target["corrections"] = {"rig": take["rig"], "frames": delta}
    revised = sample(outcome, take["rig"])[2]
    report = {}
    for name in selected:
        part, p = probes[name]
        err = []
        for f, row in observed.items():
            point = row["points"].get(name)
            if point is None:
                continue
            project = camera(samples[f], size)
            err.append(
                [
                    np.linalg.norm(
                        np.asarray(project(frame["actors"][actor["id"]]["body"][part] @ p)) - point
                    )
                    for frame in (samples[f], revised[f])
                ]
            )
        if err:
            report[name] = {
                "count": len(err),
                "beforeMean": float(np.mean(err, axis=0)[0]),
                "afterMean": float(np.mean(err, axis=0)[1]),
                "afterMax": float(np.max(err, axis=0)[1]),
            }
    return target["corrections"], report


def main():
    if not bpy.app.background:
        raise SystemExit("Use a background Python process with bpy.")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("project", type=Path)
    p.add_argument("out", type=Path, help="New directory for points.json or a fitted source.json")
    p.add_argument("--actor")
    p.add_argument("--size", nargs=2, type=int, default=[640, 360])
    p.add_argument("--probes", type=Path)
    p.add_argument(
        "--fit",
        type=Path,
        help="Observed screen points, using the same timeline and canvas",
    )
    p.add_argument("--limb", choices=["Right", "Left", "Head"], default="Right")
    p.add_argument("--names", nargs="+")
    p.add_argument("--limit", type=float, default=16)
    p.add_argument("--pin", nargs="+", type=int, default=[])
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:])
    take = json.loads((args.project / "take.json").read_text(encoding="utf-8-sig"))
    w, h = args.size
    if w <= 0 or h <= 0 or abs(w * take["size"][1] / take["size"][0] - h) > 1:
        raise ValueError("Use the same aspect ratio as the project.")
    actor = next((a for a in take["actors"] if not args.actor or a["id"] == args.actor), None)
    if not actor:
        raise ValueError("Unknown actor.")
    custom = json.loads(args.probes.read_text(encoding="utf-8-sig")) if args.probes else None
    probes = resolve(actor, take["rig"], custom)
    parts, _, samples = sample(take, take["rig"])
    if args.out.exists() and any(args.out.iterdir()):
        raise FileExistsError("Choose a fresh output folder.")
    if args.fit:
        import shutil

        obs = read(args.fit, args.size, take["fps"])
        corrections, report = fit(take, actor, parts, samples, probes, args.size, obs, args)
        source = json.loads((args.project / "source.json").read_text(encoding="utf-8-sig"))
        # Lock the camera and effective animation settings used during measurement, including CLI overrides.
        source["camera"] = take["camera"]
        source.pop("fitFrame", None)
        source.pop("guardEyes", None)
        source.update(rig=take["rig"], detail=take["detail"], optimize=take["optimize"])
        for a, b in zip(source["actors"], take["actors"]):
            if "secondary" in b:
                a["secondary"] = b["secondary"]
            if a["id"] == actor["id"]:
                a["corrections"] = corrections
        args.out.mkdir(parents=True, exist_ok=True)
        for cue in source.get("sfx", []):
            if cue.get("file"):
                file = Path(cue["file"])
                if file.parent != Path("sources") or file.suffix.lower() != ".wav":
                    raise ValueError("Use the bundled WAV sources from build.py.")
                (args.out / "sources").mkdir(exist_ok=True)
                shutil.copyfile(args.project / file, args.out / file)
        (args.out / "source.json").write_text(json.dumps(source, indent=2), encoding="utf-8")
        (args.out / "fit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))
    else:
        data = export(take, actor, parts, samples, probes, args.size)
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "points.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
        print(
            f"{len(samples)} frames. Cropped {len(data['croppedFrames'])}. Prop floor {data['minPropFloor']}"
        )


if __name__ == "__main__":
    main()
