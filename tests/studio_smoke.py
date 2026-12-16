"""Exercise dynamic modeling, API discovery, visual feedback and rollback via MCP."""
import asyncio
from datetime import timedelta
import json
import os
from pathlib import Path
import sys
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    root=Path(__file__).resolve().parents[1]
    params=StdioServerParameters(command=sys.executable,args=["-m","studio.mcp_server"],
                                 cwd=str(root),env=dict(os.environ,BLENDER_TRUSTED_CODE="1"))
    async with stdio_client(params) as (read,write):
        async with ClientSession(read,write,read_timeout_seconds=timedelta(seconds=360)) as session:
            await session.initialize()
            async def call(name,args):
                result=await session.call_tool(name,args)
                assert not result.isError,result
                return json.loads(result.content[0].text)
            s=await call("create_scene",{})
            sid=s["session_id"]
            api=await call("discover_api",{"session_id":sid,"revision":0,
                                          "symbol":"bpy.types.ArrayModifier"})
            assert api["ok"] and any(p["name"]=="count" for p in api["report"]["data"]["properties"])
            # Not a registered recipe: original native curve with bevel geometry.
            code="""
import math
curve=bpy.data.curves.new('Spiral path','CURVE')
curve.dimensions='3D'
curve.bevel_depth=.065
curve.bevel_resolution=4
curve.use_fill_caps=True
spline=curve.splines.new('POLY')
spline.points.add(119)
for i,p in enumerate(spline.points):
    t=i/119*math.pi*5
    p.co=(math.cos(t)*.8,math.sin(t)*.8,i/119*2,1)
obj=bpy.data.objects.new('Original spiral',curve)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active=obj
obj.select_set(True)
bpy.ops.object.convert(target='MESH')
obj=bpy.context.object
obj.name='Original spiral'
bpy.ops.object.light_add(type='AREA',location=(3,-4,5))
light=bpy.context.object
light.data.energy=1000
light.data.size=4
from mathutils import Vector
light.rotation_euler=(Vector((0,0,1))-light.location).to_track_quat('-Z','Y').to_euler()
bpy.context.scene.world=bpy.data.worlds.new('World')
bpy.context.scene.world.use_nodes=True
bpy.context.scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.6
"""
            a=await call("execute_bpy",{"session_id":sid,"expected_revision":0,"code":code})
            assert a["ok"] and a["revision"]==1,a
            r=await call("render_scene",{"session_id":sid,"revision":1,"direction":[3,-5,2],"resolution":256})
            assert r["ok"] and r["report"]["data"]["metrics"]["foreground_pixels"]>0,r
            img=await session.call_tool("view_render",{"session_id":sid,"attempt_id":r["attempt_id"]})
            assert not img.isError and any(c.type=="image" for c in img.content)
            b=await call("execute_bpy",{"session_id":sid,"expected_revision":1,
                "code":"o=bpy.data.objects['Original spiral']; o.scale=(1.3,1.3,1.3); o.keyframe_insert(data_path='scale',frame=1); o.scale=(1,1,1); o.keyframe_insert(data_path='scale',frame=24)"})
            assert b["ok"] and b["revision"]==2,b
            inv=await call("inspect_scene",{"session_id":sid,"revision":2,"detail":True})
            assert inv["ok"] and any(o["name"]=="Original spiral" and o["animated"] and o["mesh"]["faces"]>0
                                      for o in inv["report"]["data"]["objects"])
            bad=await call("execute_bpy",{"session_id":sid,"expected_revision":2,
                "code":"bpy.data.objects.remove(bpy.data.objects['Original spiral'],do_unlink=True); raise RuntimeError('intentional failure')"})
            assert not bad["ok"] and bad["head"]==2,bad
            stale=await session.call_tool("execute_bpy",{"session_id":sid,"expected_revision":1,"code":"pass"})
            assert stale.isError
            s=await call("checkout_revision",{"session_id":sid,"expected_revision":2,"revision":1})
            assert s["head"]==1 and len(s["history"])==3
            c=await call("execute_bpy",{"session_id":sid,"expected_revision":1,
                "code":"bpy.data.objects['Original spiral'].location.x=.2"})
            assert c["ok"] and c["revision"]==3,c
            print("Trusted studio MCP regression passed:",sid)

if __name__=="__main__":
    asyncio.run(main())
