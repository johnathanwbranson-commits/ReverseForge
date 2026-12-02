"""Conservative native behavioral coverage and follow-up planning."""
import collections,re
from reverseforge_app.core import native_specification as S
# Generic semantic groupings are hints, not recovered implementation boundaries.
GROUPS=[
 ("integrity",r"\b(checksum|crc|sha|md5|hash|integrity|test archive)\b"),
 ("archive operations",r"\b(archive|compress|extract|unpack|split|combine|compression)\b"),
 ("error and conflict handling",r"\b(error|overwrite|replace|conflict|retry|skip|warning)\b"),
 ("operation controls",r"\b(progress|pause|cancel|resume|background|stop)\b"),
 ("file operations",r"\b(file|folder|directory|rename|copy|move|delete)\b"),
 ("configuration",r"\b(settings|options|preferences|configuration|language)\b"),
 ("navigation",r"\b(favorites|history|navigate|view|sort|browse|open|refresh)\b"),
 ("performance",r"\b(benchmark|memory|speed|threads|performance)\b"),
 ("security options",r"\b(password|encrypt|encryption)\b"),
 ("integration",r"\b(context menu|association|shell|plugin|extension)\b")]
def groups(record):
    t=" ".join(record.get("context",[])+[record.get("label","")]).casefold()
    return [name for name,pattern in GROUPS if re.search(pattern,t)] or ["unclassified"]
def build(spec,runtime):
    if spec["target_sha256"]!=runtime["target_sha256"]:raise ValueError("Target fingerprint mismatch")
    samples=runtime.get("samples",[]);linked=collections.defaultdict(list)
    ids={r["id"] for r in spec["records"]};unlinked=0
    for a in runtime.get("actions",[]):
        if a.get("feature_id") in ids:linked[a["feature_id"]].append(a)
        else:unlinked+=1
    integrity=runtime.get("target_file_unchanged") is True
    rows=[];totals=collections.Counter();areas=collections.defaultdict(collections.Counter)
    for r in spec["records"]:
        actions=linked[r["id"]];complete=[]
        for a in actions:
            start=a.get("start_sample");end=a.get("end_sample")
            if type(start) is int and type(end) is int and 0<=start<end<len(samples) and samples[start].get("processes") and samples[end].get("processes"):
                complete.append(a)
        outcomes=collections.Counter(a.get("user_outcome","uncertain") for a in complete)
        if not actions:status="not attempted"
        elif not integrity:status="target integrity uncertain"
        elif not complete:status="incomplete checkpoint"
        elif outcomes["observed success"] and outcomes["observed failure"]:status="mixed reported outcomes"
        elif outcomes["observed success"]:status="reported success"
        elif outcomes["observed failure"]:status="reported failure"
        else:status="uncertain or cancelled"
        # Neither a success label nor observable metadata changes constitute an acceptance test.
        row={"id":r["id"],"label":r["label"],"kind":r["kind"],"context":r["context"],"groups":groups(r),
             "status":status,"attempts":len(actions),"complete_intervals":len(complete),"outcomes":dict(outcomes),"verified":False}
        rows.append(row);totals[status]+=1
        for g in row["groups"]:areas[g][status]+=1
    # Cover different semantic areas rather than spending the shortlist on one menu.
    weights={"menu command":4,"dialog control":3,"dialog":2,"menu group":1,"text clue":0}
    rank=lambda r:(2 if r["status"]=="reported success" else 1 if r["status"]=="not attempted" else 0,-weights.get(r["kind"],0),r["label"].casefold(),r["id"])
    ordered=sorted(rows,key=rank)
    chosen=[];seen=set()
    for phase in (0,1,2):
        pool=[r for r in ordered if rank(r)[0]==phase]
        buckets=collections.defaultdict(collections.deque)
        for r in pool:
            buckets[r["groups"][0]].append(r)
        while buckets and len(chosen)<30:
            for key in sorted(buckets,key=lambda k:(k=="unclassified",k)):
                q=buckets[key]
                if q:
                    row=q.popleft()
                    if row["id"] not in seen:chosen.append(row);seen.add(row["id"])
                if len(chosen)>=30:break
            buckets={k:q for k,q in buckets.items() if q}
        if len(chosen)>=30:break
    def check_plan(row):
        plans={
            "integrity":"Use a known synthetic fixture and a separately computed expected result; include mismatch or corruption.",
            "archive operations":"Record format and option choices; compare resulting synthetic file tree and output integrity.",
            "error and conflict handling":"Construct a safe, reproducible conflict; record available choices and resulting state.",
            "operation controls":"Use a sufficiently long synthetic operation; observe whether the control changes operation state and outputs.",
            "file operations":"Use a new temporary directory; compare source and destination state, including collisions.",
            "configuration":"Record initial setting, observed change and persistence after a controlled restart.",
            "navigation":"Exercise the control on a synthetic folder or document; observe selection and resulting view.",
            "performance":"Record fixture size, settings and repeated elapsed/CPU/memory observations.",
            "security options":"Use synthetic test credentials only; record accepted and rejected input behavior without retaining values.",
            "integration":"Observe an authorized integration entry point in a test environment; record availability and results.",
            "unclassified":"Establish the control's actual role before assigning a functional requirement."}
        return ["Confirm availability and prerequisites"]+[plans[g] for g in row["groups"][:2]]+["Record reference behavior and compare to a separately specified acceptance criterion"]
    return {"schema":1,"target_sha256":spec["target_sha256"],"counts":dict(totals),"candidate_count":len(rows),
            "verified_requirements":0,"unlinked_actions":unlinked,"target_integrity":integrity,"areas":{k:dict(v) for k,v in sorted(areas.items())},
            "records":rows,"next_checks":[{**r,"test_plan":check_plan(r)} for r in chosen],
            "limits":"Heuristic overlapping semantic areas; user-reported outcomes and complete sampled intervals are not verified behavior. Static candidate records are not independent features. No inferred acceptance pass."}
def markdown(report):
    lines=["# Native behavioral coverage","","Candidate records: "+str(report["candidate_count"]),"Independently verified requirements: 0","","## Coverage status"]
    lines.extend("- "+k+": "+str(v) for k,v in sorted(report["counts"].items()))
    lines+=["","## Suggested next checks","",report["limits"],""]
    for r in report["next_checks"]:lines.append("- [ ] "+r["id"]+" | "+r["kind"]+" | "+r["label"]+" | "+r["status"])
    return "\n".join(lines)+"\n"
