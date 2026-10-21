import os

from PyInstaller.utils.hooks import collect_data_files, copy_metadata

import shamash

APPS = os.path.join(os.path.dirname(shamash.__file__), "apps")
REPO = os.path.dirname(SPECPATH)
DATAS = (
    collect_data_files("shamash")
    + collect_data_files("shamash_gui")
    + copy_metadata("shamash-core")
    + copy_metadata("shamash-gui")
    + copy_metadata("shamash-orogen")
    + copy_metadata("naturedynamics")
    + [(APPS, "shamash/apps")]
    + [(os.path.join(REPO, name), ".") for name in ("LICENSE", "THIRD_PARTY.md")]
    + [(os.path.join(REPO, "licenses"), "licenses")]
)
EXCLUDES = ["scipy", "matplotlib", "PIL", "PySide6.QtDBus", "PySide6.QtNetwork"]
DROPPED_PLUGINS = ("platformthemes/libqgtk3", "platformthemes/libqxdgdesktopportal")
HOST_LIBRARIES = ("libfontconfig.so.1", "libfreetype.so.6")


def kept(binaries):
    return [
        b
        for b in binaries
        if not any(p in b[0].replace(os.sep, "/") for p in DROPPED_PLUGINS)
        and os.path.basename(b[0]) not in HOST_LIBRARIES
    ]


def onefile(entry, name, console):
    analysis = Analysis([os.path.join(SPECPATH, entry)], datas=DATAS, excludes=EXCLUDES)
    analysis.binaries = kept(analysis.binaries)
    return EXE(
        PYZ(analysis.pure),
        analysis.scripts,
        analysis.binaries,
        analysis.datas,
        name=name,
        console=console,
        icon=os.path.join(SPECPATH, "shamash.ico"),
    )


onefile("entry_cli.py", "shamash", console=True)
onefile("entry_gui.py", "shamash-gui", console=False)
