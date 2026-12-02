"""Packaged GUI diagnostic; synthetic evidence in an isolated workspace only."""
import json,sys
from pathlib import Path
from reverseforge_app.core import engine as E
from reverseforge_app.ui import first_run
def run(log):
    from reverseforge_app.ui.app import Forge
    app=None
    try:
        assert "REVERSEFORGE_WORKSPACE" in __import__("os").environ,"Explicit isolated workspace required"
        sys.argv.append("--smoke")
        app=Forge();app.update()
        wizard=first_run.show(app);app.update();assert wizard.winfo_exists();wizard.destroy()
        w=app.open_investigations();app.update()
        p=w.store.create("Synthetic packaged smoke");w.refresh_projects(p)
        data={"scripts":[{"sha256":"a"*64,"ast":{"status":"observed","anonymous_functions":[{"id":1,"semantic_label":"graphics rendering candidate"},{"id":2,"semantic_label":"graphics rendering candidate"},{"id":3,"semantic_label":"unclassified"}],"name_match_edges":[{"from":3,"to":1},{"from":3,"to":2}]}}],"snapshots":[],"ledger":[],"behavior":[{"outcome":"drawing","runtime_function_candidates":[{"script_sha256":"a"*64,"function_id":3,"calls_in_sample":1,"also_seen_idle":False}]}]}
        path=E.WORK/"synthetic-smoke.json";path.write_text(json.dumps(data),encoding="utf-8")
        r,_=w.store.attach(p,path,"Synthetic run");w.refresh_runs(r);app.update()
        assert w.graph.intelligence()["inferred"]==1
        w.action_list.selection_set("1");w.pick_action();app.update()
        w.action_functions.selection_set("S1:3");w.open_action_function();app.update()
        assert w.selected=="S1:3" and "relationship candidate" in w.relation_text.get("1.0","end")
        w.close();app.open_web();app.update()
        assert app.web_workspace.winfo_exists()
        result={"status":"PASS","version":E.VERSION,"first_run_readiness":True,"relationship_graph":True,"action_navigation":True,"web_workspace":True}
    except Exception as e:result={"status":"FAIL","error":repr(e)}
    finally:
        if app:app.destroy()
        Path(log).write_text(json.dumps(result,indent=2),encoding="utf-8")
    return 0 if result["status"]=="PASS" else 1
