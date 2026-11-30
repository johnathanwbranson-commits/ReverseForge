# Example development handoff: native archive manager

**Target:** 7-Zip 26.06 x64 File Manager, 7zFM.exe.
**Analysis:** ReverseForge v0.8.0; 13 of 13 stages passed on the recorded run.
**Goal:** Plan an independent Windows archive manager using appropriately licensed compression libraries.

This is a manually curated, sanitized excerpt of recorded static evidence. It is not a verbatim full report, source recovery, or evidence of exact runtime behavior.

## Observed architecture

| Component | Evidence |
|---|---|
| 7zFM.exe | Native Windows PE; menu, dialog, file and directory APIs. |
| 7z.dll | Neighboring library; 15 exported interfaces, including CreateEncoder, CreateDecoder, GetNumberOfFormats and GetNumberOfMethods. |
| 7-zip.dll | Neighboring shell integration candidate; COM registration exports. |
| 7z.exe and 7zG.exe | Neighboring executable components. |

The file manager contains DLL-name literals and LoadLibrary/GetProcAddress imports. Static evidence suggests dynamic loading but does not confirm the runtime module graph.

## Native analysis and resources

- 5,077 procedures, 11,569 direct function relationships, 1,124 defined strings.
- 90 menu-tree entries and 20 dialog templates.
- Candidate feature areas include file operations, archive management, interface controls, configuration and task progress. Categories may overlap and include false positives.
- Example: a procedure referencing folder-creation and copy/move conflict messages suggests file-operation validation. Other procedures call menu APIs and reference archive-handler property names. These clues do not establish exact algorithms.

## Proposed independent implementation

1. File navigation, file selection, sorting, and optional dual-pane browsing.
2. Archive browsing, creation, extraction and integrity testing using documented library interfaces.
3. Progress, cancellation, error reporting and overwrite confirmation.
4. Optional checksums, split/combine operations, preferences and shell integration after core workflows are validated.

## Validation plan

- Create original ZIP and 7z sample archives; cross-check list/extract operations using 7-Zip.
- Compare extracted content by SHA-256; exercise empty files, nested folders, Unicode names and corrupt archives.
- Verify overwrite policies, cancellation, safe destination paths, symlink handling, memory limits and error messages.
- Document formats and features that remain unsupported.

## Unresolved questions

No runtime instrumentation, source comparison, or user-created input/output experiment was included in this handoff. Exact compression algorithms, runtime DLL loading and event dispatch are not established. Build with an original UI and documented APIs; do not copy source or assets.

## Coding-agent prompt

Use this evidence as a starting technical brief for an independent archive manager. Separate observed facts from candidate requirements. Propose a modular implementation using established compression libraries and original interface assets, then implement and test the minimum workflow. Report unsupported features and unverified assumptions rather than claiming parity.
