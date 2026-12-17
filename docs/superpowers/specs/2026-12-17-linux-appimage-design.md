# SteamAutoCracker: universal Linux (AppImage) build — design

Date: 2026-12-17
Status: approved by human partner (conversation, 2026-12-17)

## Intent and why

The project ships Windows-only release artifacts (PyInstaller one-file GUI and CLI
executables built by `.github/workflows/build-release.yml`). The user wants a Linux
version that is **universal across distributions** and aimed at **end users who
double-click**, mirroring how the Windows release is consumed.

## Goals

- One GUI artifact that runs on any modern x86_64 Linux distribution: an AppImage.
- CLI parity with the Windows release, shipped as a plain binary tarball.
- Both artifacts attached to the **same GitHub release** as the Windows ZIP, each
  with a SHA-256 file.
- Linux Steam library detection (native, Flatpak, Snap installs).
- Steamless DRM removal on Linux when the .NET 10 runtime is present; graceful skip
  with a clear log message when it is not (DLL replacement proceeds regardless).

## Non-goals

- ARM64 / non-x86_64 support (the Steamless-KR Linux build is x64; the user asked
  for any distro, not any CPU).
- Bundling a .NET runtime for Steamless.
- Flatpak or distro packages (deb/rpm).
- Changing what SAC installs into game folders: the emulator DLLs remain Windows
  DLLs because the games are Windows games (played natively or via Proton).

## Anti-goals

- No per-distro installers or package-manager integration.
- No change to the Windows build or release flow beyond attaching new artifacts to
  the same release.

## Constraints

- AppImage mounts read-only; SAC currently writes config/logs/`tool_cache` next to
  the executable (`get_app_dir()` in `steam_auto_cracker_gui.py`). This must fall
  back to `~/.config/SteamAutoCracker` when the app dir is not writable or `$APPIMAGE`
  is set.
- Steamless-KR v5.2.0 `Steamless-v5.2.0-linux.tar.gz` was verified locally:
  - contains a framework-dependent native launcher `Steamless.CLI` (net10.0) plus
    plugin DLLs;
  - requires the .NET 10 runtime on the host (verified failure: "You must install
    .NET to run this application.");
  - the tarball strips the execute bit — the updater must `chmod +x` after extract.
- Some distros lack FUSE; the README must document `--appimage-extract-and-run`
  as the fallback.
- Build on `ubuntu-22.04` (glibc 2.35) so the PyInstaller/AppImage output runs on
  nearly every distro from 2021 onward.

## Approaches considered

- **AppImage (chosen):** single file, no sandbox, arbitrary game-folder access,
  no store review. Fits "double-click on any distro".
- **Flatpak:** rejected — sandbox friction with arbitrary game folders and Flathub
  review process.
- **deb/rpm packages:** rejected — not universal, more maintenance per distro.

## Decided how (builder follows these)

1. `sac_lib/steam_install.py`: extend `discover_steam_roots` with Linux Steam roots:
   `~/.steam/steam`, `~/.local/share/Steam`,
   `~/.var/app/com.valvesoftware.Steam/.local/share/Steam` (Flatpak),
   `/snap/steam/common/.local/share/Steam` (Snap). Windows behavior unchanged.
2. `steam_auto_cracker_gui.py` `get_app_dir()`: when `$APPIMAGE` is set or the
   executable's directory is not writable, return `~/.config/SteamAutoCracker`
   (created on demand). Same for `sac_cli.py` if it has an equivalent helper.
3. `sac_lib/tool_updater.py` `update_steamless`: on Linux pick the
   `Steamless-<tag>-linux.tar.gz` asset, extract, `chmod +x` the `Steamless.CLI`
   binary, record it in metadata. Windows path unchanged.
4. `steam_auto_cracker_gui.py` Steamless flow (~line 702): replace the hard
   `os.name != "nt"` skip. On Linux, run the cached native `Steamless.CLI` through
   the existing `run_modern_steamless`; when it fails because .NET is missing, log
   a clear "Steamless needs the .NET 10 runtime on Linux" message and skip the
   executable (continue the crack). The legacy bundled `.exe` fallback stays
   Windows-only.
5. `sac_lib/steamless_runner.py`: POSIX-safe argument splitting on non-Windows
   (keep `creationflags` defaulting to 0).
6. New workflow job `build-linux-release` on `ubuntu-22.04`: PyInstaller one-file
   GUI + CLI, CLI smoke test (`--help`), GUI startup smoke test under `xvfb-run`,
   AppImage via appimagetool with a generated `.desktop` and an icon PNG produced
   from `icon_hashtag.ico`, package `Steam.Auto.Cracker.GUI.vX.Y.Z.x86_64.AppImage`
   and `steam_auto_cracker_cli-vX.Y.Z-linux.tar.gz`, write `.sha256` files, upload
   artifacts and attach to the same release as the Windows ZIP.
7. Docs: README (Linux download section, .NET 10 note for Steamless, FUSE
   fallback), BUILDING.md (Linux build instructions), CHANGELOG entry.

## Left to the builder

- Exact appimagetool invocation/flags and Type-2 vs FUSE-free packaging details.
- Icon PNG generation method in CI.
- Minor POSIX cleanups discovered while testing (e.g. path separators in restore
  or packaging code) as long as Windows behavior is unchanged.