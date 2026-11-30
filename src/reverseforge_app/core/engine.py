"""ReverseForge local inspection backend. Never executes a selected artifact."""
import sys, shutil, collections, hashlib, json, math, os, pathlib, re, subprocess, tempfile, time, zipfile
from datetime import datetime
from pathlib import Path

from reverseforge_app.core import monitor as M
PACKAGE = Path(__file__).resolve().parents[1]
FROZEN = bool(getattr(sys,"frozen",False))
ROOT = Path(sys._MEIPASS) if FROZEN else PACKAGE.parents[1]
RESOURCES = ROOT if FROZEN else PACKAGE / "resources"
VERSION = (ROOT / "VERSION" if FROZEN else PACKAGE / "VERSION").read_text(encoding="ascii").strip()
def configured(key, default):
    return Path(os.environ.get(key) or default).expanduser()

REA = configured("REVERSEFORGE_REA_HOME", Path(os.environ["LOCALAPPDATA"]) / "REA")
TOOLS = configured("REVERSEFORGE_TOOLS", REA / "tools")
NODE = configured("REVERSEFORGE_NODE", REA / "node-v24.22.1-win-x64/node.exe")
if not NODE.exists() and not os.environ.get("REVERSEFORGE_NODE"):
    NODE = Path(shutil.which("node.exe") or NODE)
REA_SCRIPT = configured("REVERSEFORGE_REA_SCRIPT", REA / "npm/node_modules/rea-agents/scripts/rea.mjs")
GHIDRA = configured("GHIDRA_INSTALL_DIR", TOOLS / "ghidra_12.2_PUBLIC")
JADX_JAR = configured("REVERSEFORGE_JADX_JAR", TOOLS / "jadx/lib/jadx-1.5.7-all.jar")
JADX = JADX_JAR
APKTOOL = configured("REVERSEFORGE_APKTOOL", TOOLS / "apktool.jar")
FRIDA = configured("REVERSEFORGE_FRIDA", REA / "frida-venv/Scripts/frida.exe")
IMHEX = configured("REVERSEFORGE_IMHEX", Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "ImHex/imhex-gui.exe")
JAVA = Path(os.environ.get("JAVA_HOME", "C:/Program Files/Eclipse Adoptium/jdk-25.0.5.10002-hotspot")) / "bin/java.exe"
if not JAVA.exists():
    JAVA = next(Path("C:/Program Files/Eclipse Adoptium").glob("jdk-25*/bin/java.exe"), JAVA)
if not JAVA.exists():
    JAVA = Path(shutil.which("java.exe") or JAVA)
JADX_MCP = configured("REA_JADX_MCP_JAR", TOOLS / "jadx-headless-mcp-0.7.1-all.jar")
WSL_DISTRO = os.environ.get("REVERSEFORGE_WSL_DISTRO") or "Ubuntu"
BINWALK = os.environ.get("REVERSEFORGE_BINWALK") or "/usr/local/bin/binwalk"
WORK = configured("REVERSEFORGE_WORKSPACE", Path(os.environ["LOCALAPPDATA"]) / "ReverseForge/workspace" if FROZEN or not (ROOT / "pyproject.toml").is_file() else ROOT / "workspace")
WORK.mkdir(parents=True,exist_ok=True)
MAX_PREVIEW = 1024 * 1024
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

def environment():
    env = dict(os.environ)
    env.update(JAVA_HOME=str(JAVA.parent.parent), GHIDRA_INSTALL_DIR=str(GHIDRA),
               REA_JADX_MCP_JAR=str(JADX_MCP))
    env.setdefault("REA_GHIDRA_STARTUP_TIMEOUT_MS","750000")
    env["PATH"] = str(JAVA.parent) + os.pathsep + str(NODE.parent) + os.pathsep + env.get("PATH","")
    return env

def fingerprint(p):
    p = Path(p)
    h = hashlib.sha256()
    md = hashlib.md5(usedforsecurity=False)
    counts = collections.Counter()
    size = 0
    first = b""
    with p.open("rb") as f:
        while chunk := f.read(1024*1024):
            M.check_cancel()
            if not first: first = chunk[:4096]
            h.update(chunk); md.update(chunk); counts.update(chunk); size += len(chunk)
    ent = -sum((v/size)*math.log2(v/size) for v in counts.values()) if size else 0
    kind = identify(first, p)
    return dict(name=p.name, path=str(p), size=size, sha256=h.hexdigest(), md5=md.hexdigest(),
                entropy=round(ent,4), kind=kind, modified=datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds"),
                header=first[:32].hex(" ").upper())

def identify(b,p):
    if b.startswith(b"MZ"): return "Windows PE executable"
    if b.startswith(b"\x7fELF"): return "ELF executable"
    if b.startswith(b"dex\n"): return "Android DEX"
    if b.startswith(b"PK\x03\x04"):
        return "Android APK" if Path(p).suffix.lower()==".apk" else "ZIP archive"
    if b.startswith(b"\x1f\x8b"): return "GZIP archive"
    if b.startswith(b"\x89PNG"): return "PNG image"
    if b.startswith(b"SQLite format 3\x00"): return "SQLite database"
    if b.startswith(b"\x00asm"): return "WebAssembly"
    if b.startswith(b"\xe9"): return "Possible ESP image (verify with REA)"
    if Path(p).suffix.lower() in (".bin",".img",".rom",".fw"): return "Raw binary / firmware candidate"
    return "Unknown / generic data"

def hex_page(path, offset=0, count=4096):
    with open(path,"rb") as f:
        f.seek(offset); data=f.read(count)
    lines=[]
    for i in range(0,len(data),16):
        b=data[i:i+16]
        lines.append(f"{offset+i:08X}  {b.hex(' ').upper():47}  |"+''.join(chr(c) if 32<=c<127 else '.' for c in b)+"|")
    return "\n".join(lines)

def strings_preview(path, minlen=5, limit=3500, maxbytes=32*1024*1024):
    with open(path,"rb") as f: data=f.read(maxbytes)
    rows=[]
    for label, pattern, codec in [("ASCII", rb"[\x20-\x7e]{%d,}" % minlen,"ascii"),
                                  ("UTF16LE", rb"(?:[\x20-\x7e]\x00){%d,}" % minlen,"utf-16le")]:
        for m in re.finditer(pattern,data):
            M.check_cancel()
            rows.append((m.start(),label,m.group()[:1000].decode(codec,errors="replace")))
            if len(rows)>=limit: break
        if len(rows)>=limit: break
    rows.sort()
    return f"Scanned first {len(data):,} bytes; up to {limit} matches.\n\n"+"\n".join(f"{off:08X}  {kind:8}  {s}" for off,kind,s in rows)

def archive_inventory(path):
    if not zipfile.is_zipfile(path): return "Not a ZIP-compatible archive."
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        lines=[f"{i.file_size:12,}  {i.filename}" for i in infos[:10000]]
    return f"{len(infos):,} entries; inventory only, no extraction.\n\n"+"\n".join(lines)

def compare_files(a,b):
    a,b=Path(a),Path(b)
    changed=0; offset=0; first=None; regions=[]; active=None
    with a.open("rb") as fa,b.open("rb") as fb:
        while True:
            M.check_cancel()
            x,y=fa.read(65536),fb.read(65536)
            if not x and not y: break
            if x==y:
                if active is not None:
                    if len(regions)<100: regions.append((active,offset))
                    active=None
            else:
                for i in range(max(len(x),len(y))):
                    diff=i>=len(x) or i>=len(y) or x[i]!=y[i]
                    if diff:
                        changed+=1
                        if first is None: first=offset+i
                        if active is None: active=offset+i
                    elif active is not None:
                        if len(regions)<100: regions.append((active,offset+i))
                        active=None
            offset+=max(len(x),len(y))
    if active is not None and len(regions)<100: regions.append((active,offset))
    return "\n".join([f"LEFT   {a}",f"RIGHT  {b}",f"Different byte positions: {changed:,}",
         f"First difference: {hex(first) if first is not None else 'None'}",
         "Offset comparison, not insertion-aware. First 100 contiguous regions:",
         *[f"0x{s:X} Ã¢â‚¬â€œ 0x{e-1:X} ({e-s:,} bytes)" for s,e in regions]])

def job_dir(label):
    folder=WORK/(datetime.now().strftime("%Y%m%d-%H%M%S-%f")+"-"+label)
    folder.mkdir()
    return folder

def run_tool(args, folder, timeout=300, env_extra=None):
    env=environment();env.update(env_extra or {})
    return M.run(args,folder,timeout,env,CREATE_NO_WINDOW,MAX_PREVIEW)

def rea_cmd(command, path=None, extra=()):
    return [NODE,REA_SCRIPT,command,*([str(path)] if path else []),*extra,"--json"]

def wsl_path(p):
    p=Path(p).resolve()
    if not re.fullmatch(r"[A-Za-z]:",p.drive): raise ValueError("Binwalk needs a local Windows drive path.")
    return "/mnt/"+p.drive[0].lower()+"/"+"/".join(p.parts[1:])

def tool_inventory():
    return {"REA":NODE.exists() and REA_SCRIPT.exists(),"Ghidra":(GHIDRA/"support/analyzeHeadless.bat").exists(),
            "JADX":JADX.exists(),"Apktool":APKTOOL.exists(),"Java":JAVA.exists(),"Frida":FRIDA.exists(),
            "ImHex":IMHEX.exists(),"WSL launcher":Path("C:/Windows/System32/wsl.exe").exists()}

def make_report(info, sections, path):
    out=["# ReverseForge analysis report","",f"Generated: {datetime.now().isoformat(timespec='seconds')}",
         "","## Artifact"]
    out.extend(f"- **{k}**: {v}" for k,v in info.items())
    for k,v in sections.items():
        out.extend(["","## "+k,"",v])
    Path(path).write_text("\n".join(out),encoding="utf-8")
