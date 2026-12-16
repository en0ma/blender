"""Scripted provider, REAL Blender render/critique/rollback integration.

This is an orchestration test, not evidence of live model intelligence.
"""
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from agent.loop import run,RUBRIC
from studio import sessions

class Planner:
    def __init__(self): self.i=0
    def complete(self,system,prompt,images):
        self.i+=1
        if self.i==1:
            return {"action":"discover","symbol":"bpy.types.SubsurfModifier"}
        if self.i==2:
            return {"action":"edit","message":"Original editable geometry","code":"""
import bpy
from mathutils import Vector
bpy.ops.mesh.primitive_uv_sphere_add(radius=1)
o=bpy.context.object
o.name='Review subject'
bpy.ops.object.light_add(type='AREA',location=(3,-4,5))
l=bpy.context.object
l.data.energy=900
l.data.size=4
l.rotation_euler=(-l.location).to_track_quat('-Z','Y').to_euler()
bpy.context.scene.world=bpy.data.worlds.new('World')
bpy.context.scene.world.use_nodes=True
bpy.context.scene.world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.6
"""}
        assert images and all(Path(p).read_bytes().startswith(b"\x89PNG") for _,p in images)
        if self.i==3:
            return {"action":"edit","message":"Test failed script","code":"raise RuntimeError('intentional')"}
        if self.i==4:
            return {"action":"edit","message":"Deliberate quality regression","code":"bpy.data.objects['Review subject'].scale=(.15,1,1)"}
        assert '"current_revision": 1' in prompt
        return {"action":"edit","message":"Targeted refinement","code":"bpy.data.objects['Review subject'].scale=(1,1,1.15)"}

class Critic:
    def __init__(self): self.i=0
    def complete(self,system,prompt,images):
        self.i+=1
        assert len(images)>=4
        assert all(Path(p).read_bytes().startswith(b"\x89PNG") for _,p in images)
        score=(6,3,9)[self.i-1]
        defects=[] if score==9 else [{"severity":"major","location":"silhouette",
                  "observation":"Scripted test defect","fix":"Refine proportions"}]
        return {"scores":{k:None if k=="motion_and_deformation" else score for k in RUBRIC},
                "defects":defects,"recommendation":"candidate" if score==9 else "revise",
                "summary":"Scripted test assessment; not artistic evidence"}

def main():
    os.environ["BLENDER_TRUSTED_CODE"]="1"
    os.environ["BLENDER_AGENT_ALLOW_GENERATED_CODE"]="1"
    p,c=Planner(),Critic()
    r=run("A rounded studio study",p,c,max_actions=5,resolution=128)
    assert r["status"]=="candidate_for_human_review",r
    assert r["best_revision"]==3 and p.i==5 and c.i==3,r
    assert not r["actions"][2]["execution"]["ok"]
    assert r["actions"][3]["rolled_back_to"]==1
    assert sessions.state(r["session_id"])["head"]==3
    assert Path(r["scene_path"]).is_file()
    print("Scripted agent orchestration passed:",r["session_id"])

if __name__=="__main__":
    main()
