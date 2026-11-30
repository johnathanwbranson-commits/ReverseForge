from pathlib import Path
import shutil,zipfile,hashlib
root=Path.cwd()
dest=root/"release"/"ReverseForge-Portable-0.10.0-x64.zip"
with zipfile.ZipFile(dest,"w",zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for dirname,target in [("dist/ReverseForge","ReverseForge"),("dist/DependencySetup","ReverseForge/DependencySetup"),("third-party-notices","ReverseForge/third-party-notices")]:
  folder=root/dirname
  for p in folder.rglob("*"):
   if p.is_file():z.write(p,target+"/"+p.relative_to(folder).as_posix())
 for name in ("README.md","LICENSE","USER_MANUAL.md","INSTALL.md","WEB_ANALYSIS.md","CHANGELOG.md"):
  z.write(root/name,"ReverseForge/"+name)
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
for p in [root/"release"/"ReverseForge-Setup-0.10.0-x64.exe",dest]:
 print(p.name,hashlib.file_digest(p.open("rb"),"sha256").hexdigest())
