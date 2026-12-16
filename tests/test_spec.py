import unittest
from production.spec import normalize,plan
from production.jobs import job_path

class SpecTests(unittest.TestCase):
    def test_valid(self):
        s=normalize({"skill":"annular_part"})
        self.assertEqual(s["parameters"]["radius"],1.0)
        self.assertIn("validate_geometry",plan(s)["steps"])
    def test_rejected(self):
        for spec in ({"skill":"execute_python"},{"skill":"annular_part","script":"x"},
                     {"skill":"annular_part","parameters":{"radius":True}},
                     {"skill":"annular_part","parameters":{"radius":float("nan")}},
                     {"skill":"annular_part","resolution":9000},
                     {"skill":"annular_part","views":["../../secret"]},
                     {"skill":"organic_sculpture","parameters":{"lobes":2.5}}):
            with self.subTest(spec=spec),self.assertRaises(ValueError):
                normalize(spec)
    def test_robot(self):
        s=normalize({"skill":"industrial_robot"})
        self.assertIn("validate_motion",plan(s)["steps"])
        with self.assertRaises(ValueError):
            normalize({"skill":"industrial_robot","turntable":True})
        with self.assertRaises(ValueError):
            normalize({"skill":"industrial_robot","parameters":{"scale":5}})
    def test_car(self):
        s=normalize({"skill":"concept_car"})
        self.assertIn("animate_vehicle_roll",plan(s)["steps"])
        for spec in ({"skill":"concept_car","turntable":True},
                     {"skill":"concept_car","parameters":{"paint_red":1.5}},
                     {"skill":"concept_car","parameters":{"scale":.1}}):
            with self.assertRaises(ValueError):
                normalize(spec)
    def test_paths(self):
        with self.assertRaises(ValueError):
            job_path("../../secret")

if __name__=="__main__":
    unittest.main()
