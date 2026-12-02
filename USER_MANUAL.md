# ReverseForge User Manual

Version 0.11.0 | Windows desktop

## 1. Introduction

ReverseForge is a local software, web and firmware investigation workbench. It combines read-only file inspection, external analysis engines, persistent evidence and portable development handoffs. Use it to investigate software you own or are authorized to analyze, understand documented interfaces, compare your own test files, and plan independent implementations.

ReverseForge is not a source-code recovery guarantee, malware sandbox, exploit scanner, or automatic application-cloning system. Static observations do not prove runtime behavior. Opening a target in ReverseForge does not execute it; external parsers still process potentially hostile input. Use an isolated environment for untrusted artifacts. Do not use the program to bypass licensing, access controls or other protections.

## 2. Installation and initial setup

For the packaged Windows edition, run the installer from GitHub Releases. The setup wizard installs the application and offers Dependency Setup. Choose REA only, the desktop engine suite, or the full suite including WSL/Binwalk. Restart the app after configuration. The installed app stores investigations under %LOCALAPPDATA%/ReverseForge/workspace; uninstalling the app does not intentionally remove those files. The instructions below apply to source installations.

See [INSTALL.md](INSTALL.md) for the supported Windows environment, Python installation, optional engines, environment-variable settings and launch commands. External engines are separate downloads governed by their own licenses. The source repository does not bundle them.

1. Install Python 3.13 for Windows with Tcl/Tk support.
2. In the ReverseForge directory, run `py -3.13 -m venv .venv` and ` .\.venv\Scripts\python.exe -m pip install -r requirements.txt` (remove the initial space if copying).
3. Configure REA and the optional engines as described in INSTALL.md.
4. Double-click `Launch-ReverseForge.cmd`, or run `.\.venv\Scripts\python.exe reverseforge.py`.
5. Open **Toolchain diagnostics**. The Tools tab identifies locally available executables; the diagnostic command checks REA provider readiness. A file being present does not establish that every operation is supported.

## 3. Workspace and interface

The left sidebar contains inspection and analysis actions; scroll it to reach all tools. The center has format, size and entropy cards plus Overview, Hex viewer, Strings, Analysis, Compare, Live monitor, Activity and Tools tabs. The top toolbar opens artifacts, exports reports, opens Development Handoff and opens the workspace. The bottom bar shows status and links to the live monitor.

| Action | Description |
|---|---|
| Open artifact / Ctrl+O | Select a local file, automatically fingerprint it |
| Recent artifacts | Reopen a previously selected file |
| Export report / Ctrl+S | Export current-session findings in Markdown |
| Development Handoff | Create a reviewable portable evidence report |
| Workspace | Open the local workspace folder |

Workspace folders contain outputs, manifests and extracted artifacts. Logs and reports may include sensitive paths, proprietary information or secrets. Nothing is automatically uploaded. Inspect exports before sharing; do not commit workspace files to GitHub.

## 4. One-click analysis

For a supported native Windows PE executable or DLL:

1. Open the file and wait for fingerprinting to finish.
2. Optionally check **Include Ghidra function analysis** if you have permission to run deep analysis. It is off by default.
3. Click **ONE-CLICK ANALYSIS**.
4. Watch the stage counter in **Live monitor**.
5. Review the automatically opened report. Copy it, save review edits, or open its containing folder.

The pipeline verifies the file hash, scans dependencies, categorizes observed interfaces, and runs REA artifact, import, export, resource and binary metadata inspections. Optional Ghidra analysis indexes procedures, direct call relationships, and defined strings with function references in one headless session. Related components (up to eight immediate siblings) are inspected statically; optional bounded deep DLL analysis can inspect selected candidates separately. Standard and extended menu trees and dialog controls are parsed where supported, and DLL name literals are reported as dynamic loading candidates. Ranked function follow-ups and an application-specific roadmap prioritize observed evidence; they do not prove runtime behavior. The last stage saves a development-handoff text file and a JSON stage ledger. Detailed native inventory JSONL, related-binary JSON, and resource JSON remain in the local workspace. The native pass caps collection at 25,000 procedures, 30,000 defined strings, and 150,000 direct relationships. Indirect calls and runtime behavior are not resolved by this pass. Failed or skipped stages are explicitly identified. Cancellation preserves completed observations and generates a partial handoff when possible.

This is an evidence-collection workflow, not exhaustive decompilation. It does not infer an application's complete functionality, discover every algorithm, execute target code or automatically test hardware. A report may be useful even if a deep analysis fails.

## 5. Individual inspection tools

- **Fingerprint & overview:** SHA-256, MD5 (identification only), size, modification date, signature-based format and byte entropy (0–8). High entropy is not proof of encryption or compression.
- **Hex viewer:** Read-only 4 KiB pages, previous/next navigation and decimal or 0x-prefixed offset input.
- **Extract printable strings:** Preview ASCII and UTF-16LE strings from up to the first 32 MiB; maximum 3,500 results. Search highlights matching text. Strings may contain secrets.
- **Archive inventory:** List ZIP-compatible entries without extracting them.
- **Compare two files:** Byte-position comparison, including first difference and up to 100 contiguous differing regions. Not insertion-aware.
- **Dependency scanner:** Native PE imports and candidate local DLLs. Scans up to 400 candidates, 180 parsed components and five dependency levels; name matches are not actual Windows loader resolution.
- **Feature investigation:** Search static imported/exported names by feature keywords. No matches do not establish absence. Findings are saved against the selected artifact's SHA-256.
- **Sample experiment:** Compare two small, authorized files (up to 8 MiB each). XML comparison aligns matching element structures and reports changed attributes. G-code reports lexical command counts and parameter ranges, not motion simulation or safety validation.
- **Inspect authorized function:** Supply a specific function name or address from authorized evidence. Uses REA/Ghidra; results may be incomplete or unsupported.

## 6. External analysis engines

| Engine | Role | Limitations |
|---|---|---|
| REA | Structured artifact and native analysis evidence | Supported operations depend on installed providers |
| Ghidra | Native program overview and exact-function analysis | Windows REA provider supports selected formats; ELF may be rejected |
| JADX | Android APK/DEX/JAR decompilation | Recovered code may be incomplete; end-to-end support varies |
| Apktool | Decode Android resources | Not a source-code reconstruction guarantee |
| Binwalk 3 | Firmware signature scan and optional extraction through WSL Ubuntu | Additional extractors may be required |
| ImHex | External hex editor | May permit editing; ReverseForge itself is read-only |
| Frida | Version check and local process enumeration | No attach, injection or runtime instrumentation in this release |

REA artifact inspection, firmware regions and APK declarations can be invoked independently. All external tool output should be treated as untrusted data. Use only authorized samples. Firmware extraction is not a security sandbox.

## 7. Monitoring and cancellation

External jobs show elapsed time, the configured limit, CPU usage (100% = one logical core), summed process working sets and detected subprocess count. Batch jobs also show the current stage. CPU and memory measurements cover observed Windows processes; WSL guest activity is not measured directly.

The moving bar means work is pending; it is not a completion percentage. Some tools buffer output until completion. A warning after 60 seconds without meaningful CPU activity or output indicates possible inactivity, not a confirmed stall. The one-click Ghidra inventory uses the configured per-session timeout (default 1800 seconds, with 90 seconds reserved for overhead); other REA Ghidra operations have a default 750-second startup deadline. Large binaries can exceed either limit.

**Cancel analysis** requests termination of the observed process tree. Partial logs remain local. Detached or WSL workers can survive cancellation. Internal tasks cancel at supported checkpoints. Use the full-log or job-folder buttons for details. Do not close the application while analysis is running.

## 8. Development handoff

Use **Collect development evidence** or **ONE-CLICK ANALYSIS** first. The manual handoff form accepts a target, goal, desired features, observed behavior, constraints and up to 20 user-created samples. Relevant saved evidence is matched by hash and selected by default. Review selections and optionally include brief text excerpts of your own samples.

The output groups evidence by function, includes limitations and a readiness roadmap, and filters redundant or irrelevant metadata. It excludes bulk recovered code, decoded resources and process listings from automatic handoffs; filtering is best-effort, not a confidentiality guarantee. Inspect every report before sharing.

For an independent alternative, useful evidence includes documented APIs, controller specifications and controlled input/output examples. Use original code, assets and algorithms. For physical machinery, validate controller settings, simulate output, enforce bounds, and verify safety before enabling real motion or power.

## 9. Troubleshooting

| Symptom | Action |
|---|---|
| Application will not launch | Confirm Python/Tkinter and install requirements in the selected environment |
| Engine not found | Check INSTALL.md, paths and Toolchain diagnostics |
| Deep analysis times out | Use the static one-click workflow first; try a smaller authorized artifact or adjust the REA startup deadline with an appropriate outer timeout |
| No evidence in handoff | Complete an inspection, reopen the matching artifact, and check the job ledger |
| Quiet monitor | Check CPU, elapsed time and full log; cancel if needed |
| No firmware extraction | Confirm Binwalk 3 and required extractors in Ubuntu |
| APK decoder errors | Confirm Java and the exact JADX/Apktool versions and paths |

## 10. Known limitations and privacy

Windows is the supported host. ReverseForge is an early preview. Native Ghidra analysis is provider-dependent; Android integrations and complex firmware formats have limited end-to-end coverage. The one-click pipeline is designed for native Windows PE targets. It does not automate runtime analysis or establish behavioral equivalence. The original artifact is not intentionally modified. External tools have their own behavior and security risks. Keep backups and isolate unknown artifacts.

Workspace data, logs and configuration are local; there is no built-in AI API or automatic report upload. Share only reviewed reports that you are entitled to disclose.

## Performance settings (v0.9 preview)

Open Performance settings under Analysis Engines. Choose Eco, Balanced, Performance, or Custom. CPU and heap settings apply to the one-click Ghidra pass; they are not hard CPU affinity or total-memory limits. The application budgets for available RAM. The parallel scheduler runs independent REA inspections concurrently. Optional related DLL deep analysis requires authorization and may increase total runtime. Completed root inspections and native inventory results are cached locally against content hashes and engine identity; disable caching for a fresh run. Dependency, resource and related-binary scans still run again. Cache entries and raw inventories may contain sensitive content: keep the workspace private. Remove the native-cache and inspection-cache folders only while ReverseForge is closed to reclaim space. Older analysis logs are not automatically imported into the cache.

## Updates and portable use (v0.9.1)

Use Help > Check for updates for a manual check. Help > Update check preference enables or disables automatic startup checks. The checker contacts the official GitHub release API only and never installs updates automatically. Portable ZIP users should extract all files and run Launch-Portable.cmd; analysis engines still need separate setup.

## Web Intelligence (v0.10)

Open Web Intelligence, enter an authorized URL, confirm authorization, and choose Automatic, Interactive, or Combined. Adaptive Intelligence is enabled by default. Interactive Adaptive includes responsive snapshots, graphics detection, optional visual and runtime coverage, and bounded JavaScript retries. In the separate browser use synthetic content to demonstrate workflows. Finish recording to analyze captured scripts and export evidence. The progress bar is indeterminate; elapsed time and current stage are shown. Open report folder for the full web-handoff.zip, review before sharing. Scope is restricted to authorized origins; blocked resources can change the observed behavior. No backend recovery or guaranteed reproduction. The Help > Getting started / readiness screen opens optional Dependency Setup. See WEB_ANALYSIS.md for limits and manual preferences.

## Investigation Projects and relationship intelligence (v0.11)

Open Investigation Projects from the sidebar. Create a project and import a web handoff ZIP, evidence.json or completed native inventory JSONL. Save notes, reopen evidence and compare same-type sessions. The Architecture explorer searches direct and inferred categories; Action-to-function evidence lists ranked browser observations; Relationship intelligence provides anchors and bounded three-hop paths. Native deep analysis adds native-intelligence.json, relationship-intelligence.json, module-architecture.json and native-relationship-handoff.zip. Enable related DLL deep analysis explicitly in performance settings. Review each coverage entry; metadata-only module records do not establish runtime loading. See the included INVESTIGATION_PROJECTS.md or repository docs/investigation-projects.md for limits.

For browser analysis see WEB_ANALYSIS.md. For installation readiness use Help > Getting started / readiness.
