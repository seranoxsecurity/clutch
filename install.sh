#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "==> Installing system packages"
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip python3-gi \
  gir1.2-gtk-3.0 gir1.2-gtk-4.0 gir1.2-adw-1 \
  pulseaudio-utils xdg-utils libnotify-bin ffmpeg

echo "==> Checking for GPU Screen Recorder"
if ! command -v gpu-screen-recorder >/dev/null 2>&1; then
  echo "gpu-screen-recorder was not found."
  echo "Install it first (https://git.dec05eba.com/gpu-screen-recorder), then run this script again."
  exit 1
fi
gpu-screen-recorder --version || true

echo "==> Creating virtual environment"
python3 -m venv --system-site-packages "$DIR/.venv"
"$DIR/.venv/bin/pip" install --upgrade pip
"$DIR/.venv/bin/pip" install -e "$DIR"

echo "==> Linking command"
mkdir -p "$HOME/.local/bin"
ln -sf "$DIR/.venv/bin/clutch" "$HOME/.local/bin/clutch"

echo "==> Installing background service"
mkdir -p "$HOME/.config/systemd/user"
printf '%s\n' \
  '[Unit]' \
  'Description=Clutch replay buffer' \
  'After=graphical-session.target' \
  'PartOf=graphical-session.target' \
  '' \
  '[Service]' \
  "ExecStart=\"$DIR/.venv/bin/clutch\" start --seconds 30" \
  'Restart=on-failure' \
  'RestartSec=3' \
  '' \
  '[Install]' \
  'WantedBy=graphical-session.target' \
  > "$HOME/.config/systemd/user/clutch.service"

echo "==> Installing app launcher"
mkdir -p "$HOME/.local/share/applications"
printf '%s\n' \
  '[Desktop Entry]' \
  'Type=Application' \
  'Name=Clutch' \
  'Comment=Clutch replay settings' \
  "Exec=\"$DIR/.venv/bin/clutch\" gui" \
  'Terminal=false' \
  'Categories=Utility;AudioVideo;' \
  > "$HOME/.local/share/applications/clutch.desktop"
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true

echo "==> Starting service"
systemctl --user daemon-reload
systemctl --user enable --now clutch.service

echo
echo "Done. Open Clutch from your app launcher to set your save shortcut."
echo "The first time it runs, approve the screen-sharing prompt so it can record."
