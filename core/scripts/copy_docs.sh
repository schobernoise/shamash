#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
readonly SOURCE=../docs/development/definitions/properties
readonly TARGET=src/shamash/docs/properties

if [ ! -d "$SOURCE" ]; then
    echo "no $SOURCE: run this from a checkout of the shamash monorepo" >&2
    exit 1
fi
rm -rf src/shamash/docs
mkdir -p "$TARGET"
(cd "$SOURCE" && find . -name '*.md' -print0) | while IFS= read -r -d '' page; do
    mkdir -p "$TARGET/$(dirname "$page")"
    cp "$SOURCE/$page" "$TARGET/$page"
done
echo "copied $(find "$TARGET" -name '*.md' | wc -l) property pages into $TARGET"
