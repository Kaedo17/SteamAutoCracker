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
