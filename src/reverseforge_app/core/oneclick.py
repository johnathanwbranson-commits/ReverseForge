"""One-click development evidence workflow for native Windows PE files."""
import json, time, re, hashlib
from pathlib import Path
from reverseforge_app.core import engine as E
from reverseforge_app.reports import evidence_pack as EP
from reverseforge_app.engines import feature_evidence as FE
from reverseforge_app.engines import deep_evidence as DE
from reverseforge_app.engines import native_intelligence as NI
from reverseforge_app.engines import module_intelligence as MI
from reverseforge_app.core import investigations as J
from reverseforge_app.core import native_specification as NS
from reverseforge_app.core import performance as P
from reverseforge_app.reports.handoff import build_report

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
            if m.get("operation")=="inspect_artifact":
                n=x.get("normalized_result") or {}
                rows.append("REA root artifact inspection | "+str(m.get("evidence_id"))+"\nCoverage: "+json.dumps(n.get("coverage",{}))+"\nLimitations: "+"; ".join(n.get("limitations",[]))+"\nRoot format: "+str((n.get("subject") or {}).get("root_format")))
                return "\n".join(rows)
            rows.append(EP.summarize(x))
            if len(rows)>=8:break
        if rows:return "\n\n".join(rows)
    return None

def run(path,info=None,deep=False,settings=None):
    b=P.budget(settings if settings is not None else P.load())
    p=Path(path).resolve(); info=dict(info or {})
    if not info:info=E.fingerprint(p)
    if "Windows PE" not in info.get("kind",""):raise ValueError("Select a Windows EXE or DLL.")
    if not info.get("sha256"):raise ValueError("Fingerprint is missing.")
    import pefile
    try:
        pe=pefile.PE(str(p),fast_load=True);info["machine"]=hex(pe.FILE_HEADER.Machine);pe.close()
    except (OSError,pefile.PEFormatError):pass
    j=E.M.current(); runfolder=E.job_dir("one-click");root_inventory=None;module_inventories={}
    EP.write_manifest(runfolder,info,"one-click")
    sections={"Performance configuration":P.describe(b)};ledger=[]; planned=["Fingerprint verification","Dependency inventory","Feature interface categorization","Related binaries and dynamic loading clues","Relevant printable strings","Menu and dialog resources","Candidate functional specification"]+[name for _,name in STATIC]+(["Ghidra procedure, call graph and string analysis","Native function intelligence"] if deep else [])+(["Related DLL deep analysis"] if deep and b["related_deep"] else [])+(["Relationship intelligence and module handoff"] if deep else [])+["Generate handoff"]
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
        ordered={"One-click run coverage":run_notes,"Application-specific development roadmap":DE.roadmap(sections)}
        priority=["Candidate functional specification","Ghidra procedure, call graph and string analysis","Related binaries and dynamic loading clues","Menu and dialog resources","Relevant printable strings","Feature interface categorization","Feature investigation: automatically categorized interfaces"]
        ordered.update({k:sections[k] for k in priority if k in sections})
        ordered.update({k:v for k,v in sections.items() if k not in ordered})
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
        def static_stage(label,fn):
            E.M.check_cancel();begin(label)
            try:
                summary,detail=fn()
                sections[label]=summary
                end(label,"PASS",detail)
            except InterruptedError:raise
            except Exception as ex:end(label,"INCOMPLETE",str(ex))
        def related_stage():
            summary,record=DE.related(p,runfolder)
            return summary,f"{len(record['inspected'])} related candidates inspected (see individual status)"
        def resource_stage():
            record=DE.resource_inventory(p)
            (runfolder/"ui-resources.json").write_text(json.dumps(record,indent=2,ensure_ascii=False),encoding="utf-8")
            rows=record["templates"]
            lines=["Resource counts: "+json.dumps(record["type_counts"]),record["limits"]]
            for x in rows:
                if x["type"] in ("menu","dialog"):
                    compact=dict(x)
                    if "control_details" in compact:
                        compact["control_examples"]=compact.pop("control_details")[:12]
                    lines.append(json.dumps(compact,ensure_ascii=False))
            strings=[s for x in rows if x["type"]=="string table" for s in x.get("relevant_labels",[])]
            lines.append("Relevant string table labels: "+" | ".join(dict.fromkeys(strings[:60])))
            return "\n".join(lines),f"{len(rows)} template variants indexed"
        static_stage("Related binaries and dynamic loading clues",related_stage)
        static_stage("Relevant printable strings",lambda:(DE.static_strings(p,runfolder),"Grouped by observed feature terms"))
        static_stage("Menu and dialog resources",resource_stage)
        E.M.check_cancel();label="Candidate functional specification";begin(label)
        try:
            spec=NS.write(runfolder,J.read_json(runfolder/"ui-resources.json"),info["sha256"])
            sections[label]="Resource-derived candidate inventory: "+json.dumps(spec["counts"])+". "+spec["limits"]+" Behavior not recorded; implementation not evaluated. See feature-inventory.json and functional-requirements.md."
            end(label,"INCOMPLETE" if spec["bounded"] else "PASS",f'{len(spec["records"])} candidate records; 0 verified requirements')
        except InterruptedError:raise
        except Exception as ex:end(label,"INCOMPLETE","Candidate specification unavailable: "+type(ex).__name__)
        def inspect_uncached(op,label):
            f=E.job_dir("one-click-"+op);EP.write_manifest(f,info,op)
            extra=["--detail","summary","--evidence_output",str(f/"evidence.json")] if op=="inspect-artifact" else []
            r=E.run_tool(E.rea_cmd(op,p,extra),f,min(b["timeout"],600))
            status=r.splitlines()[0]
            if E.M.current() and E.M.current().cancel.is_set():raise InterruptedError("Cancelled")
            findings=inspect_job(f,info["sha256"]) if status=="Exit code: 0" else None
            if findings:return findings
            raise RuntimeError(status if status!="Exit code: 0" else "No matching structured evidence")
        def inspect(op,label):
            return P.cached_inspection(p,op,info["sha256"],b["cache"],lambda:inspect_uncached(op,label))
        begin("Parallel REA inspections")
        def complete(label,pair):
            status,value=pair
            if status=="PASS":
                summary,hit=value;sections[label]=summary;end(label,"PASS","CACHE HIT" if hit else "")
            else:end(label,status,str(value))
            if j:j.update(batch_step=min(completed+1,total),batch_label="Parallel REA inspections",cancelable=not j.cancel.is_set())
        P.parallel([(label,lambda op=op,label=label:inspect(op,label)) for op,label in STATIC],b["workers"],j,complete)
        if deep:
            E.M.check_cancel();label="Ghidra procedure, call graph and string analysis";begin(label)
            f=E.job_dir("one-click-native-inventory");EP.write_manifest(f,info,"native-inventory")
            try:
                result=P.cached_native(p,f,{**b,"native_cpu":b["cpu"]},DE.native_inventory,DE.summarize_native)
                sections[label]=result["summary"]
                FE.save_finding(info,"Ghidra procedure relationships and string references",result["summary"],"native")
                (runfolder/"native-summary.json").write_text(json.dumps({"counts":result["counts"],"groups":result["groups"],"partial":result["partial"],"cached":result.get("cached",False),"local_job":f.name},indent=2),encoding="utf-8")
                end(label,"INCOMPLETE" if result["partial"] else "PASS",("CACHE HIT; " if result.get("cached") else "")+f'{result["counts"]["functions"]} procedures; {result["counts"]["edges"]} direct relationships; {result["counts"]["strings"]} defined strings')
            except InterruptedError:raise
            except Exception as ex:end(label,"CANCELLED" if j and j.cancel.is_set() else "INCOMPLETE",str(ex))
            E.M.check_cancel();label="Native function intelligence";begin(label)
            try:
                raw_path=f/"native-inventory.jsonl"
                if not raw_path.is_file():end(label,"SKIPPED","No completed native inventory")
                else:
                    if raw_path.stat().st_size>64*1024*1024:raise ValueError("Classification input exceeds 64 MiB")
                    root_inventory=raw_path
                    intelligence=NI.classify_inventory(raw_path.read_bytes())
                    (runfolder/"native-intelligence.json").write_text(json.dumps(intelligence,indent=2),encoding="utf-8")
                    sections[label]=f'{intelligence["classified"]}/{intelligence["procedures"]} procedures with subsystem clues. Category counts: '+json.dumps(intelligence["category_counts"])+". "+intelligence["limits"]+" Detailed anonymous category references: native-intelligence.json."
                    end(label,"INCOMPLETE" if intelligence["partial"] else "PASS",f'{intelligence["classified"]} classified procedure candidates; {intelligence["unclassified"]} unresolved')
            except InterruptedError:raise
            except Exception as ex:end(label,"INCOMPLETE","Classification unavailable; original inventory retained")
        if deep and b["related_deep"]:
            E.M.check_cancel();label="Related DLL deep analysis";begin(label)
            rows=json.loads((runfolder/"related.json").read_text(encoding="utf-8"))["inspected"] if (runfolder/"related.json").is_file() else []
            candidates=MI.prioritize({"inspected":rows},info.get("machine"))
            candidates=[x for x in candidates if x["name"].lower().endswith(".dll") and x["architecture_match"]]
            candidates=candidates[:b["related_limit"]]
            def dll(row):
                q=p.parent/row["name"]
                if P.sha(q)!=row["sha256"]:raise ValueError("Related binary changed")
                f=E.job_dir("related-native");EP.write_manifest(f,{"sha256":row["sha256"],"name":q.name},"native-inventory")
                result=P.cached_native(q,f,b,DE.native_inventory,DE.summarize_native)
                return {"summary":result["summary"],"partial":result["partial"],"cached":result.get("cached",False),"inventory":f/"native-inventory.jsonl"}
            outputs=P.parallel([(x["name"],lambda x=x:dll(x)) for x in candidates],b["native_workers"],j)
            lines=[];good=0
            for x in candidates:
                st,val=outputs[x["name"]]
                if st=="PASS":
                    good+=not val["partial"]
                    module_inventories[x["sha256"]]=val["inventory"]
                    lines.append(x["name"]+(" (cached)" if val["cached"] else "")+"\n"+val["summary"][:6000])
                else:lines.append(x["name"]+": "+st+" "+str(val))
            sections[label]="\n\n".join(lines) or "No eligible DLL candidates."
            end(label,"PASS" if candidates and good==len(candidates) else "INCOMPLETE",f"{good}/{len(candidates)} selected DLL inventories completed")
        if deep:
            E.M.check_cancel();label="Relationship intelligence and module handoff";begin(label)
            try:
                related=json.loads((runfolder/"related.json").read_text(encoding="utf-8")) if (runfolder/"related.json").is_file() else {}
                manifest=MI.package(runfolder,info,root_inventory,related,module_inventories)
                if root_inventory:
                    g=J.parse_native(J.raw_file(root_inventory));r=g.intelligence()
                    J.atomic(runfolder/"relationship-intelligence.json",r)
                    sections[label]=f'{r["direct"]} direct category clues; {r["inferred"]} relationship candidates; {r["unresolved"]} unresolved; {r["hub_candidates"]} hub candidates. '+r["limits"]+"\nSuggested follow-ups: "+", ".join(x["name"] for x in manifest["modules"][1:4])+"\nSee native-relationship-handoff.zip for module-scoped evidence."
                    end(label,"INCOMPLETE" if g.partial or g.capped else "PASS",f'{r["inferred"]} graph-supported candidates; {len(manifest["modules"])} module records')
                else:end(label,"INCOMPLETE","Module metadata only; root inventory unavailable")
            except InterruptedError:raise
            except Exception as ex:end(label,"INCOMPLETE","Relationship package unavailable: "+type(ex).__name__)
        E.M.check_cancel()
        if P.sha(p)!=info["sha256"]:raise ValueError("Target changed during analysis; discard report and rerun.")
    except InterruptedError:
        stopped=True
        missing=[x for x in planned[:-1] if x not in [r["step"] for r in ledger]]
        if missing:end(missing[0],"CANCELLED","User requested cancellation")
    except Exception as ex:
        stopped=True
        missing=[x for x in planned[:-1] if x not in [r["step"] for r in ledger]]
        if missing:end(missing[0],"FAILED",str(ex))
        else:sections["Integrity warning"]=str(ex);ledger[0]["status"]="FAILED";ledger[0]["detail"]=str(ex)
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
