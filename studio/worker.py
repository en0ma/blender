"""Headless Blender worker: all Blender Python features available to trusted code."""
import json
import math
import os
from pathlib import Path
import re
import sys
import traceback
import bpy

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.vision import frame_camera,render_inspection,visual_gate
from engine.inspection import inspect_mesh

OUT=Path(os.environ["BLENDER_STUDIO_ATTEMPT"])
req=json.loads((OUT/"request.json").read_text())

def inventory(detail=False):
    bpy.context.view_layer.update()
    scene=bpy.context.scene
    objs=[]
    for obj in list(scene.objects)[:500]:
        item={"name":obj.name,"type":obj.type,"location":list(obj.location),
              "dimensions":list(obj.dimensions),"parent":obj.parent.name if obj.parent else None,
              "materials":[m.name if m else None for m in getattr(obj.data,"materials",[])],
              "modifiers":[{"name":m.name,"type":m.type} for m in obj.modifiers],
              "animated":bool(obj.animation_data and (obj.animation_data.action or obj.animation_data.nla_tracks or obj.animation_data.drivers))}
        if obj.type=="ARMATURE":
            item["bones"]=[b.name for b in obj.data.bones][:200]
        if detail and obj.type=="MESH":
            item["mesh"]=inspect_mesh(obj)
        objs.append(item)
    return {"blender_version":bpy.app.version_string,"scene":scene.name,
            "frame":scene.frame_current,"frame_range":[scene.frame_start,scene.frame_end],
            "fps":scene.render.fps/scene.render.fps_base,"object_count":len(scene.objects),
            "objects":objs,"truncated":len(scene.objects)>500,
            "camera":scene.camera.name if scene.camera else None,
            "action_count":len(bpy.data.actions),
            "animation_datablocks":sum(bool(getattr(d,"animation_data",None) and
                (d.animation_data.action or d.animation_data.nla_tracks or d.animation_data.drivers))
                for d in list(bpy.data.shape_keys)+list(bpy.data.materials)+list(bpy.data.scenes)
                    +list(bpy.data.meshes)+list(bpy.data.armatures)+list(bpy.data.node_groups)),
            "uv_mesh_count":sum(bool(o.data.uv_layers) for o in scene.objects if o.type=="MESH")}

def properties(rna):
    rows=[]
    for p in list(rna.properties)[:200]:
        item={"name":p.identifier,"type":p.type,"description":p.description,
              "readonly":p.is_readonly}
        if p.type=="ENUM":
            item["enum"]=[i.identifier for i in p.enum_items][:100]
        rows.append(item)
    return rows

def api(symbol):
    if not isinstance(symbol,str) or len(symbol)>120:
        raise ValueError("Invalid API symbol")
    if symbol=="bpy.types":
        return {"symbol":symbol,"names":[x for x in dir(bpy.types) if not x.startswith("_")]}
    if symbol=="bpy.ops":
        return {"symbol":symbol,"names":[x for x in dir(bpy.ops) if not x.startswith("_")]}
    if re.fullmatch(r"bpy\.types\.[A-Za-z][A-Za-z0-9_]*",symbol):
        t=getattr(bpy.types,symbol.split(".")[-1])
        return {"symbol":symbol,"description":t.bl_rna.description,
                "properties":properties(t.bl_rna),
                "methods":[{"name":f.identifier,"description":f.description,
                            "parameters":[{"name":p.identifier,"type":p.type,
                                           "output":p.is_output} for p in f.parameters]}
                           for f in list(t.bl_rna.functions)[:100]]}
    if re.fullmatch(r"bpy\.ops\.[a-z][a-z0-9_]*",symbol):
        module=getattr(bpy.ops,symbol.split(".")[-1])
        return {"symbol":symbol,"names":[x for x in dir(module) if not x.startswith("_")]}
    if re.fullmatch(r"bpy\.ops\.[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*",symbol):
        _,_,module,name=symbol.split(".")
        op=getattr(getattr(bpy.ops,module),name)
        rna=op.get_rna_type()
        return {"symbol":symbol,"description":rna.description,"properties":properties(rna),
                "poll":bool(op.poll())}
    raise ValueError("Use bpy.types, bpy.types.Type, bpy.ops, bpy.ops.module or bpy.ops.module.operator")

def render():
    scene=bpy.context.scene
    frame=req.get("frame",scene.frame_current)
    resolution=req.get("resolution",512)
    if type(frame) is not int or not -100000<=frame<=100000:
        raise ValueError("Invalid frame")
    if type(resolution) is not int or not 128<=resolution<=1024:
        raise ValueError("Invalid resolution")
    scene.frame_set(frame)
    scene.render.resolution_x=scene.render.resolution_y=resolution
    scene.render.resolution_percentage=100
    scene.render.use_border=False
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=16
    scene.cycles.use_denoising=True
    direction=req.get("direction")
    if direction is not None:
        if not isinstance(direction,list) or len(direction)!=3 or any(type(x) not in (int,float) or not math.isfinite(x) for x in direction):
            raise ValueError("Invalid direction")
        names=req.get("objects")
        if names is not None and (not isinstance(names,list) or not names or any(not isinstance(n,str) for n in names)):
            raise ValueError("Invalid object selection")
        objects=[scene.objects[n] for n in names] if names is not None else [
            o for o in scene.objects if o.type=="MESH" and not o.hide_render]
        bpy.ops.object.camera_add()
        camera=bpy.context.object
        frame_camera(scene,camera,objects,direction)
    elif scene.camera is None:
        raise ValueError("Scene has no camera; specify a direction")
    # This is an inspection override; never saved to the source revision.
    m,_=render_inspection(scene,OUT/"preview.png")
    return {"frame":frame,"metrics":m,"technical_flags":visual_gate(m),
            "note":"Image flags are not aesthetic scores; alpha includes all visible geometry."}

def main():
    if "input" in req:
        bpy.ops.wm.open_mainfile(filepath=req["input"],load_ui=False,use_scripts=False)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    action=req["action"]
    if action=="api":
        return api(req["symbol"])
    if action=="inspect":
        return inventory(req.get("detail",False))
    if action=="render":
        return render()
    if action=="execute":
        # Deliberately unrestricted, explicitly opt-in and local-only.
        namespace={"__name__":"__main__","bpy":bpy,"output_dir":OUT}
        exec(compile(req["code"],"<trusted-agent>","exec"),namespace,namespace)
    elif action!="create":
        raise ValueError("Unknown action")
    result=inventory()
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT/"candidate.blend"))
    return result

try:
    result={"ok":True,"data":main()}
except Exception:
    result={"ok":False,"error":traceback.format_exc()}
    raise
finally:
    (OUT/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
