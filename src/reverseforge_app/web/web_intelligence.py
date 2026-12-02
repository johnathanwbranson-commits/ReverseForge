"""Semantic browser evidence; no input values, raw text or source exported."""
import re,json,collections,base64,subprocess
from pathlib import Path
from urllib.parse import urlsplit
from reverseforge_app.core import engine as E
from reverseforge_app.web import web_graphics as G
LABELS=[
 ("add item",r"\b(add|new|create)\b|what needs to be done"),
 ("complete item",r"\b(complete|completed|toggle|mark all)\b"),
 ("clear completed items",r"\bclear completed\b"),("delete item",r"\b(delete|remove|destroy)\b"),
 ("edit item",r"\b(edit|rename|modify)\b"),
 ("filter items",r"\b(filter|active|completed|all)\b"),
 ("search",r"\b(search|find)\b"),("save",r"\bsave\b"),("cancel",r"\bcancel\b"),
 ("navigation",r"\b(home|dashboard|back|next|previous|menu)\b"),
 ("settings",r"\b(settings|preferences)\b"),("login",r"\b(sign in|log in|login)\b"),
 ("count",r"\b(items? left|remaining|total|count)\b"),("export",r"\b(export|download)\b"),
 ("upload",r"\b(upload|import)\b"),("sort",r"\bsort\b"),("refresh",r"\brefresh\b"),
 ("submit",r"\bsubmit\b"),("close",r"\bclose\b"),("select",r"\bselect\b"),
 ("list",r"\b(tasks?|todos?|products?|items?|orders?)\b")
]
def intents(s):
    out=[name for name,p in LABELS if re.search(p,str(s)[:250],re.I)]
    if "clear completed items" in out:
        out=[x for x in out if x not in ("complete item","filter items","delete item")]
    return out
def route(url,base,approved,origin_fn,fallback):
    try:
        u=urlsplit(url);o=origin_fn(url)
        if o not in approved:return "[external origin]"
        path=u.path or "/"
        if path in approved[o]:result=path
        else:result=fallback(url,o)
        return result if o==base else "approved-origin-"+str(list(approved).index(o))+result
    except (ValueError,TypeError):return "[unavailable]"
def validate_scope(url,extra_origins,public_paths,origin_fn):
    base=origin_fn(url)
    result={base:set()}
    for entry in extra_origins:
        u=urlsplit(entry)
        if u.path not in ("","/") or u.query or u.fragment:raise ValueError("Additional origins must be scheme + host + optional port only.")
        result[origin_fn(entry)]=set()
    for path in public_paths:
        if not path.startswith("/") or path.startswith("//") or len(path)>200 or re.search(r"[?#\\\s%]|(?:^|/)\.\.?(?:/|$)",path):raise ValueError("Approved paths must be exact public paths without queries, fragments or encoded segments.")
        if not re.fullmatch(r"/[A-Za-z0-9_./~-]*",path):raise ValueError("Unsupported characters in approved path.")
        result[base].add(path)
    return result

# Fixed semantic vocabulary; browser-side text only processed transiently.
DETAIL=r"""() => {
const tags=new Set('header nav main aside footer section article form table thead tbody tr th td ul ol li dialog details summary button input select textarea a h1 h2 h3 h4 h5 h6 label canvas img'.split(' '));
const roleSet=new Set('button dialog navigation main table tab tablist tabpanel menu menuitem listbox combobox checkbox switch alert grid region form search textbox link heading status'.split(' '));
const all=Array.from(document.querySelectorAll('body *')).slice(0,6000),rows=[],ids=new Map();
function tag(e){let t=e.tagName.toLowerCase();return tags.has(t)?t:'container'}
function signals(e){return [e.getAttribute('aria-label'),e.getAttribute('title'),e.getAttribute('placeholder'),e.labels&&Array.from(e.labels).map(x=>x.textContent).join(' '),['button','a','label','h1','h2','h3','h4','h5','h6','summary'].includes(tag(e))?e.innerText:null,e.getAttribute('class')].filter(Boolean).join(' ').slice(0,250)}
for(const e of all){const t=tag(e),r=e.getAttribute('role');
 if(!(tags.has(t)||roleSet.has(r)))continue;if(rows.length>=200)break;
 let par=e.parentElement;while(par&&!ids.has(par))par=par.parentElement;
 const s=getComputedStyle(e),b=e.getBoundingClientRect(),id=rows.length+1;ids.set(e,id);
 rows.push({id,parent:par?ids.get(par):null,tag:t,role:roleSet.has(r)?r:null,signal:signals(e),visible:!!(b.width&&b.height&&s.visibility!=='hidden'&&s.display!=='none'),bounds:[b.x,b.y,b.width,b.height].map(v=>Math.round(v)),display:s.display,font:s.fontFamily,weight:s.fontWeight,line_height:s.lineHeight,margin:[s.marginTop,s.marginRight,s.marginBottom,s.marginLeft],padding:[s.paddingTop,s.paddingRight,s.paddingBottom,s.paddingLeft],gap:s.gap,border:s.borderTopWidth,radius:s.borderRadius,shadow:s.boxShadow!=='none',checked:e instanceof HTMLInputElement&&['checkbox','radio'].includes(e.type)?e.checked:null,disabled:!!e.disabled,href:t==='a'?e.href:null,expanded:e.getAttribute('aria-expanded')==='true',selected:e.getAttribute('aria-selected')==='true'});
}
const media=new Set();let inaccessible=0,visited=0;
function rules(rs){for(const r of rs){if(++visited>4000)return;if(r.type===4){for(const m of r.conditionText.matchAll(/(?:min|max)-(?:device-)?width\s*:\s*([0-9.]+)(px|em|rem)/g))media.add(m[0]);}if(r.cssRules)rules(r.cssRules)}}
for(const ss of document.styleSheets){try{rules(ss.cssRules)}catch(e){inaccessible++}}
const storage={};for(const k of ['localStorage','sessionStorage']){try{storage[k]={available:true,entries:window[k].length}}catch(e){storage[k]={available:false}}}
return {tree:rows,breakpoints:Array.from(media).slice(0,40),inaccessible_stylesheets:inaccessible,storage,layout_limit:all.length>=6000||rows.length>=200};
}"""
def details(page,route_fn):
    raw=page.evaluate(DETAIL)
    for row in raw["tree"]:
        signal=row.pop("signal","");row["intent"]=intents(signal);row["graphic_intent"]=G.intents(signal)
        href=row.pop("href",None)
        if href:row["destination"]=route_fn(href)
        # Do not retain custom font names (may be user data). Recognize aliases and fallbacks.
        row["font"]=font_families(row["font"])
        for k in ("margin","padding"):
            row[k]=[x if re.fullmatch(r"-?[0-9.]+px|auto",x) else "other" for x in row[k]]
        for k in ("weight","line_height","gap","border","radius"):
            if not re.fullmatch(r"[0-9. px]+|normal|auto|bold",str(row[k])):row[k]="other"
        if row["display"] not in {"block","inline","inline-block","flex","grid","inline-flex","inline-grid","none","table","table-row","table-cell","list-item","contents"}:row["display"]="other"
    try:
        raw["storage"]["IndexedDB"]={"database_count":page.evaluate("async()=>typeof indexedDB.databases==='function'?(await indexedDB.databases()).length:null")}
    except Exception:raw["storage"]["IndexedDB"]={"database_count":None}
    return raw
FONTS={"arial","helvetica","helvetica neue","segoe ui","roboto","inter","system-ui","sans-serif","serif","monospace","verdana","tahoma","georgia","times new roman","consolas","courier new","-apple-system","blinkmacsystemfont","open sans","lato","montserrat"}
def font_families(s):
    return [x.strip().strip("'\"").lower() for x in s.split(",") if x.strip().strip("'\"").lower() in FONTS][:8]
def diff(a,b):
    x=a.get("counts",{});y=b.get("counts",{})
    ra=a.get("detail",{}).get("tree",[]);rb=b.get("detail",{}).get("tree",[])
    changes=[]
    if a.get("route")==b.get("route"):
        for first,second in zip(ra,rb):
            if first["tag"]!=second["tag"] or first["parent"]!=second["parent"]:continue
            fields=[k for k in ("bounds","visible","display","padding","margin","font","checked","expanded","selected") if first.get(k)!=second.get(k)]
            if fields and len(changes)<25:changes.append({"tag":first["tag"],"id":first["id"],"intent":first.get("intent",[]),"changes":{k:[first.get(k),second.get(k)] for k in fields}})
    return {"matched_position_changes":changes,"matching_note":"position-based candidates, not persistent component identity","element_count_changes":{k:y.get(k,0)-x.get(k,0) for k in sorted(set(x)|set(y)) if y.get(k,0)!=x.get(k,0)},
      "layout_changed":a.get("layouts")!=b.get("layouts"),
      "storage_changed":a.get("detail",{}).get("storage")!=b.get("detail",{}).get("storage"),
      "controls_checked_before":sum(r.get("checked") is True for r in a.get("detail",{}).get("tree",[])),
      "controls_checked_after":sum(r.get("checked") is True for r in b.get("detail",{}).get("tree",[]))}
def source_map(raw):
    try:
        if len(raw)>2*1024*1024:return {"status":"size limit"}
        d=json.loads(raw)
        if not isinstance(d,dict) or d.get("version")!=3:return {"status":"unsupported map"}
        sources=d.get("sources",[]);names=d.get("names",[]);mappings=d.get("mappings","")
        if not isinstance(sources,list) or not isinstance(names,list) or not isinstance(mappings,str):return {"status":"invalid map"}
        extensions=collections.Counter(Path(x.split("?")[0]).suffix.lower() if Path(x.split("?")[0]).suffix.lower() in (".js",".jsx",".ts",".tsx",".vue",".svelte",".css",".scss",".mjs") else "other" for x in sources if isinstance(x,str))
        provenance=collections.Counter()
        for source in sources[:100000]:
            if not isinstance(source,str):continue
            path=source.replace("\\","/").lower()
            if "/node_modules/" in path or path.startswith("node_modules/"):provenance["dependency path candidate"]+=1
            elif "/src/" in path or path.startswith("src/"):provenance["source directory candidate"]+=1
            else:provenance["unclassified path"]+=1
        return {"source_path_categories":dict(provenance),"status":"observed","sources":len(sources),"names":len(names),"mapping_lines":mappings.count(";")+1,"source_types":dict(extensions),"embedded_source_count":sum(isinstance(x,str) for x in d.get("sourcesContent",[]) or [])}
    except Exception:return {"status":"invalid map"}
def inline_map(raw):
    m=re.search(rb"sourceMappingURL\s*=\s*data:application/json[^,\r\n]{0,100};base64,([A-Za-z0-9+/=]{1,2800000})",raw)
    if not m:return None
    try:return source_map(base64.b64decode(m.group(1),validate=True))
    except Exception:return {"status":"invalid inline map"}
def ast_summary(raw,depth='balanced'):
    parser=E.REA_SCRIPT.parent.parent/"node_modules/@babel/parser"
    helper=E.RESOURCES/"web_ast.cjs"
    if not parser.exists() or not helper.exists():return {"status":"parser unavailable"}
    try:
        r=subprocess.run([str(E.NODE),str(helper),str(parser),depth],input=raw,capture_output=True,timeout=30 if depth=="extended" else 20 if depth=="deep" else 12,creationflags=E.CREATE_NO_WINDOW,env=E.environment())
        if r.returncode or len(r.stdout)>16000000:return {"status":"parser incomplete"}
        return json.loads(r.stdout)
    except Exception:return {"status":"parser incomplete"}
TESTS={"add item":"Create an original sample item and verify the visible list grows once.",
 "complete item":"Toggle a sample item and verify its checked state and remaining count.",
 "delete item":"Delete a sample item and verify only the selected item is removed.",
 "edit item":"Edit a sample item and verify save/cancel behavior.",
 "filter items":"Compare visible results across filters without modifying underlying records.",
 "count":"Compare displayed totals before and after an authorized state change.",
 "search":"Use a synthetic search term and verify matching and empty results.",
 "save":"Save a synthetic record and verify persistence after reload.",
 "list":"Verify empty and populated list states, selection, and ordering.",
 "navigation":"Verify links, back/forward behavior and accessible focus.",
 "settings":"Change a non-sensitive preference and confirm its persistence.",
 "login":"Use documented authentication for the independent app; validate authorized test accounts only."}
def features(data):
    result={}
    for s in data["snapshots"]:
        for row in s.get("detail",{}).get("tree",[]):
            for intent in row.get("intent",[]):
                if intent in ("navigation","list","count") or row["tag"] in ("button","input","a","select","textarea","label"):
                    key=(intent,s["route"]);result.setdefault(key,set()).add(row["tag"])
    return [{"candidate":k[0],"route":k[1],"evidence":"semantic label/class clue on "+", ".join(sorted(v)),"validation":TESTS.get(k[0],"Demonstrate the workflow with synthetic data and compare resulting state.")+" Candidate requirement, not confirmed."} for k,v in sorted(result.items())][:70]

def attribution(script,source_map=None):
    ast=script.get("ast",{})
    relevant=[{"id":f["id"],"semantic_label":f.get("semantic_label"),"api_indicators":f.get("api_indicators",[])} for f in ast.get("anonymous_functions",[]) if f.get("semantic_label") not in (None,"unclassified")]
    relevant.sort(key=lambda f:(f["semantic_label"] not in ("graphics rendering candidate","storage operation candidate","network request candidate","state update candidate"),f["id"]))
    return {"bundle_class":"framework-containing candidate" if script.get("framework_markers") else "unclassified bundle",
        "framework_markers":script.get("framework_markers",[]),"source_path_categories":(source_map or {}).get("source_path_categories",{}),
        "prioritized_functions":relevant[:200],"unclassified_functions":ast.get("semantic_groups",{}).get("unclassified",0),
        "limits":"Function prioritization and source-map path clues are not reliable per-function library attribution."}
