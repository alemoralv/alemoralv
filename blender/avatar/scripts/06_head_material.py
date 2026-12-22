"""Step 06 (Blender). Material for the head skin: one Principled BSDF, base colour + ORM + normal images, all exportable."""
import bpy, os
CACHE = r"C:\Users\alexm\projects\ALEMORALV\blender\avatar\work\cache"


def image(name, file, data):
    im = bpy.data.images.get(name)
    path = os.path.join(CACHE, file)
    if im: im.filepath = path; im.reload()
    else: im = bpy.data.images.load(path); im.name = name
    im.colorspace_settings.name = "Non-Color" if data else "sRGB"
    return im


def pbr(name, base, orm, normal, nstrength=1.0, alpha=None, uvmap="UVMap", files=None, spec=0.5):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    if not m.node_tree: m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear(); N, L = nt.nodes, nt.links
    out = N.new("ShaderNodeOutputMaterial"); b = N.new("ShaderNodeBsdfPrincipled"); L.new(b.outputs[0], out.inputs[0]); b.inputs["Specular IOR Level"].default_value = spec
    uv = N.new("ShaderNodeUVMap"); uv.uv_map = uvmap
    def tex(im):
        t = N.new("ShaderNodeTexImage"); t.image = im; L.new(uv.outputs[0], t.inputs[0]); return t
    tb = tex(base); L.new(tb.outputs[0], b.inputs["Base Color"])
    if orm:
        to = tex(orm); s = N.new("ShaderNodeSeparateColor"); L.new(to.outputs[0], s.inputs[0]); L.new(s.outputs[1], b.inputs["Roughness"]); L.new(s.outputs[2], b.inputs["Metallic"])
    if normal:
        tn = tex(normal); n = N.new("ShaderNodeNormalMap"); n.uv_map = uvmap; n.inputs["Strength"].default_value = nstrength; L.new(tn.outputs[0], n.inputs["Color"]); L.new(n.outputs[0], b.inputs["Normal"])
    if alpha is not None:       # glTF alphaMode MASK
        g = N.new("ShaderNodeMath"); g.operation = "GREATER_THAN"; g.inputs[1].default_value = alpha; L.new(tb.outputs[1], g.inputs[0]); L.new(g.outputs[0], b.inputs["Alpha"])
    return m


if __name__ != "avlib_materials":
    ho = bpy.data.objects["HeadSkin"]
    m = pbr("Alex_Head", image("Head_BaseColor", "head_base.png", False), image("Head_ORM", "head_orm.png", True), image("Head_Normal", "head_normal.png", True))
    ho.data.materials.clear(); ho.data.materials.append(m)
    for p in ho.data.polygons: p.use_smooth = True; p.material_index = 0
    if os.path.exists(os.path.join(CACHE, "body_base.png")):
        bo = bpy.data.objects["char1"]; mb = pbr("Alex_Body", image("Body_BaseColor", "body_base.png", False), image("Body_ORM", "body_orm.png", True), image("Body_Normal", "body_normal.png", True), uvmap=bo.data.uv_layers[0].name)
        bo.data.materials[0] = mb
    result = {"material": m.name}
