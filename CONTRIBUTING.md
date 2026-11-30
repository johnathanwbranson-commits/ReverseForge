# Contributing to ReverseForge

We welcome reproducible bug reports, documentation fixes, tests and improvements to the REA-to-development-handoff workflow.

1. Read the [README](README.md), [user manual](USER_MANUAL.md), and [roadmap](ROADMAP.md).
2. For a substantial change, discuss the proposed workflow or open an issue before implementing it.
3. Fork the repository, create a focused branch, and follow [INSTALL.md](INSTALL.md). Python 3.13 is the supported source runtime.
4. Run python scripts/run_tests.py for offline tests. Run python scripts/run_tests.py --integration on a Windows desktop with Edge, Node/REA and WABT installed. See [architecture](docs/architecture.md) and [release process](docs/release-process.md).
5. Open a pull request describing the problem, the change, tests performed, and limitations.

Keep changes small and evidence-first. Label hypotheses as hypotheses. Preserve cancellation, artifact identity checks and local-only handling. Do not commit analyzed binaries, private reports, credentials, user paths, engine downloads or cache contents. Use self-authored or appropriately licensed test fixtures.

Contributions are under the repository's [MIT license](LICENSE). External tools retain their own licenses. Upstream engine issues may belong in their respective repositories.

Use focused branches from develop for new functionality; open a reviewed pull request into develop, then merge tested changes into main for stable releases. Release tags are immutable snapshots; do not duplicate source folders for versions.
