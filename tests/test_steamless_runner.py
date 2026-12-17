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
