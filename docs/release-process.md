# Release process

1. Work on focused branches from develop; test changes before integration.
2. Change src/reverseforge_app/VERSION and update CHANGELOG.md for a new release. Do not change old tags.
3. Run python scripts/run_tests.py --integration on a configured Windows development machine. Review evidence privacy, dependency readiness and packaging.
4. Run python build_release.py (requires Inno Setup 6), then python package_portable.py. The version controls the application, installer and ZIP filenames, and checksum file is generated automatically. Set REVERSEFORGE_RELEASE_DIR to a new writable directory to test a build without overwriting previous packages. Existing same-version packages are refused.
5. Alternatively use the manually dispatched **Prepare Windows release** GitHub Actions workflow to create build artifacts for review. It never publishes automatically. A maintainer must test packages, prepare notes, verify checksums, and update package-manager manifests with actual asset hashes.
6. Merge tested changes into main. Create a new GitHub draft release/tag pointing at that commit, upload the installer, ZIP and checksums, verify all uploaded hashes, then publish it as latest. Leave prior releases untouched.

Current packages are unsigned. Clean Windows installation and separately installed optional engines require validation; CI is not equivalent to a clean-machine install.
