#!/usr/bin/env bash
set -euo pipefail

readonly DESKTOP="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
readonly MONOREPO="$(dirname "$DESKTOP")"
readonly WORK="$DESKTOP/packaging/work"
readonly PYTHON="${PYTHON:-python3}"

case "$(uname -s)" in
    Linux) target=(--linux AppImage flatpak --x64); venv_bin=bin ;;
    Darwin) target=(--mac dmg --arm64); venv_bin=bin ;;
    MINGW* | MSYS*) target=(--win nsis --x64); venv_bin=Scripts ;;
    *) echo "no build for $(uname -s)" >&2; exit 1 ;;
esac

rm -rf "$WORK" "$DESKTOP/packaging/server"
"$PYTHON" -m venv "$WORK/venv"
readonly VENV="$WORK/venv/$venv_bin"

"$MONOREPO/core/scripts/copy_docs.sh"
export PIP_CONSTRAINT="$DESKTOP/packaging/constraints.txt"
"$VENV/python" -m pip install -q "$MONOREPO/orogen" "$MONOREPO/core"
"$VENV/python" -m pip install -q --no-deps "$MONOREPO/server"
"$VENV/python" -m pip install -q fastapi "uvicorn[standard]" "psycopg[binary]" pyinstaller
"$VENV/python" -c "import shamash, shamash_server, orogen, naturedynamics, uvicorn, psycopg, PIL"

"$VENV/pyinstaller" --noconfirm --log-level WARN --distpath "$DESKTOP/packaging" --workpath "$WORK/pyinstaller" \
    "$DESKTOP/packaging/shamash-server.spec"
"$VENV/python" "$DESKTOP/packaging/check_server.py" "$DESKTOP/packaging/server"
"$VENV/python" "$DESKTOP/packaging/collect_licences.py" "$DESKTOP/packaging/server/licenses/python"

cd "$DESKTOP"
npm ci --no-audit --no-fund
npm run build
npx electron-builder "${target[@]}" --publish never
if [[ $venv_bin == Scripts ]]; then
    "$VENV/python" "$DESKTOP/packaging/check_app.py" "$DESKTOP/release/win-unpacked/shamash.exe"
fi
