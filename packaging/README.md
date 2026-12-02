# Windows package-manager support

## Scoop: custom bucket

If Scoop is already installed, add the project's own bucket:

    scoop bucket add reverseforge https://github.com/johnathanwbranson-commits/ReverseForge
    scoop install reverseforge/reverseforge

The manifest uses the official portable ZIP and persists the local workspace. External analysis engines need separate setup. The custom bucket is not a listing in the official Extras bucket. Scoop installation itself has not yet been tested on a separate machine.

## WinGet: local manifest

The multi-file manifest for 0.11.1 is in packaging/winget/manifests/r/ReverseForge/ReverseForge/0.11.1/. It is prepared for catalog submission; it is not a guarantee of acceptance or availability through the public WinGet catalog.

Validate the folder with winget validate --manifest <folder>. Local installation requires WinGet's local-manifest support. Do not enable local-manifest support unless you understand its security implications.

The normal installer is also available at https://github.com/johnathanwbranson-commits/ReverseForge/releases/latest.

Both manifests refer to actual uploaded release assets and their SHA-256 checksums. The installer remains unsigned and optional engines are installed separately.
