import tempfile,unittest,json,zipfile
from pathlib import Path
from reverseforge_app.core import native_specification as S,native_runtime as R
from reverseforge_app.ui.native_workspace import combined

class NativeSpecificationTests(unittest.TestCase):
    def fixture(self):
        return {"templates":[{"type":"menu","id":1,"language":1033,"tree":[{"label":"&File","id":2,"popup":True,"children":[{"label":"&Open\tEnter","id":3},{"label":"Split file...","id":4}]}]},
            {"type":"dialog","id":2,"language":1033,"title":"Progress","control_details":[{"id":4,"class":"#128","label":"Cancel"},{"id":5,"class":"#128","label":"&Pause"},{"id":6,"class":"#130","label":"C:\\Users\\private\\secret.txt"}]},
            {"type":"string table","id":3,"language":1033,"relevant_labels":["Update archive","password=secret"]}]}
    def test_resources_are_not_verified(self):
        spec=S.build(self.fixture(),"a"*64)
        self.assertEqual(spec["counts"]["menu command"],2)
        self.assertEqual(spec["counts"]["dialog control"],2)
        self.assertEqual(spec["readiness"]["verified_requirements"],0)
        self.assertTrue(all(x["behavior"]=="not observed" for x in spec["records"]))
        self.assertNotIn("password=secret",json.dumps(spec))
        self.assertNotIn("private",json.dumps(spec))
        self.assertEqual(spec,S.build(self.fixture(),"a"*64))
    def test_combined_and_integrity(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);spec=S.write(p,self.fixture(),"a"*64)
            runtime={"target_sha256":"a"*64,"target_file_unchanged":True,"actions":[{"feature_id":spec["records"][0]["id"],"user_outcome":"observed success"}]}
            (p/"native-runtime.json").write_text(json.dumps(runtime),encoding="utf-8")
            r=combined(p,spec,runtime)
            self.assertEqual(r["linked_candidates"],1);self.assertEqual(r["verified_requirements"],0)
            with zipfile.ZipFile(p/"native-development-handoff.zip") as z:
                self.assertEqual(len(z.namelist()),6);self.assertIsNone(z.testzip())
            runtime["target_sha256"]="b"*64
            with self.assertRaises(ValueError):combined(p,spec,runtime)
    def test_delta_bounds(self):
        obj=object.__new__(R.Recorder)
        self.assertEqual(obj.delta(({"x":(1,1)},True),({"x":(2,2),"y":(3,2)},True))["changed"],1)
        self.assertEqual(obj.delta(({},False),({},True))["status"],"incomplete")
    def test_bounded_resource_parse(self):
        spec=S.build({"templates":[{"type":"menu","parse_status":"incomplete template"}]},"a"*64)
        self.assertTrue(spec["bounded"]);self.assertEqual(spec["records"],[])
