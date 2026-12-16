"""Deterministic geometric construction using native Blender meshes."""
import math
import bpy
import bmesh
from mathutils import Vector

def mesh_object(name, vertices, faces):
    mesh = bpy.data.meshes.new(name + " mesh")
    try:
        mesh.from_pydata(vertices, [], faces)
        if mesh.validate(verbose=False):
            raise ValueError("Invalid mesh construction")
        mesh.update()
        bm = bmesh.new()
        try:
            bm.from_mesh(mesh)
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            bm.to_mesh(mesh)
        finally:
            bm.free()
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        return obj
    except Exception:
        bpy.data.meshes.remove(mesh)
        raise

def lathe(name, profile, segments=96):
    """Revolve a closed (radius,z) polygon; positive radii only.
    Profile must be simple and ordered around its cross section.
    """
    profile = [(float(r), float(z)) for r,z in profile]
    if segments < 8 or len(profile) < 3 or any(
            r <= 0 or not math.isfinite(r) or not math.isfinite(z)
            for r,z in profile):
        raise ValueError("Invalid annular profile or segment count")
    if len(set(profile)) != len(profile):
        raise ValueError("Repeated profile point")
    n = len(profile)
    vertices = [(r*math.cos(2*math.pi*i/segments),
                 r*math.sin(2*math.pi*i/segments), z)
                for i in range(segments) for r,z in profile]
    faces = [(i*n+j, ((i+1)%segments)*n+j,
              ((i+1)%segments)*n+(j+1)%n, i*n+(j+1)%n)
             for i in range(segments) for j in range(n)]
    return mesh_object(name, vertices, faces)

def sweep_tube(name, path, radius=.15, sides=24):
    """Sweep a circular section along an open polyline with transported frames.
    End caps close the mesh. Path must not fold back or self-intersect.
    """
    points = [Vector(p) for p in path]
    if len(points)<2 or not math.isfinite(radius) or radius<=0 or sides<3:
        raise ValueError("Invalid sweep parameters")
    if any(not all(math.isfinite(c) for c in p) for p in points):
        raise ValueError("Nonfinite path")
    edges = [b-a for a,b in zip(points,points[1:])]
    if any(e.length < 1e-8 for e in edges):
        raise ValueError("Repeated path point")
    edges = [e.normalized() for e in edges]
    tangents = [edges[0]]
    for a,b in zip(edges,edges[1:]):
        if a.dot(b)<-.999:
            raise ValueError("Path reverses direction")
        tangents.append((a+b).normalized())
    tangents.append(edges[-1])
    axis = min((Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1))),
               key=lambda v: abs(v.dot(tangents[0])))
    normal = tangents[0].cross(axis).normalized()
    verts = []
    for i,(p,t) in enumerate(zip(points,tangents)):
        if i:
            normal = tangents[i-1].rotation_difference(t) @ normal
            normal = (normal-t*normal.dot(t)).normalized()
        binormal = t.cross(normal).normalized()
        for j in range(sides):
            a = 2*math.pi*j/sides
            verts.append(tuple(p+radius*(math.cos(a)*normal+math.sin(a)*binormal)))
    faces = [(i*sides+j,i*sides+(j+1)%sides,
              (i+1)*sides+(j+1)%sides,(i+1)*sides+j)
             for i in range(len(points)-1) for j in range(sides)]
    faces.extend((tuple(reversed(range(sides))),
                  tuple(range((len(points)-1)*sides,len(points)*sides))))
    return mesh_object(name,verts,faces)

def boolean_difference(target, cutter):
    """Add an exact Boolean difference; keep the input mesh editable."""
    mod = target.modifiers.new("Precision cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cutter
    cutter.hide_render = True
    cutter.display_type = "WIRE"
    return mod
