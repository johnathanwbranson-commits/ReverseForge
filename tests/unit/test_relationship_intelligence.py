import unittest, tempfile, json, zipfile
from pathlib import Path
from reverseforge_app.core import investigations as J,relationship_intelligence as R
from reverseforge_app.engines import module_intelligence as M
class RelationshipTests(unittest.TestCase):
    def test_anchors_hubs_and_paths(self):
        g=J.Graph("native")
        for k,role in [("a","File operations"),("b","File operations"),("c","Native procedure"),("d","Native procedure"),("e","Storage"),("h","Native procedure")]:
            g.node(k,k,role)
        for x,y in [("c","a"),("c","b"),("d","c"),("e","h")]:g.edge(x,y)
        for i in range(30):g.node("u"+str(i),"u","Native procedure");g.edge("u"+str(i),"h")
        r=R.analyze(g)
        self.assertEqual(r["functions"]["c"]["basis"],"relationship candidate")
        self.assertEqual(r["functions"]["d"]["basis"],"unresolved")
        self.assertTrue(r["functions"]["h"]["hub"])
        self.assertTrue(any(x["id"]=="a" and x["distance"]==2 for x in R.trace(g,"d")))
    def test_action_rank(self):
        groups=[{"draw":2,"hub":1000,"common":1000},{"common":1000,"hub":999}]
        r=R.rank_action(groups[0],groups,{"common"},{"draw":"graphics rendering candidate"},{"hub"},("graphics rendering candidate",))
        self.assertEqual(r[0][0],"draw")
    def test_module_package(self):
        root={"name":"root.exe","sha256":"a"*64,"machine":"0x8664"}
        rows={"inspected":[{"name":"codec.dll","sha256":"b"*64,"relationship":"DLL name literal in root (candidate dynamic load)","machine":"0x8664","exports_count":15,"export_examples":["CreateDecoder"]},{"name":"other.dll","sha256":"c"*64,"machine":"0x14c","relationship":"static import","exports_count":40}]}
        self.assertEqual(M.prioritize(rows,root["machine"])[0]["name"],"codec.dll")
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);inv=p/"inventory.jsonl"
            inv.write_text("\n".join(map(json.dumps,[{"kind":"meta"},{"kind":"function","id":"1","name":"FUN_1"},{"kind":"string","value":"private literal fixture","refs":["1"]},{"kind":"end"}])),encoding="utf-8")
            manifest=M.package(p,root,inv,rows,{"b"*64:inv})
            self.assertEqual(len(manifest["modules"]),3)
            with zipfile.ZipFile(p/"native-relationship-handoff.zip") as z:
                self.assertIsNone(z.testzip());self.assertEqual(len(z.namelist()),3)
                for n in z.namelist():self.assertNotIn("private literal fixture",z.read(n).decode())
