# Installation

## Packaged Windows installation

Download the x64 EXE from GitHub Releases and compare its SHA-256 with the release checksum. The installer is unsigned; no signing certificate is bundled. It installs per-user, includes Python and the core libraries, and offers a console-based Dependency Setup utility. Choose 1 for Node/REA, 2 for the desktop engines, 3 for all desktop engines plus Ubuntu WSL/Binwalk, or 5 for web analysis engines (Node/REA/WABT). The first-run readiness wizard lists available capabilities and links to setup. Confirm before downloads. Winget, internet access, adequate disk space, and administrator approval or a reboot may be needed for optional engines. Rerun Dependency Setup from Start or the app after a reboot. Existing installations are reused when checks pass. Fresh installations of every external engine have not been validated. Use the manual setup below if an engine fails.

## Core (source)

Windows 10/11 x64, Python 3.13 with Tcl/Tk.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-web.txt
.\.venv\Scripts\python.exe reverseforge.py
```

Double-click Launch-ReverseForge.cmd after setup. Smoke test: run reverseforge.py with --smoke using the virtual environment.

## Web Intelligence

The packaged edition includes Playwright and Pillow but uses the installed Microsoft Edge browser (Windows x64). Select option 5 in Dependency Setup for the pinned Node/REA and WABT tools. Node and the Babel parser supplied with REA are needed for JavaScript syntax analysis; WABT is optional for REA WebAssembly inspection. The built-in structural WebAssembly parser works without WABT. The wizard's readiness status checks local file availability, not every tool's execution. See [WEB_ANALYSIS.md](WEB_ANALYSIS.md).

## Optional engines

Install separately from official sources. Development versions below are not necessarily latest. Verify publisher checksums where provided.

| Engine | Version | Source |
|---|---|---|
| WABT | 1.0.42 | https://github.com/WebAssembly/wabt |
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
| REVERSEFORGE_WORKSPACE | workspace beside source; installed edition uses %LOCALAPPDATA%/ReverseForge/workspace |
| REVERSEFORGE_WSL_DISTRO | Ubuntu |
| REVERSEFORGE_BINWALK | /usr/local/bin/binwalk |
| REA_GHIDRA_STARTUP_TIMEOUT_MS | 750000 |

Use Tools and Toolchain diagnostics to check availability. Clean-machine installation of all optional engines has not been fully validated. Keep workspace out of Git, review exports, and use isolation for untrusted input.

## Build the installer

Install Inno Setup 6, then from a Python 3.13 virtual environment run:

    python -m pip install -r requirements-build.txt
    python build_release.py

The installer is produced in release/. PyInstaller bundles the application runtime; external analysis engines are not redistributed. Build output and third-party notice copies are generated locally.

## v0.8 native analysis

The bundled ReverseForgeInventory.java script runs through Ghidra headless with Java 25. Source installations must retain this script beside reverseforge.py. The packaged edition includes it automatically. The optional native pass uses a temporary local project and a workspace copy of the selected executable. It indexes static relationships, not runtime execution. Keep sufficient workspace disk space; large targets may time out or hit collection limits.

Repository layout: src/reverseforge_app/ contains the application, scripts/ the build commands, packaging/windows/ the installer definition. Existing python reverseforge.py, python build_release.py and Launch-ReverseForge.cmd still work. Run python package_portable.py after the installer build for the portable ZIP and checksums. Version comes from src/reverseforge_app/VERSION. See [release process](docs/release-process.md).
