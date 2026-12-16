"""Deterministic render inspection and camera framing for Blender.

Alpha masks require transparent-film RGBA renders with no visible ground.
These are technical measurements, not a semantic vision model.
"""
import math
from pathlib import Path

import bpy
from mathutils import Vector


def evaluated_bounds(objects):
    """World-space bounds of evaluated mesh objects, including modifiers."""
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    points = []
    for obj in objects:
        if obj.type != "MESH":
            raise ValueError("Only mesh objects are supported")
        ev = obj.evaluated_get(depsgraph)
        points.extend(ev.matrix_world @ Vector(p) for p in ev.bound_box)
    if not points or any(not math.isfinite(v) for p in points for v in p):
        raise ValueError("Missing or invalid geometry bounds")
    return points


def frame_camera(scene, camera, objects, direction, margin=0.12):
    """Fit an orthographic camera to projected evaluated bounds.

    margin is the minimum fractional border on each axis. Supports
    rectangular renders with square pixels and no render-region crop.
    """
    if not 0 < margin < .45:
        raise ValueError("Invalid framing margin")
    if scene.render.pixel_aspect_x != scene.render.pixel_aspect_y:
        raise ValueError("Square pixels required")
    d = Vector(direction)
    if len(d) != 3 or not all(math.isfinite(v) for v in d) or d.length < 1e-8:
        raise ValueError("Invalid camera direction")
    d.normalize()
    points = evaluated_bounds(objects)
    q = (-d).to_track_quat("-Z", "Y")
    right = q @ Vector((1, 0, 0))
    up = q @ Vector((0, 1, 0))
    def limits(axis):
        values = [p.dot(axis) for p in points]
        return min(values), max(values)
    x0,x1 = limits(right)
    y0,y1 = limits(up)
    z0,z1 = limits(d)
    center = right*((x0+x1)/2) + up*((y0+y1)/2) + d*((z0+z1)/2)
    aspect = scene.render.resolution_x / scene.render.resolution_y
    width, height = x1-x0, y1-y0
    scale = max(width, height*aspect) if aspect>=1 else max(height, width/aspect)
    scale /= 1-2*margin
    if scale <= 1e-8:
        raise ValueError("Zero-size camera target")
    distance = max(scale*2, z1-z0+1)
    camera.location = center+d*distance
    camera.rotation_euler = q.to_euler()
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = scale
    camera.data.shift_x = camera.data.shift_y = 0
    camera.data.clip_start = .001
    camera.data.clip_end = distance + (z1-z0) + scale + 1
    scene.camera = camera
    scene.render.use_border = False
    return {"center":list(center),"ortho_scale":scale,"direction":list(d)}


def inspect_rgba(width, height, pixels, threshold=.5):
    """Return metrics and a binary silhouette from a flat RGBA array."""
    if width<=0 or height<=0 or len(pixels)!=width*height*4:
        raise ValueError("Invalid RGBA buffer")
    if not 0 < threshold <= 1:
        raise ValueError("Invalid alpha threshold")
    mask=bytearray(width*height)
    x0,y0,x1,y1=width,height,-1,-1
    count=0
    light_sum=0.
    lo,hi=float("inf"),float("-inf")
    finite=True
    for i in range(width*height):
        r,g,b,a=pixels[i*4:i*4+4]
        if not all(math.isfinite(v) for v in (r,g,b,a)):
            finite=False
            continue
        if a < threshold:
            continue
        mask[i]=1
        count+=1
        x,y=i%width,i//width
        x0,y0,x1,y1=min(x0,x),min(y0,y),max(x1,x),max(y1,y)
        l=.2126*r+.7152*g+.0722*b
        light_sum+=l
        lo,hi=min(lo,l),max(hi,l)
    margins=[x0/width,y0/height,(width-1-x1)/width,(height-1-y1)/height] if count else None
    metrics={"width":width,"height":height,"finite":finite,
             "foreground_pixels":count,"coverage":count/(width*height),
             "bbox":[x0,y0,x1+1,y1+1] if count else None,
             "margins":margins,"touches_border":bool(count and min(margins)==0),
             "mean_luminance":light_sum/count if count else None,
             "luminance_range":hi-lo if count else None}
    return metrics,mask


def inspect_png(path):
    """Load the render artifact, not a viewport screenshot."""
    img=bpy.data.images.load(str(Path(path).resolve()),check_existing=False)
    try:
        w,h=img.size
        if img.channels!=4:
            raise ValueError("Expected RGBA image")
        return inspect_rgba(w,h,img.pixels[:])
    finally:
        bpy.data.images.remove(img)


def visual_gate(metrics, min_coverage=.025, max_coverage=.85, min_margin=.025):
    defects=[]
    if not metrics["finite"]:
        defects.append("nonfinite_pixels")
    if not metrics["foreground_pixels"]:
        defects.append("empty_render")
    else:
        if metrics["coverage"]<min_coverage:
            defects.append("subject_too_small")
        if metrics["coverage"]>max_coverage:
            defects.append("excessive_coverage")
        if min(metrics["margins"])<min_margin:
            defects.append("clipped_or_tight_framing")
        if metrics["mean_luminance"]<.005:
            defects.append("near_black_subject")
    return defects


def silhouette_iou(a,b):
    """Mask intersection over union. Empty/empty is undefined, not a pass."""
    if len(a)!=len(b):
        raise ValueError("Mask sizes differ")
    intersection=sum(bool(x and y) for x,y in zip(a,b))
    union=sum(bool(x or y) for x,y in zip(a,b))
    return intersection/union if union else None


def render_inspection(scene,path):
    """Write an RGBA inspection render and return metrics and mask."""
    scene.render.film_transparent=True
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGBA"
    scene.render.filepath=str(Path(path).resolve())
    bpy.ops.render.render(write_still=True)
    return inspect_png(path)
