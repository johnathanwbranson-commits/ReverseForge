"""Bounded runtime windows linked only to exact delivered-script identities.

No source text, URLs, function names or raw coverage offsets exported by this module.
Source text is temporarily inspected in memory solely to verify SHA-256 identity.
"""
import base64,bisect,collections,hashlib,json,re
from reverseforge_app.core import relationship_intelligence as RI
MAX_WINDOWS=180
MAX_RANGES=80000
MAX_PER_WINDOW=4000
MAX_SOURCE=8*1024*1024
MAX_SOURCE_TOTAL=96*1024*1024
class Runtime:
    def __init__(self,cdp,delivered):
        self.cdp=cdp;self.delivered=delivered;self.identities={};self.windows=[];self.total=0;self.source_bytes=0;self.attempts=0;self.capped=False;self.errors=0;self.active=False;self.latest=[]
    def start(self):
        try:
            self.cdp.send("Debugger.enable")
            self.cdp.send("Profiler.enable")
            self.cdp.send("Profiler.startPreciseCoverage",{"callCount":True,"detailed":False})
            self.active=True
            self.cdp.send("Profiler.takePreciseCoverage")
        except Exception:self.errors+=1
        return self.active
    def identity(self,script):
        sid=script.get("scriptId");url=script.get("url")
        if sid in self.identities:return self.identities[sid]
        if not url or url not in self.delivered:return None
        if self.attempts>=100 or self.source_bytes>=MAX_SOURCE_TOTAL:
            self.capped=True;return None
        self.attempts+=1;digest=None
        try:
            source=self.cdp.send("Debugger.getScriptSource",{"scriptId":sid}).get("scriptSource")
            if isinstance(source,str):
                raw=source.encode("utf-8")
                self.source_bytes+=len(raw)
                if len(raw)<=MAX_SOURCE and self.source_bytes<=MAX_SOURCE_TOTAL:
                    h=hashlib.sha256(raw).hexdigest()
                    if h in self.delivered[url]:digest=h
        except Exception:self.errors+=1
        self.identities[sid]=digest
        return digest
    def sample(self,group_ids=(),idle=False):
        if not self.active:return
        try:result=self.cdp.send("Profiler.takePreciseCoverage").get("result",[])
        except Exception:self.errors+=1;return
        if len(self.windows)>=MAX_WINDOWS or self.total>=MAX_RANGES:self.capped=True;return
        rows=[];count=0;aggregate=[]
        for s in result:
            executed=[]
            for f in s.get("functions",[]):
                ranges=f.get("ranges",[])
                if ranges and ranges[0].get("count",0)>0:
                    r=ranges[0];executed.append((r["startOffset"],r["endOffset"],min(1000000,r["count"])))
            if not executed:continue
            digest=self.identity(s)
            if not digest:continue
            aggregate.append({"script_sha256":digest,"functions_reported":len(s.get("functions",[])),"executed_functions":len(executed),"executed_ranges":len(executed),"note":"latest nonempty verified-script window"})
            room=min(MAX_PER_WINDOW-count,MAX_RANGES-self.total-count)
            if len(executed)>room:self.capped=True
            if room<=0:break
            rows.append((digest,executed[:room]));count+=min(room,len(executed))
        if aggregate:self.latest=aggregate
        if rows:self.windows.append((tuple(group_ids),idle,rows));self.total+=count
    def stop(self):
        if self.active:
            try:self.cdp.send("Profiler.stopPreciseCoverage")
            except Exception:self.errors+=1
        self.active=False
    def resolve(self,scripts,behavior):
        indices={}
        for s in scripts:
            index={}
            for f in s.get("ast",{}).get("anonymous_functions",[]):
                if type(f.get("start"))==int and type(f.get("end"))==int:
                    key=(f["start"],f["end"])
                    index[key]=f["id"] if key not in index else None
            indices[s["sha256"]]=index
        idle=set();matched=0;unmatched=0;windows=[];all_ids=set()
        for groups,is_idle,rows in self.windows:
            refs=collections.Counter()
            for digest,ranges in rows:
                for start,end,count in ranges:
                    fid=indices.get(digest,{}).get((start,end))
                    if fid is None:unmatched+=1;continue
                    matched+=1;refs[(digest,fid)]+=count
            if is_idle:idle.update(refs)
            if groups and refs:windows.append((groups,refs))
            all_ids.update(refs)
        by_group=collections.defaultdict(collections.Counter)
        for groups,refs in windows:
            # A polling window may contain multiple events; no single-handler attribution.
            for g in groups:by_group[g].update(refs)
        semantic={};incoming=collections.Counter();outgoing=collections.Counter()
        for s in scripts:
            h=s["sha256"];a=s.get("ast",{})
            for f in a.get("anonymous_functions",[]):semantic[(h,f["id"])]=f.get("semantic_label","unclassified")
            for e in a.get("name_match_edges",[]):
                incoming[(h,e["to"])]+=1;outgoing[(h,e["from"])]+=1
        hubs={k for k,v in incoming.items() if v>=24 and v>=3*max(1,outgoing[k])}
        summaries=[]
        for gid,refs in sorted(by_group.items()):
            if not 1<=gid<=len(behavior):continue
            ranked=RI.rank_action(refs,list(by_group.values()),idle,semantic,hubs,RI.preferred_roles(behavior[gid-1]))
            links=[{"script_sha256":digest,"function_id":fid,"calls_in_sample":count,"also_seen_idle":(digest,fid) in idle,"rank_score":score,"action_group_frequency":freq} for (digest,fid),count,score,freq in ranked[:100]]
            behavior[gid-1]["runtime_function_candidates"]=links
            summaries.append({"behavior_group":gid,"matched_functions":len(refs),"not_seen_in_idle":sum(k not in idle for k in refs),"functions":links,"shortlist":links[:20]})
        return {"status":"observed" if all_ids else "unmatched or unavailable","matched_range_observations":matched,"unmatched_range_observations":unmatched,"unique_executed_functions":len(all_ids),"idle_observed_functions":len(idle),"groups":summaries,"ranking_limits":"Heuristic score contrasts full observed action windows, idle samples, semantic clues and hub degree; not a probability. Top 20 shortlist, up to 100 retained candidates per group.","sample_windows":len(self.windows),"source_identity_checks":self.attempts,"capped":self.capped,"errors":self.errors,"limits":"Exact SHA-256 delivered-source match and exact UTF-16 function extent only. Polling windows may include unrelated work; absence in sampled idle windows does not prove action specificity. No direct event-handler identity inferred."}

B64="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
VALUES={c:i for i,c in enumerate(B64)}
def vlq(segment):
    out=[];v=shift=0
    for c in segment:
        n=VALUES[c];v|=(n&31)<<shift;shift+=5
        if shift>35:raise ValueError("VLQ limit")
        if not n&32:out.append(-(v>>1) if v&1 else v>>1);v=shift=0
    if shift:raise ValueError("Unfinished mapping")
    return out
def source_category(path):
    path=path.replace("\\","/").lower()
    if "/node_modules/" in path or path.startswith("node_modules/"):return "dependency-source candidate"
    if "/src/" in path or path.startswith("src/"):return "application-source candidate"
    return "unresolved"
def classify_sources(raw,functions):
    """Inline map only. Classify mapped extent by source path category, not package identity."""
    summary=collections.Counter()
    for f in functions:f["provenance"]="unresolved"
    m=re.search(rb"sourceMappingURL\s*=\s*data:application/json[^,\r\n]{0,100};base64,([A-Za-z0-9+/=]{1,2800000})",raw)
    status="no inline map"
    if m:
        try:
            data=base64.b64decode(m.group(1),validate=True)
            if len(data)>2*1024*1024:raise ValueError("size")
            d=json.loads(data);sources=d["sources"];mapping=d["mappings"]
            if d["version"]!=3 or not isinstance(sources,list) or not isinstance(mapping,str) or len(sources)>100000:raise ValueError("map")
            # Source map generated columns and AST positions are UTF-16.
            points=[];src=original_line=original_col=name=0
            for line,segs in enumerate(mapping.split(";")):
                col=0
                for seg in segs.split(","):
                    if not seg:continue
                    v=vlq(seg)
                    if len(v) not in (1,4,5):raise ValueError("segment")
                    col+=v[0]
                    if col<0 or len(points)>=300000:raise ValueError("mapping budget")
                    mapped=None
                    if len(v)>1:
                        src+=v[1];original_line+=v[2];original_col+=v[3]
                        if len(v)==5:name+=v[4]
                        if not 0<=src<len(sources) or original_line<0 or original_col<0:raise ValueError("mapping")
                        mapped=src
                    pos=(line,col)
                    if points and pos<points[-1][0]:raise ValueError("mapping order")
                    points.append((pos,mapped))
            positions=[x[0] for x in points]
            # Mark source transitions incl. explicit unmapped segments; no nearest-source guess across lines.
            transitions=[0]
            for i in range(1,len(points)):transitions.append(transitions[-1]+(points[i][1]!=points[i-1][1]))
            for f in functions:
                start=f.get("loc_start");end=f.get("loc_end")
                if not isinstance(start,list) or not isinstance(end,list) or len(start)!=2 or len(end)!=2:continue
                a=bisect.bisect_right(positions,tuple(start))-1;b=bisect.bisect_left(positions,tuple(end))-1
                if a<0 or b<a or points[a][0][0]!=start[0] or points[b][0][0]!=end[0] or points[a][1] is None or transitions[a]!=transitions[b]:continue
                path=sources[points[a][1]]
                if isinstance(path,str):f["provenance"]=source_category(path)
            status="inline map path evidence"
        except (ValueError,TypeError,KeyError,IndexError,OverflowError):
            status="inline map invalid or bounded"
    for f in functions:summary[f["provenance"]]+=1
    return {"status":status,"counts":dict(summary),"limits":"Inline source map is supplied by the site, not independently authenticated. src/ is only a source-path clue; dependency and application labels are candidates. Unmapped, mixed and unsupported cases remain unresolved. No source paths or contents exported."}
