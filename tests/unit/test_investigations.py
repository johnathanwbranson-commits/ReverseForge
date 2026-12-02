"""Offline tests for bounded, local investigation sessions."""
import json,tempfile,unittest,zipfile
from pathlib import Path
from reverseforge_app.core import investigations as J

def web(extra=False):
    funcs=[{"id":1,"semantic_label":"graphics rendering candidate","api_indicators":["fillRect"]},
           {"id":2,"semantic_label":"state update candidate","api_indicators":["useState"]}]
    if extra:funcs.append({"id":3,"semantic_label":"unclassified"})
    return {"scripts":[{"sha256":"a"*64,"route":"/app.js","ast":{"status":"observed","truncated":False,"anonymous_functions":funcs,"name_match_edges":[{"from":0,"to":1},{"from":1,"to":2}]}},
                       {"sha256":"b"*64,"route":"/other.js","ast":{"status":"observed","truncated":False,"anonymous_functions":[{"id":1,"semantic_label":"unclassified"}],"name_match_edges":[]}}],
            "snapshots":[],"ledger":[{"stage":"AST","status":"PASS","detail":"fixture"}],
            "features":[{"candidate":"rectangle","confidence":"behavior-supported candidate","route":"/","evidence":"gesture","behavior_groups":[1,99],"validation":"draw"}],
            "behavior":[{"outcome":"drag-associated rendering activity","route":"/"}]}

class InvestigationsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name);self.store=J.Store(self.root/"projects");self.pid=self.store.create("Fixture project")
    def save_web(self,extra=False):
        p=self.root/("new.json" if extra else "old.json");p.write_text(json.dumps(web(extra)),encoding="utf-8");return p
    def test_persistence_graph_compare(self):
        p=self.save_web();a,new=self.store.attach(self.pid,p,"First");self.assertTrue(new)
        self.assertEqual(self.store.attach(self.pid,p,"Duplicate"),(a,False))
        self.store.notes(self.pid,"Follow up");b,new=self.store.attach(self.pid,self.save_web(True),"Second")
        reopened=J.Store(self.root/"projects");self.assertEqual(reopened.metadata(self.pid)["notes"],"Follow up")
        r,g=reopened.load(self.pid,a);self.assertEqual(r["title"],"First");self.assertEqual(len(g.nodes),5)
        self.assertEqual(g.neighbors("S1:1"),(["S1"],["S1:2"]))
        self.assertEqual(g.search("fillRect")[0]["id"],"S1:1")
        self.assertEqual(g.features[0]["groups"],[1]);self.assertEqual(g.summary()["supported"],1)
        diff=reopened.compare(self.pid,a,b);self.assertEqual(diff["counts"]["nodes"]["delta"],1);self.assertEqual(diff["matching_script_digests"],2)
        self.assertEqual(len(reopened.runs(self.pid)),2)
        self.assertTrue(p.exists())
    def test_zip_no_extraction(self):
        p=self.root/"handoff.zip"
        with zipfile.ZipFile(p,"w") as z:
            z.writestr("evidence.json",json.dumps(web()))
            z.writestr("../escape.txt","not extracted")
            z.writestr("malicious.exe",b"MZ")
        rid,_=self.store.attach(self.pid,p)
        self.assertFalse((self.root/"escape.txt").exists());self.assertFalse(list(self.root.rglob("malicious.exe")))
        self.assertEqual({x.name for x in (self.store.project(self.pid)/"runs"/rid).iterdir()},{"run.json","evidence.data"})
    def test_integrity_and_reject_invalid(self):
        p=self.save_web();rid,_=self.store.attach(self.pid,p)
        (self.store.project(self.pid)/"runs"/rid/"evidence.data").write_bytes(b"altered")
        with self.assertRaisesRegex(ValueError,"integrity"):self.store.load(self.pid,rid)
        with self.assertRaises(ValueError):self.store.load(self.pid,"../escape")
        q=self.root/"bad.json";q.write_text('{"scripts":[]}',encoding="utf-8")
        with self.assertRaises(ValueError):self.store.attach(self.pid,q)
        self.assertEqual(len(self.store.runs(self.pid)),1)
        q=self.root/"duplicate.zip"
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with zipfile.ZipFile(q,"w") as z:
                z.writestr("evidence.json",json.dumps(web()));z.writestr("evidence.json",json.dumps(web()))
        with self.assertRaises(ValueError):self.store.attach(self.pid,q)
    def test_native_and_cross_type_comparison(self):
        rows=[{"kind":"meta","language":"x86"},
              {"kind":"function","id":"00400000","name":"entry","thunk":False},
              {"kind":"function","id":"00400020","name":"helper","thunk":False},
              {"kind":"call","from":"00400000","to":"00400020","name":"helper","external":False},
              {"kind":"call","from":"00400020","to":"EXTERNAL:1","name":"ReadFile","external":True},
              {"kind":"string","value":"private fixture","refs":["00400000"]},
              {"kind":"end","function_cap":False,"string_cap":False,"edge_cap":False}]
        p=self.root/"native-inventory.jsonl";p.write_text("\n".join(map(json.dumps,rows)),encoding="utf-8")
        a,_=self.store.attach(self.pid,p)
        _,g=self.store.load(self.pid,a)
        self.assertEqual(len(g.nodes),3);self.assertEqual(len(g.edges),2);self.assertEqual(g.nodes["EXTERNAL:1"]["group"],"External interface")
        self.assertFalse(g.search("private fixture"))
        b,_=self.store.attach(self.pid,self.save_web())
        with self.assertRaises(ValueError):self.store.compare(self.pid,a,b)
        p.write_text("\n".join(map(json.dumps,rows[:-1])),encoding="utf-8")
        with self.assertRaises(ValueError):self.store.attach(self.pid,p)
    def test_limits(self):
        from unittest.mock import patch
        p=self.save_web()
        with patch.object(J,"MAX_BYTES",10):
            with self.assertRaises(ValueError):self.store.attach(self.pid,p)
        with patch.object(J,"MAX_NODES",2):
            g=J.parse_web(p.read_bytes());self.assertEqual(len(g.nodes),2);self.assertTrue(g.summary()["partial"])
        self.assertEqual(self.store.runs(self.pid),[])
