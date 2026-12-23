"""Plain clay views of the body for judging its outline (Blender, Workbench, orthographic).

    import importlib.util
    spec = importlib.util.spec_from_file_location("shape_views", r"...\\scripts\\shape_views.py")
    sv = importlib.util.module_from_spec(spec); spec.loader.exec_module(sv)
    sv.shoot(out_dir, "r5_", views=("front", "side", "back", "tq"), pose="Idle", frame=220)   # pose=None is the rest pose

The camera is made for the shot and removed again; engine, resolution, action and frame are put back."""
import math
import os

import bpy
from mathutils import Vector

AZ = {"front": 0, "tq": 38, "side": 90, "back": 180}


def shoot(out_dir, prefix="", views=("front", "side"), pose="Idle", frame=220, z0=0.75, z1=1.75, size=(900, 1100)):
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene; arm = bpy.data.objects["Armature"]
    keep = (sc.render.engine, sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage, sc.camera, sc.frame_current,
            arm.data.pose_position, arm.animation_data.action if arm.animation_data else None, sc.render.filepath, sc.render.film_transparent)
    hidden = [(o, o.hide_render) for o in bpy.data.objects if o.name not in ("char1", "Glasses_Frame", "Glasses_Lenses")]
    for o, _ in hidden: o.hide_render = True
    if pose:
        arm.data.pose_position = "POSE"
        if arm.animation_data is None: arm.animation_data_create()
        arm.animation_data.action = bpy.data.actions[pose]; sc.frame_set(frame)
    else:
        arm.data.pose_position = "REST"
    cam_data = bpy.data.cameras.new("_ShapeCam"); cam = bpy.data.objects.new("_ShapeCam", cam_data); sc.collection.objects.link(cam)
    cam_data.type = "ORTHO"; cam_data.ortho_scale = (z1 - z0) * max(1.0, size[0] / size[1]) if size[0] > size[1] else (z1 - z0)
    cam_data.sensor_fit = "VERTICAL"; cam_data.ortho_scale = z1 - z0
    sc.camera = cam; sc.render.engine = "BLENDER_WORKBENCH"; sc.render.resolution_x, sc.render.resolution_y = size; sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "SINGLE"; sh.single_color = (0.72, 0.72, 0.72); sh.show_cavity = True; sh.show_shadows = False
    files = []
    try:
        for v in views:
            a = math.radians(AZ[v]); mid = Vector((0.0, 0.05, (z0 + z1) / 2))
            cam.location = mid + Vector((math.sin(a), -math.cos(a), 0.0)) * 6.0
            cam.rotation_euler = (math.radians(90), 0.0, a)
            sc.render.filepath = os.path.join(out_dir, f"{prefix}{v}.png"); bpy.ops.render.render(write_still=True); files.append(sc.render.filepath)
    finally:
        bpy.data.objects.remove(cam); bpy.data.cameras.remove(cam_data)
        for o, h in hidden: o.hide_render = h
        (sc.render.engine, sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage, sc.camera, fr, pp, act, sc.render.filepath, sc.render.film_transparent) = keep
        arm.data.pose_position = pp
        if arm.animation_data: arm.animation_data.action = act
        sc.frame_set(fr)
    return files
