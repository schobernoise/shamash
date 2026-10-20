import functools
import glob
import os
import shutil
import subprocess
import sys
from pathlib import Path

WINDOWS_INSTALLS = {
    "qgis": r"C:\Program Files\QGIS *\bin\qgis-bin.exe",
    "blender": r"C:\Program Files\Blender Foundation\Blender *\blender.exe",
    "inkscape": r"C:\Program Files\Inkscape\bin\inkscape.exe",
    "bash": r"C:\Program Files\Git\bin\bash.exe",
    "python-qgis": r"C:\Program Files\QGIS *\bin\python-qgis.bat",
}
NO_WINDOW = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


def host_environment() -> dict:
    env = dict(os.environ)
    if not getattr(sys, "frozen", False):
        return env
    original = env.pop("LD_LIBRARY_PATH_ORIG", None)
    env.pop("LD_LIBRARY_PATH", None)
    if original is not None:
        env["LD_LIBRARY_PATH"] = original
    return env


def find(program: str) -> str | None:
    if sys.platform == "win32" and program in WINDOWS_INSTALLS:
        installs = sorted(glob.glob(WINDOWS_INSTALLS[program]))
        if installs:
            return installs[-1]
    return shutil.which(program)


def qgis_python() -> str | None:
    if os.environ.get("QGIS_PYTHON"):
        return os.environ["QGIS_PYTHON"]
    if sys.platform == "win32":
        return find("python-qgis")
    return python_with_qgis()


@functools.cache
def python_with_qgis() -> str | None:
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        candidate = Path(folder) / "python3"
        if candidate.is_file() and subprocess.run(
            [str(candidate), "-c", "import qgis.core"], env=host_environment(), capture_output=True
        ).returncode == 0:
            return str(candidate)
    return None


def launch(program: str, *arguments, cwd: Path | None = None) -> subprocess.Popen:
    executable = find(program)
    if executable is None:
        raise FileNotFoundError("{} not found; install it or put it on PATH".format(program))
    return subprocess.Popen(
        [executable, *map(str, arguments)],
        cwd=cwd,
        env=host_environment(),
        start_new_session=True,
        creationflags=NO_WINDOW,
    )


def open_with_system(path: Path) -> None:
    if sys.platform == "win32":
        os.startfile(path)
        return
    opener = "open" if sys.platform == "darwin" else "xdg-open"
    subprocess.Popen([opener, str(path)], env=host_environment(), start_new_session=True)
