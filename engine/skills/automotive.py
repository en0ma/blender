"""Editable stylized concept coupe, wheel-well cuts and rolling animation.

Coordinates: X lateral, -Y forward, Z up. Dimensions are in Blender units.
This is a procedural concept model, not a Class-A surface or CAD vehicle.
"""
import math
import bpy
from mathutils import Vector
from engine.geometry import mesh_object,lathe
from engine.inspection import inspect_mesh,solid_pass
from engine.skills.robot import metal,cylinder
from engine.motion import motion_metrics,motion_gate

def shell(name,sections,sides=48,subdivision=2,power=.65):
    """Closed longitudinal loft of superellipse sections (y,width,bottom,top).
    Sections are ordered front to rear. Width is a half-width.
    """
    verts=[]
    for y,w,bottom,top in sections:
        for j in range(sides):
            a=2*math.pi*j/sides
            c,t=math.cos(a),math.sin(a)
            verts.append((w*math.copysign(abs(c)**power,c),y,
                          (top+bottom)/2+(top-bottom)/2*math.copysign(abs(t)**power,t)))
    n=len(sections)
    faces=[(i*sides+j,i*sides+(j+1)%sides,
            (i+1)*sides+(j+1)%sides,(i+1)*sides+j)
           for i in range(n-1) for j in range(sides)]
    faces.extend((tuple(reversed(range(sides))),tuple(range((n-1)*sides,n*sides))))
    obj=mesh_object(name,verts,faces)
    for p in obj.data.polygons:
        p.use_smooth=True
    if subdivision:
        mod=obj.modifiers.new("Continuous surface refinement","SUBSURF")
        mod.levels=mod.render_levels=subdivision
    return obj

def box(name,center,dimensions):
    x,y,z=center
    a,b,c=(d/2 for d in dimensions)
    verts=[(x+i*a,y+j*b,z+k*c) for i,j,k in
           ((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
            (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1))]
    return mesh_object(name,verts,[(0,3,2,1),(4,5,6,7),(0,1,5,4),
                                  (1,2,6,5),(2,3,7,6),(3,0,4,7)])

def build_car(scale=1.,paint_red=.12,paint_green=.32,paint_blue=.75):
    s=scale
    root=bpy.data.objects.new("Coupe motion root",None)
    bpy.context.collection.objects.link(root)
    parts=[]
    cutters=[]
    wheels=[]
    paint=metal("Metallic body enamel",(paint_red,paint_green,paint_blue),.55,.24)
    shader=paint.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Coat Weight"].default_value=.5
    shader.inputs["Coat Roughness"].default_value=.16
    glass=metal("Tinted glazing",(.025,.045,.065),.38,.13)
    rubber=metal("Tire rubber",(.025,.028,.032),.0,.72)
    alloy=metal("Machined wheel alloy",(.52,.57,.63),.85,.23)
    dark=metal("Graphite trim",(.025,.03,.04),.3,.36)
    red=metal("Rear lens",(.65,.012,.018),.2,.24)
    white=metal("Headlamp lens",(.8,.88,1.),.15,.2)
    for mat,color,strength in ((white,(.7,.85,1.),.5),(red,(.75,.01,.015),.3)):
        shader=mat.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Emission Color"].default_value=(*color,1)
        shader.inputs["Emission Strength"].default_value=strength
    def add(obj,mat,parent=root):
        obj.parent=parent
        obj.data.materials.append(mat)
        parts.append(obj)
        return obj
    def scaled_sections(sections):
        return [tuple(v*s for v in row) for row in sections]
    body=add(shell("Continuous coupe body",scaled_sections([
        (-2.12,.63,.30,.68),(-2.08,.78,.27,.74),(-1.87,.87,.23,.79),
        (-1.35,.98,.22,.91),(-.8,.94,.24,.86),(-.2,.89,.23,.81),
        (.55,.95,.23,.86),(1.30,1.0,.22,.94),(1.85,.91,.25,.86),
        (2.04,.79,.30,.79),(2.10,.69,.33,.72)])),paint)
    initial=inspect_mesh(body)["signed_volume"]
    # Wheel wells are side-specific cylinders; the central body stays intact.
    for side in (-1,1):
        for axle in (-1,1):
            cutter=cylinder("Wheel well cutter",.405*s,.80*s,(0,0,0),sides=64)
            cutter.parent=root
            cutter.rotation_euler.y=math.pi/2
            cutter.location=(side*.98*s,axle*1.31*s,.36*s)
            cutter.hide_render=True
            cutter.display_type="WIRE"
            mod=body.modifiers.new("Wheel arch %s %s"%(side,axle),"BOOLEAN")
            mod.operation="DIFFERENCE"
            mod.solver="EXACT"
            mod.object=cutter
            cutters.append(cutter)
    # Separate continuous canopy; opaque tint avoids unrealistic see-through interiors.
    canopy=add(shell("Continuous glass canopy",scaled_sections([
        (-.99,.51,.72,.82),(-.91,.62,.74,.91),(-.53,.69,.77,1.25),
        (-.18,.71,.79,1.39),(.30,.70,.79,1.40),(.64,.64,.79,1.23),
        (1.08,.49,.77,.89),(1.18,.36,.76,.83)]),power=.78),glass)
    # A narrow painted roof spine and dark front/rear aero pieces.
    add(shell("Painted roof spine",scaled_sections([
        (-.42,.13,1.18,1.29),(-.18,.18,1.28,1.405),
        (.28,.18,1.28,1.42),(.55,.12,1.16,1.30)]),power=.85),paint)
    def detail(name,center,dims,mat):
        obj=add(box(name,tuple(v*s for v in center),tuple(v*s for v in dims)),mat)
        bevel=obj.modifiers.new("Edge finish","BEVEL")
        bevel.width=min(dims)*.18*s
        bevel.segments=3
        return obj
    detail("Front splitter",(0,-1.94,.26),(1.57,.37,.07),dark)
    detail("Rear diffuser",(0,1.93,.29),(1.58,.28,.10),dark)
    detail("Front intake",(0,-2.09,.43),(.83,.10,.19),dark)
    for side in (-1,1):
        detail("Side sill "+str(side),(side*.87,0,.30),(.14,1.62,.12),dark)
        detail("Headlamp "+str(side),(side*.56,-2.02,.65),(.43,.15,.095),white)
        detail("Tail lamp "+str(side),(side*.54,2.04,.69),(.45,.12,.085),red)
        detail("Door mirror "+str(side),(side*.89,-.46,1.02),(.30,.16,.11),paint)
    # Wheel meshes use their own local Z axle. An oriented empty rotates them
    # as a group without baking the editable body or wheel geometry.
    radius=.36*s
    for side in (-1,1):
        for axle in (-1,1):
            pivot=bpy.data.objects.new("Wheel pivot %s %s"%(side,axle),None)
            bpy.context.collection.objects.link(pivot)
            pivot.parent=root
            pivot.location=(side*.90*s,axle*1.31*s,radius)
            pivot.rotation_euler.y=math.pi/2
            spin=bpy.data.objects.new("Wheel spin %s %s"%(side,axle),None)
            bpy.context.collection.objects.link(spin)
            spin.parent=pivot
            def wheel_lathe(name,profile,mat):
                return add(lathe(name,[(r*s,z*s) for r,z in profile],64),mat,spin)
            tire=wheel_lathe("Rounded tire",[(.24,-.12),(.31,-.12),(.35,-.095),
                       (.36,-.065),(.36,.065),(.35,.095),(.31,.12),(.24,.12)],rubber)
            for face in tire.data.polygons:
                face.use_smooth=True
            wheel_lathe("Alloy rim",[(.18,-.095),(.25,-.095),(.255,.095),(.18,.095)],alloy)
            add(cylinder("Brake rotor",.18*s,.025*s,(0,0,0),sides=48),dark,spin)
            add(cylinder("Wheel hub",.065*s,.21*s,(0,0,0),sides=32),alloy,spin)
            for j in range(5):
                a=2*math.pi*j/5
                spoke=add(box("Wheel spoke",(.135*s,0,side*.085*s),(.18*s,.046*s,.035*s)),alloy,spin)
                spoke.rotation_euler.z=a
            wheels.append({"pivot":pivot,"spin":spin,"tire":tire})
    bpy.context.view_layer.update()
    return dict(root=root,parts=parts,cutters=cutters,wheels=wheels,body=body,
                canopy=canopy,initial_volume=initial,radius=radius,scale=s)

def inspect_car(asset):
    s=asset["scale"]
    bpy.context.view_layer.update()
    parts={}
    for obj in asset["parts"]:
        m=inspect_mesh(obj)
        parts[obj.name]={"solid":solid_pass(m),"faces":m["faces"],
                         "material":bool(obj.data.materials and obj.data.materials[0].use_nodes)}
    body=inspect_mesh(asset["body"])
    centers=[w["pivot"].matrix_world.translation.copy() for w in asset["wheels"]]
    wheelbase=max(p.y for p in centers)-min(p.y for p in centers)
    track=max(p.x for p in centers)-min(p.x for p in centers)
    ground=max(abs(p.z-asset["radius"]) for p in centers)
    removed=asset["initial_volume"]-body["signed_volume"]
    return dict(parts=parts,wheel_count=len(centers),wheelbase=wheelbase,track=track,
                ground_error=ground,removed_volume=removed,
                body_quad_faces=sum(len(p.vertices)==4 for p in asset["body"].data.polygons),
                wheel_arch_modifiers=sum(m.type=="BOOLEAN" for m in asset["body"].modifiers),
                dimensions_pass=abs(wheelbase-2.62*s)<1e-5*s and
                abs(track-1.8*s)<1e-5*s and ground<1e-5*s)

def animate_car(asset,scene):
    s=asset["scale"]
    root=asset["root"]
    scene.frame_start,scene.frame_end,scene.render.fps=1,61,24
    for f in range(1,62):
        t=max(0.,min(1.,(f-7)/48))
        distance=1.2*s*(3*t*t-2*t*t*t)
        root.location.y=-distance
        root.keyframe_insert(data_path="location",frame=f,group="Vehicle travel")
        for wheel in asset["wheels"]:
            spin=wheel["spin"]
            spin.rotation_euler.z=distance/asset["radius"]
            spin.keyframe_insert(data_path="rotation_euler",index=2,frame=f,group="Rolling")
    samples=[]
    errors=[]
    for f in range(1,62):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        samples.append((f,tuple(root.matrix_world.translation)))
        distance=-root.location.y
        for wheel in asset["wheels"]:
            errors.append(abs(wheel["spin"].rotation_euler.z*asset["radius"]-distance))
    m=motion_metrics(samples,24,((1,7),(55,61)))
    defects=motion_gate(m,max_speed=2*s,max_acceleration=5*s,max_contact_drift=.001*s)
    return dict(max_rolling_error=max(errors),motion=m,defects=defects,
                travel=-root.location.y)
