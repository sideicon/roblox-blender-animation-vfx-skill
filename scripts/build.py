"""Run in a new Blender background process or a Python environment containing bpy."""

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import detail
from effects import build as effects
from motion import cf, r6name, rot, sample, tr
from scene import setup
from sound import mix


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
            if kind == "R6":
                d["part"] = r6name(d["part"])
                d["p"] = d.get("r6p", d["p"])
    for d in take.get("stage", []) + [d for a in take["actors"] for d in a["extras"]]:
        d["cf"] = cf(tr(d["p"]) @ rot(d.get("r", [0, 0, 0])))


def main():
    if not bpy.app.background:
        raise SystemExit("Use a new background process. This script starts an empty file.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("take", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--rig", choices=["R15", "R6"])
    parser.add_argument("--blocking", action="store_true")
    parser.add_argument(
        "--blender-only",
        action="store_true",
        help="Keep the finished scene and sound, skip Studio packaging",
    )
    parser.add_argument("--no-layers", action="store_true", help="Omit optional Blender detail layers")
    parser.add_argument(
        "--soft-cuts",
        action="store_true",
        help="Remove high-contrast impact grades and camera streaks",
    )
    detail.arguments(parser)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:])
    source = json.loads(args.take.read_text(encoding="utf-8-sig"))
    take = detail.compile_take(source, args)
    kind = args.rig or take.get("rig", "R15")
    if kind not in ("R15", "R6") or take["fps"] <= 0 or take["frames"] < 2:
        raise ValueError("Check rig, fps and frame count.")
    if not all(n > 0 and n % 2 == 0 for n in take["size"]):
        raise ValueError("Use positive even pixel dimensions.")
    take["rig"] = kind
    take["blocking"] = args.blocking
    take["blenderOnly"] = args.blender_only or args.blocking
    if args.no_layers or args.blocking:
        take.pop("layers", None)
    if args.soft_cuts or args.blocking:
        take.pop("speedlines", None)
        take.pop("accents", None)
    out = args.out.resolve()
    out.mkdir(exist_ok=True, parents=True)
    if any(out.iterdir()):
        raise SystemExit("Choose a new or empty project directory.")
    parts, origins, samples = sample(take, kind)
    if "fitFrame" in take:
        from framing import fit_shots

        fit_shots(take, parts, samples)
        parts, origins, samples = sample(take, kind)
    if args.blocking:
        take["fx"], take["sfx"] = [], []
    if any("followSpeed" in c for c in take.get("sfx", [])):
        from combat_fx import sync

        sync(take, samples)
    cues = mix(take, args.take.resolve().parent, out)
    for cue in cues:
        if "file" in cue:
            cue["file"] = "sources/" + cue["name"] + ".wav"
    for cue in source.get("sfx", []):
        if "file" in cue:
            # Keep a rebuildable copy of dry takes, even when sound was muted.
            if not re.fullmatch("[a-zA-Z][a-zA-Z0-9_-]*", cue["name"]):
                raise ValueError("Invalid cue name")
            path = "sources/" + cue["name"] + ".wav"
            (out / "sources").mkdir(exist_ok=True)
            if (out / path).exists():
                raise ValueError("Use unique source cue names.")
            shutil.copyfile(args.take.resolve().parent / cue["file"], out / path)
            cue["file"] = path
    (out / "source.json").write_text(json.dumps(source, indent=2), encoding="utf-8")
    (out / "take.json").write_text(json.dumps(take, indent=2), encoding="utf-8")
    tracks = effects(take, kind, samples)
    from replay import analyze

    analyze(out, take, parts, samples, tracks)
    report = {
        "detail": take.get("detail", {}),
        "profile": take.get("optimize", "full"),
        "rig": kind,
        "frames": len(samples),
        "sounds": len(cues),
        "meshLayers": len(take.get("layers", [])),
        "sharedTracks": len(tracks),
        "nativeTrailWindows": sum(d["kind"] == "blade" for d in take.get("layers", [])),
        "playback": {},
    }
    for cap, name in enumerate(["mobile", "balanced", "full"], 1):
        if take["optimize"] == "mobile" and cap > 1 or take["optimize"] == "balanced" and cap > 2:
            continue
        report["playback"][name] = detail.stats(tracks, len(samples), cap)
    (out / "budget.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    decor(take, kind)
    setup(take, parts, samples, tracks, cues, out)
    if not take["blenderOnly"]:
        from studio import package

        package(take, parts, origins, samples, tracks, out)
    print(f"Saved {len(samples)} frames of {kind}, {len(tracks)} FX tracks and {len(cues)} cues in {out}")


if __name__ == "__main__":
    main()
