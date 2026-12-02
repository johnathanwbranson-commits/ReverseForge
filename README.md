# ReverseForge

![ReverseForge — Analyze. Understand. Build.](docs/assets/reverseforge-banner.svg)

[![Latest release](https://img.shields.io/github/v/release/johnathanwbranson-commits/ReverseForge)](https://github.com/johnathanwbranson-commits/ReverseForge/releases/latest) [![MIT license](https://img.shields.io/github/license/johnathanwbranson-commits/ReverseForge)](LICENSE) [![Release downloads](https://img.shields.io/github/downloads/johnathanwbranson-commits/ReverseForge/total)](https://github.com/johnathanwbranson-commits/ReverseForge/releases) [![Windows x64](https://img.shields.io/badge/platform-Windows%20x64-0078d4)](INSTALL.md)

**Analyze software. Understand how it works. Give your coding agent a head start.**

ReverseForge is a free, open-source Windows desktop workbench built around [Reverse Engineer Anything (REA)](https://github.com/morluto/rea). It brings REA-powered analysis and supporting tools into a single graphical application, so you can investigate authorized software and firmware without juggling command-line tools or manually assembling their output.

The main purpose is to bridge the gap between reverse engineering and AI-assisted software development. ReverseForge turns technical findings into a structured development handoff that you can give to a coding agent such as ChatGPT, Codex, Claude Code, or another assistant to help plan, rebuild, extend, or create an independent alternative to existing software.

ReverseForge is a frontend and orchestration layer, not a replacement for REA or its analysis engines. It integrates selected REA workflows rather than exposing every REA command or MCP tool.

[![Windows CI](https://github.com/johnathanwbranson-commits/ReverseForge/actions/workflows/windows-ci.yml/badge.svg)](https://github.com/johnathanwbranson-commits/ReverseForge/actions/workflows/windows-ci.yml)

## Application screenshot

![ReverseForge v0.9.1 workflow: select, analyze and review a handoff](docs/assets/workflow-demo.gif)

Actual application screenshots from a 12-stage static investigation, shown as a time-lapse. [View a full-size screenshot](docs/assets/overview.png).

[Project website and tutorials](https://johnathanwbranson-commits.github.io/ReverseForge/)

## Download

[**Download ReverseForge for Windows x64**](https://github.com/johnathanwbranson-commits/ReverseForge/releases/latest)

[Latest release](https://github.com/johnathanwbranson-commits/ReverseForge/releases/latest) | [User manual](USER_MANUAL.md) | [Installation guide](INSTALL.md) | [Changelog](CHANGELOG.md)

The installer includes the desktop application, Python runtime, Playwright driver and visual-analysis libraries. Microsoft Edge and the separately installed Node/REA engines are required for full web analysis. A guided dependency setup utility downloads the analysis engines you choose. The installer is unsigned; verify its SHA-256 checksum on the release page before running it.

[Example handoff](examples/README.md) | [Roadmap](ROADMAP.md) | [Discussions](https://github.com/johnathanwbranson-commits/ReverseForge/discussions) | [Contribute](CONTRIBUTING.md)

[Package-manager instructions (WinGet manifest and Scoop bucket)](packaging/README.md) | [Portable ZIP](https://github.com/johnathanwbranson-commits/ReverseForge/releases/latest)

## New in v0.11.0: Deep Application Intelligence

Create persistent local investigations, preserve and verify evidence sessions, explore function relationships and compare runs. Browser action-window observations link verified delivered-script identities and exact function extents to anonymous function IDs. Relationship Intelligence adds explicitly labeled two-anchor category candidates, ranked action shortlists, bounded graph paths, and prioritized native module follow-ups. Native deep analysis exports module-scoped evidence ZIPs.

[Investigation guide](docs/investigation-projects.md) | [ArchiveForge proof of concept](examples/archiveforge-proof-of-concept.md)

## Web Intelligence (introduced in v0.10.0)

Analyze authorized websites and browser applications with an isolated Microsoft Edge session. Automatic inspection captures responsive structure, CSS and browser-side JavaScript clues; interactive recording adds real user actions, state transitions, canvas rendering and optional runtime observations. Adaptive Intelligence chooses relevant modules and escalates bounded script analysis when needed. Export a structured ZIP with feature candidates, architecture, workflows and acceptance tests. No backend source, credentials, typed values or raw script source is exported. See [Web Intelligence guide](WEB_ANALYSIS.md) and [web analysis tutorial](https://johnathanwbranson-commits.github.io/ReverseForge/tutorials/web-intelligence.html).

## How it works

1. **Choose a file.** Load an authorized executable, DLL, Android package, firmware image, or other supported artifact.
2. **Investigate.** Run One-Click Analysis for native Windows executables and DLLs, or choose individual tools for other formats. Add deeper Ghidra analysis if needed.
3. **Review the evidence.** Examine dependencies, functions, strings, resources, and likely feature areas. See which investigations succeeded, failed, or remain incomplete.
4. **Create a development handoff.** Export a text report containing relevant technical observations, limitations, optional project goals and sample comparisons, and suggested next steps.
5. **Give it to your coding agent.** Upload or paste the handoff into your preferred assistant. Ask it to use the evidence to design an independent implementation and define tests for unresolved behavior.

No AI account or API key is needed to run ReverseForge itself. Reports stay local until you choose to share them.

## Features, in plain English

| Feature | What it helps you do |
| --- | --- |
| One-click analysis | Run a coordinated set of inspections and receive one development handoff instead of collecting output manually. |
| Software architecture | Identify executable types, imported libraries, exported interfaces and neighboring DLLs that may implement important features. |
| Deep function analysis | Use Ghidra to identify procedures, direct calls between functions, and references to meaningful strings. |
| Feature discovery | Group technical clues into likely feature areas, such as file management, graphics, networking, compression, or device communication. |
| Interface investigation | Recover supported Windows menu and dialog structures, labels and controls to understand the available workflows. |
| Firmware and Android tools | Inspect firmware regions, scan embedded signatures, decode Android resources and recover Java-like code where supported. |
| Binary inspection | View file fingerprints, hex data, printable strings, archive contents and differences between files. |
| Focused experiments | Investigate specific functions and compare user-created input/output samples to validate suspected behavior. |
| Development handoff | Consolidate findings into an editable, copyable report with evidence, feature ideas, gaps and a proposed validation roadmap. |
| Faster repeat investigations | Run independent inspections concurrently and reuse successful cached results when the binary and engine identity match. |
| Performance controls | Choose Eco, Balanced, Performance or Custom mode; configure Ghidra CPU/heap budgets, timeouts and optional related-DLL analysis. |
| Live monitoring | Follow analysis stages, engine output, CPU usage, memory and active processes; cancel work without intentionally modifying the target. |

## Tools brought together

ReverseForge coordinates existing specialist tools rather than reinventing them.

| Tool | Role in ReverseForge |
| --- | --- |
| [REA](https://github.com/morluto/rea) | Core artifact inspection, structured evidence and selected reverse-engineering workflows. |
| [Ghidra](https://github.com/NationalSecurityAgency/ghidra) | Native binary analysis, procedure inventories, direct call relationships and string references. |
| [JADX](https://github.com/skylot/jadx) | Android DEX/APK Java-like code recovery. |
| [Apktool](https://github.com/iBotPeaches/Apktool) | Android package and resource decoding. |
| [Binwalk](https://github.com/ReFirmLabs/binwalk) | Firmware signature scans and supported extraction through WSL. |
| [ImHex](https://github.com/WerWolv/ImHex) | Optional external hex editor. |
| [Frida](https://frida.re/) | Version and local process inventory; automated runtime instrumentation is not implemented. |

External engines are installed separately and retain their own licenses. Credit for their analysis capabilities belongs to their respective maintainers.

## What we made it for

- Study the architecture of software you own or are authorized to inspect.
- Plan an independent alternative to an existing application, using evidence rather than guessing at its features.
- Understand how an application communicates with hardware, handles files, or organizes its interface.
- Investigate authorized firmware and Android packages.
- Help a coding agent start with a clearer technical brief and a list of questions to resolve.

### Example: developing an archive manager

[Read the sanitized real benchmark handoff](examples/7zip-handoff-example.md) | [ArchiveForge: working proof of concept](examples/archiveforge-proof-of-concept.md)

A one-click investigation of a small native archive manager identified its neighboring compression library, procedure relationships, menu hierarchy and dialog resources. Those findings can help a coding agent plan an original file manager and archive workflow using established compression libraries, without copying the original application's source or interface assets.

Example prompt to use with a handoff:

> Use the attached ReverseForge development handoff as engineering evidence. Identify the supported features and architecture, distinguish observed facts from hypotheses, and propose an original implementation using documented APIs and appropriately licensed libraries. Identify missing information, then define tests to validate the new application. Do not assume the report contains complete source code or proven runtime behavior.

## Performance update (v0.9.0)

- Hardware-aware CPU and memory settings.
- Concurrent independent REA inspections.
- Verified caches for successful root inspections and completed Ghidra inventories.
- Optional deep analysis of selected neighboring DLLs, with resource limits.
- Configurable native-session timeouts and improved live monitoring.

On a small synthetic Windows executable, the full 13-stage analysis took 28.4 seconds without cached results and 0.16 seconds on a repeat run with six cache hits. This demonstrates cache reuse, not a general speed guarantee for large applications.

## Quick start from source

Install Python 3.13 with Tkinter, then run these commands from the repository folder in PowerShell:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe reverseforge.py
```

Run Dependency Setup from the application or launch `setup_dependencies.py` to configure external engines. See [INSTALL.md](INSTALL.md) for manual setup and build instructions.

## Scope and limitations

ReverseForge is a Windows preview release. The automated handoff pipeline currently targets native Windows PE executables and DLLs. Other formats use individual analysis tools. It does not automatically create a finished replacement application, recover complete original source code, prove runtime behavior, or connect directly to a coding agent. Static observations and inferred feature categories require validation. Large files may hit time or resource limits. Static inspection is not a security sandbox; use only authorized artifacts and review reports before sharing.

ReverseForge is distributed under the [MIT license](LICENSE). REA and other external tools are separate projects with their own licenses.

## Repository organization

The current source is in src/reverseforge_app/. [Architecture](docs/architecture.md) explains the modules; [release history](https://johnathanwbranson-commits.github.io/ReverseForge/releases.html) lists the tagged releases; [release process](docs/release-process.md) covers building and publishing. The main branch is stable source, while develop is the integration branch for future work. Previous releases remain in GitHub Releases and tags, not duplicated source trees.
