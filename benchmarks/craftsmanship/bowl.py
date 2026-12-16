"""Blender-only craftsmanship study: a real-scale ceramic bowl and a short lift.

This is a hand-authored bpy construction (no model assets, recipes, AI services
or external textures). Visual review of the outputs is the primary test.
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
from engine.inspection import inspect_mesh,solid_pass

OUT=Path(os.environ["BLENDER_JOB_OUTPUT"])
report={"blender_version":bpy.app.version_string,"checks":{},
        "artistic_review":"pending; technical checks alone do not establish craftsmanship"}

def check(name,ok,**values):
    report["checks"][name]={"passed":bool(ok),**values}
    if not ok: raise AssertionError(name)

def cubic(a,b,c,d,t):
    u=1-t
    return tuple(u**3*a[i]+3*u*u*t*b[i]+3*u*t*t*c[i]+t**3*d[i] for i in range(2))

def make_profile():
    # Centimetres, ordered from the underside towards the outer wall,
    # around the rounded lip, and back down the inside to the interior floor.
    points=[(.70,.28)]
    bands=[]
    def segment(b,c,d,n,mat=0):
        a=points[-1]
        for k in range(1,n+1):
            points.append(cubic(a,b,c,d,k/n))
            bands.append(mat)
    segment((1.5,.28),(2.5,.28),(3.0,.28),5,1)
    segment((3.17,.28),(3.24,.12),(3.30,.12),5,1)
    segment((3.40,.12),(3.40,0),(3.55,0),5,1)
    segment((3.67,0),(3.80,0),(3.92,0),4,1)
    segment((4.03,0),(4.12,.10),(4.12,.22),6,1)
    segment((4.12,.48),(4.23,.70),(4.48,.85),7,0)
    segment((6.40,2.0),(7.95,4.75),(7.95,6.35),26,0)
    segment((7.95,6.53),(7.87,6.65),(7.72,6.65),10,0)
    segment((7.57,6.65),(7.47,6.54),(7.47,6.36),10,0)
    segment((7.47,4.70),(5.75,1.57),(3.75,1.02),26,0)
    segment((2.80,.759),(1.40,.76),(.70,.76),10,0)
    return points,bands

def material(name,color,roughness,metallic=0.):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    bsdf=mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value=(*color,1)
    bsdf.inputs["Roughness"].default_value=roughness
    bsdf.inputs["Metallic"].default_value=metallic
    return mat,bsdf

def glaze():
    mat,bsdf=material("Satin celadon glaze",(.25,.39,.34),.24)
    bsdf.inputs["Coat Weight"].default_value=.22
    bsdf.inputs["Coat Roughness"].default_value=.20
    n=mat.node_tree.nodes
    l=mat.node_tree.links
    coord=n.new("ShaderNodeTexCoord")
    noise=n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value=5
    noise.inputs["Detail"].default_value=3
    l.new(coord.outputs["Generated"],noise.inputs["Vector"])
    ramp=n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position=.15
    ramp.color_ramp.elements[0].color=(.18,.29,.245,1)
    ramp.color_ramp.elements[1].position=.85
    ramp.color_ramp.elements[1].color=(.31,.45,.385,1)
    l.new(noise.outputs["Fac"],ramp.inputs["Fac"])
    l.new(ramp.outputs["Color"],bsdf.inputs["Base Color"])
    fine=n.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value=185
    fine.inputs["Detail"].default_value=2
    l.new(coord.outputs["Generated"],fine.inputs["Vector"])
    bump=n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value=.10
    bump.inputs["Distance"].default_value=.003
    l.new(fine.outputs["Fac"],bump.inputs["Height"])
    l.new(bump.outputs["Normal"],bsdf.inputs["Normal"])
    return mat

def make_bowl():
    profile,bands=make_profile()
    sides=160
    rings=len(profile)
    vertices=[(r*math.cos(2*math.pi*j/sides),r*math.sin(2*math.pi*j/sides),z)
              for r,z in profile for j in range(sides)]
    faces=[(i*sides+j,i*sides+(j+1)%sides,(i+1)*sides+(j+1)%sides,(i+1)*sides+j)
           for i in range(rings-1) for j in range(sides)]
    faces.extend((tuple(reversed(range(sides))),tuple(range((rings-1)*sides,rings*sides))))
    mesh=bpy.data.meshes.new("Continuous ceramic cross-section")
    mesh.from_pydata(vertices,[],faces)
    mesh.update()
    obj=bpy.data.objects.new("Celadon cereal bowl",mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(glaze())
    foot,bsdf=material("Unglazed stoneware foot",(.47,.38,.28),.68)
    obj.data.materials.append(foot)
    # Orient normals before assigning face materials/UVs. The original vertex
    # indices remain the profile ring indices, so the mesh is easy to inspect.
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    lengths=[0.]
    for a,b in zip(profile,profile[1:]):
        lengths.append(lengths[-1]+math.dist(a,b))
    uv=mesh.uv_layers.new(name="Lathed surface UV")
    for poly in mesh.polygons:
        indices=[v//sides for v in poly.vertices]
        cap=len(set(indices))==1
        i=min(indices)
        poly.material_index=(1 if i==0 else 0) if cap else bands[i]
        poly.use_smooth=not cap
        js={v%sides for v in poly.vertices}
        seam=0 in js and sides-1 in js
        for li in poly.loop_indices:
            ring,j=divmod(mesh.loops[li].vertex_index,sides)
            if cap:
                a=2*math.pi*j/sides
                uv.data[li].uv=((.20 if ring==0 else .60)+.10*math.cos(a),
                                .14+.10*math.sin(a))
            else:
                u=.04+.92*(sides if seam and j==0 else j)/sides
                v=.30+.66*lengths[ring]/lengths[-1]
                uv.data[li].uv=(u,v)
    for edge in mesh.edges:
        a,b=edge.vertices
        i,j=divmod(a,sides)
        k,l=divmod(b,sides)
        edge.use_seam=(j==l==0) or (i==k and i in (0,rings-1))
    return obj

def aim(obj,target):
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()

def set_camera(camera,location,target,lens):
    camera.location=location
    aim(camera,target)
    camera.data.lens=lens

def add_light(name,pos,target,power,size,shape="DISK",size_y=None):
    data=bpy.data.lights.new(name,"AREA")
    data.energy=power
    data.shape=shape
    data.size=size
    if size_y is not None: data.size_y=size_y
    light=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(light)
    light.location=pos
    aim(light,target)

def still(scene,name,x,y,samples):
    scene.render.resolution_x=x
    scene.render.resolution_y=y
    scene.cycles.samples=samples
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGB"
    scene.render.filepath=str(OUT/name)
    bpy.ops.render.render(write_still=True)
    check(name,(OUT/name).is_file() and (OUT/name).stat().st_size>1000)

def animate(scene,bowl):
    # Two-second lift, tilt to show the interior, settle back onto the table.
    # The 3-second preview includes a short stationary hold at either end.
    scene.frame_start=1
    scene.frame_end=36
    scene.render.fps=12
    for f in range(1,37):
        t=max(0.,min(1.,(f-4)/28))
        envelope=math.sin(math.pi*t)**2
        bowl.location=(0,0,4.0*envelope)
        bowl.rotation_euler=(math.radians(24)*envelope,0,.40*envelope)
        bowl.keyframe_insert(data_path="location",frame=f,group="Lift")
        bowl.keyframe_insert(data_path="rotation_euler",frame=f,group="Tilt")
    min_z=float("inf")
    max_lift=0.
    for f in range(1,37):
        for sub in (0.,.5) if f<36 else (0.,):
            scene.frame_set(f,subframe=sub)
            low=min((bowl.matrix_world@v.co).z for v in bowl.data.vertices)
            min_z=min(min_z,low)
            max_lift=max(max_lift,bowl.location.z)
    scene.frame_set(1)
    start_error=max(bowl.location.length,bowl.rotation_euler.to_quaternion().angle)
    scene.frame_set(36)
    end_error=max(bowl.location.length,bowl.rotation_euler.to_quaternion().angle)
    check("lift_and_return",min_z>=-1e-4 and max_lift>3.9 and max(start_error,end_error)<1e-5,
          lowest_surface_z_cm=min_z,maximum_lift_cm=max_lift,start_error=start_error,end_error=end_error)
    scene.frame_set(1)

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.unit_settings.system="METRIC"
    scene.unit_settings.scale_length=.01
    bowl=make_bowl()
    m=inspect_mesh(bowl)
    check("closed_single_piece",solid_pass(m),**m)
    bpy.context.view_layer.update()
    dims=list(bowl.dimensions)
    check("real_size",abs(dims[0]-15.9)<.03 and abs(dims[1]-15.9)<.03 and abs(dims[2]-6.65)<.02,
          diameter_cm=dims[0],height_cm=dims[2])
    # A ray from above along the axis must first hit the recessed interior
    # floor, not a solid top; a horizontal ray at the lip tests wall thickness.
    deps=bpy.context.evaluated_depsgraph_get()
    ev=bowl.evaluated_get(deps)
    hit,loc,_,_=ev.ray_cast(Vector((0,0,10)),Vector((0,0,-1)))
    check("hollow_interior",hit and abs(loc.z-.76)<.02,interior_floor_cm=loc.z if hit else None)
    hit1,p1,_,_=ev.ray_cast(Vector((10,0,6.35)),Vector((-1,0,0)))
    hit2,p2,_,_=ev.ray_cast(Vector((0,0,6.35)),Vector((1,0,0)))
    wall=p1.x-p2.x if hit1 and hit2 else -1
    check("rounded_wall_thickness",.40<wall<.55,wall_thickness_cm=wall)
    animate(scene,bowl)
    # Product photography, not a transparent technical silhouette.
    bpy.ops.mesh.primitive_plane_add(size=220,location=(0,0,-.002))
    ground=bpy.context.object
    ground.name="Warm neutral studio surface"
    ground.data.materials.append(material("Studio surface",(.26,.23,.19),.48)[0])
    scene.world=bpy.data.worlds.new("Soft ambient studio")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get("Background").inputs["Color"].default_value=(.72,.78,.85,1)
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value=.30
    add_light("Large softbox",(-18,-22,30),(0,0,3),20000,22)
    add_light("Vertical strip reflection",(20,-2,17),(0,0,4),12000,9,"RECTANGLE",23)
    add_light("Back rim",(-5,18,23),(0,0,3),17000,15)
    bpy.ops.object.camera_add()
    camera=bpy.context.object
    scene.camera=camera
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.use_denoising=True
    scene.render.resolution_percentage=100
    scene.render.film_transparent=False
    scene.view_settings.view_transform="AgX"
    set_camera(camera,(25,-38,24),(0,0,3.1),62)
    still(scene,"beauty.png",800,600,48)
    set_camera(camera,(0,-22,43),(0,0,2.8),62)
    still(scene,"interior.png",640,480,32)
    # Expose the foot ring in a dedicated underside photograph.
    ground.hide_render=True
    set_camera(camera,(22,-30,-18),(0,0,2.0),62)
    add_light("Underside fill",(0,-12,-16),(0,0,0),6500,14)
    still(scene,"underside.png",640,480,32)
    ground.hide_render=False
    bpy.data.objects.remove(bpy.data.objects["Underside fill"],do_unlink=True)
    # Save the editable scene in its beauty configuration, not the temporary
    # underside or video configuration.
    set_camera(camera,(25,-38,24),(0,0,3.1),62)
    scene.render.resolution_x,scene.render.resolution_y=800,600
    scene.cycles.samples=48
    scene.render.filepath="//beauty.png"
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"bowl.blend"))
    # Fixed camera for the full motion sequence. No per-frame camera fitting.
    set_camera(camera,(27,-42,25),(0,0,4.8),55)
    scene.render.resolution_x,scene.render.resolution_y=384,288
    scene.cycles.samples=12
    frames=OUT/"frames"
    frames.mkdir(exist_ok=True)
    scene.render.filepath=str(frames/"frame_")
    bpy.ops.render.render(animation=True)
    pngs=list(frames.glob("frame_*.png"))
    check("animation_frames",len(pngs)==36 and all(p.stat().st_size>1000 for p in pngs),
          frame_count=len(pngs),fps=12)

try:
    main()
    report["passed"]=True
except Exception:
    report["passed"]=False
    report["error"]=traceback.format_exc()
    raise
finally:
    (OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n")
