"""Bounded browser behavior observations; no typed characters or values retained."""
import re, collections
from reverseforge_app.web import web_intelligence as I
from reverseforge_app.web import web_graphics as G
from reverseforge_app.web import web_adaptive as A
# Events installed before application scripts and on every new document.
INIT=r"""(() => {
 if(window.__rfBehavior)return;
 const tags=new Set('button input textarea select a label form li ul ol main section div span table tr td dialog summary canvas'.split(' '));
 const keySet=new Set(['Enter','Escape','Tab','Delete','Backspace']);
 const q=[];let seq=0;
 const counts={added:0,removed:0,text_changes:0,attribute_changes:0};
 function emit(kind,e,key){
   let t=e.target;if(!t||!t.tagName)return;t=t.closest?.('button,a,[role=button],[role=menuitem],label')||t;
   let tag=t.tagName.toLowerCase();if(!tags.has(tag))tag='other';
   let sensitive=t.matches('input[type=password],input[type=email],input[type=tel],input[autocomplete*="password"],input[autocomplete*="one-time-code"]');
   if(sensitive)return;
   if(q.length>=300)return;
   const signal=[t.getAttribute('aria-label'),t.getAttribute('placeholder'),t.getAttribute('title'),t.getAttribute('class'),['button','a','label'].includes(tag)?t.innerText:null].filter(Boolean).join(' ').slice(0,250);
   q.push({kind,tag,key:key||null,seq:++seq,trusted:!!e.isTrusted,signal});
 }
 for(const k of ['click','dblclick','change','submit'])document.addEventListener(k,e=>emit(k,e),true);
 document.addEventListener('keydown',e=>{
   if(e.repeat)return;const edit=e.target?.closest?.('input,textarea,[contenteditable=true]');
   if(!edit&&(e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='z')emit('functional-key',e,e.shiftKey?'Redo':'Undo');
   else if(!edit&&(e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='y')emit('functional-key',e,'Redo');
   else if(keySet.has(e.key)&&(!edit||['Enter','Escape','Tab'].includes(e.key)))emit('functional-key',e,e.key);
 },true);
 const gestures=new Map();
 document.addEventListener('pointerdown',e=>{if(gestures.size<16)gestures.set(e.pointerId,{x:e.clientX,y:e.clientY,t:performance.now(),target:e.target,dist:0})},true);
 document.addEventListener('pointermove',e=>{const p=gestures.get(e.pointerId);if(p)p.dist=Math.max(p.dist,Math.hypot(e.clientX-p.x,e.clientY-p.y))},true);
 document.addEventListener('pointerup',e=>{const p=gestures.get(e.pointerId);gestures.delete(e.pointerId);if(!p||p.dist<8)return;emit('drag', {target:p.target,isTrusted:e.isTrusted},null)},true);
 document.addEventListener('pointercancel',e=>gestures.delete(e.pointerId),true);
 let wheelAt=0;document.addEventListener('wheel',e=>{if(performance.now()-wheelAt>300){wheelAt=performance.now();emit('wheel',e,null)}},{capture:true,passive:true});
 document.addEventListener('drop',e=>emit('drop',e,null),true);
 // No input/keypress listeners or storage values; only mutation record counts.
 const obs=new MutationObserver(records=>{
   for(const m of records){
    if(m.type==='childList'){counts.added+=m.addedNodes.length;counts.removed+=m.removedNodes.length}
    else if(m.type==='characterData')counts.text_changes++;
    else if(m.type==='attributes')counts.attribute_changes++;
   }
 });
 obs.observe(document,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['class','hidden','checked','aria-checked','aria-selected','aria-expanded','style','disabled']});
 Object.defineProperty(window,'__rfBehavior',{value:{drain(){const a=q.splice(0);const m={...counts};for(const k of Object.keys(counts))counts[k]=0;return {events:a,mutations:m}}},configurable:false});
})()"""
READ="() => window.__rfBehavior ? window.__rfBehavior.drain() : {events:[],mutations:{}}"
STATE=r"""() => {
const visible=e=>{const b=e.getBoundingClientRect(),s=getComputedStyle(e);return b.width>0&&b.height>0&&s.visibility!=='hidden'&&s.display!=='none'};
const all=Array.from(document.querySelectorAll('li,input[type=checkbox],input[type=radio],input[type=text],textarea,[contenteditable=true],[role=dialog],dialog,button,[aria-selected=true]')).slice(0,3000);
const count={list_items:0,visible_list_items:0,checked:0,checkboxes:0,visible_text_editors:0,visible_dialogs:0,visible_buttons:0,selected:0};
for(const e of all){const t=e.tagName.toLowerCase(),v=visible(e);
if(t==='li'){count.list_items++;if(v)count.visible_list_items++}
if(e.matches('input[type=checkbox],input[type=radio]')){count.checkboxes++;if(e.checked)count.checked++}
if(v&&e.matches('input[type=text],textarea,[contenteditable=true]'))count.visible_text_editors++;
if(v&&e.matches('[role=dialog],dialog'))count.visible_dialogs++;
if(v&&t==='button')count.visible_buttons++;
if(e.getAttribute('aria-selected')==='true')count.selected++;
}
for(const k of ['localStorage','sessionStorage']){try{count[k+'_entries']=window[k].length}catch(e){count[k+'_entries']=-1}}
return count
}"""
def clean_events(raw,route,elapsed):
    result=[]
    for x in raw[:300]:
        if not isinstance(x,dict) or x.get("kind") not in ("click","dblclick","change","submit","functional-key","drag","wheel","drop"):continue
        tag=x.get("tag","other")
        if tag not in "button input textarea select a label form li ul ol main section div span table tr td dialog summary canvas other".split():tag="other"
        row={"kind":x["kind"],"tag":tag,"intent":I.intents(x.get("signal","")),"graphic_intent":G.intents(x.get("signal","")),"trusted_user_event":x.get("trusted") is True,"route":route,"elapsed_s":round(elapsed,1)}
        if x.get("key") in ("Enter","Escape","Tab","Delete","Backspace","Undo","Redo"):row["key"]=x["key"]
        result.append(row)
    return result
def changes(before,after):
    return {k:after[k]-before.get(k,0) for k in after if isinstance(after[k],int) and after[k]!=before.get(k,0)}
def classify(events,delta,mutations,storage,route_changed):
    kinds={x["kind"] for x in events};intents={i for x in events for i in x["intent"]}
    if "filter items" in intents and (delta.get("list_items",0) or delta.get("visible_list_items",0)) and "delete item" not in intents and "clear completed items" not in intents:return "filter-associated list change"
    if delta.get("list_items",0)>0:return "list grew"
    if delta.get("list_items",0)<0:return "list shrank"
    if delta.get("checked",0):return "checked state changed"
    if delta.get("visible_text_editors",0):return "editor visibility changed"
    if route_changed:return "navigation changed"
    if delta.get("visible_list_items",0):return "list visibility changed"
    if storage:return "storage operation observed"
    if delta:return "structural state changed"
    if mutations.get("text_changes",0) or mutations.get("added",0) or mutations.get("removed",0):return "DOM content changed"
    return "no meaningful change observed"
def meaningful(row):
    return row.get("outcome") not in (None,"no meaningful change observed")
def storage_attach(ctx,page,counts,shapes=None):
    try:
        cdp=ctx.new_cdp_session(page)
        for name in ("domStorageItemAdded","domStorageItemUpdated","domStorageItemRemoved","domStorageItemsCleared"):
            def event(_payload,n=name):
                # Payload may contain keys/values, but only operation type counted.
                counts[n]+=1
                if shapes is not None and n in ("domStorageItemAdded","domStorageItemUpdated") and len(shapes)<100:
                    shape=A.storage_shape(_payload.get("newValue"))
                    if shape:
                        shape["storage_area"]="local" if _payload.get("storageId",{}).get("isLocalStorage") else "session"
                        shape["operation"]="add" if n=="domStorageItemAdded" else "update"
                        shapes.append(shape)
            cdp.on("DOMStorage."+name,event)
        cdp.send("DOMStorage.enable")
        return cdp
    except Exception:return None


def close_quiet(obj,method="close"):
    try:getattr(obj,method)()
    except Exception:pass

def runtime_start(cdp):
    try:
        cdp.send("Profiler.enable")
        cdp.send("Profiler.startPreciseCoverage",{"callCount":False,"detailed":False})
        return True
    except Exception:return False

def runtime_sample(cdp,route_fn):
    try:
        result=cdp.send("Profiler.takePreciseCoverage")
        rows=[]
        for script in result.get("result",[])[:100]:
            route=route_fn(script.get("url",""))
            if route in ("[unavailable]","[external origin]"):continue
            functions=script.get("functions",[])
            rows.append({"route":route,"functions_reported":len(functions),
                "executed_functions":sum(any(r.get("count",0)>0 for r in f.get("ranges",[])) for f in functions),
                "executed_ranges":sum(r.get("count",0)>0 for f in functions for r in f.get("ranges",[])),
                "note":"most recent nonempty sample window; not cumulative; names and source omitted"})
        return rows
    except Exception:return []
