"""Real CMU jump reference, direction-based retarget to the same runner.

Exploratory retarget, not a production contact-locked action. No captured slide.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import traceback
import bpy
from mathutils import Matrix,Vector
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from engine.skills.mocap import read_bvh,channels_at
sys.path.insert(0,str(Path(__file__).resolve().parent))
import runner_refined as artist

OUT=Path(os.environ["BLENDER_JOB_OUTPUT"])
BLOB="abc5b3c0efbb8468dd521f19635cafa82a19078d"
report={"source":"CMU 127_21 Run Jump Stop Run; first sample omitted as calibration pose",
        "attribution":"The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.",
        "retarget":"direction-based FK; no full IK contact correction or twist recovery",
        "checks":{}}
def check(name,ok,**data):
    report["checks"][name]=dict(passed=bool(ok),**data)
    if not ok: raise AssertionError(name)

def fk(clip,index):
    values=channels_at(clip,index)
    positions={}
    rotations={}
    for name,j in clip.joints.items():
        r,t=values[name]
        offset=Vector(j.offset)+t
        if j.parent:
            positions[name]=positions[j.parent]+rotations[j.parent]@offset
            rotations[name]=rotations[j.parent]@r
        else:
            positions[name]=offset
            rotations[name]=r
    # Anatomical source left maps to the runner's negative X side; this
    # reflection is applied to position vectors, not converted to a quaternion.
    return {n:Vector((-v.x,-v.z,v.y)) for n,v in positions.items()}

def basis(x,z):
    z=z.normalized()
    x=(x-z*x.dot(z)).normalized()
    y=z.cross(x).normalized()
    return Matrix((x,y,z)).transposed()

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system="METRIC"
    capture=Path(os.environ["BLENDER_CAPTURE_BVH"])
    data=capture.read_bytes()
    blob=hashlib.sha1(("blob "+str(len(data))+"\0").encode()+data).hexdigest()
    check("capture_identity",blob==BLOB,git_blob_sha1=blob,sha256=hashlib.sha256(data).hexdigest())
    clip=read_bvh(capture)
    check("capture_metadata",len(clip.frames)==356 and abs(clip.dt-1/120)<1e-6,
          source_frames=len(clip.frames),source_fps=1/clip.dt,joints=len(clip.joints))
    rig,parts=artist.build()
    # Scale from source thigh+shin length to target .85m, not an assumed
    # physical unit of the converted BVH. Relative source motion is preserved.
    src_length=sum(Vector(clip.joints[n].offset).length for n in ("LeftLeg","LeftFoot"))
    scale=.85/src_length
    indices=list(range(1,len(clip.frames),5))
    samples=[fk(clip,i) for i in indices]
    origin=samples[0]["Hips"].copy()
    # Align floor approximately using captured ankle/toe positions. A second
    # pass measures deformed shoes and reports residual ground error.
    floor=min(min(p[n].z for n in ("LeftFoot","RightFoot","LeftToeBase","RightToeBase")) for p in samples)
    prev={}
    for f,p in enumerate(samples,1):
        desired={}
        def direction(a,b): return (p[b]-p[a]).normalized()
        def place(name,head,direction,orientation=None):
            pb=rig.pose.bones[name]
            if orientation is None:
                m=artist.matrix_at(pb.bone,head,direction)
            else:
                m=(orientation@pb.bone.matrix_local.to_3x3()).to_4x4()
                m.translation=head
            kw={}
            if pb.parent:
                kw=dict(parent_matrix=desired[pb.parent.name],parent_matrix_local=pb.parent.bone.matrix_local)
            pb.matrix_basis=pb.bone.convert_local_to_pose(m,pb.bone.matrix_local,invert=True,**kw)
            q=pb.rotation_quaternion.copy()
            if name in prev and q.dot(prev[name])<0: q.negate()
            prev[name]=q.copy()
            pb.rotation_quaternion=q
            desired[name]=m
            for prop in ("location","rotation_quaternion","scale"):
                pb.keyframe_insert(data_path=prop,frame=f,group=name)
        hips=p["Hips"]
        pelvis=Vector(((hips.x-origin.x)*scale,(hips.y-origin.y)*scale,(hips.z-floor)*scale+.08))
        chest=direction("Hips","Neck1")
        axes=basis(p["RightUpLeg"]-p["LeftUpLeg"],chest)
        d=axes.col[2].copy()
        place("root",Vector((pelvis.x,pelvis.y,0)),Vector((0,0,1)))
        place("pelvis",pelvis,d,axes)
        spine=pelvis+.10*d
        place("spine",spine,d,axes)
        shoulder=spine+.41*d
        head_dir=direction("Neck1","Head")
        place("head",shoulder,head_dir)
        pack_head=desired["spine"] @ rig.data.bones["spine"].matrix_local.inverted() @ rig.data.bones["pack"].head_local
        place("pack",pack_head,-d,axes)
        for side,label,sign in (("L","Left",-1),("R","Right",1)):
            hip=pelvis+axes@Vector((sign*.127,0,0))
            u=direction(label+"UpLeg",label+"Leg")
            v=direction(label+"Leg",label+"Foot")
            knee=hip+.45*u
            ankle=knee+.40*v
            place("thigh."+side,hip,u)
            place("shin."+side,knee,v)
            foot=direction(label+"Foot",label+"ToeBase")
            place("foot."+side,ankle,foot)
            arm=shoulder+axes@Vector((sign*.255,0,-.03))
            u=direction(label+"Arm",label+"ForeArm")
            v=direction(label+"ForeArm",label+"Hand")
            elbow=arm+.29*u
            wrist=elbow+.26*v
            place("upper_arm."+side,arm,u)
            place("forearm."+side,elbow,v)
            place("hand."+side,wrist,v)
        scene.frame_set(f)
    scene.frame_start=1
    scene.frame_end=len(samples)
    scene.render.fps=24
    scene.render.fps_base=24*clip.dt*5
    # Grounding is a constant global offset, not framewise snapping.
    lows=[]
    root_positions=[]
    errors=[]
    for f in range(1,scene.frame_end+1):
        scene.frame_set(f)
        deps=bpy.context.evaluated_depsgraph_get()
        lowest=1e9
        for o in parts:
            if not o.name.startswith(("Rubber outsole","Trail shoe")): continue
            ev=o.evaluated_get(deps)
            me=ev.to_mesh()
            try: lowest=min(lowest,min((ev.matrix_world@v.co).z for v in me.vertices))
            finally: ev.to_mesh_clear()
        lows.append(lowest)
        root_positions.append(rig.pose.bones["root"].head.copy())
        for b in rig.pose.bones:
            errors.append(abs((b.tail-b.head).length-b.bone.length))
    check("retarget_lengths",max(errors)<.0001,max_length_error_m=max(errors),target_to_source_scale=scale)
    correction=-min(lows)+.003
    root=rig.pose.bones["root"]
    local=root.bone.matrix_local.to_3x3().inverted()@Vector((0,0,correction))
    for f in range(1,scene.frame_end+1):
        scene.frame_set(f)
        root.location+=local
        root.keyframe_insert(data_path="location",frame=f,group="root")
    low=[v+correction for v in lows]
    peak=max(range(len(low)),key=lambda i:low[i])+1
    check("captured_motion_transfer",max(low)>.08 and (root_positions[-1]-root_positions[0]).length>.2,
          target_frames=len(samples),peak_shoe_clearance_m=max(low),peak_frame=peak,
          lowest_shoe_clearance_m=min(low),global_floor_shift_m=correction,
          warning="Global grounding only; stance drift and body intersections not solved.")
    scene.frame_set(1)
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.001))
    bpy.context.object.data.materials.append(artist.mat("Studio floor",(.18,.20,.21),.72))
    scene.world=bpy.data.worlds.new("Studio ambient")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.45
    center=sum(root_positions,Vector((0,0,0)))/len(root_positions)
    target=center+Vector((0,0,1.))
    radius=max((v-center).length for v in root_positions)
    artist.light("Key",target+Vector((4,-5,5)),target,1600,5)
    artist.light("Fill",target+Vector((-5,2,4)),target,1200,4)
    artist.light("Rim",target+Vector((0,5,6)),target,1800,4)
    bpy.ops.object.camera_add()
    camera=bpy.context.object
    scene.camera=camera
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.use_denoising=True
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGB"
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform="AgX"
    for f,name in ((1,"start.png"),(peak,"captured_jump.png"),(len(samples),"end.png")):
        scene.frame_set(f)
        pos=rig.pose.bones["root"].head.copy()
        artist.camera_at(camera,pos+Vector((4,-4,2.4)),pos+Vector((0,0,1.0)),55)
        artist.render(scene,name,640,640,24)
    scene.frame_set(1)
    # Use a stationary orthographic camera, large enough for the entire path.
    camera.data.type="ORTHO"
    camera.data.ortho_scale=max(5.,2*radius+3.)
    camera.location=target+Vector((8,-4,4))
    artist.aim(camera,target)
    scene.render.resolution_x=640
    scene.render.resolution_y=480
    scene.cycles.samples=12
    scene.render.filepath="//capture.png"
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"runner_capture.blend"))
    (OUT/"frames").mkdir(exist_ok=True)
    scene.render.filepath=str(OUT/"frames"/"frame_")
    bpy.ops.render.render(animation=True)
    check("capture_render_frames",len(list((OUT/"frames").glob("frame_*.png")))==len(samples))

try:
    main()
    report["passed"]=True
except Exception:
    report["passed"]=False
    report["error"]=traceback.format_exc()
    raise
finally:
    (OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n")
