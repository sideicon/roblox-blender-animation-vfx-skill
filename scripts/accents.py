"""Optional camera-relative speed lines and keyed impact grades."""

import random
from math import cos, pi, radians, sin, tan

from mathutils import Vector
from motion import TO_BLENDER, rot, tr
from shapes import color_ramp


def action_lines(take, samples, group, solid, key_transform):
    rng = random.Random(take.get("seed", 429))
    aspect = take["size"][0] / take["size"][1]
    for shot, (start, end) in enumerate(take.get("speedlines", [])):
        count = take.get("lineCount", 43)
        for j in range(count):
            angle = 2 * pi * (j + 0.4 * rng.random()) / count
            length = rng.uniform(0.16, 0.97)
            width = rng.uniform(0.0029, 0.019)
            phase = rng.random()
            direction = Vector((cos(angle), sin(angle), 0))
            distance = min(aspect / max(0.001, abs(direction.x)), 1 / max(0.001, abs(direction.y)))
            ob = solid(
                f"Streak.{shot}.{j}",
                group,
                "9AF9FF" if j % 3 else "F4F8FF",
                shape="needle",
                glow=2.3,
            )
            for f in [start, end + 2]:
                ob.scale = (0, 0, 0)
                ob.keyframe_insert("scale", frame=f)
            prev = None
            for f in range(start, end + 1):
                cam = samples[f]
                near = 0.65
                z = near * tan(radians(cam["fov"] * 0.5))
                cycle = (phase + (f - start) * 0.163) % 1
                l = length * min(1, cycle * 5) * min(1, (1 - cycle) * 5)
                p = direction * (distance * (0.83 + cycle * 0.38) * z)
                p.z = -near
                m = TO_BLENDER @ cam["cam"] @ tr(p) @ rot((0, 0, angle * 180 / pi))
                prev = key_transform(ob, m, f + 1, prev, [l * z, width * z, 0.001])


def impact_ink(tree, source, frames, rgb):
    if not frames:
        return source
    ramp = color_ramp(
        tree,
        [
            (0, "06092A"),
            (0.10, "0C1238"),
            (0.17, "006BD6"),
            (0.24, "59F6FF"),
            (0.62, "FCFFFF"),
        ],
        rgb,
    )
    mix = tree.nodes.new("CompositorNodeMixRGB")
    mix.blend_type = "MIX"
    mix.location = (60, -280)
    ramp.location = (-230, -330)
    tree.links.new(source, ramp.inputs[0])
    tree.links.new(source, mix.inputs[1])
    tree.links.new(ramp.outputs[0], mix.inputs[2])
    for f in frames:
        for frame, value in [(f, 0), (f + 1, 0.94), (f + 2, 0.17), (f + 3, 0)]:
            mix.inputs[0].default_value = value
            mix.inputs[0].keyframe_insert("default_value", frame=frame)
    return mix.outputs[0]
