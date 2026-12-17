"""Runtime compatibility: make Tcl find its bundled module tree in frozen builds.

PyInstaller extracts the Tcl 8 module tree to ``sys._MEIPASS/_tcl_data/tcl8``
but Tcl's module path (``::tcl::tm::Defaults`` in ``tm.tcl``) never looks
inside ``_tcl_data``; it searches ``<dirname(tcl_library)>/tcl8/<major.minor>``
and the host system's Tcl tree. On hosts without a system Tcl 8 installation
(for example recent Fedora releases), ``package require msgcat`` then fails and
Tk installs a minimal fallback msgcat that lacks ``::msgcat::mcmset``, which
ttkbootstrap calls at startup.

This hook points Tcl's documented ``TCL<major.minor>_TM_PATH`` environment
variables at the bundled module tree so ``package require msgcat`` (and every
other Tcl module) resolves from the application itself, on any host.
"""

import os
import sys

TCL_DATA = os.path.join("_tcl_data", "tcl8")


def apply(env=None, meipass=None):
    """Add the bundled Tcl module directory to the Tcl module path vars."""
    environ = os.environ if env is None else env
    base = getattr(sys, "_MEIPASS", None) if meipass is None else meipass
    if not base:
        return  # not a frozen build
    modules_dir = os.path.join(base, TCL_DATA)
    if not os.path.isdir(modules_dir):
        return
    # tm.tcl checks both spellings for each minor version; set both.
    for name in ("TCL8.6_TM_PATH", "TCL8_6_TM_PATH"):
        if name not in environ:
            environ[name] = modules_dir


apply()
