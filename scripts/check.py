"""Verify that a freshly generated project agrees across the saved scene and Studio files."""

import argparse
import json
import sys
import wave
from pathlib import Path
from xml.etree import ElementTree as ET

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from motion import TO_BLENDER, cf, matrix, sample


def require(condition, message):
    if not condition:
        raise ValueError(message)


def named(node, kind):
    return {
        child.findtext("Properties/string[@name='Name']"): child
        for child in node.findall(f"./Item[@class='{kind}']")
    }


def studio_check(root, take, samples, parts):
    model = ET.parse(root / "Studio" / "ClipAnimation.rbxmx").getroot()
    place = ET.parse(root / "Studio" / "Preview.rbxlx").getroot()
    folder = named(model, "Folder")["ClipAnimation"]
    sp = named(place, "StarterPlayer")["StarterPlayer"]
    packaged = named(named(sp, "StarterPlayerScripts")["StarterPlayerScripts"], "Folder")["ClipAnimation"]
    require(ET.tostring(folder) == ET.tostring(packaged), "Model and preview disagree")
    folders = named(folder, "Folder")
    chunks = named(folders["Timeline"], "StringValue")
    data = json.loads(
        "".join(chunks[k].findtext("Properties/string[@name='Value']") for k in sorted(chunks))
    )
    if data.get("packedFx") == 1:
        from studio import unpack_tracks

        data["fx"] = unpack_tracks(data["fx"])
    if any(d.get("filmOnly") for d in take.get("stage", [])):
        expected = [d for d in take["stage"] if not d.get("filmOnly")]
        actual = [{k: v for k, v in d.items() if k != "cf"} for d in data["stage"]]
        require(
            actual == [{k: v for k, v in d.items() if k != "cf"} for d in expected],
            "Studio stage differs from the designated subset",
        )
    if take.get("compactStudio"):
        from effects import build

        bank = build(take, take["rig"], samples)
        for track in bank:
            if "pair" in track:
                track["centerKey"] = track["owner"] + "." + ".".join(track["pairNames"])
        require(data["fx"] == json.loads(json.dumps(bank)), "Decoded Studio FX differ from sampled tracks")
    require(
        data["rig"] == take["rig"] and data["fps"] == take["fps"],
        "Studio rig or frame rate differs",
    )
    from motion import decor

    authored = [dict(a) for a in take["actors"]]
    decor({"actors": authored}, take["rig"])
    for a, export in zip(authored, data["actors"], strict=True):
        require(a["id"] == export["id"], "Studio actor order mismatch")
        require(a["extras"] == export["extras"], f"Studio props or move equipment differ for {a['id']}")
    require(len(data["frames"]) == len(samples), "Studio sample count differs")
    for i, (frame, expected) in enumerate(zip(data["frames"], samples)):
        require(frame["cam"] == cf(expected["cam"]), f"Studio camera disagrees on frame {i}")
        for name, actor in expected["actors"].items():
            obj = frame["actors"][name]
            require(
                obj["root"] == cf(actor["root"])
                and obj["pose"] == {k: cf(v) for k, v in actor["pose"].items()},
                f"Studio actor {name} disagrees on frame {i}",
            )
    from blades import definition

    blades = [definition(d, take) for d in take.get("layers", []) if d["kind"] == "blade"]
    require(data.get("blades", []) == blades, "Studio blade endpoints or timing differ")
    for track in data["fx"]:
        require(
            0 <= track["start"] and track["start"] + len(track["keys"]) <= len(samples),
            "FX beyond take",
        )
    sequences = named(folders["Sequences"], "KeyframeSequence")
    require(set(sequences) == set(samples[0]["actors"]), "Native actor mismatch")
    for name, seq in sequences.items():
        keys = named(seq, "Keyframe")
        count = len(samples) + int(take.get("loop", False))
        require(len(keys) == count, f"Native frame count mismatch for {name}")
        require(
            seq.findtext("Properties/bool[@name='Loop']") == ("true" if take.get("loop") else "false"),
            "Loop flag mismatch",
        )
        for i in range(count):
            k = keys[f"F{i:05d}"]
            time = float(k.findtext("Properties/float[@name='Time']"))
            require(abs(time - i / take["fps"]) < 1e-6, "Native timestamp error")
            nodes = named(k, "Pose")
            for part in parts:
                child = part["name"]
                nodes[child] = named(nodes[part["parent"]], "Pose")[child]
            for mark in take.get("marks", []):
                if mark["f"] == i:
                    require(
                        mark["name"] in named(k, "KeyframeMarker"),
                        "Missing native marker",
                    )
    return data


def main():
    if not bpy.app.background:
        raise SystemExit("Run from a new background process.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:])
    root = args.project.resolve()
    take = json.loads((root / "take.json").read_text(encoding="utf-8"))
    parts, _, samples = sample(take, take["rig"])
    if take.get("exchanges"):
        direction = json.loads((root / "direction.json").read_text(encoding="utf-8"))
        require(direction == samples[0]["direction"], "Stale exchange cues or camera plan")
    if any("polish" in a for a in take["actors"]):
        from polish import audit

        previous = json.loads((root / "motion-report.json").read_text(encoding="utf-8"))
        require(previous == audit(take, parts, samples), "Stale motion report")
    if take.get("blocking") or take.get("blenderOnly"):
        from effects import build

        data = {"fx": build(take, take["rig"], samples)}
    else:
        data = studio_check(root, take, samples, parts)
    if (
        take.get("strikes")
        or take.get("volleys")
        or any("expression" in a or a.get("streamers") for a in take["actors"])
        or any("resonance" in e for e in take.get("fx", []))
    ):
        from performance import report as performance_report

        stats = json.loads((root / "performance.json").read_text(encoding="utf8"))
        require(stats == performance_report(take, samples, data["fx"]), "Stale performance report")
    bpy.ops.wm.open_mainfile(filepath=str(root / "animation.blend"), use_scripts=False)
    scene = bpy.context.scene
    # Blender omits disabled viewport proxies from evaluation. Enable only in this
    # temporary check session, leaving their render and saved visibility unchanged.
    for track in data["fx"]:
        if track.get("studioProxy"):
            proxy = bpy.data.objects[track["name"]]
            require(proxy.hide_render, "Duplicate Studio proxy in film")
            proxy.hide_viewport = False
    require(
        scene.frame_end == len(samples) and scene.frame_start == 1,
        "Blender frame range mismatch",
    )
    require(
        abs(scene.render.fps / scene.render.fps_base - take["fps"]) < 1e-4,
        "Blender frame rate mismatch",
    )
    from layers import inspect_layers

    validate_layers = inspect_layers(take, samples)
    if (root / "replay.json").is_file() or "expectedContacts" in take:
        from contact import report
        from replay import collect

        measured = report(take, parts, samples)
        require(
            not measured.get("unexpected") and not measured.get("missing"),
            "Contact window drift",
        )
        expected = collect(take, parts, samples, data["fx"], measured)
        previous = json.loads((root / "contacts.json").read_text(encoding="utf-8"))
        # The first replay format predates the near-lens warning.
        if "nearCamera" not in previous:
            measured.pop("nearCamera", None)
        require(previous == measured, "Stale contact report")
        saved_replay = json.loads((root / "replay.json").read_text(encoding="utf-8"))
        if "sightlines" not in saved_replay:
            expected.pop("sightlines", None)
        require(
            saved_replay == json.loads(json.dumps(expected)),
            "Stale replay data",
        )
    if (root / "orbit.json").is_file():
        from orbit import pack

        expected_orbit = pack(take, parts, samples, data["fx"])
        require(
            json.loads((root / "orbit.json").read_text(encoding="utf8")) == expected_orbit,
            "Stale orbit geometry or camera anchors",
        )
    worst = 0.0
    for i, frame in enumerate(samples):
        scene.frame_set(i + 1)
        validate_layers(i)

        def compare(ob, m, index=i):
            nonlocal worst
            diff = ob.matrix_world - TO_BLENDER @ m
            worst = max(worst, max(abs(n) for row in diff for n in row))
            require(worst < 0.00025, f"Frame {index} diverged at {ob.name} by {worst:.5f}")

        compare(scene.camera, frame["cam"])
        for name, a in frame["actors"].items():
            for part in parts:
                compare(bpy.data.objects[name + "." + part["name"]], a["body"][part["name"]])
        for track in data["fx"]:
            ob = bpy.data.objects[track["name"]]
            k = i - track["start"]
            live = 0 <= k < len(track["keys"])
            require(
                live == (max(ob.scale) > 0.0001),
                f"Visibility mismatch at {i}: {ob.name}",
            )
            if live:
                mat = matrix(track["keys"][k][0])
                if "follow" in track:
                    mat = frame["actors"][track["owner"]]["body"][track["follow"]] @ mat
                require(
                    ((TO_BLENDER @ mat).translation - ob.matrix_world.translation).length < 0.00025,
                    f"FX emitter drift at {i}: {ob.name}",
                )
    if take.get("sfx"):
        strips = scene.sequence_editor.strips
        with wave.open(str(root / "audio" / "mix.wav"), "rb") as audio:
            require(
                audio.getframerate() == 48000 and audio.getnchannels() == 2,
                "Unexpected audio format",
            )
            require(
                audio.getnframes() == round(len(samples) * 48000 / take["fps"]),
                "Mix length mismatch",
            )
        for cue in take["sfx"]:
            strip = strips[cue["name"]]
            require(
                strip.frame_start == cue["f"] + 1
                and Path(bpy.path.abspath(strip.sound.filepath)).is_file(),
                f"Missing or mistimed cue {cue['name']}",
            )
    print(
        f"Verified {len(samples)} frames, {len(parts)} parts per actor, {len(take.get('sfx', []))} sounds. Max transform error {worst:.7g}."
    )
    print(f"Verified {len(data['fx'])} FX tracks and {len(take.get('layers', []))} Blender detail layers.")
    if take.get("blocking"):
        print("Silent blocking only.")
    elif take.get("blenderOnly"):
        print("Blender only.")
    else:
        print("Verified both Studio XML files. Play in Studio separately.")


if __name__ == "__main__":
    main()
