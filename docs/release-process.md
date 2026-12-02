# Release process

1. Work on focused branches from develop; test changes before integration.
2. Change src/reverseforge_app/VERSION and update CHANGELOG.md for a new release. Do not change old tags.
3. Run python scripts/run_tests.py --integration on a configured Windows development machine. Review evidence privacy, dependency readiness and packaging.
4. Run python build_release.py (requires Inno Setup 6), then python package_portable.py. The version controls the application, installer and ZIP filenames, and checksum file is generated automatically. Set REVERSEFORGE_RELEASE_DIR to a new writable directory to test a build without overwriting previous packages. Existing same-version packages are refused.
5. Alternatively use the manually dispatched **Prepare Windows release** GitHub Actions workflow to create build artifacts for review. It never publishes automatically. A maintainer must test packages, prepare notes, verify checksums, and update package-manager manifests with actual asset hashes.
6. Merge tested changes into main. Create a new GitHub draft release/tag pointing at that commit, upload the installer, ZIP and checksums, verify all uploaded hashes, then publish it as latest. Leave prior releases untouched.

Current packages are unsigned. Clean Windows installation and separately installed optional engines require validation; CI is not equivalent to a clean-machine install.

## Public Authenticode signing (opt-in)

Choose an approved public-trust signer before a release. Keep credentials in your signing environment; never commit them. Use a modern Windows SDK SignTool from the developer prompt, or set `REVERSEFORGE_SIGNTOOL` to its full executable path.

- Certificate from the current user's certificate store: set `REVERSEFORGE_SIGNING=certificate` and `REVERSEFORGE_CERT_THUMBPRINT` to its explicit thumbprint. The private key must already be available to SignTool.
- [Azure Artifact Signing](https://learn.microsoft.com/en-us/azure/artifact-signing/how-to-signing-integrations): authenticate in the signing environment with access limited to the verified Public Trust profile. Set `REVERSEFORGE_SIGNING=artifact`, `REVERSEFORGE_SIGNING_DLIB` to the x64 integration DLL, and `REVERSEFORGE_SIGNING_METADATA` to the Azure metadata JSON. Those files are local to the signing environment.

Build into an empty output folder with `python build_release.py`. The opt-in build signs and verifies the two project executables, then Inno signs and timestamps the installer and uninstaller. A signing or verification problem stops the build; do not distribute partial output. Run `python package_portable.py` **after** signing so both checksums cover the final artifacts. The existing hosted preparation workflow still builds unsigned candidates unless a maintainer provisions a trusted signing environment.

Use a new version and tag rather than replacing released files. Verify the installed uninstaller signature and rerun the WinGet install on a clean Windows runner with protections enabled before creating the catalog PR. Signing does not guarantee immediate SmartScreen reputation.
