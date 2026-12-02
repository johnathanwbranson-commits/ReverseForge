"""ReverseForge desktop workspace."""
import sys, os, json, queue, threading, subprocess, tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from reverseforge_app.core import engine as E
from reverseforge_app.core import monitor as M
import time
from reverseforge_app.reports.handoff import Handoff
from reverseforge_app.reports import evidence_pack as EP
from reverseforge_app.engines import feature_evidence as FE
from reverseforge_app.core import oneclick as OC
from reverseforge_app.core import performance as P
from reverseforge_app.core import update_check as U
from reverseforge_app.ui.web_workspace import WebWorkspace
from reverseforge_app.ui.investigation_workspace import InvestigationWorkspace
from reverseforge_app.ui.native_workspace import NativeWorkspace
import webbrowser
from reverseforge_app.ui import first_run as first_run

BG="#0b1220"; PANEL="#121e2f"; CARD="#19283c"; INK="#e3edf8"; MUTED="#90a6bc"; ACC="#4cc9d8"; GREEN="#7ce1ad"; WARN="#f4c47e"
FONT="Segoe UI"; MONO="Consolas"

class Forge(tk.Tk):
    def __init__(self):
        # A stable Windows app identity prevents the Python host icon from replacing ours.
        if sys.platform=="win32":
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ReverseForge.ReverseForge")
        super().__init__()
        self.title("ReverseForge | v"+E.VERSION+" | Software Intelligence Workbench")
        self.geometry("1320x850"); self.minsize(1020,650); self.configure(bg=BG)
        try:self.iconbitmap(default=str(E.RESOURCES/"reverseforge.ico"))
        except tk.TclError:pass
        self.path=None; self.info={}; self.sections={}; self.hex_offset=0
        self.events=queue.Queue(); self.busy=False; self.job_buttons=[]; self.live_job=None; self.live_cache=None
        self.history_file=E.WORK/"recent.json"
        try: self.history=json.loads(self.history_file.read_text(encoding="utf-8"))
        except Exception: self.history=[]
        self.style=ttk.Style(self); self.style.theme_use("clam")
        self.style.configure("TNotebook",background=BG,borderwidth=0)
        self.style.configure("TNotebook.Tab",background=PANEL,foreground=MUTED,padding=(15,9),font=(FONT,10))
        self.style.map("TNotebook.Tab",background=[("selected",CARD)],foreground=[("selected",ACC)])
        self.style.configure("TScrollbar",background=CARD,troughcolor=PANEL,bordercolor=PANEL,arrowcolor=MUTED)
        self.style.configure("Horizontal.TProgressbar",background=ACC,troughcolor=PANEL,bordercolor=PANEL)
        self.web_workspace=None;self.investigation_workspace=None;self.native_workspace=None
        self.build()
        menu=tk.Menu(self);help_menu=tk.Menu(menu,tearoff=False)
        help_menu.add_command(label='Check for updates',command=lambda:self.check_updates(True))
        help_menu.add_command(label='Update check preference',command=self.update_preferences)
        help_menu.add_command(label='Getting started / readiness',command=lambda:first_run.show(self))
        help_menu.add_command(label='Dependency setup',command=self.dependency_setup)
        help_menu.add_command(label='Project website',command=lambda:webbrowser.open('https://johnathanwbranson-commits.github.io/ReverseForge/'))
        menu.add_cascade(label='Help',menu=help_menu);self.config(menu=menu)
        self.after(80,self.poll)
        self.after(500,self.live_tick)
        self.bind("<Control-o>",lambda _:self.open_file()); self.bind("<Control-s>",lambda _:self.report())
        self.protocol("WM_DELETE_WINDOW",self.close)
        self.update_pref=E.WORK/"update-preference.json"
        self.update_result=queue.Queue()
        self.update_running=False
        if "--smoke" not in sys.argv:
            self.after(1200,self.offer_update_check)
            if not (E.WORK/"getting-started-seen").exists():self.after(600,lambda:first_run.show(self))
        self.after(250,self.poll_update_check)

    def open_investigations(self,source=None):
        if self.investigation_workspace and self.investigation_workspace.winfo_exists():
            if source:
                self.investigation_workspace.pending=Path(source)
                self.investigation_workspace.banner.config(text="New evidence ready. Select a project and Add current analysis.")
            self.investigation_workspace.lift();return self.investigation_workspace
        self.investigation_workspace=InvestigationWorkspace(self,source)
        return self.investigation_workspace

    def open_native(self):
        if self.busy or (self.web_workspace and self.web_workspace.running):
            messagebox.showinfo("Analysis active","Finish the current analysis first.");return
        if self.native_workspace and self.native_workspace.winfo_exists():
            self.native_workspace.lift();return self.native_workspace
        self.native_workspace=NativeWorkspace(self);return self.native_workspace

    def open_web(self):
        if self.native_workspace and self.native_workspace.running:
            messagebox.showinfo("Recording active","Finish the native recording first.");return
        if self.busy:
            messagebox.showinfo("Analysis running","Finish the existing artifact analysis first.");return
        if self.web_workspace and self.web_workspace.winfo_exists():
            self.web_workspace.lift();return
        self.web_workspace=WebWorkspace(self)

    def update_preferences(self):
        enabled=messagebox.askyesno("Update checks","Allow ReverseForge to check the public GitHub release API at startup? No analyzed files or reports are sent. You can always check manually.")
        self.update_pref.write_text(json.dumps({"enabled":enabled}),encoding="utf-8")
        if enabled:self.check_updates(False)

    def offer_update_check(self):
        try:enabled=json.loads(self.update_pref.read_text(encoding="utf-8")).get("enabled",False)
        except (OSError,ValueError):enabled=False
        if enabled:self.check_updates(False)

    def check_updates(self,manual=False):
        if self.update_running:
            if manual:messagebox.showinfo("Updates","An update check is already running.")
            return
        self.update_running=True
        def worker():
            try:self.update_result.put((manual,U.check(E.VERSION),None))
            except Exception as ex:self.update_result.put((manual,None,str(ex)))
        threading.Thread(target=worker,daemon=True).start()

    def poll_update_check(self):
        try:manual,result,error=self.update_result.get_nowait()
        except queue.Empty:pass
        else:
            self.update_running=False
            if error:
                if manual:messagebox.showwarning("Update check","Could not check for updates: "+error)
            elif result["newer"]:
                if messagebox.askyesno("ReverseForge update",f'{result["latest"]} is available. Open the official GitHub release page?'):
                    webbrowser.open(U.RELEASES)
            elif manual:messagebox.showinfo("Update check",f'You are using {E.VERSION}. Latest stable release: {result["latest"]}.')
        self.after(250,self.poll_update_check)

    def label(self,parent,text,size=10,color=INK,bg=None,bold=False):
        return tk.Label(parent,text=text,bg=bg or parent.cget("bg"),fg=color,font=(FONT,size,"bold" if bold else "normal"),anchor="w")

    def button(self,parent,text,cmd,primary=False,job=False):
        b=tk.Button(parent,text=text,command=cmd,anchor="w",bg=ACC if primary else CARD,
                    fg=BG if primary else INK,activebackground="#3196ac",activeforeground="white",
                    relief="flat",bd=0,padx=12,pady=7,font=(FONT,10,"bold" if primary else "normal"),
                    disabledforeground="#64778b",cursor="hand2")
        b.pack(fill="x",pady=2)
        if job:self.job_buttons.append(b)
        return b

    def build(self):
        top=tk.Frame(self,bg=PANEL,padx=22,pady=16); top.pack(fill="x")
        brand=tk.Frame(top,bg=PANEL); brand.pack(side="left")
        self.label(brand,"◈  REVERSEFORGE",22,ACC,bold=True).pack(anchor="w")
        self.label(brand,"LOCAL ANALYSIS  /  EVIDENCE WORKBENCH",9,MUTED).pack(anchor="w")
        tk.Label(top,text="REA 6.10.1   •   v"+E.VERSION,bg=PANEL,fg=GREEN,font=(FONT,11)).pack(side="right",padx=12)
        bar=tk.Frame(self,bg=BG,padx=16,pady=8);bar.pack(fill="x")
        self.filelabel=self.label(bar,"No artifact loaded  —  open a file to begin",12,MUTED); self.filelabel.pack(side="left",fill="x",expand=True)
        for txt,fn in [("Open file",self.open_file),("Export report",self.report),("Development handoff",self.handoff),("Workspace",lambda:os.startfile(E.WORK))]:
            tk.Button(bar,text=txt,command=fn,bg=CARD,fg=INK,activebackground=ACC,relief="flat",padx=13,pady=7,font=(FONT,10)).pack(side="right",padx=3)
        main=tk.Frame(self,bg=BG);main.pack(fill="both",expand=True,padx=12,pady=(0,8))
        sidebar=tk.Frame(main,bg=PANEL,width=250);sidebar.pack(side="left",fill="y",padx=(0,10));sidebar.pack_propagate(False)
        scroll=ttk.Scrollbar(sidebar,orient="vertical");scroll.pack(side="right",fill="y")
        canvas=tk.Canvas(sidebar,bg=PANEL,highlightthickness=0,yscrollcommand=scroll.set);canvas.pack(side="left",fill="both",expand=True);scroll.config(command=canvas.yview)
        left=tk.Frame(canvas,bg=PANEL,padx=10,pady=8);win=canvas.create_window((0,0),window=left,anchor="nw")
        left.bind("<Configure>",lambda _:canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",lambda e:canvas.itemconfigure(win,width=e.width))
        def wheel(e):
            if str(e.widget).startswith(str(sidebar)):canvas.yview_scroll(-int(e.delta/120),"units")
        self.bind_all("<MouseWheel>",wheel,add="+")
        self.label(left,"ARTIFACT WORKSPACE",10,MUTED,bold=True).pack(fill="x",pady=(4,7))
        self.button(left,"＋  Open artifact",self.open_file,True)
        self.button(left,"Website / Web App Analysis",self.open_web,primary=True)
        self.button(left,"Investigation Projects",self.open_investigations,primary=True)
        self.button(left,"Native Dynamic Recording",self.open_native,primary=True)
        self.button(left,"Recent artifacts",self.open_recent)
        self.button(left,"Fingerprint & overview",self.overview,job=True)
        self.button(left,"Extract printable strings",self.strings,job=True)
        self.button(left,"Archive inventory",self.archive,job=True)
        self.button(left,"Compare two files",self.diff,job=True)
        self.label(left,"ANALYSIS ENGINES",10,MUTED,bold=True).pack(fill="x",pady=(14,6))
        self.button(left,"▶  ONE-CLICK ANALYSIS",self.one_click,True,job=True)
        self.deep_auto=tk.BooleanVar(value=False)
        tk.Checkbutton(left,text="Include Ghidra function analysis",variable=self.deep_auto,bg=PANEL,fg=INK,selectcolor=BG,activebackground=PANEL,activeforeground=INK,font=(FONT,9),wraplength=210,justify="left").pack(anchor="w",pady=(1,5))
        self.button(left,"Performance settings",self.performance_settings,job=True)
        self.button(left,"Collect development evidence",self.collect_evidence,job=True)
        self.button(left,"Dependency scanner",self.dependencies,job=True)
        self.button(left,"Feature investigation",self.feature_investigation,job=True)
        self.button(left,"Sample experiment",self.sample_experiment,job=True)
        self.button(left,"Inspect authorized function",self.inspect_function,job=True)
        self.button(left,"REA  •  Artifact inspection",lambda:self.rea("inspect-artifact","REA evidence"),job=True)
        self.button(left,"REA  •  Firmware regions",lambda:self.rea("inspect-firmware-regions","Firmware regions"),job=True)
        self.button(left,"Ghidra  •  Deep analysis",lambda:self.rea("analyze","Ghidra analysis",("--provider","ghidra"),900),job=True)
        self.button(left,"Binwalk  •  Signature scan",self.binwalk,job=True)
        self.button(left,"Binwalk  •  Extract firmware",self.binwalk_extract,job=True)
        self.button(left,"JADX  •  APK decompile",self.jadx,job=True)
        self.button(left,"Apktool  •  Resources",self.apktool,job=True)
        self.button(left,"REA  •  APK declarations",lambda:self.rea("inspect-android-package","APK declarations"),job=True)
        self.button(left,"ImHex  •  Open viewer",self.imhex)
        self.button(left,"Frida  •  Local processes",self.frida_processes,job=True)
        self.button(left,"Frida  •  Runtime version",self.frida,job=True)
        self.button(left,"Toolchain diagnostics",self.diagnostics,job=True)
        self.button(left,"Dependency setup",self.dependency_setup,job=True)
        self.label(left,"Static inspection by default",9,GREEN).pack(fill="x",pady=(12,0))
        center=tk.Frame(main,bg=BG);center.pack(side="left",fill="both",expand=True)
        cards=tk.Frame(center,bg=BG);cards.pack(fill="x",pady=(0,9))
        self.metrics={}
        for name in ["FORMAT","SIZE","ENTROPY"]:
            c=tk.Frame(cards,bg=CARD,padx=14,pady=11);c.pack(side="left",fill="both",expand=True,padx=(0,5))
            self.label(c,name,9,MUTED,bold=True).pack(fill="x")
            v=self.label(c,"—",13,INK,bold=True);v.pack(fill="x");self.metrics[name]=v
        self.tabs=ttk.Notebook(center);self.tabs.pack(fill="both",expand=True)
        self.views={};self.frames={}
        for name in ["Overview","Hex viewer","Strings","Analysis","Compare","Live monitor","Activity","Tools"]:
            frame=tk.Frame(self.tabs,bg=PANEL);self.tabs.add(frame,text=name);self.frames[name]=frame
            if name=="Live monitor":
                summary=tk.Frame(frame,bg=PANEL,padx=14,pady=10);summary.pack(fill="x")
                self.live_labels={}
                for key,label in [("stage","ENGINE STATUS"),("elapsed","ELAPSED / TIME LIMIT"),("resources","CPU / MEMORY"),("activity","LAST ACTIVITY"),("folder","LOG LOCATION")]:
                    self.label(summary,label,9,MUTED,bold=True).pack(fill="x")
                    v=self.label(summary,"—",11,INK);v.pack(fill="x",pady=(0,5));self.live_labels[key]=v
                controls=tk.Frame(frame,bg=PANEL,padx=12,pady=6);controls.pack(fill="x")
                tk.Button(controls,text="Open job folder",command=self.open_job_folder,bg=CARD,fg=INK,relief="flat",padx=10,pady=5).pack(side="left")
                tk.Button(controls,text="Open full log",command=self.open_job_log,bg=CARD,fg=INK,relief="flat",padx=10,pady=5).pack(side="left",padx=5)
                self.cancel_live=tk.Button(controls,text="Cancel analysis",command=self.cancel_analysis,bg="#853c46",fg="white",relief="flat",padx=10,pady=5,state="disabled");self.cancel_live.pack(side="right")
            if name=="Hex viewer":
                controls=tk.Frame(frame,bg=PANEL,padx=10,pady=8);controls.pack(fill="x")
                for label,fn in [("◀ Previous",lambda:self.hex_move(-4096)),("Next ▶",lambda:self.hex_move(4096))]:
                    tk.Button(controls,text=label,command=fn,bg=CARD,fg=INK,relief="flat",padx=10,pady=5).pack(side="left",padx=3)
                self.offset=tk.Entry(controls,bg=BG,fg=INK,insertbackground=ACC,width=18,relief="flat",font=(MONO,10));self.offset.pack(side="left",padx=8);self.offset.insert(0,"0x0")
                tk.Button(controls,text="Go to offset",command=self.hex_go,bg=CARD,fg=INK,relief="flat",padx=9,pady=5).pack(side="left")
                self.offset.bind("<Return>",lambda _:self.hex_go())
            if name=="Strings":
                controls=tk.Frame(frame,bg=PANEL,padx=10,pady=8);controls.pack(fill="x")
                self.search=tk.Entry(controls,bg=BG,fg=INK,insertbackground=ACC,width=30,relief="flat",font=(FONT,11));self.search.pack(side="left",padx=4)
                tk.Button(controls,text="Find text",command=self.find_string,bg=CARD,fg=INK,relief="flat",padx=8,pady=5).pack(side="left")
                self.search.bind("<Return>",lambda _:self.find_string())
            text=tk.Text(frame,bg=BG,fg=INK,insertbackground=ACC,selectbackground="#305772",font=(MONO,10),wrap="none",bd=0,padx=13,pady=12,undo=False)
            sy=ttk.Scrollbar(frame,orient="vertical",command=text.yview);sx=ttk.Scrollbar(frame,orient="horizontal",command=text.xview)
            text.configure(yscrollcommand=sy.set,xscrollcommand=sx.set);sy.pack(side="right",fill="y");sx.pack(side="bottom",fill="x");text.pack(fill="both",expand=True)
            text.config(state="disabled");self.views[name]=text
        self.set_text("Overview","REVERSEFORGE  /  ANALYSIS WORKBENCH\n\nOpen a local file you own or are authorized to inspect.\n\n• Compute SHA-256, MD5, entropy and identify basic file signatures.\n• Inspect bytes, strings, ZIP/APK entries and version differences.\n• Run REA, Ghidra, JADX, Apktool and Binwalk analysis on demand.\n• Save findings and full engine logs in the workspace.\n\nSelected files are not executed or modified.\nDecompiler/extractor output is untrusted; review it before use.\n\nCtrl+O opens a file. Ctrl+S exports the current report.",False)
        bottom=tk.Frame(self,bg=PANEL,padx=15,pady=9);bottom.pack(fill="x")
        self.status=self.label(bottom,"READY  |  Select an artifact",10,GREEN);self.status.pack(side="left")
        self.progress=ttk.Progressbar(bottom,mode="indeterminate",length=180);self.progress.pack(side="right",padx=8)
        self.live_short=tk.Button(bottom,text="Live monitor",command=lambda:self.tabs.select(self.frames["Live monitor"]),bg=CARD,fg=INK,relief="flat",padx=8,pady=3);self.live_short.pack(side="right",padx=5)
        self.label(bottom,"LOCAL ONLY",9,MUTED).pack(side="right")
        self.show_tools()
        self.log("ReverseForge started. Workspace: "+str(E.WORK))
        if self.history:self.log("Recent artifacts:\n"+"\n".join(str(x) for x in self.history[:8]))

    def set_text(self,tab,txt,select=True):
        w=self.views[tab];w.configure(state="normal");w.delete("1.0","end");w.insert("1.0",txt);w.configure(state="disabled");w.see("1.0")
        if select:self.tabs.select(self.frames[tab])

    def log(self,msg):
        w=self.views["Activity"];w.configure(state="normal");w.insert("end",msg+"\n");w.configure(state="disabled");w.see("end")

    def open_file(self):
        if self.busy:return
        p=filedialog.askopenfilename(title="Select an artifact",filetypes=[("All files","*.*"),("Firmware","*.bin *.img *.rom *.fw"),("Executables","*.exe *.dll *.elf"),("Android","*.apk *.dex")])
        if p:self.load(Path(p))

    def open_recent(self):
        if self.busy:return
        win=tk.Toplevel(self);win.title("Recent artifacts");win.geometry("780x350");win.configure(bg=PANEL);win.transient(self)
        self.label(win,"RECENT ARTIFACTS",12,ACC,bold=True).pack(fill="x",padx=12,pady=12)
        box=tk.Listbox(win,bg=BG,fg=INK,selectbackground=CARD,font=(MONO,10),bd=0);box.pack(fill="both",expand=True,padx=12,pady=5)
        for item in self.history:box.insert("end",item)
        def choose():
            if not box.curselection():return
            p=Path(self.history[box.curselection()[0]])
            if not p.is_file():messagebox.showwarning("File missing","The selected file no longer exists.",parent=win);return
            win.destroy();self.load(p)
        self.button(win,"Open selected",choose,True)
        box.bind("<Double-Button-1>",lambda _:choose())

    def load(self,p):
        self.path=p;self.info={};self.sections={};self.hex_offset=0
        self.filelabel.config(text=p.name,fg=INK)
        self.history=[str(p)]+[x for x in self.history if x!=str(p)][:19]
        self.history_file.write_text(json.dumps(self.history,indent=2),encoding="utf-8")
        for tab in ["Strings","Analysis","Compare"]:self.set_text(tab,"",False)
        self.overview();self.show_hex(False)

    def require(self):
        if not self.path or not self.path.is_file():
            messagebox.showinfo("Artifact required","Open a file first.");return False
        return not self.busy

    def task(self,title,tab,fn,after=None):
        if self.web_workspace and self.web_workspace.running:
            messagebox.showinfo("Web analysis running","Finish the web recording first.");return
        if self.busy:return
        self.busy=True;self.status.config(text="RUNNING  |  "+title,fg=ACC);self.progress.start(12)
        for b in self.job_buttons:b.config(state="disabled")
        self.log("START  "+title)
        self.live_job=M.Job(title);self.live_cache=None
        self.tabs.select(self.frames["Live monitor"])
        j=self.live_job
        def work():
            M.LOCAL.job=j
            try:
                result=fn()
                if j.cancel.is_set() and not j.external:raise InterruptedError("Analysis cancelled")
                if not j.external:j.update(stage="Completed",status="Completed",cancelable=False)
                self.events.put((title,tab,result,None,after))
            except Exception as e:
                j.update(stage=str(e),status="Cancelled" if j.cancel.is_set() else "Error",cancelable=False)
                self.events.put((title,tab,None,str(e),after))
            finally:M.LOCAL.job=None
        threading.Thread(target=work,daemon=True).start()

    def poll(self):
        try:
            while True:
                title,tab,result,err,callback=self.events.get_nowait()
                self.busy=False;self.progress.stop()
                for b in self.job_buttons:b.config(state="normal")
                if err:
                    self.status.config(text="ERROR  |  "+title,fg=WARN);self.log("ERROR  "+title+": "+err);self.set_text(tab,err)
                else:
                    if callback:callback(result)
                    else:self.sections[title]=str(result);self.set_text(tab,str(result))
                    failed=(isinstance(result,dict) and "ledger" in result and any(x["status"]!="PASS" for x in result["ledger"])) or isinstance(result,str) and (result.startswith(("Timed out","Launch error","Launch or monitoring error","Cancelled")) or (result.startswith("Exit code:") and not result.startswith("Exit code: 0\n")))
                    self.status.config(text=("REVIEW  |  " if failed else "READY  |  ")+title,fg=WARN if failed else GREEN)
                    self.log(("REVIEW  " if failed else "DONE  ")+title)
        except queue.Empty:pass
        self.after(80,self.poll)

    def open_job_folder(self):
        j=self.live_job
        if j and j.snapshot()["folder"]:
            try:os.startfile(j.snapshot()["folder"])
            except OSError as ex:messagebox.showerror("Job folder",str(ex))
    def open_job_log(self):
        j=self.live_job
        if j and j.snapshot()["folder"]:
            p=Path(j.snapshot()["folder"])/"output.txt"
            if p.is_file():
                try:subprocess.Popen(["notepad.exe",str(p)])
                except OSError as ex:messagebox.showerror("Log",str(ex))
    def cancel_analysis(self):
        j=self.live_job
        if not self.busy or not j or not j.snapshot()["cancelable"]:return
        if messagebox.askyesno("Cancel analysis","Stop this job? Partial results will remain in its log folder."):
            j.cancel.set();j.update(stage="Cancellation requested",cancelable=False)
            self.status.config(text="STOPPING  |  "+j.title,fg=WARN)
    def live_tick(self):
        j=self.live_job
        if j:
            snap=j.snapshot();now=time.monotonic()
            elapsed=(now-snap["started"]) if self.busy else getattr(j,"finished_elapsed",now-snap["started"])
            if not self.busy and not hasattr(j,"finished_elapsed"):j.finished_elapsed=elapsed
            cpu=snap["cpu"];ram=snap["ram"];idle=now-snap["last_activity"]
            lim=M.duration(snap["timeout"]) if snap["timeout"] else "No fixed limit"
            stage=snap["stage"]
            if snap.get("batch"):
                stage=f'Step {snap["batch_step"]}/{snap["batch_total"]} | {snap["batch_label"]} | {stage}'
                lim=("Current engine limit "+lim) if snap["timeout"] else "Batch stages shown above"
            if self.busy and snap["external"] and idle>=60 and not j.cancel.is_set():
                stage="Quiet for "+M.duration(idle)+" — may be waiting or stalled"
            self.live_labels["stage"].config(text=stage[:150])
            self.live_labels["elapsed"].config(text=M.duration(elapsed)+" / "+lim)
            self.live_labels["resources"].config(text=(f"{cpu:.1f}% CPU (100%=1 core) • {ram/1048576:,.0f} MB working sets • {snap['workers']} Windows processes | {snap.get('active_tasks',0)} concurrent tasks" if cpu is not None and ram is not None else "Not yet measured / internal task") + (" • WSL guest not measured" if snap["external"] and "Binwalk" in j.title else ""))
            activity=(M.duration(idle)+" since CPU activity or output" if self.busy and snap["external"] else snap["status"])
            if snap["external"] and snap["last_output"] is not None and self.busy:activity+=" • last output "+M.duration(now-snap["last_output"])+" ago"
            self.live_labels["activity"].config(text=activity)
            self.live_labels["folder"].config(text=snap["folder"] or "No external log")
            self.cancel_live.config(state="normal" if self.busy and snap["cancelable"] else "disabled")
            self.live_short.config(text="Live • "+M.duration(elapsed) if self.busy else "Live monitor")
            if self.busy and snap["external"] and idle>=60 and not j.cancel.is_set():self.status.config(text="QUIET  |  "+j.title,fg=WARN)
            elif self.busy and not j.cancel.is_set():self.status.config(text="RUNNING  |  "+j.title,fg=ACC)
            lines=snap["lines"]
            text="\n".join(lines) if lines else "Waiting for engine output. Some engines buffer output until completion."
            if text!=self.live_cache:
                w=self.views["Live monitor"];w.configure(state="normal");w.delete("1.0","end");w.insert("1.0",text);w.configure(state="disabled");w.see("end");self.live_cache=text
        self.after(500,self.live_tick)

    def overview(self):
        if not self.require():return
        p=self.path
        def show(info):
            self.info=info
            self.metrics["FORMAT"].config(text=info["kind"]);self.metrics["SIZE"].config(text=f'{info["size"]:,} bytes')
            self.metrics["ENTROPY"].config(text=f'{info["entropy"]:.3f} / 8')
            self.set_text("Overview","\n".join(f"{k.upper():12} {v}" for k,v in info.items())+"\n\nEntropy measures byte distribution, not proof of encryption or compression.")
        self.task("Fingerprint & overview","Overview",lambda:E.fingerprint(p),show)

    def show_hex(self,select=True):
        if not self.path:return
        self.offset.delete(0,"end");self.offset.insert(0,hex(self.hex_offset))
        try:self.set_text("Hex viewer",E.hex_page(self.path,self.hex_offset),select)
        except OSError as e:self.set_text("Hex viewer",str(e),select)

    def hex_move(self,delta):
        if not self.path:return
        self.hex_offset=max(0,min(self.path.stat().st_size,self.hex_offset+delta));self.show_hex()
    def hex_go(self):
        if not self.path:return
        try:
            off=int(self.offset.get(),0)
            if not 0<=off<=self.path.stat().st_size:raise ValueError()
            self.hex_offset=off;self.show_hex()
        except ValueError:messagebox.showwarning("Invalid offset","Enter a decimal number or 0x hexadecimal offset within the file.")
    def strings(self):
        if self.require():
            p=self.path;self.task("Printable strings","Strings",lambda:E.strings_preview(p))
    def find_string(self):
        w=self.views["Strings"];q=self.search.get()
        if not q:return
        w.tag_remove("match","1.0","end");start="1.0";first=None
        while True:
            pos=w.search(q,start,stopindex="end",nocase=True)
            if not pos:break
            end=f"{pos}+{len(q)}c";w.tag_add("match",pos,end);first=first or pos;start=end
        w.tag_config("match",background="#285a65",foreground="white")
        if first:w.see(first)
    def archive(self):
        if self.require():
            p=self.path;self.task("Archive inventory","Analysis",lambda:E.archive_inventory(p))
    def diff(self):
        if not self.require():return
        b=filedialog.askopenfilename(title="Choose comparison artifact")
        if b:
            p=self.path;self.task("Binary comparison","Compare",lambda:E.compare_files(p,b))
    def rea(self,command,title,extra=(),timeout=300):
        if not self.require():return
        p=self.path
        def work():
            folder=E.job_dir(command);EP.write_manifest(folder,self.info,command);args=list(extra)
            if command in ("inspect-artifact","inspect-android-package"):
                args += ["--detail","summary","--evidence_output",str(folder/"evidence.json")]
            return E.run_tool(E.rea_cmd(command,p,args),folder,timeout)
        self.task(title,"Analysis",work)

    def binwalk(self):
        if not self.require():return
        p=self.path
        self.task("Binwalk signature scan","Analysis",lambda:E.run_tool(["wsl.exe","-d",E.WSL_DISTRO,"-u","root","--exec","/usr/sbin/runuser","-u","nobody","--",E.BINWALK,E.wsl_path(p)],E.job_dir("binwalk"),300))
    def binwalk_extract(self):
        if not self.require():return
        if not messagebox.askyesno("Extract firmware","Extract recognized embedded content from this authorized artifact into a new workspace folder? External extraction utilities run with restricted Linux user privileges, but this is not a security sandbox. Use trusted inputs only."):return
        p=self.path
        def work():
            f=E.job_dir("binwalk-extract")
            return E.run_tool(["wsl.exe","-d",E.WSL_DISTRO,"-u","root","--exec","/usr/sbin/runuser","-u","nobody","--",E.BINWALK,"-e","-C",E.wsl_path(f/"extracted"),E.wsl_path(p)],f,600)
        self.task("Binwalk firmware extraction","Analysis",work)
    def apktool(self):
        if not self.require():return
        if self.path.suffix.lower()!=".apk":
            messagebox.showinfo("APK required","Select an APK file.");return
        if not messagebox.askyesno("Decode APK resources","Decode this APK into a new workspace folder? The APK will not be run."):return
        p=self.path
        def work():
            f=E.job_dir("apktool")
            return E.run_tool([E.JAVA,"-jar",E.APKTOOL,"d","-o",f/"decoded",p],f,600)
        self.task("Apktool resources","Analysis",work)
    def jadx(self):
        if not self.require():return
        if self.path.suffix.lower() not in (".apk",".dex",".jar"):
            messagebox.showinfo("Android input required","Select an APK, DEX or JAR.");return
        if not messagebox.askyesno("Decompile","Write recovered Java-like code into a new workspace folder? Recovered code may be incomplete."):return
        p=self.path
        def work():
            f=E.job_dir("jadx")
            return E.run_tool([E.JAVA,"-Xmx2g","-cp",E.JADX_JAR,"jadx.cli.JadxCLI","-d",f/"decoded",p],f,900)
        self.task("JADX decompile","Analysis",work)
    def imhex(self):
        if not self.path:return
        if not messagebox.askyesno("Open in ImHex","Open this file in the external hex editor? ReverseForge is read-only, but ImHex may allow editing."):return
        try:subprocess.Popen([str(E.IMHEX),str(self.path)],cwd=str(E.ROOT),env=E.environment())
        except OSError as e:messagebox.showerror("ImHex",str(e))
    def frida(self):
        self.task("Frida version","Tools",lambda:E.run_tool([E.FRIDA,"--version"],E.job_dir("frida")))
    def frida_processes(self):
        if not messagebox.askyesno("Local process inventory","List processes visible to Frida on this computer? No process will be attached to or modified."):return
        self.task("Frida local process inventory","Tools",lambda:E.run_tool([E.FRIDA.with_name("frida-ps.exe")],E.job_dir("frida-processes"),60))
    def show_tools(self):
        self.set_text("Tools","\n".join(f"{name:18} {'FOUND' if ok else 'NOT FOUND'}" for name,ok in E.tool_inventory().items())+"\n\nBinwalk runs through Ubuntu WSL.\nUse Toolchain diagnostics to check REA provider readiness.",False)
    def dependency_setup(self):
        try:
            if getattr(sys,"frozen",False):
                os.startfile(Path(sys.executable).parent/"DependencySetup/DependencySetup.exe")
            else:
                subprocess.Popen([sys.executable,"-m","reverseforge_app.engines.setup_dependencies"],creationflags=subprocess.CREATE_NEW_CONSOLE,env=dict(os.environ,PYTHONPATH=str(E.PACKAGE.parent)+os.pathsep+os.environ.get("PYTHONPATH","")))
        except OSError as ex:messagebox.showerror("Dependency setup",str(ex))
    def diagnostics(self):
        self.task("REA provider diagnostics","Tools",lambda:E.run_tool(E.rea_cmd("doctor",extra=("--provider","ghidra","--provider","jadx","--client","codex","--skill")),E.job_dir("doctor"),120))
    def dependencies(self):
        if not self.require() or not self.info:return
        if "Windows PE" not in self.info.get("kind",""):
            messagebox.showinfo("Windows dependencies","The current dependency scanner supports PE executables and DLLs.");return
        p=self.path;info=dict(self.info)
        def work():
            data=FE.dependency_scan(p)
            result=FE.dependency_text(data)
            FE.save_finding(info,"Dependency scanner / subsystem inventory",result,"dependencies")
            return result
        self.task("Dependency scanner","Analysis",work)

    def feature_investigation(self):
        if not self.require() or not self.info:return
        if "Windows PE" not in self.info.get("kind",""):
            messagebox.showinfo("Feature investigation","Static symbol search currently supports Windows PE binaries.");return
        from tkinter.simpledialog import askstring
        query=askstring("Feature investigation","Enter feature keywords, e.g. serial USB, potrace image, G-code toolpath. Searches observed imported/exported symbols, not behavior.",parent=self)
        if not query or not query.strip():return
        if FE.PRIVATE.search(query):messagebox.showinfo("Scope","Licensing and credential-related topics are excluded.");return
        p=self.path;info=dict(self.info)
        def work():
            data=FE.dependency_scan(p)
            matches=FE.feature_matches(data,query)
            result="Feature: "+query+"\nObserved static names (not call paths or implementation):\n"+("\n".join(matches) if matches else "No matching symbol names. This does not establish that the feature is absent.")+"\nNext: compare controlled inputs/outputs, consult documented APIs, and verify actual behavior."
            FE.save_finding(info,"Feature investigation: "+query,result)
            return result
        self.task("Feature investigation","Analysis",work)

    def sample_experiment(self):
        if not self.require() or not self.info:return
        from tkinter.simpledialog import askstring
        a=filedialog.askopenfilename(title="Select user-created sample A / input")
        if not a:return
        b=filedialog.askopenfilename(title="Select user-created sample B / output or changed version")
        if not b:return
        note=askstring("Experiment description","What changed? E.g. rectangle speed changed or SVG exported as G-code. Use only files you may share.",parent=self)
        if note is None:return
        info=dict(self.info)
        def work():
            result=FE.compare_samples(a,b,note)
            FE.save_finding(info,"Sample experiment: "+(note[:100] or Path(a).name+" vs "+Path(b).name),result,"experiment")
            return result
        self.task("Sample experiment","Compare",work)

    def inspect_function(self):
        if not self.require() or not self.info:return
        from tkinter.simpledialog import askstring
        if not messagebox.askyesno("Authorization required","Use function-level analysis only on code you own or are authorized to inspect. The selected binary is not executed. Proceed?"):return
        feature=askstring("Feature","Name the feature under investigation:",parent=self)
        if not feature or FE.PRIVATE.search(feature):return
        proc=askstring("Exact function","Enter an exact function name or address from authorized analysis evidence:",parent=self)
        if not proc or FE.PRIVATE.search(proc) or not __import__("re").fullmatch(r"[A-Za-z0-9_.$:@?+-]{1,150}",proc):return
        p=self.path;info=dict(self.info)
        def work():
            f=E.job_dir("feature-function")
            EP.write_manifest(f,info,"function")
            result=E.run_tool(E.rea_cmd("function",p,("--procedure="+proc,"--provider","ghidra","--detail","summary","--evidence_output",str(f/"evidence.json"))),f,900)
            status=result.splitlines()[0]
            FE.save_finding(info,"Feature function investigation: "+feature,"Authorized function selected: "+proc+"\n"+status+"\nStructured observations (if successfully produced) are included separately. Verify against behavior.","function")
            return result
        self.task("Authorized function inspection","Analysis",work)

    def performance_settings(self):
        if self.busy:return
        cfg=P.load();h=P.hardware()
        w=tk.Toplevel(self);w.title("ReverseForge | Performance");w.geometry("640x600");w.configure(bg=PANEL);w.transient(self)
        self.label(w,"PERFORMANCE & RESOURCE BUDGET",16,ACC,bold=True).pack(anchor="w",padx=18,pady=(18,5))
        self.label(w,f'{h["physical"]} physical / {h["logical"]} logical CPUs | {h["total_mb"]:,} MiB RAM | {h["available_mb"]:,} MiB available',10,MUTED).pack(anchor="w",padx=18)
        form=tk.Frame(w,bg=PANEL);form.pack(fill="both",expand=True,padx=18,pady=10)
        mode=tk.StringVar(value=cfg["mode"]);values={}
        def row(label,widget):
            r=tk.Frame(form,bg=PANEL);r.pack(fill="x",pady=5)
            self.label(r,label,10).pack(side="left")
            widget(r).pack(side="right")
        row("Performance mode",lambda r:ttk.Combobox(r,textvariable=mode,values=("eco","balanced","performance","custom"),state="readonly",width=18))
        for key,label,lo,hi in [("cpu","Custom logical CPU budget",1,h["logical"]),("heap_mb","Custom Java heap (MiB)",512,max(512,h["total_mb"]//2)),("workers","Custom parallel workers",1,min(8,h["logical"])),("timeout","Native session timeout (seconds)",120,14400),("related_limit","Maximum related DLLs",1,8)]:
            v=tk.StringVar(value=str(cfg[key]));values[key]=v
            row(label,lambda r,v=v,lo=lo,hi=hi:ttk.Spinbox(r,from_=lo,to=hi,textvariable=v,width=18))
        for key,label in [("parallel","Run independent stages concurrently"),("cache","Reuse verified native analysis cache"),("related_deep","Include selected related DLL deep analysis (optional)")]:
            v=tk.BooleanVar(value=bool(cfg[key]));values[key]=v
            tk.Checkbutton(form,text=label,variable=v,bg=PANEL,fg=INK,selectcolor=BG,activebackground=PANEL,activeforeground=INK).pack(anchor="w",pady=5)
        preview=tk.Label(w,bg=CARD,fg=INK,wraplength=580,justify="left",anchor="w",padx=10,pady=10);preview.pack(fill="x",padx=18,pady=6)
        def collect():return {"mode":mode.get(),**{k:v.get() for k,v in values.items()}}
        def refresh(*_):preview.config(text=P.describe(P.budget(collect())))
        for v in [mode,*values.values()]:v.trace_add("write",refresh)
        refresh()
        def save():
            P.save(collect());w.destroy()
        tk.Button(w,text="Save performance settings",command=save,bg=ACC,fg=BG,padx=12,pady=8,relief="flat").pack(anchor="e",padx=18,pady=(4,14))

    def one_click(self):
        if not self.require() or not self.info:return
        if "Windows PE" not in self.info.get("kind",""):
            messagebox.showinfo("One-click analysis","Select a native Windows EXE or DLL. This workflow is not for APKs or firmware.");return
        deep=self.deep_auto.get()
        if deep and not messagebox.askyesno("Authorized deep analysis","Analyze procedures, direct call relationships and string references with Ghidra? Use only authorized code. This may take considerable time; the target is not executed."):
            return
        p=self.path;info=dict(self.info)
        def done(result):
            self.last_handoff=Path(result["report"])
            text="DEVELOPMENT HANDOFF SAVED\n\n"+str(self.last_handoff)+"\n\n"+"\n".join(f'{x["status"]}: {x["step"]} {x["detail"]}' for x in result["ledger"])
            self.set_text("Analysis",text)
            self.log("One-click handoff: "+str(self.last_handoff))
            self.show_auto_report(result)
        settings=P.load()
        if deep and settings.get("related_deep") and not messagebox.askyesno("Related binaries","Also deeply inspect selected neighboring DLLs? Confirm authorization for these components. This may increase total time."):
            return
        self.task("One-click development analysis","Analysis",lambda:OC.run(p,info,deep,settings),done)

    def show_auto_report(self,result):
        path=Path(result["report"])
        win=tk.Toplevel(self);win.title("ReverseForge — automatic development handoff");win.geometry("920x740");win.configure(bg=PANEL)
        self.label(win,"DEVELOPMENT HANDOFF READY",16,ACC,bold=True).pack(fill="x",padx=12,pady=(12,3))
        passed=sum(x["status"]=="PASS" for x in result["ledger"])
        self.label(win,f"{passed}/{len(result['ledger'])} stages passed. Review coverage and redact private details before sharing.",10,MUTED).pack(fill="x",padx=12,pady=4)
        frame=tk.Frame(win,bg=BG);frame.pack(fill="both",expand=True,padx=10,pady=8)
        t=tk.Text(frame,bg=BG,fg=INK,insertbackground=ACC,font=(MONO,10),wrap="word",bd=0,padx=10,pady=8)
        sy=ttk.Scrollbar(frame,command=t.yview);sy.pack(side="right",fill="y");t.configure(yscrollcommand=sy.set);t.pack(fill="both",expand=True)
        t.insert("1.0",path.read_text(encoding="utf-8"))
        bar=tk.Frame(win,bg=PANEL);bar.pack(fill="x",padx=10,pady=8)
        def copy():
            self.clipboard_clear();self.clipboard_append(t.get("1.0","end-1c"));self.update()
        def save():
            path.write_text(t.get("1.0","end-1c"),encoding="utf-8")
            messagebox.showinfo("Saved",str(path),parent=win)
        inventory=None
        try:
            summary=json.loads((path.parent/"native-summary.json").read_text(encoding="utf-8"))
            job=summary["local_job"]
            if Path(job).name==job and job not in (".",".."):
                candidate=E.WORK/job
                a=json.loads((path.parent/"artifact.json").read_text(encoding="utf-8"))
                b=json.loads((candidate/"artifact.json").read_text(encoding="utf-8"))
                if a.get("sha256") and a["sha256"]==b.get("sha256") and (candidate/"native-inventory.jsonl").is_file():
                    inventory=candidate/"native-inventory.jsonl"
        except (OSError,ValueError,KeyError,TypeError):pass
        if inventory:
            tk.Button(bar,text="Save native inventory to project",command=lambda:self.open_investigations(inventory),bg=CARD,fg=INK,padx=10,pady=7).pack(side="left",padx=4)
        for name,fn in [("Open report folder",lambda:os.startfile(path.parent)),("Save review edits",save),("Copy report",copy)]:
            tk.Button(bar,text=name,command=fn,bg=CARD,fg=INK,relief="flat",padx=10,pady=7).pack(side="right",padx=4)

    def collect_evidence(self):
        if not self.require():return
        if not self.info:return
        p=self.path;info=dict(self.info)
        self.task("Development evidence collection","Analysis",lambda:EP.collect(p,info))

    def handoff(self):
        if self.busy:
            messagebox.showinfo("Analysis running","Finish the current analysis before generating a handoff.");return
        Handoff(self)

    def report(self):
        if not self.info:
            messagebox.showinfo("Report","Load and fingerprint a file first.");return
        p=filedialog.asksaveasfilename(title="Export Markdown analysis report",defaultextension=".md",initialfile=self.path.stem+"-analysis.md",filetypes=[("Markdown","*.md"),("Text","*.txt")])
        if p:
            try:E.make_report(self.info,self.sections,p);self.log("Report saved: "+p)
            except OSError as e:messagebox.showerror("Report error",str(e))
    def close(self):
        if self.native_workspace and self.native_workspace.running:
            messagebox.showinfo("Native recording active","Finish the native recording before closing.");return
        if self.web_workspace and self.web_workspace.running:
            messagebox.showinfo("Web analysis running","Finish the web recording before closing.");return
        if self.busy:
            messagebox.showinfo("Analysis running","An analysis is active. Close after it finishes.");return
        self.destroy()

def main():
    if getattr(sys,"frozen",False):
        import ctypes;ctypes.windll.kernel32.SetDllDirectoryW(None)
    if "--investigation-smoke" in sys.argv:
        from reverseforge_app.ui import investigation_smoke
        sys.exit(investigation_smoke.run(sys.argv[sys.argv.index("--investigation-smoke")+1]))
    if "--web-smoke" in sys.argv:
        from reverseforge_app.web import web_smoke as web_smoke
        sys.exit(web_smoke.run(sys.argv[sys.argv.index("--web-smoke")+1]))
    app=Forge()
    if "--smoke" in sys.argv:
        app.update_idletasks()
        if sys.stdout:print("GUI created:",app.winfo_width(),app.winfo_height(),flush=True)
        if "--smoke-log" in sys.argv:
            Path(sys.argv[sys.argv.index("--smoke-log")+1]).write_text(f"GUI created: {app.winfo_width()} {app.winfo_height()}; version {E.VERSION}; workspace {E.WORK}",encoding="utf-8")
        app.after(300,app.destroy)
    elif len(sys.argv)>1:
        p=Path(sys.argv[1])
        if p.is_file():app.after(100,lambda:app.load(p.resolve()))
    app.mainloop()
