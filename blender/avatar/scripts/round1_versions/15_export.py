"""Step 15 (Blender). Export work/alex_master.glb: skinned mesh, glasses, five clips, full-size textures, no compression."""
import bpy, os
OUT = r"C:\Users\alexm\projects\ALEMORALV\blender\avatar\work\alex_master.glb"; O = bpy.data.objects; arm = O["Armature"]; arm.data.pose_position = "POSE"
bpy.ops.object.select_all(action="DESELECT")
for n in ("Armature", "char1", "Glasses_Frame", "Glasses_Lenses"): O[n].hide_set(False); O[n].select_set(True)
bpy.context.view_layer.objects.active = arm; props = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
kw = dict(filepath=OUT, export_format="GLB", use_selection=True, export_yup=True, export_apply=False, export_animations=True, export_animation_mode="ACTIONS", export_force_sampling=True, export_optimize_animation_size=False, export_anim_slide_to_zero=True,
          export_skins=True, export_def_bones=False, export_rest_position_armature=True, export_morph=False, export_cameras=False, export_lights=False, export_draco_mesh_compression_enable=False, export_image_format="AUTO", export_materials="EXPORT",
          export_vertex_color="MATERIAL", export_all_vertex_colors=False, export_normals=True, export_tangents=False, export_texcoords=True, export_extras=False)
skipped = [k for k in kw if k not in props]; bpy.ops.export_scene.gltf(**{k: v for k, v in kw.items() if k in props}); result = {"file_mb": round(os.path.getsize(OUT) / 1e6, 1), "skipped_options": skipped}
