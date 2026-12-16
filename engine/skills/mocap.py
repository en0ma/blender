"""Blender-native BVH rotation retargeting and explicit foot-contact cleanup.

This is a rest-aligned, same-hierarchy FK retargeter, not an automatic
humanoid mapper. It does not infer contacts or solve arbitrary limb lengths.
"""
from dataclasses import dataclass
import math
from pathlib import Path
import re
import bpy
from mathutils import Matrix,Vector

@dataclass
class Joint:
    name: str
    parent: str | None
    offset: tuple
    channels: tuple

@dataclass
class Clip:
    joints: dict
    frames: list
    dt: float

def read_bvh(path):
    # Parse numeric/channel data only; no executable source or add-on needed.
    p=Path(path)
    if p.stat().st_size>64*1024*1024:
        raise ValueError("BVH exceeds size limit")
    tokens=iter(re.findall(r"[{}]|[^\s{}]+",p.read_text(encoding="utf-8-sig")))
    def take():
        try: return next(tokens)
        except StopIteration: raise ValueError("Truncated BVH") from None
    def expect(s):
        if take()!=s: raise ValueError("Expected "+s)
    def number():
        x=float(take())
        if not math.isfinite(x): raise ValueError("Nonfinite BVH value")
        return x
    def vec(): return tuple(number() for _ in range(3))
    joints={}
    channel_count=0
    def joint(parent,depth):
        nonlocal channel_count
        if depth>64 or len(joints)>=256: raise ValueError("Skeleton too large")
        name=take()
        if name in joints: raise ValueError("Duplicate joint "+name)
        expect("{"); expect("OFFSET")
        offset=vec()
        expect("CHANNELS")
        n=int(take())
        if n not in (0,3,6): raise ValueError("Unsupported channel count")
        channels=tuple(take() for _ in range(n))
        allowed={a+b for a in "XYZ" for b in ("position","rotation")}
        if len(set(channels))!=n or not set(channels)<=allowed:
            raise ValueError("Invalid channels")
        if n and {c[0] for c in channels if c.endswith("rotation")}!=set("XYZ"):
            raise ValueError("Expected three rotation channels")
        if parent and any(c.endswith("position") for c in channels):
            raise ValueError("Only root translation supported")
        if n==6 and {c[0] for c in channels if c.endswith("position")}!=set("XYZ"):
            raise ValueError("Expected three position channels")
        joints[name]=Joint(name,parent,offset,channels)
        channel_count+=n
        while True:
            token=take()
            if token=="}": break
            if token=="JOINT": joint(name,depth+1)
            elif token=="End":
                expect("Site"); expect("{"); expect("OFFSET"); vec(); expect("}")
            else: raise ValueError("Unexpected hierarchy token "+token)
    expect("HIERARCHY"); expect("ROOT"); joint(None,0)
    expect("MOTION"); expect("Frames:")
    n=int(take())
    if not 1<=n<=20000 or n*channel_count>5000000:
        raise ValueError("Unsupported frame count")
    expect("Frame"); expect("Time:")
    dt=number()
    if not 0<dt<=1: raise ValueError("Invalid frame time")
    frames=[tuple(number() for _ in range(channel_count)) for _ in range(n)]
    if next(tokens,None) is not None: raise ValueError("Unexpected trailing BVH data")
    return Clip(joints,frames,dt)

def channels_at(clip,index):
    row=clip.frames[index]
    i=0
    result={}
    for name,j in clip.joints.items():
        r=Matrix.Identity(3)
        t=Vector((0,0,0))
        for channel in j.channels:
            v=row[i]; i+=1
            if channel.endswith("rotation"):
                r=r@Matrix.Rotation(math.radians(v),3,channel[0])
            else: t["XYZ".index(channel[0])]=v
        result[name]=(r,t)
    return result

def validate_mapping(clip,rig,mapping):
    if not isinstance(mapping,dict) or not mapping:
        raise ValueError("Explicit source-to-target joint mapping required")
    if len(set(mapping.values()))!=len(mapping):
        raise ValueError("Target bone mapped more than once")
    root=next(iter(clip.joints))
    if root not in mapping: raise ValueError("Map source root")
    for src,dst in mapping.items():
        if src not in clip.joints or dst not in rig.pose.bones:
            raise ValueError("Unknown joint: "+str((src,dst)))
        pb=rig.pose.bones[dst]
        parent=clip.joints[src].parent
        if parent is not None and (parent not in mapping or not pb.parent
                                   or pb.parent.name!=mapping[parent]):
            raise ValueError("Mapped parent mismatch: "+src)
    return root

def retarget(clip,rig,mapping,*,scale=.01,axis="Y_UP",start=1,fps=None):
    """Bake FK to a native action; preserve target lengths and rest axes.

    Source offsets describe the source skeleton but do not scale target bones.
    Source/target must have corresponding anatomical rest directions after axis
    conversion. Root translation uses an explicit metres-per-unit scale.
    """
    if rig.type!="ARMATURE" or not math.isfinite(scale) or scale<=0:
        raise ValueError("Invalid rig or scale")
    if axis not in ("Y_UP","Z_UP"): raise ValueError("Unsupported source axes")
    C=Matrix.Rotation(math.pi/2,3,"X") if axis=="Y_UP" else Matrix.Identity(3)
    root=validate_mapping(clip,rig,mapping)
    scene=bpy.context.scene
    fps=1/clip.dt if fps is None else float(fps)
    if not math.isfinite(fps) or not 1<=fps<=240: raise ValueError("Invalid FPS")
    # Resampling is deliberately not implicit: one source sample retains its
    # original time as a fractional Blender frame when needed.
    scene.render.fps=round(fps)
    scene.render.fps_base=scene.render.fps/fps
    if rig.animation_data: rig.animation_data.action=None
    action=bpy.data.actions.new("Retargeted BVH")
    rig.animation_data_create().action=action
    previous={}
    for index in range(len(clip.frames)):
        f=start+index*clip.dt*fps
        values=channels_at(clip,index)
        for src,dst in mapping.items():
            pb=rig.pose.bones[dst]
            B=pb.bone.matrix_local.to_3x3().normalized()
            R,t=values[src]
            q=(B.inverted()@C@R@C.inverted()@B).to_quaternion()
            if src in previous and q.dot(previous[src])<0: q.negate()
            previous[src]=q.copy()
            pb.rotation_mode="QUATERNION"
            pb.rotation_quaternion=q
            pb.location=B.inverted()@(C@t*scale) if src==root else (0,0,0)
            pb.scale=(1,1,1)
            for channel in ("location","rotation_quaternion","scale"):
                pb.keyframe_insert(data_path=channel,frame=f,group=dst)
    scene.frame_start=math.floor(start)
    scene.frame_end=math.ceil(start+(len(clip.frames)-1)*clip.dt*fps-1e-8)
    scene.frame_set(scene.frame_start)
    return action

def contact_cleanup(rig,root_name,windows,*,max_shift=.20):
    """Translate root to keep explicit planted bone-head anchors fixed.

    windows: list of {bone,start,end} inclusive integer frame intervals.
    Uses mean world displacement for simultaneous contacts; reports residual
    instead of silently claiming incompatible contacts are solved. A root
    translation alone cannot solve independent two-foot limb IK.
    """
    if not math.isfinite(max_shift) or max_shift<=0: raise ValueError("Invalid correction limit")
    root=rig.pose.bones[root_name]
    if root.parent: raise ValueError("Cleanup requires top-level root")
    scene=bpy.context.scene
    if not windows: raise ValueError("Specify contact windows")
    validated=[]
    for w in windows:
        b=w["bone"]; a=w["start"]; z=w["end"]
        if b not in rig.pose.bones or type(a) is not int or type(z) is not int or not scene.frame_start<=a<=z<=scene.frame_end:
            raise ValueError("Invalid contact window")
        validated.append((b,a,z))
    samples={}
    for f in range(scene.frame_start,scene.frame_end+1):
        scene.frame_set(f)
        samples[f]={b:rig.matrix_world@rig.pose.bones[b].head for b,_,_ in validated}
    anchors=[samples[a][b] for b,a,z in validated]
    errors=[]
    shifts=[]
    basis=(rig.matrix_world.to_3x3()@root.bone.matrix_local.to_3x3()).inverted()
    for f in range(scene.frame_start,scene.frame_end+1):
        corrections=[anchor-samples[f][b] for (b,a,z),anchor in zip(validated,anchors) if a<=f<=z]
        if not corrections: continue
        shift=sum(corrections,Vector((0,0,0)))/len(corrections)
        if shift.length>max_shift: shift=shift.normalized()*max_shift
        scene.frame_set(f)
        root.location+=basis@shift
        root.keyframe_insert(data_path="location",frame=f,group=root_name)
        shifts.append(shift.length)
        errors.extend((c-shift).length for c in corrections)
    scene.frame_set(scene.frame_start)
    return {"max_shift_m":max(shifts,default=0),"max_residual_m":max(errors,default=0),
            "contact_samples":len(errors),"note":"Explicit contact windows; root-only correction."}
