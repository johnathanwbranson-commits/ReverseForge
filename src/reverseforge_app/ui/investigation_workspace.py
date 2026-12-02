"""Persistent investigation and evidence explorer."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from pathlib import Path
import json
from reverseforge_app.core import investigations as J

BG="#0b1220";PANEL="#121e2f";CARD="#19283c";INK="#e3edf8";ACC="#4cc9d8";MUTED="#90a6bc"
class InvestigationWorkspace(tk.Toplevel):
    def __init__(self,app,source=None):
        super().__init__(app);self.app=app;self.store=J.Store();self.pid=None;self.rid=None;self.graph=None;self.pending=Path(source) if source else None
        self.project_rows=[];self.run_rows=[];self.node_ids={};self.selected=None
        self.title("ReverseForge | Investigation projects — v0.11 preview");self.geometry("1240x820");self.minsize(940,640);self.configure(bg=BG)
        self.protocol("WM_DELETE_WINDOW",self.close)
        head=tk.Frame(self,bg=PANEL,padx=16,pady=12);head.pack(fill="x")
        app.label(head,"INVESTIGATION PROJECTS",20,ACC,bold=True).pack(anchor="w")
        app.label(head,"Local evidence library / Architecture explorer / Run comparison",10,MUTED).pack(anchor="w")
        self.banner=app.label(head,"Select or create a project. Evidence remains local.",10,MUTED);self.banner.pack(anchor="w",pady=(6,0))
        body=ttk.Panedwindow(self,orient="horizontal");body.pack(fill="both",expand=True,padx=12,pady=10)
        left=tk.Frame(body,bg=PANEL,padx=10,pady=8,width=270);body.add(left,weight=1)
        app.label(left,"PROJECTS",11,ACC,bold=True).pack(anchor="w")
        self.projects=tk.Listbox(left,bg=BG,fg=INK,selectbackground=CARD,height=6,exportselection=False);self.projects.pack(fill="x",pady=5);self.projects.bind("<<ListboxSelect>>",self.pick_project)
        tk.Button(left,text="New project",command=self.create).pack(fill="x",pady=3)
        app.label(left,"SAVED RUNS",11,ACC,bold=True).pack(anchor="w",pady=(14,0))
        self.runs_box=tk.Listbox(left,bg=BG,fg=INK,selectbackground=CARD,height=9,exportselection=False,selectmode="extended");self.runs_box.pack(fill="both",expand=True,pady=5);self.runs_box.bind("<<ListboxSelect>>",self.pick_run)
        for t,fn in [("Import evidence file / ZIP",self.choose),("Add current analysis",self.attach_pending),("Compare two selected runs",self.compare),("Open project folder",self.open_folder)]:
            tk.Button(left,text=t,command=fn).pack(fill="x",pady=3)
        app.label(left,"No automatic source or authorization reuse.",9,MUTED).pack(anchor="w",pady=6)
        right=tk.Frame(body,bg=PANEL,padx=8,pady=6);body.add(right,weight=4)
        self.tabs=ttk.Notebook(right);self.tabs.pack(fill="both",expand=True)
        explorer=tk.Frame(self.tabs,bg=PANEL);self.tabs.add(explorer,text="Architecture explorer")
        toolbar=tk.Frame(explorer,bg=PANEL,padx=8,pady=8);toolbar.pack(fill="x")
        self.query=tk.StringVar();self.group=tk.StringVar(value="All groups")
        ttk.Entry(toolbar,textvariable=self.query).pack(side="left",fill="x",expand=True,padx=(0,6))
        self.groups=ttk.Combobox(toolbar,textvariable=self.group,values=("All groups",),state="readonly",width=29);self.groups.pack(side="left",padx=3)
        ttk.Button(toolbar,text="Search",command=self.search).pack(side="left",padx=3)
        self.query.trace_add("write",lambda *_:self.search());self.groups.bind("<<ComboboxSelected>>",lambda _:self.search())
        self.counts=app.label(explorer,"No run selected",10,MUTED);self.counts.pack(anchor="w",padx=8)
        split=ttk.Panedwindow(explorer,orient="vertical");split.pack(fill="both",expand=True,padx=8,pady=5)
        table=tk.Frame(split,bg=PANEL);split.add(table,weight=2)
        self.tree=ttk.Treeview(table,columns=("name","group","in","out"),show="headings",height=10)
        for key,name,width in [("name","Function / scope",175),("group","Evidence category",225),("in","In",48),("out","Out",48)]:
            self.tree.heading(key,text=name);self.tree.column(key,width=width,stretch=key in ("name","group"))
        sc=ttk.Scrollbar(table,command=self.tree.yview);sc.pack(side="right",fill="y");self.tree.configure(yscrollcommand=sc.set);self.tree.pack(fill="both",expand=True);self.tree.bind("<<TreeviewSelect>>",self.pick_node)
        lower=tk.Frame(split,bg=BG);split.add(lower,weight=3)
        self.graph_label=app.label(lower,"Choose a function to explore direct relationships",10,ACC,bold=True);self.graph_label.pack(anchor="w",padx=8,pady=5)
        self.canvas=tk.Canvas(lower,bg=BG,highlightthickness=0,height=270);self.canvas.pack(fill="both",expand=True);self.canvas.bind("<Configure>",lambda _:self.draw())
        self.detail=app.label(lower,"",9,MUTED);self.detail.config(wraplength=680,justify="left");self.detail.pack(anchor="w",padx=8,pady=6)
        self.feature_text=self.text_tab("Features & evidence")
        self.coverage_text=self.text_tab("Coverage & comparison")
        action=tk.Frame(self.tabs,bg=PANEL);self.tabs.add(action,text="Action-to-function evidence")
        app.label(action,"Select an action window; top 20 ranked retained candidates. Double-click to navigate.",10,MUTED).pack(anchor="w",padx=8,pady=8)
        action_body=ttk.Panedwindow(action,orient="vertical");action_body.pack(fill="both",expand=True,padx=8,pady=4)
        upper=tk.Frame(action_body,bg=PANEL);action_body.add(upper,weight=1)
        self.action_list=ttk.Treeview(upper,columns=("outcome","matches"),show="headings",height=7)
        self.action_list.heading("outcome",text="Observed group / outcome");self.action_list.heading("matches",text="Linked functions");self.action_list.column("matches",width=120,stretch=False)
        sc=ttk.Scrollbar(upper,command=self.action_list.yview);sc.pack(side="right",fill="y");self.action_list.config(yscrollcommand=sc.set);self.action_list.pack(fill="both",expand=True)
        self.action_list.bind("<<TreeviewSelect>>",self.pick_action)
        bottom=tk.Frame(action_body,bg=PANEL);action_body.add(bottom,weight=2)
        self.action_functions=ttk.Treeview(bottom,columns=("function","role","calls","idle","rank"),show="headings",height=8)
        for key,title,width in [("function","Function ID",125),("role","Semantic clue",220),("calls","Calls in sample",95),("idle","Also seen idle",95),("rank","Rank score",75)]:
            self.action_functions.heading(key,text=title);self.action_functions.column(key,width=width,stretch=key=="role")
        sc=ttk.Scrollbar(bottom,command=self.action_functions.yview);sc.pack(side="right",fill="y");self.action_functions.config(yscrollcommand=sc.set);self.action_functions.pack(fill="both",expand=True)
        self.action_functions.bind("<Double-1>",self.open_action_function)
        ttk.Button(action,text="Explore selected function",command=self.open_action_function).pack(anchor="e",padx=8,pady=6)
        self.action_note=app.label(action,"Windows show temporal association only; background work may also execute.",9,MUTED);self.action_note.config(wraplength=700,justify="left");self.action_note.pack(anchor="w",padx=8,pady=(0,8))
        relation=tk.Frame(self.tabs,bg=PANEL);self.tabs.add(relation,text="Relationship intelligence")
        app.label(relation,"Subsystem candidates | direct anchors | bounded paths",11,ACC,bold=True).pack(anchor="w",padx=8,pady=8)
        controls=tk.Frame(relation,bg=PANEL);controls.pack(fill="x",padx=8)
        ttk.Button(controls,text="Inspect selected function / 3-hop paths",command=self.show_relationship).pack(side="left")
        ttk.Button(controls,text="Export relationship JSON",command=self.export_relationship).pack(side="left",padx=8)
        self.relation_text=tk.Text(relation,bg=BG,fg=INK,wrap="word",font=("Consolas",10),state="disabled")
        scroll=ttk.Scrollbar(relation,command=self.relation_text.yview);scroll.pack(side="right",fill="y");self.relation_text.config(yscrollcommand=scroll.set);self.relation_text.pack(fill="both",expand=True,padx=8,pady=8)
        notes=tk.Frame(self.tabs,bg=PANEL);self.tabs.add(notes,text="Project notes")
        app.label(notes,"Local notes (not automatically exported)",10,MUTED).pack(anchor="w",pady=6,padx=8)
        self.notes_box=tk.Text(notes,bg=BG,fg=INK,wrap="word",insertbackground=INK);self.notes_box.pack(fill="both",expand=True,padx=8,pady=6)
        ttk.Button(notes,text="Save project notes",command=self.save_notes).pack(anchor="e",padx=8,pady=8)
        self.refresh_projects()
        if self.pending:self.banner.config(text="Completed analysis ready. Create/select a project, then Add current analysis.")
    def text_tab(self,title):
        tab=tk.Frame(self.tabs,bg=PANEL);self.tabs.add(tab,text=title)
        t=tk.Text(tab,bg=BG,fg=INK,wrap="word",font=("Consolas",10),padx=12,pady=12,state="disabled")
        s=ttk.Scrollbar(tab,command=t.yview);s.pack(side="right",fill="y");t.config(yscrollcommand=s.set);t.pack(fill="both",expand=True)
        return t
    def set_text(self,t,s):
        t.config(state="normal");t.delete("1.0","end");t.insert("1.0",s);t.config(state="disabled")
    def error(self,exc):messagebox.showerror("Investigation",str(exc),parent=self)
    def refresh_projects(self,select=None):
        self.project_rows=self.store.list();self.projects.delete(0,"end")
        for i,p in enumerate(self.project_rows):
            self.projects.insert("end",p["name"])
            if p["id"]==select:self.projects.selection_set(i)
        if select:self.pick_project()
    def create(self):
        name=simpledialog.askstring("New investigation","Project name (local only):",parent=self)
        if name is None:return
        try:self.refresh_projects(self.store.create(name))
        except Exception as e:self.error(e)
    def pick_project(self,event=None):
        idx=self.projects.curselection()
        if not idx:return
        self.pid=self.project_rows[idx[0]]["id"];self.rid=None;self.graph=None;self.selected=None
        try:
            d=self.store.metadata(self.pid);self.notes_box.delete("1.0","end");self.notes_box.insert("1.0",d.get("notes",""))
            self.refresh_runs();self.search();self.draw();self.refresh_actions();self.show_relationship();self.set_text(self.feature_text,"Select a saved run.");self.set_text(self.coverage_text,"Select a saved run.")
            self.banner.config(text=d["name"]+" | Local project")
        except Exception as e:self.error(e)
    def refresh_runs(self,select=None):
        self.run_rows=self.store.runs(self.pid);self.runs_box.delete(0,"end")
        for i,r in enumerate(self.run_rows):
            self.runs_box.insert("end",r["created"][:16].replace("T"," ")+" | "+r["title"])
            if r["id"]==select:self.runs_box.selection_set(i)
        if select:self.pick_run()
    def save_notes(self):
        if not self.pid:return
        try:self.store.notes(self.pid,self.notes_box.get("1.0","end-1c"));self.banner.config(text="Notes saved locally")
        except Exception as e:self.error(e)
    def open_folder(self):
        if self.pid:
            import os
            os.startfile(self.store.project(self.pid))
    def choose(self):
        path=filedialog.askopenfilename(parent=self,filetypes=[("ReverseForge evidence","*.json *.jsonl *.zip"),("All files","*.*")])
        if path:self.attach(Path(path))
    def attach_pending(self):
        if self.pending:self.attach(self.pending)
        else:messagebox.showinfo("Analysis","Finish a web analysis and choose Save to investigation, or import a saved evidence file.",parent=self)
    def attach(self,path):
        if not self.pid:messagebox.showinfo("Project required","Select or create an investigation project first.",parent=self);return
        if not messagebox.askyesno("Import local evidence","Copy this structured evidence into the local project? Imported files may contain sensitive information. Use only authorized evidence. No code is executed or uploaded.",parent=self):return
        title=simpledialog.askstring("Run label","Name this evidence session:",initialvalue=path.parent.name if path.name=="evidence.json" else path.stem,parent=self)
        if title is None:return
        try:
            rid,new=self.store.attach(self.pid,path,title);self.refresh_runs(rid);self.banner.config(text="Evidence copied and verified" if new else "Identical evidence already saved")
        except Exception as e:self.error(e)
    def pick_run(self,event=None):
        if not self.pid:return
        sel=self.runs_box.curselection()
        if len(sel)!=1:return
        try:
            self.rid=self.run_rows[sel[0]]["id"];r,self.graph=self.store.load(self.pid,self.rid);self.selected=None
            groups=sorted({x["group"] for x in self.graph.nodes.values()});self.groups.config(values=["All groups"]+groups);self.group.set("All groups");self.query.set("")
            self.search();self.draw();self.refresh_actions();self.detail.config(text="");self.show_relationship()
            g=self.graph;lines=["FEATURE EVIDENCE — candidate claims only",""]
            for f in g.features:
                lines.extend([f["name"]+" | "+f["confidence"],"Route: "+f["route"],f["evidence"],"Validation: "+f["validation"]])
                for i in f["groups"]:
                    x=g.behaviors[i-1];lines.append(f"  Group {i}: {x['outcome']} | {x['tool']} | {x['route']}")
                    if x.get('functions'):lines.append('    Observed window candidates: '+', '.join(x['functions'][:20]))
                lines.append("")
            self.set_text(self.feature_text,"\n".join(lines) if g.features else "No structured feature candidates in this run.")
            self.set_text(self.coverage_text,"Integrity verified: "+r["sha256"]+"\n\n"+json.dumps(g.summary(),indent=2)+"\n\n"+"\n".join(x["status"]+" | "+x["stage"]+" | "+x["detail"] for x in g.coverage)+"\n\n"+("Web edges are name-match candidates, not resolved calls." if g.kind=="web" else "Native edges are static direct references, not executed calls."))
        except Exception as e:self.graph=None;self.search();self.draw();self.refresh_actions();self.error(e)
    def refresh_actions(self):
        self.action_list.delete(*self.action_list.get_children());self.action_functions.delete(*self.action_functions.get_children())
        if not self.graph:return
        for row in self.graph.behaviors:
            refs=row.get("ranked_functions",row.get("function_observations",[]))
            self.action_list.insert("","end",iid=str(row["id"]),values=(str(row["id"])+". "+row["outcome"],len(refs)))
    def pick_action(self,event=None):
        self.action_functions.delete(*self.action_functions.get_children())
        selected=self.action_list.selection()
        if not selected or not self.graph:return
        row=self.graph.behaviors[int(selected[0])-1]
        for obs in row.get("ranked_functions",row.get("function_observations",[])):
            key=obs["id"]
            if key not in self.graph.nodes or self.action_functions.exists(key):continue
            node=self.graph.nodes[key]
            rr=self.graph.intelligence()["functions"].get(key,{})
            category=rr.get("category",node["group"])+" (related)" if rr.get("basis")=="relationship candidate" else node["group"]
            self.action_functions.insert("","end",iid=key,values=(key,category,obs.get("calls_in_sample"),"Yes" if obs["also_seen_idle"] else "Not sampled",obs.get("rank_score","")))
    def open_action_function(self,event=None):
        selected=self.action_functions.selection()
        if not selected or not self.graph:return
        self.tabs.select(0);self.navigate(selected[0])
    def search(self):
        self.tree.delete(*self.tree.get_children());self.node_ids={}
        if self.graph is None:self.counts.config(text="No run selected");return
        g=self.graph;rows=g.search(self.query.get(),self.group.get())
        for i,n in enumerate(rows):
            k=n["id"];iid=str(i);self.node_ids[iid]=k
            rr=g.intelligence()["functions"].get(k,{})
            category=rr.get("category","")+" (related)" if rr.get("basis")=="relationship candidate" else n["group"]
            self.tree.insert("","end",iid=iid,values=(n["name"]+" ["+k+"]",category,len(g.incoming[k]),len(g.outgoing[k])))
        self.counts.config(text=f"{len(g.nodes):,} nodes | {len(g.edges):,} relationships | {len(rows):,} shown (max 1,000)"+(" | partial / bounded" if g.partial or g.capped else ""))
    def pick_node(self,event=None):
        sel=self.tree.selection()
        if sel and sel[0] in self.node_ids:self.navigate(self.node_ids[sel[0]])
    def navigate(self,k):
        if not self.graph or k not in self.graph.nodes:return
        self.selected=k;n=self.graph.nodes[k]
        self.detail.config(text=n["group"]+" | "+n["detail"]+" | Source: "+n["source"])
        self.draw();self.show_relationship()
    def draw(self):
        c=self.canvas;c.delete("all")
        if not self.graph or not self.selected:
            self.graph_label.config(text="Choose a function to explore direct relationships");return
        g=self.graph;k=self.selected;n=g.nodes[k];a,b=g.neighbors(k,8)
        self.graph_label.config(text=n["name"]+" | "+str(len(g.incoming[k]))+" incoming / "+str(len(g.outgoing[k]))+" outgoing — click a node to navigate")
        w=max(c.winfo_width(),420);h=max(c.winfo_height(),180);x0=w/2;y0=h/2
        width=min(145,w*.23);height=24
        def box(key,x,y,color):
            node=g.nodes[key];tag="node"+str(len(c.find_all()))
            c.create_rectangle(x-width/2,y-height/2,x+width/2,y+height/2,fill=color,outline=ACC,tags=tag)
            text=node["name"][:20]
            c.create_text(x,y,text=text,fill=INK,font=("Segoe UI",9),tags=tag)
            c.tag_bind(tag,"<Button-1>",lambda _,v=key:self.navigate(v))
        for side,keys,x in (("in",a,width/2+12),("out",b,w-width/2-12)):
            for i,key in enumerate(keys):
                y=(i+1)*h/(len(keys)+1)
                if side=="in":c.create_line(x+width/2,y,x0-width/2,y0,fill=MUTED,arrow="last")
                else:c.create_line(x0+width/2,y0,x-width/2,y,fill=MUTED,arrow="last")
                box(key,x,y,CARD)
        box(k,x0,y0,"#23506a")
    def show_relationship(self):
        if not self.graph:self.set_text(self.relation_text,"Select a saved run.");return
        from reverseforge_app.core import relationship_intelligence as RI
        r=self.graph.intelligence()
        lines=[r["limits"],"",f"Direct: {r['direct']} | Relationship candidates: {r['inferred']} | Unresolved: {r['unresolved']} | Utility/hub candidates: {r['hub_candidates']}", "", "Category groupings (not verified module boundaries):"]
        for x in r["clusters"]:
            lines.append(x["category"]+" | "+str(x["members"])+" members")
            lines.append("  Ranked leads: "+", ".join(v["id"]+" ("+v["basis"]+")" for v in x["ranked_candidates"][:5]))
        if self.selected:
            lines.extend(["","Selected function: "+self.selected,json.dumps(r["functions"].get(self.selected,{}),indent=2),"","Bounded static relationship paths (direction relative to selected function):"])
            lines.extend(x["direction"]+" "+str(x["distance"])+" hops: "+" > ".join(x["path"]) for x in RI.trace(self.graph,self.selected))
        self.set_text(self.relation_text,"\n".join(lines))
    def export_relationship(self):
        if not self.graph:return
        path=filedialog.asksaveasfilename(parent=self,defaultextension=".json",initialfile="relationship-intelligence.json",filetypes=[("JSON","*.json")])
        if path:
            try:J.atomic(Path(path),self.graph.intelligence());self.banner.config(text="Relationship candidates exported locally")
            except Exception as e:self.error(e)
    def compare(self):
        sel=self.runs_box.curselection()
        if len(sel)!=2:messagebox.showinfo("Run comparison","Select exactly two saved runs using Ctrl-click.",parent=self);return
        try:
            r=self.store.compare(self.pid,self.run_rows[sel[1]]["id"],self.run_rows[sel[0]]["id"])
            self.set_text(self.coverage_text,"RUN COMPARISON\n\n"+json.dumps(r,indent=2));self.tabs.select(2)
        except Exception as e:self.error(e)
    def close(self):
        self.app.investigation_workspace=None;self.destroy()
