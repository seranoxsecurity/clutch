#!/usr/bin/env bash
set -uo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCHEMA="org.gnome.settings-daemon.plugins.media-keys"
KEY="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/clutch-save/"

echo "==> Stopping service"
systemctl --user disable --now clutch.service 2>/dev/null || true
pkill -f "clutch gui" 2>/dev/null || true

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

echo "==> Removing settings and data"
rm -rf "$HOME/.config/clutch" "$HOME/.local/share/clutch"

echo "==> Removing virtual environment"
rm -rf "$DIR/.venv" "$DIR/src/clutch.egg-info"

echo
echo "Clutch has been uninstalled."
echo "Your saved clips and this project folder were not removed."
echo "GPU Screen Recorder and the apt packages were left installed."
