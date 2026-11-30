"""Feature-oriented evidence, dependency inventory and observable sample comparisons."""
import collections, hashlib, json, os, re, zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
from reverseforge_app.core import engine as E
import pefile

CATEGORIES={
 "Archive / compression":r"\b(?:7z|zip|archive|compress|lzma|deflate|bzip2|gzip|crc32)\b|GetNumberOfFormats|GetHandlerProperty|CreateEncoder|CreateDecoder",
 "Graphics / UI":r"qt[56]|qtcore|qtgui|qtwidgets|comctl32|comdlg32|imagelist|opengl|d3d|direct2d|gdi32|gdiplus|user32|dwrite|freetype",
 "Image processing / vector tracing":r"potrace|opencv|libpng|jpeg|tiff|webp|bitmap|raster|dither|trace|image|cairo|clipper",
 "Device discovery / communication":r"ftdi|ftd2|^ft_|usb|setupapi|cfgmgr|serial|comport|hid\.dll|uart|baud",
 "Networking":r"wnet|mpr\.dll|winsock|ws2_32|winhttp|wininet|qtnetwork|curl|socket|tcp|udp",
 "Storage / file formats":r"sqlite|xml|json|zlib|zip|archive|file|filesystem",
 "Geometry / toolpaths":r"bezier|polygon|geometry|toolpath|gcode|offsetpath|hatch|engrave|grbl|ruida|laser",
 "Runtime / platform":r"vcruntime|msvcp|ucrt|kernel32|kernelbase|ntdll|api-ms-win|advapi",
}
PRIVATE=re.compile(r"licen[cs]|activat|trial|password|secret|credential|token|private.?key|authenticat",re.I)
def category(name):
    if PRIVATE.search(name):return "Excluded licensing / sensitive"
    for k,r in CATEGORIES.items():
        if re.search(r,name,re.I):return k
    return "Other / unclassified"

def pe_inventory(path, functions=False):
    pe=pefile.PE(str(path),fast_load=True)
    try:
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"],pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXPORT"]])
        imports={}
        for attr in ("DIRECTORY_ENTRY_IMPORT","DIRECTORY_ENTRY_DELAY_IMPORT"):
            for row in getattr(pe,attr,[]):
                name=row.dll.decode("ascii","replace")
                if PRIVATE.search(name):continue
                vals=imports.setdefault(name,[])
                for imp in row.imports:
                    n=imp.name.decode("ascii","replace") if imp.name else "ordinal:"+str(imp.ordinal)
                    if not PRIVATE.search(n):vals.append(n)
        exports=[]
        for sym in getattr(getattr(pe,"DIRECTORY_ENTRY_EXPORT",None),"symbols",[]):
            if sym.name:
                n=sym.name.decode("ascii","replace")
                if not PRIVATE.search(n):exports.append(n)
        return {"name":Path(path).name,"machine":hex(pe.FILE_HEADER.Machine),"imports":imports if functions else {k:len(v) for k,v in imports.items()},"exports":exports if functions else len(exports)}
    finally:pe.close()

def dependency_scan(path):
    p=Path(path).resolve();base=p.parent
    groups=collections.defaultdict(set);components=[];failures=[];seen=set();queue=[(p,0)]
    # Inventory DLLs/executables in the installation tree, excluding reparse points and symlinks.
    candidates={}; scanned=0
    for root,dirs,files in os.walk(base,followlinks=False):
        root=Path(root)
        dirs[:]=[n for n in dirs if not (root/n).is_symlink() and not getattr(root/n,"is_junction",lambda:False)() and len((root/n).relative_to(base).parts)<=3]
        for name in files:
            if Path(name).suffix.lower() not in (".dll",".exe",".pyd"):continue
            q=root/name
            if q.is_symlink() or getattr(q,"is_junction",lambda:False)() or PRIVATE.search(name):continue
            candidates.setdefault(name.lower(),[]).append(q);scanned+=1
            if scanned>=400:break
        if scanned>=400:break
    while queue and len(components)<180:
        E.M.check_cancel()
        q,depth=queue.pop(0);key=str(q).lower()
        if key in seen:continue
        seen.add(key)
        try:
            if q.stat().st_size>128*1024*1024:raise ValueError("over per-file limit")
            row=pe_inventory(q,functions=(q==p))
            row["relative_path"]=str(q.relative_to(base));row["depth"]=depth
            components.append(row)
            for n in row["imports"]:
                groups[category(n)].add(n)
                matches=candidates.get(n.lower(),[])
                if len(matches)==1 and depth<5:queue.append((matches[0],depth+1))
                elif len(matches)>1:failures.append(n+": multiple local candidates; not resolved")
        except (OSError,ValueError,pefile.PEFormatError) as ex:failures.append(q.name+": "+str(ex)[:150])
    # Also enumerate unreferenced installed components; presence does not establish use.
    installed=sorted({q.name for paths in candidates.values() for q in paths},key=str.lower)
    for n in installed:groups[category(n)].add(n)
    return {"root":p.name,"components":components,"installed_candidates":installed,"groups":{k:sorted(v) for k,v in groups.items() if k!="Excluded licensing / sensitive"},"failures":failures[:30],"limits":"At most 400 installation candidates, 180 parsed components, five dependency levels, 128 MiB per binary; local name matching only, not Windows loader resolution."}

def dependency_text(data):
    rows=["Observed installation inventory and static dependencies. Presence/imports are clues, not proof of runtime use.",data["limits"],""]
    for group,names in sorted(data["groups"].items()):
        rows.append(group+": "+", ".join(names))
    rows+=["","Dependency graph (local candidates; arrows represent imports, not runtime calls):"]
    for c in data["components"]:
        names=[k for k in c["imports"] if not PRIVATE.search(k)]
        rows.append(c["relative_path"]+" -> "+", ".join(names))
    rows+=["","Installed candidates: "+", ".join(data["installed_candidates"])]
    if data["failures"]:rows+=["","Unresolved: "+"; ".join(data["failures"])]
    return "\n".join(rows)

def feature_matches(data,query):
    terms=[t.lower() for t in re.findall(r"[\w.-]+",query) if len(t)>1 and not PRIVATE.search(t)]
    if not terms:return []
    out=[]
    for c in data.get("components",[]):
        for lib,functions in c.get("imports",{}).items():
            for sym in ([lib]+functions if isinstance(functions,list) else [lib]):
                if PRIVATE.search(sym):continue
                if any(t in sym.lower() for t in terms):
                    out.append(f'{c["relative_path"]} | import {lib} | {sym}')
        for sym in c.get("exports",[]) if isinstance(c.get("exports"),list) else []:
            if not PRIVATE.search(sym) and any(t in sym.lower() for t in terms):out.append(f'{c["relative_path"]} | export {sym}')
    return sorted(set(out))[:180]

def read_sample(path):
    p=Path(path)
    if p.stat().st_size>8*1024*1024:raise ValueError("Sample exceeds 8 MiB; use a small controlled experiment.")
    data=p.read_bytes()
    try:text=data.decode("utf-8-sig") if not data.startswith((b"\xff\xfe",b"\xfe\xff")) else data.decode("utf-16")
    except UnicodeError:text=None
    return p,data,text

def sample_facts(path):
    p,data,text=read_sample(path)
    out={"file":p.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
    if text is None or "\x00" in text:
        out["format"]="binary";return out
    if p.suffix.lower() in (".svg",".xml",".lbrn",".lbrn2"):
        try:
            root=ET.fromstring(text);counts=collections.Counter();attrs=collections.defaultdict(set)
            for el in root.iter():
                name=el.tag.rsplit("}",1)[-1];counts[name]+=1
                for k in el.attrib:
                    if not PRIVATE.search(k):attrs[name].add(k)
            out.update(format="XML",elements=dict(counts),attributes={k:sorted(v) for k,v in attrs.items()})
            return out
        except ET.ParseError:pass
    if p.suffix.lower() in (".gcode",".gc",".nc",".ngc",".tap"):
        cmds=collections.Counter();ranges=collections.defaultdict(list)
        for line in text.splitlines():
            line=re.sub(r"\([^)]*\)","",line.split(";",1)[0]).upper()
            for letter,val in re.findall(r"([A-Z])\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))",line):
                if letter in "GM":cmds[letter+val]+=1
                if letter in "XYZFS":ranges[letter].append(float(val))
        out.update(format="G-code text",lines=len(text.splitlines()),commands=dict(cmds),word_ranges={k:{"min":min(v),"max":max(v),"count":len(v)} for k,v in ranges.items()})
        out["limitation"]="Lexical word ranges only, not simulated coordinates, actual power, machine safety or modal semantics."
    else:out.update(format="text",lines=len(text.splitlines()))
    return out

def compare_samples(a,b,note=""):
    fa,fb=sample_facts(a),sample_facts(b)
    lines=["Controlled experiment: "+(note or "No change described"),"Sample A: "+json.dumps(fa,ensure_ascii=False,indent=2),"Sample B: "+json.dumps(fb,ensure_ascii=False,indent=2)]
    if fa["format"]==fb["format"]=="XML":
        _,_,ta=read_sample(a);_,_,tb=read_sample(b)
        aa=list(ET.fromstring(ta).iter());bb=list(ET.fromstring(tb).iter())
        changes=[]
        if len(aa)==len(bb) and all(x.tag==y.tag for x,y in zip(aa,bb)):
            for i,(x,y) in enumerate(zip(aa,bb)):
                for k in sorted(set(x.attrib)|set(y.attrib)):
                    if not PRIVATE.search(k) and x.get(k)!=y.get(k):
                        changes.append(f"element {i} {x.tag.rsplit('}',1)[-1]}.{k}: {str(x.get(k))[:100]} -> {str(y.get(k))[:100]}")
            lines+=["Aligned element attribute changes (first 80):",*changes[:80]]
        else:lines.append("Element structure changed; no positional attribute alignment asserted.")
    elif fa["format"]==fb["format"]=="G-code text":
        keys=set(fa["commands"])|set(fb["commands"])
        lines+=["Command count changes:",*[f"{k}: {fa['commands'].get(k,0)} -> {fb['commands'].get(k,0)}" for k in sorted(keys) if fa["commands"].get(k,0)!=fb["commands"].get(k,0)]]
    lines.append("These are observations from user-provided files, not recovered implementation or machine commands to execute.")
    return "\n".join(lines)

def save_finding(info,title,summary,kind="feature"):
    folder=E.job_dir("finding-"+kind)
    (folder/"finding.json").write_text(json.dumps({"sha256":info["sha256"],"title":title,"summary":summary,"kind":kind},ensure_ascii=False,indent=2),encoding="utf-8")
    return folder

def saved_findings(info):
    result=[];seen=set()
    for folder in sorted(E.WORK.glob("*-finding-*"),reverse=True):
        try:d=json.loads((folder/"finding.json").read_text(encoding="utf-8"))
        except (OSError,ValueError):continue
        if d.get("sha256")!=info.get("sha256") or not info.get("sha256"):continue
        key=hashlib.sha256(d["summary"].encode()).hexdigest()
        if key in seen:continue
        seen.add(key);result.append({"title":d["title"],"summary":d["summary"],"file":str(folder/"finding.json"),"complete":True})
        if len(result)>=30:break
    return result

def roadmap(sections,samples,observations,constraints):
    names=" ".join(sections).lower()
    return "\n".join(["Development roadmap / validation gaps:",
       "- Architecture: "+("static dependency inventory available" if "dependency" in names else "scan installed dependencies"),
       "- Functional investigation: "+("feature-specific observations present; verify behavior" if "feature" in names else "identify feature-specific interfaces and observable workflows"),
       "- Input/output: "+("controlled comparison available" if "experiment" in names else "compare original user-created input and output files"),
       "- Examples: "+("user-created samples attached" if samples else "no samples attached"),
       "- Behavior: "+("user notes supplied; validate against examples" if observations.strip() else "no user-observed behavior recorded"),
       "- Hardware / compatibility: "+("constraints supplied; confirm against documentation" if constraints.strip() else "platform/API/file-format requirements missing"),
       "- Implementation: design original modules; use verified interfaces and acceptance tests. Static symbols alone do not establish algorithms or reachability."])
