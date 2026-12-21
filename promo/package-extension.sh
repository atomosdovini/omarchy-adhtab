#!/bin/bash
# Builds the Chrome Web Store upload: browser/extension/ without the "key" that pins
# the unpacked ID (the store assigns its own). Writes dist/adhtab-extension-VERSION.zip.
cd "$(dirname "$0")/.." || exit 1
version=$(jq -r .version browser/extension/manifest.json); tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
cp -r browser/extension "$tmp/adhtab"; jq 'del(.key)' browser/extension/manifest.json > "$tmp/adhtab/manifest.json"
mkdir -p dist; rm -f "dist/adhtab-extension-$version.zip"
(cd "$tmp/adhtab" && zip -qrX "$OLDPWD/dist/adhtab-extension-$version.zip" .)
echo "dist/adhtab-extension-$version.zip"
