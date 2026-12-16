"""Focused art pass on the existing runner, preserving the authored action.

Native Blender geometry, materials and corrective shape keys only. This is a
visual candidate, not a claim of realistic anatomy or game-ready topology.
"""
import json
import math
import os
from pathlib import Path
import sys
import traceback
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from engine.geometry import mesh_object,sweep_tube
from engine.inspection import inspect_mesh,solid_pass
sys.path.insert(0,str(Path(__file__).resolve().parent))
import runner_refined as artist

OUT=Path(os.environ["BLENDER_JOB_OUTPUT"])
report={"baseline":"CI #15, runner_refined","checks":{},
        "visual_approval":"pending actual render review"}

def check(name,ok,**data):
    report["checks"][name]=dict(passed=bool(ok),**data)
    if not ok: raise AssertionError(name)

def remove(parts,name):
    obj=bpy.data.objects[name]
    parts.remove(obj)
    bpy.data.objects.remove(obj,do_unlink=True)

def curved_shield(name,radii,yaw,elevations,thickness):
    # Fitted spherical-ellipsoid patch with a closed perimeter and inner wall.
    # Front is -Y, with the same center as the existing helmet shell.
    nu,nv=48,20
    vertices=[]
    faces=[]
    n=(nu+1)*(nv+1)
    for layer in range(2):
        r=[v-thickness*layer for v in radii]
        for i in range(nv+1):
            e=math.radians(elevations[0]+(elevations[1]-elevations[0])*i/nv)
            for j in range(nu+1):
                a=math.radians(-yaw+2*yaw*j/nu)
                vertices.append((r[0]*math.sin(a)*math.cos(e),
                    -r[1]*math.cos(a)*math.cos(e),1.706+r[2]*math.sin(e)))
    for i in range(nv):
        for j in range(nu):
            k=i*(nu+1)+j
            q=(k,k+1,k+nu+2,k+nu+1)
            faces.append(q)
            faces.append(tuple(n+v for v in reversed(q)))
    perimeter=list(range(nu+1))
    perimeter.extend(i*(nu+1)+nu for i in range(1,nv+1))
    perimeter.extend(nv*(nu+1)+j for j in range(nu-1,-1,-1))
    perimeter.extend(i*(nu+1) for i in range(nv-1,0,-1))
    for a,b in zip(perimeter,perimeter[1:]+perimeter[:1]):
        faces.append((a,b,b+n,a+n))
    o=mesh_object(name,vertices,faces)
    for p in o.data.polygons: p.use_smooth=True
    return o

def textile(material,color,scale):
    # Procedural crossed thread relief with a noise-driven subtle dye variation.
    # Generated coordinates keep the weave attached to the deforming garment.
    n=material.node_tree.nodes
    l=material.node_tree.links
    p=n.get("Principled BSDF")
    for node in list(n):
        if node.type not in ("BSDF_PRINCIPLED","OUTPUT_MATERIAL"):
            n.remove(node)
    p.inputs["Base Color"].default_value=(*color,1)
    p.inputs["Metallic"].default_value=0
    p.inputs["Roughness"].default_value=.76
    p.inputs["Coat Weight"].default_value=0
    p.inputs["Sheen Weight"].default_value=.17
    p.inputs["Sheen Roughness"].default_value=.75
    coord=n.new("ShaderNodeTexCoord")
    waves=[]
    for axis in ("X","Z"):
        wave=n.new("ShaderNodeTexWave")
        wave.wave_type="BANDS"
        wave.bands_direction=axis
        wave.inputs["Scale"].default_value=scale
        wave.inputs["Distortion"].default_value=.08
        l.new(coord.outputs["Generated"],wave.inputs["Vector"])
        waves.append(wave)
    weave=n.new("ShaderNodeMath")
    weave.operation="MULTIPLY"
    l.new(waves[0].outputs["Fac"],weave.inputs[0])
    l.new(waves[1].outputs["Fac"],weave.inputs[1])
    bump=n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value=.24
    bump.inputs["Distance"].default_value=.00045
    l.new(weave.outputs[0],bump.inputs["Height"])
    l.new(bump.outputs["Normal"],p.inputs["Normal"])
    noise=n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value=37
    noise.inputs["Detail"].default_value=3
    l.new(coord.outputs["Generated"],noise.inputs["Vector"])
    ramp=n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color=tuple(c*.75 for c in color)+(1,)
    ramp.color_ramp.elements[1].color=tuple(c*1.15 for c in color)+(1,)
    l.new(noise.outputs["Fac"],ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"],p.inputs["Base Color"])

def sculpt(obj,fn):
    # Apply the same rest-space tailoring offset to every corrective key so
    # existing flex animation remains meaningful rather than jumping shape.
    offsets=[Vector(fn(v.co.copy())) for v in obj.data.vertices]
    if obj.data.shape_keys:
        for key in obj.data.shape_keys.key_blocks:
            for v,d in zip(key.data,offsets): v.co+=d
    else:
        for v,d in zip(obj.data.vertices,offsets): v.co+=d
    obj.data.update()

def art_pass(rig,parts):
    materials=bpy.data.materials
    textile(materials["Burnt orange technical jacket"],(.32,.057,.012),95)
    textile(materials["Reinforced orange panels"],(.16,.026,.008),110)
    textile(materials["Midnight blue stretch trousers"],(.012,.027,.048),110)
    textile(materials["Petrol blue ripstop backpack"],(.012,.078,.084),100)
    dark=materials["Graphite elastomer"]
    p=dark.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(.018,.023,.028,1)
    p.inputs["Roughness"].default_value=.79
    p.inputs["Specular IOR Level"].default_value=.27
    shell=materials["Ivory helmet shell"]
    shell.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=(.53,.49,.40,1)
    lens=materials["Smoked blue visor"]
    p=lens.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(.012,.045,.070,1)
    p.inputs["Metallic"].default_value=.2
    p.inputs["Roughness"].default_value=.17
    p.inputs["Coat Weight"].default_value=.55
    # Replace the protruding goggles/chin blobs with a curved integrated lens.
    for name in ("Helmet lower face guard","Visor gasket","Curved smoked visor"):
        remove(parts,name)
    parts.append(artist.attach(curved_shield("Integrated visor gasket",(.169,.166,.192),74,(-18,25),.004),
                               rig,dark,"head"))
    parts.append(artist.attach(curved_shield("Integrated panoramic visor",(.174,.172,.196),69,(-14,22),.004),
                               rig,lens,"head"))
    # Remove separate elbow/shoulder/knee-looking lumps. Shape the actual
    # sleeve and trouser surface instead.
    for side,sign in (("L",-1),("R",1)):
        remove(parts,"Shoulder reinforcement "+side)
        remove(parts,"Reinforced knee panel "+side)
        def sleeve(v):
            x,y,z=v
            cx=sign*.255
            theta=math.atan2(y,x-cx)
            radial=Vector((x-cx,y,0)).normalized()
            # Axillary compression, biceps volume and elbow bunching.
            a=.008*math.exp(-((z-1.37)/.10)**2)*max(0.,-math.sin(theta))
            b=.0055*math.exp(-((z-1.18)/.075)**2)*math.cos((z-1.18)*math.pi/.025+theta)
            return radial*(a+b)
        sculpt(bpy.data.objects["Continuous jacket sleeve "+side],sleeve)
        def leg(v):
            x,y,z=v
            cx=sign*.127
            theta=math.atan2(y,x-cx)
            radial=Vector((x-cx,y,0)).normalized()
            a=.008*math.exp(-((z-.81)/.15)**2)*max(0.,-math.sin(theta))
            b=.0045*math.exp(-((z-.56)/.095)**2)*math.cos((z-.56)*math.pi/.029+theta)
            return radial*(a+b)
        sculpt(bpy.data.objects["Continuous trouser leg "+side],leg)
    def torso(v):
        x,y,z=v
        # Mild chest volume, waist gathering, diagonal garment tension.
        radial=Vector((x,y,0)).normalized()
        theta=math.atan2(y,x)
        front=max(0.,-math.sin(theta))
        fold=.007*math.exp(-((z-1.12)/.07)**2)*math.cos(38*z+3*theta)
        chest=.008*front*math.exp(-((z-1.35)/.105)**2)
        return radial*(fold+chest)
    sculpt(bpy.data.objects["Tailored jacket torso"],torso)
    # Narrow seam relief along backpack side and a restrained chest patch.
    trim=materials["Warm ivory technical trim"]
    def seam(name,path,radius,mat,bone):
        o=sweep_tube(name,path,radius,10)
        parts.append(artist.attach(o,rig,mat,bone))
    for sign in (-1,1):
        seam("Backpack side seam "+str(sign),[(sign*.147,.286,1.10),
            (sign*.181,.292,1.20),(sign*.180,.291,1.35),
            (sign*.145,.263,1.45)],.0035,dark,"pack")
    seam("Reflective chest accent",[(-.103,-.115,1.398),(-.055,-.129,1.398)],.004,trim,"spine")
    return rig,parts

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system="METRIC"
    rig,parts=art_pass(*artist.build())
    bad=[o.name for o in parts if not solid_pass(inspect_mesh(o))]
    errors=[abs(sum(g.weight for g in v.groups)-1) for o in parts for v in o.data.vertices]
    check("art_pass_geometry_and_weights",not bad and max(errors)<1e-5,
          parts=len(parts),invalid=bad,max_weight_error=max(errors))
    artist.animate(rig,scene,parts)
    report["motion_checks"]=artist.report["checks"]
    # Ground clearance on evaluated meshes; excludes the studio set.
    lowest=1e6
    for f in range(1,74,2):
        scene.frame_set(f)
        deps=bpy.context.evaluated_depsgraph_get()
        for o in parts:
            if not o.name.startswith(("Rubber outsole","Trail shoe","Continuous trouser","Hip garment")): continue
            ev=o.evaluated_get(deps)
            me=ev.to_mesh()
            try: lowest=min(lowest,min((ev.matrix_world@v.co).z for v in me.vertices))
            finally: ev.to_mesh_clear()
    check("sampled_floor_clearance",lowest>-.025,lowest_m=lowest)
    scene.frame_set(1)
    bpy.ops.mesh.primitive_plane_add(size=600,location=(0,0,-.001))
    bpy.context.object.data.materials.append(artist.mat("Neutral charcoal studio floor",(.09,.105,.12),.76))
    scene.world=bpy.data.worlds.new("Controlled ambient")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.8,.88,1,1)
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.20
    artist.light("Soft key",(3,-4,5),(0,-1.5,1),780,3.5)
    artist.light("Fill",(-4,-1,3),(0,-1.5,1),360,4)
    artist.light("Edge light",(1,3,4),(0,-1.5,1),1050,2.8)
    bpy.ops.object.camera_add()
    camera=bpy.context.object
    camera.data.clip_end=1000
    scene.camera=camera
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.use_denoising=True
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGB"
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform="AgX"
    scene.view_settings.exposure=-.65
    # Camera distance/focal length matches the refined portraits for
    # comparison; closeups are additional evidence, not substitutes.
    artist.camera_at(camera,(3.2,-5,2.35),(0,0,.96),78)
    artist.render(scene,"character_front.png",720,850,48)
    artist.camera_at(camera,(3.2,4.8,2.30),(0,0,.96),76)
    artist.render(scene,"character_back.png",720,850,48)
    artist.camera_at(camera,(2,-3.8,2.15),(0,0,1.52),105)
    artist.render(scene,"head_and_cloth_detail.png",800,800,48)
    for f,name in ((9,"anticipation.png"),(25,"jump.png"),(49,"slide.png")):
        scene.frame_set(f)
        y=rig.pose.bones["root"].head.y
        artist.camera_at(camera,(4.1,y-2.4,2.6),(0,y,.78 if f==49 else (.95 if f!=25 else 1.65)),62)
        artist.render(scene,name,800,650,40)
    scene.frame_set(1)
    artist.camera_at(camera,(9.4,-3.6,3.8),(0,-2.05,1.15),54)
    scene.render.resolution_x,scene.render.resolution_y=640,426
    scene.cycles.samples=16
    scene.render.filepath="//render.png"
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"runner_art.blend"))
    (OUT/"frames").mkdir(exist_ok=True)
    scene.render.filepath=str(OUT/"frames"/"frame_")
    bpy.ops.render.render(animation=True)
    check("rendered_full_motion",len(list((OUT/"frames").glob("frame_*.png")))==73)
    report["render_checks"]={k:v for k,v in artist.report["checks"].items() if k.endswith(".png")}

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
