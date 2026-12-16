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

class ApprovalRules(unittest.TestCase):
    def test_explicit_approval_and_rejection(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from studio import sessions
        from agent import character_pipeline as p
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); folder=root/"character-pipeline"; folder.mkdir()
            blend=root/"candidate.blend"; blend.write_bytes(b"scene")
            report=root/"report.json"; report.write_text("{}")
            pending={"stage":"blockout","revision":1,"scene_sha256":p.digest(blend),
                     "report":str(report),"report_sha256":p.digest(report)}
            initial={"stage_index":0,"pending":pending,"approved":[],"attempts":[],"last_approved_revision":0}
            sessions.write_json(folder/"state.json",initial)
            with patch.object(p,"directory",return_value=folder), patch.object(sessions,"enabled"), patch.object(sessions,"folder",return_value=root), patch.object(sessions,"state",return_value={"head":1}), patch.object(sessions,"snapshot",return_value=blend), patch.object(sessions,"checkout") as checkout:
                with self.assertRaises(ValueError): p.decide("s",2,approve=True,reviewer="operator",notes="reviewed")
                with self.assertRaises(ValueError): p.decide("s",1,approve=True,reviewer="",notes="reviewed")
                rejected=p.decide("s",1,approve=False,reviewer="operator",notes="proportions need correction")
                self.assertEqual(rejected["stage_index"],0)
                checkout.assert_called_once_with("s",1,0)
                sessions.write_json(folder/"state.json",initial)
                blend.write_bytes(b"altered")
                with self.assertRaises(ValueError): p.decide("s",1,approve=True,reviewer="operator",notes="reviewed")
                blend.write_bytes(b"scene")
                approved=p.decide("s",1,approve=True,reviewer="operator",notes="reviewed all required views")
                self.assertEqual(approved["stage_index"],1)
                self.assertEqual(approved["last_approved_revision"],1)
                self.assertIsNone(approved["pending"])
