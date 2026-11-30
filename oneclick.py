"""One-click development evidence workflow for native Windows PE files."""
import json, time, re, hashlib
from pathlib import Path
import engine as E
import evidence_pack as EP
import feature_evidence as FE
from handoff import build_report

STATIC=[
    ("inspect-artifact","Artifact structure"),
    ("inspect-pe-imports","Imported libraries and APIs"),
    ("inspect-native-exports","Exported interfaces"),
    ("inspect-pe-resources","Embedded resource inventory"),
    ("inspect-binary-hardening","Binary metadata"),
]
def feature_summary(data):
    root=data["components"][0] if data["components"] else {}
    groups={}
    for lib,names in root.get("imports",{}).items():
        for n in names if isinstance(names,list) else []:
            if FE.PRIVATE.search(n) or FE.PRIVATE.search(lib):continue
            group=FE.category(n)
            if group in ("Other / unclassified","Runtime / platform"):group=FE.category(lib)
            if group not in ("Other / unclassified","Runtime / platform","Excluded licensing / sensitive"):
                groups.setdefault(group,set()).add(lib+" :: "+n)
    for n in root.get("exports",[]) if isinstance(root.get("exports"),list) else []:
        if FE.PRIVATE.search(n):continue
        group=FE.category(n)
        if group not in ("Other / unclassified","Runtime / platform","Excluded licensing / sensitive"):groups.setdefault(group,set()).add("Export :: "+n)
    lines=["Automatically grouped observed interface names. These are clues, not reconstructed algorithms, call graphs or verified runtime behavior."]
    for group in FE.CATEGORIES:
        names=sorted(groups.get(group,[]))
        lines.append(f"\n{group}: {len(names)} matching symbols")
        lines.extend("  "+n for n in names[:35])
        if len(names)>35:lines.append(f"  [{len(names)-35} additional names omitted; full engine logs remain local]")
        if not names:lines.append("  No matches; not proof that the subsystem is absent.")
    return "\n".join(lines)

def inspect_job(folder,sha):
    # Accept only evidence explicitly matched to this artifact. Never mistake an error for findings.
    for filename in ("evidence.json","output.txt"):
        doc=EP.read_json(folder/filename)
        if doc is None:continue
        rows=[];seen=set()
        for x in EP.documents(doc):
            m=EP.metadata(x)
            if x.get("error") or m.get("sha256")!=sha:continue
            key=m.get("evidence_id") or m.get("operation")
            if key in seen:continue
            seen.add(key)
            if m.get("operation")=="inspect_analysis_view" and rows:continue
            rows.append(EP.summarize(x))
            if len(rows)>=8:break
        if rows:return "\n\n".join(rows)
    return None

def run(path,info=None,deep=False):
    p=Path(path).resolve(); info=dict(info or {})
    if not info:info=E.fingerprint(p)
    if "Windows PE" not in info.get("kind",""):raise ValueError("Select a Windows EXE or DLL.")
    if not info.get("sha256"):raise ValueError("Fingerprint is missing.")
    j=E.M.current(); runfolder=E.job_dir("one-click")
    EP.write_manifest(runfolder,info,"one-click")
    sections={};ledger=[]; planned=["Fingerprint verification","Dependency inventory","Feature interface categorization"]+[name for _,name in STATIC]+(["Ghidra native overview"] if deep else [])+["Generate handoff"]
    total=len(planned); completed=0; stopped=False
    report_path=runfolder/(re.sub(r"[^A-Za-z0-9_.-]+","-",p.stem)[:70]+"-development-handoff.txt")
    # Include prior user-created experiments and observations, not duplicates of current inspections.
    prior=[x for x in FE.saved_findings(info) if x["title"].startswith("Sample experiment:")]
    for x in prior:sections[x["title"]]=x["summary"]
    def begin(label):
        if j:
            j.update(batch=True,batch_step=completed+1,batch_total=total,batch_label=label,
                     stage=label,external=False,timeout=None,cpu=None,ram=None,workers=0,pid=None,
                     last_activity=time.monotonic(),cancelable=not j.cancel.is_set())
            j.append(f"STEP {completed+1}/{total}: {label}")
    def end(label,status,detail=""):
        nonlocal completed
        completed+=1
        ledger.append({"step":label,"status":status,"detail":detail[:600]})
        if j:j.append(f"{status}: {label}"+(" — "+detail[:180] if detail else ""))
        (runfolder/"run-status.json").write_text(json.dumps({"sha256":info["sha256"],"planned":planned,"stages":ledger,"deep_requested":deep},indent=2),encoding="utf-8")
    def export():
        run_notes="\n".join(x["status"]+" | "+x["step"]+(" | "+x["detail"] if x["detail"] else "") for x in ledger)
        if not deep:run_notes+="\nNOT REQUESTED | Ghidra deep analysis (optional, authorized targets only)"
        run_notes+="\nNOT AUTOMATED | Runtime behavior, hardware compatibility, user-created input/output experiments and exact algorithms."
        ordered={"One-click run coverage":run_notes,**sections}
        text=build_report(p.stem,"Independent implementation / interoperability investigation","Not supplied — derive proposed requirements from verified observations only.","","",info,ordered,[])
        report_path.write_text(text,encoding="utf-8")
        return text
    try:
        begin("Fingerprint verification")
        verified=E.fingerprint(p)
        if verified["sha256"]!=info["sha256"]:raise ValueError("Artifact changed since selection. Reopen it before analyzing.")
        end("Fingerprint verification","PASS",verified["sha256"])
        E.M.check_cancel()
        begin("Dependency inventory")
        data=None
        try:
            data=FE.dependency_scan(p)
            if not data["components"]:raise ValueError("No PE components successfully parsed.")
            sections["Dependency scanner / subsystem inventory"]=FE.dependency_text(data)
            FE.save_finding(info,"Dependency scanner / subsystem inventory",sections["Dependency scanner / subsystem inventory"],"dependencies")
            end("Dependency inventory","PASS",f"{len(data['components'])} parsed components; {len(data['installed_candidates'])} installed candidates")
        except InterruptedError:raise
        except Exception as ex:end("Dependency inventory","FAILED",str(ex))
        E.M.check_cancel()
        begin("Feature interface categorization")
        if data:
            sections["Feature investigation: automatically categorized interfaces"]=feature_summary(data)
            FE.save_finding(info,"Feature investigation: automatically categorized interfaces",sections["Feature investigation: automatically categorized interfaces"],"feature")
            end("Feature interface categorization","PASS")
        else:end("Feature interface categorization","SKIPPED","Dependency scan unavailable")
        ops=STATIC+([("analyze","Ghidra native overview")] if deep else [])
        for op,label in ops:
            E.M.check_cancel();begin(label)
            f=E.job_dir("one-click-"+op);EP.write_manifest(f,info,op)
            extra=[]
            if op=="inspect-artifact":extra=["--detail","summary","--evidence_output",str(f/"evidence.json")]
            elif op=="analyze":extra=["--provider","ghidra"]
            try:
                r=E.run_tool(E.rea_cmd(op,p,extra),f,900 if op=="analyze" else 180)
                status=r.splitlines()[0]
                findings=inspect_job(f,info["sha256"]) if status=="Exit code: 0" else None
                if findings:
                    sections[label]=findings
                    end(label,"PASS")
                else:
                    error=EP.read_json(f/"output.txt") or {}
                    detail=status
                    if isinstance(error,dict) and error.get("error"):detail+=" | "+str(error.get("message",""))[:500]
                    end(label,"CANCELLED" if j and j.cancel.is_set() else "INCOMPLETE",detail if status!="Exit code: 0" else "No matching structured evidence")
            except InterruptedError:raise
            except Exception as ex:end(label,"FAILED",str(ex))
        E.M.check_cancel()
    except InterruptedError:
        stopped=True
        if len(ledger)<total-1 and planned[len(ledger)] not in [x["step"] for x in ledger]:
            end(planned[len(ledger)],"CANCELLED","User requested cancellation")
    except Exception as ex:
        stopped=True
        if len(ledger)<total-1:end(planned[len(ledger)],"FAILED",str(ex))
    finally:
        for label in planned[:-1]:
            if label not in [x["step"] for x in ledger]:end(label,"SKIPPED","Run stopped before this step")
        begin("Generate handoff")
        end("Generate handoff","PASS","Report contains successful observations and coverage ledger.")
        try:export()
        except Exception as ex:
            ledger[-1]["status"]="FAILED";ledger[-1]["detail"]=str(ex)
            (runfolder/"run-status.json").write_text(json.dumps({"stages":ledger},indent=2),encoding="utf-8")
            raise
        if j:j.update(batch_step=total,batch_total=total,batch_label="Handoff saved",stage="Handoff saved",status="Completed with gaps" if any(x["status"]!="PASS" for x in ledger) else "Completed",external=True,cancelable=False,folder=str(runfolder),timeout=None)
    return {"report":str(report_path),"folder":str(runfolder),"ledger":ledger,"stopped":stopped}
