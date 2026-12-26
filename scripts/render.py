"""Render a saved project, including selected frames for review. Each frame is a PNG."""

import argparse
import sys
from pathlib import Path

import bpy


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
    parser.add_argument("--folder", default="frames")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--optix", action="store_true", help="Use an available NVIDIA OptiX Cycles device")
    parser.add_argument(
        "--mute", nargs="+", metavar="LAYER", help="Skip named detail layers for this render, or use all"
    )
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
    s.render.use_persistent_data = True
    s.render.image_settings.file_format = "PNG"
    folder = root / a.folder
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
        s.render.filepath = str(file)
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
