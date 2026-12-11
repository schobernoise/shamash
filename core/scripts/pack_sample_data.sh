#!/usr/bin/env bash
set -euo pipefail

# Packs data/sample into the release asset shamash-core's samples.VERSION expects.
# Attach both files to the samples-v<VERSION> release of schobernoise/shamash.
# With TEMPLATE, a project build_earth_template.sh wrote, packs it instead as two assets of
# samples-v2: the template without its snapshots, and Earth's history (CC BY-SA 4.0) alone.

REPO="$(cd "$(dirname "$0")/.." && pwd)"
VERSION=$(sed -n 's/^VERSION = "\(.*\)"$/\1/p' "$REPO/src/shamash/services/cartography/samples.py")
TEMPLATE_VERSION=2
OUT="$REPO/dist/samples"

zipped() {
    python3 - "$@" <<'EOF'
import sys, zipfile
from pathlib import Path

source, archive, kind = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
extras = [Path(extra) for extra in sys.argv[4:]]
history = Path("earth", "tectonics")
with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source)
        in_history = relative.parts[:2] == history.parts
        if path.is_file() and kind in ("all", "history" if in_history else "template"):
            bundle.write(path, relative.as_posix())
    for extra in extras:
        bundle.write(extra, extra.name)
EOF
    (cd "$OUT" && sha256sum "$(basename "$2")" >"$(basename "$2").sha256")
}

rm -rf "$OUT"
mkdir -p "$OUT"
if [ $# -eq 0 ]; then
    zipped "$REPO/data/sample" "$OUT/shamash-samples-$VERSION.zip" all "$REPO/src/shamash/data/ATTRIBUTION.md"
else
    TEMPLATE=$(realpath "$1")
    zipped "$TEMPLATE" "$OUT/shamash-samples-$TEMPLATE_VERSION.zip" template
    zipped "$TEMPLATE" "$OUT/shamash-earth-history-$TEMPLATE_VERSION.zip" history "$TEMPLATE/ATTRIBUTION.md"
fi
ls -l "$OUT"
