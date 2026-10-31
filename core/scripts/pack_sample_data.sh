#!/usr/bin/env bash
set -euo pipefail

# Packs data/sample into the release asset shamash-core's samples.VERSION expects.
# Attach both files to the samples-v<VERSION> release of schobernoise/shamash.

REPO="$(cd "$(dirname "$0")/.." && pwd)"
VERSION=$(sed -n 's/^VERSION = "\(.*\)"$/\1/p' "$REPO/src/shamash/services/cartography/samples.py")
OUT="$REPO/dist/samples"
ARCHIVE="$OUT/shamash-samples-$VERSION.zip"

rm -rf "$OUT"
mkdir -p "$OUT"
python3 - "$REPO/data/sample" "$ARCHIVE" "$REPO/src/shamash/data/ATTRIBUTION.md" <<'EOF'
import sys, zipfile
from pathlib import Path

source, archive, attribution = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
    for path in sorted(source.rglob("*")):
        if path.is_file():
            bundle.write(path, path.relative_to(source).as_posix())
    bundle.write(attribution, attribution.name)
EOF
(cd "$OUT" && sha256sum "$(basename "$ARCHIVE")" > "$(basename "$ARCHIVE").sha256")
ls -l "$OUT"
