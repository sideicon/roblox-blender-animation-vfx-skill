"""Regenerate the original block reference models from the two measured layouts."""

import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from motion import RIG_DIR, TO_BLENDER, layout, tr
from scene import make_template, solid


def build(kind):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    solid.cache = {}
    actor = {
        "id": kind,
        "palette": {
            "skin": "E5EFF5",
            "shirt": "289DAE",
            "sleeve": "476480",
            "legs": "374A69",
            "shoe": "72DEDC",
        },
    }
    arm = make_template(actor, layout(kind))
    arm.matrix_world = TO_BLENDER @ tr((0, 3, 0))
    arm.data.show_names = False
    arm.show_in_front = False
    arm.data.display_type = "STICK"
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.context.view_layer.update()
    for area in bpy.context.screen.areas if bpy.context.screen else []:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.shading.color_type = "MATERIAL"
            space.region_3d.view_location = (0, 0, 2.55)
            space.region_3d.view_distance = 8.5
            space.region_3d.view_rotation = (0.791, 0.588, 0.098, 0.132)
            space.overlay.show_floor = True
            space.overlay.show_relationship_lines = False
    bpy.ops.wm.save_as_mainfile(filepath=str(RIG_DIR / (kind + ".blend")), compress=True)
    # Make rigid weights for glTF clients that don't interpret Blender bone parenting.
    for ob in list(bpy.context.scene.objects):
        if ob.type != "MESH":
            continue
        part = ob["body_part"]
        old = ob.matrix_world.copy()
        ob.parent_type = "OBJECT"
        ob.matrix_parent_inverse = arm.matrix_world.inverted()
        ob.matrix_world = old
        # Mirrored pieces can share a Blender mesh, but each GLB skin needs its own weights.
        if ob.data.users > 1:
            ob.data = ob.data.copy()
        vg = ob.vertex_groups.new(name=part)
        vg.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
        ob.modifiers.new("Rigid skin", "ARMATURE").object = arm
    bpy.context.view_layer.update()
    result = bpy.ops.export_scene.gltf(
        filepath=str(RIG_DIR / (kind + ".glb")),
        export_format="GLB",
        export_skins=True,
        export_animations=False,
        export_extras=True,
        export_yup=True,
    )
    if "FINISHED" not in result:
        raise RuntimeError("glTF export failed")


if __name__ == "__main__":
    if not bpy.app.background:
        raise SystemExit("Run in a fresh background Blender process.")
    for kind in ("R6", "R15"):
        build(kind)
