#!/usr/bin/env bash
set -euo pipefail

trap 'chown -R "$HOST_UID:$HOST_GID" /out' EXIT

copy_source() {
    mkdir -p "/build/src/$2"
    tar -C "$1" --exclude=venv --exclude=.git --exclude=build --exclude=dist --exclude='*.egg-info' \
        --exclude=__pycache__ -cf - . | tar -C "/build/src/$2" -xf -
}

bundled_libraries() {
    /build/venv/bin/python - "$@" <<'EOF'
import sys
from PyInstaller.archive.readers import CArchiveReader
names = {name for exe in sys.argv[1:] for name in CArchiveReader(exe).toc if "/" not in name and ".so" in name}
print("\n".join(sorted(names)))
EOF
}

strip_libraries() {
    find /build/venv/lib -type f \( -name '*.so' -o -name '*.so.*' \) -not -path '*.libs/*' -print0 \
        | xargs -0 -r strip --strip-unneeded
    /build/venv/bin/python -c "import numpy, shapely, yaml, ruamel.yaml, rich, PySide6.QtWidgets, shamash, orogen"
}

collect_licences() {
    rm -rf /out/licenses
    mkdir -p /out/licenses/ubuntu
    cp /build/src/shamash-gui/LICENSE /build/src/shamash-gui/THIRD_PARTY.md /out/
    cp /build/src/shamash-gui/licenses/*.txt /out/licenses/
    /build/venv/bin/python /build/src/shamash-gui/packaging/collect_licences.py /out/licenses/python
    bundled_libraries /out/shamash-gui /out/shamash | while read -r library; do
        if owner=$(dpkg -S "*/$library" 2>/dev/null); then
            package=${owner%%:*}
            cp "/usr/share/doc/$package/copyright" "/out/licenses/ubuntu/$package.copyright"
        else
            echo "not from an Ubuntu package: $library"
        fi
    done
}

copy_source /src/naturedynamics naturedynamics
copy_source /src/shamash/orogen shamash-orogen
copy_source /src/shamash/core shamash-core
copy_source /src/shamash/gui shamash-gui

uv venv -q --managed-python --python 3.14 /build/venv
uv pip install -q --python /build/venv/bin/python \
    /build/src/naturedynamics /build/src/shamash-orogen /build/src/shamash-core "/build/src/shamash-gui[build]"

strip_libraries
/build/venv/bin/pyinstaller --noconfirm --log-level WARN --distpath /out --workpath /build/work \
    /build/src/shamash-gui/packaging/shamash.spec
collect_licences
