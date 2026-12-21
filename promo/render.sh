#!/bin/bash
# Renders the promo pages to promo/out (and the cover to preview.png) with a
# throwaway headless Chrome profile.
cd "$(dirname "$0")" || exit 1
CHROME=$(command -v google-chrome-stable || command -v google-chrome || command -v chromium)
mkdir -p out; tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
size() { case $1 in cover) echo 1600,1000;; tile) echo 440,280;; marquee) echo 1400,560;; *) echo 1280,800;; esac; }
for page in cover store-1 store-2 store-3 store-4 store-5 tile marquee; do
  "$CHROME" --headless=new --user-data-dir="$tmp/$page" --no-first-run --hide-scrollbars --force-device-scale-factor=1 \
    --window-size="$(size $page)" --screenshot="$PWD/out/$page.png" "file://$PWD/$page.html" >/dev/null 2>&1 &
done
wait
for f in out/*.png; do magick "$f" -alpha off -strip "$f"; done   # the store refuses alpha
mv out/cover.png ../preview.png
ls out ../preview.png
