#!/usr/bin/env bash
# The app must run from an installed wheel with no source tree around it.
# That was impossible until the version resolution stopped opening
# pyproject.toml at import, and it is the kind of thing that breaks without
# anyone noticing until a container will not start.
set -euo pipefail

cd "$(dirname "$0")/.."
readonly PYTHON="$PWD/venv/bin/python"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

echo "building the wheel"
# --no-cache-dir because pip's wheel cache is keyed loosely enough to hand
# back the previous build, which makes a packaging change look like a no-op.
"$PYTHON" -m pip wheel --no-deps --no-cache-dir -w "$work/wheel" . >/dev/null
"$PYTHON" -c "import zipfile, glob, sys; zipfile.ZipFile(glob.glob(sys.argv[1])[0]).extractall(sys.argv[2])" \
    "$work/wheel/shamash_core-*.whl" "$work/installed"

echo "running the CLI with no checkout in sight"
"$PYTHON" -m shamash -p >"$work/expected.yml" 2>/dev/null
(cd "$work" && PYTHONPATH="$work/installed" "$PYTHON" -m shamash -p >"$work/actual.yml" 2>/dev/null)
diff "$work/expected.yml" "$work/actual.yml"
echo "  CLI output matches make run"

echo "checking every property doc page shipped"
diff <(cd src/shamash/docs && find . -name '*.md' | sort) \
     <(cd "$work/installed/shamash/docs" && find . -name '*.md' | sort)
echo "  $(find src/shamash/docs -name '*.md' | wc -l) pages, same as the checkout"

echo "checking the QGIS/Blender scripts shipped"
diff <(cd src/shamash/apps && find . -name '*.py' | sort) \
     <(cd "$work/installed/shamash/apps" && find . -name '*.py' | sort)
echo "  $(find src/shamash/apps -name '*.py' | wc -l) scripts, same as the checkout"

echo "checking the sample Earth and Moon shipped"
diff -r src/shamash/data/sample "$work/installed/shamash/data/sample"
echo "  $(find src/shamash/data/sample -type f | wc -l) files, identical to the checkout"

echo "packaging OK"
