# Clutch

Light instant-replay game clipper for Linux, built to be the Linux alternative to [Medal](https://medal.tv) for Windows. Clutch keeps a rolling buffer of your screen and saves the last few seconds when you press a shortcut. It uses [GPU Screen Recorder](https://git.dec05eba.com/gpu-screen-recorder) for capture.

Built and tested on Debian 13 (trixie) with GNOME on Wayland.

## Features

- Rolling replay buffer that runs in the background as a systemd user service
- Save the last 30 seconds (default) with a keyboard shortcut
- Game-only audio: Wine/Proton games are detected automatically
- Optional application-name field for native Linux games
- GNOME launcher for the settings window

## Requirements

- Debian-based Linux with GNOME on Wayland
- A GPU supported by GPU Screen Recorder
- [GPU Screen Recorder](https://git.dec05eba.com/gpu-screen-recorder) installed and available as `gpu-screen-recorder`
- Python 3.10 or newer

The install script installs everything else with apt: `python3-venv`, `python3-gi`, GTK 3 and 4 and libadwaita typelibs, `pulseaudio-utils`, `xdg-utils`, `libnotify-bin`, and `ffmpeg`.

## Install

Install GPU Screen Recorder first, then:

```bash
git clone https://github.com/seranoxsecurity/clutch.git
cd clutch
bash install.sh
```

The script will:

1. Install the system packages above (asks for your sudo password).
2. Check that `gpu-screen-recorder` is available.
3. Create a virtual environment in `.venv` and install Clutch into it.
4. Link the `clutch` command into `~/.local/bin`, which the save shortcut uses.
5. Create and start the `clutch.service` user service.
6. Add a Clutch launcher to your application menu.

Keep the cloned folder in place. The service, launcher, and command link all run Clutch from its `.venv`.

## First run

1. Open **Clutch** from your application menu.
2. Approve the screen-sharing prompt the first time it appears. Clutch needs it to record on Wayland.
3. Set your save shortcut in the Clutch window.

## Usage

Leave the service running and press your shortcut after a moment worth keeping.

For Wine and Proton games, leave the application-name field empty. Clutch detects them automatically. For native Linux games, enter the game's application name so only its audio is captured.

Useful commands:

```bash
systemctl --user status clutch.service
systemctl --user restart clutch.service
journalctl --user -u clutch.service -e
```

## Uninstall

```bash
systemctl --user disable --now clutch.service
rm -f ~/.config/systemd/user/clutch.service
rm -f ~/.local/share/applications/clutch.desktop
rm -f ~/.local/bin/clutch
systemctl --user daemon-reload
rm -rf ~/.config/clutch ~/.local/share/clutch
rm -rf .venv
```

Run the last line from the cloned folder. Then delete the Clutch entry under Settings → Keyboard → Keyboard Shortcuts → Custom Shortcuts. Your saved clips are not removed.
