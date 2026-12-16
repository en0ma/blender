"""Measure evaluated geometry; no claim of artistic or self-intersection quality."""
import math
import bpy
import bmesh

def inspect_mesh(obj):
    bpy.context.view_layer.update()
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        # Report physical measurements in world coordinates.
        bm.transform(evaluated.matrix_world)
        unseen = set(bm.verts)
        components = 0
        while unseen:
            components += 1
            todo = [unseen.pop()]
            while todo:
                v = todo.pop()
                for edge in v.link_edges:
                    other = edge.other_vert(v)
                    if other in unseen:
                        unseen.remove(other)
                        todo.append(other)
        finite = all(math.isfinite(c) for v in bm.verts for c in v.co)
        return dict(vertices=len(bm.verts), edges=len(bm.edges), faces=len(bm.faces),
                    components=components, finite=finite,
                    boundary_edges=sum(e.is_boundary for e in bm.edges),
                    nonmanifold_edges=sum(not e.is_manifold for e in bm.edges),
                    loose_vertices=sum(not v.link_edges for v in bm.verts),
                    degenerate_faces=sum(f.calc_area()<1e-10 for f in bm.faces),
                    inconsistent_edges=sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
                    surface_area=sum(f.calc_area() for f in bm.faces),
                    signed_volume=bm.calc_volume(signed=True))
    finally:
        bm.free()
        evaluated.to_mesh_clear()

def solid_pass(m, components=1):
    return (m["finite"] and m["faces"]>0 and m["components"]==components
            and m["nonmanifold_edges"]==m["loose_vertices"]==m["degenerate_faces"]
            ==m["inconsistent_edges"]==0 and m["signed_volume"]>0)
