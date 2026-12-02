# Native Dynamic Intelligence — v0.12 development preview

The installed stable v0.11.1 release remains unchanged. Use the source development preview for this initial milestone.

## Record an authorized Windows application

1. Open a trusted reference application yourself. Use synthetic fixtures, not sensitive data.
2. Open Native Dynamic Recording in the sidebar. Select the exact EXE, find running instances and choose the correct PID. Confirm recording.
3. The recorder creates a new local job directory with a fixtures subdirectory. Use Open fixture folder to place or create synthetic inputs. File deltas observe only that directory; the reference must actually use it.
4. Select a static candidate in the searchable inventory (or Begin unlisted action), wait for the checkpoint to start, perform the action in the reference, then End action with the user-reported outcome.
5. Finish & export. The target remains open. Review results before sharing.

Native one-click analysis also emits feature-inventory.json and functional-requirements.md from structured PE menu/dialog/string resources. IDs identify static candidate records, not verified features. Repeated labels are grouped with resource references. Menu groups with dynamically populated entries are candidates requiring interaction. Dialog labels and text clues can be inactive or incidental. Resource and privacy filters mean the inventory is not exhaustive.

## Local recording output

- feature-inventory.json: menu commands/groups, dialog controls, text clues and original resource IDs.
- functional-requirements.md: unchecked candidate checklist and acceptance protocol.
- native-runtime.json: bounded process-tree counters, sampled loaded image names, UI control types/states, before/after action checkpoints and fixture metadata deltas.
- runtime-requirements.json: user-marked action associations and readiness status. Zero independently verified requirements until separate comparison tests exist.
- native-development-handoff.zip: the reviewable evidence files, without fixture contents or executable bytes.

Recording is opt-in and capped at five minutes, 300 samples, 50 actions and 16 sampled processes per poll. Accessible UI structure is sampled at checkpoints; names, UI values, typed keys, screenshots and file contents are not recorded. CPU/I/O deltas use shared endpoint processes; transient activity can be missed, summed RSS may double-count shared pages, and I/O counters are not file-event traces. Only metadata changes under the synthetic fixtures directory are counted; filenames are not exported. No registry events, function tracing, global keyboard hooks, screen capture, process injection, automated application launch or automatic uploads. This is not a sandbox. Review local output, including static resource labels and image names, before sharing.

## Behavioral coverage

The handoff also includes behavioral-coverage.json and next-checks.md. Outcomes are counted only for complete indexed before/after samples with observed processes and intact target identity. Mixed, incomplete and uncertain checks remain visible; no independently verified requirement is inferred from user-reported success. Suggested checks prioritize incomplete attempts and actionable controls, diversify across semantic areas, and retain previously reported successes for independent acceptance tests. Plans are generic category-based suggestions, not recovered application contracts. Semantic area groupings overlap and are heuristic.

## Initial validation

Synthetic WinForms reference: process/module sampling, accessible UI structure, manual action interval, synthetic file creation delta and combined ZIP verified. Static File Manager benchmark: 64 menu commands, 10 menu groups, 20 dialogs, 111 dialog-control candidates and 44 text clues (249 records). The list includes split/combine, pause/cancel, multiple checksum methods, history/favorites, overwrite and update clues. These counts are not verified functional coverage.

Next: fuller behavior mapping, targeted module investigation, input/output contracts and independent differential acceptance tests. Do not start a replacement implementation until the chosen scope has a verified behavioral specification.
