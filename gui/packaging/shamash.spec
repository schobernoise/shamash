import os

from PyInstaller.utils.hooks import collect_data_files, copy_metadata

import shamash

APPS = os.path.join(os.path.dirname(shamash.__file__), "apps")
REPO = os.path.dirname(SPECPATH)
SHARED_DATAS = (
    collect_data_files("shamash")
    + copy_metadata("shamash-core")
    + copy_metadata("shamash-gui")
    + copy_metadata("shamash-orogen")
    + copy_metadata("naturedynamics")
    + [(APPS, "shamash/apps")]
    + [(os.path.join(REPO, name), ".") for name in ("LICENSE", "THIRD_PARTY.md")]
    + [(os.path.join(REPO, "licenses"), "licenses")]
)
GUI_DATAS = collect_data_files("shamash_gui")
EXCLUDES = ["scipy", "matplotlib", "PIL", "PySide6.QtDBus", "PySide6.QtNetwork"]
DROPPED = (
    "PySide6/Qt/translations/",
    "platformthemes/libqgtk3",
    "platformthemes/libqxdgdesktopportal",
    "platforms/libqeglfs",
    "platforms/libqlinuxfb",
    "platforms/libqminimal",
    "platforms/libqvkkhrdisplay",
    "platforms/libqvnc",
    "egldeviceintegrations/",
    "platforminputcontexts/libibus",
    "generic/libqevdev",
    "generic/libqtuiotouch",
    "imageformats/libqicns",
    "imageformats/libqtga",
    "imageformats/libqtiff",
    "imageformats/libqwbmp",
    "imageformats/libqwebp",
)
DROPPED_LIBRARIES = (
    "libQt6EglFSDeviceIntegration.so.6",
    "libQt6EglFsKmsSupport.so.6",
    "libQt6Network.so.6",
)
HOST_LIBRARIES = ("libfontconfig.so.1", "libfreetype.so.6")


def kept(entries):
    return [
        e
        for e in entries
        if not any(p in e[0].replace(os.sep, "/") for p in DROPPED)
        and os.path.basename(e[0]) not in HOST_LIBRARIES + DROPPED_LIBRARIES
    ]


def onefile(entry, name, console, datas):
    analysis = Analysis([os.path.join(SPECPATH, entry)], datas=datas, excludes=EXCLUDES)
    analysis.binaries = kept(analysis.binaries)
    analysis.datas = kept(analysis.datas)
    return EXE(
        PYZ(analysis.pure),
        analysis.scripts,
        analysis.binaries,
        analysis.datas,
        name=name,
        console=console,
        icon=os.path.join(SPECPATH, "shamash.ico"),
    )


onefile("entry_cli.py", "shamash", console=True, datas=SHARED_DATAS)
onefile("entry_gui.py", "shamash-gui", console=False, datas=SHARED_DATAS + GUI_DATAS)
