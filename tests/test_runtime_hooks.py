import importlib.util
import os
import sys

import pytest

HOOK = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    ".github",
    "runtime_hooks",
    "tcl_module_path.py",
)


def _load_hook():
    spec = importlib.util.spec_from_file_location("tcl_module_path_hook", HOOK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_bundle(base):
    tcl8 = base / "_tcl_data" / "tcl8"
    tcl8.mkdir(parents=True)
    (tcl8 / "msgcat-1.6.1.tm").write_text("package provide msgcat 1.6.1")


def test_env_vars_point_at_bundled_tcl8_dir(tmp_path):
    _make_bundle(tmp_path)
    module = _load_hook()
    env = {}
    module.apply(env=env, meipass=str(tmp_path))
    expected = os.path.join(str(tmp_path), "_tcl_data", "tcl8")
    assert env["TCL8.6_TM_PATH"] == expected
    assert env["TCL8_6_TM_PATH"] == expected


def test_missing_bundle_leaves_env_alone(tmp_path):
    module = _load_hook()
    env = {"TCL8_6_TM_PATH": "keep-me"}
    module.apply(env=env, meipass=str(tmp_path))
    assert env["TCL8_6_TM_PATH"] == "keep-me"
    assert "TCL8.6_TM_PATH" not in env


def test_existing_env_not_overwritten(tmp_path):
    _make_bundle(tmp_path)
    module = _load_hook()
    env = {"TCL8_6_TM_PATH": "system-value"}
    module.apply(env=env, meipass=str(tmp_path))
    assert env["TCL8_6_TM_PATH"] == "system-value"


@pytest.mark.parametrize("var", ["TCL8.6_TM_PATH", "TCL8_6_TM_PATH"])
def test_apply_writes_os_environ(tmp_path, monkeypatch, var):
    _make_bundle(tmp_path)
    module = _load_hook()
    monkeypatch.delenv(var, raising=False)
    module.apply(env=os.environ, meipass=str(tmp_path))
    assert os.environ[var] == os.path.join(str(tmp_path), "_tcl_data", "tcl8")
