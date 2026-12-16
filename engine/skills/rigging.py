"""Editable planar two-link rigs, native IK and normalized procedural skinning."""
import math
import bpy
from mathutils import Vector
from engine.geometry import mesh_object


def create_two_link(name, lengths=(1.,1.)):
    lengths=tuple(float(x) for x in lengths)
    if len(lengths)!=2 or any(not math.isfinite(x) or x<=0 for x in lengths):
        raise ValueError("Expected two positive finite bone lengths")
    data=bpy.data.armatures.new(name+" skeleton")
    rig=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(rig)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        upper=data.edit_bones.new("upper")
        upper.head=(0,0,0)
        upper.tail=(0,lengths[0],0)
        lower=data.edit_bones.new("lower")
        lower.head=upper.tail
        lower.tail=(0,sum(lengths),0)
        lower.parent=upper
        lower.use_connect=True
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    for bone in rig.pose.bones:
        bone.rotation_mode="XYZ"
        bone.lock_ik_x=True
        bone.lock_ik_y=True
        bone.ik_stretch=0.
    rig.show_in_front=True
    return rig


def solve_planar(target, lengths=(1.,1.), bend=1):
    """Return local Z rotations for a rest chain along +Y; reject unreachable goals."""
    x,y=map(float,target)
    a,b=map(float,lengths)
    if not all(math.isfinite(v) for v in (x,y,a,b)) or min(a,b)<=0 or bend not in (-1,1):
        raise ValueError("Invalid IK inputs")
    r=math.hypot(x,y)
    if r<1e-9 or r> a+b+1e-8 or r<abs(a-b)-1e-8:
        raise ValueError("Unreachable or singular target")
    c=max(-1.,min(1.,(r*r-a*a-b*b)/(2*a*b)))
    elbow=bend*math.acos(c)
    shoulder=math.atan2(y,x)-math.atan2(b*math.sin(elbow),a+b*math.cos(elbow))
    return shoulder-math.pi/2,elbow


def pose_fk(rig, angles, frame=None):
    for name,angle in zip(("upper","lower"),angles):
        p=rig.pose.bones[name]
        p.rotation_euler=(0,0,float(angle))
        if frame is not None:
            p.keyframe_insert(data_path="rotation_euler",frame=frame,group=name)
    bpy.context.view_layer.update()


def native_ik(rig, target):
    con=rig.pose.bones["lower"].constraints.new("IK")
    con.name="Two-link native IK"
    con.target=target
    con.chain_count=2
    con.use_tail=True
    con.use_stretch=False
    con.iterations=128
    return con


def skin_tube(rig, lengths=(1.,1.), radius=.12, sides=24, rings=41):
    """Closed deformable sleeve. Linear blend weights across elbow transition."""
    a,b=map(float,lengths)
    if min(a,b,radius)<=0 or sides<8 or rings<5:
        raise ValueError("Invalid sleeve settings")
    verts=[]
    weights=[]
    for i in range(rings):
        y=(a+b)*i/(rings-1)
        # Smooth tapered silhouette with a fuller elbow region.
        r=radius*(.78+.22*math.sin(math.pi*i/(rings-1)))
        for j in range(sides):
            t=2*math.pi*j/sides
            verts.append((r*math.cos(t),y,r*math.sin(t)))
            w=max(0.,min(1.,(y-(a-.24*min(a,b)))/(.48*min(a,b))))
            w=w*w*(3-2*w)
            weights.append(w)
    faces=[(i*sides+j,i*sides+(j+1)%sides,(i+1)*sides+(j+1)%sides,(i+1)*sides+j)
           for i in range(rings-1) for j in range(sides)]
    faces.extend((tuple(reversed(range(sides))),tuple(range((rings-1)*sides,rings*sides))))
    obj=mesh_object(rig.name+" skin",verts,faces)
    upper=obj.vertex_groups.new(name="upper")
    lower=obj.vertex_groups.new(name="lower")
    for i,w in enumerate(weights):
        if w<1: upper.add([i],1-w,"REPLACE")
        if w>0: lower.add([i],w,"REPLACE")
    obj.parent=rig
    mod=obj.modifiers.new("Skeletal deformation","ARMATURE")
    mod.object=rig
    mod.use_deform_preserve_volume=True
    for poly in obj.data.polygons:
        poly.use_smooth=True
    return obj


def weight_metrics(obj):
    deform_groups={g.index for g in obj.vertex_groups if g.name in ("upper","lower")}
    totals=[sum(g.weight for g in v.groups if g.group in deform_groups) for v in obj.data.vertices]
    return {"vertices":len(totals),"unweighted":sum(t<1e-8 for t in totals),
            "max_normalization_error":max((abs(t-1) for t in totals),default=1.)}


def world_tail(rig, bone="lower"):
    bpy.context.view_layer.update()
    ev=rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return ev.matrix_world @ ev.pose.bones[bone].tail


def skin_end_center(obj, sides=24):
    """World center of the last ring of a sleeve made by skin_tube."""
    bpy.context.view_layer.update()
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=ev.to_mesh()
    try:
        points=[ev.matrix_world @ v.co for v in list(mesh.vertices)[-sides:]]
        return sum(points,Vector((0,0,0)))/len(points)
    finally:
        ev.to_mesh_clear()
