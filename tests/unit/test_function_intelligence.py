import base64,hashlib,json,unittest
from reverseforge_app.web import web_function_intelligence as F
from reverseforge_app.engines import native_intelligence as N
class FakeCDP:
    def __init__(self,raw):
        self.raw=raw;self.coverage=[]
    def send(self,name,args=None):
        if name=="Debugger.getScriptSource":return {"scriptSource":self.raw[args["scriptId"]]}
        if name=="Profiler.takePreciseCoverage":
            v=self.coverage;self.coverage=[];return {"result":v}
        return {}
def executed(sid,url,ranges):
    return {"scriptId":sid,"url":url,"functions":[{"functionName":"PRIVATE_FN","ranges":[{"startOffset":a,"endOffset":b,"count":c}]} for a,b,c in ranges]}
class FunctionTests(unittest.TestCase):
    def test_digest_extent_and_idle(self):
        raw="function a(){}function b(){}";digest=hashlib.sha256(raw.encode()).hexdigest()
        url="https://example.invalid/private-script.js";cdp=FakeCDP({"ok":raw,"wrong":raw+";"})
        runtime=F.Runtime(cdp,{url:{digest}});self.assertTrue(runtime.start())
        cdp.coverage=[executed("ok",url,[(0,14,1)])];runtime.sample(idle=True)
        cdp.coverage=[executed("ok",url,[(0,14,2),(14,28,3),(0,28,1)]),executed("wrong",url,[(0,14,1)])];runtime.sample([1])
        behavior=[{}];r=runtime.resolve([{"sha256":digest,"ast":{"anonymous_functions":[{"id":1,"start":0,"end":14},{"id":2,"start":14,"end":28}]}}],behavior)
        self.assertEqual(r["unique_executed_functions"],2)
        self.assertEqual(r["unmatched_range_observations"],1)
        self.assertEqual(r["groups"][0]["not_seen_in_idle"],1)
        self.assertEqual([x["function_id"] for x in behavior[0]["runtime_function_candidates"]],[2,1])
        self.assertFalse(behavior[0]["runtime_function_candidates"][0]["also_seen_idle"])
        self.assertNotIn("PRIVATE_FN",json.dumps(r));self.assertNotIn(url,json.dumps(r))
    def test_inline_map_provenance(self):
        funcs=[{"id":1,"loc_start":[0,0],"loc_end":[0,10]},{"id":2,"loc_start":[1,0],"loc_end":[1,10]},{"id":3,"loc_start":[2,0],"loc_end":[2,10]}]
        data={"version":3,"sources":["webpack:///src/PRIVATE.js","webpack:///node_modules/PRIVATE.js"],"names":[],"mappings":"AAAA;ACAA"}
        raw=b"// sourceMappingURL=data:application/json;base64,"+base64.b64encode(json.dumps(data).encode())
        r=F.classify_sources(raw,funcs)
        self.assertEqual(r["counts"],{"application-source candidate":1,"dependency-source candidate":1,"unresolved":1})
        self.assertNotIn("PRIVATE",json.dumps(r))
        self.assertEqual(F.classify_sources(b"",funcs)["counts"],{"unresolved":3})
    def test_native_roles(self):
        rows=[{"kind":"meta"},{"kind":"function","id":"1","name":"FUN_1"},{"kind":"function","id":"2","name":"FUN_2","thunk":True},
              {"kind":"call","from":"1","to":"3","name":"ReadFile","external":True},
              {"kind":"string","value":"folder PRIVATE_LITERAL","refs":["1"]},{"kind":"end"}]
        r=N.classify_inventory("\n".join(map(json.dumps,rows)).encode())
        self.assertEqual(r["classified"],1)
        self.assertEqual(r["functions"][0]["roles"][0]["category"],"File and directory operations")
        self.assertNotIn("PRIVATE_LITERAL",json.dumps(r))
        self.assertEqual(r["functions"][0]["origin"],"internal procedure; origin unresolved")
