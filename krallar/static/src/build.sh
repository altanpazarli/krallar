#!/bin/sh
# Paylaşım kartını ve ikonları HTML kaynaklarından yeniden üretir (yerelde, Google Chrome ile).
# Kullanım: sh krallar/static/src/build.sh
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
OUT="$(dirname "$SRC")"
CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
shot() { "$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
  --default-background-color=00000000 --virtual-time-budget=3000 \
  --window-size="$2" --screenshot="$OUT/$3" "file://$SRC/$1" >/dev/null 2>&1; }
shot og.html 1200,630 og.png
shot "icon.html?s=180&square" 180,180 apple-touch-icon.png
shot "icon.html?s=32" 32,32 favicon-32.png
ls -l "$OUT"/*.png
