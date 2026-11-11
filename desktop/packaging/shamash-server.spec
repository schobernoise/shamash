import os

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

DATAS = (
    collect_data_files("shamash")
    + copy_metadata("shamash-core")
    + copy_metadata("shamash-server")
    + copy_metadata("shamash-orogen")
    + copy_metadata("naturedynamics")
)
HIDDEN = [
    module
    for package in ("uvicorn", "shamash", "shamash_server", "orogen", "naturedynamics")
    for module in collect_submodules(package)
]
EXCLUDES = ["scipy", "matplotlib", "PIL", "PySide6", "tkinter"]

analysis = Analysis(
    [os.path.join(SPECPATH, "entry_server.py")],
    datas=DATAS,
    hiddenimports=HIDDEN,
    excludes=EXCLUDES,
)
executable = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    exclude_binaries=True,
    name="shamash-server",
    console=True,
)
COLLECT(executable, analysis.binaries, analysis.datas, name="server")
