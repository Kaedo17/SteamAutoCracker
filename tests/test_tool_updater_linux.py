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
