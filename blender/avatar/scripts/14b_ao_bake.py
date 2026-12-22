"""Step 14b (Blender), round 2. Soft contact shadow: ambient occlusion of the joined figure (bind pose, arms away from the body) baked with Cycles
into the red channel of the body and head ORM maps, and connected as glTF occlusion. Glasses are hidden for the bake, so nothing of them is left on the face.
The hair keeps red = 1. Needs step 14 done; repeatable."""
import bpy, numpy as np
DIST, STRENGTH, FLOOR, SAMPLES = .12, .85, .35, 48          # reach in metres, share of the baked shadow, darkest value
O = bpy.data.objects; body, arm = O["char1"], O["Armature"]; sc = bpy.context.scene; keep = (sc.render.engine, sc.world.light_settings.distance if sc.world else None)
if not sc.world: sc.world = bpy.data.worlds.new("World")
arm.data.pose_position = "REST"; sc.render.engine = "CYCLES"; sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = False; sc.world.light_settings.distance = DIST; hid = {}
for o in O:
    if o.type == "MESH" and o != body: hid[o] = o.hide_render; o.hide_render = True
body.hide_render = False; tg = {}
for m in body.data.materials:
    nt = m.node_tree; s = 1024 if m.name in ("Alex_Body", "Alex_Head") else 32; im = bpy.data.images.new("ao_" + m.name, s, s, float_buffer=True, is_data=True); n = nt.nodes.new("ShaderNodeTexImage"); n.image = im; n.name = "AO_TARGET"
    for k in nt.nodes: k.select = k == n
    nt.nodes.active = n
    tg[m] = (n, im)
bpy.ops.object.select_all(action="DESELECT"); body.select_set(True); bpy.context.view_layer.objects.active = body
bpy.ops.object.bake(type="AO", margin=12, use_clear=True); result = {}
def blur(a, r=1):
    for ax in (0, 1): a = sum(np.roll(a, k, ax) for k in range(-r, r + 1)) / (2 * r + 1)
    return a
for m, (n, im) in tg.items():
    nt = m.node_tree
    if m.name in ("Alex_Body", "Alex_Head"):
        a = np.empty(1024 * 1024 * 4, np.float32); im.pixels.foreach_get(a); a = blur(a.reshape(1024, 1024, 4)[..., 0]); orm = next(x.image for x in nt.nodes if x.type == "TEX_IMAGE" and x != n and x.image and "ORM" in x.image.name); w, h = orm.size
        px = np.empty(w * h * 4, np.float32); orm.pixels.foreach_get(px); px = px.reshape(h, w, 4); up = np.repeat(np.repeat(a, h // 1024, 0), w // 1024, 1); up = blur(up, max(1, h // 2048)); px[..., 0] = np.clip(1 - STRENGTH * (1 - up), FLOOR, 1); orm.pixels.foreach_set(px.ravel()); orm.update(); orm.pack()
        g = bpy.data.node_groups.get("glTF Material Output")
        if not g: g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree"); g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat"); g.nodes.new("NodeGroupInput")
        go = next((x for x in nt.nodes if x.type == "GROUP" and x.node_tree == g), None) or nt.nodes.new("ShaderNodeGroup"); go.node_tree = g; tex = next(x for x in nt.nodes if x.type == "TEX_IMAGE" and x.image == orm); sep = next(l.to_node for l in tex.outputs["Color"].links if l.to_node.type == "SEPARATE_COLOR"); nt.links.new(sep.outputs["Red"], go.inputs["Occlusion"])
        result[m.name] = {"orm": orm.name, "size": [w, h], "ao_percentiles_5_25_50_75": np.percentile(px[..., 0], [5, 25, 50, 75]).round(2).tolist()}
    nt.nodes.remove(n); bpy.data.images.remove(im)
for o, v in hid.items(): o.hide_render = v
sc.render.engine = keep[0]; arm.data.pose_position = "POSE"
