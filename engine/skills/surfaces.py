"""Editable organic lofts with predictable topology and UV islands."""
import math
import bpy
from engine.geometry import mesh_object

def organic_loft(name, sections, sides=48, subdivision=2, lobes=0, amplitude=0.0):
    """Loft ordered (z, radius_x, radius_y, center_x, center_y, twist) sections.

    Closed end caps and quad side walls. The UV side strip and two cap
    islands are packed separately. This is not a general retopology solver.
    """
    sections = [tuple(map(float, s)) for s in sections]
    if (len(sections)<3 or sides<8 or not 0<=subdivision<=3
            or not 0<=amplitude<.3 or not isinstance(lobes,int) or lobes<0):
        raise ValueError("Invalid loft settings")
    for i,s in enumerate(sections):
        if (len(s)!=6 or not all(math.isfinite(v) for v in s)
                or min(s[1:3])<=0 or (i and s[0]<=sections[i-1][0])):
            raise ValueError("Sections must have finite positive radii and increasing z")
    verts=[]
    for z,rx,ry,cx,cy,twist in sections:
        for j in range(sides):
            a=2*math.pi*j/sides
            scale=1+amplitude*math.cos(lobes*a)
            x,y=rx*scale*math.cos(a),ry*scale*math.sin(a)
            verts.append((cx+x*math.cos(twist)-y*math.sin(twist),
                          cy+x*math.sin(twist)+y*math.cos(twist),z))
    n=len(sections)
    faces=[(i*sides+j,i*sides+(j+1)%sides,
            (i+1)*sides+(j+1)%sides,(i+1)*sides+j)
           for i in range(n-1) for j in range(sides)]
    faces.extend((tuple(reversed(range(sides))),
                  tuple(range((n-1)*sides,n*sides))))
    obj=mesh_object(name,verts,faces)
    mesh=obj.data
    uv=mesh.uv_layers.new(name="Production UV")
    # Use indices rather than polygon order after BMesh normal recalculation.
    z0,z1=sections[0][0],sections[-1][0]
    for face in mesh.polygons:
        rings={v//sides for v in face.vertices}
        js={v%sides for v in face.vertices}
        cap=len(rings)==1
        seam=0 in js and sides-1 in js
        for li in face.loop_indices:
            v=mesh.loops[li].vertex_index
            i,j=divmod(v,sides)
            if cap:
                a=2*math.pi*j/sides
                u=(.24 if i==0 else .76)+.105*math.cos(a)
                # Reverse bottom island for consistent outward winding.
                t=.14+(-1 if i==0 else 1)*.105*math.sin(a)
            else:
                u=.04+.92*((sides if seam and j==0 else j)/sides)
                t=.30+.66*(sections[i][0]-z0)/(z1-z0)
            uv.data[li].uv=(u,t)
        face.use_smooth=not cap
    for edge in mesh.edges:
        a,b=edge.vertices
        i,j=divmod(a,sides)
        k,l=divmod(b,sides)
        edge.use_seam=(i==k and i in (0,n-1)) or (j==l==0)
    if subdivision:
        mod=obj.modifiers.new("Organic surface refinement","SUBSURF")
        mod.subdivision_type="CATMULL_CLARK"
        mod.levels=mod.render_levels=subdivision
        mod.uv_smooth="PRESERVE_BOUNDARIES"
    return obj

def inspect_uv(obj):
    """Measure base-mesh UV bounds and polygon area; not an overlap detector."""
    mesh=obj.data
    layer=mesh.uv_layers.active
    if layer is None:
        return dict(present=False,finite=False,in_bounds=False,degenerate_faces=len(mesh.polygons))
    coords=[tuple(d.uv) for d in layer.data]
    finite=all(math.isfinite(c) for p in coords for c in p)
    in_bounds=finite and all(-1e-6<=c<=1+1e-6 for p in coords for c in p)
    areas=[]
    for poly in mesh.polygons:
        pts=[coords[i] for i in poly.loop_indices]
        areas.append(abs(sum(a[0]*b[1]-a[1]*b[0] for a,b in
                             zip(pts,pts[1:]+pts[:1])))*.5)
    return dict(present=True,finite=finite,in_bounds=in_bounds,
                degenerate_faces=sum(not math.isfinite(a) or a<1e-10 for a in areas),
                total_uv_area=sum(areas) if finite else None)
