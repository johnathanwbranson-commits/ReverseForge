"""Evidence-linked candidate specification from structured PE resources."""
import hashlib,json,re,collections
from pathlib import Path
from reverseforge_app.core import investigations as J
from reverseforge_app.reports.handoff import clean

LIMIT=1500
def text_label(value):
    if not isinstance(value,str):return ""
    if any(x in value for x in (chr(92),"/","<local-path>","<user-folder>")) or re.search(r"(?i)(password|passwd|secret|token|api[_ -]?key)\s*[:=]",value):return ""
    v=clean(value).split("\t",1)[0].replace("&","").strip()
    if not v or len(v)>180 or re.search(r"https?://|[A-Za-z]:[\\/]|[\r\n]",v):return ""
    return v
def build(resources,digest):
    if not re.fullmatch(r"[0-9a-f]{64}",digest):raise ValueError("Missing target fingerprint")
    records={};bounded=len(resources.get("templates",[]))>=160;variants=collections.Counter()
    def add(kind,label,context,ref):
        nonlocal bounded
        label=text_label(label)
        if not label:return
        key=json.dumps([kind,label.casefold(),context],ensure_ascii=False)
        if key not in records:
            if len(records)>=LIMIT:bounded=True;return
            records[key]={"id":"RF-"+hashlib.sha256(key.encode()).hexdigest()[:12],"kind":kind,"label":label,"context":context,
                "evidence":[],"status":"static candidate","behavior":"not observed","implementation":"not evaluated",
                "verification":"Exercise this control or command with authorized synthetic inputs; record availability, options, state change, errors and outputs."}
        if len(records[key]["evidence"])<16:records[key]["evidence"].append(ref)
    def walk(nodes,context,ref,depth=0):
        nonlocal bounded
        if depth>15:bounded=True;return
        for x in nodes:
            label=text_label(x.get("label"))
            if not label and not x.get("popup"):continue
            r={**ref,"command_id":x.get("id")}
            if x.get("popup"):
                if label:add("menu group",label,context,r)
                walk(x.get("children",[]),context+([label] if label else []),r,depth+1)
            else:add("menu command",label,context,r)
    for t in resources.get("templates",[])[:160]:
        if t.get("parse_status"):bounded=True;continue
        kind=t.get("type");variants[kind]+=1
        ref={"resource_type":kind,"resource_id":t.get("id"),"language":t.get("language")}
        if kind=="menu":walk(t.get("tree",[]),[],ref)
        elif kind=="dialog":
            title=text_label(t.get("title")) or ("Dialog "+str(t.get("id")))
            add("dialog",title,[],ref)
            for c in t.get("control_details",[]):
                label=text_label(c.get("label"))
                if label:add("dialog control",label,[title],{**ref,"control_id":c.get("id"),"class":c.get("class")})
        elif kind=="string table":
            for label in t.get("relevant_labels",[]):add("text clue",label,[],ref)
    # These are resources, not a count of independently implemented features.
    return {"schema":1,"target_sha256":digest,"records":list(records.values()),"counts":dict(collections.Counter(r["kind"] for r in records.values())),
            "resource_variants":dict(variants),"bounded":bounded,"readiness":{"behavior":"not recorded","implementation":"not evaluated","verified_requirements":0},
            "limits":"Resource labels may be inactive, localized, duplicated or generic. Every candidate needs behavioral verification. Text clues are not standalone features. No equivalence or recovered algorithms inferred."}
def write(folder,resources,digest):
    p=Path(folder);r=build(resources,digest);J.atomic(p/"feature-inventory.json",r)
    lines=["# Candidate functional specification","","Target SHA-256: "+digest,"",r["limits"],"","## Verification checklist",""]
    for x in r["records"]:
        lines.append("- [ ] "+x["id"]+" | "+x["kind"]+" | "+" / ".join(x["context"]+[x["label"]])+" | static candidate; behavior not observed")
    lines+=["","## Acceptance protocol","For each selected item, define preconditions, user action, expected state/output, error cases and a reproducible synthetic fixture. Record reference behavior before implementation. Compare the independent implementation using the same fixture. Unobserved requirements remain open."]
    (p/"functional-requirements.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    return r
