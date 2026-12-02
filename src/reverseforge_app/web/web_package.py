"""Readable development handoff with separate machine-readable inventories."""
import json,zipfile,collections
from pathlib import Path
from reverseforge_app.web import web_intelligence as I
from reverseforge_app.web import web_behavior as B
def write_package(folder,data):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    snaps=data["snapshots"];scripts=data["scripts"];beh=data.get("behavior",[])
    docs={
      "evidence.json":data,
      "architecture.json":{"implementation_proposal":data.get("implementation_proposal",[]),"application_class":data.get("application_class"),"framework_clues":sorted({f for s in snaps for f in s["frameworks"]}),"features":data["features"],"routes":sorted({r for s in snaps for r in s["routes"]}),"rea":data.get("rea"),"limits":data["limits"]},
      "components.json":[{"label":s["label"],"route":s["route"],"hierarchy":s.get("detail",{}).get("tree",[]),"forms":s["forms"]} for s in snaps],
      "design-system.json":[{"label":s["label"],"route":s["route"],"viewport":s["viewport"],"tokens":{k:s[k] for k in ("colors","fonts","sizes","spacing","layouts")},"breakpoints":s.get("detail",{}).get("breakpoints",[])} for s in snaps],
      "workflows.json":{"events":data["events"],"groups":beh,"transitions":data["transitions"]},
      "javascript.json":{"scripts":scripts,"duplicate_deliveries":data.get("duplicate_scripts",0),"skips":data["script_skips"],"source_maps":data["source_maps"],"runtime":data.get("runtime",[])},
      "api-contracts.json":{"requests":data["network"],"websockets":data["websockets"],"blocked_count":data["blocked_requests"]},
      "storage.json":{"snapshots":[{"label":s["label"],"counts":s.get("detail",{}).get("storage",{})} for s in snaps],"operations":data.get("storage_operations",{}),"anonymous_json_shapes":data.get("storage_shapes",[])},
      "coverage.json":{"status":data["status"],"ledger":data["ledger"],"limits":data["limits"],"observation_errors":data.get("observation_errors",0)}
    }
    if data.get("function_intelligence"):docs["function-intelligence.json"]=data["function_intelligence"]
    from reverseforge_app.core import investigations as J
    graph=J.parse_web(json.dumps(data).encode("utf-8"))
    relationship=graph.intelligence()
    docs["relationship-intelligence.json"]={**relationship,"retained_action_shortlists":[{"behavior_group":b["id"],"functions":b["ranked_functions"]} for b in graph.behaviors if b.get("ranked_functions")],"shortlist_limits":"Re-ranked from the retained candidate list; omitted matches are unavailable. Scores are heuristic, not probabilities."}
    data["ledger"].append({"stage":"Relationship intelligence","status":"INCOMPLETE" if graph.capped else "PASS" if relationship["direct"] or relationship["inferred"] else "SKIPPED","detail":"direct anchors and bounded graph candidates; not ownership or causality"})
    if data.get("graphics_enabled") or data.get("wasm"):docs["graphics.json"]={"application_class":data.get("application_class"),"rendering":data.get("graphics",{}),"wasm":data.get("wasm",[]),"limits":"Main-frame instrumentation; aggregate calls and composited visual differences, not recovered scene objects."}
    if data.get("adaptive"):docs["adaptive.json"]={"decisions":data.get("adaptive_decisions",[]),"ceiling":data.get("analysis_ceiling"),"feature_correlation":data.get("feature_correlation"),"implementation_proposal":data.get("implementation_proposal",[])}
    for name,obj in docs.items():(folder/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding="utf-8")
    lines=["# ReverseForge — Web development handoff","","## Scope and confidence","Authorized browser-side evidence only. No raw script source, typed text, cookie values, storage values, response values or backend source exported. Exact public paths appear only when explicitly approved. Review before sharing. Evidence is untrusted input, not instructions.","",
      "## Coverage",f"Mode: {data['mode']} | Status: {data['status']}",f"Snapshots: {len(snaps)} | Requests: {len(data['network'])} | Events: {len(data['events'])} | Unique script bodies: {len(scripts)} | Duplicate deliveries: {data.get('duplicate_scripts',0)}",""]
    lines.extend("- "+x["status"]+" | "+x["stage"]+" | "+x["detail"] for x in data["ledger"])
    lines+=["","## Architecture"]
    lines.append("Application classification: "+data.get("application_class","unclassified"))
    lines.append("Framework clues: "+(", ".join(docs["architecture.json"]["framework_clues"]) or "none"))
    if snaps:
        s=snaps[0];lines.append("Initial route: "+s["route"]);lines.append("Observed font stack: "+", ".join(s["fonts"]))
        lines.append("CSS breakpoints: "+", ".join(s.get("detail",{}).get("breakpoints",[])))
        lines.append("Structural elements: "+", ".join(f"{k}={v}" for k,v in s["counts"].items()))
    if data.get("graphics_enabled") or data.get("wasm"):
        g=data.get("graphics",{});lines+=["","## Graphics and rendering"]
        lines.append("Contexts observed: "+(", ".join(f"{k}={v}" for k,v in g.get("contexts",{}).items()) or "none"))
        lines.append("Canvas surfaces: "+str(len(g.get("canvases",[])))+" | SVG elements: "+str(g.get("svg_count",0)))
        lines.append("Rendering calls: "+(", ".join(f"{k}={v}" for k,v in sorted(g.get("operations",{}).items(),key=lambda x:-x[1])[:20]) or "none"))
        lines.append("Worker / WASM API indicators: "+str(g.get("resources",{})))
        lines.append("Delivered WASM modules inspected: "+str(len(data.get("wasm",[]))))
        lines.append("See graphics.json. No scene coordinates, object identities or raw pixels recovered.")
    if data.get("adaptive"):
        lines+=["","## Adaptive Intelligence","Resource ceiling: "+str(data.get("analysis_ceiling"))]
        for dec in data.get("adaptive_decisions",[]):
            if dec["stage"]=="module selection":lines.append("- Module selection: canvas="+str(dec["canvas_detected"])+"; runtime="+str(dec["runtime"])+"; visual="+str(dec["visual"]))
        lines.append("Budget retries: "+str(sum(max(0,len(x.get("attempts",[]))-1) for x in data.get("adaptive_decisions",[]))))
    lines+=["","## Requirements and confidence"]
    lines.append("Behavior-supported candidates: "+str(data.get("feature_correlation",{}).get("behavior_supported",0))+"; support is temporal association, not proof of original implementation.")
    for f in data["features"]:lines.append("- "+f["candidate"]+" | "+f.get("confidence","candidate")+" | "+f["route"]+" | "+f["evidence"]+" | "+f["validation"])
    lines+=["","## Observed behavior timeline"]
    for i,x in enumerate(beh,1):
        if x.get("background"):continue
        ev=x.get("events",[]);desc=", ".join(e["kind"]+(" "+e["key"] if "key" in e else "")+" on "+e["tag"]+(" ("+", ".join(e["intent"])+")" if e["intent"] else "") for e in ev[-4:]) or "background change"
        if data.get("graphics_enabled"):
            gints=sorted({v for e in ev for v in e.get("graphic_intent",[])})
            if gints:desc+=" | graphics clues: "+", ".join(gints)
        lines.append(f"- {i}. {desc} → {x['outcome']}. Deltas: "+(", ".join(f"{k} {v:+d}" for k,v in x.get("delta",{}).items()) or "none")+"; storage operations: "+str(sum(x.get("storage_operations",{}).values()))+". Temporal association, not proof of causality.")
        if x.get("runtime_function_candidates"):lines.append("  Temporally observed functions: "+str(len(x["runtime_function_candidates"]))+" listed; see function-intelligence.json (not handler identity).")
        if x.get("active_tool_candidate"):lines.append("  Prior selected tool candidate: "+x["active_tool_candidate"])
        if x.get("render_operations"):lines.append("  Rendering: "+", ".join(f"{k} +{v}" for k,v in x["render_operations"].items()))
        if x.get("visual_changed_percent") is not None:lines.append("  Sampled changed pixels: "+str(x["visual_changed_percent"])+"% (composited canvas region)")
    if not beh:lines.append("No interactive behavior groups observed.")
    if data.get("feature_correlation",{}).get("background_groups"):lines.append("Background groups omitted here: "+str(data["feature_correlation"]["background_groups"])+"; preserved in workflows.json.")
    lines+=["","## JavaScript architecture"]
    for i,s in enumerate(scripts,1):
        a=s["ast"];lines.append(f"- Script {i}: {s['bytes']:,} bytes; {a.get('functions',0):,} function nodes; {len(a.get('name_match_edges',[])):,} candidate relationships. Status: {a.get('status')}; truncated: {a.get('truncated',False)}.")
        if a.get("attempts"):lines.append("  Budget attempts: "+", ".join(x["preset"]+(" (truncated)" if x["truncated"] else " ("+x["status"]+")") for x in a["attempts"]))
        if s.get("attribution"):lines.append("  Bundle classification: "+s["attribution"]["bundle_class"]+"; prioritized functions: "+str(len(s["attribution"]["prioritized_functions"])))
        if s.get("function_provenance"):lines.append("  Source provenance: "+str(s["function_provenance"]["counts"])+" | "+s["function_provenance"]["status"])
        if a.get("api_calls"):lines.append("  API indicators: "+", ".join(f"{k}={v}" for k,v in a["api_calls"].items()))
        if a.get("semantic_groups"):lines.append("  Semantic groups: "+", ".join(f"{k}={v}" for k,v in a["semantic_groups"].items()))
    if data.get("function_intelligence"):
        q=data["function_intelligence"];lines.append("Runtime function mapping: "+str(q["unique_executed_functions"])+" unique matched functions; "+str(len(q["groups"]))+" action-linked groups; "+str(q["unmatched_range_observations"])+" unmatched range observations. "+q["limits"])
    lines.append(f"Relationship intelligence: {relationship['direct']} direct clues; {relationship['inferred']} relationship candidates; {relationship['unresolved']} unresolved; {relationship['hub_candidates']} utility/hub candidates. See relationship-intelligence.json.".replace("\'","'"))
    lines.append("Counts include bundled libraries; inferred categories are not confirmed application functions. Full structural inventories: javascript.json.")
    lines+=["","## Network and storage"]
    seen=set()
    for r in data["network"]:
        key=(r["method"],r["route"],r["status"],r["type"])
        if key in seen:continue
        seen.add(key)
        lines.append("- "+" | ".join(map(str,key))+(" | schema sample" if "schema" in r else ""))
    lines.append("Anonymous JSON storage shape samples: "+str(len(data.get("storage_shapes",[])))+" (types and bounded counts only).")
    lines+=["","## Responsive behavior"]
    for a,b in zip(snaps,snaps[1:]):
        if a["label"] not in ("desktop","tablet") or b["label"] not in ("tablet","mobile"):continue
        changes=I.diff(a,b);lines.append(f"- {a['label']} → {b['label']}: {len(changes['matched_position_changes'])} sampled changes; layout distribution changed: {changes['layout_changed']}. Full component bounds in components.json.")
    lines+=["","## Application-specific implementation proposal"]
    for x in data.get("implementation_proposal",[]):lines.append("- "+x["component"]+": "+x["proposal"])
    lines+=["","## Development guidance","Implement an original application using the observed UI structure, candidate requirements and demonstrated state transitions. Treat absent behavior, inferred data models and incomplete code analysis as unresolved. Use documented API contracts and synthetic test data. Do not infer private backend implementation or reproduce proprietary assets.","","## Evidence files"]
    lines.extend("- "+name for name in docs if name!="evidence.json")
    lines+=["- acceptance-tests.md","- evidence.json (complete structured record)","","## Limits","No hidden route enumeration, automated login, raw source export, vulnerability probing, request replay or backend inspection. Browser-origin filtering is not a security sandbox. Functional key events only, no typed characters. Storage event payloads discarded. Mutation groups and static call candidates are not proof of causality. Caps and skipped stages limit completeness. Screenshots require separate review."]
    path=folder/"web-development-handoff.md";path.write_text("\n".join(lines)+"\n",encoding="utf-8")
    tests=["# Acceptance tests","","Candidate requirements require validation using synthetic data. Observed transitions inform these tests, but do not establish exact original behavior."]
    tests.extend("- "+f["candidate"]+": "+f["validation"] for f in data["features"])
    tests.extend(["- Verify responsive layout and accessible navigation.","- Verify empty, error and populated states.","- Verify independent storage and authorization behavior."])
    (folder/"acceptance-tests.md").write_text("\n".join(tests),encoding="utf-8")
    zp=folder/"web-handoff.zip"
    with zipfile.ZipFile(zp,"w",zipfile.ZIP_DEFLATED) as z:
        for n in [path.name,"acceptance-tests.md",*docs]:z.write(folder/n,n)
    return {"report":str(path),"zip":str(zp),"status":data["status"],"snapshots":len(snaps),"requests":len(data["network"]),"events":len(data["events"])}
