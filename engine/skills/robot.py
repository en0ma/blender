"""Parameterized industrial-style two-axis manipulator with rigid skinning.

The visible assembly is built in a shared rest coordinate system. Moving
components are assigned to native armature bones with unit rigid weights.
This is a stylized articulated asset, not a CAD-certified industrial robot.
"""
import math
import bpy
from mathutils import Vector
from engine.geometry import mesh_object,lathe
from engine.inspection import inspect_mesh,solid_pass
from engine.skills.rigging import create_two_link,solve_planar,pose_fk,world_tail
from engine.motion import motion_metrics,motion_gate

def metal(name,color,metallic,roughness):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    node=mat.node_tree.nodes.get("Principled BSDF")
    node.inputs["Base Color"].default_value=(*color,1)
    node.inputs["Metallic"].default_value=metallic
    node.inputs["Roughness"].default_value=roughness
    return mat

def cylinder(name,radius,depth,center,axis="Z",sides=48):
    verts=[]
    for z in (-depth/2,depth/2):
        for j in range(sides):
            a=2*math.pi*j/sides
            x,y=radius*math.cos(a),radius*math.sin(a)
            p=(x,y,z) if axis=="Z" else (x,z,-y)
            verts.append(tuple(Vector(p)+Vector(center)))
    faces=[(j,(j+1)%sides,(j+1)%sides+sides,j+sides) for j in range(sides)]
    faces.extend((tuple(reversed(range(sides))),tuple(range(sides,2*sides))))
    obj=mesh_object(name,verts,faces)
    for p in obj.data.polygons:
        p.use_smooth=len(p.vertices)==4
    return obj

def housing(name,start,end,width,depth,center_x=0,center_z=0):
    # Four octagonal sections form a continuous, chamfered link housing.
    verts=[]
    for y,f in ((start,.72),(start+(end-start)*.12,1),
                (end-(end-start)*.12,.88),(end,.65)):
        w,d=width*f/2,depth*f/2
        for x,z in ((-.7*w,-d),(.7*w,-d),(w,-.7*d),(w,.7*d),
                    (.7*w,d),(-.7*w,d),(-w,.7*d),(-w,-.7*d)):
            verts.append((x+center_x,y,z+center_z))
    faces=[(i*8+j,i*8+(j+1)%8,(i+1)*8+(j+1)%8,(i+1)*8+j)
           for i in range(3) for j in range(8)]
    faces.extend((tuple(reversed(range(8))),tuple(range(24,32))))
    return mesh_object(name,verts,faces)

def build_robot(scale=1.,accent=.8):
    """Return an editable assembly, rig and tool marker for validation."""
    if not .7<=scale<=1.4 or not .15<=accent<=1:
        raise ValueError("Robot parameters out of bounds")
    s=scale
    lengths=(1.15*s,.95*s)
    a,b=lengths
    rig=create_two_link("Robot armature",lengths)
    rig.location=(0,0,.55*s)
    rig.rotation_euler.x=math.pi/2
    root=rig.location.copy()
    paint=metal("Safety orange enamel",(accent,.105,.025),.35,.3)
    steel=metal("Machined steel",(.43,.47,.52),.85,.25)
    dark=metal("Graphite composite",(.032,.043,.055),.2,.4)
    trim=metal("Brushed dark alloy",(.12,.15,.19),.75,.32)
    parts=[]
    def add(obj,mat,bone=None,bevel=0.):
        obj.data.materials.append(mat)
        if bone:
            obj.parent=rig
            group=obj.vertex_groups.new(name=bone)
            group.add(list(range(len(obj.data.vertices))),1.,"REPLACE")
            mod=obj.modifiers.new("Rigid skeletal attachment","ARMATURE")
            mod.object=rig
        if bevel:
            mod=obj.modifiers.new("Machined edge radius","BEVEL")
            mod.width=bevel*s
            mod.segments=2
        parts.append(obj)
        return obj
    add(cylinder("Pedestal foundation",.54*s,.12*s,(0,0,.06*s)),dark,bevel=.018)
    add(cylinder("Pedestal plinth",.44*s,.22*s,(0,0,.23*s)),paint,bevel=.025)
    add(lathe("Pedestal bearing",[(.20*s,.33*s),(.41*s,.33*s),(.41*s,.44*s),(.20*s,.44*s)],64),steel)
    add(cylinder("Shoulder support",.27*s,.20*s,(0,0,.47*s)),trim,bevel=.02)
    for j in range(8):
        t=2*math.pi*j/8
        add(cylinder("Foundation hex bolt %02d"%j,.035*s,.045*s,
                     (.47*s*math.cos(t),.47*s*math.sin(t),.135*s),sides=6),steel,bevel=.003)
    # Shoulder's joint axis is local Z, and all moving geometry is in rig space.
    add(cylinder("Shoulder motor",.26*s,.45*s,(0,0,0)),dark,"upper",.015)
    add(housing("Upper arm cast shell",.12*s,a-.10*s,.35*s,.29*s),paint,"upper",.016)
    add(housing("Upper arm structural inset",.26*s,a-.24*s,.19*s,.045*s,
                center_z=.158*s),trim,"upper",.008)
    add(cylinder("Elbow drive",.205*s,.39*s,(0,a,0)),dark,"upper",.014)
    add(housing("Forearm cast shell",a+.10*s,a+b-.10*s,.28*s,.23*s),paint,"lower",.014)
    add(housing("Forearm structural inset",a+.20*s,a+b-.19*s,.15*s,.04*s,
                center_z=.126*s),trim,"lower",.006)
    for center,r,depth,bone,prefix in ((0,.26,.45,"upper","Shoulder"),(a,.205,.39,"lower","Elbow")):
        for side in (-1,1):
            z=side*(depth/2+.026)*s
            add(cylinder(prefix+" hub "+str(side),r*.74*s,.065*s,(0,center,z)),steel,bone,.006)
            for j in range(4):
                t=j*math.pi/2
                add(cylinder(prefix+" fastener "+str(side)+"-"+str(j),.022*s,.022*s,
                             (r*.48*s*math.cos(t),center+r*.48*s*math.sin(t),
                              side*(depth/2+.066)*s),sides=6),dark,bone,.002)
    add(cylinder("Wrist tool flange",.15*s,.12*s,(0,a+b-.045*s,0),axis="Y"),steel,"lower",.008)
    add(housing("Gripper palm",a+b-.01*s,a+b+.11*s,.24*s,.18*s),dark,"lower",.006)
    for side in (-1,1):
        add(housing("Gripper jaw "+str(side),a+b+.10*s,a+b+.29*s,.075*s,.12*s,
                    center_x=side*.093*s),steel,"lower",.004)
        add(housing("Grip pad "+str(side),a+b+.16*s,a+b+.28*s,.03*s,.10*s,
                    center_x=side*.047*s),dark,"lower",.002)
    # Independent un-beveled marker: centroid coincides with the distal bone tail.
    marker=add(cylinder("Tool center reference",.035*s,.025*s,(0,a+b,0),sides=16),
               steel,"lower")
    marker.hide_render=True
    return {"rig":rig,"parts":parts,"marker":marker,"lengths":lengths,"root":root,"scale":s}

def marker_center(marker):
    bpy.context.view_layer.update()
    ev=marker.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=ev.to_mesh()
    try:
        return sum((ev.matrix_world@v.co for v in mesh.vertices),Vector((0,0,0)))/len(mesh.vertices)
    finally:
        ev.to_mesh_clear()

def target_at(frame,s):
    # Hold, transfer, hold. Smoothstep gives zero endpoint velocity.
    t=max(0.,min(1.,(frame-13)/36))
    q=t*t*(3-2*t)
    return Vector((s*(-.65+1.35*q),s*(1.57-.16*q+.16*math.sin(math.pi*t)**2),0))

def animate_robot(asset,scene):
    rig=asset["rig"]
    lengths=asset["lengths"]
    s=asset["scale"]
    scene.frame_start,scene.frame_end,scene.render.fps=1,61,24
    previous=None
    for f in range(1,62):
        local=target_at(f,s)
        angles=solve_planar(local.xy,lengths,bend=1)
        if previous is not None:
            angles=tuple(p+math.remainder(v-p,2*math.pi) for p,v in zip(previous,angles))
        pose_fk(rig,angles,f)
        previous=angles
    samples=[]
    tracking=[]
    alignment=[]
    length_errors=[]
    joint_angles=[]
    for f in range(1,62):
        scene.frame_set(f)
        tail=world_tail(rig)
        expected=rig.matrix_world@target_at(f,s)
        samples.append((f,tuple(tail)))
        tracking.append((tail-expected).length)
        alignment.append((marker_center(asset["marker"])-tail).length)
        joint_angles.append(tuple(rig.pose.bones[n].rotation_euler.z for n in ("upper","lower")))
        for n,length in zip(("upper","lower"),lengths):
            bone=rig.pose.bones[n]
            length_errors.append(abs((bone.tail-bone.head).length-length))
    motion=motion_metrics(samples,24,((1,13),(49,61)))
    defects=motion_gate(motion,max_speed=3*s,max_acceleration=20*s,max_contact_drift=.001*s)
    return {"max_tracking_error":max(tracking),"max_marker_error":max(alignment),
            "max_bone_length_error":max(length_errors),
            "joint_angle_ranges":[[min(v[i] for v in joint_angles),max(v[i] for v in joint_angles)] for i in (0,1)],
            "motion":motion,"defects":defects}

def inspect_robot(asset):
    """Per-component solid topology and material assignment, not collision QA."""
    results={}
    for obj in asset["parts"]:
        m=inspect_mesh(obj)
        results[obj.name]={"solid":solid_pass(m),"faces":m["faces"],
                           "material":bool(obj.data.materials and obj.data.materials[0].use_nodes)}
    return results
