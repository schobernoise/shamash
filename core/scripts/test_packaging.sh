#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
readonly PYTHON="$PWD/venv/bin/python"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

./scripts/copy_docs.sh

echo "building the wheel"
"$PYTHON" -m pip wheel --no-deps --no-cache-dir -w "$work/wheel" . >/dev/null
"$PYTHON" -c "import zipfile, glob, sys; zipfile.ZipFile(glob.glob(sys.argv[1])[0]).extractall(sys.argv[2])" \
    "$work/wheel/shamash_core-*.whl" "$work/installed"

echo "running the CLI with no checkout in sight"
"$PYTHON" -m shamash -p >"$work/expected.yml" 2>/dev/null
(cd "$work" && PYTHONPATH="$work/installed" "$PYTHON" -m shamash -p >"$work/actual.yml" 2>/dev/null)
diff "$work/expected.yml" "$work/actual.yml"
echo "  CLI output matches make run"

echo "checking every property doc page shipped"
diff -r ../docs/development/definitions/properties "$work/installed/shamash/docs/properties"
echo "  $(find ../docs/development/definitions/properties -name '*.md' | wc -l) pages, identical to docs/development/definitions/properties"

echo "checking the QGIS/Blender scripts shipped"
diff <(cd src/shamash/apps && find . -name '*.py' | sort) \
     <(cd "$work/installed/shamash/apps" && find . -name '*.py' | sort)
echo "  $(find src/shamash/apps -name '*.py' | wc -l) scripts, same as the checkout"

echo "checking the sample attribution shipped"
diff src/shamash/data/ATTRIBUTION.md "$work/installed/shamash/data/ATTRIBUTION.md"
echo "  ATTRIBUTION.md identical to the checkout"

echo "checking the sample rasters did NOT ship"
if [ -e "$work/installed/shamash/data/sample" ]; then
    echo "  data/sample is in the wheel; it is fetched at run time and must not be" >&2
    exit 1
fi
echo "  data/sample absent, as it should be"

echo "packaging OK"
