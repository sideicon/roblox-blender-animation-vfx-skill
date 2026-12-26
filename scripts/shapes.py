"""Three-dimensional stroke meshes, emissive surfaces and a procedural horizon."""

from math import cos, pi, sin

import bmesh
import bpy
from mathutils import Vector


def stroke(bm, shape):
    if shape == "fume":
        bmesh.ops.create_icosphere(bm, subdivisions=4, radius=0.5)
        for v in bm.verts:
            x, y, z = v.co
            v.co *= (
                1 + 0.13 * sin(19 * x + 7 * y) * cos(16 * z + 3 * y) + 0.084 * sin(27 * y - 16 * x + 28 * z)
            )
        for face in bm.faces:
            face.smooth = True
        return
    if shape == "crag":
        bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.62, radius2=0.29, depth=1)
        for v in bm.verts:
            x, y, z = v.co
            v.co = (x + 0.12 * z, z + 0.14 * x - 0.12 * y, y)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        return
    if shape in ("shaft", "needle", "dart"):
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            segments=32 if shape == "shaft" else 6,
            radius1=0.5 if shape != "needle" else 0.022,
            radius2=0.5 if shape != "dart" else 0.006,
            depth=1,
        )
        if shape == "shaft":
            for face in bm.faces:
                face.smooth = len(face.verts) == 4
        if shape == "dart":
            for v in bm.verts:
                v.co.z = -v.co.z
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        if shape == "needle":
            for v in bm.verts:
                v.co = (v.co.z, v.co.x, v.co.y)
        return
    if shape == "gem":
        verts = [bm.verts.new((cos(i * pi / 3) * 0.5, sin(i * pi / 3) * 0.5, 0)) for i in range(6)]
        for z in (0.5, -0.5):
            tip = bm.verts.new((0, 0, z))
            for i in range(6):
                bm.faces.new((verts[i - 1], verts[i], tip))
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        return
    if shape not in ("hoop", "arc", "spiral"):
        raise ValueError(f"Unknown primitive {shape}")
    steps = 64 if shape != "spiral" else 100
    band = []
    for j in range(steps + (shape != "hoop")):
        t = j / steps
        a = t * pi * {"hoop": 2, "arc": 1.36, "spiral": 4.25}[shape]
        z = t - 0.5 if shape == "spiral" else 0
        radial = Vector((cos(a), sin(a), 0))
        mid = radial * 0.5 + Vector((0, 0, z))
        tangent = Vector((-sin(a), cos(a), 0.15 if shape == "spiral" else 0))
        normal = radial.cross(tangent).normalized()
        width = 0.0072 if shape == "hoop" else 0.013 * max(0.026, sin(t * pi) ** 0.67)
        band.append(
            [
                bm.verts.new(mid + width * (cos(pi * i / 3) * radial + sin(pi * i / 3) * normal))
                for i in range(6)
            ]
        )
    for j in range(0 if shape == "hoop" else 1, len(band)):
        for i in range(6):
            bm.faces.new((band[j - 1][i - 1], band[j - 1][i], band[j][i], band[j][i - 1])).smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))


def color_ramp(tree, stops, rgb):
    node = tree.nodes.new("ShaderNodeValToRGB")
    ramp = node.color_ramp
    ramp.interpolation = "EASE"
    for i, (x, col) in enumerate(stops):
        point = ramp.elements[i] if i < 2 else ramp.elements.new(x)
        point.position = x
        point.color = (*rgb(col), 1)
    return node


def currents(tree, facing):
    scene = bpy.context.scene
    tex = tree.nodes.new("ShaderNodeTexCoord")
    shift = tree.nodes.new("ShaderNodeVectorMath")
    shift.operation = "ADD"
    field = tree.nodes.new("ShaderNodeTexNoise")
    field.noise_dimensions = "4D"
    field.inputs["Scale"].default_value = 4.9
    field.inputs["Detail"].default_value = 2.4
    field.inputs["Distortion"].default_value = 0.37
    for i in (1, scene.frame_end):
        seconds = (i - 1) * scene.render.fps_base / scene.render.fps
        shift.inputs[1].default_value = (0, 0, seconds * 0.69)
        shift.inputs[1].keyframe_insert("default_value", frame=i)
        field.inputs["W"].default_value = seconds * 1.45
        field.inputs["W"].keyframe_insert("default_value", frame=i)
    gain = tree.nodes.new("ShaderNodeMath")
    gain.operation = "MULTIPLY_ADD"
    gain.inputs[1].default_value = 0.97
    gain.inputs[2].default_value = -0.465
    combine = tree.nodes.new("ShaderNodeMath")
    combine.operation = "ADD"
    for i, node in enumerate([tex, shift, field, gain, combine]):
        node.location = (-940 + i * 255, -232)
    tree.links.new(tex.outputs["Generated"], shift.inputs[0])
    tree.links.new(shift.outputs[0], field.inputs[0])
    tree.links.new(field.outputs["Fac"], gain.inputs[0])
    tree.links.new(gain.outputs[0], combine.inputs[0])
    tree.links.new(facing, combine.inputs[1])
    return combine.outputs[0]


def plasma(m, glow, rgb, style):
    tree = m.node_tree
    tree.nodes.clear()
    fac = tree.nodes.new("ShaderNodeLayerWeight")
    fac.inputs["Blend"].default_value = 0.5
    colors = [
        (0, "DAFFFF"),
        (0.045, "75EAFF"),
        (0.12, "00ACFC"),
        (0.28, "004AEA"),
        (0.68, "071A8F"),
        (1, "08BAFF"),
    ]
    if style == "flow":
        colors = [
            (0, "E2FFFF"),
            (0.055, "84FBFF"),
            (0.11, "00D3FF"),
            (0.17, "008AF7"),
            (0.27, "0031CA"),
            (0.46, "020E7E"),
            (0.68, "0070F6"),
            (0.90, "36FAFF"),
            (1, "0051FF"),
        ]
    if style == "flare":
        colors = [
            (0, "FFF6C9"),
            (0.12, "FFB31E"),
            (0.28, "FA3700"),
            (0.57, "911527"),
            (0.88, "321432"),
            (1, "F2351A"),
        ]
    ramp = color_ramp(tree, colors, rgb)
    emission = tree.nodes.new("ShaderNodeEmission")
    emission.inputs[1].default_value = glow
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    for i, node in enumerate([fac, ramp, emission, output]):
        node.location = (i * 305, 100)
    if style == "flare":
        tex = tree.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = 4.2
        tex.inputs["Detail"].default_value = 3
        mix = tree.nodes.new("ShaderNodeMath")
        mix.operation = "MULTIPLY_ADD"
        mix.inputs[1].default_value = 1.67
        mix.inputs[2].default_value = -0.61
        combine = tree.nodes.new("ShaderNodeMath")
        combine.operation = "ADD"
        tree.links.new(tex.outputs["Fac"], mix.inputs[0])
        tree.links.new(mix.outputs[0], combine.inputs[0])
        tree.links.new(fac.outputs["Facing"], combine.inputs[1])
        tree.links.new(combine.outputs[0], ramp.inputs["Fac"])
    elif style == "flow":
        tree.links.new(currents(tree, fac.outputs["Facing"]), ramp.inputs["Fac"])
    else:
        tree.links.new(fac.outputs["Facing"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs[0], emission.inputs[0])
    tree.links.new(emission.outputs[0], output.inputs[0])


def sea_ripples(ob, strength, frames, fps):
    # Give the sea its own material even if the palette reuses this swatch.
    ob.material_slots[0].link = "OBJECT"
    ob.material_slots[0].material = ob.data.materials[0].copy()
    tree = ob.material_slots[0].material.node_tree
    coords = tree.nodes.new("ShaderNodeTexCoord")
    stretch = tree.nodes.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (0.64, 0.64, 2.18)
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.noise_dimensions = "4D"
    noise.inputs["Scale"].default_value = 1.83
    noise.inputs["Detail"].default_value = 1.7
    for i in (1, frames):
        noise.inputs["W"].default_value = 0.53 * (i - 1) / fps
        noise.inputs["W"].keyframe_insert("default_value", frame=i)
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.145
    for i, node in enumerate([coords, stretch, noise, bump]):
        node.location = (-1410 + i * 292, -112)
    tree.links.new(coords.outputs["Object"], stretch.inputs[0])
    tree.links.new(stretch.outputs[0], noise.inputs["Vector"])
    tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs["Normal"], tree.nodes["Principled BSDF"].inputs["Normal"])


def horizon(world, colors, rgb):
    tree = world.node_tree
    path = tree.nodes.new("ShaderNodeLightPath")
    coords = tree.nodes.new("ShaderNodeTexCoord")
    split = tree.nodes.new("ShaderNodeSeparateXYZ")
    map_z = tree.nodes.new("ShaderNodeMapRange")
    map_z.inputs[1].default_value = -0.07
    map_z.inputs[2].default_value = 0.53
    ramp = color_ramp(tree, list(zip([0, 0.29, 0.61, 1], colors)), rgb)
    sky = tree.nodes.new("ShaderNodeBackground")
    sky.inputs[1].default_value = 1.28
    light = tree.nodes.get("Background")
    mix = tree.nodes.new("ShaderNodeMixShader")
    out = tree.nodes.get("World Output")
    for i, node in enumerate([coords, split, map_z, ramp, sky, mix, out]):
        node.location = (i * 302, 0)
    light.location = (1195, 211)
    path.location = (1165, 662)

    def link(a, b):
        tree.links.new(a, b)

    link(coords.outputs["Generated"], split.inputs[0])
    link(split.outputs["Z"], map_z.inputs[0])
    link(map_z.outputs[0], ramp.inputs["Fac"])
    link(ramp.outputs[0], sky.inputs[0])
    link(path.outputs["Is Camera Ray"], mix.inputs[0])
    link(light.outputs[0], mix.inputs[1])
    link(sky.outputs[0], mix.inputs[2])
    link(mix.outputs[0], out.inputs[0])
