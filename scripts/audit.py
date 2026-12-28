"""Exercise the Combat study presets across props, tiers and rigs without rendering.

Run using the project Python with bpy. The CSV is a geometry and timing check.
"""

import argparse
import csv
from pathlib import Path
from types import SimpleNamespace

import bpy
import detail
from armory import GEAR
from combat import BARE, EVADES, PATHS, SHIELD_MOVES, create
from combat_fx import sync
from effects import build
from framing import bounds, extent, eye_test, fit_shots
from mathutils import Vector
from motion import blend, sample


def studies():
    for item in GEAR:
        actions = (
            BARE
            if item == "none"
            else ("heave",)
            if item == "case"
            else tuple(m for m in PATHS if m not in BARE and m != "heave")
        )
        for action in actions + EVADES:
            yield action, item, None
    for shape in ("buckler", "kite"):
        for weapon in ("knife", "saber", "axe"):
            for action in SHIELD_MOVES + ("slash",):
                yield action, weapon, shape


def check(action, item, rig, tier, shield=None):
    args = SimpleNamespace(
        tier=tier,
        animation_tier=None,
        vfx_tier=None,
        sfx_tier=None,
        optimize=None,
        secondary=None,
    )
    t = detail.compile_take(create([action], item, rig, shield=shield), args)
    parts, _, samples = sample(t, rig)
    fit_shots(t, parts, samples)
    parts, _, samples = sample(t, rig)
    boxes = bounds(t, parts)
    actor = t["actors"][0]
    b = t["beats"][0]
    eye = eye_test(actor, rig)
    blocked = [len(eye(s)) for s in samples]
    foot = grip = 0.0
    floor = []
    screen = []
    for i, frame in enumerate(samples):
        edge, low = extent(frame, boxes, t["size"][0] / t["size"][1])
        screen.append(edge)
        if low is not None:
            floor.append(low)
        if rig != "R15":
            continue
        if "support" in actor["probes"]:
            body = frame["actors"][actor["id"]]["body"]

            def point(k, body=body):
                probe = actor["probes"][k]
                return body[probe["part"]] @ Vector(probe["offset"])

            delta = point("support") - point("grip")
            handle = point("base") - point("grip")
            progress = handle.normalized().dot(delta)
            grip = max(
                grip,
                delta.cross(handle.normalized()).length,
                0.52 - progress,
                progress - handle.length,
            )
        a, c, u = blend(actor["keys"], i)
        for side, default in actor["feet"].items():
            start = a.get("feet", {}).get(side, default)
            end = c.get("feet", {}).get(side, default)
            ankle = frame["actors"][actor["id"]]["body"][side + "Foot"] @ Vector((0, 0.175, 0.12))
            foot = max(foot, (ankle - Vector(start).lerp(Vector(end), u)).length)
    tracks = build(t, rig, samples)
    sync(t, samples)
    if any(not 0 <= cue["f"] < len(samples) for cue in t["sfx"]):
        raise ValueError("Sound cue outside the take.")
    if any(d["start"] + len(d["keys"]) > len(samples) for d in tracks):
        raise ValueError("FX outside the take.")
    if b["holdEnd"] > b["contact"]:
        bodies = [s["actors"][actor["id"]]["body"] for s in samples[b["contact"] : b["holdEnd"] + 1]]
        if any(any(body[k] != bodies[0][k] for k in body) for body in bodies):
            raise ValueError(f"{item} {action} {rig} tier {tier} changed through its contact hold.")
    return {
        "rig": rig,
        "gear": item,
        "action": action,
        "shield": shield,
        "maxSupportError": grip if "support" in actor["probes"] and rig == "R15" else None,
        "tier": tier,
        "frames": len(samples),
        "contact": b["contact"],
        "ready": b["ready"],
        "effort": b["effort"],
        "minPropFloor": min(floor, default=None),
        "lowFrame": floor.index(min(floor)) if floor else None,
        "maxFrameFraction": max(screen),
        "bothEyesBehindProp": sum(n >= 2 for n in blocked),
        "oneEyeBehindProp": sum(n == 1 for n in blocked),
        "maxAnkleError": foot if rig == "R15" else None,
        "sharedTracks": len(tracks),
        "cues": len(t["sfx"]),
        "check": "review"
        if min(floor, default=0) < 0 or max(screen) > 1 or foot > 0.001 or grip > 0.00025
        else "ok",
    }


def main():
    if not bpy.app.background:
        raise SystemExit("Use background Python with bpy.")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("--tiers", nargs="+", type=int, choices=range(1, 5), default=[1, 4])
    p.add_argument("--rig", choices=["R15", "R6"])
    p.add_argument("--weapon", choices=GEAR)
    args = p.parse_args()
    rows = []
    for rig in [args.rig] if args.rig else ["R15", "R6"]:
        for action, item, shield in studies():
            if args.weapon and item != args.weapon:
                continue
            results = [check(action, item, rig, i, shield) for i in args.tiers]
            if len({(r["contact"], r["ready"], r["frames"]) for r in results}) != 1:
                raise ValueError("Tier change moved an authored beat.")
            rows.extend(results)
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    with args.csv.open("x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    failures = sum(row["check"] != "ok" for row in rows)
    print(f"{len(rows)} studies, {sum(r['frames'] for r in rows)} frames, {failures} for review.")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
