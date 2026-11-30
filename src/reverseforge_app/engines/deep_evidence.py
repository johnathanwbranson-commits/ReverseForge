"""Bounded, evidence-first native analysis extensions for ReverseForge."""
import collections, hashlib, json, re, shutil, struct, os, time
from pathlib import Path
import pefile
from reverseforge_app.core import engine as E
from reverseforge_app.engines import feature_evidence as FE

RULES=[
 ("Archive / compression",r"\b(?:archive|compress(?:ion|ed)?|decompress|extract(?:ion)?|lzma2?|bzip2|deflate|7z|zip|tar|gzip|crc32|codec|dictionary|solid|packed)\b|GetNumberOfFormats|GetHandlerProperty|CreateObject"),
 ("File and directory operations",r"ReadFile|WriteFile|CreateFile|FindFirstFile|FindNextFile|CopyFile|MoveFile|DeleteFile|GetFileAttributes|SetFile|SHFileOperation|\b(?:folder|directory|filesystem|filename|overwrite|file manager)\b"),
 ("Interface / menus / dialogs",r"CreateWindow|DialogBox|GetDlgItem|SetDlgItem|CreateToolbar|CreateStatus|Menu|ImageList|Clipboard|DragDrop|GetOpenFileName|GetSaveFileName|\b(?:dialog|toolbar|menu|status bar|select files)\b"),
 ("Module loading / plugins",r"LoadLibrary|GetProcAddress|FreeLibrary|GetModuleHandle|\b(?:plugin|plug-in|module)\b"),
 ("Network and shared folders",r"WNet|WinHttp|WinInet|WSA|socket|connect\b|\b(?:network|shared folder|proxy|https?)\b"),
 ("Graphics / image processing",r"Potrace|OpenGL|Direct2D|Direct3D|GDIPlus|CreateBitmap|libpng|libjpeg|Dither|\b(?:raster|vector|image processing|bitmap|SVG|DXF)\b"),
 ("Device / controller interfaces",r"SetupDi|FTDI|FT_Open|HidD|WinUsb|SetCommState|\b(?:serial port|UART|USB|GRBL|G-code|controller)\b"),
 ("Configuration / persistence",r"RegOpenKey|RegQueryValue|RegSetValue|GetPrivateProfile|WritePrivateProfile|\b(?:preferences|settings|configuration|registry|sqlite|JSON|XML)\b"),
 ("Task / progress handling",r"CreateThread|WaitForSingleObject|WaitForMultipleObjects|PostMessage|SetTimer|\b(?:progress|cancel|pause|background|thread|queue)\b"),
 ("Geometry / paths",r"\b(?:bezier|polygon|toolpath|engraving|laser|hatch|offset path)\b"),
]
PAT=[(g,re.compile(r,re.I)) for g,r in RULES]
SENSITIVE=re.compile(r"(?i)(?:license|licence|activation|trial|password|passwd|secret|credential|access.?token|private.?key|authenticat|bearer\s|https?://|[a-z]:[\\/]|(?:[A-Za-z0-9+/]{50,}={0,2}))")
DLL=re.compile(r"(?i)^[A-Za-z0-9_.+-]{1,100}\.(?:dll|pyd)$")
def safe(s):
    s=str(s).strip().replace("\r"," ").replace("\n"," ")
    if not s or SENSITIVE.search(s) or FE.PRIVATE.search(s):return ""
    return s[:180]
def classify(s):
    return [g for g,r in PAT if r.search(s)]
def peek_strings(p):
    with Path(p).open("rb") as f:raw=f.read(32*1024*1024)
    seen=set()
    for pattern,encoding in [(rb"[ -~]{4,240}","ascii"),(rb"(?:[ -~]\x00){4,240}","utf-16le")]:
        for m in re.finditer(pattern,raw):
            E.M.check_cancel()
            s=m.group().decode(encoding)
            if s not in seen:
                seen.add(s)
                if len(seen)>50000:return
                yield s

class ResourceReader:
    def __init__(self,raw,pos=0):self.raw=raw;self.pos=pos
    def read(self,fmt):
        values=struct.unpack_from("<"+fmt,self.raw,self.pos);self.pos+=struct.calcsize("<"+fmt)
        return values[0] if len(values)==1 else values
    def align(self,n=4):self.pos=(self.pos+n-1)//n*n
    def skip(self,n):
        self.pos+=n
        if self.pos>len(self.raw):raise ValueError("Truncated resource")
    def text(self,first=None):
        units=[] if first is None else [first]
        while len(units)<2048:
            n=self.read("H")
            if n==0:return bytes().join(struct.pack("<H",x) for x in units).decode("utf-16le",errors="replace")
            units.append(n)
        raise ValueError("Overlong resource text")
    def field(self):
        n=self.read("H")
        if n==0:return ""
        if n==0xffff:return "#"+str(self.read("H"))
        return self.text(n)

def menu_structure(raw):
    r=ResourceReader(raw);v,offset=r.read("HH")
    if v not in (0,1):raise ValueError("Unknown menu template version")
    r.pos=4+offset;count=0
    def level(depth):
        nonlocal count
        if depth>12:raise ValueError("Menu nesting limit")
        result=[]
        while True:
            count+=1
            if count>500:raise ValueError("Menu item limit")
            if v==0:
                flags=r.read("H");popup=bool(flags&0x10);ident=None if popup else r.read("H");label=r.text()
            else:
                r.align();typ,state,ident=r.read("III");flags=r.read("H");popup=bool(flags&1);label=r.text();r.align()
                if popup:r.read("I")
            row={"id":ident,"label":safe(label),"popup":popup}
            if popup:row["children"]=level(depth+1)
            result.append(row)
            if flags&0x80:return result
    tree=level(0)
    return {"template_version":v,"items":count,"tree":tree}

def dialog_structure(raw):
    r=ResourceReader(raw);ext=raw[:4]==b"\x01\x00\xff\xff"
    if ext:
        version,sig,helpid,exstyle,style,count,x,y,w,h=r.read("HHIIIHhhhh")
    else:style,exstyle,count,x,y,w,h=r.read("IIHhhhh")
    if count>500:raise ValueError("Dialog control limit")
    menu=r.field();cls=r.field();title=r.field()
    if style&0x40:
        r.read("H")
        if ext:r.read("HBB")
        r.field()
    ctr=[]
    for _ in range(count):
        r.align()
        if ext:helpid,exstyle,style,x,y,w,h,ident=r.read("IIIhhhhI")
        else:style,exstyle,x,y,w,h,ident=r.read("IIhhhhH")
        cls=r.field();label=r.field();extra=r.read("H")
        if extra:r.skip(extra if ext else max(0,extra-2))
        ctr.append({"id":ident,"class":safe(cls),"label":safe(label),"bounds":[x,y,w,h]})
    return {"template":"extended" if ext else "standard","controls":count,"title":safe(title),"control_classes":dict(collections.Counter(c["class"] for c in ctr)),"control_details":ctr}

def resource_inventory(p):
    pe=pefile.PE(str(p),fast_load=True)
    rows=[];names=collections.Counter()
    try:
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]])
        for t in getattr(getattr(pe,"DIRECTORY_ENTRY_RESOURCE",None),"entries",[]):
            typ=t.id if t.id is not None else str(t.name)
            for n in getattr(getattr(t,"directory",None),"entries",[]):
                ident=n.id if n.id is not None else str(n.name)
                for lang in getattr(getattr(n,"directory",None),"entries",[]):
                    d=getattr(lang,"data",None)
                    if not d:continue
                    size=d.struct.Size; names[str(typ)]+=1
                    if typ not in (4,5,6) or len(rows)>=160 or size>1024*1024:continue
                    raw=pe.get_data(d.struct.OffsetToData,size)
                    row={"type":{4:"menu",5:"dialog",6:"string table"}[typ],"id":ident,"language":lang.id,"size":size}
                    try:
                        if typ==5:
                            row.update(dialog_structure(raw))
                        elif typ==4:
                            row.update(menu_structure(raw))
                        else:
                            pos=0; nonempty=0; labels=[]
                            for i in range(16):
                                length=struct.unpack_from("<H",raw,pos)[0];pos+=2
                                if pos+2*length>len(raw):raise ValueError("Truncated string table")
                                s=raw[pos:pos+2*length].decode("utf-16le",errors="replace");pos+=2*length
                                if length:nonempty+=1
                                if safe(s) and classify(s):labels.append(safe(s))
                            row["nonempty_slots"]=nonempty;row["relevant_labels"]=labels[:8]
                    except (struct.error,ValueError):row["parse_status"]="incomplete template"
                    rows.append(row)
        return {"type_counts":dict(names),"templates":rows,"limits":"160 menu/dialog/string-table language variants; 1 MiB per resource. Standard/extended menu and dialog templates parsed where supported; incomplete templates labeled."}
    finally:pe.close()

def related(p,folder):
    p=Path(p).resolve();base=p.parent
    candidates=[];direct=FE.pe_inventory(p,True)
    loaders=sorted({s for values in direct["imports"].values() for s in values if re.search(r"LoadLibrary|GetProcAddress|LdrLoadDll",s,re.I)})
    literal_dlls=sorted({s for s in peek_strings(p) if DLL.fullmatch(s) and safe(s)},key=str.lower)
    directnames={s.lower() for s in direct["imports"]}
    referenced={s.lower() for s in literal_dlls}
    for q in base.iterdir():
        if q==p or q.suffix.lower() not in (".dll",".exe",".pyd") or not q.is_file() or q.is_symlink() or getattr(q,"is_junction",lambda:False)() or not safe(q.name):continue
        rank=0 if q.name.lower() in directnames else 1 if q.name.lower() in referenced else 2 if q.suffix.lower()==".dll" else 3
        candidates.append((rank,q))
    candidates.sort(key=lambda x:(x[0],x[1].name.lower()))
    rows=[]
    for rank,q in candidates[:8]:
        E.M.check_cancel()
        try:
            if q.stat().st_size>64*1024*1024:raise ValueError("above 64 MiB limit")
            inv=FE.pe_inventory(q,True)
            groups=collections.Counter(g for name in list(inv["exports"])+[s for v in inv["imports"].values() for s in v] if safe(name) for g in classify(name))
            fp=E.fingerprint(q)
            rows.append({"name":q.name,"relationship":["static import","DLL name literal in root (candidate dynamic load)","same-directory DLL candidate","same-directory EXE candidate"][rank],"size":fp["size"],"sha256":fp["sha256"],"machine":inv["machine"],"import_libraries":list(inv["imports"]),"exports_count":len(inv["exports"]),"export_examples":[x for x in inv["exports"] if safe(x)][:30],"feature_matches":dict(groups)})
        except InterruptedError:raise
        except Exception as ex:rows.append({"name":q.name,"status":"incomplete","reason":str(ex)[:180]})
    record={"loader_imports":loaders,"dll_literal_candidates":literal_dlls[:100],"related_candidates":len(candidates),"inspected":rows,"limits":"Up to 8 immediate sibling executables/libraries, 64 MiB each. DLL literals and loader imports are potential dynamic-loading clues, not proof of actual loading. Related components receive static PE inventory, not recursive Ghidra analysis."}
    (folder/"related.json").write_text(json.dumps(record,indent=2),encoding="utf-8")
    lines=["Dynamic loading APIs: "+(", ".join(loaders) or "none found in direct imports"),"DLL literal candidates: "+(", ".join(literal_dlls[:40]) or "none found"),record["limits"]]
    for x in rows:
        if "status" in x:lines.append(x["name"]+": incomplete — "+x["reason"]);continue
        lines.append(f'{x["name"]} | {x["relationship"]} | {x["size"]:,} bytes | {x["machine"]} | SHA256 {x["sha256"]}')
        lines.append("  Imports: "+", ".join(x["import_libraries"][:30]))
        lines.append(f'  Exports ({x["exports_count"]}): '+", ".join(x["export_examples"]))
        lines.append("  Feature matches: "+json.dumps(x["feature_matches"]))
    return "\n".join(lines),record

def static_strings(p,folder):
    groups=collections.defaultdict(set);count=0
    for s in peek_strings(p):
        count+=1
        if not safe(s):continue
        for group in classify(s):
            if len(groups[group])<80:groups[group].add(safe(s))
    record={k:sorted(v) for k,v in groups.items()}
    (folder/"relevant-strings.json").write_text(json.dumps(record,indent=2,ensure_ascii=False),encoding="utf-8")
    lines=[f"{count} distinct candidate printable sequences scanned (first 32 MiB, up to 50,000); these are literal clues, not verified UI behavior."]
    for g,v in sorted(record.items()):lines.append(f"{g}: "+ " | ".join(v[:15]))
    return "\n".join(lines)

def native_inventory(p,folder,budget=None):
    from reverseforge_app.core import performance as P
    b=budget or P.budget(P.load())
    launcher=E.GHIDRA/"support/analyzeHeadless.bat"
    script=E.RESOURCES/"ReverseForgeInventory.java"
    if not launcher.is_file() or not script.is_file():raise RuntimeError("Ghidra or ReverseForge inventory script missing")
    # Use a private workspace copy, never import or write into the selected installation.
    # Reject cmd metacharacters in paths used by the Windows batch launcher.
    for q in (launcher,folder,script.parent):
        if re.search(r'[%!^&|<>()"\r\n]',str(q)):raise ValueError("Ghidra batch path contains unsupported shell characters; select a simpler workspace path")
    copy=folder/"target.exe"; shutil.copy2(p,copy)
    if P.sha(copy)!=P.sha(p):raise ValueError("Target changed while copying")
    out=folder/"native-inventory.jsonl"
    args=[str(launcher),str(folder),"rf_inventory","-import",str(copy),"-scriptPath",str(script.parent),"-postScript",script.name,str(out),"-max-cpu",str(b["native_cpu"]),"-analysisTimeoutPerFile",str(max(60,b["timeout"]-90)),"-deleteProject"]
    r=E.run_tool(args,folder,b["timeout"],{"GHIDRA_HEADLESS_MAXMEM":str(b["heap_mb"])+"M"})
    if not r.startswith("Exit code: 0") or not out.is_file():raise RuntimeError(r.splitlines()[0]+"; see native inventory log")
    result=summarize_native(out)
    # Do not treat a timed-out Ghidra autoanalysis as exhaustive.
    log=(folder/"output.txt").read_text(encoding="utf-8",errors="replace")
    if re.search(r"analysis (?:timed out|timeout)|analysis time limit exceeded",log,re.I):
        result["partial"]=True
        result["summary"]="Ghidra reported an analysis timeout; inventory is partial.\n"+result["summary"]
    return result

def summarize_native(path):
    funcs={};edges=collections.defaultdict(set);incoming=collections.Counter();strrefs=collections.defaultdict(set);strgroups=collections.defaultdict(set);end=None;meta={}
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            E.M.check_cancel()
            row=json.loads(line);kind=row.get("kind")
            if kind=="meta":meta=row
            elif kind=="function":funcs[row["id"]]=row
            elif kind=="call":
                edges[row["from"]].add((row["to"],row["name"],row["external"]))
                incoming[row["to"]]+=1
            elif kind=="string":
                s=safe(row["value"])
                if not s:continue
                for g in classify(s):
                    if len(strgroups[g])<100:strgroups[g].add(s)
                    for ref in row["refs"]:
                        if len(strrefs[ref])<50:strrefs[ref].add((g,s))
            elif kind=="end":end=row
    if not end:raise ValueError("Incomplete Ghidra inventory: missing completion marker")
    groups=collections.defaultdict(list);direct=0
    for fid,fn in funcs.items():
        name=safe(fn["name"])
        if not name:continue
        calls=[(to,safe(n),ext) for to,n,ext in edges[fid] if safe(n)]
        direct+=len(calls)
        signals=collections.defaultdict(set)
        for g in classify(name):signals[g].add("name: "+name)
        for to,n,ext in calls:
            for g in classify(n):signals[g].add("calls: "+n)
        for g,s in strrefs[fid]:signals[g].add("references literal: "+s)
        for g,v in signals.items():groups[g].append((len(v),fid,name,v,calls))
    lines=[f'Ghidra language: {meta.get("language","unknown")}',f'Indexed {end["functions"]:,} procedures, {end["strings"]:,} defined strings, {end["edges"]:,} direct caller/callee relationships.',"Static references only; indirect calls, dynamically resolved targets, and reachability may be missing. Auto-generated FUN names are not semantic function names.",f"Inventory limits reached: functions={end['function_cap']}, strings={end['string_cap']}, edges={end['edge_cap']}"]
    lines.append("\nProcedure categorization and focused follow-ups (ranked by observed named calls / string references, not inferred source):")
    for g,items in sorted(groups.items()):
        lines.append(f"\n{g}: {len(items)} candidate procedures")
        for score,fid,name,signals,calls in sorted(items,key=lambda r:(-r[0],-incoming[r[1]],r[2]))[:4]:
            lines.append(f"  {name} [{fid}] | incoming static relationships {incoming[fid]} | outgoing {len(edges[fid])}")
            lines.append("    Evidence: "+"; ".join(sorted(signals)[:6]))
            lines.append("    Calls: "+", ".join(sorted({n for _,n,_ in calls})[:8]))
    lines.append("\nRelevant Ghidra strings (grouped; literal clues only):")
    for g,v in sorted(strgroups.items()):lines.append(g+": "+" | ".join(sorted(v)[:10]))
    lines.append("\nCall graph: top non-thunk internal procedures by incoming direct relationships (not proof of feature importance):")
    for fid in sorted(funcs,key=lambda f:-incoming[f])[:15]:
        f=funcs[fid];n=safe(f["name"])
        if n and not f["thunk"]:lines.append(f"  {n} [{fid}]: {incoming[fid]} incoming, {len(edges[fid])} outgoing")
    partial=any(end[k] for k in ("function_cap","string_cap","edge_cap"))
    return {"summary":"\n".join(lines),"partial":partial,"counts":end,"groups":{g:len(v) for g,v in groups.items()}}

def roadmap(sections):
    body="\n".join(str(v) for v in sections.values())
    evidence=[]
    for group in ("Archive / compression","File and directory operations","Interface / menus / dialogs","Network and shared folders","Graphics / image processing","Device / controller interfaces","Configuration / persistence","Task / progress handling","Geometry / paths"):
        if re.search(re.escape(group)+r": (?!0\b|none found)",body,re.I):evidence.append(group)
    steps=[]
    if "Archive / compression" in evidence:steps.append("Archive formats: compare original user-created archives, list/create/extract round trips and compression settings. Use documented format libraries; validate traversal protection and integrity.")
    if "File and directory operations" in evidence:steps.append("File workflows: verify navigation, copy/move conflict handling and permissions with temporary test files.")
    if "Interface / menus / dialogs" in evidence:steps.append("UI workflows: record visible menus, dialogs, keyboard shortcuts and expected error states; design original assets.")
    if "Device / controller interfaces" in evidence or "Geometry / paths" in evidence:steps.append("Device and geometry workflows: identify documented protocols, input/output formats and simulation tests before hardware operation.")
    if "Graphics / image processing" in evidence:steps.append("Graphics: compare small original images and outputs; validate dimensions, color handling and transforms.")
    if "Network and shared folders" in evidence:steps.append("Networking: validate only authorized local/share interactions and documented interfaces.")
    if "Configuration / persistence" in evidence:steps.append("Settings: compare user-created configurations before and after a controlled change.")
    if not steps:steps.append("Identify the target's visible workflows and create representative input/output tests before inferring requirements.")
    steps.append("Inspect relevant related components when needed; dynamic loading candidates require independent confirmation. No exact algorithms or runtime equivalence are asserted.")
    return "\n".join("- "+s for s in steps)
