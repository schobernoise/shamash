#!/usr/bin/env bash
set -euo pipefail

readonly QUARTZ_TAG=v5.5.0
readonly HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly REPOSITORY="$(dirname "$HERE")"
readonly CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/shamash"
readonly QUARTZ="$CACHE/quartz-$QUARTZ_TAG"
readonly PACKAGES="$CACHE/npm"
readonly CDN_URL='https://cdn\.jsdelivr\.net/npm/[^"'"'"' )]*'

if [[ $# -lt 1 || $# -gt 2 ]]; then
  echo "usage: $0 OUTPUT_DIRECTORY [BASE_PATH]" >&2
  exit 2
fi
mkdir -p "$1"
output="$(cd "$1" && pwd)"
base_path="${2:-}"

if [[ ! -f "$QUARTZ/package-lock.json" ]]; then
  rm -rf "$QUARTZ"
  git clone --quiet --depth 1 --branch "$QUARTZ_TAG" https://github.com/jackyzha0/quartz.git "$QUARTZ"
fi
if [[ ! -d "$QUARTZ/node_modules" ]]; then
  (cd "$QUARTZ" && npm ci --no-audit --no-fund --loglevel=error)
fi
sed "s|^  baseUrl: \(.*\)$|  baseUrl: \1$base_path|" "$HERE/quartz.config.yaml" > "$QUARTZ/quartz.config.yaml"
node "$REPOSITORY/desktop/scripts/tokens.mjs" --docs "$QUARTZ/quartz/styles/tokens.scss"
cp "$HERE/custom.scss" "$QUARTZ/quartz/styles/custom.scss"
rm -rf "$QUARTZ/quartz/static/fonts" && cp -r "$REPOSITORY/desktop/public/fonts" "$QUARTZ/quartz/static/fonts"
cp "$REPOSITORY/desktop/public/favicon.png" "$QUARTZ/quartz/static/icon.png"

(cd "$QUARTZ" && npx quartz build --directory "$REPOSITORY/docs" --output "$output")
node "$HERE/authorship.mjs" "$output" "$REPOSITORY/docs"
cp "$REPOSITORY/site/robots.txt" "$output/robots.txt"
cp "$REPOSITORY/docs-site/.htaccess" "$output/.htaccess"

vendor() {
  local url="$1" spec file package directory
  spec="${url#https://cdn.jsdelivr.net/npm/}"
  file="${spec#*/}"
  package="$PACKAGES/${spec%%/*}"
  if [[ ! -d "$package" ]]; then
    mkdir -p "$package"
    (cd "$package" && npm pack --silent "${spec%%/*}" >/dev/null && tar xzf ./*.tgz --strip-components=1 && rm ./*.tgz)
  fi
  [[ -f "$package/$file" ]] || { echo "$url: no $file in the npm package" >&2; exit 1; }
  directory="$output/static/cdn/${spec%%/*}/$(dirname "$file")"
  mkdir -p "$directory"
  if [[ "$file" == *.css ]] || grep -q 'from *"\./\|import("\./' "$package/$file"; then
    cp -r "$package/$(dirname "$file")/." "$directory/"
  else
    cp "$package/$file" "$directory/"
  fi
}

grep -rhoE "$CDN_URL" "$output" --exclude-dir=cdn --include='*.html' --include='*.js' | sort -u | while read -r url; do
  vendor "$url"
done
grep -rlE "$CDN_URL" "$output" --exclude-dir=cdn --include='*.html' --include='*.js' | while read -r file; do
  sed -i.bak -E "s#https://cdn\.jsdelivr\.net/npm/#$base_path/static/cdn/#g" "$file" && rm "$file.bak"
done
if grep -rlq 'cdn.jsdelivr.net\|fonts.googleapis.com\|unpkg.com' "$output" --exclude-dir=cdn --include='*.html' --include='*.js' --include='*.css'; then
  echo "pages still load from a CDN:" >&2
  grep -rl 'cdn.jsdelivr.net\|fonts.googleapis.com\|unpkg.com' "$output" --exclude-dir=cdn --include='*.html' --include='*.js' --include='*.css' | head >&2
  exit 1
fi
echo "docs built into $output"
