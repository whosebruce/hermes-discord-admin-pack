#!/usr/bin/env bash
# Render the README pictures: build the pages, screenshot each at 2x, trim the empty bottom.
# Needs Google Chrome (or set CHROME) and a Python with Pillow (or set PY).
set -euo pipefail
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
PY="${PY:-python3}"
"$PY" "$SRC/build.py"
for page in "$SRC"/*.html; do
  name="$(basename "$page" .html)"
  out="$SRC/../$name.png"
  "$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=2 \
    --window-size=680,2400 --screenshot="$out" "file://$page" >/dev/null 2>&1
  "$PY" - "$out" <<'PYEOF'
import sys
from PIL import Image, ImageChops
path = sys.argv[1]
image = Image.open(path).convert("RGB")
blank = Image.new("RGB", image.size, image.getpixel((2, 2)))
bottom = ImageChops.difference(image, blank).getbbox()[3]
image.crop((0, 0, image.width, min(image.height, bottom + 40))).save(path, optimize=True)
PYEOF
  echo "rendered $name.png"
done
