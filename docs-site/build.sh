#!/usr/bin/env bash
set -euo pipefail

readonly QUARTZ_TAG=v5.5.0
readonly KATEX_VERSION=0.16.47
readonly HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly REPOSITORY="$(dirname "$HERE")"
readonly CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/shamash"
readonly QUARTZ="$CACHE/quartz-$QUARTZ_TAG"
readonly KATEX="$CACHE/katex-$KATEX_VERSION"

if [[ $# -ne 1 ]]; then
  echo "usage: $0 OUTPUT_DIRECTORY" >&2
  exit 2
fi
output="$(realpath -m "$1")"

if [[ ! -f "$QUARTZ/package-lock.json" ]]; then
  rm -rf "$QUARTZ"
  git clone --quiet --depth 1 --branch "$QUARTZ_TAG" https://github.com/jackyzha0/quartz.git "$QUARTZ"
fi
if [[ ! -d "$QUARTZ/node_modules" ]]; then
  (cd "$QUARTZ" && npm ci --no-audit --no-fund --loglevel=error)
fi
if [[ ! -f "$KATEX/dist/katex.min.css" ]]; then
  rm -rf "$KATEX" && mkdir -p "$KATEX"
  (cd "$KATEX" && npm pack --silent "katex@$KATEX_VERSION" >/dev/null && tar xzf "katex-$KATEX_VERSION.tgz" --strip-components=1 && rm "katex-$KATEX_VERSION.tgz")
fi

cp "$HERE/quartz.config.yaml" "$QUARTZ/quartz.config.yaml"
node "$REPOSITORY/desktop/scripts/tokens.mjs" --docs "$QUARTZ/quartz/styles/tokens.scss"
cp "$HERE/custom.scss" "$QUARTZ/quartz/styles/custom.scss"
rm -rf "$QUARTZ/quartz/static/fonts" && cp -r "$REPOSITORY/desktop/public/fonts" "$QUARTZ/quartz/static/fonts"
cp "$REPOSITORY/desktop/public/favicon.png" "$QUARTZ/quartz/static/icon.png"

(cd "$QUARTZ" && npx quartz build --directory "$REPOSITORY/docs" --output "$output")

mkdir -p "$output/static/katex/contrib"
cp -r "$KATEX/dist/katex.min.css" "$KATEX/dist/fonts" "$output/static/katex/"
cp "$KATEX/dist/contrib/copy-tex.min.js" "$output/static/katex/contrib/"
find "$output" -name '*.html' -print0 | while IFS= read -r -d '' page; do
  depth="$(realpath --relative-to="$(dirname "$page")" "$output")"
  sed -i "s|https://cdn.jsdelivr.net/npm/katex@[0-9.]*/dist/|$depth/static/katex/|g" "$page"
done
if grep -rlq 'cdn.jsdelivr.net\|fonts.googleapis.com' "$output" --include='*.html'; then
  echo "pages still load from a CDN:" >&2
  grep -rl 'cdn.jsdelivr.net\|fonts.googleapis.com' "$output" --include='*.html' | head >&2
  exit 1
fi
echo "docs built into $output"
