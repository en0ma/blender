"""Synthetic BVH fixture verifies real Blender retargeting, not mocap quality."""
import json
import math
import os
from pathlib import Path
import sys
import traceback
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.skills.mocap import read_bvh,retarget,contact_cleanup

OUT=Path(os.environ["BLENDER_JOB_OUTPUT"])
report={"source":"synthetic numerical BVH fixture, NOT human motion capture","checks":{}}
def check(name,passed,**metrics):
    report["checks"][name]=dict(passed=bool(passed),**metrics)
    if not passed: raise AssertionError(name)

def build_rig():
    arm=bpy.data.armatures.new("Target skeleton")
    rig=bpy.data.objects.new("Target",arm)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active=rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name,head,tail,parent in (
        ("root",(0,0,1),(0,0,1.2),None),
        ("thigh",(0,0,1),(0,0,.55),"root"),
        ("shin",(0,0,.55),(0,0,.15),"thigh"),
        ("foot",(0,0,.15),(0,-.20,.15),"shin")):
        b=arm.edit_bones.new(name); b.head=head; b.tail=tail
        if parent: b.parent=arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.show_in_front=True
    return rig

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # Source Y-up, centimetres, different segment lengths, mixed Euler orders.
    # First 3 frames have root drift with unchanged joint angles, then flex.
    header="""HIERARCHY
ROOT Hips
{
 OFFSET 0 100 0
 CHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation
 JOINT Upper
 {
 OFFSET 0 0 0
 CHANNELS 3 Zrotation Xrotation Yrotation
 JOINT Lower
 {
 OFFSET 0 -50 0
 CHANNELS 3 Xrotation Yrotation Zrotation
 JOINT Shoe
 {
 OFFSET 0 -45 0
 CHANNELS 3 Zrotation Xrotation Yrotation
 End Site { OFFSET 0 0 20 }
 }
 }
 }
}
MOTION
Frames: 5
Frame Time: 0.0416666666666667
"""
    rows=[
       [0,0,0,0,0,0, 0,0,0, 0,0,0, 0,0,0],
       [1,0,0,0,0,0, 0,0,0, 0,0,0, 0,0,0],
       [2,0,0,0,0,0, 0,0,0, 0,0,0, 0,0,0],
       [3,0,0,0,0,0, 0,-30,0, 60,0,0, 0,-30,0],
       [4,0,0,0,0,0, 0,-45,0, 90,0,0, 0,-45,0]]
    p=OUT/"synthetic_fixture.bvh"
    p.write_text(header+"\n".join(" ".join(map(str,r)) for r in rows)+"\n")
    clip=read_bvh(p)
    check("bvh_parse",len(clip.frames)==5 and len(clip.joints)==4 and abs(clip.dt*24-1)<1e-9)
    rig=build_rig()
    mapping={"Hips":"root","Upper":"thigh","Lower":"shin","Shoe":"foot"}
    try:
        retarget(clip,rig,{"Hips":"root","Lower":"shin"})
        raise AssertionError("Accepted mismatched parent")
    except ValueError: pass
    retarget(clip,rig,mapping,scale=.01,axis="Y_UP",fps=24)
    scene=bpy.context.scene
    scene.frame_set(1)
    rest=rig.pose.bones["foot"].head.copy()
    scene.frame_set(3)
    drift=(rig.pose.bones["foot"].head-rest).length
    check("root_scale",abs(drift-.02)<1e-5,drift_m=drift)
    scene.frame_set(5)
    thigh=rig.pose.bones["thigh"]; shin=rig.pose.bones["shin"]
    angle=(thigh.tail-thigh.head).angle(shin.tail-shin.head)
    check("retarget_joint_rotation",abs(angle-math.pi/2)<1e-4,
          knee_flex_deg=math.degrees(angle))
    errors=[]
    for f in range(1,6):
        scene.frame_set(f)
        for b in rig.pose.bones:
            errors.append(abs((b.tail-b.head).length-b.bone.length))
    check("target_lengths_preserved",max(errors)<1e-5,max_error_m=max(errors))
    result=contact_cleanup(rig,"root",[{"bone":"foot","start":1,"end":3}])
    after=[]
    for f in range(1,4):
        scene.frame_set(f)
        after.append((rig.pose.bones["foot"].head-rest).length)
    check("planted_contact_cleanup",max(after)<1e-5 and result["max_shift_m"]>.019,
          before_m=drift,after_m=max(after),**result)
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"retarget.blend"))
    # Malformed input must fail rather than silently truncate.
    bad=OUT/"invalid.bvh";bad.write_text(header+"0 0")
    try:
        read_bvh(bad)
        raise AssertionError("Accepted truncated BVH")
    except ValueError: pass
    check("negative_inputs",True)

try:
    main()
    report["passed"]=True
except Exception:
    report["passed"]=False
    report["error"]=traceback.format_exc()
    raise
finally:
    (OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n")
