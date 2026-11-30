# Changelog

## v0.8.0 — Deep Intelligence Update

- Optional Ghidra native procedure inventory, direct call graph relationships and defined-string cross-references.
- Evidence-ranked candidate functions and feature-specific investigation summaries.
- Related PE binary inspection and candidate dynamic library identification.
- Standard/extended Windows menu trees and dialog control summaries.
- Relevant printable-string categorization and application-specific validation roadmaps.
- More concise artifact summaries and prioritized development handoffs.
- Updated one-click pipeline, documentation, Windows installer and dependency setup version.

Validation: the full native workflow passed 13 stages on a 64-bit archive-manager executable. The final resource parser passed the 12-stage static workflow and parsed a 90-entry menu and 20 dialog templates. Native inventory indexed 5,077 procedures, 11,569 direct relationships, and 1,124 defined strings. These are observed inventory counts, not measured accuracy or exhaustive coverage.

Limits: related binaries receive static inspection only. Dynamic-load candidates are not confirmed runtime modules. Function categories can overlap or be inaccurate; follow-up investigations rank evidence rather than automatically recover algorithms. Large inputs may exceed limits. Windows installer is unsigned; a clean-machine install of every optional engine has not been fully tested.

## v0.7.0

MIT license, packaged Windows x64 installer, guided dependency setup and updated installation documentation.
