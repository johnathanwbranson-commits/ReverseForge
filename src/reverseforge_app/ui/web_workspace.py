"""Dedicated web-analysis workspace; uses isolated Playwright Edge context."""
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
import threading,queue,os,shutil,zipfile,time
from reverseforge_app.web import web_intelligence as I
from reverseforge_app.web import web_adaptive as A
from pathlib import Path
from reverseforge_app.core import engine as E
from reverseforge_app.web import web_evidence as W

class WebWorkspace(tk.Toplevel):
    def __init__(self,app):
        super().__init__(app);self.app=app;self.title("ReverseForge | Web Intelligence")
        self.geometry("1020x850");self.minsize(700,570);self.configure(bg="#121e2f")
        prefs=A.load_preferences()
        self.extra_origins=[];self.public_paths=[];self.source_maps=[];self.crawl_limit=1
        self.duration=prefs["duration"];self.analysis_depth=prefs["analysis_depth"];self.runtime=prefs["runtime"];self.graphics=prefs["graphics"];self.visual=prefs["visual"];self.snapshot_limit=prefs["snapshot_limit"];self.wasm_rea=prefs["wasm_rea"]
        self.running=False;self.stop=threading.Event();self.events=queue.Queue();self.result=None
        self.url=tk.StringVar(value="https://");self.mode=tk.StringVar(value=prefs["mode"]);self.adaptive=tk.BooleanVar(value=prefs["adaptive"])
        self.rea=tk.BooleanVar(value=False);self.screens=tk.BooleanVar(value=False);self.responsive=tk.BooleanVar(value=prefs["responsive"]);self.schemas=tk.BooleanVar(value=prefs["schemas"]);self.authorized=tk.BooleanVar(value=False)
        self.transient(app);self.protocol("WM_DELETE_WINDOW",self.close);self.grab_set()
        panel=tk.Frame(self,bg="#121e2f",padx=20,pady=16);panel.pack(fill="both",expand=True)
        app.label(panel,"WEB INTELLIGENCE",20,"#4cc9d8",bold=True).pack(anchor="w")
        app.label(panel,"Browser-side evidence  /  Responsive layouts  /  Coding-agent handoff",10,"#90a6bc").pack(anchor="w",pady=(0,14))
        app.label(panel,"Target URL (authorized primary origin)",11).pack(anchor="w")
        self.entry=ttk.Entry(panel,textvariable=self.url,font=("Segoe UI",12));self.entry.pack(fill="x",pady=(4,12))
        self.controls=[]
        scope=tk.Frame(panel,bg="#121e2f");scope.pack(fill="x",pady=(0,6))
        self.scope_label=app.label(scope,"Single origin / one page / "+self.analysis_depth+" ceiling",9,"#90a6bc");self.scope_label.pack(side="left")
        self.scope_button=tk.Button(scope,text="Advanced scope & evidence",command=self.scope_settings,bg="#19283c",fg="#e3edf8",padx=12,pady=5);self.scope_button.pack(side="right");self.controls.append(self.scope_button)
        for val,label in [("automatic","Automatic inspection — current page and responsive layout"),("interactive","Interactive recording — open a dedicated browser for configurable time limit"),("combined","Combined — responsive inspection followed by interactive recording")]:
            x=tk.Radiobutton(panel,text=label,value=val,variable=self.mode,bg="#121e2f",fg="#e3edf8",selectcolor="#0b1220",activebackground="#121e2f",activeforeground="#e3edf8",anchor="w");x.pack(fill="x");self.controls.append(x)
        for var,label in [(self.adaptive,"Adaptive Intelligence (auto-select modules and retry incomplete scripts within resource ceiling)"),(self.responsive,"Compare desktop, tablet and mobile (automatic / combined mode)"),(self.schemas,"Collect small JSON response shape samples (no values)"),(self.rea,"Optional REA passive browser inspection (automatic only, temporary local debug port)"),(self.screens,"Save local screenshots (automatic only; may contain private content; not exported)"),(self.authorized,"I am authorized to inspect this origin and understand that the browser runs site code.")]:
            x=tk.Checkbutton(panel,text=label,variable=var,bg="#121e2f",fg="#e3edf8",selectcolor="#0b1220",activebackground="#121e2f",activeforeground="#e3edf8",anchor="w");x.pack(fill="x",pady=3);self.controls.append(x)
        tk.Label(panel,text="Use trusted targets only. Third-party requests are filtered; cross-origin login flows may fail. Do not use this as a sandbox. Interactive actions are real site actions. No typed values, raw bodies, tokens or cookies intentionally recorded.",wraplength=855,justify="left",bg="#19283c",fg="#f4c47e",padx=10,pady=10).pack(fill="x",pady=10)
        row=tk.Frame(panel,bg="#121e2f");row.pack(fill="x",pady=8)
        self.go=tk.Button(row,text="START WEB ANALYSIS",command=self.start,bg="#4cc9d8",fg="#0b1220",font=("Segoe UI",11,"bold"),padx=16,pady=8);self.go.pack(side="left")
        self.finish=tk.Button(row,text="Finish recording / stop",command=self.request_stop,state="disabled",bg="#19283c",fg="#e3edf8",padx=12,pady=8);self.finish.pack(side="left",padx=8)
        self.copy=tk.Button(row,text="Copy handoff",command=self.copy_report,state="disabled",bg="#19283c",fg="#e3edf8",padx=12,pady=8);self.copy.pack(side="right")
        self.folder=tk.Button(row,text="Open report folder",command=self.open_folder,state="disabled",bg="#19283c",fg="#e3edf8",padx=12,pady=8);self.folder.pack(side="right",padx=8)
        self.review=tk.Button(panel,text="Create ZIP with reviewed screenshots",command=self.review_images,state="disabled",bg="#19283c",fg="#e3edf8",padx=10,pady=5);self.review.pack(anchor="e",pady=(0,5))
        self.save_project=tk.Button(panel,text="Save to investigation",command=self.save_investigation,state="disabled",bg="#19283c",fg="#e3edf8",padx=10,pady=5);self.save_project.pack(anchor="e",pady=(0,4))
        self.status=app.label(panel,"Ready",10,"#7ce1ad");self.status.pack(fill="x")
        self.progressbar=ttk.Progressbar(panel,mode="indeterminate");self.progressbar.pack(fill="x",pady=(4,0))
        self.stage=app.label(panel,"",9,"#90a6bc");self.stage.pack(anchor="w")
        frame=tk.Frame(panel,bg="#0b1220");frame.pack(fill="both",expand=True,pady=(8,0))
        self.text=tk.Text(frame,wrap="word",bg="#0b1220",fg="#e3edf8",font=("Consolas",10),state="disabled",padx=10,pady=10)
        scroll=ttk.Scrollbar(frame,command=self.text.yview);scroll.pack(side="right",fill="y");self.text.configure(yscrollcommand=scroll.set);self.text.pack(fill="both",expand=True)
        self.after(200,self.poll)
    def scope_settings(self):
        if self.running:return
        w=tk.Toplevel(self);w.title("Authorized scope & evidence options");w.geometry("760x760");w.configure(bg="#121e2f");w.transient(self);w.grab_set()
        f=tk.Frame(w,bg="#121e2f",padx=18,pady=14);f.pack(fill="both",expand=True)
        def label(t):self.app.label(f,t,10).pack(anchor="w",pady=(7,3))
        label("Additional exact origins (one per line; API/assets only, no navigation)")
        origins=tk.Text(f,height=4,bg="#0b1220",fg="#e3edf8");origins.pack(fill="x");origins.insert("1.0","\n".join(self.extra_origins))
        label("Approved public paths on primary origin (one per line, e.g. /examples/react/dist/)")
        paths=tk.Text(f,height=5,bg="#0b1220",fg="#e3edf8");paths.pack(fill="x");paths.insert("1.0","\n".join(self.public_paths))
        row=tk.Frame(f,bg="#121e2f");row.pack(fill="x",pady=8)
        maxpages=tk.StringVar(value=str(self.crawl_limit));duration=tk.StringVar(value=str(self.duration))
        self.app.label(row,"Page limit (1–5)").pack(side="left");ttk.Spinbox(row,from_=1,to=5,textvariable=maxpages,width=6).pack(side="left",padx=8)
        self.app.label(row,"Interactive seconds (30–600)").pack(side="left");ttk.Spinbox(row,from_=30,to=600,textvariable=duration,width=7).pack(side="left",padx=8)
        depth=tk.StringVar(value=self.analysis_depth);label("JavaScript evidence budget / adaptive ceiling");ttk.Combobox(f,textvariable=depth,values=("balanced","deep","extended"),state="readonly").pack(anchor="w")
        runtime=tk.BooleanVar(value=self.runtime)
        tk.Checkbutton(f,text="Optional runtime coverage (interactive; may slow page execution)",variable=runtime,bg="#121e2f",fg="#e3edf8",selectcolor="#0b1220",activebackground="#121e2f").pack(anchor="w",pady=3)
        graphics=tk.BooleanVar(value=self.graphics);visual=tk.BooleanVar(value=self.visual);wasm=tk.BooleanVar(value=self.wasm_rea)
        for v,t in [(graphics,"Graphics instrumentation (Canvas / WebGL / WebGPU; aggregate calls)"),(visual,"Optional visual comparison (canvas pixels in memory only; no image export)"),(wasm,"Optional REA inspection of observed WebAssembly modules")]:
            tk.Checkbutton(f,text=t,variable=v,bg="#121e2f",fg="#e3edf8",selectcolor="#0b1220",activebackground="#121e2f").pack(anchor="w")
        snapshots=tk.StringVar(value=str(self.snapshot_limit));r=tk.Frame(f,bg="#121e2f");r.pack(fill="x",pady=4)
        self.app.label(r,"Snapshot limit (12–60)").pack(side="left");ttk.Spinbox(r,from_=12,to=60,textvariable=snapshots,width=6).pack(side="left",padx=8)
        maps=list(self.source_maps);label("Approved local source maps (metadata only, up to eight)")
        maplabel=self.app.label(f,str(len(maps))+" selected",10);maplabel.pack(anchor="w")
        def choose():
            chosen=filedialog.askopenfilenames(parent=w,filetypes=[("Source maps","*.map"),("JSON","*.json")])
            if chosen:maps[:]=list(chosen)[:8];maplabel.config(text=str(len(maps))+" selected")
        tk.Button(f,text="Select local maps",command=choose).pack(anchor="w",pady=5)
        def save():
            try:
                eo=[x.strip() for x in origins.get("1.0","end").splitlines() if x.strip()][:8]
                pp=[x.strip() for x in paths.get("1.0","end").splitlines() if x.strip()][:20]
                I.validate_scope(self.url.get().strip(),eo,pp,W.origin)
                limit=max(1,min(5,int(maxpages.get())));seconds=max(30,min(600,int(duration.get())));snap_limit=max(12,min(60,int(snapshots.get())))
            except ValueError as ex:messagebox.showerror("Scope",str(ex),parent=w);return
            if (eo or pp or maps) and not messagebox.askyesno("Confirm scope","Confirm authorization for the additional origins, public paths and selected maps. Exact approved public paths may appear in exported reports. Visit only paths you know are safe to load.",parent=w):return
            self.extra_origins=eo;self.public_paths=pp;self.source_maps=maps;self.crawl_limit=limit;self.duration=seconds;self.analysis_depth=depth.get();self.runtime=runtime.get();self.graphics=graphics.get();self.visual=visual.get();self.snapshot_limit=snap_limit;self.wasm_rea=wasm.get()
            self.scope_label.config(text=f"{len(eo)+1} origins / {limit} page limit / {len(pp)} approved paths / {len(maps)} maps")
            self.persist_preferences();w.destroy()
        tk.Button(f,text="Save authorized scope & preferences",command=save,bg="#4cc9d8",fg="#0b1220",padx=14,pady=7).pack(anchor="e",pady=12)
        tk.Label(f,text="No hidden route guessing. Additional pages are visited only from your explicit public path list. Change scope if changing the target URL.",wraplength=680,bg="#121e2f",fg="#f4c47e",justify="left").pack(anchor="w")
    def persist_preferences(self):
        try:A.save_preferences({"adaptive":self.adaptive.get(),"analysis_depth":self.analysis_depth,"duration":self.duration,"snapshot_limit":self.snapshot_limit,"graphics":self.graphics,"visual":self.visual,"runtime":self.runtime,"wasm_rea":self.wasm_rea,"responsive":self.responsive.get(),"schemas":self.schemas.get(),"mode":self.mode.get()})
        except OSError: self.append("Preferences could not be saved; analysis can continue.")
    def review_images(self):
        if not self.result or self.running:return
        folder=Path(self.result["report"]).parent
        selected=[]
        for p in sorted((folder/"local-screenshots").glob("*.png")):
            try:os.startfile(p)
            except OSError:continue
            if messagebox.askyesno("Review screenshot","Inspect the opened "+p.name+" in your image viewer. Include this image in a separate handoff ZIP only if it contains no private data?",parent=self):
                selected.append(p)
        if not selected:return
        path=folder/"web-handoff-reviewed-images.zip"
        with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as z:
            with zipfile.ZipFile(folder/"web-handoff.zip") as base:
                for name in base.namelist():z.writestr(name,base.read(name))
            for p in selected:z.write(p,"reviewed-screenshots/"+p.name)
        messagebox.showinfo("Reviewed handoff",f"Created {path.name} with {len(selected)} explicitly reviewed images. Review again before sharing.",parent=self)
    def append(self,s,replace=False):
        self.text.configure(state="normal")
        if replace:self.text.delete("1.0","end")
        self.text.insert("end",s+"\n");self.text.configure(state="disabled");self.text.see("1.0" if replace else "end")
    def start(self):
        if self.running:return
        if not self.authorized.get():messagebox.showwarning("Authorization","Confirm that you are authorized to inspect this website.",parent=self);return
        url=self.url.get().strip()
        try:I.validate_scope(url,self.extra_origins,self.public_paths,W.origin)
        except ValueError as ex:messagebox.showerror("Invalid URL",str(ex),parent=self);return
        if not W.browser_available():
            messagebox.showerror("Web engine","Playwright is missing. Install requirements-web.txt in the source environment.",parent=self);return
        combined=self.mode.get()=="combined";interactive=self.mode.get() in ("interactive","combined")
        if interactive and not messagebox.askyesno("Interactive browser","This opens a separate browser. Actions you perform may change the website. Proceed?",parent=self):return
        if self.extra_origins or self.public_paths or self.source_maps:
            if not messagebox.askyesno("Confirm analysis scope","Proceed with the configured additional origins, approved public paths and local maps for this target?",parent=self):return
        self.persist_preferences()
        self.review.config(state="disabled");self.save_project.config(state="disabled")
        self.running=True;self.stop.clear();self.result=None;self.go.config(state="disabled");self.finish.config(state="normal")
        self.copy.config(state="disabled");self.folder.config(state="disabled");self.entry.config(state="disabled")
        for w in self.controls:w.config(state="disabled")
        # Release modal grab while external browser is in use; owner close is guarded.
        self.grab_release()
        self.started=time.monotonic();self.progressbar.start(12);self.stage.config(text="Opening browser");self.status.config(text="Running",fg="#4cc9d8");self.append("Starting browser analysis…",True)
        folder=E.job_dir("web-analysis")
        responsive=self.responsive.get();schemas=self.schemas.get();rea=self.rea.get();screens=self.screens.get();extra=list(self.extra_origins);paths=list(self.public_paths);maps=list(self.source_maps);limit=self.crawl_limit;duration=self.duration;analysis_depth=self.analysis_depth;runtime=self.runtime;graphics=self.graphics;visual=self.visual and self.graphics;snaps=self.snapshot_limit;wasm=self.wasm_rea;adaptive=self.adaptive.get()
        def worker():
            try:
                r=W.run(url,folder,interactive,self.stop.is_set,lambda s:self.events.put(("progress",s)),responsive,schemas,duration=duration,rea=rea,screenshots=screens,extra_origins=extra,public_paths=paths,crawl_limit=limit,source_maps=maps,analysis_depth=analysis_depth,runtime=runtime,graphics=graphics,visual=visual,combined=combined,snapshot_limit=snaps,wasm_rea=wasm,adaptive=adaptive)
                self.events.put(("done",r))
            except Exception as ex:self.events.put(("error",type(ex).__name__+": web engine failed; check Edge and Playwright setup."))
        threading.Thread(target=worker,daemon=True).start()
    def request_stop(self):
        self.stop.set();self.finish.config(state="disabled");self.status.config(text="Finishing observation…")
    def poll(self):
        try:
            while True:
                kind,value=self.events.get_nowait()
                if kind=="progress":
                    self.stage.config(text=f"{int(time.monotonic()-self.started)}s elapsed | "+value);self.append(value)
                else:
                    self.progressbar.stop();self.stage.config(text=f"Finished | {time.monotonic()-self.started:.1f}s elapsed");self.running=False;self.go.config(state="normal");self.finish.config(state="disabled");self.entry.config(state="normal")
                    for w in self.controls:w.config(state="normal")
                    if kind=="done":
                        self.result=value;self.copy.config(state="normal");self.folder.config(state="normal");self.save_project.config(state="normal")
                        if list((Path(value["report"]).parent/"local-screenshots").glob("*.png")):self.review.config(state="normal")
                        self.status.config(text=f'{value["status"]} | {value["snapshots"]} snapshots | {value["requests"]} requests | {value["events"]} interactions',fg="#7ce1ad")
                        self.append(Path(value["report"]).read_text(encoding="utf-8"),True)
                    else:self.status.config(text="Analysis failed",fg="#f4c47e");self.append(value)
        except queue.Empty:pass
        if self.running:self.status.config(text=f"Running | {int(time.monotonic()-self.started)}s elapsed",fg="#4cc9d8")
        self.after(200,self.poll)
    def save_investigation(self):
        if not self.result or self.running:return
        if self.grab_current()==self:self.grab_release()
        self.app.open_investigations(Path(self.result['report']).parent/'evidence.json')
    def open_folder(self):
        if self.result:os.startfile(Path(self.result["report"]).parent)
    def copy_report(self):
        if self.result:self.clipboard_clear();self.clipboard_append(Path(self.result["report"]).read_text(encoding="utf-8"))
    def close(self):
        if self.running:
            self.request_stop();return
        self.persist_preferences();self.app.web_workspace=None;self.destroy()
