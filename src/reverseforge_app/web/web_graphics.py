"""Optional rendering instrumentation. Aggregate operations only, no scene contents or coordinates exported."""
import collections,re,json,struct,tempfile,subprocess,os
from pathlib import Path
from reverseforge_app.core import engine as E
INIT=r"""(() => {
 if(window.__rfGraphics)return;
 const operations=Object.create(null),contexts=Object.create(null),resources=Object.create(null),ids=new WeakMap();let next=0;
 const inc=(o,k)=>{o[k]=Math.min(100000000,(o[k]||0)+1)};
 const wrap=(proto,k,fn)=>{try{if(!proto||typeof proto[k]!=='function')return;const original=proto[k];proto[k]=function(...args){const r=Reflect.apply(original,this,args);try{fn(this,args,r)}catch{}return r}}catch{}};
 const ctxNames=new Set(['2d','webgl','webgl2','experimental-webgl','webgpu','bitmaprenderer']);
 const known=(c,a,r)=>{if(r&&ctxNames.has(a[0])){if(!ids.has(c)){ids.set(c,++next);inc(contexts,a[0])}}};
 wrap(globalThis.HTMLCanvasElement?.prototype,'getContext',known);
 wrap(globalThis.OffscreenCanvas?.prototype,'getContext',known);
 for(const [p,prefix,methods] of [
 [globalThis.CanvasRenderingContext2D?.prototype,'2d.','fillRect strokeRect clearRect beginPath moveTo lineTo bezierCurveTo quadraticCurveTo arc ellipse rect roundRect fill stroke drawImage fillText strokeText putImageData translate rotate scale transform setTransform save restore clip'],
 [globalThis.OffscreenCanvasRenderingContext2D?.prototype,'offscreen2d.','fillRect strokeRect clearRect beginPath moveTo lineTo bezierCurveTo quadraticCurveTo arc ellipse rect fill stroke drawImage fillText strokeText putImageData translate rotate scale transform setTransform save restore clip'],
 [globalThis.WebGLRenderingContext?.prototype,'webgl.','drawArrays drawElements clear bufferData texImage2D compileShader linkProgram viewport'],
 [globalThis.WebGL2RenderingContext?.prototype,'webgl2.','drawArrays drawElements drawArraysInstanced drawElementsInstanced clear bufferData texImage2D compileShader linkProgram viewport'],
 [globalThis.GPUCanvasContext?.prototype,'webgpu.','configure getCurrentTexture'],
 [globalThis.GPUQueue?.prototype,'webgpu.','submit'],
 [globalThis.GPURenderPassEncoder?.prototype,'webgpu.','draw drawIndexed']
 ])for(const k of methods.split(' '))wrap(p,k,()=>inc(operations,prefix+k));
 wrap(globalThis.HTMLCanvasElement?.prototype,'transferControlToOffscreen',()=>inc(resources,'offscreen transfer'));
 for(const k of ['instantiate','instantiateStreaming','compile','compileStreaming'])wrap(globalThis.WebAssembly,k,()=>inc(resources,'wasm.'+k));
 // Constructor wrappers preserve prototype and static properties via Proxy.
 for(const k of ['Worker','SharedWorker'])try{if(typeof globalThis[k]==='function')globalThis[k]=new Proxy(globalThis[k],{construct(t,a,n){const r=Reflect.construct(t,a,n);inc(resources,k);return r}})}catch{}
 Object.defineProperty(window,'__rfGraphics',{value:{sample(){return {operations:{...operations},contexts:{...contexts},resources:{...resources}}}},configurable:false});
})()"""
SAMPLE=r"""() => {
const state=window.__rfGraphics?.sample()||{operations:{},contexts:{},resources:{}};
state.canvases=Array.from(document.querySelectorAll('canvas')).slice(0,16).map(c=>{const b=c.getBoundingClientRect();return {width:c.width,height:c.height,display_width:Math.round(b.width),display_height:Math.round(b.height),visible:b.width>0&&b.height>0}});
state.svg_count=document.querySelectorAll('svg').length;
state.webgpu_available=!!navigator.gpu;
return state
}"""
# Only fixed known categories, numeric counts, and dimensions retained.
OPS=set("fillRect strokeRect clearRect beginPath moveTo lineTo bezierCurveTo quadraticCurveTo arc ellipse rect roundRect fill stroke drawImage fillText strokeText putImageData translate rotate scale transform setTransform save restore clip drawArrays drawElements drawArraysInstanced drawElementsInstanced clear bufferData texImage2D compileShader linkProgram viewport configure getCurrentTexture submit draw drawIndexed".split())
CONTEXTS={"2d","webgl","webgl2","experimental-webgl","webgpu","bitmaprenderer"}
RESOURCES={"offscreen transfer","wasm.instantiate","wasm.instantiateStreaming","wasm.compile","wasm.compileStreaming","Worker","SharedWorker"}
def sample(page):
    try:
        d=page.evaluate(SAMPLE)
        def counts(x,allowed):return {k:v for k,v in x.items() if allowed(k) and type(v)==int and 0<=v<=100000000}
        return {"operations":counts(d["operations"],lambda k:k.partition(".")[0] in ("2d","offscreen2d","webgl","webgl2","webgpu") and k.partition(".")[2] in OPS),
            "contexts":counts(d["contexts"],lambda k:k in CONTEXTS),"resources":counts(d["resources"],lambda k:k in RESOURCES),
            "canvases":[{k:max(0,min(100000,int(c[k]))) for k in ("width","height","display_width","display_height")}|{"visible":c["visible"] is True} for c in d["canvases"][:16]],
            "svg_count":min(100000,max(0,int(d["svg_count"]))),"webgpu_available":d["webgpu_available"] is True}
    except Exception:return {}
def delta(a,b):
    return {k:v-a.get("operations",{}).get(k,0) for k,v in b.get("operations",{}).items() if v>a.get("operations",{}).get(k,0)}
# Screen-region raster sample in memory, no pixels or hashes exported.
def visual(page,previous):
    try:
        loc=page.locator("canvas").first
        if not loc.count() or not loc.is_visible():return previous,None
        box=loc.bounding_box(timeout=1000)
        if not box or box["width"]<10 or box["height"]<10:return previous,None
        # Composited screenshot supports WebGL and cross-origin-tainted canvas; pixels kept in memory only.
        from PIL import Image
        import io
        raw=loc.screenshot(timeout=1500,animations="allow")
        im=Image.open(io.BytesIO(raw)).convert("RGB").resize((48,48))
        pixels=list(im.getdata())
        if previous is None:return pixels,None
        changed=sum(max(abs(a-b) for a,b in zip(p,q))>=16 for p,q in zip(previous,pixels))
        return pixels,round(100*changed/len(pixels),2)
    except Exception:return previous,None
GRAPHIC_LABELS=[
 ("select tool",r"\b(selection|select tool|pointer)\b"),("rectangle tool",r"\brectangle\b"),("ellipse tool",r"\b(ellipse|circle|oval)\b"),
 ("line tool",r"\b(line|arrow|connector)\b"),("freehand tool",r"\b(freehand|draw|pencil|pen tool|brush)\b"),("text tool",r"\b(text tool|add text|text)\b"),
 ("eraser tool",r"\b(eraser|erase)\b"),("diamond tool",r"\bdiamond\b"),("hand tool",r"\b(hand tool|pan tool)\b"),
 ("undo",r"\bundo\b"),("redo",r"\bredo\b"),("zoom",r"\bzoom\b"),("style controls",r"\b(stroke|fill|color|colour|opacity|font|style|width)\b"),
 ("export",r"\b(export|save as|download)\b"),("import",r"\b(import|open file|insert image)\b"),("layers",r"\b(layer|layers|arrange|bring to front|send to back)\b"),
 ("delete selection",r"\b(delete|remove)\b"),("menu",r"\b(menu|settings|preferences)\b")]
def intents(signal):
    return [n for n,p in GRAPHIC_LABELS if re.search(p,str(signal)[:250],re.I)]
def classify_app(data):
    snaps=data.get("snapshots",[])
    gs=data.get("graphics",{})
    if gs.get("contexts") or any(s.get("counts",{}).get("canvas",0) for s in snaps):
        tools={i for s in snaps for r in s.get("detail",{}).get("tree",[]) for i in r.get("graphic_intent",[])}
        if len(tools&{"rectangle tool","ellipse tool","line tool","freehand tool","select tool","text tool","eraser tool","diamond tool"})>=2:
            return "graphical editor candidate"
        return "canvas-based application"
    if any(s.get("counts",{}).get("table",0) for s in snaps):return "data-oriented application candidate"
    return "DOM-based application"
def feature_rows(data):
    app=classify_app(data)
    if app not in ("graphical editor candidate","canvas-based application"):return None
    result={}
    for s in data["snapshots"]:
        for r in s.get("detail",{}).get("tree",[]):
            for i in r.get("graphic_intent",[]):
                if r["tag"] in ("button","input","label","a","select","container"):
                    result.setdefault((i,s["route"]),set()).add(r["tag"])
    rows=[{"candidate":i,"route":route,"evidence":"graphics control clue on "+", ".join(sorted(tags)),"validation":"Exercise "+i+" with synthetic content; verify rendered change and control state. Candidate requirement, not confirmed."} for (i,route),tags in sorted(result.items())]
    if data.get("graphics",{}).get("contexts"):
        rows.append({"candidate":"rendering surface","route":data["snapshots"][0]["route"] if data["snapshots"] else "/","evidence":"observed graphics context creation","validation":"Verify independent rendering, resizing and input handling."})
    return rows
def wasm_summary(raw,route,rea=False):
    import hashlib
    out={"route":route,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"valid_header":raw[:8]==b"\0asm\x01\0\0\0","sections":{}}
    if not out["valid_header"]:return out
    def leb(pos):
        value=0
        for i in range(5):
            b=raw[pos];pos+=1;value|=(b&127)<<(7*i)
            if not b&128:return value,pos
        raise ValueError("length")
    pos=8
    try:
        while pos<len(raw):
            sid=raw[pos];size,start=leb(pos+1);pos=start+size
            if pos>len(raw):raise ValueError("section")
            k=str(sid);out["sections"][k]=out["sections"].get(k,0)+1
            if sid in (1,2,3,5,6,7,10,11):
                n,_=leb(start);out.setdefault("vector_counts",{})[k]=n
        out["structural_status"]="observed"
    except Exception:out["structural_status"]="incomplete"
    if rea:
        # REA may produce raw names; only its completion status is retained.
        try:
            with tempfile.TemporaryDirectory(prefix="rf-wasm-") as td:
                p=Path(td)/"module.wasm";p.write_bytes(raw)
                env=E.environment()
                candidate=Path(os.environ.get("LOCALAPPDATA",""))/"REA"/"tools"/"wabt-1.0.42"/"bin"
                if all((candidate/(name+".exe")).is_file() for name in ("wasm-validate","wasm-objdump","wasm2wat")):env.setdefault("REA_WABT_BIN_DIRECTORY",str(candidate))
                r=subprocess.run([str(E.NODE),str(E.REA_SCRIPT),"inspect-wasm-artifact",str(p),"--json"],env=env,capture_output=True,timeout=30,creationflags=E.CREATE_NO_WINDOW)
                out["rea_status"]="completed" if r.returncode==0 and len(r.stdout)<16*1024*1024 else "incomplete"
                if r.returncode:
                    try:
                        err=json.loads(r.stderr or r.stdout)
                        if err.get("code")=="capability_unavailable":out["rea_status"]="WABT provider unavailable; configure REA_WABT_BIN_DIRECTORY"
                    except Exception:pass
        except Exception:out["rea_status"]="unavailable or incomplete"
    return out
