"""Run with the project's Python virtual environment on Windows."""
import importlib.metadata as meta
import os, shutil, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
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
def main():
    notices()
    run(sys.executable,"-m","PyInstaller","--noconfirm","--clean","--onedir","--windowed","--name","ReverseForge","--icon","reverseforge.ico","--add-data","reverseforge.ico;.","--add-data","ReverseForgeInventory.java;.","--add-data","web_ast.cjs;.","--collect-all","playwright","reverseforge.py")
    run(sys.executable,"-m","PyInstaller","--noconfirm","--clean","--onedir","--console","--name","DependencySetup","--icon","reverseforge.ico","setup_dependencies.py")
    candidates=[Path(os.environ["LOCALAPPDATA"])/"Programs/Inno Setup 6/ISCC.exe",Path("C:/Program Files (x86)/Inno Setup 6/ISCC.exe"),Path("C:/Program Files/Inno Setup 6/ISCC.exe")]
    iscc=next((p for p in candidates if p.is_file()),None)
    if not iscc:raise RuntimeError("Install Inno Setup 6")
    run(iscc,"ReverseForge.iss")
    print("Installer built:",ROOT/"release/ReverseForge-Setup-0.10.0-x64.exe")
if __name__=="__main__":main()
