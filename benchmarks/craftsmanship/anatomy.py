"""Anatomical foundation, original Blender-native clay sculpt.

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
report={"design":"Original adult athletic human clay study, A-pose",
        "units":"metres","visual_approval":"pending human visual review","checks":{}}
def check(name,ok,**data):
    report["checks"][name]=dict(passed=bool(ok),**data)
    # Preserve visual evidence even if an anatomical quality gate fails.
    # Rendering errors still raise immediately in Blender.

def gauss(x,s): return math.exp(-.5*(x/s)**2)

class HorizontalProfile(list):
    """Cross sections explicitly measured in horizontal anatomical planes."""


def rings(name,sections,detail=None,sides=64):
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
        for k in range(5):
            t=k/5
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
    # Pectoralis major, sternum groove, costal arch, rectus and obliques.
    pec=.017*gauss(ax-.107,.062)*gauss(z-1.405,.060)
    stern=-.006*gauss(x,.014)*gauss(z-1.40,.09)
    abs_relief=.0055*gauss(ax-.047,.030)*(gauss(z-1.245,.035)+.7*gauss(z-1.315,.031))
    linea=-.0038*gauss(x,.012)*gauss(z-1.25,.12)
    oblique=.006*gauss(ax-.126,.038)*gauss(z-1.16,.07)
    rib=.008*gauss(ax-.139,.043)*gauss(z-1.34,.06)
    scap=.012*gauss(ax-.105,.065)*gauss(z-1.40,.07)
    erector=.008*gauss(ax-.032,.023)*gauss(z-1.235,.14)
    lumbar=-.006*gauss(x,.018)*gauss(z-1.19,.12)
    return forward*(f*(pec+stern+abs_relief+linea+oblique+rib)-back*(scap+erector+lumbar))

def head_detail(v,c,forward,lateral,a):
    x,y,z=v
    ax=abs(x)
    f=max(0,math.sin(a))**4
    # Facial plane construction: brow ridges and inset orbit, cheekbone,
    # nasal bridge/tip/ala, muzzle and chin. Soft analytic sculpt, no texture trick.
    brow=.008*gauss(ax-.043,.026)*gauss(z-1.711,.015)
    orbit=-.019*gauss(ax-.039,.021)*gauss(z-1.689,.017)
    cheek=.011*gauss(ax-.059,.023)*gauss(z-1.666,.021)
    temple=-.007*gauss(ax-.086,.016)*gauss(z-1.707,.040)
    bridge=.019*gauss(x,.013)*gauss(z-1.681,.033)
    tip=.032*gauss(x,.018)*gauss(z-1.650,.013)
    ala=.011*gauss(ax-.017,.009)*gauss(z-1.644,.008)
    philtrum=-.004*gauss(x,.008)*gauss(z-1.630,.008)
    muzzle=.007*gauss(x,.037)*gauss(z-1.621,.018)
    upperlip=.006*gauss(x,.028)*gauss(z-1.621,.0045)
    lowerlip=.007*gauss(x,.029)*gauss(z-1.610,.0045)
    mouth=-.0038*gauss(x,.030)*gauss(z-1.616,.0025)
    chin=.010*gauss(x,.034)*gauss(z-1.586,.014)
    return forward*f*(brow+orbit+cheek+temple+bridge+tip+ala+philtrum+muzzle+upperlip+lowerlip+mouth+chin)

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
       (1.370,0,.003,.199,.118,.132),
       (1.425,0,.007,.206,.105,.116),
       (1.465,0,.011,.184,.087,.099),
       (1.500,0,.014,.115,.069,.080),
       (1.530,0,.016,.070,.059,.071),
       (1.560,0,.015,.063,.055,.062),
       (1.600,0,.010,.066,.057,.066)]),torso_detail))
    add(rings("Head primary sculpt",zsections([
       (1.553,0,-.013,.048,.062,.047),
       (1.570,0,-.020,.055,.067,.052),
       (1.594,0,-.007,.071,.078,.067),
       (1.625,0,.002,.083,.080,.080),
       (1.655,0,.006,.087,.084,.089),
       (1.685,0,.008,.085,.082,.093),
       (1.715,0,.011,.088,.085,.095),
       (1.746,0,.014,.088,.079,.091),
       (1.775,0,.015,.080,.070,.082),
       (1.800,0,.017,.060,.052,.065),
       (1.815,0,.018,.029,.030,.035),
       (1.820,0,.018,.004,.004,.004)]),head_detail,sides=128))
    for sign in (-1,1):
        # Ear cartilage outer shape; detailed ear sculpture is a later pass.
        add(ellipsoid("Ear",(.086*sign,.012,1.676),(.018,.027,.040)))
        add(ellipsoid("Ear lobe",(.087*sign,.008,1.650),(.013,.017,.016)))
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
            biceps=.009*gauss(z-1.335,.09)
            triceps=.007*gauss(z-1.320,.10)
            brach=.005*gauss(z-1.190,.07)
            return forward*(f*(biceps+brach)-b*triceps)
        add(rings("Continuous arm "+str(sign),[
           ((sign*.163,.009,1.448),.045,.058,.061),
           ((sign*.205,.008,1.430),.069,.072,.072),
           ((sign*.252,.004,1.390),.072,.065,.068),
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
            (hp(.027),.035,.023,.024),(hp(.064),.040,.020,.022),
            (hp(.090),.036,.018,.020),(hp(.106),.027,.014,.016)],sides=48))
        for k,(spread,length) in enumerate(zip((-.027,-.009,.010,.029),(.073,.087,.081,.061))):
            root=.078+(.005 if k in (1,2) else 0)
            r=.0105 if k<3 else .009
            add(rings("Digit "+str(sign)+" "+str(k),[
                (hp(root,spread),r,.012,.011),
                (hp(root+.021,spread*1.08,-.002),r,.011,.010),
                (hp(root+.044,spread*1.14,-.006),r*.82,.010,.009),
                (hp(root+length*.88,spread*1.19,-.012),r*.70,.009,.008),
                (hp(root+length,spread*1.20,-.014),.004,.005,.004)],sides=24))
        add(rings("Thumb "+str(sign),[
            (hp(.029,-.023,-.009),.019,.020,.017),
            (hp(.048,-.043,-.017),.016,.015,.015),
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
    body.data.remesh_voxel_size=.0026
    body.data.use_remesh_preserve_volume=True
    bpy.ops.object.voxel_remesh()
    polish=body.modifiers.new("Sculpt polish","SMOOTH")
    polish.factor=.42
    polish.iterations=4
    bpy.ops.object.modifier_apply(modifier=polish.name)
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
        (.860,0,.011,.112,.080,.093),
        (.900,0,.012,.170,.101,.130),
        (.960,0,.012,.182,.113,.133),
        (1.020,0,.010,.173,.112,.121),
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
    mod=o.modifiers.new("Garment smoothing","SMOOTH");mod.factor=.35;mod.iterations=3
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
        o=ellipsoid("Orbital study "+str(sign),(sign*.039,-.064,1.690),(.019,.013,.014))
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
