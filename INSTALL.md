# Installation

## Core

Windows 10/11 x64, Python 3.13 with Tcl/Tk.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe reverseforge.py
```

Double-click Launch-ReverseForge.cmd after setup. Smoke test: run reverseforge.py with --smoke using the virtual environment.

## Optional engines

Install separately from official sources. Development versions below are not necessarily latest. Verify publisher checksums where provided.

| Engine | Version | Source |
|---|---|---|
| REA | 6.10.1 | https://github.com/morluto/rea |
| Node | 24.22.1 | https://nodejs.org/ |
| Ghidra | 12.2 | https://github.com/NationalSecurityAgency/ghidra |
| Temurin JDK | 25 | https://adoptium.net/ |
| JADX | 1.5.7 | https://github.com/skylot/jadx |
| JADX MCP bridge | 0.7.1 | https://github.com/1013503897/jadx-headless-mcp |
| Apktool | 3.0.3 | https://github.com/iBotPeaches/Apktool |
| Binwalk | 3.1.0 | https://github.com/ReFirmLabs/binwalk |
| Frida | 17.29.0 | https://frida.re/ |
| ImHex | 1.38.1 | https://github.com/WerWolv/ImHex |

Install compatible Node, then REA:

```powershell
$root = Join-Path $env:LOCALAPPDATA 'REA'
New-Item -ItemType Directory -Force $root | Out-Null
npm.cmd install --global --prefix "$root\npm" rea-agents@6.10.1
```

Install Ghidra and Java per upstream docs. Place the JADX bridge and Apktool JAR in the tools folder, and unpack JADX into tools\jadx. Install frida-tools into a separate Python virtual environment. Binwalk expects WSL Ubuntu with Binwalk 3 at /usr/local/bin/binwalk, and invokes it using runuser as nobody. Follow upstream instructions.

## Configuration

Set these Windows environment variables before launch. Defaults are relative to %LOCALAPPDATA%\REA unless stated.

| Variable | Default |
|---|---|
| REVERSEFORGE_REA_HOME | %LOCALAPPDATA%\REA |
| REVERSEFORGE_NODE | node-v24.22.1-win-x64\node.exe, then PATH |
| REVERSEFORGE_REA_SCRIPT | npm\node_modules\rea-agents\scripts\rea.mjs |
| REVERSEFORGE_TOOLS | tools |
| GHIDRA_INSTALL_DIR | tools\ghidra_12.2_PUBLIC |
| JAVA_HOME | JDK root |
| REA_JADX_MCP_JAR | tools\jadx-headless-mcp-0.7.1-all.jar |
| REVERSEFORGE_JADX_JAR | tools\jadx\lib\jadx-1.5.7-all.jar |
| REVERSEFORGE_APKTOOL | tools\apktool.jar |
| REVERSEFORGE_FRIDA | frida-venv\Scripts\frida.exe |
| REVERSEFORGE_IMHEX | Program Files\ImHex\imhex-gui.exe |
| REVERSEFORGE_WORKSPACE | workspace beside source |
| REVERSEFORGE_WSL_DISTRO | Ubuntu |
| REVERSEFORGE_BINWALK | /usr/local/bin/binwalk |
| REA_GHIDRA_STARTUP_TIMEOUT_MS | 750000 |

Use Tools and Toolchain diagnostics to check availability. Clean-machine installation of all optional engines has not been fully validated. Keep workspace out of Git, review exports, and use isolation for untrusted input.
