# ReverseForge

Windows desktop workbench for authorized binary and firmware investigation. Version 0.7.0 (preview).

## Features
- Fingerprints, entropy, hex and string inspection, byte comparison.
- Native PE dependency inventory and feature categorization.
- One-click analysis and automatic development handoffs.
- Optional Ghidra, JADX, Apktool, Binwalk, ImHex and Frida integrations.
- Live monitoring, cancellation, saved evidence and controlled sample comparisons.

## Windows installer

Download the x64 installer from [GitHub Releases](https://github.com/johnathanwbranson-commits/ReverseForge/releases). The unsigned installer includes the desktop app and a guided engine setup utility. Python is bundled for the app; optional engines download separately. Windows may show a publisher warning. Verify the published SHA-256 before installing.

## Quick start from source
Install Python 3.13 with Tkinter, then in PowerShell:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe reverseforge.py
```

See [installation instructions](INSTALL.md) for external engines and [the complete user manual](USER_MANUAL.md) for workflows.

This preview is tested on Windows. Use only authorized artifacts. Static inspection is not a sandbox and does not guarantee source recovery. Review reports before sharing. Third-party engines are not bundled. ReverseForge source is distributed under the [MIT license](LICENSE). Third-party engines retain their own licenses.
