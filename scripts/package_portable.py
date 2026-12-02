from pathlib import Path
import os,zipfile,hashlib

def main():
    root=Path(__file__).resolve().parents[1]
    version=(root/'src/reverseforge_app/VERSION').read_text(encoding='ascii').strip()
    output=Path(os.environ.get("REVERSEFORGE_RELEASE_DIR",str(root/"release"))).resolve()
    installer=output/f"ReverseForge-Setup-{version}-x64.exe"
    dest=output/f"ReverseForge-Portable-{version}-x64.zip"
    if dest.exists():raise RuntimeError("Portable archive already exists; choose a fresh output folder")
    if not installer.is_file():raise RuntimeError("Build installer before portable package")
    for bundle in ("ReverseForge","DependencySetup"):
        p=root/"dist"/bundle/"_internal/VERSION"
        if p.read_text(encoding="ascii").strip()!=version:raise RuntimeError("Bundled version mismatch: "+bundle)
    with zipfile.ZipFile(dest,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
     for dirname,target in [("dist/ReverseForge","ReverseForge"),("dist/DependencySetup","ReverseForge/DependencySetup"),("third-party-notices","ReverseForge/third-party-notices")]:
      folder=root/dirname
      for p in folder.rglob("*"):
       if p.is_file():z.write(p,target+"/"+p.relative_to(folder).as_posix())
     for name in ("README.md","LICENSE","USER_MANUAL.md","INSTALL.md","WEB_ANALYSIS.md","CHANGELOG.md"):
      z.write(root/name,"ReverseForge/"+name)
     z.write(root/"docs/investigation-projects.md","ReverseForge/INVESTIGATION_PROJECTS.md")
     z.writestr("ReverseForge/Launch-Portable.cmd",'@echo off\r\nset "REVERSEFORGE_WORKSPACE=%~dp0workspace"\r\nstart "" "%~dp0ReverseForge.exe"\r\n')
     z.writestr("ReverseForge/PORTABLE.txt","Extract the entire ZIP to a writable folder. Run Launch-Portable.cmd to keep reports, settings and caches inside that folder. Launching ReverseForge.exe directly uses the normal user workspace. Run DependencySetup/DependencySetup.exe to configure external engines separately. The portable edition does not make Java, REA, Ghidra or WSL portable. Do not move reports containing sensitive data to shared drives.")
    with zipfile.ZipFile(dest) as z:
     assert z.testzip() is None
     assert "ReverseForge/ReverseForge.exe" in z.namelist()
     assert "ReverseForge/_internal/ReverseForgeInventory.java" in z.namelist()
     assert "ReverseForge/_internal/web_ast.cjs" in z.namelist()
     assert "ReverseForge/DependencySetup/DependencySetup.exe" in z.namelist()
     assert not any("/workspace/" in x for x in z.namelist())
     print("Portable archive verified",len(z.namelist()),"entries",dest.stat().st_size)

    def digest(path):
        with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
    (output/"SHA256SUMS.txt").write_text("".join(f"{digest(p)}  {p.name}\n" for p in (installer,dest)),encoding="ascii")
if __name__=="__main__":main()
