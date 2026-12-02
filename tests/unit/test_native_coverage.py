import unittest
from reverseforge_app.core import native_coverage as C,native_specification as S
class CoverageTests(unittest.TestCase):
    def test_conservative_statuses(self):
        spec=S.build({"templates":[{"type":"menu","id":1,"tree":[{"label":"Extract archive"},{"label":"Overwrite"},{"label":"Pause"},{"label":"Cancel"},{"label":"Split files"}]}]},"a"*64)
        ids={x["label"]:x["id"] for x in spec["records"]}
        def action(name,outcome,end=1):
            return {"feature_id":ids[name],"start_sample":0,"end_sample":end,"user_outcome":outcome}
        runtime={"target_sha256":"a"*64,"target_file_unchanged":True,"samples":[{"processes":[{}]},{"processes":[{}]}],"actions":[action("Extract archive","observed success"),action("Overwrite","observed failure"),action("Overwrite","observed success"),action("Pause","observed success",None),action("Cancel","cancelled")]}
        r=C.build(spec,runtime)
        self.assertEqual(r["counts"],{"reported success":1,"mixed reported outcomes":1,"incomplete checkpoint":1,"uncertain or cancelled":1,"not attempted":1})
        self.assertEqual(r["verified_requirements"],0)
        self.assertEqual(len(r["next_checks"]),5)
        self.assertEqual(r["next_checks"][-1]["status"],"reported success")
        self.assertIn("archive operations",r["areas"])
        runtime["target_file_unchanged"]=False
        self.assertEqual(C.build(spec,runtime)["counts"]["target integrity uncertain"],4)
    def test_bad_hash(self):
        with self.assertRaises(ValueError):C.build({"target_sha256":"a"},{"target_sha256":"b"})
