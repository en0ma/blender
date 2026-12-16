"""Deterministic integration benchmark; executed inside Blender."""
import json
import math
import os
from pathlib import Path
import traceback

import bpy
import bmesh
from mathutils import Vector

OUT = Path(os.environ["BLENDER_JOB_OUTPUT"])
REPORT = {"blender_version": bpy.app.version_string, "checks": {}}

def check(name, condition, **metrics):
    REPORT["checks"][name] = {"passed": bool(condition), **metrics}
    if not condition:
        raise AssertionError(name + ": " + str(metrics))

def material(name, color, metallic=0.0, roughness=0.4):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return mat

def gear():
    # Four closed rings form a watertight toothed annulus, not stacked primitives.
    teeth, height, bore = 24, 0.36, 0.45
    radii = [r for _ in range(teeth) for r in (1.13, 1.38, 1.38, 1.13)]
    n = len(radii)
    verts = []
    for z, inner in ((-height/2, False), (height/2, False),
                     (-height/2, True), (height/2, True)):
        for i, r in enumerate(radii):
            a = 2 * math.pi * i / n
            r = bore if inner else r
            verts.append((r * math.cos(a), r * math.sin(a), z))
    faces = []
    for i in range(n):
        j = (i+1) % n
        faces.extend(((i,j,n+j,n+i), (n+i,n+j,3*n+j,3*n+i),
                      (2*n+i,3*n+i,3*n+j,2*n+j), (i,2*n+i,2*n+j,j)))
    mesh = bpy.data.meshes.new("Gear mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    nonmanifold = sum(not e.is_manifold for e in bm.edges)
    volume = bm.calc_volume(signed=True)
    bm.to_mesh(mesh)
    bm.free()
    check("gear_topology", nonmanifold == 0 and volume > 0,
          vertices=len(mesh.vertices), faces=len(mesh.polygons),
          nonmanifold_edges=nonmanifold, volume=volume)
    obj = bpy.data.objects.new("Precision gear", mesh)
    bpy.context.collection.objects.link(obj)
    check("gear_dimensions", abs(max(v.co.xy.length for v in mesh.vertices)-1.38)<1e-5
          and abs(obj.dimensions.z-height)<1e-5, thickness=float(obj.dimensions.z))
    bevel = obj.modifiers.new("Machined edge bevel", "BEVEL")
    bevel.width, bevel.segments = 0.025, 3
    obj.data.materials.append(material("Brushed steel", (0.22,0.32,0.42), .85, .26))
    shader = obj.data.materials[0].node_tree.nodes.get("Principled BSDF")
    check("pbr_material", abs(shader.inputs["Metallic"].default_value-.85)<1e-5)
    return obj

def geometry_nodes_test():
    bpy.ops.mesh.primitive_cube_add(size=1, location=(20,0,0))
    obj = bpy.context.object
    obj.name = "Geometry Nodes test"
    obj.hide_render = True
    group = bpy.data.node_groups.new("Translate geometry", "GeometryNodeTree")
    group.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    group.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    inp = group.nodes.new("NodeGroupInput")
    out = group.nodes.new("NodeGroupOutput")
    move = group.nodes.new("GeometryNodeTransform")
    move.inputs["Translation"].default_value = (2,0,0)
    group.links.new(inp.outputs["Geometry"], move.inputs["Geometry"])
    group.links.new(move.outputs["Geometry"], out.inputs["Geometry"])
    mod = obj.modifiers.new("Procedural transform", "NODES")
    mod.node_group = group
    bpy.context.view_layer.update()
    ev = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = ev.to_mesh()
    try:
        center = sum(v.co.x for v in mesh.vertices) / len(mesh.vertices)
        check("geometry_nodes", abs(center-2)<1e-5, center_x=center)
    finally:
        ev.to_mesh_clear()

def rig_test(scene):
    bpy.ops.object.armature_add(location=(20,0,0))
    arm = bpy.context.object
    arm.name = "Deformation rig"
    arm.hide_render = True
    bone = arm.pose.bones[0]
    bpy.ops.mesh.primitive_cube_add(size=1, location=(20,0,0))
    mesh_obj = bpy.context.object
    mesh_obj.hide_render = True
    vg = mesh_obj.vertex_groups.new(name=bone.name)
    vg.add(list(range(len(mesh_obj.data.vertices))), 1.0, "REPLACE")
    mod = mesh_obj.modifiers.new("Skinning", "ARMATURE")
    mod.object = arm
    def point():
        bpy.context.view_layer.update()
        ev = mesh_obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        m = ev.to_mesh()
        try:
            return m.vertices[0].co.copy()
        finally:
            ev.to_mesh_clear()
    bone.location = (0,0,0)
    bone.keyframe_insert(data_path="location", frame=1)
    bone.location = (1,0,0)
    bone.keyframe_insert(data_path="location", frame=24)
    scene.frame_set(1)
    start = point()
    scene.frame_set(24)
    distance = (point()-start).length
    check("armature_deformation", abs(distance-1)<1e-4, displacement=distance)

def aim(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat("-Z","Y").to_euler()

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end, scene.render.fps = 1,24,24
    obj = gear()
    obj.location.z = .25
    for frame, angle in ((1,0), (12,math.pi/2), (24,math.pi)):
        obj.rotation_euler.z = angle
        obj.keyframe_insert(data_path="rotation_euler", index=2, frame=frame)
    for frame, angle in ((1,0), (12,math.pi/2), (24,math.pi)):
        scene.frame_set(frame)
        check("rotation_frame_"+str(frame), abs(obj.rotation_euler.z-angle)<1e-5)
    geometry_nodes_test()
    rig_test(scene)
    bpy.ops.mesh.primitive_plane_add(size=200)
    bpy.context.object.data.materials.append(material("Studio floor", (.055,.07,.09),0,.45))
    bpy.ops.object.camera_add(location=(3.4,-4.6,3.8))
    camera = bpy.context.object
    camera.data.lens = 48
    aim(camera,(0,0,.2))
    scene.camera = camera
    for pos, energy, size in (((2,-3,5),850,4),((-3,1,4),1000,3),((1,4,3),650,2)):
        bpy.ops.object.light_add(type="AREA", location=pos)
        light = bpy.context.object
        light.data.energy, light.data.shape, light.data.size = energy,"DISK",size
        aim(light,(0,0,0))
    scene.world = bpy.data.worlds.new("Studio world")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get("Background").inputs["Strength"].default_value = .25
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 640,480
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"production.blend"))
    check("blend_saved", (OUT/"production.blend").stat().st_size>0)
    for frame in (1,12,24):
        scene.frame_set(frame)
        # Offset the camera to produce distinct inspection views.
        camera.location = (3.4,-4.6,3.8) if frame != 24 else (-3.4,-4.6,4.8)
        aim(camera,(0,0,.2))
        path = OUT / ("frame_%03d.png" % frame)
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        check("render_"+str(frame), path.is_file() and path.stat().st_size>1000,
              bytes=path.stat().st_size if path.exists() else 0)
    bpy.ops.wm.open_mainfile(filepath=str(OUT/"production.blend"))
    check("blend_roundtrip", bpy.data.objects.get("Precision gear") is not None
          and bpy.context.scene.camera is not None)

try:
    main()
    REPORT["passed"] = True
except Exception:
    REPORT["passed"] = False
    REPORT["error"] = traceback.format_exc()
    raise
finally:
    (OUT/"report.json").write_text(json.dumps(REPORT, indent=2)+"\n")
