"""Anatomical foundation V2: targeted facial, shoulder and hand sculpt revision.

A-pose adult masculine athletic character, 1.82 m design height, neutral
non-explicit anatomical study. No downloaded models, textures, or scan data.
The connected voxel sculpt is a high-resolution source, NOT game topology.
"""
import json
import math
import os
from pathlib import Path
import sys
import traceback
import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from engine.geometry import mesh_object
from engine.inspection import inspect_mesh,solid_pass

OUT=Path(os.environ["BLENDER_JOB_OUTPUT"])
report={"design":"Orbital construction study: recessed globes and annular eyelids",
        "units":"metres","visual_approval":"pending human visual review","checks":{}}
def check(name,ok,**data):
    report["checks"][name]=dict(passed=bool(ok),**data)
    # Preserve visual evidence even if an anatomical quality gate fails.
    # Rendering errors still raise immediately in Blender.

def gauss(x,s): return math.exp(-.5*(x/s)**2)

class HorizontalProfile(list):
    """Cross sections explicitly measured in horizontal anatomical planes."""


def rings(name,sections,detail=None,sides=64,steps=5):
    """Variable cross-section sculpt, continuous asymmetric surface.

    Each section: center, lateral radius, anterior depth, posterior depth.
    Use a stable frame from the local tangent and global anterior axis.
    Interpolate authored profiles densely to preserve shaped transitions.
    """
    horizontal=isinstance(sections,HorizontalProfile)
    sections=[(Vector(c),w,f,b) for c,w,f,b in sections]
    dense=[]
    # Catmull-Rom interpolation of measured landmarks, with end duplication.
    for i in range(len(sections)-1):
        a,b,c,d=[sections[max(0,min(len(sections)-1,j))] for j in (i-1,i,i+1,i+2)]
        for k in range(steps):
            t=k/steps
            def interp(p,q,r,s):
                return .5*((2*q)+(-p+r)*t+(2*p-5*q+4*r-s)*t*t+(-p+3*q-3*r+s)*t*t*t)
            center=interp(a[0],b[0],c[0],d[0])
            dense.append((center,*[max(.002,interp(a[j],b[j],c[j],d[j])) for j in (1,2,3)]))
    dense.append(sections[-1])
    verts=[]
    for i,(center,w,front,back) in enumerate(dense):
        if horizontal:
            forward=Vector((0,-1,0))
            lateral=Vector((1,0,0))
        else:
            tangent=(dense[min(i+1,len(dense)-1)][0]-dense[max(i-1,0)][0]).normalized()
            forward=Vector((0,-1,0))
            forward=(forward-tangent*forward.dot(tangent)).normalized()
            lateral=forward.cross(tangent).normalized()
        for j in range(sides):
            a=2*math.pi*j/sides
            cs,sn=math.cos(a),math.sin(a)
            # side is symmetrical across the local sagittal plane;
            # front/back are separately authored.
            v=center+lateral*w*cs+forward*(front if sn>=0 else back)*sn
            if detail: v+=detail(v,center,forward,lateral,a)
            verts.append(tuple(v))
    faces=[]
    for i in range(len(dense)-1):
        for j in range(sides):
            a=i*sides+j
            b=i*sides+(j+1)%sides
            faces.append((a,b,b+sides,a+sides))
    faces.extend((tuple(reversed(range(sides))),
                  tuple(range((len(dense)-1)*sides,len(dense)*sides))))
    return mesh_object(name,verts,faces)

def zsections(values):
    return HorizontalProfile([((x,y,z),w,f,b) for z,x,y,w,f,b in values])

def ellipsoid(name,center,radii,segments=40):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments,ring_count=24,location=center)
    o=bpy.context.object
    o.name=name
    o.scale=radii
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    return o

def torso_detail(v,c,forward,lateral,a):
    x,y,z=v
    ax=abs(x)
    f=max(0,math.sin(a))
    back=max(0,-math.sin(a))
    # Broader chest plane, defined lower pectoral edge, clavicular transition,
    # subtle abdominal wall and scapular / latissimus forms. Avoid isolated
    # muscle spheres; all relief lives on the same continuous surface.
    pec=.028*gauss(ax-.102,.073)*gauss(z-(1.394+.11*(ax-.10)),.050)
    lower=-.008*gauss(ax-.100,.060)*gauss(z-(1.333+.14*(ax-.10)),.014)
    stern=-.007*gauss(x,.018)*gauss(z-1.398,.071)
    clavicle=.007*gauss(ax-.105,.079)*gauss(z-(1.462-.12*(ax-.10)),.012)
    sternal_notch=-.006*gauss(x,.018)*gauss(z-1.487,.015)
    rectus=sum(.0055*gauss(ax-.048,.031)*gauss(z-q,.026) for q in (1.18,1.235,1.29))
    linea=-.0045*gauss(x,.013)*gauss(z-1.23,.10)
    oblique=.010*gauss(ax-.126,.043)*gauss(z-1.17,.078)
    rib=.009*gauss(ax-.148,.040)*gauss(z-1.30,.065)
    scap=.019*gauss(ax-.106,.067)*gauss(z-1.408,.069)
    lats=.018*gauss(ax-.140,.050)*gauss(z-1.29,.10)
    erector=.012*gauss(ax-.039,.026)*gauss(z-1.25,.14)
    lumbar=-.006*gauss(x,.017)*gauss(z-1.23,.14)
    trap=.013*gauss(ax-.061,.058)*gauss(z-1.485,.043)
    return forward*(f*(pec+lower+stern+clavicle+sternal_notch+rectus+linea+oblique+rib)
                    -back*(scap+lats+erector+lumbar+trap))

def head_detail(v,c,forward,lateral,a):
    x,y,z=v
    ax=abs(x)
    f=max(0,math.sin(a))**2
    # Face is a continuous anatomical surface, not separate facial blobs.
    brow=.010*gauss(ax-.041,.025)*gauss(z-1.709,.012)
    orbit=-.009*gauss(ax-.039,.024)*gauss(z-1.689,.017)
    cheek=.012*gauss(ax-.055,.023)*gauss(z-1.661,.021)
    temple=-.006*gauss(ax-.082,.016)*gauss(z-1.706,.032)
    bridge=.021*gauss(x,.012)*gauss(z-1.681,.029)
    tip=.030*gauss(x,.016)*gauss(z-1.649,.011)
    ala=.009*gauss(ax-.017,.007)*gauss(z-1.642,.007)
    nostril=-.006*gauss(ax-.013,.005)*gauss(z-1.638,.0035)
    philtrum=-.005*gauss(x,.007)*gauss(z-1.628,.008)
    muzzle=.007*gauss(x,.032)*gauss(z-1.620,.015)
    # Closed mouth with tapered corners and Cupid's bow rather than a flat
    # horizontal cylinder. Clay sculpt only, no painted makeup or texture.
    line=1.617+.0018*gauss(ax-.010,.006)-.0015*gauss(ax-.029,.006)
    lipmask=gauss(x,.023)
    upperlip=.0065*lipmask*gauss(z-line-.004,.0038)
    lowerlip=.0080*lipmask*gauss(z-line+.005,.0050)
    mouth=-.0055*lipmask*gauss(z-line,.0020)
    chin=.010*gauss(x,.032)*gauss(z-1.586,.013)
    vdelta=forward*f*(brow+orbit+cheek+temple+bridge+tip+ala+nostril+philtrum+
                      muzzle+upperlip+lowerlip+mouth+chin)
    # Sculpt the eyelid aperture relative to a spherical eye. A narrow
    # almond depression exposes only a cap of the recessed eyeball.
    if f>.25 and abs(ax-.039)<.023 and abs(z-1.689)<.021:
        u=(ax-.039)/.014
        zmid=1.689+.002*u
        aperture=max(0.,1-u*u)**.70
        upper=.0055*aperture
        lower=.0036*aperture
        dz=z-zmid
        # Front depth of a 12.5mm globe centered at y=-.056.
        sphere=.056+math.sqrt(max(0.,.0125**2-(ax-.039)**2-(z-1.689)**2))
        mask=gauss(ax-.039,.019)*gauss(dz,.013)
        # Surrounding lid overlaps globe; the interior sits behind it.
        inside=gauss(ax-.039,.0095)*gauss(dz,.0028)
        lid=.0035*gauss(dz-upper,.0032)+.0025*gauss(dz+lower,.0030)
        target=sphere+.0025+lid-.0105*inside
        current=-v.y+vdelta.dot(forward)
        vdelta+=forward*((target-current)*min(1.,mask*1.22))
    return vdelta

def local_polish(obj,name,weight,iterations,factor=.6):
    group=obj.vertex_groups.new(name=name)
    # Sparse weighted modifier, confined to specific blend junctions.
    buckets={}
    for v in obj.data.vertices:
        w=round(max(0.,min(1.,weight(v.co)))*20)/20
        if w>0: buckets.setdefault(w,[]).append(v.index)
    for w,ids in buckets.items(): group.add(ids,w,"REPLACE")
    mod=obj.modifiers.new(name,"SMOOTH")
    mod.vertex_group=group.name
    mod.factor=factor; mod.iterations=iterations
    bpy.ops.object.modifier_apply(modifier=mod.name)
    # Applying a modifier can invalidate the original RNA group handle.
    remaining=obj.vertex_groups.get(name)
    if remaining is not None: obj.vertex_groups.remove(remaining)

def make_body():
    pieces=[]
    def add(o): pieces.append(o); return o
    # Pelvis, waist, rib cage, shoulder girdle and neck in one profile.
    # Non-explicit pelvic surface; covered by a fitted study garment.
    add(rings("Torso and neck",zsections([
       (.858,0,.010,.060,.050,.060),
       (.885,0,.010,.115,.073,.095),
       (.930,0,.014,.159,.089,.119),
       (.985,0,.012,.177,.102,.120),
       (1.045,0,.010,.163,.100,.112),
       (1.105,0,.005,.143,.092,.100),
       (1.165,0,.000,.151,.103,.111),
       (1.235,0,-.002,.164,.110,.118),
       (1.305,0,.000,.184,.117,.128),
       (1.370,0,.003,.207,.118,.132),
       (1.425,0,.007,.216,.108,.119),
       (1.465,0,.011,.185,.090,.103),
       (1.487,0,.013,.140,.076,.088),
       (1.500,0,.014,.110,.069,.080),
       (1.530,0,.016,.070,.059,.071),
       (1.560,0,.015,.063,.055,.062),
       (1.600,0,.010,.066,.057,.066)]),torso_detail))
    # Explicit facial surface cage: horizontal landmark rows, with authored
    # anterior depths at lateral fractions of the skull width.
    # Subdivision interpolates the planes; no Gaussian facial displacement.
    rows=[
      (1.553,.048,.047,[.055,.054,.050,.035,.0]),
      (1.570,.055,.052,[.080,.077,.067,.044,.0]),
      (1.585,.068,.059,[.086,.084,.073,.050,.0]),
      (1.600,.077,.070,[.078,.078,.073,.053,.0]),
      (1.611,.080,.076,[.086,.085,.076,.054,.0]),
      (1.617,.081,.079,[.079,.081,.074,.054,.0]),
      (1.624,.082,.082,[.086,.085,.075,.055,.0]),
      (1.636,.083,.086,[.079,.080,.073,.057,.0]),
      (1.646,.085,.090,[.111,.095,.075,.059,.0]),
      (1.655,.087,.093,[.108,.086,.077,.060,.0]),
      (1.670,.087,.096,[.096,.077,.080,.060,.0]),
      (1.683,.086,.097,[.089,.073,.066,.055,.0]),
      (1.694,.086,.097,[.084,.073,.066,.055,.0]),
      (1.706,.088,.097,[.083,.080,.079,.061,.0]),
      (1.720,.089,.096,[.081,.080,.075,.060,.0]),
      (1.745,.088,.091,[.078,.075,.069,.052,.0]),
      (1.775,.080,.082,[.067,.065,.058,.045,.0]),
      (1.800,.060,.065,[.045,.044,.039,.030,.0]),
      (1.815,.029,.035,[.020,.019,.017,.012,.0]),
      (1.820,.004,.004,[.004,.003,.002,.001,.0])]
    verts=[]; faces=[]; n=64
    for height,width,back,depth in rows:
        for j in range(n):
            angle=2*math.pi*j/n
            x=width*math.cos(angle)
            if math.sin(angle)>=0:
                u=min(4.,abs(x)/width*4)
                k=min(3,int(u)); t=u-k
                y=-(depth[k]*(1-t)+depth[k+1]*t)
            else: y=-back*math.sin(angle)
            verts.append((x,y,height))
    for i in range(len(rows)-1):
        for j in range(n):
            faces.append((i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j))
    faces.extend((tuple(reversed(range(n))),tuple(range((len(rows)-1)*n,len(rows)*n))))
    head=add(mesh_object("Facial landmark cage",verts,faces))
    bpy.context.view_layer.objects.active=head
    mod=head.modifiers.new("Facial plane subdivision","SUBSURF");mod.levels=2
    bpy.ops.object.modifier_apply(modifier=mod.name)
    for sign in (-1,1):
        # Ear shell is anchored into the skull. Raised helix and antihelix
        # follow an authored cartilage path rather than disconnected spheres.
        add(ellipsoid("Ear shell",(.081*sign,.012,1.676),(.019,.024,.039)))
        for name,path,radius in [
          ("Helix",[(.090,-.005,1.650),(.099,-.009,1.670),(.100,-.004,1.696),(.094,.009,1.709),(.089,.025,1.699),(.094,.033,1.681),(.093,.025,1.658)],.005),
          ("Antihelix",[(.096,.009,1.653),(.098,.015,1.674),(.097,.009,1.691)],.004)]:
            add(rings(name,[((sign*x,y,z),radius,radius,radius) for x,y,z in path],sides=24))
        def leg_detail(v,c,forward,lateral,a):
            x,y,z=v
            # Vastus medialis / lateralis and calf volume; tibial crest.
            f=max(0,math.sin(a)); b=max(0,-math.sin(a))
            thigh=.009*gauss(z-.745,.12)*(.65+.35*math.cos(2*a))
            patella=.008*gauss(z-.503,.028)*f
            tibia=.005*gauss(z-.34,.11)*f
            calf=.012*gauss(z-.337,.086)*b*(.7+.3*math.cos(a))
            return forward*(f*(thigh+patella+tibia)-calf)
        add(rings("Integrated leg "+str(sign),zsections([
           (.068,sign*.123,.001,.033,.036,.038),
           (.110,sign*.123,.001,.038,.045,.040),
           (.150,sign*.122,.004,.039,.039,.047),
           (.220,sign*.119,.011,.046,.044,.059),
           (.300,sign*.116,.020,.062,.055,.078),
           (.365,sign*.112,.014,.069,.060,.078),
           (.427,sign*.109,.000,.055,.053,.062),
           (.493,sign*.107,-.010,.050,.058,.048),
           (.535,sign*.107,-.007,.056,.060,.052),
           (.602,sign*.108,-.003,.070,.072,.069),
           (.690,sign*.107,.002,.083,.085,.081),
           (.780,sign*.103,.006,.091,.089,.089),
           (.865,sign*.096,.011,.097,.091,.099),
           (.935,sign*.091,.012,.092,.082,.100),
           (.983,sign*.091,.012,.066,.067,.069)]),leg_detail))
        # Foot from heel to toe, sculpted via horizontal sections with
        # preserved arch, broad metatarsal region and tapered forefoot.
        add(rings("Foot "+str(sign),zsections([
           (.012,sign*.123,-.057,.041,.105,.051),
           (.019,sign*.123,-.060,.048,.119,.060),
           (.035,sign*.123,-.061,.052,.124,.065),
           (.056,sign*.123,-.047,.048,.126,.063),
           (.079,sign*.123,-.013,.042,.110,.054),
           (.108,sign*.123,.001,.038,.068,.040),
           (.135,sign*.123,.003,.034,.038,.035)])))
        # Deltoid overlaps the upper ribcage; arm is one continuous surface.
        def arm_detail(v,c,forward,lateral,a):
            z=v.z
            f=max(0,math.sin(a)); b=max(0,-math.sin(a))
            biceps=.014*gauss(z-1.335,.065)
            triceps=.010*gauss(z-1.320,.075)
            brach=.008*gauss(z-1.190,.048)
            return forward*(f*(biceps+brach)-b*triceps)
        add(rings("Continuous arm "+str(sign),[
           ((sign*.127,.009,1.443),.044,.052,.055),
           ((sign*.178,.009,1.432),.058,.067,.068),
           ((sign*.213,.008,1.414),.067,.071,.071),
           ((sign*.252,.004,1.382),.066,.063,.066),
           ((sign*.295,.002,1.335),.063,.057,.063),
           ((sign*.332,.003,1.274),.051,.045,.050),
           ((sign*.357,.001,1.220),.042,.042,.041),
           ((sign*.380,-.005,1.183),.045,.047,.045),
           ((sign*.411,-.012,1.133),.049,.045,.047),
           ((sign*.443,-.018,1.074),.040,.038,.040),
           ((sign*.468,-.022,1.025),.028,.028,.030),
           ((sign*.480,-.024,.998),.026,.025,.025),
           ((sign*.488,-.024,.980),.023,.023,.022)],arm_detail))
        # Palm transitions into wrist. Four shaped digits fan from the
        # knuckle row; thumb originates proximally and opposes the palm.
        wrist=Vector((sign*.480,-.024,1.006))
        along=Vector((sign*.45,-.03,-.89)).normalized()
        across=Vector((sign*.89,0,.45)).normalized()
        def hp(d,w=0,y=0):
            return tuple(wrist+along*d+across*w+Vector((0,y,0)))
        add(rings("Palm "+str(sign),[(hp(.001),.025,.023,.024),
            (hp(.027),.034,.021,.023),(hp(.064),.039,.019,.021),
            (hp(.087),.035,.018,.019),(hp(.100),.026,.013,.014)],sides=64))
        for k,(spread,length) in enumerate(zip((-.027,-.009,.010,.029),(.073,.087,.081,.061))):
            root=.063+(.004 if k in (1,2) else 0)
            length+=.013
            r=.0095 if k<3 else .0085
            add(rings("Digit "+str(sign)+" "+str(k),[
                (hp(root,spread*.90),r*.88,.011,.011),
                (hp(root+.023,spread*1.04,-.002),r*1.06,.011,.010),
                (hp(root+.045,spread*1.18,-.006),r*.90,.0095,.009),
                (hp(root+.054,spread*1.23,-.008),r*.94,.010,.009),
                (hp(root+length*.88,spread*1.30,-.012),r*.71,.008,.007),
                (hp(root+length,spread*1.32,-.014),.004,.0045,.004)],sides=32))
        add(rings("Thumb "+str(sign),[
            (hp(.023,-.018,-.005),.019,.019,.017),
            (hp(.047,-.037,-.013),.016,.015,.015),
            (hp(.068,-.055,-.023),.013,.012,.013),
            (hp(.091,-.063,-.032),.010,.010,.010),
            (hp(.105,-.066,-.036),.005,.006,.006)],sides=32))
    # Fuse overlapping anatomical forms into one sculptable surface. A
    # native voxel remesh removes interior joins; polish minimally to avoid
    # losing facial and finger definition.
    bpy.ops.object.select_all(action="DESELECT")
    for o in pieces: o.select_set(True)
    bpy.context.view_layer.objects.active=pieces[0]
    bpy.ops.object.join()
    body=bpy.context.object
    body.name="Anatomy | continuous clay sculpt"
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    body.data.remesh_voxel_size=.0021
    body.data.use_remesh_preserve_volume=True
    bpy.ops.object.voxel_remesh()
    polish=body.modifiers.new("Sculpt polish","SMOOTH")
    polish.factor=.35
    polish.iterations=3
    bpy.ops.object.modifier_apply(modifier=polish.name)
    # Smooth union ridges at the shoulder girdle and hand webs, not the face.
    local_polish(body,"Shoulder blend",lambda v:gauss(abs(v.x)-.200,.062)*gauss(v.z-1.423,.075),55,.65)
    local_polish(body,"Finger web blend",lambda v:gauss(abs(v.x)-.521,.053)*gauss(v.z-.927,.045),10,.55)
    # Explicit normal consistency.
    bm=bmesh.new(); bm.from_mesh(body.data)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(body.data); bm.free()
    for p in body.data.polygons: p.use_smooth=True
    return body

def material(name,color,roughness=.56):
    m=bpy.data.materials.new(name); m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*color,1)
    p.inputs["Roughness"].default_value=roughness
    return m

def study_garment():
    # Fitted opaque shorts: geometry is deliberately distinct from anatomy.
    # No explicit reproductive anatomical detail is modeled.
    pieces=[]
    pieces.append(rings("Fitted shorts waist and pelvis",zsections([
        (.850,0,.011,.115,.075,.085),
        (.900,0,.012,.174,.103,.130),
        (.960,0,.012,.185,.116,.136),
        (1.020,0,.010,.174,.112,.123),
        (1.045,0,.010,.169,.109,.117)])))
    for sign in (-1,1):
        pieces.append(rings("Fitted shorts leg "+str(sign),zsections([
            (.745,sign*.105,.005,.094,.099,.096),
            (.800,sign*.101,.008,.102,.103,.103),
            (.875,sign*.096,.011,.109,.104,.113),
            (.940,sign*.091,.012,.103,.098,.112)])))
    bpy.ops.object.select_all(action="DESELECT")
    for o in pieces:o.select_set(True)
    bpy.context.view_layer.objects.active=pieces[0]
    bpy.ops.object.join()
    o=bpy.context.object
    o.name="Opaque fitted anatomy-study shorts"
    o.data.remesh_voxel_size=.0035
    bpy.ops.object.voxel_remesh()
    mod=o.modifiers.new("Garment smoothing","SMOOTH");mod.factor=.55;mod.iterations=18
    bpy.ops.object.modifier_apply(modifier=mod.name)
    for p in o.data.polygons:p.use_smooth=True
    o.data.materials.append(material("Charcoal study garment",(.035,.043,.050),.8))
    return o

def aim(o,target):
    o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()

def light(name,loc,target,power,size):
    data=bpy.data.lights.new(name,"AREA");data.energy=power;data.shape="DISK";data.size=size
    o=bpy.data.objects.new(name,data);bpy.context.collection.objects.link(o)
    o.location=loc;aim(o,target)

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system="METRIC"
    body=make_body()
    body.data.materials.append(material("Neutral warm sculpt clay",(.39,.30,.245),.62))
    # Carve a closed orbital recess before adding the independent globe.
    for sign in (-1,1):
        cutter=ellipsoid("Orbital aperture cutter",(sign*.039,-.076,1.689),(.014,.017,.008))
        bpy.context.view_layer.objects.active=body
        mod=body.modifiers.new("Orbital recess","BOOLEAN")
        mod.operation="DIFFERENCE";mod.solver="EXACT";mod.object=cutter
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(cutter,do_unlink=True)
        # Closed annular lid mesh with almond-shaped inner boundary.
        verts=[];faces=[];n=64
        for rx,upper,lower,depth in [(.0135,.006,.004,-.080),(.018,.011,.009,-.073),(.018,.011,.009,-.061),(.0135,.006,.004,-.067)]:
            for j in range(n):
                a=2*math.pi*j/n
                u=math.cos(a);v=math.sin(a)
                verts.append((sign*(.039+rx*u),depth+.003*u*u,1.689+.0015*u+(upper if v>=0 else lower)*v))
        for k in range(4):
            for j in range(n):
                faces.append((k*n+j,k*n+(j+1)%n,((k+1)%4)*n+(j+1)%n,((k+1)%4)*n+j))
        lid=mesh_object("Orbicular eyelid "+str(sign),verts,faces)
        lid.data.materials.append(body.data.materials[0])
        for p in lid.data.polygons:p.use_smooth=True
    bpy.context.view_layer.objects.active=body
    metrics=inspect_mesh(body)
    check("connected_sculpt",solid_pass(metrics),**metrics)
    bounds=[body.matrix_world@v.co for v in body.data.vertices]
    low=min(v.z for v in bounds);high=max(v.z for v in bounds)
    span=max(v.x for v in bounds)-min(v.x for v in bounds)
    check("human_scale",1.79<high-low<1.84 and 1.0<span<1.4 and -.003<low<.020,
          height_m=high-low,arm_span_a_pose_m=span,lowest_m=low)
    garment=study_garment()
    g=inspect_mesh(garment)
    check("garment_solid",solid_pass(g),**g)
    # Neutral eyes are separate for future rigging; their position is recessed
    # in the sculpted orbital region, no painted-on pupils.
    eye_mat=material("Eye study clay",(.34,.28,.24),.5)
    for sign in (-1,1):
        o=ellipsoid("Recessed eye globe "+str(sign),(sign*.039,-.069,1.689),(.0125,.0125,.0125),48)
        o.data.materials.append(eye_mat)
        for p in o.data.polygons:p.use_smooth=True
    # Keep the floor at the designed sole level, not at an erroneous mesh extremum.
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,.010))
    bpy.context.object.data.materials.append(material("Studio floor",(.105,.113,.12),.8))
    scene.world=bpy.data.worlds.new("Neutral ambient")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.24
    light("Large raking key",(3,-4,4),(0,0,1.0),650,3)
    light("Soft fill",(-3,-2,2.6),(0,0,1.0),220,3)
    light("Silhouette rim",(1,3,3.2),(0,0,1.1),750,2.5)
    bpy.ops.object.camera_add()
    cam=bpy.context.object;scene.camera=cam;cam.data.type="ORTHO";cam.data.clip_end=250
    scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=48
    scene.cycles.use_denoising=True
    scene.render.image_settings.file_format="PNG";scene.render.image_settings.color_mode="RGB"
    scene.render.resolution_percentage=100;scene.view_settings.view_transform="AgX"
    def shot(name,loc,target,scale,w=850,h=1100):
        cam.location=loc;aim(cam,target);cam.data.ortho_scale=scale
        scene.render.resolution_x=w;scene.render.resolution_y=h
        scene.render.filepath=str(OUT/name)
        bpy.ops.render.render(write_still=True)
        check(name,(OUT/name).is_file() and (OUT/name).stat().st_size>1000)
    shot("front.png",(0,-5,.92),(0,0,.92),2.06)
    shot("back.png",(0,5,.92),(0,0,.92),2.06)
    shot("side.png",(5,0,.92),(0,0,.92),2.06)
    shot("three_quarter.png",(3,-5,1.30),(0,0,.92),2.12)
    shot("head_detail.png",(1.7,-4,1.79),(0,0,1.675),.38,850,850)
    shot("face_front.png",(0,-4,1.68),(0,0,1.68),.31,850,850)
    shot("face_profile.png",(4,0,1.68),(0,0,1.68),.31,850,850)
    shot("torso_detail.png",(1.7,-4,1.42),(0,0,1.30),.86,850,850)
    shot("hand_detail.png",(1.4,-4,1.0),(.53,-.02,.93),.28,850,850)
    cam.location=(3,-5,1.3);aim(cam,(0,0,.92));cam.data.ortho_scale=2.12
    scene.render.resolution_x=850;scene.render.resolution_y=1100
    scene.render.filepath="//render.png"
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True);bpy.context.view_layer.objects.active=body
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"anatomy.blend"))
    report["limitations"]=["Approximate analytic sculpt; not a scan or expert anatomy certification.",
        "Voxel topology is not retopologized or rigged; no animation or clothing design approval.",
        "Face, ears, hands and muscle forms need visual review before further refinement."]

try:
    main()
    failures=[name for name,entry in report["checks"].items() if not entry["passed"]]
    if failures: raise AssertionError("Failed checks: "+", ".join(failures))
    report["passed"]=True
except Exception:
    report["passed"]=False
    report["error"]=traceback.format_exc()
    raise
finally:
    (OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n")
