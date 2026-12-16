"""Refined Blender-only runner: anatomical silhouette, cloth folds and physical motion.

No imported models, textures, motion files, or generative services.
Coordinates: -Y forward, Z up. Metres. Edit the native armature and meshes.
"""
import json
import math
import os
from pathlib import Path
import sys
import traceback
import bpy
from mathutils import Vector, Matrix

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from engine.geometry import mesh_object,sweep_tube
from engine.inspection import inspect_mesh,solid_pass

OUT=Path(os.environ["BLENDER_JOB_OUTPUT"])
report={"blender_version":bpy.app.version_string,"checks":{},
        "artistic_review":"pending independent review of actual images and motion"}

def check(name,ok,**metrics):
    report["checks"][name]=dict(passed=bool(ok),**metrics)
    if not ok: raise AssertionError(name)

def mat(name,color,rough=.45,metal=0,coat=0):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*color,1)
    p.inputs["Roughness"].default_value=rough
    p.inputs["Metallic"].default_value=metal
    p.inputs["Coat Weight"].default_value=coat
    return m

def fabric(name,color):
    m=mat(name,color,.68)
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Sheen Weight"].default_value=.24
    p.inputs["Sheen Roughness"].default_value=.65
    n=m.node_tree.nodes
    l=m.node_tree.links
    noise=n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value=225
    noise.inputs["Detail"].default_value=2
    bump=n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value=.23
    bump.inputs["Distance"].default_value=.00065
    ramp=n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color=tuple(c*.72 for c in color)+(1,)
    ramp.color_ramp.elements[1].color=tuple(min(1,c*1.12) for c in color)+(1,)
    l.new(noise.outputs["Fac"],ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"],p.inputs["Base Color"])
    l.new(noise.outputs["Fac"],bump.inputs["Height"])
    l.new(bump.outputs["Normal"],n.get("Principled BSDF").inputs["Normal"])
    return m

def loft(name,sections,sides=32,exponent=.8,sub=1):
    # Ring shapes: z, half width, half depth, centre x, centre y.
    cloth=name.startswith(("Continuous","Tailored","Hip garment","Backpack"))
    verts=[]
    for z,rx,ry,cx,cy in sections:
        for j in range(sides):
            a=2*math.pi*j/sides
            c,s=math.cos(a),math.sin(a)
            fold=1.
            if cloth:
                fold+=.018*math.sin(5*a+z*22)+.012*math.cos(3*a-z*37)
            verts.append((cx+rx*fold*math.copysign(abs(c)**exponent,c),
                          cy+ry*fold*math.copysign(abs(s)**exponent,s),z))
    faces=[(i*sides+j,i*sides+(j+1)%sides,(i+1)*sides+(j+1)%sides,(i+1)*sides+j)
           for i in range(len(sections)-1) for j in range(sides)]
    faces.extend((tuple(reversed(range(sides))),
                  tuple(range((len(sections)-1)*sides,len(sections)*sides))))
    obj=mesh_object(name,verts,faces)
    for p in obj.data.polygons: p.use_smooth=True
    if sub:
        m=obj.modifiers.new("Tailored surface","SUBSURF")
        m.levels=m.render_levels=sub
    return obj

def oval(name,center,radii):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=20)
    o=bpy.context.object
    o.name=name
    o.data.transform(Matrix.Translation(Vector(center))@Matrix.Diagonal((*radii,1)))
    for p in o.data.polygons: p.use_smooth=True
    return o

def attach(obj,rig,material,bone,second=None,joint=None,width=.1):
    obj.data.materials.append(material)
    obj.parent=rig
    g=obj.vertex_groups.new(name=bone)
    if second is None:
        g.add(list(range(len(obj.data.vertices))),1.,"REPLACE")
    else:
        h=obj.vertex_groups.new(name=second)
        for v in obj.data.vertices:
            t=max(0.,min(1.,(.5+(joint-v.co.z)/width)))
            t=t*t*(3-2*t)
            if t<1: g.add([v.index],1-t,"REPLACE")
            if t>0: h.add([v.index],t,"REPLACE")
    mod=obj.modifiers.new("Character skin","ARMATURE")
    mod.object=rig
    mod.use_deform_preserve_volume=True
    # Deform the cage before smoothing so elbow and knee bends remain smooth.
    if len(obj.modifiers)>1: obj.modifiers.move(len(obj.modifiers)-1,0)
    return obj

def add_compression_key(obj,cx,joint,width,amplitude,back):
    # Local corrective wrinkle on the compression side of the joint.
    obj.shape_key_add(name="Basis")
    key=obj.shape_key_add(name="Joint compression")
    for i,v in enumerate(obj.data.vertices):
        x,y,z=v.co
        window=math.exp(-((z-joint)/width)**2*3)
        side=max(0.,min(1.,(y if back else -y)/.045))
        wave=math.cos((z-joint)*math.pi/.027+.5*math.atan2(y,x-cx))
        key.data[i].co.y+=(1 if back else -1)*amplitude*window*side*wave

def skeleton():
    arm=bpy.data.armatures.new("Runner skeleton")
    rig=bpy.data.objects.new("Runner rig",arm)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active=rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    def bone(name,head,tail,parent=None):
        b=arm.edit_bones.new(name)
        b.head=head
        b.tail=tail
        if parent: b.parent=arm.edit_bones[parent]
        return b
    bone("root",(0,0,0),(0,0,.20))
    bone("pelvis",(0,0,1.0),(0,0,1.10),"root")
    bone("spine",(0,0,1.10),(0,0,1.51),"pelvis")
    bone("head",(0,0,1.51),(0,0,1.84),"spine")
    bone("pack",(0,.17,1.44),(0,.17,1.13),"spine")
    for suffix,side in (("L",-1),("R",1)):
        x=.127*side
        bone("thigh."+suffix,(x,0,1.),(x,0,.55),"pelvis")
        bone("shin."+suffix,(x,0,.55),(x,0,.15),"thigh."+suffix)
        bone("foot."+suffix,(x,0,.15),(x,-.24,.15),"shin."+suffix)
        x=.255*side
        bone("upper_arm."+suffix,(x,0,1.48),(x,0,1.19),"spine")
        bone("forearm."+suffix,(x,0,1.19),(x,0,.93),"upper_arm."+suffix)
        bone("hand."+suffix,(x,0,.93),(x,0,.81),"forearm."+suffix)
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.show_in_front=True
    for pb in rig.pose.bones: pb.rotation_mode="QUATERNION"
    return rig

def build():
    rig=skeleton()
    parts=[]
    orange=fabric("Burnt orange technical jacket",(.43,.085,.018))
    panel=fabric("Reinforced orange panels",(.28,.048,.014))
    navy=fabric("Midnight blue stretch trousers",(.018,.035,.062))
    teal=fabric("Petrol blue ripstop backpack",(.018,.102,.12))
    dark=mat("Graphite elastomer",(.025,.035,.045),.55)
    trim=mat("Warm ivory technical trim",(.77,.70,.51),.4)
    buckle=mat("Anodized aluminium",(.22,.28,.31),.3,.75)
    helmet=mat("Ivory helmet shell",(.74,.68,.54),.27,.05,.28)
    visor=mat("Smoked blue visor",(.025,.095,.14),.13,.52,.45)
    def add(o,m,b,**kw):
        parts.append(attach(o,rig,m,b,**kw))
        return o
    def ell(name,center,radii,m,b): return add(oval(name,center,radii),m,b)
    def band(name,path,r,m,b): return add(sweep_tube(name,path,r,12),m,b)
    add(loft("Tailored jacket torso",[(1.035,.17,.106,0,0),(1.065,.19,.12,0,0),
         (1.15,.176,.116,0,0),(1.30,.215,.125,0,-.005),
         (1.43,.249,.12,0,0),(1.49,.211,.105,0,0),(1.515,.12,.085,0,0)],sub=2),
        orange,"spine")
    add(loft("Hip garment",[(.89,.155,.095,0,0),(.93,.204,.12,0,0),
        (1.02,.20,.122,0,0),(1.09,.18,.108,0,0)],sub=2),navy,"pelvis")
    add(loft("Waistband",[(1.025,.193,.119,0,0),(1.04,.199,.124,0,0),
          (1.085,.193,.118,0,0),(1.095,.18,.106,0,0)]),dark,"pelvis")
    add(loft("High jacket collar",[(1.465,.105,.088,0,0),(1.49,.119,.097,0,0),
         (1.55,.101,.088,0,0),(1.57,.094,.081,0,0)]),dark,"spine")
    band("Jacket front zip",[(0,-.119,1.10),(0,-.126,1.24),(0,-.134,1.38),
         (0,-.107,1.49)],.006,trim,"spine")
    ell("Zipper pull",(.014,-.119,1.43),(.013,.009,.025),buckle,"spine")
    ell("Helmet shell",(0,0,1.706),(.161,.158,.183),helmet,"head")
    ell("Helmet lower face guard",(0,-.062,1.625),(.136,.129,.087),helmet,"head")
    ell("Visor gasket",(0,-.116,1.733),(.146,.068,.095),dark,"head")
    ell("Curved smoked visor",(0,-.132,1.737),(.139,.067,.079),visor,"head")
    for suffix,side in (("L",-1),("R",1)):
        x=side*.127
        # Continuous tapered cloth surface around the thigh and calf, with
        # extra rings around the knee and smooth two-bone weights.
        sections=[(.99,.103,.109,x,.012),(.95,.107,.108,x,.006),(.87,.101,.105,x,-.007),
            (.75,.088,.091,x,-.012),(.65,.073,.075,x,-.008),
            (.61,.071,.074,x,0),(.59,.076,.078,x,0),(.57,.072,.075,x,0),
            (.55,.074,.079,x,-.005),(.53,.072,.073,x,0),(.51,.076,.076,x,.006),
            (.49,.074,.074,x,.011),(.46,.077,.081,x,.018),(.39,.080,.087,x,.022),
            (.31,.071,.075,x,.017),(.25,.061,.060,x,.007),(.21,.064,.062,x,.004),
            (.19,.057,.055,x,0),(.17,.055,.052,x,0)]
        leg=add(loft("Continuous trouser leg "+suffix,list(reversed(sections)),sub=2),
            navy,"thigh."+suffix,second="shin."+suffix,joint=.55,width=.16)
        add_compression_key(leg,x,.55,.12,.011,back=True)
        band("Outer trouser seam "+suffix,[(x+side*.097,.002,.91),
             (x+side*.084,.002,.76),(x+side*.072,.008,.62)],.0035,trim,"thigh."+suffix)
        add(oval("Reinforced knee panel "+suffix,(x,-.059,.56),(.060,.022,.062)),
            dark,"thigh."+suffix,second="shin."+suffix,joint=.55,width=.16)
        # A shaped, low-profile shoe with an outsole and sculpted upper.
        add(loft("Rubber outsole "+suffix,[(.006,.079,.145,x,-.065),
            (.012,.090,.155,x,-.065),(.034,.09,.153,x,-.065),
            (.045,.079,.142,x,-.065)],exponent=.57),dark,"foot."+suffix)
        add(loft("Trail shoe upper "+suffix,[(.04,.08,.145,x,-.065),
            (.067,.086,.149,x,-.065),(.105,.078,.137,x,-.057),
            (.145,.063,.082,x,-.007),(.197,.055,.059,x,0),
            (.205,.05,.053,x,0)],exponent=.65),trim,"foot."+suffix)
        band("Shoe toe overlay "+suffix,[(x-.055,-.18,.075),(x,-.207,.076),
            (x+.055,-.18,.075)],.009,dark,"foot."+suffix)
        for j in range(3):
            yy=-.103+j*.026
            band("Lace "+suffix+str(j),[(x-.034,yy,.12+j*.013),(x+.034,yy,.12+j*.013)],
                 .005,dark,"foot."+suffix)
        x=.255*side
        sleeve=[(.94,.052,.050,x,0),(.98,.056,.054,x,0),(1.00,.060,.057,x,0),
            (1.05,.062,.065,x,-.006),(1.12,.062,.064,x,-.003),
            (1.15,.059,.061,x,0),(1.17,.065,.067,x,0),(1.19,.061,.064,x,.006),
            (1.21,.065,.066,x,.003),(1.24,.069,.073,x,-.004),
            (1.30,.074,.081,x,-.008),(1.37,.081,.083,x,-.006),
            (1.43,.092,.087,x,.003),(1.47,.083,.078,x,0),(1.49,.071,.069,x,0)]
        sleeve_obj=add(loft("Continuous jacket sleeve "+suffix,sleeve,sub=2),orange,
            "upper_arm."+suffix,second="forearm."+suffix,joint=1.19,width=.12)
        add_compression_key(sleeve_obj,x,1.19,.09,.008,back=False)
        ell("Shoulder reinforcement "+suffix,(x+side*.035,.007,1.422),(.056,.075,.065),panel,"upper_arm."+suffix)
        add(loft("Wrist cuff "+suffix,[(.91,.052,.05,x,0),(.925,.059,.055,x,0),
            (.965,.059,.055,x,0),(.975,.052,.049,x,0)]),dark,"forearm."+suffix)
        ell("Gloved palm "+suffix,(x,0,.882),(.044,.032,.054),dark,"hand."+suffix)
        for digit,length in enumerate((.057,.066,.062,.047)):
            xx=x+side*(digit-1.5)*.020
            ell("Glove finger "+suffix+str(digit),(xx,-.012,.845-length*.35),
                (.013,.018,length*.52),dark,"hand."+suffix)
        ell("Glove thumb "+suffix,(x-side*.040,-.027,.879),(.021,.022,.039),dark,"hand."+suffix)
        ell("Helmet ear module "+suffix,(side*.151,0,1.718),(.025,.056,.056),dark,"head")
        ell("Helmet accent disc "+suffix,(side*.169,0,1.718),(.010,.035,.035),orange,"head")
        # Backpack straps form a coherent load path over the shoulders.
        sx=side*.125
        strap=band("Padded shoulder strap "+suffix,[(sx,.19,1.43),(sx,.12,1.52),
            (sx,.025,1.545),(sx,-.10,1.47),(sx,-.135,1.34),
            (sx,-.13,1.19),(sx,-.075,1.10)],.019,teal,"spine")
        pg=strap.vertex_groups.new(name="pack")
        sg=strap.vertex_groups["spine"]
        for v in strap.data.vertices:
            t=max(0.,min(1.,(v.co.y-.07)/.10))
            if t>0:
                pg.add([v.index],t,"REPLACE")
                sg.add([v.index],1-t,"REPLACE")
        band("Jacket pocket zip "+suffix,[(side*.067,-.121,1.23),
             (side*.131,-.111,1.27)],.0045,dark,"spine")
        ell("Strap buckle "+suffix,(sx,-.146,1.29),(.030,.013,.038),buckle,"spine")
    add(loft("Backpack main soft shell",[(1.05,.13,.055,0,.205),
        (1.085,.178,.10,0,.222),(1.16,.193,.121,0,.235),(1.37,.192,.12,0,.231),
        (1.47,.166,.098,0,.214),(1.505,.122,.068,0,.195)],exponent=.62,sub=2),
        teal,"pack")
    add(loft("Backpack external pocket",[(1.10,.104,.03,0,.323),(1.135,.139,.049,0,.342),
        (1.25,.145,.057,0,.350),(1.31,.127,.038,0,.344)],exponent=.65,sub=2),
        dark,"pack")
    band("Pocket zipper",[(-.125,.365,1.27),(-.09,.396,1.295),(0,.407,1.302),
         (.09,.396,1.295),(.125,.365,1.27)],.006,trim,"pack")
    ell("Pocket zipper pull",(.10,.395,1.255),(.012,.009,.025),buckle,"pack")
    band("Backpack carry loop",[(-.052,.217,1.482),(-.05,.217,1.55),
        (0,.217,1.566),(.05,.217,1.55),(.052,.217,1.482)],.011,dark,"pack")
    for side in (-1,1):
        band("Backpack piping "+str(side),[(side*.143,.281,1.08),(side*.178,.29,1.15),
            (side*.178,.29,1.36),(side*.14,.26,1.47)],.007,trim,"pack")
    return rig,parts

# frame, root Y, hip Z, left ankle Y/Z, right ankle Y/Z, torso lean,
# upper/lower arm absolute angles for each side. Forward is -Y.
POSES=[
 (1,0,.96,-.08,.15,.08,.15,5, -8,12,12,27),
 (9,.06,.72,-.08,.15,.08,.15,32,-42,-15,-32,-8),
 (15,-.15,.94,-.08,.15,.08,.15,18,100,140,80,125),
 (25,-1.12,1.48,-1.45,.91,-.90,.95,12,85,110,58,105),
 (35,-2.04,.85,-2.17,.15,-1.94,.15,25,52,82,30,65),
 (40,-2.48,.40,-3.21,.15,-2.65,.15,-28,63,94,28,82),
 (58,-3.43,.39,-4.16,.15,-3.60,.15,-24,49,86,20,72),
 (65,-3.72,.66,-4.16,.15,-3.69,.27,20,30,68,-8,45),
 (73,-4.0,.96,-4.16,.15,-3.90,.15,4,-8,12,12,27)]
def pose_values(f):
    for a,b in zip(POSES,POSES[1:]):
        if f<=b[0]:
            t=(f-a[0])/(b[0]-a[0])
            # Translation during flight is linear; hip elevation is a
            # parabola across the complete flight, not ease-in at the apex.
            q=t*t*(3-2*t)
            values=[(1-q)*x+q*y for x,y in zip(a[1:],b[1:])]
            if 15<=f<=35:
                u=(f-15)/20
                values[0]=-.15+(-2.04+.15)*u
                T=(35-15)/24
                values[1]=.94+(.85-.94)*u+.5*9.81*T*T*u*(1-u)
                # Interpolate ankle offsets relative to the moving pelvis,
                # so intermediate targets remain inside the leg's reach.
                for k in (2,4):
                    values[k]=values[0]+(1-q)*(a[k+1]-a[1])+q*(b[k+1]-b[1])
                    values[k+1]=values[1]+(1-q)*(a[k+2]-a[2])+q*(b[k+2]-b[2])
            if 35<f<=40:
                values[0]=(1-t)*a[1]+t*b[1]
            if 40<f<=58:
                # Constant horizontal deceleration during the main slide.
                q=1.65*t-.65*t*t
                values[0]=(1-q)*a[1]+q*b[1]
                for k in (2,4):
                    values[k]=(1-q)*a[k+1]+q*b[k+1]
            return values
    return list(POSES[-1][1:])

def solve_leg(hip,ankle):
    d=ankle-hip
    distance=d.length
    if not .05001<distance<.84999:
        raise ValueError("Unreachable leg: "+str(distance))
    axis=d/distance
    along=(.45**2-.40**2+distance**2)/(2*distance)
    height=math.sqrt(max(0,.45**2-along**2))
    bend=Vector((0,axis.z,-axis.y)).normalized()
    return hip+along*axis+height*bend

def matrix_at(bone,head,direction):
    rest=bone.matrix_local
    rotation=(bone.tail_local-bone.head_local).normalized().rotation_difference(direction.normalized())
    m=(rotation.to_matrix()@rest.to_3x3()).to_4x4()
    m.translation=head
    return m

def animate(rig,scene,parts):
    scene.frame_start,scene.frame_end,scene.render.fps=1,73,24
    desired={}
    errors=[]
    pack_angle=0.
    pack_velocity=0.
    pack_samples=[]
    max_crease=0.
    for f in range(1,74):
        y,z,ly,lz,ry,rz,lean,la,lf,ra,rf=pose_values(f)
        d=Vector((0,-math.sin(math.radians(lean)),math.cos(math.radians(lean))))
        pelvis=Vector((0,y,z))
        def place(name,head,direction):
            pb=rig.pose.bones[name]
            m=matrix_at(pb.bone,head,direction)
            kwargs={}
            if pb.parent:
                kwargs=dict(parent_matrix=desired[pb.parent.name],
                            parent_matrix_local=pb.parent.bone.matrix_local)
            pb.matrix_basis=pb.bone.convert_local_to_pose(m,pb.bone.matrix_local,invert=True,**kwargs)
            desired[name]=m
            for prop in ("location","rotation_quaternion","scale"):
                pb.keyframe_insert(data_path=prop,frame=f,group=name)
        place("root",Vector((0,y,0)),Vector((0,0,1)))
        place("pelvis",pelvis,d)
        spine=pelvis+.10*d
        place("spine",spine,d)
        shoulder=spine+.41*d
        hdir=Vector((0,-math.sin(math.radians(lean*.45)),math.cos(math.radians(lean*.45))))
        place("head",shoulder,hdir)
        # Damped angular oscillator driven by fore/aft acceleration.
        # This is a bounded secondary motion approximation, not a cloth sim.
        dt=1/24
        ay=(pose_values(min(73,f+1))[0]-2*y+pose_values(max(1,f-1))[0])/dt**2
        target=max(-.105,min(.105,-.009*ay))
        pack_velocity+=(100*(target-pack_angle)-13*pack_velocity)*dt
        pack_angle=max(-.12,min(.12,pack_angle+pack_velocity*dt))
        pack_samples.append(pack_angle)
        pack_head=desired["spine"] @ rig.data.bones["spine"].matrix_local.inverted() @ rig.data.bones["pack"].head_local
        place("pack",pack_head,Matrix.Rotation(pack_angle,3,"X")@(-d))
        for suffix,side,ay,az,ua,fa in (("L",-1,ly,lz,la,lf),("R",1,ry,rz,ra,rf)):
            hip=pelvis+Vector((side*.127,0,0))
            ankle=Vector((side*.127,ay,az))
            knee=solve_leg(hip,ankle)
            place("thigh."+suffix,hip,knee-hip)
            place("shin."+suffix,knee,ankle-knee)
            place("foot."+suffix,ankle,Vector((0,-1,0)))
            start=shoulder-.03*d+Vector((side*.255,0,0))
            def arm_dir(a,spread):
                a,spread=math.radians(a),math.radians(spread)
                return Vector((side*math.sin(spread),-math.sin(a)*math.cos(spread),-math.cos(a)*math.cos(spread)))
            u=arm_dir(ua,13)
            v=arm_dir(fa,10)
            elbow=start+.29*u
            wrist=elbow+.26*v
            place("upper_arm."+suffix,start,u)
            place("forearm."+suffix,elbow,v)
            place("hand."+suffix,wrist,v)
            for prefix,bend in (("Continuous trouser leg ",(knee-hip).angle(ankle-knee)),
                                ("Continuous jacket sleeve ",u.angle(v))):
                key=bpy.data.objects[prefix+suffix].data.shape_keys.key_blocks["Joint compression"]
                key.value=min(1.,bend/math.radians(100))
                max_crease=max(max_crease,key.value)
                key.keyframe_insert(data_path="value",frame=f)
        scene.frame_set(f)
        bpy.context.view_layer.update()
        for suffix,target in (("L",(ly,lz)),("R",(ry,rz))):
            tail=rig.pose.bones["shin."+suffix].tail
            errors.append(math.hypot(tail.y-target[0],tail.z-target[1]))
    check("ankle_target_tracking",max(errors)<.0002,max_error_m=max(errors))
    check("secondary_motion_and_cloth",max_crease>.5 and max(abs(a) for a in pack_samples)>.005
          and max(abs(a) for a in pack_samples)<=.12001,
          max_cloth_compression=max_crease,peak_pack_pitch_degrees=math.degrees(max(abs(a) for a in pack_samples)))
    # Report actual posed pelvis samples, not just the input formula.
    hips=[]
    for f in range(16,35):
        scene.frame_set(f)
        hips.append(rig.pose.bones["pelvis"].head.z)
    g=[-(hips[i+1]-2*hips[i]+hips[i-1])*24**2 for i in range(1,len(hips)-1)]
    check("ballistic_hip_trajectory",max(abs(v-9.81) for v in g)<.04,
          mean_downward_acceleration_m_s2=sum(g)/len(g),
          note="Hip is a kinematic COM proxy; no force simulation.")
    distances=[]
    for f in range(40,59):
        scene.frame_set(f)
        distances.append(-rig.pose.bones["root"].head.y)
    speeds=[24*(b-a) for a,b in zip(distances,distances[1:])]
    check("slide_braking",min(speeds)>0 and all(b<a for a,b in zip(speeds,speeds[1:])),
          initial_speed_m_s=speeds[0],final_speed_m_s=speeds[-1],
          mean_deceleration_m_s2=(speeds[0]-speeds[-1])*24/(len(speeds)-1))
    scene.frame_set(49)
    thigh=rig.pose.bones["thigh.L"]
    shin=rig.pose.bones["shin.L"]
    flex=(thigh.tail-thigh.head).angle(shin.tail-shin.head)
    check("extended_slide_leg",flex<math.radians(55),knee_flex_degrees=math.degrees(flex))
    scene.frame_set(1)

def aim(obj,target):
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()

def light(name,position,target,power,size):
    data=bpy.data.lights.new(name,"AREA")
    data.energy=power
    data.shape="DISK"
    data.size=size
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    obj.location=position
    aim(obj,target)

def camera_at(camera,pos,target,lens):
    camera.location=pos
    aim(camera,target)
    camera.data.lens=lens

def render(scene,name,w,h,samples):
    scene.render.resolution_x=w
    scene.render.resolution_y=h
    scene.cycles.samples=samples
    scene.render.filepath=str(OUT/name)
    bpy.ops.render.render(write_still=True)
    check(name,(OUT/name).is_file() and (OUT/name).stat().st_size>1000)

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system="METRIC"
    rig,parts=build()
    # Validate every component in rest position and all vertex group weights.
    bad=[]
    max_weight_error=0.
    for o in parts:
        if not solid_pass(inspect_mesh(o)): bad.append(o.name)
        for v in o.data.vertices:
            max_weight_error=max(max_weight_error,abs(sum(g.weight for g in v.groups)-1))
    check("editable_skin_and_geometry",not bad and max_weight_error<1e-5,
          components=len(parts),bones=len(rig.data.bones),invalid=bad,max_weight_error=max_weight_error)
    animate(rig,scene,parts)
    min_z=1e9
    max_airborne=0.
    min_slide_hip=1e9
    # Sample actual evaluated deformed mesh, not only target coordinates.
    for f in range(1,74):
        scene.frame_set(f)
        deps=bpy.context.evaluated_depsgraph_get()
        lowest=1e9
        for o in parts:
            if not (o.name.startswith(("Trail shoe","Rubber outsole","Continuous trouser","Hip garment","Gloved palm","Glove finger","Glove thumb","Backpack","Padded shoulder strap"))):
                continue
            ev=o.evaluated_get(deps)
            me=ev.to_mesh()
            try:
                lowest=min(lowest,min((ev.matrix_world@v.co).z for v in me.vertices))
            finally: ev.to_mesh_clear()
        min_z=min(min_z,lowest)
        if 19<=f<=31: max_airborne=max(max_airborne,lowest)
        if 40<=f<=58: min_slide_hip=min(min_slide_hip,rig.pose.bones["pelvis"].head.z)
    check("motion_ground_and_jump",min_z>-.025 and max_airborne>.3 and min_slide_hip<.44,
          lowest_sampled_surface_m=min_z,max_airborne_clearance_m=max_airborne,slide_hip_height_m=min_slide_hip)
    scene.frame_set(1)
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.001))
    ground=bpy.context.object
    ground.data.materials.append(mat("Warm grey studio",(.18,.20,.21),.72))
    # Graphic lane marks give a readable sense of forward travel.
    for j in range(7):
        bpy.ops.mesh.primitive_cube_add(size=1,location=(.68,.2-j*.75,.001))
        o=bpy.context.object
        o.name="Track dash"
        o.scale=(.055,.37,.003)
        o.data.materials.append(mat("Lane marking "+str(j),(.42,.49,.51),.7))
    scene.world=bpy.data.worlds.new("Studio ambience")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.76,.85,1.,1)
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.35
    light("Large key",(3,-4,5),(0,-1.8,1),1300,4)
    light("Cool fill",(-4,-1,3),(0,-1.8,1),900,3)
    light("Rim light",(1,3,5),(0,-1.8,1),1700,3)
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
    camera_at(camera,(3.2,-5,2.35),(0,0,.96),78)
    render(scene,"character_front.png",720,850,40)
    camera_at(camera,(3.2,4.8,2.30),(0,0,.96),76)
    render(scene,"character_back.png",720,850,40)
    for f,name in ((9,"anticipation.png"),(25,"jump.png"),(49,"slide.png")):
        scene.frame_set(f)
        y=rig.pose.bones["root"].head.y
        camera_at(camera,(4.1,y-2.4,2.6),(0,y,.78 if f==49 else (.95 if f!=25 else 1.65)),62)
        render(scene,name,800,650,32)
    scene.frame_set(1)
    # Fixed wide camera lets the viewer judge horizontal travel and timing.
    camera_at(camera,(9.4,-3.6,3.8),(0,-2.05,1.15),54)
    scene.render.resolution_x,scene.render.resolution_y=720,480
    scene.cycles.samples=24
    scene.render.filepath="//render.png"
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"runner.blend"))
    scene.render.resolution_x,scene.render.resolution_y=640,426
    scene.cycles.samples=12
    scene.frame_step=1
    frames=OUT/"frames"
    frames.mkdir(exist_ok=True)
    scene.render.filepath=str(frames/"frame_")
    bpy.ops.render.render(animation=True)
    pngs=sorted(frames.glob("frame_*.png"))
    check("animation_frames",len(pngs)==73 and all(p.stat().st_size>1000 for p in pngs),
          frame_count=len(pngs),preview_fps=24,source_fps=24)

if __name__=="__main__":
    try:
        main()
        report["passed"]=True
    except Exception:
        report["passed"]=False
        report["error"]=traceback.format_exc()
        raise
    finally:
        (OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n")
