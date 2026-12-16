"""Articulated motion integration tests with negative controls."""
import json
import math
import os
from pathlib import Path
import sys
import traceback
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.skills.rigging import (create_two_link,solve_planar,pose_fk,native_ik,
                                   skin_tube,weight_metrics,world_tail,skin_end_center)
from engine.motion import motion_metrics,motion_gate
from engine.inspection import inspect_mesh,solid_pass
from engine.skills.materials import ceramic

OUT=Path(os.environ["BLENDER_JOB_OUTPUT"])
report={"blender_version":bpy.app.version_string,"checks":{}}


def check(name,condition,**metrics):
    report["checks"][name]=dict(passed=bool(condition),**metrics)
    if not condition: raise AssertionError(name)


def goal(frame):
    # Stationary contact, smooth swing, stationary contact.
    if frame<=13: return Vector((-.35,.12,0))
    if frame>=37: return Vector((.65,.12,0))
    t=(frame-13)/24
    s=3*t*t-2*t*t*t
    return Vector((-.35+s,.12+.35*math.sin(math.pi*t)**2,0))


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.frame_start,scene.frame_end,scene.render.fps=1,49,24
    rig=create_two_link("Articulated leg")
    skin=skin_tube(rig)
    m=weight_metrics(skin)
    check("normalized_weights",m["unweighted"]==0 and m["max_normalization_error"]<1e-6,**m)
    m=inspect_mesh(skin)
    check("closed_rest_skin",solid_pass(m),**m)

    # Test a live native IK constraint against a reachable target.
    pose_fk(rig,solve_planar((.3,1.6)))
    target=bpy.data.objects.new("Native IK target",None)
    bpy.context.collection.objects.link(target)
    target.location=(.55,1.45,0)
    con=native_ik(rig,target)
    bpy.context.view_layer.update()
    error=(world_tail(rig)-target.location).length
    check("native_ik_tracking",error<.015,error=error)
    rig.pose.bones["lower"].constraints.remove(con)
    bpy.data.objects.remove(target,do_unlink=True)
    try:
        solve_planar((3,0))
    except ValueError:
        check("unreachable_target_rejected",True)
    else:
        check("unreachable_target_rejected",False)

    # Bake analytic IK into editable FK keyframes, with root movement and contact.
    prev=None
    for frame in range(1,50):
        root=Vector((-.25+.8*(frame-1)/48,1.55,0))
        rig.location=root
        rig.keyframe_insert(data_path="location",frame=frame,group="Root")
        local=goal(frame)-root
        angles=list(solve_planar(local.xy,bend=1))
        if prev is not None:
            angles=[p+math.remainder(a-p,2*math.pi) for a,p in zip(angles,prev)]
        pose_fk(rig,angles,frame)
        prev=angles

    samples=[]
    tracking=[]
    skin_error=[]
    lengths=[]
    for frame in range(1,50):
        scene.frame_set(frame)
        tail=world_tail(rig)
        samples.append((frame,tuple(tail)))
        tracking.append((tail-goal(frame)).length)
        skin_error.append((skin_end_center(skin)-tail).length)
        for name in ("upper","lower"):
            bone=rig.pose.bones[name]
            lengths.append(abs((bone.tail-bone.head).length-1))
    check("baked_fk_tracking",max(tracking)<1e-4,max_error=max(tracking))
    check("skin_follows_distal_bone",max(skin_error)<1e-4,max_error=max(skin_error))
    check("bone_length_preserved",max(lengths)<1e-5,max_error=max(lengths))
    m=motion_metrics(samples,24,((1,13),(37,49)))
    limits=dict(max_speed=3.,max_acceleration=20.,max_contact_drift=.002)
    defects=motion_gate(m,**limits)
    check("contact_and_motion_quality",not defects,defects=defects,**m)
    # Sample midframes too; bound interpolation tracking error during contacts.
    sub_errors=[]
    for frame in list(range(1,13))+list(range(37,49)):
        scene.frame_set(frame,subframe=.5)
        sub_errors.append((world_tail(rig)-goal(frame)).length)
    check("subframe_contact",max(sub_errors)<.015,max_error=max(sub_errors))
    # Negative controls: intentional foot sliding and a single-frame teleport.
    slipped=[(f,(p[0]+.02*(f-1),p[1],p[2])) for f,p in samples]
    m=motion_metrics(slipped,24,((1,13),))
    check("sliding_detected","contact_sliding" in motion_gate(m,**limits),**m)
    jump=list(samples)
    f,p=jump[20]
    jump[20]=(f,(p[0]+3,p[1],p[2]))
    m=motion_metrics(jump,24)
    check("teleport_detected","excessive_acceleration" in motion_gate(m,**limits),**m)

    skin.data.materials.append(ceramic("Articulated sleeve",dark=(.025,.12,.2),light=(.09,.5,.65)))
    # Simple reference ground line in XY plane, camera views along Z.
    bpy.ops.mesh.primitive_cube_add(size=1,location=(.2,.035,0))
    floor=bpy.context.object
    floor.name="Contact reference"
    floor.scale=(3,.035,.18)
    bpy.ops.object.camera_add(location=(.2,.9,6))
    scene.camera=bpy.context.object
    scene.camera.rotation_euler=(0,0,0)
    scene.camera.data.type="ORTHO"
    scene.camera.data.ortho_scale=3.4
    for pos,energy in (((-2,3,4),700),((2,-1,3),500)):
        bpy.ops.object.light_add(type="AREA",location=pos)
        light=bpy.context.object
        light.data.energy=energy
        light.data.size=3
        light.rotation_euler=(Vector((.2,.8,0))-light.location).to_track_quat("-Z","Y").to_euler()
    scene.world=bpy.data.worlds.new("Animation studio")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.3
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=12
    scene.cycles.use_denoising=True
    scene.render.resolution_x=480
    scene.render.resolution_y=480
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"animation.blend"))
    for frame in (1,25,49):
        scene.frame_set(frame)
        p=OUT/f"motion_{frame:03d}.png"
        scene.render.filepath=str(p)
        bpy.ops.render.render(write_still=True)
        check(f"render_{frame}",p.is_file() and p.stat().st_size>1000)
    bpy.ops.wm.open_mainfile(filepath=str(OUT/"animation.blend"))
    restored=bpy.data.objects.get("Articulated leg")
    bpy.context.scene.frame_set(25)
    check("animation_roundtrip",restored is not None and restored.animation_data is not None
          and (world_tail(restored)-goal(25)).length<1e-4)

try:
    main()
    report["passed"]=True
except Exception:
    report["passed"]=False
    report["error"]=traceback.format_exc()
    raise
finally:
    (OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n")
