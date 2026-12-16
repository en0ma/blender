"""Visual quality regression with independent silhouette and defect controls."""
import json
import math
import os
from pathlib import Path
import sys
import traceback

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.vision import frame_camera, render_inspection, visual_gate, silhouette_iou, inspect_rgba
from engine.skills.surfaces import organic_loft
from engine.skills.materials import ceramic

OUT=Path(os.environ["BLENDER_JOB_OUTPUT"])
report={"blender_version":bpy.app.version_string,"checks":{}}

def check(name,condition,**metrics):
    report["checks"][name]=dict(passed=bool(condition),**metrics)
    if not condition:
        raise AssertionError(name)

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=12
    scene.cycles.use_denoising=True
    scene.render.resolution_x=scene.render.resolution_y=256
    scene.render.resolution_percentage=100
    scene.world=bpy.data.worlds.new("Inspection world")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.65
    bpy.ops.object.camera_add()
    camera=bpy.context.object
    for pos,energy in (((-3,-4,5),700),((4,1,4),800)):
        bpy.ops.object.light_add(type="AREA",location=pos)
        light=bpy.context.object
        light.data.energy=energy
        light.data.size=4
        light.rotation_euler=(-light.location).to_track_quat("-Z","Y").to_euler()

    # Compare an actual render with an independent analytical circle mask.
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64,ring_count=32,radius=1)
    sphere=bpy.context.object
    for p in sphere.data.polygons:
        p.use_smooth=True
    frame_camera(scene,camera,[sphere],(0,-1,0),margin=.15)
    m,mask=render_inspection(scene,OUT/"calibration.png")
    w,h=m["width"],m["height"]
    radius=w/camera.data.ortho_scale
    reference=bytearray(int((x+.5-w/2)**2+(y+.5-h/2)**2<=radius**2)
                        for y in range(h) for x in range(w))
    iou=silhouette_iou(mask,reference)
    check("analytic_silhouette",iou is not None and iou>.96,iou=iou,**m)
    check("calibration_visual_gate",not visual_gate(m),defects=visual_gate(m))
    # Off-center camera creates a clipped subject; verify detection and repair.
    camera.location+=camera.rotation_euler.to_matrix() @ Vector((1,0,0))
    m,bad=render_inspection(scene,OUT/"defect_clipped.png")
    defects=visual_gate(m)
    bad_iou=silhouette_iou(bad,reference)
    check("clipping_detected","clipped_or_tight_framing" in defects
          and bad_iou<.8,iou=bad_iou,defects=defects,**m)
    frame_camera(scene,camera,[sphere],(0,-1,0),margin=.15)
    m,repaired=render_inspection(scene,OUT/"repair.png")
    iou=silhouette_iou(repaired,reference)
    check("camera_repair",not visual_gate(m) and iou>.96,iou=iou,**m)
    sphere.hide_render=True
    m,_=render_inspection(scene,OUT/"defect_empty.png")
    check("empty_detected","empty_render" in visual_gate(m),**m)
    bpy.data.objects.remove(sphere,do_unlink=True)
    # Exact negative control, independent of Cycles lighting.
    m,_=inspect_rgba(8,8,[0.,0.,0.,1.]*64)
    check("black_detected","near_black_subject" in visual_gate(m),**m)

    obj=organic_loft("Asymmetric sculptural study",
        [(0,.35,.3,0,0,0),(.15,.55,.45,0,0,.1),
         (.6,.7,.48,.1,0,.4),(1.2,.53,.4,.2,0,.8),
         (1.8,.65,.42,-.05,0,1.2),(2.2,.32,.25,-.15,0,1.5),
         (2.4,.12,.1,-.18,0,1.6)],subdivision=2,lobes=5,amplitude=.10)
    obj.data.materials.append(ceramic("Inspection glaze"))
    # Portrait and landscape tests exercise both camera aspect branches.
    views=[("front",(0,-1,0),320,400),("right",(1,0,0),320,400),
           ("back",(0,1,0),320,400),("three_quarter",(1,-1,.6),400,320)]
    for name,direction,w,h in views:
        scene.render.resolution_x=w
        scene.render.resolution_y=h
        frame=frame_camera(scene,camera,[obj],direction)
        m,_=render_inspection(scene,OUT/(name+".png"))
        defects=visual_gate(m)
        check("view_"+name,not defects,defects=defects,camera=frame,**m)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"vision.blend"))

try:
    main()
    report["passed"]=True
except Exception:
    report["passed"]=False
    report["error"]=traceback.format_exc()
    raise
finally:
    (OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n")
