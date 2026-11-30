# ReverseForge v0.9.1 — Accessibility update

- Help menu with manual update checks and opt-in startup checks against the official GitHub release API. The checker never silently downloads or runs an installer.
- Portable Windows x64 ZIP alongside the normal installer. Extract the entire ZIP and use Launch-Portable.cmd to keep the workspace inside the extracted directory.
- Direct access to Dependency Setup and the project website from the Help menu.
- New project website with seven tutorials: https://johnathanwbranson-commits.github.io/ReverseForge/

External analysis engines remain separate installations. The portable package includes the desktop app, Python runtime and dependency setup utility, not portable copies of every external engine.

Both packages are unsigned. Verify SHA-256 against SHA256SUMS.txt. Use only authorized artifacts. Clean-machine setup of all optional engines remains unverified.
