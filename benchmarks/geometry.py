"""Advanced geometry regression suite; run with real Blender."""
import json
import math
import os
from pathlib import Path
import sys
import traceback
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.geometry import lathe, sweep_tube, boolean_difference, mesh_object
from engine.inspection import inspect_mesh, solid_pass

OUT = Path(os.environ["BLENDER_JOB_OUTPUT"])
report = {"blender_version":bpy.app.version_string,"checks":{}}

def check(name, condition, **metrics):
    report["checks"][name] = dict(passed=bool(condition),**metrics)
    if not condition:
        raise AssertionError(name)

def solid(name,obj):
    m = inspect_mesh(obj)
    check(name,solid_pass(m),**m)
    return m

def aim(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # Annular analytical volume, and a stepped machined profile.
    ring = lathe("Calibrated annulus",[(.5,0),(1,0),(1,.4),(.5,.4)])
    m = solid("annulus_topology",ring)
    expected = math.pi*(1-.25)*.4
    check("annulus_volume",abs(m["signed_volume"]/expected-1)<.002, expected=expected,
          actual=m["signed_volume"])
    ring.location.x = -2.6
    fitting = lathe("Stepped coupling",[(.35,0),(.8,0),(.8,.18),(.6,.18),
                  (.6,.7),(.85,.7),(.85,.9),(.35,.9)])
    solid("coupling_topology",fitting)
    # A curved 3D pipe, with parallel-transport frames.
    path = [(1.7+1.1*math.cos(t),.15+1.1*math.sin(t),.2+.35*t)
            for t in [i*math.pi/48 for i in range(49)]]
    tube = sweep_tube("Curved pipe",path,.17,32)
    solid("sweep_topology",tube)
    # Evaluated Boolean geometry, not simply presence of a modifier.
    bpy.ops.mesh.primitive_cube_add(size=1,location=(0,2.1,.5))
    block = bpy.context.object
    block.name = "Drilled block"
    bpy.ops.mesh.primitive_cylinder_add(vertices=96,radius=.24,depth=2,location=block.location)
    cutter = bpy.context.object
    boolean_difference(block,cutter)
    m = solid("boolean_topology",block)
    expected = 1-math.pi*.24**2
    check("boolean_volume",abs(m["signed_volume"]-expected)<.002,expected=expected,
          actual=m["signed_volume"])
    # Negative controls: reject open and disconnected geometry.
    bad = mesh_object("Open triangle",[(0,0,0),(1,0,0),(0,1,0)],[(0,1,2)])
    check("open_mesh_rejected",not solid_pass(inspect_mesh(bad)))
    bpy.data.objects.remove(bad,do_unlink=True)
    bad = mesh_object("Disconnected triangles",[(0,0,0),(1,0,0),(0,1,0),
                      (3,0,0),(4,0,0),(3,1,0)],[(0,1,2),(3,4,5)])
    m = inspect_mesh(bad)
    check("disconnected_mesh_rejected",m["components"]==2 and not solid_pass(m),**m)
    bpy.data.objects.remove(bad,do_unlink=True)
    for obj,color in ((ring,(.35,.5,.7)),(fitting,(.6,.27,.08)),(tube,(.08,.45,.4)),
                      (block,(.35,.4,.48))):
        mat = bpy.data.materials.new(obj.name+" material")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (*color,1)
        bsdf.inputs["Metallic"].default_value = .65
        bsdf.inputs["Roughness"].default_value = .28
        obj.data.materials.append(mat)
    scene = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.02))
    bpy.ops.object.camera_add(location=(6,-9,7))
    scene.camera = bpy.context.object
    scene.camera.data.type = "ORTHO"
    scene.camera.data.ortho_scale = 8
    aim(scene.camera,(0,.65,.45))
    for pos,energy in (((-4,-3,6),1100),((4,1,5),1300),((0,5,7),900)):
        bpy.ops.object.light_add(type="AREA",location=pos)
        light=bpy.context.object
        light.data.energy,light.data.size=energy,4
        aim(light,(0,0,0))
    scene.world = bpy.data.worlds.new("World")
    scene.world.use_nodes=True
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=12
    scene.cycles.use_denoising=True
    scene.render.resolution_x,scene.render.resolution_y=640,480
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"geometry.blend"))
    for i,pos in enumerate(((6,-9,7),(-6,8,7))):
        scene.camera.location=pos
        aim(scene.camera,(0,.65,.45))
        p=OUT/f"geometry_view_{i+1}.png"
        scene.render.filepath=str(p)
        bpy.ops.render.render(write_still=True)
        check(f"render_{i+1}",p.is_file() and p.stat().st_size>1000)

try:
    main()
    report["passed"]=True
except Exception:
    report["passed"]=False
    report["error"]=traceback.format_exc()
    raise
finally:
    (OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n")
