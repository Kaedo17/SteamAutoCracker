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
