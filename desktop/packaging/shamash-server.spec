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



def frozen(entry, name):
    analysis = Analysis(
        [os.path.join(SPECPATH, entry)],
        datas=DATAS,
        hiddenimports=HIDDEN,
        excludes=EXCLUDES,
    )
    executable = EXE(
        PYZ(analysis.pure),
        analysis.scripts,
        exclude_binaries=True,
        name=name,
        console=True,
    )
    return executable, analysis.binaries, analysis.datas


COLLECT(
    *frozen("entry_server.py", "shamash-server"),
    *frozen("entry_cli.py", "shamash"),
    name="server",
)
