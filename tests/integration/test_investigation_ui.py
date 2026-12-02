"""GUI smoke with synthetic, local-only evidence."""
import json,tempfile,os,sys
from pathlib import Path
with tempfile.TemporaryDirectory() as td:
    os.environ["REVERSEFORGE_WORKSPACE"]=td
    from reverseforge_app.ui.app import Forge
    from reverseforge_app.core import investigations as J
    from reverseforge_app.ui.investigation_workspace import InvestigationWorkspace
    sys.argv.append("--smoke")
    app=Forge();app.update()
    w=app.open_investigations();app.update()
    assert isinstance(w,InvestigationWorkspace)
    p=w.store.create("GUI test");w.refresh_projects(p)
    data={"scripts":[{"sha256":"a"*64,"ast":{"status":"observed","anonymous_functions":[{"id":1,"semantic_label":"graphics rendering candidate","api_indicators":["fillRect"]},{"id":2,"semantic_label":"unclassified"}],"name_match_edges":[{"from":1,"to":2}]}}],"snapshots":[],"ledger":[]}
    path=Path(td)/"evidence.json";path.write_text(json.dumps(data),encoding="utf-8")
    r,_=w.store.attach(p,path,"test");w.refresh_runs(r);app.update()
    assert w.graph and len(w.graph.nodes)==3 and len(w.tree.get_children())==3
    w.navigate("S1:1");app.update();assert len(w.canvas.find_all())>=5
    w.query.set("fillRect");app.update();assert len(w.tree.get_children())==1
    w.notes_box.insert("1.0","GUI test note");w.save_notes();assert w.store.metadata(p)["notes"]=="GUI test note"
    w.close();app.open_web();app.update();web=app.web_workspace
    web.result={"report":str(Path(td)/"web-development-handoff.md")};web.save_investigation();app.update()
    assert app.investigation_workspace.pending==path
    app.destroy()
print("PASS investigation workspace creation, graph navigation, filtering, note persistence and web handoff integration")
