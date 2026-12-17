# Universal Linux (AppImage) Build Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship a universal x86_64 Linux build of SteamAutoCracker — a double-click AppImage (GUI) plus a CLI tarball — attached to the same GitHub release as the Windows ZIP.

**Architecture:** All new logic goes in importable `sac_lib/` modules with pytest coverage; the GUI script (`steam_auto_cracker_gui.py`) builds its whole UI on import, so GUI wiring is verified by source regression asserts (the repo's existing CI pattern) plus an xvfb launch smoke test in the new Linux release job. Platform branching is centralized so Windows behavior is unchanged.

**Tech Stack:** Python 3.10+, PyInstaller (one-file), AppImage (appimagetool), GitHub Actions (`ubuntu-22.04`), pytest (new, CI-only), stdlib `tarfile`/`shlex`.

**Spec:** `docs/superpowers/specs/2026-12-17-linux-appimage-design.md`

## Global Constraints

- x86_64 Linux only; the Windows build/release flow is unchanged except attaching new artifacts to the same release.
- Build on `ubuntu-22.04` (glibc 2.35) so output runs on nearly every distro since 2021.
- Emulator DLLs installed into game folders stay Windows DLLs.
- Steamless on Linux uses the Steamless-KR native `Steamless.CLI` (needs host .NET 10 runtime); a missing runtime degrades to a logged skip, never a crash.
- The Steamless-KR Linux tarball strips the execute bit — extraction must `chmod +x` the CLI binary.
- AppImage mounts read-only — user data (config, logs, `tool_cache`) goes to `~/.config/SteamAutoCracker` when `$APPIMAGE` is set or the executable's directory is not writable.
- `steam_auto_cracker_gui.py` is a script (whole app runs on import) — never unit-test it by import; put testable logic in `sac_lib/` and verify GUI wiring with source asserts + the xvfb smoke test.
- Run pytest as `python -m pytest tests -q` from the repo root (puts repo root on `sys.path` so `import sac_lib` works).
- Do not delete or rewrite existing inline CI regression steps; add to them.
- Commit after every task. Do not bump `VERSION` (release tag stays whatever `VERSION` says).

## Review Focus

The spec implies these failure modes; each is pinned to a task's tests below:

1. Steam installed via Flatpak or Snap, or with secondary libraries in `libraryfolders.vdf` — the installed-games scan must still find games (Task 1).
2. First launch inside a read-only AppImage must not crash writing config/logs/`tool_cache` (Task 2, plus Task 5's AppImage smoke test).
3. Steamless binary present but .NET 10 runtime missing — GUI logs a clear message, counts the run truthfully, and still replaces DLLs (Task 4).
4. Steamless tarball with `./`-prefixed members, no execute bit, and a `../` traversal member — updater extracts safely and chmods the binary (Task 3).
5. Windows behavior unchanged — existing CI steps keep passing; new pure helpers default to Windows behavior when platform is not linux (Tasks 1–4).

---

### Task 1: pytest infrastructure + Linux Steam root detection

**Files:**
- Create: `tests/test_steam_install.py`
- Modify: `sac_lib/steam_install.py`
- Modify: `.github/workflows/ci.yml`

**Interfaces:**
- Consumes: nothing.
- Produces: `discover_steam_roots(extra_roots=None)` in `sac_lib/steam_install.py` now also returns Linux Steam roots (signature unchanged). CI runs `python -m pytest tests -q` on every push/PR.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_steam_install.py`:

```python
import os

from sac_lib.steam_install import discover_steam_roots


def _make_steam_root(base):
    steamapps = os.path.join(base, "steamapps")
    os.makedirs(steamapps)
    return base


def _simulate_linux(monkeypatch, home):
    # CI runs these tests on Windows; force the POSIX branch and home dir.
    monkeypatch.setattr(os, "name", "posix")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))


def test_linux_native_steam_root_is_discovered(tmp_path, monkeypatch):
    home = tmp_path / "home"
    root = _make_steam_root(str(home / ".local" / "share" / "Steam"))
    _simulate_linux(monkeypatch, home)
    found = discover_steam_roots()
    assert os.path.realpath(root) in [os.path.realpath(p) for p in found]


def test_linux_flatpak_root_is_discovered(tmp_path, monkeypatch):
    home = tmp_path / "home"
    flatpak = _make_steam_root(
        str(home / ".var" / "app" / "com.valvesoftware.Steam" / ".local" / "share" / "Steam")
    )
    _simulate_linux(monkeypatch, home)
    found = {os.path.realpath(p) for p in discover_steam_roots()}
    assert os.path.realpath(flatpak) in found
    # The snap root only exists on machines with that layout; must not blow up.
    assert isinstance(found, set)


def test_root_without_steamapps_is_ignored(tmp_path, monkeypatch):
    home = tmp_path / "home"
    os.makedirs(home / ".steam" / "steam")  # no steamapps inside
    _simulate_linux(monkeypatch, home)
    found = discover_steam_roots()
    assert all("steamapps" in os.listdir(p) for p in found)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pip install pytest && python -m pytest tests/test_steam_install.py -v`
Expected: `test_linux_native_steam_root_is_discovered` FAILS (no Linux roots yet); the other two may pass.

- [ ] **Step 3: Implement Linux roots in `discover_steam_roots`**

In `sac_lib/steam_install.py`, inside `discover_steam_roots`, after the Windows `candidates.extend([...])` block and before `if extra_roots:`, add:

```python
    if os.name != "nt":
        candidates.extend([
            os.path.expanduser("~/.steam/steam"),
            os.path.expanduser("~/.local/share/Steam"),
            os.path.expanduser("~/.var/app/com.valvesoftware.Steam/.local/share/Steam"),
            "/snap/steam/common/.local/share/Steam",
        ])
```

(`~/.steam/steam` is usually a symlink; the existing `_norm`/`normcase` dedupe handles it. The snap path simply won't exist on most machines — `os.path.isdir` filters it.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_steam_install.py -v`
Expected: all PASS.

- [ ] **Step 5: Add pytest to CI**

In `.github/workflows/ci.yml`, in the `python-checks` job, after "Install dependencies" add:

```yaml
      - name: Install pytest
        run: python -m pip install pytest

      - name: Run unit tests
        run: python -m pytest tests -q
```

- [ ] **Step 6: Verify full CI suite locally**

Run: `python -m compileall -q steam_auto_cracker_gui.py sac_cli.py sac_lib && python -m pytest tests -q`
Expected: compile OK, all tests pass.

- [ ] **Step 7: Commit**

```bash
git add tests/test_steam_install.py sac_lib/steam_install.py .github/workflows/ci.yml
git commit -m "Add Linux Steam root detection with pytest coverage"
```

---

### Task 2: Writable app directory (AppImage-safe config/logs/cache)

**Files:**
- Create: `sac_lib/paths.py`
- Create: `tests/test_paths.py`
- Modify: `steam_auto_cracker_gui.py` (`get_app_dir` at ~line 94, top-level error handler at ~line 1728)
- Modify: `sac_cli.py` (`_default_cache` at ~line 25)

**Interfaces:**
- Consumes: nothing.
- Produces: `sac_lib/paths.py::resolve_app_dir(frozen, exe_dir, source_dir, environ=None, home=None) -> str` — returns a writable directory for config/logs/`tool_cache`. GUI `get_app_dir()` and CLI `_default_cache()` both delegate to it.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_paths.py`:

```python
import os
import sys

from sac_lib.paths import resolve_app_dir


def test_source_run_uses_source_dir(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    exe = tmp_path / "dist" / "sac"
    exe.parent.mkdir()
    assert resolve_app_dir(False, str(exe), str(src), environ={}) == str(src)


def test_frozen_writable_uses_exe_dir(tmp_path):
    exe = tmp_path / "dist"
    exe.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    assert resolve_app_dir(
        True, str(exe), "/ignored", environ={}, home=str(home)
    ) == str(exe)


def test_appimage_env_forces_config_dir(tmp_path):
    exe = tmp_path / "dist"
    exe.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    result = resolve_app_dir(
        True, str(exe), "/ignored", environ={"APPIMAGE": "/x/SAC.AppImage"}, home=str(home)
    )
    assert result == os.path.join(str(home), ".config", "SteamAutoCracker")
    assert os.path.isdir(result)


def test_unwritable_exe_dir_falls_back_to_config_dir(tmp_path):
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        return  # root ignores permission bits
    exe = tmp_path / "dist"
    exe.mkdir()
    os.chmod(exe, 0o555)
    home = tmp_path / "home"
    home.mkdir()
    result = resolve_app_dir(True, str(exe), "/ignored", environ={}, home=str(home))
    assert result == os.path.join(str(home), ".config", "SteamAutoCracker")
    assert os.path.isdir(result)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_paths.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'sac_lib.paths'`.

- [ ] **Step 3: Implement `sac_lib/paths.py`**

```python
import os

CONFIG_DIRNAME = "SteamAutoCracker"


def resolve_app_dir(frozen, exe_dir, source_dir, environ=None, home=None):
    """Writable directory for config, logs and tool_cache.

    Source runs use source_dir. Frozen builds use exe_dir unless $APPIMAGE is
    set or exe_dir is not writable (read-only AppImage mount), in which case
    ~/.config/SteamAutoCracker is used and created on demand.
    """
    environ = os.environ if environ is None else environ
    if not frozen:
        return source_dir
    if not environ.get("APPIMAGE") and os.access(exe_dir, os.W_OK):
        return exe_dir
    base_home = home if home is not None else os.path.expanduser("~")
    config_dir = os.path.join(base_home, ".config", CONFIG_DIRNAME)
    os.makedirs(config_dir, exist_ok=True)
    return config_dir
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_paths.py -v`
Expected: all PASS.

- [ ] **Step 5: Wire the GUI and CLI to it**

In `steam_auto_cracker_gui.py`, add to the top-of-file `sac_lib` import block (near line 44, next to the other `from sac_lib...` imports):

```python
    from sac_lib.paths import resolve_app_dir
```

Replace the body of `get_app_dir()` (line ~94) with:

```python
    def get_app_dir():
        """Directory for writable user files such as config and logs."""
        if getattr(sys, "frozen", False):
            return resolve_app_dir(
                True, os.path.dirname(sys.executable), os.path.dirname(os.path.abspath(__file__))
            )
        return os.path.dirname(os.path.abspath(__file__))
```

In the top-level `except Exception:` handler (~line 1728), replace:

```python
    error_base = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
```

with (must survive import failure, so keep a fallback):

```python
    try:
        from sac_lib.paths import resolve_app_dir as _resolve_app_dir
        error_base = _resolve_app_dir(
            getattr(sys, "frozen", False),
            os.path.dirname(sys.executable),
            os.path.dirname(os.path.abspath(__file__)),
        )
    except Exception:
        error_base = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
```

In `sac_cli.py`, add `from sac_lib.paths import resolve_app_dir` to the imports and replace `_default_cache`:

```python
def _default_cache():
    return os.path.join(
        resolve_app_dir(
            getattr(sys, "frozen", False),
            os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else "",
            os.path.dirname(os.path.abspath(__file__)),
        ),
        "tool_cache",
    )
```

- [ ] **Step 6: Add CI source regression + verify**

Add a step to `.github/workflows/ci.yml` (after the existing "Regression test completion status" step), following the same pattern:

```yaml
      - name: Regression test AppImage-safe app dir
        shell: python
        run: |
          from pathlib import Path
          source = Path("steam_auto_cracker_gui.py").read_text(encoding="utf-8")
          assert "resolve_app_dir" in source
          cli = Path("sac_cli.py").read_text(encoding="utf-8")
          assert "resolve_app_dir" in cli
          print("app dir regression OK")
```

Run: `python -m compileall -q steam_auto_cracker_gui.py sac_cli.py sac_lib && python -m pytest tests -q && python sac_cli.py --help`
Expected: compile OK, tests pass, CLI help prints.

- [ ] **Step 7: Commit**

```bash
git add sac_lib/paths.py tests/test_paths.py steam_auto_cracker_gui.py sac_cli.py .github/workflows/ci.yml
git commit -m "Use writable XDG app dir so AppImage read-only mount works"
```

---

### Task 3: Platform-aware Steamless updater (linux tar.gz, chmod +x)

**Files:**
- Modify: `sac_lib/tool_updater.py`
- Create: `tests/test_tool_updater_linux.py`

**Interfaces:**
- Consumes: existing `_safe_join`, `_pick_asset`, `_download`, `_latest_release`, `_write_metadata`, `steamless_cache_dir`, `get_cached_steamless_executable` (all unchanged signatures).
- Produces:
  - `_extract_tar_gz(archive: str, destination: str) -> None` — safe tar.gz extraction (pre-checks every member with `_safe_join`, then `tarfile.extractall`).
  - `_steamless_asset_names(tag: str, platform_name: str | None = None) -> list[str]` — `["Steamless-<tag>-linux.tar.gz"]` when platform is linux (`"linux"` in `sys.platform`), else `["Steamless-<tag>-windows.zip"]`.
  - `update_steamless(cache_root)` — now platform-aware; on linux extracts the tar.gz, finds `Steamless.CLI` (no `.exe`), `chmod 0o755` it, records `executable` in metadata. Metadata shape unchanged.

- [ ] **Step 1: Write the failing tests**

Create `tests/test_tool_updater_linux.py`:

```python
import io
import json
import os
import stat
import sys
import tarfile
import tempfile

import pytest

from sac_lib import tool_updater
from sac_lib.tool_updater import (
    ToolUpdateError,
    _extract_tar_gz,
    _steamless_asset_names,
    get_cached_steamless_executable,
    update_steamless,
)


def _make_tar_gz(path, members):
    with tarfile.open(path, "w:gz") as tar:
        for name, data, mode in members:
            info = tarfile.TarInfo(name)
            info.mode = mode if mode is not None else 0o644
            payload = data.encode("utf-8")
            info.size = len(payload)
            tar.addfile(info, io.BytesIO(payload))


def test_asset_names_platform_branching():
    assert _steamless_asset_names("v5.2.0", "linux") == ["Steamless-v5.2.0-linux.tar.gz"]
    assert _steamless_asset_names("v5.2.0", "win32") == ["Steamless-v5.2.0-windows.zip"]
    assert _steamless_asset_names("v5.2.0", None) == _steamless_asset_names("v5.2.0", sys.platform)


def test_extract_tar_gz_strips_nothing_but_extracts(tmp_path):
    archive = str(tmp_path / "s.tar.gz")
    _make_tar_gz(archive, [("./Steamless.CLI", "bin", 0o644)])
    dest = tmp_path / "out"
    dest.mkdir()
    _extract_tar_gz(archive, str(dest))
    assert (dest / "Steamless.CLI").is_file()


def test_extract_tar_gz_rejects_traversal(tmp_path):
    archive = str(tmp_path / "s.tar.gz")
    _make_tar_gz(archive, [("../escape.txt", "x", 0o644)])
    dest = tmp_path / "out"
    dest.mkdir()
    with pytest.raises(ToolUpdateError):
        _extract_tar_gz(archive, str(dest))


def test_update_steamless_linux_extracts_and_chmods(tmp_path, monkeypatch):
    cache = tmp_path / "cache"
    payload = str(tmp_path / "payload.tar.gz")
    _make_tar_gz(payload, [("./Steamless.CLI", "x", 0o644), ("./Plugins/p.dll", "y", 0o644)])

    release = {
        "tag_name": "v5.2.0",
        "assets": [
            {
                "name": "Steamless-v5.2.0-linux.tar.gz",
                "browser_download_url": "https://example.invalid/s.tar.gz",
                "size": os.path.getsize(payload),
                "digest": "",
            }
        ],
    }

    monkeypatch.setattr(tool_updater, "_latest_release", lambda repo: release)

    def fake_download(url, destination, expected_size=0, expected_digest=""):
        import shutil as _sh
        _sh.copyfile(payload, destination)
        return "0" * 64

    monkeypatch.setattr(tool_updater, "_download", fake_download)
    monkeypatch.setattr(tool_updater.sys, "platform", "linux", raising=False)

    metadata = update_steamless(str(cache))

    assert metadata["asset"] == "Steamless-v5.2.0-linux.tar.gz"
    exe = get_cached_steamless_executable(str(cache))
    assert exe is not None and exe.endswith("Steamless.CLI")
    assert os.access(exe, os.X_OK)
```

Note for the implementer: `update_steamless` must read the platform via `sys.platform` through a module-level `import sys` in `tool_updater.py` so the monkeypatch above works; pass `sys.platform` (not `os.name`) into `_steamless_asset_names`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_tool_updater_linux.py -v`
Expected: FAIL — `ImportError` on `_extract_tar_gz` / `_steamless_asset_names`.

- [ ] **Step 3: Implement in `sac_lib/tool_updater.py`**

Add `import sys` and `import tarfile` to the imports. Add:

```python
def _extract_tar_gz(archive, destination):
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar.getmembers():
            _safe_join(destination, member.name)
        tar.extractall(destination)


def _steamless_asset_names(tag, platform_name=None):
    platform_name = sys.platform if platform_name is None else platform_name
    if "linux" in platform_name:
        return [f"Steamless-{tag}-linux.tar.gz"]
    return [f"Steamless-{tag}-windows.zip"]
```

Rework `update_steamless(cache_root)` (keep its structure and staging pattern):
- `asset_name` list comes from `_steamless_asset_names(tag)`.
- After download, branch on the asset name: if it ends with `.tar.gz`, extract with `_extract_tar_gz`; else `_extract_zip` as today. Use the same boolean (e.g. `is_tar_gz = asset["name"].endswith(".tar.gz")`) for the steps below.
- Executable search: when `is_tar_gz`, `_find_file(staging, "Steamless.CLI")` (the linux asset has no `.exe`; `"Steamless.CLI.dll"` casefolds to a different name so it cannot false-match); on Windows keep the current `"Steamless.CLI.exe"`/`"Steamless.exe"` search.
- When `is_tar_gz` and an executable was found: `os.chmod(executable, 0o755)` (the tarball strips the execute bit — verified against Steamless-KR v5.2.0).
- Metadata and staging/replace logic unchanged.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python -m pytest tests/test_tool_updater_linux.py -v`
Expected: all PASS. Then run the full suite: `python -m pytest tests -q` — all PASS.

- [ ] **Step 5: Verify the Windows path is untouched**

Run: `python -c "from sac_lib.tool_updater import _steamless_asset_names; print(_steamless_asset_names('v5.2.0', 'win32'))"`
Expected: `['Steamless-v5.2.0-windows.zip']`. Also run the existing inline "verified tool updater helpers" CI block logic mentally against `_pick_asset`/`get_cached_steamless_executable` — unchanged.

- [ ] **Step 6: Commit**

```bash
git add sac_lib/tool_updater.py tests/test_tool_updater_linux.py
git commit -m "Make Steamless updater platform-aware for Linux tar.gz assets"
```

---

### Task 4: Run Steamless on Linux in the GUI (graceful .NET-missing skip)

**Files:**
- Modify: `sac_lib/steamless_runner.py`
- Modify: `steam_auto_cracker_gui.py` (Steamless section, lines ~683–801)
- Create: `tests/test_steamless_runner.py`
- Modify: `.github/workflows/ci.yml`

**Interfaces:**
- Consumes: `get_cached_steamless_executable(get_tool_cache_dir())` (GUI, unchanged), `run_modern_steamless(executable, target, options="", timeout=180) -> dict` with keys `returncode`, `stdout`, `stderr`, `output_path`, `unpacked` (unchanged signature).
- Produces:
  - `steamless_runner.steamless_missing_runtime(result: dict) -> bool` — True when `result["stderr"]`/`result["stdout"]` contains `"You must install .NET"` (the verified .NET-apphost failure message).
  - `run_modern_steamless` splits `options` with `posix=True` on POSIX, `posix=False` on Windows.
  - GUI: on non-Windows, Steamless runs from the cached native binary only; no legacy bundled-`.exe` fallback; a missing runtime logs `- Steamless needs the .NET 10 runtime on Linux; skipping <file>.` and counts `steamless_failed += 1`, then continues the crack (DLL replacement proceeds).

- [ ] **Step 1: Write the failing tests**

Create `tests/test_steamless_runner.py`:

```python
import shlex

import pytest

from sac_lib import steamless_runner
from sac_lib.steamless_runner import run_modern_steamless, steamless_missing_runtime, _split_options


def test_missing_runtime_detection():
    assert steamless_missing_runtime({"stderr": "You must install .NET to run this application.", "stdout": ""})
    assert steamless_missing_runtime({"stderr": "", "stdout": "You must install .NET"})
    assert not steamless_missing_runtime({"stderr": "boom", "stdout": ""})
    assert not steamless_missing_runtime({"stderr": "", "stdout": ""})


def test_split_options_posix(tmp_path, monkeypatch):
    monkeypatch.setattr(steamless_runner.os, "name", "posix")
    assert _split_options('-q "a b"') == ["-q", "a b"]


def test_split_options_windows(monkeypatch):
    monkeypatch.setattr(steamless_runner.os, "name", "nt")
    assert _split_options('-q "a b"') == ["-q", '"a b"']


def test_run_modern_steamless_missing_files(tmp_path):
    with pytest.raises(FileNotFoundError):
        run_modern_steamless(str(tmp_path / "nope"), str(tmp_path / "nope2"))
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python -m pytest tests/test_steamless_runner.py -v`
Expected: FAIL — `ImportError` on `steamless_missing_runtime`; posix split test fails on Windows (returns `'"a b"'`).

- [ ] **Step 3: Implement in `sac_lib/steamless_runner.py`**

Add:

```python
def steamless_missing_runtime(result):
    """True when the .NET apphost reported a missing runtime."""
    text = (result.get("stderr") or "") + (result.get("stdout") or "")
    return "You must install .NET" in text
```

Change `_split_options` to:

```python
def _split_options(options):
    if not options:
        return []
    return shlex.split(str(options), posix=(os.name == "posix"))
```

- [ ] **Step 4: Rework the GUI Steamless block**

In `steam_auto_cracker_gui.py`, add `steamless_missing_runtime` to the existing `from sac_lib.steamless_runner import run_modern_steamless` import.

Replace the platform skip at lines ~697–705:

```python
                    cached_steamless = get_cached_steamless_executable(get_tool_cache_dir())
                    steamless_path = (
                        cached_steamless
                        or get_resource_path(os.path.join("Steamless_CLI", "Steamless.CLI.exe"))
                    )
                    if os.name != "nt":
                        update_logs("- Steamless is Windows-only; skipping this executable on the current platform.")
                        root.update()
                        continue
```

with:

```python
                    cached_steamless = get_cached_steamless_executable(get_tool_cache_dir())
                    steamless_path = (
                        cached_steamless
                        or get_resource_path(os.path.join("Steamless_CLI", "Steamless.CLI.exe"))
                    )
                    if os.name != "nt":
                        # Linux: only the cached native Steamless binary can run.
                        # The bundled Steamless_CLI/Steamless.CLI.exe is Windows-only.
                        if not cached_steamless:
                            update_logs(
                                f"- No updated Steamless found for Linux; skipping {fileName}. "
                                "Use Settings -> Update Steamless (requires the .NET 10 runtime on Linux)."
                            )
                            root.update()
                            continue
```

Then, inside the `if cached_steamless:` modern-run branch, add a POSIX-specific failure path: where the Windows code falls through to the legacy bundled-`.exe` path after a failed modern run (~line 765), guard the legacy fallback so it only runs on Windows, and on POSIX log + count + `continue`:

```python
                        if os.name != "nt":
                            steamless_failed += 1
                            detail = (result["stderr"] or result["stdout"]).strip()
                            if steamless_missing_runtime(result):
                                update_logs(
                                    f"- Steamless needs the .NET 10 runtime on Linux; skipping {fileName}. "
                                    "Install the .NET 10 runtime, or continue without Steamless."
                                )
                            else:
                                update_logs(f"- Steamless did not unpack {fileName}; skipping on Linux.")
                                if detail:
                                    update_logs("\n  " + detail.splitlines()[-1])
                            root.update()
                            continue
```

Place this immediately after the `if result["unpacked"]:` success block (which is shared with Windows) and before the Windows fall-through to the legacy path. Do not alter the Windows control flow.

Also grep the GUI for any other user-facing "Windows-only" strings about Steamless (e.g. in Settings or tooltips) and update wording if found.

- [ ] **Step 5: Run tests + add CI source regression**

Run: `python -m pytest tests/test_steamless_runner.py -v` → all PASS; `python -m pytest tests -q` → all PASS; `python -m compileall -q steam_auto_cracker_gui.py`.

Add to `.github/workflows/ci.yml` (next to the other source-regression steps):

```yaml
      - name: Regression test Linux Steamless flow
        shell: python
        run: |
          from pathlib import Path
          source = Path("steam_auto_cracker_gui.py").read_text(encoding="utf-8")
          assert "steamless_missing_runtime" in source
          assert ".NET 10 runtime on Linux" in source
          assert "Steamless is Windows-only" not in source
          print("linux steamless regression OK")
```

- [ ] **Step 6: Commit**

```bash
git add sac_lib/steamless_runner.py steam_auto_cracker_gui.py tests/test_steamless_runner.py .github/workflows/ci.yml
git commit -m "Run Steamless on Linux via cached native binary with graceful .NET skip"
```

---

### Task 5: Linux release workflow (AppImage + CLI tarball on the same release)

**Files:**
- Modify: `.github/workflows/build-release.yml`

**Interfaces:**
- Consumes: `VERSION` parsed from `steam_auto_cracker_gui.py`; artifacts from Tasks 1–4; the Windows job's release (this job `needs: build-release` so the release exists before attaching).
- Produces: release assets `Steam.Auto.Cracker.GUI.v<VERSION>.x86_64.AppImage`, `Steam.Auto.Cracker.GUI.v<VERSION>.x86_64.AppImage.sha256`, `steam_auto_cracker_cli-v<VERSION>-linux.tar.gz`, `steam_auto_cracker_cli-v<VERSION>-linux.tar.gz.sha256`, plus a CI artifact named `SteamAutoCracker-<VERSION>-linux`.

- [ ] **Step 1: Add the `build-linux-release` job**

Append a second job to `.github/workflows/build-release.yml`:

```yaml
  build-linux-release:
    needs: build-release
    runs-on: ubuntu-22.04

    steps:
      - name: Check out release source
        uses: actions/checkout@v4
        with:
          ref: ${{ startsWith(github.ref_name, 'build-smoke-') && github.ref_name || 'main' }}

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.10"

      - name: Install build dependencies
        run: |
          python -m pip install --upgrade pip
          python -m pip install -r requirements.txt
          python -m pip install pyinstaller pytest

      - name: Read application version
        id: version
        run: |
          version=$(grep -oP 'VERSION = "\K[^"]+' steam_auto_cracker_gui.py | head -1)
          if [ -z "$version" ]; then echo "Could not find VERSION" >&2; exit 1; fi
          echo "version=$version" >> "$GITHUB_OUTPUT"
          echo "tag=v$version" >> "$GITHUB_OUTPUT"
          echo "appimage=Steam.Auto.Cracker.GUI.v${version}.x86_64.AppImage" >> "$GITHUB_OUTPUT"
          echo "clitar=steam_auto_cracker_cli-v${version}-linux.tar.gz" >> "$GITHUB_OUTPUT"

      - name: Run unit tests
        run: python -m pytest tests -q

      - name: Build one-file Linux GUI binary
        run: |
          pyinstaller --noconfirm --clean --onefile --windowed \
            --name steam_auto_cracker_gui \
            --add-data "sac_emu:sac_emu" \
            --add-data "Steamless_CLI:Steamless_CLI" \
            --add-data "icon_hashtag.ico:." \
            --collect-all tkinterdnd2 \
            --collect-all ttkbootstrap \
            --collect-all py7zr \
            --runtime-hook ".github/runtime_hooks/ttkbootstrap_tk_constants.py" \
            steam_auto_cracker_gui.py
          test -f dist/steam_auto_cracker_gui

      - name: Build maintenance CLI
        run: |
          pyinstaller --noconfirm --clean --onefile --console \
            --name steam_auto_cracker_cli \
            --collect-all py7zr \
            sac_cli.py
          test -f dist/steam_auto_cracker_cli

      - name: Smoke test maintenance CLI
        run: ./dist/steam_auto_cracker_cli --help

      - name: Smoke test compiled GUI startup
        run: |
          xvfb-run -a ./dist/steam_auto_cracker_gui &
          pid=$!
          sleep 5
          if ! kill -0 "$pid" 2>/dev/null; then
            cat error.log error_tkinter.log 2>/dev/null || true
            exit 1
          fi
          kill "$pid"; wait "$pid" 2>/dev/null || true

      - name: Package AppImage
        run: |
          appdir="SteamAutoCracker.AppDir"
          mkdir -p "$appdir/usr/bin" "$appdir/usr/share/icons/hicolor/256x256/apps" "$appdir/usr/share/applications"
          cp dist/steam_auto_cracker_gui "$appdir/usr/bin/"
          convert icon_hashtag.ico -resize 256x256 "$appdir/steamautocracker.png"
          cp "$appdir/steamautocracker.png" "$appdir/usr/share/icons/hicolor/256x256/apps/"
          cat > "$appdir/usr/share/applications/steam_auto_cracker_gui.desktop" <<'DESKTOP'
          [Desktop Entry]
          Type=Application
          Name=SteamAutoCracker
          Exec=steam_auto_cracker_gui
          Icon=steamautocracker
          Categories=Game;
          DESKTOP
          cp "$appdir/usr/share/applications/steam_auto_cracker_gui.desktop" "$appdir/"
          cat > "$appdir/AppRun" <<'APPRUN'
          #!/bin/sh
          HERE="$(dirname "$(readlink -f "$0")")"
          exec "$HERE/usr/bin/steam_auto_cracker_gui" "$@"
          APPRUN
          chmod +x "$appdir/AppRun"
          wget -q https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage -O appimagetool
          chmod +x appimagetool
          mkdir -p release
          ARCH=x86_64 ./appimagetool --no-applink "$appdir" "release/${{ steps.version.outputs.appimage }}"
          test -f "release/${{ steps.version.outputs.appimage }}"

      - name: Smoke test AppImage startup
        run: |
          xvfb-run -a "./${{ steps.version.outputs.appimage }}" --appimage-extract-and-run &
          pid=$!
          sleep 8
          if ! kill -0 "$pid" 2>/dev/null; then
            exit 1
          fi
          kill "$pid"; wait "$pid" 2>/dev/null || true

      - name: Package CLI tarball
        run: |
          mkdir -p release
          tar -czf "release/${{ steps.version.outputs.clitar }}" -C dist steam_auto_cracker_cli

      - name: Write SHA-256 files
        run: |
          cd release
          for f in "${{ steps.version.outputs.appimage }}" "${{ steps.version.outputs.clitar }}"; do
            sha256sum "$f" | awk '{print $1 "  " $2}' > "$f.sha256"
          done
          ls -la; cat *.sha256

      - name: Upload build artifact
        uses: actions/upload-artifact@v4
        with:
          name: SteamAutoCracker-${{ steps.version.outputs.version }}-linux
          path: |
            release/${{ steps.version.outputs.appimage }}
            release/${{ steps.version.outputs.appimage }}.sha256
            release/${{ steps.version.outputs.clitar }}
            release/${{ steps.version.outputs.clitar }}.sha256
          if-no-files-found: error

      - name: Publish or update GitHub release
        if: startsWith(github.ref_name, 'publish-v') || inputs.publish == true
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          gh release upload "${{ steps.version.outputs.tag }}" \
            "release/${{ steps.version.outputs.appimage }}" \
            "release/${{ steps.version.outputs.appimage }}.sha256" \
            "release/${{ steps.version.outputs.clitar }}" \
            "release/${{ steps.version.outputs.clitar }}.sha256" \
            --clobber
```

Notes for the implementer:
- Heredoc indentation inside YAML `run:` blocks: the `DESKTOP`/`APPRUN` delimiters and body must not be indented in a way bash mishandles — verify by running the packaged job or `bash -n` on an extracted copy; adjust to `<<-'DESKTOP'`-free flat heredocs if needed.
- Keep the Windows job byte-for-byte unchanged except nothing (it already publishes; the Linux job only uploads).
- `ubuntu-22.04` ships libfuse2, so appimagetool runs directly; the AppImage smoke test uses `--appimage-extract-and-run` anyway for determinism.

- [ ] **Step 2: Validate the workflow syntax**

Run: `python -c "import yaml,sys; yaml.safe_load(open('.github/workflows/build-release.yml')); print('YAML OK')"`
Expected: `YAML OK` (install pyyaml first if missing).

- [ ] **Step 3: Push a smoke branch and watch CI**

```bash
git checkout -b build-smoke-linux-appimage
git push -u origin build-smoke-linux-appimage
gh run list --branch build-smoke-linux-appimage --limit 2
gh run watch <run-id> --exit-status
```

Expected: both `build-release` (Windows) and `build-linux-release` jobs succeed; the `SteamAutoCracker-<VERSION>-linux` artifact contains the AppImage, CLI tarball, and both `.sha256` files. If the AppImage or GUI smoke step fails, read the job logs, fix, and re-push to the same smoke branch.

- [ ] **Step 4: Switch back to main**

```bash
git checkout main
```

(The smoke branch stays on the remote as evidence; delete it only if the user asks.)

- [ ] **Step 5: Commit**

```bash
git add .github/workflows/build-release.yml
git commit -m "Add universal Linux AppImage + CLI release job"
```

---

### Task 6: Documentation (README, BUILDING, CHANGELOG, release notes)

**Files:**
- Modify: `README.md`
- Modify: `BUILDING.md`
- Modify: `CHANGELOG.md`
- Modify: `RELEASE_NOTES.md`

**Interfaces:**
- Consumes: artifact names from Task 5.
- Produces: user-facing docs only; no code.

- [ ] **Step 1: Update README.md**

- In **Download**: state that the release contains the Windows ZIP and, for Linux, `Steam.Auto.Cracker.GUI.vX.Y.Z.x86_64.AppImage` (double-click to run; if the system lacks FUSE, run `./Steam.Auto.Cracker.GUI...AppImage --appimage-extract-and-run`) and `steam_auto_cracker_cli-vX.Y.Z-linux.tar.gz`.
- In **Requirements → Compiled build**: add "Linux: x86_64; Steamless DRM removal additionally requires the .NET 10 runtime (everything else works without it)."
- In **External tool updates**: note the Linux updater downloads the native Steamless-KR Linux build.
- Keep the existing tone and badge block untouched.

- [ ] **Step 2: Update BUILDING.md**

Add a "Linux" section: PyInstaller commands with colon-separated `--add-data`, the AppImage packaging steps (AppDir layout, `.desktop`, `AppRun`, appimagetool), the CLI tarball command, and the note that the release workflow does all of this on `ubuntu-22.04`.

- [ ] **Step 3: Update CHANGELOG.md and RELEASE_NOTES.md**

Follow the existing CHANGELOG format (read the top of the file first). Add an entry describing: universal Linux AppImage + CLI release, Linux Steam library detection (native/Flatpak/Snap), AppImage-safe config location, native Steamless on Linux with .NET 10 requirement and graceful skip. Update RELEASE_NOTES.md so the next published release mentions the Linux artifacts.

- [ ] **Step 4: Verify docs build sanity and commit**

Run: `grep -n "AppImage" README.md BUILDING.md CHANGELOG.md RELEASE_NOTES.md`
Expected: matches in all four files.

```bash
git add README.md BUILDING.md CHANGELOG.md RELEASE_NOTES.md
git commit -m "Document the universal Linux build"
```

---

## Final verification (after all tasks)

- [ ] `python -m compileall -q steam_auto_cracker_gui.py sac_cli.py sac_lib` — clean.
- [ ] `python -m pytest tests -q` — all pass.
- [ ] `python sac_cli.py --help` and `python sac_cli.py list-installed --json` — run without error.
- [ ] `git log --oneline main` shows one commit per task plus the spec commit; working tree clean (`git status`).
- [ ] GitHub Actions run on `build-smoke-linux-appimage` is green for both jobs (Task 5, Step 3).
