"""Repeatable review renders for the Alex avatar (Blender 5.2, EEVEE).

Usage inside Blender:

    import importlib.util
    p = r"C:\\Users\\alexm\\projects\\ALEMORALV\\blender\\avatar\\scripts\\render_views.py"
    spec = importlib.util.spec_from_file_location("render_views", p)
    rv = importlib.util.module_from_spec(spec); spec.loader.exec_module(rv)
    rv.render_set(out_dir, prefix="baseline_")                 # every standard view
    rv.render_set(out_dir, prefix="x_", views=["head_front"])  # some of them
    rv.render_set(out_dir, prefix="idle120_", views=["body_front"], frame=120)

Everything the rig adds lives in the collection "_ReviewRig" (never export it).
The rig scales with the body (foot to upper-spine distance of the rest skeleton),
so framing is the same before and after a height change. Head cameras follow the
head's position and its left/right turn in the posed frame. The lights follow the
camera's azimuth so that every view is lit the same way.
"""
import math
import os

import bpy
from mathutils import Matrix, Vector

RIG = "_ReviewRig"
BASE_FOOT_TO_SPINE = 1.3621 - 0.1311   # metres in the untouched 1.80 m source rig
DEFAULT_ACTION = "Idle"
DEFAULT_FRAME = 220

# name: (kind, azimuth deg, elevation deg, target z offset, frame height m, focal mm, (w, h))
# azimuth 0 = in front of him, +90 = camera on HIS LEFT side (+X)
# body target z is absolute height; head target z is relative to the Head bone joint.
VIEWS = {
    "body_front":        ("body", 0,    2, 0.90, 2.02, 85, (900, 1200)),
    "body_threequarter": ("body", 38,   4, 0.90, 2.02, 85, (900, 1200)),
    "body_side":         ("body", 90,   2, 0.90, 2.02, 85, (900, 1200)),
    "body_back":         ("body", 180,  2, 0.90, 2.02, 85, (900, 1200)),
    "head_front":        ("head", 0,    0, 0.115, 0.47, 85, (1000, 1000)),
    "head_tq_left":      ("head", 40,   0, 0.115, 0.47, 85, (1000, 1000)),
    "head_tq_right":     ("head", -40,  0, 0.115, 0.47, 85, (1000, 1000)),
    "head_side":         ("head", 90,   0, 0.115, 0.47, 85, (1000, 1000)),
    "face_crop":         ("head", 0,    0, 0.075, 0.25, 100, (1000, 1000)),
    # extra: phone-selfie perspective, for matching ref_c / ref_d (not in the standard set)
    "head_selfie":       ("head", 0,    3, 0.09, 0.50, 27, (1000, 1200)),
    "head_back":         ("head", 180,  0, 0.115, 0.47, 85, (1000, 1000)),
}
STANDARD = ["body_front", "body_threequarter", "body_side", "body_back",
            "head_front", "head_tq_left", "head_tq_right", "head_side", "face_crop"]


def armature():
    return next(o for o in bpy.data.objects if o.type == "ARMATURE")


def body_scale():
    a = armature()
    b = a.data.bones
    return ((a.matrix_world @ b["Spine"].head_local).z
            - (a.matrix_world @ b["LeftFoot"].head_local).z) / BASE_FOOT_TO_SPINE


def _collection():
    c = bpy.data.collections.get(RIG)
    if c is None:
        c = bpy.data.collections.new(RIG)
        bpy.context.scene.collection.children.link(c)
    return c


def _area(name, size, energy, color=(1, 1, 1)):
    o = bpy.data.objects.get(name)
    if o is None:
        l = bpy.data.lights.new(name, "AREA")
        o = bpy.data.objects.new(name, l)
        _collection().objects.link(o)
    o.data.shape = "SQUARE"
    o.data.size = size
    o.data.energy = energy
    o.data.color = color
    return o


def setup():
    """Create or refresh lights, floor, world and render settings."""
    sc = bpy.context.scene
    col = _collection()
    cam = bpy.data.objects.get("Review_Cam")
    if cam is None:
        cam = bpy.data.objects.new("Review_Cam", bpy.data.cameras.new("Review_Cam"))
        col.objects.link(cam)
    sc.camera = cam

    floor = bpy.data.objects.get("Review_Floor")
    if floor is None:
        me = bpy.data.meshes.new("Review_Floor")
        r = 12
        me.from_pydata([(-r, -r, 0), (r, -r, 0), (r, r, 0), (-r, r, 0)], [], [(0, 1, 2, 3)])
        floor = bpy.data.objects.new("Review_Floor", me)
        col.objects.link(floor)
        m = bpy.data.materials.new("Review_Floor")
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (0.16, 0.16, 0.16, 1)
        b.inputs["Roughness"].default_value = 0.95
        b.inputs["Specular IOR Level"].default_value = 0.0
        me.materials.append(m)

    # World: studio HDRI lights the figure, the camera sees flat mid grey.
    w = bpy.data.worlds.get("Review_World")
    if w is None:
        w = bpy.data.worlds.new("Review_World")
        w.use_nodes = True
        nt = w.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputWorld")
        mix = nt.nodes.new("ShaderNodeMixShader")
        lp = nt.nodes.new("ShaderNodeLightPath")
        hd = nt.nodes.new("ShaderNodeBackground"); hd.name = "HDRI"
        bg = nt.nodes.new("ShaderNodeBackground"); bg.name = "Backdrop"
        env = nt.nodes.new("ShaderNodeTexEnvironment")
        p = os.path.join(bpy.utils.resource_path("LOCAL"), "datafiles", "studiolights", "world", "interior.exr")
        env.image = bpy.data.images.load(p, check_existing=True)
        hs = nt.nodes.new("ShaderNodeHueSaturation")   # neutralise the room's warm cast
        hs.inputs["Saturation"].default_value = 0.12
        nt.links.new(env.outputs["Color"], hs.inputs["Color"])
        nt.links.new(hs.outputs["Color"], hd.inputs["Color"])
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
        nt.links.new(hd.outputs[0], mix.inputs[1])
        nt.links.new(bg.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])
        bg.inputs["Color"].default_value = (0.215, 0.215, 0.215, 1)
        hd.inputs["Strength"].default_value = 0.45
    sc.world = w

    r = sc.render
    r.engine = "BLENDER_EEVEE"
    r.resolution_percentage = 100
    r.film_transparent = False
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    sc.eevee.taa_render_samples = 48
    try:
        sc.view_settings.view_transform = "Khronos PBR Neutral"
    except TypeError:
        sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.0
    sc.view_settings.gamma = 1.0


def pose(action=DEFAULT_ACTION, frame=DEFAULT_FRAME):
    a = armature()
    ad = a.animation_data
    ad.use_nla = False
    act = bpy.data.actions[action]
    ad.action = act
    if hasattr(ad, "action_slot") and act.slots:
        ad.action_slot = act.slots[0]
    a.data.pose_position = "POSE"
    f = int(math.floor(frame))
    bpy.context.scene.frame_set(f, subframe=frame - f)
    bpy.context.view_layer.update()


def unpose():
    ad = armature().animation_data
    ad.action = None
    ad.use_nla = True


def _aim(o, loc, target):
    o.matrix_world = Matrix.Translation(loc) @ (target - loc).to_track_quat("-Z", "Y").to_matrix().to_4x4()


def head_frame():
    """Head joint position (world) and head yaw relative to facing -Y, in the posed frame."""
    a = armature()
    pb = a.pose.bones["Head"]
    d = a.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted() @ a.matrix_world.inverted()
    pos = (a.matrix_world @ pb.matrix).translation
    fwd = d.to_3x3() @ Vector((0, -1, 0))
    return pos, math.atan2(fwd.x, -fwd.y)


def place(view):
    kind, az, el, tz, fh, focal, res = VIEWS[view]
    s = body_scale()
    sc = bpy.context.scene
    cam = sc.camera
    cam.data.sensor_fit = "VERTICAL"
    cam.data.sensor_height = 24
    cam.data.lens = focal
    cam.data.clip_start = 0.02
    dist = fh * s * focal / 24.0
    az = math.radians(az)
    if kind == "head":
        pos, yaw = head_frame()
        az += yaw
        target = Vector((pos.x, pos.y - 0.02 * s, pos.z + tz * s))
        if view == "head_selfie":
            target.y -= 0.05 * s
    else:
        target = Vector((0, 0, tz * s))
    el = math.radians(el)
    d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
    _aim(cam, target + d * dist, target)
    sc.render.resolution_x, sc.render.resolution_y = res

    # lights: relative to the camera azimuth, sized to the subject
    k = (2.2 if kind == "head" else 3.6) * s
    lt = target.copy()
    if kind == "body":
        lt.z = 1.15 * s

    def at(daz, elev, mult=1.0):
        e = math.radians(elev)
        z = az + math.radians(daz)
        return lt + Vector((math.sin(z) * math.cos(e), -math.cos(z) * math.cos(e), math.sin(e))) * k * mult

    p = (k / 2.2) ** 2
    key = _area("Review_Key", 1.1 * k / 2.2, 50 * p, (1.0, 0.97, 0.93))
    fill = _area("Review_Fill", 1.8 * k / 2.2, 14 * p, (0.93, 0.96, 1.0))
    rimr = _area("Review_RimR", 0.7 * k / 2.2, 26 * p)
    riml = _area("Review_RimL", 0.7 * k / 2.2, 18 * p)
    _aim(key, at(-42, 34), lt)
    _aim(fill, at(50, 8), lt)
    _aim(rimr, at(152, 32), lt)
    _aim(riml, at(-150, 28), lt)
    bpy.context.view_layer.update()


def render_set(out_dir, prefix="", views=None, action=DEFAULT_ACTION, frame=DEFAULT_FRAME, scale_pct=100):
    os.makedirs(out_dir, exist_ok=True)
    setup()
    if action:
        pose(action, frame)
    done = []
    for v in (views or STANDARD):
        place(v)
        bpy.context.scene.render.resolution_percentage = scale_pct
        fp = os.path.join(out_dir, f"{prefix}{v}.png")
        bpy.context.scene.render.filepath = fp
        bpy.ops.render.render(write_still=True)
        done.append(fp)
    bpy.context.scene.render.resolution_percentage = 100
    return done
