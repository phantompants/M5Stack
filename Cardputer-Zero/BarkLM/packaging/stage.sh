#!/usr/bin/env bash
set -euo pipefail

for f in barklm_cp0.py barklm/*.py barklm/*.yaml config.example.ini LICENSE; do
  install -D -m 0644 "$f" "$STAGE$APP_INSTALL_DIR/$f"
done
for f in voices/*/*.wav; do
  if [ -f "$f" ]; then install -D -m 0644 "$f" "$STAGE$APP_INSTALL_DIR/$f"; fi
done

tmp=$(mktemp)
cat >"$tmp" <<'LAUNCH'
#!/bin/sh
# APPLaunch has no terminal, so keep errors in a log file.
mkdir -p "$HOME/barklm"
exec python3 /usr/share/APPLaunch/apps/barklm-cp0/barklm_cp0.py "$@" >>"$HOME/barklm/app.log" 2>&1
LAUNCH
install -D -m 0755 "$tmp" "$STAGE$INSTALL_PREFIX/bin/barklm-cp0"
rm -f "$tmp"
