"""Step 10 (Blender). Glasses: front from the traced outline (bevelled, holes for the lenses), hinges, temples, lenses. Head bone only."""
import bpy, bmesh, numpy as np, math
from mathutils import Vector, Matrix
ROOT = r"C:\Users\alexm\projects\ALEMORALV\blender\avatar"
d = np.load(ROOT + r"\work\cache\glasses.npz"); dy, xm, TH, TILT, WRAP = [float(d[k]) for k in ("dy", "xm", "thick", "tilt", "wrap")]; X0 = -0.0062
hs = bpy.data.objects["HeadSkin"].data
if len(hs.vertices) == len(d["skin"]): hs.vertices.foreach_set("co", d["skin"].astype(np.float32).ravel()); hs.update()
for n in ("Glasses_Frame", "Glasses_Lenses", "Glasses"):
    if n in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects[n])
def mat(name, col, rough, metal=0.0, alpha=1.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if not m.node_tree: m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear(); o = nt.nodes.new("ShaderNodeOutputMaterial"); b = nt.nodes.new("ShaderNodeBsdfPrincipled"); nt.links.new(b.outputs[0], o.inputs[0])
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal; b.inputs["Alpha"].default_value = alpha
    if alpha < 1: m.surface_render_method = "BLENDED"; m.use_transparent_shadow = True
    m.use_backface_culling = True; return m
FR = mat("Glasses_Acetate", (0.006, 0.006, 0.007), 0.28); MT = mat("Glasses_Metal", (0.008, 0.008, 0.009), 0.62); LN = mat("Glasses_Lens", (0.02, 0.025, 0.03), 0.04, 0.0, 0.07)
def plane(x, z): return -0.112 + dy - (z - 1.861) * TILT + WRAP * (x - X0) ** 2
# front
cu = bpy.data.curves.new("_front", "CURVE"); cu.dimensions = "2D"; cu.fill_mode = "BOTH"; bev = 0.0007
for loop in (d["outer"], d["inR"], d["inL"]):
    sp = cu.splines.new("POLY"); sp.points.add(len(loop) - 1); sp.use_cyclic_u = True
    for p, q in zip(sp.points, loop): p.co = (q[0] * 100, (q[1] - 1.84) * 100, 0, 1)
cu.extrude = (TH / 2 - bev) * 100; cu.bevel_depth = bev * 100; cu.bevel_resolution = 1; cu.offset = -bev * 100
t = bpy.data.objects.new("_front", cu); bpy.context.scene.collection.objects.link(t); bpy.context.view_layer.update()
me = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(t); bpy.data.curves.remove(cu)
bm = bmesh.new(); bm.from_mesh(me); bpy.data.meshes.remove(me)
for v in bm.verts:
    x, z, w = v.co.x / 100, v.co.y / 100 + 1.84, v.co.z / 100; v.co = (x, plane(x, z) + TH / 2 - w, z)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
for f in bm.faces: f.material_index = 0; f.smooth = True
nfront = len(bm.faces)
def tube(path, hw, hh, mi, cap=True):      # rounded-rectangle sweep: hw half thickness (x), hh half height
    prof = []; n = 10
    for i in range(n): a = 2 * math.pi * i / n + math.pi / n; c, s = math.cos(a), math.sin(a); prof.append((abs(c) ** .5 * math.copysign(1, c), abs(s) ** .5 * math.copysign(1, s)))
    P = [Vector(p) for p in path]; rings = []
    for i, p in enumerate(P):
        tan = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized(); sx = tan.cross(Vector((0, 0, 1))).normalized(); up = sx.cross(tan).normalized()
        rings.append([bm.verts.new(p + sx * (c * hw[i]) + up * (s * hh[i])) for c, s in prof])
    fs = []
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(n): fs.append(bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])))
    if cap: fs += [bm.faces.new(rings[0][::-1]), bm.faces.new(rings[-1])]
    for f in fs: f.material_index = mi; f.smooth = True
for key in ("tR", "tL"):
    p = d[key].copy(); n = len(p); s = np.linspace(0, 1, n)
    a = p[0] + (p[1] - p[0]) * .02; q = p.copy(); q[0] = p[0] + (p[1] - p[0]) * .34
    hw = np.interp(s, [0, .5, .75, 1], [.0013, .0011, .0015, .0017]); hh = np.interp(s, [0, .5, .75, 1], [.0027, .0022, .0024, .0030]); tube(q, hw, hh, 0)
    tube([p[0] - (p[1] - p[0]) * .05, p[0] + (p[1] - p[0]) * .36], [.0011] * 2, [.0019] * 2, 1)
    for k, h in ((.10, .0030), (.24, .0030)): c = p[0] + (p[1] - p[0]) * k; e = (p[1] - p[0]) * .045; tube([c - e, c + e], [.0017] * 2, [h] * 2, 1)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
me = bpy.data.meshes.new("Glasses_Frame"); bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4]); bm.to_mesh(me); bm.free()
me.materials.append(FR); me.materials.append(MT)
# lenses: gently domed discs, front faces only
bm = bmesh.new()
for I in (d["inR"], d["inL"]):
    c = I.mean(0); R = [1.0, .72, .38]; rows = []
    for r in R:
        q = c + (I - c) * r * (1.004 if r == 1 else 1); dome = .0012 * (1 - r * r); rows.append([bm.verts.new((x, plane(x, z) + TH * .42 - dome, z)) for x, z in q])
    ce = bm.verts.new((c[0], plane(*c) + TH * .42 - .0012, c[1])); n = len(I)
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    for i in range(n): bm.faces.new((rows[-1][i], rows[-1][(i + 1) % n], ce))
bm.normal_update()
for f in bm.faces:
    f.smooth = True
    if f.normal.y > 0: f.normal_flip()
ml = bpy.data.meshes.new("Glasses_Lenses"); bm.to_mesh(ml); bm.free(); ml.materials.append(LN)
arm = bpy.data.objects["Armature"]; ch = bpy.data.objects["char1"]; out = {}
for name, m in (("Glasses_Frame", me), ("Glasses_Lenses", ml)):
    o = bpy.data.objects.new(name, m); ch.users_collection[0].objects.link(o); o.parent = arm; o.matrix_parent_inverse = ch.matrix_parent_inverse.copy(); o.matrix_basis = ch.matrix_basis.copy()
    o.vertex_groups.new(name="Head").add(list(range(len(m.vertices))), 1.0, "REPLACE"); md = o.modifiers.new("Armature", "ARMATURE"); md.object = arm; m.update(); m.calc_loop_triangles(); out[name] = len(m.loop_triangles)
bpy.data.objects["Glasses_Lenses"].visible_shadow = False
fm = bpy.data.objects["Glasses_Frame"]
for p in fm.data.polygons: p.use_smooth = True
fm.data.set_sharp_from_angle(angle=math.radians(40))
result = out
