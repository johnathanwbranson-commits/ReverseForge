"""Adaptive web evidence policies and feature correlation. No site values retained."""
import json,collections,time
from pathlib import Path
from reverseforge_app.core import engine as E
PRESETS=("balanced","deep","extended")
DEFAULTS={"adaptive":True,"analysis_depth":"extended","duration":180,"snapshot_limit":40,"graphics":True,"visual":True,"runtime":True,"wasm_rea":True,"responsive":True,"schemas":True,"mode":"automatic"}
def prefs_path():return E.WORK/"web-preferences.json"
def normalize(d):
    out=DEFAULTS.copy()
    if not isinstance(d,dict):return out
    for k,v in DEFAULTS.items():
        x=d.get(k,v)
        if type(v)==bool and type(x)==bool:out[k]=x
    if d.get("analysis_depth") in PRESETS:out["analysis_depth"]=d["analysis_depth"]
    if d.get("mode") in ("automatic","interactive","combined"):out["mode"]=d["mode"]
    for k,lo,hi in (("duration",30,600),("snapshot_limit",12,60)):
        if type(d.get(k))==int:out[k]=max(lo,min(hi,d[k]))
    return out
def load_preferences(path=None):
    try:return normalize(json.loads((path or prefs_path()).read_text(encoding="utf-8")))
    except Exception:return DEFAULTS.copy()
def save_preferences(d,path=None):
    p=path or prefs_path();p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix(".tmp");tmp.write_text(json.dumps(normalize(d),indent=2),encoding="utf-8");tmp.replace(p)
def parse(raw,ceiling,adaptive,parser,progress,remaining=None):
    maxidx=PRESETS.index(ceiling) if ceiling in PRESETS else 0
    first=min(maxidx,1 if adaptive and len(raw)>=1024*1024 else 0) if adaptive else maxidx
    attempts=[];best=None
    for i in range(first,maxidx+1):
        if remaining is not None and not remaining():break
        level=PRESETS[i];start=time.monotonic();r=parser(raw,level)
        attempts.append({"preset":level,"status":r.get("status","unknown"),"truncated":bool(r.get("truncated")),"elapsed_s":round(time.monotonic()-start,2)})
        if best is None or (r.get("status")=="observed" and (not r.get("truncated") or r.get("functions",0)>=best.get("functions",0))):best=r
        if not adaptive or r.get("status")=="observed" and not r.get("truncated"):break
        if r.get("status") in ("parser unavailable","parse failed"):break
        if i<maxidx:progress("JavaScript evidence incomplete; escalating to "+PRESETS[i+1])
    result=best or {"status":"session analysis deadline reached"}
    result["attempts"]=attempts
    return result
def storage_shape(raw):
    if not isinstance(raw,str) or len(raw)>65536:return None
    # Only parse JSON arrays and objects, not arbitrary text, passwords, or scalar values.
    if raw.lstrip()[:1] not in ("[","{"):return None
    try:d=json.loads(raw)
    except Exception:return None
    counts=collections.Counter();nodes=0;maxdepth=0
    def walk(x,depth):
        nonlocal nodes,maxdepth
        if nodes>=256 or depth>5:return
        nodes+=1;maxdepth=max(maxdepth,depth)
        if isinstance(x,dict):
            counts["objects"]+=1;counts["object_fields_sampled"]+=min(len(x),32)
            for v in list(x.values())[:32]:walk(v,depth+1)
        elif isinstance(x,list):
            counts["arrays"]+=1;counts["array_entries_sampled"]+=min(len(x),16)
            for v in x[:16]:walk(v,depth+1)
        elif x is None:counts["null"]+=1
        elif type(x)==bool:counts["booleans"]+=1
        elif isinstance(x,(int,float)):counts["numbers"]+=1
        elif isinstance(x,str):counts["strings"]+=1
    walk(d,0)
    return {"root":"object" if isinstance(d,dict) else "array","type_counts":dict(counts),"sample_depth":maxdepth,"sample_nodes":nodes,"bounded":True}
TOOLS={"select tool","rectangle tool","ellipse tool","line tool","freehand tool","text tool","eraser tool","diamond tool","hand tool"}
def correlate(data):
    """Associate explicit tool labels with later canvas gestures; never assert scene-object effects."""
    current=None;last_route=None;last_action=None;seen=[];supported=collections.defaultdict(list)
    graphic="canvas" in data.get("application_class","") or "graphical" in data.get("application_class","")
    for i,row in enumerate(data.get("behavior",[]),1):
        events=[e for e in row.get("events",[]) if e.get("trusted_user_event")]
        route=row.get("route")
        if route!=last_route:current=None;last_action=None;last_route=route
        row["group_id"]=i
        if not events:
            row["background"]=True
            if row.get("storage_operations") and last_action and row.get("elapsed_s",1e9)-last_action_time<=3:
                row["preceding_action_group"]=last_action
                row["storage_association"]="nearby observation; not proven causality"
            continue
        last_action=i;last_action_time=max((e.get("elapsed_s",0) for e in events),default=0)
        for e in events:
            if not graphic:continue
            possible=TOOLS.intersection(e.get("graphic_intent",[]))
            if e["kind"]=="click" and e["tag"] in ("button","label","input") and len(possible)==1:
                current=next(iter(possible));row["tool_selection_candidate"]=current
            elif e["kind"]=="click" and e["tag"] in ("button","label","input") and len(possible)>1:
                current=None
            if e["tag"]=="canvas" and e["kind"] in ("click","drag","wheel") and (row.get("render_operations") or (row.get("visual_changed_percent") or 0)>0):
                if current and e["kind"]!="wheel":
                    row["active_tool_candidate"]=current
                    supported[(current,route)].append(i)
                if e["kind"]=="wheel":supported[("zoom",route)].append(i)
            for key,feature in (("Undo","undo"),("Redo","redo")):
                if e.get("key")==key and row.get("render_operations"):supported[(feature,route)].append(i)
            if e["kind"]=="click" and row.get("render_operations"):
                for feat in ("undo","redo","style controls"):
                    if feat in e.get("graphic_intent",[]):supported[(feat,route)].append(i)
        if not graphic:
            intent={x for e in events for x in e.get("intent",[])}
            out=row.get("outcome")
            mapping={"list grew":"add item","checked state changed":"complete item","filter-associated list change":"filter items","editor visibility changed":"edit item"}
            if out=="list shrank":
                if "clear completed items" in intent:supported[("clear completed items",route)].append(i)
                elif "delete item" in intent:supported[("delete item",route)].append(i)
            elif out in mapping and (mapping[out] in intent or out=="editor visibility changed"):
                supported[(mapping[out],route)].append(i)
        if current and graphic:row.setdefault("tool_context_candidate",current)
    for f in data.get("features",[]):
        refs=sorted(set(supported.get((f["candidate"],f["route"]),[])))
        f["confidence"]="behavior-supported candidate" if refs else "interface-only candidate"
        if refs:
            f["behavior_groups"]=refs
            f["evidence"]+="; temporally associated observed changes in groups "+", ".join(map(str,refs))
    # Retain meaningful background groups in structured evidence, omit them in narrative.
    data["feature_correlation"]={"behavior_supported":sum(f.get("confidence")=="behavior-supported candidate" for f in data.get("features",[])),"background_groups":sum(r.get("background",False) for r in data.get("behavior",[])),"limits":"Tool association follows last unambiguous observed toolbar label on same route; not proof of selected mode, scene change or handler causality."}
    return data
def architecture(data):
    app=data.get("application_class","")
    if "graphical" in app or "canvas" in app:
        parts=[("Renderer","Use an independent scene renderer with observed context technology and redraw scheduling; implement transform stack, viewport resize and drawing primitives as supported."),("Tool controller","Use explicit tool modes and pointer gesture state machines; verify selection, cancellation, drawing and styling against observed workflow groups."),("Scene model","Design original object IDs, geometry and styles; observed rendering operations do not establish original scene schemas."),("History","Implement undo/redo using original commands or snapshots; verify only supported workflows."),("Persistence","Design documented storage format and save/load lifecycle; use observed operation counts and anonymous shape summaries as clues.")]
    elif "data-oriented" in app:
        parts=[("Data presentation","Build an independently designed table/grid, filtering, sorting and empty/error states."),("Data contracts","Use documented endpoints and validated models; sampled shapes do not recover database schema.")]
    else:
        parts=[("UI and state","Build independent accessible components, event handlers and state transitions based on observed requirements."),("Persistence and API","Use documented endpoints and independently designed storage; validate all observed actions with synthetic data.")]
    return [{"component":n,"proposal":p,"classification":"independent implementation proposal"} for n,p in parts]
