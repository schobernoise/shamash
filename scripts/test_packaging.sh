#!/usr/bin/env bash
# The app must run from an installed wheel with no source tree around it.
# That was impossible until the version resolution stopped opening
# pyproject.toml at import, and it is the kind of thing that breaks without
# anyone noticing until a container will not start.
set -euo pipefail

cd "$(dirname "$0")/.."
readonly PYTHON="$PWD/venv/bin/python"
readonly PORT="${SHAMASH_TEST_PORT:-8142}"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

echo "building the wheel"
# --no-cache-dir because pip's wheel cache is keyed loosely enough to hand
# back the previous build, which makes a packaging change look like a no-op.
"$PYTHON" -m pip wheel --no-deps --no-cache-dir -w "$work/wheel" . >/dev/null
"$PYTHON" -c "import zipfile, glob, sys; zipfile.ZipFile(glob.glob(sys.argv[1])[0]).extractall(sys.argv[2])" \
    "$work/wheel/shamash-*.whl" "$work/installed"

echo "running the CLI with no checkout in sight"
"$PYTHON" -m shamash -p >"$work/expected.yml" 2>/dev/null
(cd "$work" && PYTHONPATH="$work/installed" "$PYTHON" -m shamash -p >"$work/actual.yml" 2>/dev/null)
diff "$work/expected.yml" "$work/actual.yml"
echo "  CLI output matches make run"

echo "running the API the same way"
(cd "$work" && PYTHONPATH="$work/installed" SHAMASH_API_PORT="$PORT" \
    "$PYTHON" -c "import shamash as sh; sh.api.serve([])" >"$work/api.log" 2>&1) &
api=$!
trap 'kill "$api" 2>/dev/null || true; rm -rf "$work"' EXIT

for _ in $(seq 40); do
    curl -sf "localhost:$PORT/healthz" >/dev/null && break
    sleep 0.25
done
curl -sf -H 'Accept: application/yaml' "localhost:$PORT/v1/world/default" >"$work/api.yml"
diff "$work/expected.yml" "$work/api.yml"
echo "  API output matches it too"

echo "packaging OK"
