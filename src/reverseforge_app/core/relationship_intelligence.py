"""Bounded, explainable relationship inference. Scores are heuristics, not probabilities."""
import collections,math
UNKNOWN={"unclassified","Native procedure","Thunk","External interface","Script scope"}
LIMITS="Direct category clues are separate from relationship candidates. Two distinct direct anchors must agree; hubs and external interfaces are excluded from propagation. Web edges are name matches; native edges are static references. No ownership, reachability or causality established."
def analyze(g):
    direct={k:n["group"] for k,n in g.nodes.items() if n["group"] not in UNKNOWN}
    eligible={k for k,n in g.nodes.items() if n["group"] not in ("External interface","Thunk","Script scope")}
    hubs={k for k in eligible if len(g.incoming.get(k,()))>=24 and len(g.incoming.get(k,()))>=3*max(1,len(g.outgoing.get(k,())))}
    # Each seed can visit at most 120 nodes across two hops. Limit fanout to 32.
    votes=collections.defaultdict(lambda:collections.defaultdict(dict));bounded=False
    for seed,role in sorted(direct.items()):
        if seed in hubs or seed not in eligible:continue
        seen={seed};front=[seed]
        for depth in (1,2):
            nxt=[]
            for node in front:
                adj=(g.incoming.get(node,set())|g.outgoing.get(node,set()))&eligible
                if len(adj)>32:bounded=True
                for k in sorted(adj)[:32]:
                    if k in seen or k in hubs:continue
                    seen.add(k)
                    if len(seen)>120:bounded=True;break
                    if k in direct and direct[k]!=role:continue
                    if k not in direct:votes[k][role][seed]=depth
                    nxt.append(k)
                if len(seen)>120:break
            front=nxt
            if len(seen)>120:break
    rows={};clusters=collections.defaultdict(list)
    for k in sorted(eligible):
        if k in direct:
            row={"id":k,"category":direct[k],"basis":"direct clue","anchors":[],"hub":k in hubs}
        else:
            ranks=[]
            for role,anchors in votes.get(k,{}).items():
                weight=sum(2 if depth==1 else 1 for depth in anchors.values())
                ranks.append((weight,len(anchors),role,anchors))
            ranks.sort(key=lambda r:(-r[0],-r[1],r[2]))
            if ranks and ranks[0][1]>=2 and ranks[0][0]>=3 and (len(ranks)==1 or ranks[0][0]>=ranks[1][0]+2):
                weight,num,role,anchors=ranks[0]
                row={"id":k,"category":role,"basis":"relationship candidate","anchor_count":num,"anchors":[{"id":a,"distance":v} for a,v in sorted(anchors.items(),key=lambda x:(x[1],x[0]))[:8]],"hub":False}
            else:row={"id":k,"category":"unresolved","basis":"unresolved","anchors":[],"hub":k in hubs}
        rows[k]=row
        if row["basis"]!="unresolved":clusters[row["category"]].append(k)
    def rank(k):
        r=rows[k]
        score=(6 if r["basis"]=="direct clue" else 2+min(3,r.get("anchor_count",0)/2))
        score+=min(1,math.log1p(len(g.outgoing.get(k,())))/4)
        if r["hub"]:score-=4
        return score
    ranked_clusters=[{"category":role,"members":len(ids),"examples":ids[:20],"ranked_candidates":[{"id":k,"score":round(rank(k),3),"basis":rows[k]["basis"]} for k in sorted(ids,key=lambda k:(-rank(k),k))[:20]]} for role,ids in sorted(clusters.items())]
    return {"schema":1,"kind":g.kind,"direct":sum(r["basis"]=="direct clue" for r in rows.values()),"inferred":sum(r["basis"]=="relationship candidate" for r in rows.values()),"unresolved":sum(r["basis"]=="unresolved" for r in rows.values()),"hub_candidates":len(hubs),"bounded":bounded or g.capped or g.partial,"functions":rows,"clusters":ranked_clusters,"limits":LIMITS}
def trace(g,key,depth=3,limit=80):
    """Breadth-first paths; never traverses more than 80 nodes per direction."""
    if key not in g.nodes:return []
    result=[]
    for direction,adj in (("caller",g.incoming),("callee",g.outgoing)):
        queue=collections.deque([(key,[key])]);seen={key}
        while queue and len(seen)<=limit:
            node,path=queue.popleft()
            if len(path)>depth:continue
            for nxt in sorted(adj.get(node,())):
                if nxt in seen:continue
                if len(seen)>=limit:break
                seen.add(nxt);p=path+[nxt];result.append({"direction":direction,"distance":len(p)-1,"id":nxt,"path":p});queue.append((nxt,p))
    return result
def rank_action(refs,all_groups,idle,semantic,hub,preferred=()):
    """Rank observed IDs only; calls are a weak signal; contrast other action windows."""
    freq=collections.Counter(k for group in all_groups for k in group)
    count=max(1,len(all_groups));out=[]
    for k,calls in refs.items():
        role=semantic.get(k,"unclassified")
        score= (3 if k not in idle else 0)+4*(1-freq[k]/count)
        score+=3 if role in preferred else 1 if role not in UNKNOWN else 0
        score+=min(1,math.log1p(calls)/6)
        if k in hub:score-=3
        out.append((k,calls,round(score,3),freq[k]))
    return sorted(out,key=lambda x:(-x[2],x[0]))
def preferred_roles(group):
    text=str(group.get("outcome","")).lower()+" "+str(group.get("active_tool_candidate","")).lower()
    if any(x in text for x in ("render","tool","canvas","drag","undo","wheel")):return ("graphics rendering candidate","state update candidate")
    if any(x in text for x in ("list","editor","checked","filter","dom")):return ("state update candidate","render / DOM candidate")
    return ()
