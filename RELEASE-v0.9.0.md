# ReverseForge v0.9.0 — Performance Update

A Windows desktop frontend for REA and supporting reverse-engineering tools, designed to turn authorized software analysis into useful development handoffs for coding agents.

## What's new

- Faster independent REA inspections through concurrent processing.
- Reuse of verified analysis results for unchanged binaries.
- Automatic hardware detection and Eco, Balanced, Performance and Custom settings.
- Configurable Ghidra CPU allocation, Java heap and native-session timeout.
- Optional resource-bounded deep analysis of selected related DLLs.
- Aggregate live CPU, memory and active-task monitoring.
- Rewritten README explaining the analysis-to-coding-agent workflow in plain English.

## How to use it

Install the Windows x64 application, run the guided dependency setup, select an authorized Windows executable or DLL, and run One-Click Analysis. Enable Ghidra for deeper procedure and string-reference evidence. Review the generated development handoff, then share it with your preferred coding assistant.

## Validation

The Windows installer compiled and upgraded the existing v0.8.0 installation successfully. The packaged GUI launched as v0.9.0. The performance settings window, concurrent workers, queued cancellation, 13-stage synthetic executable analysis, verified six-stage cache reuse and one related-DLL inventory were tested successfully. The synthetic executable took 28.4 seconds on the first analysis and 0.16 seconds on the cached repeat. This is not a benchmark for large programs.

## Limitations

The installer is unsigned. CPU and heap budgets are engine settings, not hard system-wide limits. Large-application performance and clean-machine installation of every optional dependency remain unverified. The one-click handoff is designed for native Windows PE targets; other formats use individual tools. ReverseForge integrates selected REA workflows, not the full REA MCP command set. It does not automatically send reports to a coding agent or generate a finished replacement application.

Download the installer and verify its SHA-256 using the attached checksum file. ReverseForge is MIT-licensed; external tools retain their own licenses.
