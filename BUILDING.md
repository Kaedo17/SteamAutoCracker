# Building SteamAutoCracker

The release workflow builds two Windows executables with PyInstaller:

- `steam_auto_cracker_gui.exe`
- `steam_auto_cracker_cli.exe`

## Requirements

- Windows
- Python 3.10+
- dependencies from `requirements.txt`
- PyInstaller

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install pyinstaller
```

## GUI

Run from the repository root:

```powershell
pyinstaller --noconfirm --clean --onefile --windowed `
  --name steam_auto_cracker_gui `
  --icon icon_hashtag.ico `
  --add-data "sac_emu;sac_emu" `
  --add-data "Steamless_CLI;Steamless_CLI" `
  --add-data "icon_hashtag.ico;." `
  --collect-all tkinterdnd2 `
  --collect-all ttkbootstrap `
  --runtime-hook ".github/runtime_hooks/ttkbootstrap_tk_constants.py" `
  steam_auto_cracker_gui.py
```

Output: `dist\steam_auto_cracker_gui.exe`

## CLI

```powershell
pyinstaller --noconfirm --clean --onefile --console `
  --name steam_auto_cracker_cli `
  sac_cli.py
```

Output: `dist\steam_auto_cracker_cli.exe`

## Linux

The release workflow builds the Linux artifacts on `ubuntu-22.04` (glibc 2.35, so the output runs on nearly every distro from 2021 on). To build manually on Linux:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install pyinstaller
```

GUI (note the colon-separated `--add-data` on Linux; the hidden import is required because the frozen `_imagingtk` extension loads `PIL._tkinter_finder` at startup and PyInstaller does not collect it automatically):

```bash
pyinstaller --noconfirm --clean --onefile --windowed \
  --name steam_auto_cracker_gui \
  --hidden-import PIL._tkinter_finder \
  --add-data "sac_emu:sac_emu" \
  --add-data "Steamless_CLI:Steamless_CLI" \
  --add-data "icon_hashtag.ico:." \
  --collect-all tkinterdnd2 \
  --collect-all ttkbootstrap \
  --collect-all py7zr \
  --runtime-hook ".github/runtime_hooks/ttkbootstrap_tk_constants.py" \
  --runtime-hook ".github/runtime_hooks/tcl_module_path.py" \
  steam_auto_cracker_gui.py
```

CLI:

```bash
pyinstaller --noconfirm --clean --onefile --console \
  --name steam_auto_cracker_cli \
  --collect-all py7zr \
  sac_cli.py
```

AppImage packaging: place the GUI binary in an AppDir (`usr/bin/steam_auto_cracker_gui`), add a `.desktop` file and an `AppRun` script that execs the binary, convert the icon with an explicit frame specifier (`icon_hashtag.ico[2]` is the largest frame; ImageMagick 6 silently writes nothing for the multi-frame file without one), then run:

```bash
convert "icon_hashtag.ico[2]" -resize 256x256 steamautocracker.png
ARCH=x86_64 ./appimagetool SteamAutoCracker.AppDir Steam.Auto.Cracker.GUI.vX.Y.Z.x86_64.AppImage
```

CLI tarball:

```bash
tar -czf steam_auto_cracker_cli-vX.Y.Z-linux.tar.gz -C dist steam_auto_cracker_cli
```

Steamless on Linux uses the native Steamless-KR build (downloaded by the in-app updater) and requires the .NET 10 runtime on the host.

## Release workflow

`.github/workflows/build-release.yml` installs dependencies, builds both executables, smoke-tests the CLI, launches the compiled GUI to catch startup crashes, creates the ZIP/checksum, uploads the artifact and publishes from `publish-v*` branches.

The ZIP contains both executables plus README, CHANGELOG and LICENSE.

The `tcl_module_path` hook is required on Linux: without it the frozen app only finds Tcl modules
(such as `msgcat`, which ttkbootstrap needs at startup) if the host system happens to have Tcl 8
installed, and crashes on distros that ship only Tcl 9.
