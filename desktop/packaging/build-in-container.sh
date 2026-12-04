#!/usr/bin/env bash
set -euo pipefail

trap 'chown -R "$HOST_UID:$HOST_GID" /out' EXIT

copy_source() {
    mkdir -p "/build/src/$2"
    tar -C "$1" --anchored --exclude=./build --exclude=./dist --no-anchored \
        --exclude=venv --exclude=.git --exclude=release \
        --exclude=node_modules --exclude=.angular --exclude=shared --exclude='*.egg-info' \
        --exclude=__pycache__ --exclude=packaging/server -cf - . | tar -C "/build/src/$2" -xf -
}

copy_source /src/naturedynamics naturedynamics
for package in orogen core server desktop; do
    copy_source "/src/shamash/$package" "shamash/$package"
done
copy_source /src/shamash/docs shamash/docs
/build/src/shamash/core/scripts/copy_docs.sh

uv venv -q --managed-python --python 3.14 /build/venv
uv pip install -q --python /build/venv/bin/python \
    /build/src/naturedynamics /build/src/shamash/orogen /build/src/shamash/core
uv pip install -q --python /build/venv/bin/python --no-deps /build/src/shamash/server
uv pip install -q --python /build/venv/bin/python \
    fastapi "uvicorn[standard]" "psycopg[binary]" "pyinstaller>=6.22"
/build/venv/bin/python -c "import shamash, shamash_server, orogen, naturedynamics, uvicorn, psycopg"

PACKAGING=/build/src/shamash/desktop/packaging
/build/venv/bin/pyinstaller --noconfirm --log-level WARN --distpath "$PACKAGING" --workpath /build/work \
    "$PACKAGING/shamash-server.spec"
/build/venv/bin/python $PACKAGING/collect_licences.py "$PACKAGING/server/licenses/python"

cd /build/src/shamash/desktop
npm ci --no-audit --no-fund
npm run build
npx electron-builder --linux AppImage --publish never --config.directories.output=/out
