"""Interactive Windows engine installer. Downloads are pinned and checked."""
import hashlib, os, pathlib, shutil, subprocess, sys, tempfile, urllib.request, zipfile, tarfile
from pathlib import Path

ROOT=Path(os.environ["LOCALAPPDATA"])/"REA"
TOOLS=ROOT/"tools"
NODE=ROOT/"node-v24.22.1-win-x64"
REA=ROOT/"npm/node_modules/rea-agents"
GHIDRA=TOOLS/"ghidra_12.2_PUBLIC"
JADX=TOOLS/"jadx"
BRIDGE=TOOLS/"jadx-headless-mcp-0.7.1-all.jar"
APK=TOOLS/"apktool.jar"
FRIDA=ROOT/"frida-venv"
IMHEX=Path(os.environ.get("ProgramFiles","C:/Program Files"))/"ImHex/imhex-gui.exe"
ARTIFACTS={
    "wabt":("https://github.com/WebAssembly/wabt/releases/download/1.0.42/wabt-1.0.42-windows-x64.tar.gz","62f1eb2b51aa57cf0f0b8ba333bf2c72a049930aa9c5de01dcad271c4fe48c88"),
    "node":("https://nodejs.org/dist/v24.22.1/node-v24.22.1-win-x64.zip","d2046d28c2c3dcd211ac5145c0bf30e2047ef9dfb306693c8c6e2eccd8b95fa5"),
    "ghidra":("https://github.com/NationalSecurityAgency/ghidra/releases/download/Ghidra_12.2_build/ghidra_12.2_PUBLIC_20261016.zip","2c2cd776db3c1f6a097ba418922378ac3649cadd5e844a6f5f088ae628a7be67"),
    "jadx":("https://github.com/skylot/jadx/releases/download/v1.5.7/jadx-1.5.7.zip","1755e4242ade71a077438723689f404079592ec7764a3a0572f98fef94ebcbf3"),
    "bridge":("https://github.com/1013503897/jadx-headless-mcp/releases/download/v0.7.1/jadx-headless-mcp-0.7.1-all.jar","6e5eacf500b64292bfb73c49797c1958f6ee44646e43e868039ae7feb573ff75"),
    "apktool":("https://github.com/iBotPeaches/Apktool/releases/download/v3.0.3/apktool_3.0.3.jar","dbf930b076c6b9be08d57c449cacefc3bdd6b71ebd59b3066fc0e1f5b14f9423"),
}
def call(args, env=None, capture=False):
    args=[str(a) for a in args]
    if not capture: print("> "+subprocess.list2cmdline(args),flush=True)
    r=subprocess.run(args,env=env,stdout=subprocess.PIPE if capture else None,stderr=subprocess.STDOUT if capture else None,check=False)
    if r.returncode:raise RuntimeError(f"Command failed (exit {r.returncode}): {args[0]}")
    return r.stdout.decode("utf-8",errors="replace").replace("\x00","").strip() if capture else ""
def version(args, expected):
    try:return expected in call(args,capture=True)
    except (OSError,RuntimeError):return False
def digest(path):
    with open(path,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def download(key, destination):
    url,sha=ARTIFACTS[key];destination=Path(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    if destination.is_file() and digest(destination)==sha:
        print("Verified cached "+destination.name);return destination
    if destination.exists():raise RuntimeError("Existing file has unexpected checksum; move it aside: "+str(destination))
    tmp=destination.with_suffix(destination.suffix+".part")
    try:
        print("Downloading "+url,flush=True)
        with urllib.request.urlopen(url,timeout=90) as r,tmp.open("wb") as f:
            size=0
            while chunk:=r.read(1024*1024):
                f.write(chunk);size+=len(chunk)
                if size%(32*1024*1024)==0:print(f"  {size//1048576} MiB",flush=True)
        if digest(tmp)!=sha:raise RuntimeError("SHA-256 verification failed")
        tmp.replace(destination);print("SHA-256 verified")
        return destination
    finally:
        if tmp.exists():tmp.unlink()
def unzip(path,dest,top=None):
    dest=Path(dest);dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():raise RuntimeError("Existing incomplete directory; move it aside: "+str(dest))
    with tempfile.TemporaryDirectory(dir=dest.parent) as td:
        stage=Path(td)
        with zipfile.ZipFile(path) as z:
            for member in z.infolist():
                name=member.filename.replace("\\","/")
                p=stage/name
                if not p.resolve().is_relative_to(stage.resolve()) or ":" in name or (member.external_attr>>16)&0o170000==0o120000:
                    raise ValueError("Unsafe ZIP member")
            z.extractall(stage)
        src=stage/top if top else stage
        if not src.is_dir():raise RuntimeError("Unexpected archive layout")
        if top:src.rename(dest)
        else:
            dest.mkdir()
            for f in src.iterdir():f.rename(dest/f.name)
def winget(id):
    exe=shutil.which("winget.exe")
    if not exe:raise RuntimeError("Install Microsoft App Installer (winget) and rerun setup.")
    call([exe,"install","--id",id,"--exact","--accept-package-agreements","--accept-source-agreements"])
def node_rea():
    if not version([NODE/"node.exe","--version"],"v24.22.1"):
        if NODE.exists():raise RuntimeError("Existing Node directory is invalid; move it aside.")
        unzip(download("node",ROOT/"node-v24.22.1-win-x64.zip"),NODE,NODE.name)
    env=dict(os.environ);env["PATH"]=str(NODE)+os.pathsep+env.get("PATH","")
    script=REA/"scripts/rea.mjs"
    if not version([NODE/"node.exe",script,"--version"],"6.10.1"):
        call([NODE/"node.exe",NODE/"node_modules/npm/bin/npm-cli.js","install","--global","--prefix",ROOT/"npm","--registry","https://registry.npmjs.org","rea-agents@6.10.1"],env)
    if not version([NODE/"node.exe",script,"--version"],"6.10.1"):raise RuntimeError("REA version check failed")
def java_path():
    paths=[]
    if os.environ.get("JAVA_HOME"):paths.append(Path(os.environ["JAVA_HOME"])/"bin/java.exe")
    paths+=list(Path("C:/Program Files/Eclipse Adoptium").glob("jdk-25*/bin/java.exe"))
    for path in paths:
        if path.is_file() and version([path,"-version"],'version "25'):return path
    return None
def java_setup():
    if not java_path():winget("EclipseAdoptium.Temurin.25.JDK")
    if not java_path():raise RuntimeError("JDK 25 not found after installation; restart setup if necessary.")
def ghidra():
    java_setup()
    if not (GHIDRA/"support/analyzeHeadless.bat").is_file():
        unzip(download("ghidra",TOOLS/"ghidra_12.2.zip"),GHIDRA,GHIDRA.name)
    if not (GHIDRA/"support/analyzeHeadless.bat").is_file():raise RuntimeError("Ghidra launcher missing")
def android():
    java_setup()
    if not (JADX/"lib/jadx-1.5.7-all.jar").is_file():
        unzip(download("jadx",TOOLS/"jadx-1.5.7.zip"),JADX)
    download("bridge",BRIDGE)
    download("apktool",APK)
    java=java_path()
    if not version([java,"-jar",APK,"--version"],"3.0.3"):raise RuntimeError("Apktool version check failed")
    if not version([java,"-cp",JADX/"lib/jadx-1.5.7-all.jar","jadx.cli.JadxCLI","--version"],"1.5.7"):raise RuntimeError("JADX version check failed")
def python_path():
    launchers=[Path(os.environ["LOCALAPPDATA"])/"Programs/Python/Python313/python.exe",Path("C:/Program Files/Python313/python.exe")]
    for p in launchers:
        if p.is_file() and version([p,"--version"],"Python 3.13"):return p
    py=shutil.which("py.exe")
    if py:
        try:
            p=Path(call([py,"-3.13","-c","import sys; print(sys.executable)"],capture=True))
            if p.is_file():return p
        except (OSError,RuntimeError):pass
    return None
def frida():
    exe=FRIDA/"Scripts/frida.exe"
    if version([exe,"--version"],"17.29.0"):return
    py=python_path()
    if not py:
        winget("Python.Python.3.13");py=python_path()
    if not py:raise RuntimeError("Python 3.13 unavailable; reopen setup after installation.")
    if not (FRIDA/"Scripts/python.exe").is_file():call([py,"-m","venv",FRIDA])
    call([FRIDA/"Scripts/python.exe","-m","pip","install","--index-url","https://pypi.org/simple","frida==17.29.0","frida-tools==14.13.2"])
    if not version([exe,"--version"],"17.29.0"):raise RuntimeError("Frida version check failed")
def imhex():
    if not IMHEX.is_file():winget("WerWolv.ImHex")
    if not IMHEX.is_file():raise RuntimeError("ImHex GUI not found at standard path.")
def binwalk():
    if version(["wsl.exe","-d","Ubuntu","-u","root","--exec","/usr/local/bin/binwalk","--version"],"3.1.0"):return
    try:call(["wsl.exe","-d","Ubuntu","-u","root","--exec","/usr/bin/true"],capture=True)
    except (OSError,RuntimeError):
        print("WSL Ubuntu is missing or not initialized. Windows may require administrator approval and a restart.")
        call(["wsl.exe","--install","-d","Ubuntu"])
        raise RuntimeError("Finish Ubuntu setup / reboot if requested, then rerun dependency setup.")
    call(["wsl.exe","-d","Ubuntu","-u","root","--exec","apt-get","update"])
    call(["wsl.exe","-d","Ubuntu","-u","root","--exec","apt-get","install","-y","--no-install-recommends","cargo","build-essential","pkg-config","libfontconfig1-dev","liblzma-dev","libssl-dev","squashfs-tools","device-tree-compiler","cpio","unzip"])
    call(["wsl.exe","-d","Ubuntu","-u","root","--exec","cargo","install","--locked","--root","/usr/local","--version","3.1.0","binwalk"])
    if not version(["wsl.exe","-d","Ubuntu","-u","root","--exec","/usr/local/bin/binwalk","--version"],"3.1.0"):raise RuntimeError("Binwalk version check failed")
def wabt():
    dest=TOOLS/"wabt-1.0.42"
    def ready(b):return all(version([b/(n+".exe"),"--version"],"1.0.42") for n in ("wasm-validate","wasm-objdump","wasm2wat"))
    if ready(dest/"bin"):return
    if dest.exists():raise RuntimeError("Existing incomplete WABT directory; move it aside before retrying.")
    arc=download("wabt",TOOLS/"wabt-1.0.42-windows-x64.tar.gz")
    with tempfile.TemporaryDirectory(dir=TOOLS) as td:
        stage=Path(td)
        with tarfile.open(arc,"r:gz") as t:t.extractall(stage,filter="data")
        matches=list(stage.rglob("wasm-validate.exe"))
        if len(matches)!=1 or not ready(matches[0].parent):raise RuntimeError("Unexpected WABT layout or version")
        matches[0].parent.parent.rename(dest)
def status():
    checks=[
      ("WABT",lambda:all((TOOLS/"wabt-1.0.42/bin"/(n+".exe")).is_file() for n in ("wasm-validate","wasm-objdump","wasm2wat"))),
      ("Babel parser",lambda:(REA/"node_modules/@babel/parser").is_dir()),
      ("Node",lambda:version([NODE/"node.exe","--version"],"v24.22.1")),
      ("REA",lambda:version([NODE/"node.exe",REA/"scripts/rea.mjs","--version"],"6.10.1")),
      ("JDK 25",lambda:bool(java_path())),
      ("Ghidra",lambda:(GHIDRA/"support/analyzeHeadless.bat").is_file()),
      ("JADX",lambda:(JADX/"lib/jadx-1.5.7-all.jar").is_file()),
      ("JADX bridge",lambda:BRIDGE.is_file()),
      ("Apktool",lambda:APK.is_file()),
      ("Frida",lambda:version([FRIDA/"Scripts/frida.exe","--version"],"17.29.0")),
      ("ImHex",lambda:IMHEX.is_file()),
      ("Binwalk",lambda:version(["wsl.exe","-d","Ubuntu","-u","root","--exec","/usr/local/bin/binwalk","--version"],"3.1.0")),
    ]
    for name,fn in checks:
        try:ok=fn()
        except Exception:ok=False
        print(f"{name:16} {'READY / FOUND' if ok else 'MISSING / CHECK'}")
def main():
    if getattr(sys,"frozen",False):
        import ctypes;ctypes.windll.kernel32.SetDllDirectoryW(None)
    VERSION=(Path(sys._MEIPASS)/'VERSION' if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]/'VERSION').read_text(encoding='ascii').strip()
    print("ReverseForge Dependency Setup "+VERSION+"\nEngine location:",ROOT)
    if "--check" in sys.argv:status();return 0
    print("\nSeparate third-party tools, subject to their own licenses. Downloads can be large.")
    print("1. REA + Node (recommended for one-click analysis)")
    print("2. REA + Ghidra + Android + Frida + ImHex")
    print("3. All of the above + Binwalk / Ubuntu WSL (system changes, possible reboot)")
    print("4. Check existing dependencies only")
    print("5. Web analysis engines (Node / REA / WABT; Microsoft Edge required)")
    print("0. Exit")
    choice=input("Choose setup [1/2/3/4/0]: ").strip()
    if choice=="4":status();return 0
    if choice not in ("1","2","3","5"):return 0
    if input("Proceed with selected downloads and installations? [y/N]: ").strip().lower()!="y":return 0
    ROOT.mkdir(parents=True,exist_ok=True);TOOLS.mkdir(exist_ok=True)
    jobs=[("REA + Node",node_rea)]
    if choice=="5":jobs.append(("WABT",wabt))
    if choice in ("2","3"):jobs += [("Ghidra + Java",ghidra),("Android tools",android),("Frida",frida),("ImHex",imhex)]
    if choice=="3":jobs.append(("Binwalk / WSL",binwalk))
    failures=[]
    for name,fn in jobs:
        print("\n--- "+name+" ---",flush=True)
        try:fn();print("Completed: "+name,flush=True)
        except (Exception,KeyboardInterrupt) as ex:
            failures.append(name+": "+str(ex));print("INCOMPLETE: "+failures[-1],flush=True)
            if isinstance(ex,KeyboardInterrupt):break
    print("\nDependency status:");status()
    if failures:print("\nNeeds attention:\n"+"\n".join(failures))
    print("Restart ReverseForge to refresh tool paths. Rerun this utility to complete missing steps.")
    input("Press Enter to close...")
    return 1 if failures else 0
if __name__=="__main__":sys.exit(main())
