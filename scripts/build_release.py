"""Run with the project's Python virtual environment on Windows."""
import importlib.metadata as meta
import os, shutil, subprocess, sys
from pathlib import Path
from windows_signing import WindowsSigner
ROOT=Path(__file__).resolve().parents[1]
PACKAGE=ROOT/'src/reverseforge_app'
VERSION=(PACKAGE/'VERSION').read_text(encoding='ascii').strip()
RES=PACKAGE/'resources'
OUTPUT=Path(os.environ.get("REVERSEFORGE_RELEASE_DIR",str(ROOT/"release"))).resolve()
os.chdir(ROOT)
def run(*args):
    subprocess.run([str(x) for x in args],check=True)
def notices():
    dest=ROOT/"third-party-notices";dest.mkdir(exist_ok=True)
    base=Path(sys.base_prefix)
    for name in ("LICENSE.txt","LICENSE"):
        p=base/name
        if p.is_file():shutil.copy2(p,dest/"Python-LICENSE.txt");break
    else:raise RuntimeError("Python license not found")
    for name in ("psutil","pefile","pyinstaller","playwright","pillow","greenlet"):
        found=False
        for f in meta.files(name) or []:
            if "license" in f.name.lower() or "copying" in f.name.lower():
                p=Path(meta.distribution(name).locate_file(f))
                if p.is_file():
                    shutil.copy2(p,dest/(name+"-"+str(f).replace("/","_").replace("\\","_")));found=True
        if not found:raise RuntimeError("License not found: "+name)
    tcl=base/"tcl"
    for p in tcl.rglob("license.terms"):
        shutil.copy2(p,dest/(p.parent.name+"-license.terms"))
    (dest/"README.txt").write_text("ReverseForge uses the separately licensed Python runtime, Tcl/Tk, psutil, pefile, Playwright (including its bundled Node driver and notices), Pillow, greenlet and PyInstaller bootloader. See the accompanying notices. Analysis engines are downloaded separately, not bundled; their upstream terms apply.\n",encoding="utf-8")
def desktop():
    notices()
    run(sys.executable,"-m","PyInstaller","--noconfirm","--clean","--onedir","--windowed","--name","ReverseForge","--paths",ROOT/"src","--icon",RES/"reverseforge.ico","--add-data",str(RES/"reverseforge.ico")+";.","--add-data",str(RES/"ReverseForgeInventory.java")+";.","--add-data",str(RES/"web_ast.cjs")+";.","--add-data",str(PACKAGE/"VERSION")+";.","--collect-all","playwright","reverseforge.py")
def main():
    if "--desktop-only" in sys.argv:
        desktop();return
    signer=WindowsSigner.from_environment()
    OUTPUT.mkdir(parents=True,exist_ok=True)
    installer=OUTPUT/f"ReverseForge-Setup-{VERSION}-x64.exe"
    if installer.exists():raise RuntimeError("Installer already exists; choose a fresh REVERSEFORGE_RELEASE_DIR or bump VERSION")
    if "--installer-only" not in sys.argv:desktop()
    if not (ROOT/"dist/ReverseForge/_internal/VERSION").is_file() or (ROOT/"dist/ReverseForge/_internal/VERSION").read_text(encoding="ascii").strip()!=VERSION:
        raise RuntimeError("Desktop build missing or version mismatch")
    run(sys.executable,"-m","PyInstaller","--noconfirm","--clean","--onedir","--console","--name","DependencySetup","--paths",ROOT/"src","--icon",RES/"reverseforge.ico","--add-data",str(PACKAGE/"VERSION")+";.","setup_dependencies.py")
    if signer:
        for bundle in ("ReverseForge","DependencySetup"):
            signer.sign(ROOT/"dist"/bundle/(bundle+".exe"))
    candidates=[Path(os.environ["LOCALAPPDATA"])/"Programs/Inno Setup 6/ISCC.exe",Path("C:/Program Files (x86)/Inno Setup 6/ISCC.exe"),Path("C:/Program Files/Inno Setup 6/ISCC.exe")]
    iscc=next((p for p in candidates if p.is_file()),None)
    if not iscc:raise RuntimeError("Install Inno Setup 6")
    signing_flags=signer.inno_options() if signer else ()
    run(iscc,*signing_flags,"/O"+str(OUTPUT),"/DAppVersion="+VERSION,"/DProjectRoot="+str(ROOT),ROOT/"packaging/windows/ReverseForge.iss")
    if signer:signer.verify(installer)
    print("Installer built:",installer)
if __name__=="__main__":main()
