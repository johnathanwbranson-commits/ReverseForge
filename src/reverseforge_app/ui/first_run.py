"""Local readiness wizard. No automatic installs or network calls."""
import tkinter as tk
from tkinter import ttk
import threading,queue,os
from pathlib import Path
from reverseforge_app.core import engine as E
from reverseforge_app.web import web_evidence as W
def checks():
    edge=any((Path(os.environ.get(k,"C:/Program Files"))/"Microsoft/Edge/Application/msedge.exe").is_file() for k in ("ProgramFiles(x86)","ProgramFiles","LOCALAPPDATA"))
    wabt=Path(os.environ.get("REA_WABT_BIN_DIRECTORY") or E.TOOLS/"wabt-1.0.42/bin")
    return [("Browser observation",W.browser_available() and edge,"Bundled Playwright + installed Microsoft Edge"),
        ("JavaScript syntax analysis",E.NODE.is_file() and (E.REA_SCRIPT.parent.parent/"node_modules/@babel/parser").is_dir(),"Node + REA setup"),
        ("REA artifact inspection",E.NODE.is_file() and E.REA_SCRIPT.is_file(),"Node + REA setup"),
        ("Native deep analysis",E.JAVA.is_file() and (E.GHIDRA/"support/analyzeHeadless.bat").is_file(),"Java + Ghidra"),
        ("Android analysis",E.JADX_JAR.is_file() and E.APKTOOL.is_file(),"JADX + Apktool"),
        ("WebAssembly REA provider",all((wabt/(n+".exe")).is_file() for n in ("wasm-validate","wasm-objdump","wasm2wat")),"WABT (web setup)"),
        ("Optional Frida",E.FRIDA.is_file(),"Desktop engine setup"),("Optional ImHex",E.IMHEX.is_file(),"Desktop engine setup")]
def show(app):
    w=tk.Toplevel(app);w.title("ReverseForge | Getting started");w.geometry("680x470");w.configure(bg="#121e2f");w.transient(app)
    f=tk.Frame(w,bg="#121e2f",padx=18,pady=15);f.pack(fill="both",expand=True)
    app.label(f,"GETTING STARTED",20,"#4cc9d8",bold=True).pack(anchor="w")
    app.label(f,"Choose only the external engines you need. No downloads start automatically.",10).pack(anchor="w",pady=(4,12))
    tree=ttk.Treeview(f,columns=("state","setup"),show="tree headings",height=9)
    tree.heading("#0",text="Capability");tree.heading("state",text="Readiness");tree.heading("setup",text="Requirements")
    tree.column("#0",width=205);tree.column("state",width=105);tree.column("setup",width=280);tree.pack(fill="both",expand=True)
    note=app.label(f,"Checking local file availability; not a full engine execution test.",9,"#90a6bc");note.pack(anchor="w",pady=8)
    def refresh():
        tree.delete(*tree.get_children())
        for n,ok,req in checks():tree.insert("", "end",text=n,values=("Found" if ok else "Needs setup",req))
    refresh()
    row=tk.Frame(f,bg="#121e2f");row.pack(fill="x",pady=8)
    tk.Button(row,text="Open dependency setup",command=app.dependency_setup,bg="#4cc9d8",fg="#0b1220",padx=12,pady=6).pack(side="left")
    tk.Button(row,text="Refresh",command=refresh,padx=12,pady=6).pack(side="left",padx=8)
    def done():
        try:(E.WORK/"getting-started-seen").write_text("1",encoding="utf-8")
        except OSError:pass
        w.destroy()
    tk.Button(row,text="Continue",command=done,padx=12,pady=6).pack(side="right")
    w.protocol("WM_DELETE_WINDOW",done)
    return w
