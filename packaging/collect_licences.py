import shutil
import sys
from importlib import metadata
from pathlib import Path

BUILD_ONLY = {"altgraph", "packaging", "pip", "pyinstaller", "pyinstaller-hooks-contrib", "setuptools"}
COVERED_BY_THIRD_PARTY = {"pyside6-essentials", "shiboken6"}
LICENCE_WORDS = ("licen", "copying", "notice", "authors")


def normalised(name: str) -> str:
    return name.lower().replace("_", "-").replace(".", "-")


def licence_files(dist) -> list:
    return [
        path
        for path in dist.files or []
        if ".dist-info/" in path.as_posix() and any(word in path.name.lower() for word in LICENCE_WORDS)
    ]


def collect(out: Path) -> None:
    missing = []
    for dist in metadata.distributions():
        name = normalised(dist.metadata["Name"])
        if name in BUILD_ONLY:
            continue
        files = licence_files(dist)
        if not files:
            if name not in COVERED_BY_THIRD_PARTY:
                missing.append(name)
            continue
        folder = out / "{}-{}".format(name, dist.version)
        for path in files:
            target = folder / path.as_posix().split(".dist-info/", 1)[1]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(dist.locate_file(path), target)
    if missing:
        sys.exit("no licence file in: " + ", ".join(sorted(set(missing))))


if __name__ == "__main__":
    collect(Path(sys.argv[1]))
