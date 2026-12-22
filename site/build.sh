#!/usr/bin/env bash
set -euo pipefail

readonly HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
readonly PUBLIC="$(dirname "$HERE")/desktop/public"

if [[ $# -ne 1 ]]; then
  echo "usage: $0 OUTPUT_DIRECTORY" >&2
  exit 2
fi
output="$(realpath -m "$1")"

mkdir -p "$output/fonts"
readonly PAGES=(index.html core.html orogen.html server.html)
cp -r "${PAGES[@]/#/$HERE/}" "$HERE/style.css" "$HERE/logo-night.png" "$HERE/robots.txt" "$HERE/screenshots" "$output/"
version="$(sed -nE 's/^  "version": "([^"]+)",$/\1/p' "$PUBLIC/../package.json")"
[[ -n "$version" ]] || { echo "no version in desktop/package.json" >&2; exit 1; }
sed -i -E "s|releases/tag/desktop-v[0-9A-Za-z.-]+(\"[^>]*>)Version [0-9A-Za-z.-]+<|releases/tag/desktop-v$version\1Version $version<|" "$output/index.html"
grep -q ">Version $version<" "$output/index.html" || { echo "index.html has no version line" >&2; exit 1; }
style_hash="$(sha256sum "$HERE/style.css" | cut -c1-8)"
for page in "${PAGES[@]}"; do
  sed -i "s|href=\"style.css\"|href=\"style.css?v=$style_hash\"|" "$output/$page"
  grep -q "style.css?v=$style_hash" "$output/$page" || { echo "$page does not link style.css" >&2; exit 1; }
done
cp "$PUBLIC/logo.png" "$PUBLIC/favicon-16.png" "$PUBLIC/favicon-32.png" "$PUBLIC/apple-touch-icon.png" "$output/"
cp "$PUBLIC"/fonts/{SpaceGrotesk-Light,SpaceGrotesk-Regular,SpaceGrotesk-Medium,plex-mono-400}.woff2 "$PUBLIC"/fonts/LICENSE-{SpaceGrotesk,IBMPlex}.txt "$output/fonts/"
echo "site built into $output"
