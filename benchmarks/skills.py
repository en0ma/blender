"""Regression suite for organic surfaces, UVs and procedural materials."""
import json
import math
import os
from pathlib import Path
import sys
import traceback
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.inspection import inspect_mesh,solid_pass
from engine.skills.surfaces import organic_loft,inspect_uv
from engine.skills.materials import ceramic,inspect_material

OUT=Path(os.environ["BLENDER_JOB_OUTPUT"])
report={"blender_version":bpy.app.version_string,"checks":{}}
def check(name,condition,**metrics):
    report["checks"][name]=dict(passed=bool(condition),**metrics)
    if not condition:
        raise AssertionError(name)

def aim(obj,target):
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sections=[(0,.35,.32,0,0,0),(.06,.55,.48,0,0,.04),
              (.22,.74,.61,.02,0,.12),(.55,.9,.68,.08,0,.25),
              (1,.8,.56,.18,.02,.48),(1.45,.54,.43,.27,.06,.8),
              (1.9,.46,.37,.19,.09,1.1),(2.2,.61,.48,.08,.06,1.4),
              (2.5,.45,.37,-.06,0,1.7),(2.66,.22,.18,-.11,-.02,1.85),
              (2.7,.12,.11,-.12,-.02,1.9)]
    obj=organic_loft("Twisted ceramic sculpture",sections,sides=48,
                     subdivision=2,lobes=6,amplitude=.105)
    base=len(obj.data.polygons)
    check("quad_sidewalls",sum(len(p.vertices)==4 for p in obj.data.polygons)==48*(len(sections)-1),
          base_faces=base)
    m=inspect_mesh(obj)
    check("evaluated_solid",solid_pass(m) and m["faces"]>base*4,**m)
    uv=inspect_uv(obj)
    check("uv_layout",uv["present"] and uv["finite"] and uv["in_bounds"]
          and uv["degenerate_faces"]==0,**uv)
    # A negative UV control must fail, then restore the original coordinates.
    data=obj.data.uv_layers.active.data
    saved=[d.uv.copy() for d in data]
    for d in data:
        d.uv=(0,0)
    bad=inspect_uv(obj)
    check("collapsed_uv_rejected",bad["degenerate_faces"]==base,**bad)
    for d,v in zip(data,saved):
        d.uv=v
    mat=ceramic("Ocean glaze")
    obj.data.materials.append(mat)
    m=inspect_material(mat)
    check("connected_pbr_graph",m["valid"] and m["procedural_color"]
          and m["normal_detail"] and m["connected_nodes"]>=7,**m)
    badmat=bpy.data.materials.new("Disconnected control")
    badmat.use_nodes=True
    for link in list(badmat.node_tree.links):
        badmat.node_tree.links.remove(link)
    check("disconnected_shader_rejected",not inspect_material(badmat)["valid"])
    bpy.data.materials.remove(badmat)
    scene=bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.015))
    floor=bpy.data.materials.new("Warm charcoal")
    floor.diffuse_color=(.045,.037,.03,1)
    floor.use_nodes=True
    floor.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=floor.diffuse_color
    bpy.context.object.data.materials.append(floor)
    bpy.ops.object.camera_add(location=(4,-6,3.4))
    scene.camera=bpy.context.object
    scene.camera.data.type="ORTHO"
    scene.camera.data.ortho_scale=3.85
    aim(scene.camera,(0,0,1.35))
    for pos,energy,size in (((-3,-4,5),850,3),((3,1,4),1000,2),((0,4,5),1100,3)):
        bpy.ops.object.light_add(type="AREA",location=pos)
        light=bpy.context.object
        light.data.energy,light.data.size=energy,size
        aim(light,(0,0,1.2))
    scene.world=bpy.data.worlds.new("Studio")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.25
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=24
    scene.cycles.use_denoising=True
    scene.render.resolution_x,scene.render.resolution_y=600,720
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"skills.blend"))
    for i,pos in enumerate(((4,-6,3.4),(-5,-3,3.5),(0,5,4.2)),1):
        scene.camera.location=pos
        aim(scene.camera,(0,0,1.35))
        path=OUT/f"sculpture_view_{i}.png"
        scene.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
        check(f"render_{i}",path.is_file() and path.stat().st_size>1000)
    bpy.ops.wm.open_mainfile(filepath=str(OUT/"skills.blend"))
    restored=bpy.data.objects.get("Twisted ceramic sculpture")
    check("editable_roundtrip",restored is not None and len(restored.modifiers)==1
          and inspect_uv(restored)["degenerate_faces"]==0)

try:
    main()
    report["passed"]=True
except Exception:
    report["passed"]=False
    report["error"]=traceback.format_exc()
    raise
finally:
    (OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n")
