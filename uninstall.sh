#!/usr/bin/env bash
set -uo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCHEMA="org.gnome.settings-daemon.plugins.media-keys"
KEY="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/clutch-save/"

# NEW: patterns avoid matching this script's own path
CLUTCH_PROC='bin/clutch( |$)|clutch\.(gui|cli)|clutch/(gui|cli)\.py'

echo "==> Stopping service"
systemctl --user disable --now clutch.service 2>/dev/null || true

echo "==> Closing Clutch window and recorder"          # NEW
pkill -f "$CLUTCH_PROC" 2>/dev/null || true
pkill -f "^gpu-screen-recorder" 2>/dev/null || true
for _ in 1 2 3 4 5 6 7 8 9 10; do
  pgrep -f "$CLUTCH_PROC" >/dev/null 2>&1 || break
  sleep 0.3
done
if pgrep -f "$CLUTCH_PROC" >/dev/null 2>&1; then
  pkill -9 -f "$CLUTCH_PROC" 2>/dev/null || true
  sleep 0.3
fi
if pgrep -f "$CLUTCH_PROC" >/dev/null 2>&1; then
  echo "WARNING: a Clutch process is still running. Close it manually, then re-run this script."
  exit 1
fi

echo "==> Removing service, launcher, and command link"
rm -f "$HOME/.config/systemd/user/clutch.service"
rm -f "$HOME/.local/share/applications/clutch.desktop"
rm -f "$HOME/.local/bin/clutch"
systemctl --user daemon-reload
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true

echo "==> Removing GNOME save shortcut"
CURRENT="$(gsettings get $SCHEMA custom-keybindings 2>/dev/null || echo '[]')"
NEW="$(python3 -c "
import ast, sys
raw = sys.argv[1].replace('@as ', '')
items = [x for x in ast.literal_eval(raw) if 'clutch' not in x]
print(items)
" "$CURRENT")"
gsettings set $SCHEMA custom-keybindings "@as $NEW" 2>/dev/null || true
for field in name command binding; do
  gsettings reset "$SCHEMA.custom-keybinding:$KEY" "$field" 2>/dev/null || true
done
dconf reset -f "$KEY" 2>/dev/null || true               # NEW: clears any leftover keys

echo "==> Removing settings and data"
rm -rf "$HOME/.config/clutch" "$HOME/.local/share/clutch"
rm -rf "$HOME/.cache/clutch" "$HOME/.local/state/clutch"   # NEW

echo "==> Removing virtual environment"
rm -rf "$DIR/.venv" "$DIR/src/clutch.egg-info"

echo
echo "Clutch has been uninstalled."
echo "Your saved clips and this project folder were not removed."
echo "GPU Screen Recorder and the apt packages were left installed."
