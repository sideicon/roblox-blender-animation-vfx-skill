"""Render a saved project, including selected frames for review. Each frame is a PNG."""

import argparse
import sys
from pathlib import Path

import bpy


def matte(scene, actor, parts, role, xray):
    """Override lighting in memory only. Black occluders retain real joint overlap."""
    arm = bpy.data.objects.get(actor)
    if arm is None or arm.type != "ARMATURE":
        raise ValueError("Choose an actor ID from take.json")
    scene.use_nodes = False
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Raw"
    scene.world = bpy.data.worlds.new("Silhouette background")
    scene.world.color = (0, 0, 0)
    scene.render.dither_intensity = 0
    scene.cycles.max_bounces = 0
    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = False
    m = bpy.data.materials.new("Mask")
    m.use_nodes = True
    tree = m.node_tree
    tree.nodes.clear()
    rgb = tree.nodes.new("ShaderNodeObjectInfo")
    emit = tree.nodes.new("ShaderNodeEmission")
    surface = tree.nodes.new("ShaderNodeOutputMaterial")
    tree.links.new(rgb.outputs["Color"], emit.inputs["Color"])
    tree.links.new(emit.outputs[0], surface.inputs["Surface"])
    scene.view_layers[0].material_override = m
    requested = set(parts or [])
    matched = set()
    for ob in scene.objects:
        if ob == scene.camera or ob.type == "ARMATURE":
            continue
        if ob.type != "MESH" or ob.parent != arm or not (ob.get("body_part") or ob.get("prop_name")):
            ob.hide_render = True
            continue
        name = ob.get("body_part") or ob.get("prop_name")
        selected = (not requested or name in requested) and (not role or ob.get("role", "body") == role)
        ob.hide_render = xray and not selected
        ob.color = (1, 1, 1, 1) if selected else (0, 0, 0, 1)
        if selected:
            matched.add(name)
    if not matched or requested - matched:
        raise ValueError(f"Check actor, role and part names. Unmatched parts {requested - matched}")


def main():
    if not bpy.app.background:
        raise SystemExit("Use a separate background process.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--width", type=int)
    parser.add_argument("--samples", type=int, default=12)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--frames", type=int, nargs="+", help="Zero-based take indices, all if omitted")
    selection.add_argument(
        "--beats",
        action="store_true",
        help="Render each shot start and named marker with its adjacent frames",
    )
    parser.add_argument("--folder")
    parser.add_argument(
        "--matte",
        metavar="ACTOR",
        help="Render actor silhouette, without FX, sets or lights",
    )
    parser.add_argument("--parts", nargs="+", help="Only these joints or named extras")
    parser.add_argument("--role", help="Only this role, e.g. weapon")
    parser.add_argument("--xray", action="store_true", help="Ignore other parts occluding the selection")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument(
        "--optix",
        action="store_true",
        help="Use an available NVIDIA OptiX Cycles device",
    )
    parser.add_argument(
        "--mute",
        nargs="+",
        metavar="LAYER",
        help="Skip named detail layers for this render, or use all",
    )
    parser.add_argument("--cull", action="store_true", help="Skip fully collapsed FX meshes in Cycles.")
    a = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:])
    root = a.project.resolve()
    bpy.ops.wm.open_mainfile(filepath=str(root / "animation.blend"), use_scripts=False)
    s = bpy.context.scene
    s.render.use_sequencer = False
    if a.mute:
        layers = {c["layer_id"]: c for c in bpy.data.collections if "layer_id" in c}
        for name in a.mute:
            if name == "all":
                for c in layers.values():
                    c.hide_render = True
            elif name in layers:
                layers[name].hide_render = True
            else:
                raise ValueError(f"Unknown layer {name!r}. Available: {', '.join(layers)}")
    if a.width:
        s.render.resolution_y = 2 * round(s.render.resolution_y * a.width / s.render.resolution_x / 2)
        s.render.resolution_x = a.width
    s.cycles.samples = a.samples
    s.cycles.use_denoising = True
    if a.optix:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        devices = prefs.get_devices_for_type("OPTIX")
        if not any(d.type == "OPTIX" for d in devices):
            raise SystemExit("No OptiX device. Omit --optix for CPU rendering.")
        for d in devices:
            d.use = d.type == "OPTIX"
        s.cycles.device = "GPU"
        s.cycles.denoiser = "OPTIX"
    if a.matte:
        matte(s, a.matte, a.parts, a.role, a.xray)
    elif a.parts or a.role or a.xray:
        parser.error("Use --matte ACTOR when selecting parts or roles")
    s.render.use_persistent_data = True
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.compression = 15
    volatile = set()
    if a.cull and not a.matte:
        for group in bpy.data.collections:
            if group.name.startswith("FX ") or "layer_id" in group or group.name == "Camera streaks":
                volatile.update(ob for ob in group.objects if ob.type == "MESH" and not ob.hide_render)
    folder = root / (a.folder or ("matte" if a.matte else "frames"))
    folder.mkdir(parents=True, exist_ok=True)
    frames = a.frames or range(s.frame_end)
    if a.beats:
        marks = {0, s.frame_end - 1}
        for marker in s.timeline_markers:
            marks.update(i for i in range(marker.frame - 2, marker.frame + 1) if 0 <= i < s.frame_end)
        frames = sorted(marks)
    for i in frames:
        if not 0 <= i < s.frame_end:
            raise ValueError("Frame outside the project")
        file = folder / f"{i + 1:05d}.png"
        if file.exists():
            if a.resume:
                continue
            raise FileExistsError(
                f"Use a fresh folder for new settings, or --resume for the same render: {file}"
            )
        s.frame_set(i + 1)
        for ob in volatile:
            inactive = max(ob.scale) <= 0.0001
            if ob.hide_render != inactive:
                ob.hide_render = inactive
        s.render.filepath = str(file)
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
