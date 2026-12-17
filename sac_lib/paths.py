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
