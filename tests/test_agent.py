import unittest
from agent.loop import validate_critique,RUBRIC,rank

class AgentTests(unittest.TestCase):
    def test_invalid_scores(self):
        valid={"scores":{k:None if k=="motion_and_deformation" else 8 for k in RUBRIC},
               "defects":[],"recommendation":"candidate","summary":"test"}
        self.assertEqual(validate_critique(valid,False),valid)
        with self.assertRaises(ValueError): validate_critique(valid,True)
        valid["scores"]["shape_and_proportion"]=True
        with self.assertRaises(ValueError): validate_critique(valid,False)
    def test_technical_flags_override_score(self):
        a={"flags":[],"critique":{"defects":[]},"score":5}
        b={"flags":["empty"],"critique":{"defects":[]},"score":10}
        self.assertGreater(rank(a),rank(b))
