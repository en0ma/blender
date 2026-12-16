import unittest
from agent.character_pipeline import STAGES,stage_flags,stage_spec

class PipelineRules(unittest.TestCase):
    def setUp(self):
        self.mesh={"type":"MESH","modifiers":[],"animated":False}
        self.rig={"type":"ARMATURE","modifiers":[],"animated":False}
    def inv(self,*objects,**kw):
        return {"objects":list(objects),"uv_mesh_count":1,**kw}
    def test_order(self):
        self.assertEqual([s[0] for s in STAGES],["blockout","sculpt","costume","retopology","surfacing","character_approval","rigging","animation","scene"])
        self.assertFalse(stage_spec(5)["allow_rig"])
        self.assertFalse(stage_spec(6)["allow_animation"])
        self.assertTrue(stage_spec(7)["allow_animation"])
    def test_static(self):
        self.assertEqual(stage_flags("sculpt",self.inv(self.mesh)),[])
        self.assertIn("rig_before_character_approval",stage_flags("sculpt",self.inv(self.mesh,self.rig)))
        self.assertIn("animation_before_rig_approval",stage_flags("character_approval",self.inv(self.mesh,action_count=1)))
        self.assertIn("animation_before_rig_approval",stage_flags("rigging",self.inv(self.mesh,self.rig,animation_datablocks=1)))
    def test_rig_and_animation(self):
        self.assertEqual(stage_flags("rigging",self.inv(self.mesh,self.rig)),[])
        self.assertEqual(stage_flags("animation",self.inv(self.mesh,self.rig,action_count=1)),[])
        self.assertIn("missing_armature",stage_flags("animation",self.inv(self.mesh)))
    def test_evidence(self):
        self.assertIn("inventory_truncated",stage_flags("blockout",self.inv(self.mesh,truncated=True)))
        self.assertIn("missing_uv_mesh",stage_flags("retopology",{"objects":[self.mesh],"uv_mesh_count":0}))
        self.assertIn("no_mesh",stage_flags("blockout",self.inv()))
