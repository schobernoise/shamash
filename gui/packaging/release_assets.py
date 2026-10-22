import hashlib
import shutil
import sys
import tomllib
from pathlib import Path

from shamash_gui.update import EXECUTABLES, asset_suffix, executable_name

REPO = Path(__file__).resolve().parent.parent


def version() -> str:
    with open(REPO / "pyproject.toml", "rb") as file:
        return tomllib.load(file)["project"]["version"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        while chunk := file.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def release(dist: Path) -> None:
    out = dist / "release"
    out.mkdir(exist_ok=True)
    for name in EXECUTABLES:
        asset = out / "{}-{}-{}".format(name, version(), asset_suffix())
        shutil.copy2(dist / executable_name(name), asset)
        checksum = asset.with_name(asset.name + ".sha256")
        checksum.write_text("{}  {}\n".format(sha256(asset), asset.name), encoding="ascii", newline="\n")
        print(asset)
        print(checksum)


if __name__ == "__main__":
    release(Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "dist")
