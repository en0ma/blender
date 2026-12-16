"""Trusted Blender worker for whitelisted production recipes."""
import json
import math
import os
from pathlib import Path
import sys
import traceback
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from production.spec import normalize
from engine.geometry import lathe
from engine.inspection import inspect_mesh,solid_pass
from engine.skills.surfaces import organic_loft,inspect_uv
from engine.skills.materials import ceramic,inspect_material
from engine.skills.robot import build_robot,animate_robot,inspect_robot
from engine.skills.automotive import build_car,inspect_car,animate_car
from engine.vision import frame_camera,render_inspection,visual_gate

OUT=Path(os.environ["BLENDER_JOB_OUTPUT"])
report={"blender_version":bpy.app.version_string,"checks":{},"repairs":[]}

def check(name,passed,**metrics):
    report["checks"][name]=dict(passed=bool(passed),**metrics)
    if not passed:
        raise AssertionError(name)

def build(s):
    p=s["parameters"]
    r,h=p["radius"],p["height"]
    if s["skill"]=="annular_part":
        b=r*p["bore_ratio"]
        obj=lathe("Annular part",[(b,0),(r,0),(r,h),(b,h)],segments=96)
        expected=math.pi*(r*r-b*b)*h
        m=inspect_mesh(obj)
        check("geometry",solid_pass(m) and abs(m["signed_volume"]/expected-1)<.002,
              expected_volume=expected,**m)
    else:
        sections=[(h*z,r*x,r*y,r*cx,0,p["twist"]*z) for z,x,y,cx in
                   [(0,.42,.36,0),(.08,.7,.56,0),(.25,1,.78,.12),
                    (.5,.75,.6,.22),(.72,.87,.64,.04),(.91,.5,.38,-.1),(1,.2,.18,-.12)]]
        obj=organic_loft("Organic sculpture",sections,subdivision=2,
                         lobes=p["lobes"],amplitude=.09 if p["lobes"] else 0)
        m=inspect_mesh(obj)
        uv=inspect_uv(obj)
        check("geometry",solid_pass(m) and uv["in_bounds"] and uv["degenerate_faces"]==0,
              uv=uv,**m)
    mat=ceramic("Production glaze")
    obj.data.materials.append(mat)
    m=inspect_material(mat)
    check("material",m["valid"] and m["procedural_color"] and m["normal_detail"],**m)
    return obj

def main():
    s=normalize(json.loads(Path(os.environ["BLENDER_JOB_SPEC"]).read_text()))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    robot=s["skill"]=="industrial_robot"
    car=s["skill"]=="concept_car"
    if robot:
        asset=build_robot(**s["parameters"])
        scene.frame_set(1)
        motion=animate_robot(asset,scene)
        scale=s["parameters"]["scale"]
        check("articulated_motion",not motion["defects"] and motion["max_tracking_error"]<.0001*scale
              and motion["max_marker_error"]<.0001*scale and motion["max_bone_length_error"]<.00001*scale,
              **motion)
        scene.frame_set(1)
        parts=inspect_robot(asset)
        check("geometry",len(parts)>=30 and all(m["solid"] for m in parts.values()),parts=parts)
        check("material",all(m["material"] for m in parts.values()),part_count=len(parts))
        objects=[o for o in asset["parts"] if not o.hide_render]
        obj=None
    elif car:
        asset=build_car(**s["parameters"])
        scene.frame_set(1)
        m=inspect_car(asset)
        check("geometry",len(m["parts"])>=45 and all(p["solid"] for p in m["parts"].values())
              and m["wheel_arch_modifiers"]==4 and m["removed_volume"]>.01 and m["body_quad_faces"]>100,**m)
        check("material",all(p["material"] for p in m["parts"].values()))
        check("vehicle_dimensions",m["dimensions_pass"] and m["wheel_count"]==4,
              wheelbase=m["wheelbase"],track=m["track"],ground_error=m["ground_error"])
        motion=animate_car(asset,scene)
        check("vehicle_motion",not motion["defects"] and motion["max_rolling_error"]<1e-5
              and abs(motion["travel"]-1.2*asset["scale"])<1e-5,**motion)
        scene.frame_set(1)
        objects=asset["parts"]
        obj=None
    else:
        obj=build(s)
        objects=[obj]
    if s["turntable"]:
        scene.frame_start,scene.frame_end,scene.render.fps=1,49,24
        for frame,angle in ((1,0),(13,math.pi/2),(25,math.pi),(37,3*math.pi/2),(49,2*math.pi)):
            obj.rotation_euler.z=angle
            obj.keyframe_insert(data_path="rotation_euler",index=2,frame=frame)
        scene.frame_set(25)
        check("turntable",abs(obj.rotation_euler.z-math.pi)<1e-5)
        scene.frame_set(1)
    bpy.ops.object.camera_add()
    camera=bpy.context.object
    size=3*s["parameters"]["scale"] if car else 2*s["parameters"]["scale"] if robot else max(s["parameters"]["radius"],s["parameters"]["height"],1)
    target=Vector((0,0, .7*s["parameters"]["scale"] if car else 1.4*s["parameters"]["scale"] if robot else s["parameters"]["height"]/2))
    for relative,energy in (((-2,-3,3),750),((2,1,3),950),((0,3,2),650)):
        bpy.ops.object.light_add(type="AREA",location=target+Vector(relative)*size)
        light=bpy.context.object
        light.data.energy=energy*size*size
        light.data.size=2*size
        light.rotation_euler=(target-light.location).to_track_quat("-Z","Y").to_euler()
    scene.world=bpy.data.worlds.new("Production studio")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.4
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=12
    scene.cycles.use_denoising=True
    scene.render.resolution_x=scene.render.resolution_y=s["resolution"]
    scene.render.resolution_percentage=100
    directions={"front":(0,-1,0),"right":(1,0,0),"back":(0,1,0),"three_quarter":(1,-1,.6)}
    for view in s["views"]:
        path=OUT/(view+".png")
        frame_camera(scene,camera,objects,directions[view],margin=.12)
        m,_=render_inspection(scene,path)
        defects=visual_gate(m)
        # One bounded repair, only for tight framing. Preserve the rejected evidence.
        if defects and set(defects)<={"clipped_or_tight_framing","excessive_coverage"}:
            path.rename(OUT/(view+"_rejected.png"))
            frame_camera(scene,camera,objects,directions[view],margin=.19)
            m,_=render_inspection(scene,path)
            report["repairs"].append({"view":view,"initial_defects":defects,"action":"wider_camera"})
            defects=visual_gate(m)
        check("view_"+view,not defects,defects=defects,**m)
    if car:
        # Frame all three poses in one fixed inspection camera using temporary bounds.
        # Motion is only a translation, so a widened middle-frame fit is sufficient.
        scene.frame_set(31)
        frame_camera(scene,camera,objects,(4,-6,2.5),margin=.25)
        for f in (1,31,61):
            scene.frame_set(f)
            m,_=render_inspection(scene,OUT/f"motion_{f:03d}.png")
            defects=visual_gate(m)
            check(f"motion_view_{f}",not defects,defects=defects,**m)
        scene.frame_set(1)
    if robot:
        # Fix one camera across the three animation frames so the motion is legible.
        scene.frame_set(31)
        frame_camera(scene,camera,objects,(3,-5,2),margin=.25)
        for f in (1,31,61):
            scene.frame_set(f)
            m,_=render_inspection(scene,OUT/f"motion_{f:03d}.png")
            defects=visual_gate(m)
            check(f"motion_view_{f}",not defects,defects=defects,**m)
        scene.frame_set(1)
    # A relative render path makes the editable scene portable.
    scene.render.filepath="//render.png"
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"scene.blend"))

try:
    main()
    report["passed"]=True
except Exception:
    report["passed"]=False
    report["error"]=traceback.format_exc()
    raise
finally:
    (OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n")
