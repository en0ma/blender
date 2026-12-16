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
from runner_art import art_pass

OUT=Path(os.environ["BLENDER_JOB_OUTPUT"])
BLOB="abc5b3c0efbb8468dd521f19635cafa82a19078d"
report={"source":"CMU 127_21 Run Jump Stop Run; first sample omitted as calibration pose",
        "attribution":"The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.",
        "retarget":"anatomically oriented direction-based FK; no full IK contact correction or independent twist recovery",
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

def shoe_basis(lateral,forward):
    # Rest shoe points along -Y. Preserve captured toe direction while
    # using the body's lateral axis to disambiguate roll.
    y=-forward.normalized()
    x=lateral-y*lateral.dot(y)
    if x.length<1e-5:
        x=Vector((0,0,1)).cross(y)
    if x.length<1e-5:
        x=Vector((1,0,0))-y*y.x
    x.normalize()
    z=x.cross(y).normalized()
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
    rig,parts=art_pass(*artist.build())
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
    pack_angle=pack_velocity=0.
    previous_pelvis=None
    previous_velocity=Vector((0,0,0))
    source_toes=[]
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
        # Neck inclination is captured; yaw follows the torso as a stable
        # anatomical proxy. Unlike shortest-arc alignment, this retains facing.
        head_axes=basis(axes.col[0].copy(),head_dir)
        place("head",shoulder,head_dir,head_axes)
        pack_head=desired["spine"] @ rig.data.bones["spine"].matrix_local.inverted() @ rig.data.bones["pack"].head_local
        dt=clip.dt*5
        velocity=(pelvis-previous_pelvis)/dt if previous_pelvis is not None else Vector((0,0,0))
        acceleration=(velocity-previous_velocity)/dt if previous_pelvis is not None and f>2 else Vector((0,0,0))
        forward=-axes.col[1].copy()
        target=max(-.08,min(.08,.006*acceleration.dot(forward)))
        pack_velocity+=(90*(target-pack_angle)-14*pack_velocity)*dt
        pack_angle=max(-.10,min(.10,pack_angle+pack_velocity*dt))
        pack_axes=axes@Matrix.Rotation(pack_angle,3,"X")
        place("pack",pack_head,-pack_axes.col[2],pack_axes)
        previous_pelvis=pelvis.copy()
        previous_velocity=velocity.copy()
        for side,label,sign in (("L","Left",-1),("R","Right",1)):
            hip=pelvis+axes@Vector((sign*.127,0,0))
            u=direction(label+"UpLeg",label+"Leg")
            v=direction(label+"Leg",label+"Foot")
            knee=hip+.45*u
            ankle=knee+.40*v
            place("thigh."+side,hip,u)
            place("shin."+side,knee,v)
            foot=direction(label+"Foot",label+"ToeBase")
            place("foot."+side,ankle,foot,shoe_basis(axes.col[0].copy(),foot))
            arm=shoulder+axes@Vector((sign*.255,0,-.03))
            u=direction(label+"Arm",label+"ForeArm")
            v=direction(label+"ForeArm",label+"Hand")
            elbow=arm+.29*u
            wrist=elbow+.26*v
            place("upper_arm."+side,arm,u)
            place("forearm."+side,elbow,v)
            place("hand."+side,wrist,v)
            for prefix,bend in (("Continuous trouser leg ",direction(label+"UpLeg",label+"Leg").angle(direction(label+"Leg",label+"Foot"))),
                                ("Continuous jacket sleeve ",u.angle(v))):
                key=bpy.data.objects[prefix+side].data.shape_keys.key_blocks["Joint compression"]
                key.value=min(1.,bend/math.radians(100))
                key.keyframe_insert(data_path="value",frame=f)
        source_toes.append({side:p[label+"ToeBase"]*scale for side,label in (("L","Left"),("R","Right"))})
        scene.frame_set(f)
    scene.frame_start=1
    scene.frame_end=len(samples)
    scene.render.fps=24
    scene.render.fps_base=24*clip.dt*5
    # Grounding is a constant global offset, not framewise snapping.
    lows=[]
    root_positions=[]
    errors=[]
    head_dots=[]
    shoe_direction_dots=[]
    target_toes=[]
    def deformed_axis(name,axis):
        b=rig.pose.bones[name]
        return (b.matrix.to_3x3()@b.bone.matrix_local.to_3x3().inverted()@Vector(axis)).normalized()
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
        head_dots.append(deformed_axis("head",(0,-1,0)).dot(deformed_axis("spine",(0,-1,0))))
        target_toes.append({side:rig.pose.bones["foot."+side].tail.copy() for side in ("L","R")})
        for side,label in (("L","Left"),("R","Right")):
            p=samples[f-1]
            direction=(p[label+"ToeBase"]-p[label+"Foot"]).normalized()
            shoe_direction_dots.append(deformed_axis("foot."+side,(0,-1,0)).dot(direction))
        for b in rig.pose.bones:
            errors.append(abs((b.tail-b.head).length-b.bone.length))
    check("retarget_lengths",max(errors)<.0001,max_length_error_m=max(errors),target_to_source_scale=scale)
    check("anatomical_facing",min(head_dots)>.5 and min(shoe_direction_dots)>.999,
          min_head_torso_forward_dot=min(head_dots),min_shoe_source_forward_dot=min(shoe_direction_dots),
          note="Torso-relative head yaw approximation; independent captured yaw/twist not recovered.")
    # Identify candidate planted intervals from slow, low source toes; measure
    # horizontal target drift without falsely locking moving/sliding feet.
    dt=clip.dt*5
    low_source=min(p[side].z for p in source_toes for side in ("L","R"))
    drift=[]
    for i in range(1,len(samples)):
        for side in ("L","R"):
            a,b=source_toes[i-1][side],source_toes[i][side]
            if max(a.z,b.z)<low_source+.10 and (b-a).length/dt<.35:
                d=target_toes[i][side]-target_toes[i-1][side]
                drift.append(math.hypot(d.x,d.y)/dt)
    report["stance_diagnostic"]={"candidate_samples":len(drift),"mean_target_toe_speed_m_s":sum(drift)/len(drift) if drift else None,
        "peak_target_toe_speed_m_s":max(drift,default=None),"note":"Heuristic candidate contacts, not verified force contacts or cleanup."}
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
    bpy.context.object.data.materials.append(artist.mat("Studio floor",(.09,.105,.12),.76))
    scene.world=bpy.data.worlds.new("Studio ambient")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.20
    center=sum(root_positions,Vector((0,0,0)))/len(root_positions)
    target=center+Vector((0,0,1.))
    radius=max((v-center).length for v in root_positions)
    artist.light("Key",target+Vector((4,-5,5)),target,900,5)
    artist.light("Fill",target+Vector((-5,2,4)),target,500,4)
    artist.light("Rim",target+Vector((0,5,6)),target,1200,4)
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
    scene.view_settings.exposure=-.45
    camera.data.clip_end=1000
    for f,name in ((1,"start.png"),(peak,"captured_jump.png"),(len(samples),"end.png")):
        scene.frame_set(f)
        pos=rig.pose.bones["root"].head.copy()
        facing=deformed_axis("spine",(0,-1,0))
        facing.z=0
        facing.normalize()
        lateral=Vector((-facing.y,facing.x,0))
        artist.camera_at(camera,pos+4*facing+3*lateral+Vector((0,0,2.4)),pos+Vector((0,0,1.0)),55)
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
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"runner_capture_oriented.blend"))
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
