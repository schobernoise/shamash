#!/usr/bin/env bash
set -euo pipefail

trap 'chown -R "$HOST_UID:$HOST_GID" /out' EXIT

copy_source() {
    mkdir -p "/build/src/$2"
    tar -C "$1" --exclude=venv --exclude=.git --exclude=build --exclude=dist --exclude='*.egg-info' \
        --exclude=__pycache__ -cf - . | tar -C "/build/src/$2" -xf -
}

copy_source /src/naturedynamics naturedynamics
copy_source /src/shamash/shamash-orogen shamash-orogen
copy_source /src/shamash/shamash-core shamash-core
copy_source /src/shamash/shamash-gui shamash-gui

uv venv -q --managed-python --python 3.14 /build/venv
uv pip install -q --python /build/venv/bin/python \
    /build/src/naturedynamics /build/src/shamash-orogen /build/src/shamash-core "/build/src/shamash-gui[build]"

/build/venv/bin/pyinstaller --noconfirm --log-level WARN --distpath /out --workpath /build/work \
    /build/src/shamash-gui/packaging/shamash.spec
