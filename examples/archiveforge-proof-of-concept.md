# ArchiveForge: from analysis to a working independent application

**Case study:** ReverseForge v0.11.0, December 2, 2026. ArchiveForge v0.1.0 is a locally built Windows proof of concept, not part of the ReverseForge distribution.

![ArchiveForge v0.1.0 running with synthetic demonstration files](../docs/assets/archiveforge-proof.png)

Actual desktop prototype screenshot, using synthetic files and demo path labels.

## Evidence and scope

The authorized 7-Zip 26.06 x64 File Manager investigation completed all 15 planned stages. The 1,001,472-byte executable had SHA-256 a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931.

| Observation | Count |
| --- | ---: |
| Ghidra procedures | 5,077 |
| Static direct relationships | 11,569 |
| Defined strings | 1,124 |
| Directly classified procedures | 268 |
| Additional relationship-based candidates | 550 |
| Native module records | 6 |

The related-module plan ranked 7z.dll first. Its exported interfaces and loader clues suggested a separate archive engine; the reported DLL records were metadata-only, not deep DLL inventories. Menu/dialog resources and file-operation references suggested dual panes, navigation, compression, extraction, integrity checking, transfer operations and progress feedback. No runtime recording or algorithm recovery was established.

## Independent implementation

| Evidence area | Implemented requirement |
| --- | --- |
| File manager and menu resources | Original dual-pane desktop interface with folder and archive navigation |
| Archive engine interface clues | Separate archive backend using Python zipfile and locally installed 7-Zip CLI for 7z |
| File operation clues | Copy, same-volume move, rename and create folder |
| Archive workflows | Create, list, test and extract ZIP/7z; compression level selection |
| Progress and checksum controls | Background worker, operation status and SHA-256 |

The prototype was implemented independently in Python/Tkinter, with original layout and styling. It neither copies recovered source nor reimplements 7-Zip's compression algorithms. The separately installed 7-Zip engine is credited to its upstream maintainers (https://www.7-zip.org/). ArchiveForge itself is not included in these release downloads.

## Validation performed

- Six backend tests passed: ZIP and 7z round trips, unsafe paths, case-colliding paths, symbolic-link entries, and local transfers.
- Two-way interoperability passed for synthetic ZIP and 7z fixtures: ArchiveForge extracted 7-Zip-generated archives; 7-Zip verified and extracted ArchiveForge-generated archives. Original and extracted file hashes matched.
- Desktop smoke passed: dual panes, asynchronous archive listing and nested member navigation.
- Packaged Windows executable launched successfully.
- A separate trusted four-file ZIP was listed, integrity-tested, extracted into a temporary directory and independently tested with 7-Zip. All four extracted hashes matched and the archive digest was unchanged. The local backend test took 0.151 s; this is not a general performance comparison.

## Reproduce the validation

Use your own ordinary synthetic files and nested directories. Create a ZIP and a 7z archive in each implementation, list/test them, extract to separate new folders, compare filenames and SHA-256 values, and verify the original archives remain unchanged. Test path validation only in isolated temporary directories. Do not use confidential or untrusted archives.

## Limitations and conclusion

This is initial development-handoff validation, not a controlled comparison of development speed or classification accuracy. The application uses established archive implementations. Password-protected archives, in-archive editing, shell integration, split volumes, cancellation and broad format coverage are not implemented. The prototype is not a hardened untrusted-archive processor. Relationship candidates are hypotheses; module ownership and causal runtime behavior remain unverified.

The result demonstrates a practical path from a structured investigation to an independently designed working prototype with tested interoperability. It does not demonstrate automatic reconstruction of an original application.

See the [investigation guide](../docs/investigation-projects.md) and [earlier sanitized handoff](7zip-handoff-example.md).
