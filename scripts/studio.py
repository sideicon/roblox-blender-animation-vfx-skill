"""Create Studio XML, native pose sequences and a client-side player with no publishing step."""

import itertools
import json
import xml.etree.ElementTree as ET
from pathlib import Path

from mathutils import Vector
from motion import I, cf, r6basis

IDS = itertools.count()
ROOT = "HumanoidRootPart"


def prop(item, typ, key, value):
    el = ET.SubElement(item.find("Properties"), typ, name=key)
    if typ == "CoordinateFrame":
        for tag, x in zip(
            [
                "X",
                "Y",
                "Z",
                "R00",
                "R01",
                "R02",
                "R10",
                "R11",
                "R12",
                "R20",
                "R21",
                "R22",
            ],
            value,
        ):
            ET.SubElement(el, tag).text = str(x)
    elif typ == "Vector3":
        for tag, x in zip("XYZ", value):
            ET.SubElement(el, tag).text = str(x)
    else:
        el.text = str(value)
    return el


def item(parent, kind, name):
    node = ET.SubElement(parent, "Item", {"class": kind, "referent": f"RBX{next(IDS):032X}"})
    ET.SubElement(node, "Properties")
    prop(node, "string", "Name", name)
    return node


def save(root, path):
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=False)


def sequence(parent, take, name, parts, origin, samples):
    seq = item(parent, "KeyframeSequence", name)
    prop(seq, "bool", "Loop", "true" if take.get("loop") else "false")
    prop(seq, "token", "Priority", 2)
    for i, s in enumerate(samples + samples[:1] if take.get("loop") else samples):
        actor = s["actors"][name]
        key = item(seq, "Keyframe", f"F{i:05d}")
        prop(key, "float", "Time", i / take["fps"])
        for m in take.get("marks", []):
            if m["f"] == i:
                marker = item(key, "KeyframeMarker", m["name"])
                prop(marker, "string", "Value", str(i))
        root = item(key, "Pose", ROOT)
        prop(root, "CoordinateFrame", "CFrame", cf(I))
        prop(root, "float", "Weight", 1)
        nodes = {ROOT: root}
        for p in parts:
            part = p["name"]
            delta = actor["pose"][part]
            if p["parent"] == ROOT:
                delta = origin.inverted() @ actor["root"] @ delta
            if take["rig"] == "R6":
                axis = r6basis(part)
                delta = axis.inverted() @ delta @ axis
            obj = item(nodes[p["parent"]], "Pose", part)
            prop(obj, "CoordinateFrame", "CFrame", cf(delta))
            prop(obj, "token", "EasingStyle", 0)
            prop(obj, "float", "Weight", 1)
            nodes[part] = obj
    return seq


def runtime_data(take, parts, origins, samples, tracks):
    from blades import definition

    data = {
        "blades": [definition(d, take) for d in take.get("layers", []) if d["kind"] == "blade"],
        "name": take["name"],
        "rig": take["rig"],
        "fps": take["fps"],
        "parts": parts,
        "stage": take.get("stage", []),
        "actors": [],
        "frames": [],
        "fx": tracks,
        "profile": take.get("optimize", "full"),
        "loop": bool(take.get("loop", False)),
        "marks": take.get("marks", []),
        "accents": take.get("accents", []),
        "audio": [{"name": c["name"], "f": c["f"], "actor": c.get("actor")} for c in take.get("sfx", [])],
    }
    for a in take["actors"]:
        data["actors"].append(
            {
                "id": a["id"],
                "palette": a["palette"],
                "extras": a["extras"],
                "origin": cf(origins[a["id"]]),
            }
        )
    pairs = {}
    for track in tracks:
        if "pair" in track:
            key = track["owner"] + "." + ".".join(track["pairNames"])
            track["centerKey"] = key
            pairs[key] = (track["owner"], track["pair"])
    for frame in samples:
        actors = {}
        for name, actor in frame["actors"].items():
            actors[name] = {
                "root": cf(actor["root"]),
                "pose": {k: cf(m) for k, m in actor["pose"].items()},
            }
        centers = {}
        for key, (owner, pair) in pairs.items():
            body = frame["actors"][owner]["body"]
            point = sum((body[part] @ Vector(offset) for part, offset in pair), Vector()) * 0.5
            centers[key] = [round(value, 6) for value in point]
        data["frames"].append(
            {
                "cam": cf(frame["cam"]),
                "fov": round(frame["fov"], 5),
                "cut": frame["cut"],
                "actors": actors,
                "centers": centers,
            }
        )
    return json.dumps(data, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def package(take, parts, origins, samples, tracks, out):
    studio = out / "Studio"
    studio.mkdir()
    assets = Path(__file__).resolve().parent.parent / "assets"
    model = ET.Element("roblox", version="4")
    folder = item(model, "Folder", "ClipAnimation")
    player = item(folder, "ModuleScript", "Player")
    prop(
        player,
        "ProtectedString",
        "Source",
        (assets / "Player.luau").read_text(encoding="utf-8"),
    )
    demo = item(folder, "LocalScript", "Preview")
    prop(
        demo,
        "ProtectedString",
        "Source",
        (assets / "Preview.client.luau").read_text(encoding="utf-8"),
    )
    prop(item(folder, "BoolValue", "Autoplay"), "bool", "Value", "true")
    audio = item(folder, "Folder", "AudioIds")
    prop(item(audio, "StringValue", "mix"), "string", "Value", take.get("mix_id", ""))
    for cue in take.get("sfx", []):
        prop(
            item(audio, "StringValue", cue["name"]),
            "string",
            "Value",
            cue.get("asset_id", ""),
        )
    chunks = item(folder, "Folder", "Timeline")
    encoded = runtime_data(take, parts, origins, samples, tracks)
    for i in range(0, len(encoded), 48000):
        prop(
            item(chunks, "StringValue", f"{i // 48000:06d}"),
            "string",
            "Value",
            encoded[i : i + 48000],
        )
    seqs = item(folder, "Folder", "Sequences")
    for name, origin in origins.items():
        sequence(seqs, take, name, parts, origin, samples)
    save(model, studio / "ClipAnimation.rbxmx")
    place = ET.Element("roblox", version="4")
    world = item(place, "Workspace", "Workspace")
    spawn = item(world, "SpawnLocation", "PreviewSpawn")
    prop(spawn, "bool", "Anchored", "true")
    prop(spawn, "Vector3", "size", [18, 1, 18])
    prop(spawn, "CoordinateFrame", "CFrame", [0, 2, 0] + cf(I)[3:])
    prop(spawn, "int", "Duration", 0)
    spawn_script = item(
        item(place, "StarterPlayer", "StarterPlayer"),
        "StarterPlayerScripts",
        "StarterPlayerScripts",
    )
    spawn_script.append(folder)
    save(place, studio / "Preview.rbxlx")
    (studio / "Use in Studio.md").write_text(
        (assets / "studio-use.md")
        .read_text(encoding="utf-8")
        .replace("{{RIG}}", take["rig"])
        .replace("{{ACTOR}}", json.dumps(take["actors"][0]["id"])),
        encoding="utf-8",
    )
