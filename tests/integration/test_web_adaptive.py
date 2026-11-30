import tempfile,json
from pathlib import Path
from reverseforge_app.web import web_adaptive as A
from reverseforge_app.web import web_intelligence as I
secret="RF_PRIVATE_FIXTURE_97531"
with tempfile.TemporaryDirectory() as td:
 p=Path(td)/"prefs.json"
 A.save_preferences({"adaptive":True,"analysis_depth":"deep","snapshot_limit":90,"url":secret,"public_paths":[secret],"authorized":True},p)
 d=A.load_preferences(p);assert d["snapshot_limit"]==60 and d["analysis_depth"]=="deep" and secret not in p.read_text() and "authorized" not in d
shape=A.storage_shape(json.dumps({secret:[{secret:secret,"x":42}],"enabled":True}))
assert shape["root"]=="object" and shape["type_counts"]["strings"]==1 and secret not in json.dumps(shape)
print("PASS preferences and anonymous storage shape privacy",flush=True)
# Distinct names and one forward call per function exceed Balanced's edge cap.
raw=("".join("function f%d(){f%d();}"%(i,i+1) for i in range(1400))+"function f1400(){}").encode()
r=A.parse(raw,"extended",True,I.ast_summary,lambda x:print(x,flush=True))
print("ATTEMPTS",r["attempts"],"edges",len(r.get("name_match_edges",[])),flush=True)
assert len(r["attempts"])>=2 and r["attempts"][0]["truncated"] and not r["truncated"] and len(r["name_match_edges"])==1400
m=I.source_map(json.dumps({"version":3,"sources":["../node_modules/react/foo.js","../src/"+secret+".js"],"names":[],"mappings":"AAAA"}).encode())
assert m["source_path_categories"]=={"dependency path candidate":1,"source directory candidate":1} and secret not in json.dumps(m)
print("PASS actual adaptive escalation and anonymous source-map attribution",flush=True)
