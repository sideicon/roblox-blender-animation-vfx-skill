"""Build an editable FK armature, stage, camera and FX in a fresh background scene."""

from math import radians, tan

import bmesh
import bpy
from mathutils import Vector
from motion import RIG_DIR, aim, matrix, r6name, reference, tr
from motion import TO_BLENDER as B
from shapes import horizon, plasma, stroke


def rgb(value):
    value = value.lstrip("#")
    return tuple((int(value[i : i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))


def collection(name, parent=None):
    result = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(result)
    return result


def obj(name, data, group):
    ob = bpy.data.objects.new(name, data)
    group.objects.link(ob)
    return ob


def material(c, glow, surface=None):
    name = f"{c} light {glow}" if glow else c
    if surface:
        name += " " + surface
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*rgb(c), 1)
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = m.diffuse_color
    bsdf.inputs["Roughness"].default_value = 0.59
    if glow:
        bsdf.inputs["Emission Color"].default_value = m.diffuse_color
        bsdf.inputs["Emission Strength"].default_value = glow
        if surface in ("plasma", "flare", "flow"):
            plasma(m, glow, rgb, surface)
        if surface == "echo":
            # Transparent center with bright grazing faces. Keep the live character readable even in a retreat.
            tree = m.node_tree
            edge = tree.nodes.new("ShaderNodeLayerWeight")
            color = tree.nodes.new("ShaderNodeEmission")
            color.inputs["Color"].default_value = m.diffuse_color
            color.inputs["Strength"].default_value = glow
            alpha = tree.nodes.new("ShaderNodeMath")
            alpha.operation = "MULTIPLY_ADD"
            alpha.inputs[1].default_value = 0.46
            alpha.inputs[2].default_value = 0.042
            mix = tree.nodes.new("ShaderNodeMixShader")
            clear = tree.nodes.new("ShaderNodeBsdfTransparent")
            tree.links.new(edge.outputs["Facing"], alpha.inputs[0])
            tree.links.new(alpha.outputs[0], mix.inputs[0])
            tree.links.new(clear.outputs[0], mix.inputs[1])
            tree.links.new(color.outputs[0], mix.inputs[2])
            tree.links.new(mix.outputs[0], tree.nodes.get("Material Output").inputs["Surface"])
    return m


def solid(name, group, color, size=(1, 1, 1), shape="box", glow=0, bevel=0, surface=None):
    mat = material(color, glow, surface)
    key = str((shape, tuple(size), bevel, mat.name))
    if key not in solid.cache:
        mesh = bpy.data.meshes.new(name)
        bm = bmesh.new()
        if shape == "ball":
            bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.5)
            for face in bm.faces:
                face.smooth = True
        elif shape == "box":
            bmesh.ops.create_cube(bm, size=1)
        else:
            stroke(bm, shape)
        bmesh.ops.scale(bm, vec=Vector(size), verts=list(bm.verts))
        if bevel > 0 and shape == "box":
            bmesh.ops.bevel(
                bm,
                geom=list(bm.edges),
                offset=min(bevel, min(size) * 0.23),
                segments=3,
                profile=0.5,
                affect="EDGES",
            )
        bm.to_mesh(mesh)
        bm.free()
        mesh.materials.append(mat)
        solid.cache[key] = mesh
    ob = obj(name, solid.cache[key], group)
    if glow:
        ob.visible_shadow = False
        ob.visible_diffuse = False
        ob.visible_glossy = False
    return ob


def bind(ob, arm, part, rest):
    ob.parent = arm
    ob.parent_type = "BONE"
    ob.parent_bone = part
    # Blender bone parenting starts at the tail, while the take uses part centers.
    b = arm.data.bones[part]
    ob.matrix_parent_inverse = (b.matrix_local @ tr((0, b.length, 0))).inverted() @ rest


def make_template(actor, parts):
    name = actor["id"]
    group = collection(name)
    arm = obj(name, bpy.data.armatures.new(name + " FK"), group)
    arm.matrix_world = B
    arm.data.display_type = "STICK"
    arm.show_in_front = True
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bones = arm.data.edit_bones
    root = bones.new("HumanoidRootPart")
    root.head, root.tail = (0, 0, 0), (0, 0.36, 0)
    for p in parts:
        b = bones.new(p["name"])
        b.head = Vector(p["joint"])
        v = Vector(p["center"]) - b.head
        if v.length < 0.001:
            v = Vector((0, 0.6, 0))
        b.tail = b.head + v.normalized() * max(0.29, v.length * 1.7)
        b.parent = bones[p["parent"]]
    bpy.ops.object.mode_set(mode="OBJECT")
    arm.select_set(False)
    centers = {p["name"]: tr(p["center"]) for p in parts}
    for p in parts:
        ob = solid(
            name + "." + p["name"],
            group,
            actor["palette"][p["color"]],
            p["size"],
            bevel=0.055 if p["name"] != "Head" else 0.165,
        )
        bind(ob, arm, p["name"], centers[p["name"]])
        ob["body_part"] = p["name"]
    ref = reference("R6" if len(parts) == 6 else "R15")
    for label, (part, offset) in ref["sockets"].items():
        locator = obj("Socket." + label, None, group)
        locator["socket"] = label
        locator.empty_display_type = "SPHERE"
        locator.empty_display_size = 0.055
        locator.show_in_front = True
        bind(locator, arm, part, centers[part] @ tr(offset))
    arm["reference"] = ref["rig"]
    return arm


def rig(actor, parts, samples):
    name = actor["id"]
    kind = "R6" if len(parts) == 6 else "R15"
    group = collection(name)
    centers = {p["name"]: tr(p["center"]) for p in parts}
    template = RIG_DIR / (kind + ".blend")
    with bpy.data.libraries.load(str(template), link=False) as (src, dst):
        dst.objects = src.objects
    imported = [ob for ob in dst.objects if ob is not None]
    arm = next(ob for ob in imported if ob.type == "ARMATURE")
    arm.name = name
    arm.data.name = name + " FK"
    arm.matrix_world = B
    arm.show_in_front = True
    slots = {p["name"]: p["color"] for p in parts}
    for ob in imported:
        group.objects.link(ob)
        if ob.get("body_part"):
            part = ob["body_part"]
            ob.name = name + "." + part
            ob.data.materials.clear()
            ob.data.materials.append(material(actor["palette"][slots[part]], 0))
        if ob.get("socket"):
            ob.name = name + ".Socket." + ob["socket"]
    for d in actor.get("extras", []):
        ob = solid(
            d["name"],
            group,
            d["color"],
            d["size"],
            d.get("shape", "box"),
            d.get("glow", 0),
            d.get("bevel", 0.025),
        )
        ob["prop_name"] = d["name"]
        ob["role"] = d.get("role", "outfit")
        bind(ob, arm, d["part"], centers[d["part"]] @ matrix(d["cf"]))
    for bone in arm.pose.bones:
        rest = bone.bone.matrix_local.to_3x3()
        prev = None
        for i, s in enumerate(samples, 1):
            pose = s["actors"][name]
            if bone.name == "HumanoidRootPart":
                transform = pose["root"]
                bone.location = transform.translation
                bone.keyframe_insert("location", frame=i, group=bone.name)
            else:
                transform = pose["pose"][bone.name]
            q = (rest.inverted() @ transform.to_3x3() @ rest).to_quaternion()
            if prev is not None:
                q.make_compatible(prev)
            bone.rotation_mode = "QUATERNION"
            bone.rotation_quaternion = q
            bone.keyframe_insert("rotation_quaternion", frame=i, group=bone.name)
            prev = q
    return arm


def key_transform(ob, m, frame, last=None, size=None):
    q = m.to_quaternion()
    if last is not None:
        q.make_compatible(last)
    ob.location = m.translation
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = q
    ob.keyframe_insert("location", frame=frame)
    ob.keyframe_insert("rotation_quaternion", frame=frame)
    if size is not None:
        ob.scale = size
        ob.keyframe_insert("scale", frame=frame)
    return q


def effects(tracks, parts, arms, samples, flow=False):
    groups = {}
    sockets = {}
    centers = {p["name"]: tr(p["center"]) for p in parts}
    for t in tracks:
        label = "FX " + t["name"].rsplit(".", 1)[0]
        if label not in groups:
            groups[label] = collection(label)
        surface = t.get("surface")
        if flow and surface == "plasma":
            surface = "flow"
        ob = solid(
            t["name"],
            groups[label],
            t["color"],
            shape=t["shape"],
            glow=t["glow"],
            surface=surface,
        )
        if t.get("studioProxy"):
            ob.hide_render = True
            ob.hide_viewport = True
        if t.get("follow"):
            bind(ob, arms[t["owner"]], t["follow"], centers[t["follow"]])
        if t.get("pair"):
            pair_id = (t["owner"], str(t["pair"]))
            if pair_id not in sockets:
                tag = obj(t["owner"] + " · Beam midpoint", None, groups[label])
                tag.empty_display_size = 0.14
                for n, socket in enumerate(t["pairNames"]):
                    constraint = tag.constraints.new("COPY_LOCATION")
                    constraint.target = bpy.data.objects[t["owner"] + ".Socket." + socket]
                    constraint.influence = 1 / (n + 1)
                sockets[pair_id] = tag
            ob.parent = sockets[pair_id]
        for frame in [t["start"], t["start"] + len(t["keys"]) + 1]:
            ob.scale = (0, 0, 0)
            ob.keyframe_insert("scale", frame=frame)
        prev = None
        for frame, (m, size) in enumerate(t["keys"], t["start"] + 1):
            local = matrix(m)
            if t.get("pair"):
                body = samples[frame - 1]["actors"][t["owner"]]["body"]
                center = sum((body[part] @ Vector(off) for part, off in t["pair"]), Vector()) * 0.5
                local.translation = local.translation - center
            prev = key_transform(ob, local if t.get("follow") else B @ local, frame, prev, size)
        if t.get("spill"):
            bulb = bpy.data.lights.new(t["name"] + " spill", "POINT")
            bulb.color = rgb("36CFFF" if t["color"] == "06C7FD" else t["color"])
            bulb.shadow_soft_size = 1.1
            lamp = obj(bulb.name, bulb, groups[label])
            lamp.parent = ob
            for k in (t["start"], t["start"] + len(t["keys"]) + 1):
                bulb.energy = 0
                bulb.keyframe_insert("energy", frame=k)
            for frame, (_, size) in enumerate(t["keys"], t["start"] + 1):
                bulb.energy = t["spill"] * min(25, size[0] ** 2 * 2.0)
                bulb.keyframe_insert("energy", frame=frame)


def lights(take, samples):
    group = collection("Lighting")
    for d in take.get(
        "lights",
        [
            {
                "name": "Key",
                "at": [4, 9, -6],
                "power": 1300,
                "size": 5,
                "color": "FFDDC1",
            },
            {
                "name": "Fill",
                "at": [-5, 4, -4],
                "power": 440,
                "size": 6,
                "color": "AACCFF",
            },
            {
                "name": "Rim",
                "at": [-1, 6, 5],
                "power": 1800,
                "size": 4,
                "color": "60C6FF",
            },
        ],
    ):
        data = bpy.data.lights.new(d["name"], "AREA")
        data.energy, data.size, data.color = d["power"], d["size"], rgb(d["color"])
        lamp = obj(d["name"], data, group)
        lamp.matrix_world = B @ aim(d["at"], d.get("target", [0, 2.5, 0]))
    for i, d in enumerate(take.get("fx", [])):
        if d.get("minTier", 1) > take.get("detail", {}).get("vfx", 3):
            continue
        if d["kind"] not in ("charge", "burst") or not d.get("light"):
            continue
        name = f"Spill {i + 1}"
        data = bpy.data.lights.new(name, "POINT")
        data.color = rgb(d.get("color", "26EAFF"))
        data.shadow_soft_size = 0.7
        ob = obj(name, data, group)
        if d["light"] is True:
            who = d.get("actor", take["actors"][0]["id"])
            part = d.get("part", "RightHand")
            offset = d.get("offset", [0, 0, 0])
            if take["rig"] == "R6":
                if part.endswith("Hand"):
                    offset = [offset[0], offset[1] - 0.78, offset[2]]
                part, offset = r6name(part), d.get("r6offset", offset)
            end = d["end"] if d["kind"] == "charge" else d["f"]
            for f in range(d["f"], end + 1):
                m = samples[f]["actors"][who]["body"][part]
                ob.location = B @ (Vector(d["point"]) if "point" in d else m @ Vector(offset))
                ob.keyframe_insert("location", frame=f + 1)
        else:
            ob.location = B @ Vector(d["light"])
        for f, power in [
            (d["f"] - 1, 0),
            (d["f"], 290 if d["kind"] == "burst" else 30),
            (d["end"], 0 if d["kind"] == "burst" else 175),
            (d["end"] + 1, 0),
        ]:
            data.energy = power
            data.keyframe_insert("energy", frame=f + 1)


def setup(take, parts, samples, tracks, cues, out):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    solid.cache = {}
    scene = bpy.context.scene
    scene.name = take["name"]
    scene.frame_start = 1
    scene.frame_end = len(samples)
    scene.render.fps = round(take["fps"])
    scene.render.fps_base = scene.render.fps / take["fps"]
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    scene.cycles.max_bounces = 2
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = take["size"]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = "//frames/"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value = (
        *rgb(take.get("sky", "708ABA")),
        1,
    )
    scene.world = world
    if "horizon" in take:
        horizon(world, take["horizon"], rgb)
    group = collection("Stage")
    for d in take.get("stage", []):
        ob = solid(
            d["name"],
            group,
            d["color"],
            d["size"],
            d.get("shape", "box"),
            d.get("glow", 0),
            d.get("bevel", 0.04),
        )
        ob.matrix_world = B @ matrix(d["cf"])
        if d["name"] == "Sea" and take.get("ocean"):
            shader = ob.data.materials[0].node_tree.nodes.get("Principled BSDF")
            shader.inputs["Roughness"].default_value = 0.37
            shader.inputs["Metallic"].default_value = 0.47
            if take.get("ripples"):
                from shapes import sea_ripples

                sea_ripples(ob, take["ripples"], len(samples), take["fps"])
    arms = {actor["id"]: rig(actor, parts, samples) for actor in take["actors"]}
    effects(tracks, parts, arms, samples, take.get("flow", False))
    lights(take, samples)
    camera = obj("Camera", bpy.data.cameras.new("Shot lens"), collection("Cinematography"))
    scene.camera = camera
    camera.data.sensor_fit = "VERTICAL"
    camera.data.sensor_height = 24
    camera.data.clip_start = 0.03
    camera.data.clip_end = 420
    prev = None
    for f, s in enumerate(samples, 1):
        prev = key_transform(camera, B @ s["cam"], f, prev)
        camera.data.lens = 12 / tan(radians(s["fov"]) * 0.5)
        camera.data.keyframe_insert("lens", frame=f)
        if s["cut"] or f == 1:
            scene.timeline_markers.new("SHOT " + str(f), frame=f)
    for mark in take.get("marks", []):
        scene.timeline_markers.new(mark["name"], frame=mark["f"] + 1)
    if take.get("layers"):
        from layers import build_layers

        build_layers(take, tracks, samples, collection, material, obj)
    if tracks or take.get("layers"):
        from accents import action_lines, impact_ink

        if take.get("speedlines"):
            action_lines(take, samples, collection("Camera streaks"), solid, key_transform)
        scene.use_nodes = True
        tree = scene.node_tree
        tree.nodes.clear()
        source = tree.nodes.new("CompositorNodeRLayers")
        glow = tree.nodes.new("CompositorNodeGlare")
        glow.glare_type = "FOG_GLOW"
        glow.quality = "MEDIUM"
        if glow.inputs.get("Threshold"):
            glow.inputs["Threshold"].default_value = 1.6
            glow.inputs["Strength"].default_value = take.get("bloom", 0.58)
            glow.inputs["Size"].default_value = 0.42
        dest = tree.nodes.new("CompositorNodeComposite")
        source.location = (-330, 0)
        dest.location = (330, 0)
        tree.links.new(source.outputs["Image"], glow.inputs["Image"])
        graded = impact_ink(tree, glow.outputs["Image"], take.get("accents"), rgb)
        tree.links.new(graded, dest.inputs["Image"])
    if cues:
        editor = scene.sequence_editor_create()
        strips = getattr(editor, "strips", None) or editor.sequences
        until = []
        for cue in sorted(cues, key=lambda c: c["f"]):
            f = cue["f"] + 1
            channel = next((i for i, end in enumerate(until) if end <= f), len(until))
            if channel == len(until):
                until.append(0)
            audio = out / "audio" / (cue["name"] + ".wav")
            strip = strips.new_sound(cue["name"], str(audio), channel + 1, f)
            until[channel] = strip.frame_final_end
            strip.sound.filepath = "//audio/" + audio.name
    for area in bpy.context.screen.areas if bpy.context.screen else []:
        if area.type == "VIEW_3D":
            area.spaces.active.region_3d.view_perspective = "CAMERA"
            area.spaces.active.overlay.show_overlays = False
            area.spaces.active.shading.color_type = "MATERIAL"
    scene.frame_set(1)
    bpy.context.preferences.filepaths.save_version = 0
    # A Sound and its sequencer strip each keep a path. Establish the final project
    # location before making both relative, including the appended mesh references.
    import shutil

    rig_dir = out / "rig"
    rig_dir.mkdir(exist_ok=True)
    rig_path = rig_dir / (take["rig"] + ".blend")
    shutil.copyfile(RIG_DIR / rig_path.name, rig_path)
    for pool in (
        bpy.data.meshes,
        bpy.data.armatures,
        bpy.data.materials,
        bpy.data.objects,
    ):
        for ob in pool:
            ref = ob.library_weak_reference
            if ref and ref.filepath.endswith(rig_path.name):
                ref.filepath = str(rig_path)
    filename = str(out / "animation.blend")
    bpy.ops.wm.save_as_mainfile(filepath=filename, relative_remap=False, compress=False)
    bpy.ops.file.make_paths_relative()
    for p in bpy.utils.blend_paths(absolute=False):
        if p and not p.startswith("//"):
            raise ValueError("Unexpected external Blender dependency. Inspect the scene before sharing.")
    bpy.ops.wm.save_as_mainfile(filepath=filename, relative_remap=False, compress=True)
