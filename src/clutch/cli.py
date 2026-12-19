import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

from clutch import games

CLIPS_DIR = Path.home() / "Videos" / "Clutch"
STATE_DIR = Path.home() / ".local" / "share" / "clutch"
HOOK = STATE_DIR / "on-saved.sh"
TOKEN = STATE_DIR / "portal.token"


def write_hook():
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    clutch_bin = sys.argv[0] if os.path.isabs(sys.argv[0]) else (
        subprocess.run(["which", "clutch"], capture_output=True, text=True).stdout.strip()
    )
    HOOK.write_text(f'#!/bin/sh\nexec "{clutch_bin}" saved "$@"\n')
    HOOK.chmod(0o755)


def cmd_start(args):
    if not shutil.which("gpu-screen-recorder"):
        print("gpu-screen-recorder not found. Install it first.")
        sys.exit(1)
    CLIPS_DIR.mkdir(parents=True, exist_ok=True)
    write_hook()
    cmd = [
        "gpu-screen-recorder",
        "-w", args.target,
        "-s", args.size,
        "-f", str(args.fps),
        "-k", args.codec,
    ]
    if args.bitrate:
        cmd += ["-bm", "cbr", "-q", str(args.bitrate)]
    else:
        cmd += ["-q", args.quality]
    cmd += [
        "-c", "mp4",
        "-r", str(args.seconds),
        "-a", "default_output",
        "-sc", str(HOOK),
        "-o", str(CLIPS_DIR),
    ]
    if args.target == "portal":
        cmd += ["-portal-session-token-filepath", str(TOKEN)]
    print("Starting:", " ".join(cmd))
    os.execvp(cmd[0], cmd)


def cmd_save(_args):
    r = subprocess.run(["pkill", "-SIGUSR1", "-f", "^gpu-screen-recorder"])
    if r.returncode != 0:
        print("Clutch is not running. Start it with: clutch start")
        sys.exit(1)


def cmd_saved(args):
    if args.kind != "replay":
        return
    src = Path(args.path)
    game = games.current_game()
    dest_dir = CLIPS_DIR / game
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / src.name
    shutil.move(str(src), str(dest))
    subprocess.run([
        "notify-send", "-i", "camera-video",
        f"Clutch: {game}", f"Clip saved: {dest.name}",
    ])


def main():
    p = argparse.ArgumentParser(prog="clutch", description="Light instant-replay clipper")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("start", help="start the replay buffer")
    s.add_argument("--seconds", type=int, default=30)
    s.add_argument("--fps", type=int, default=60)
    s.add_argument("--target", default="portal")
    s.add_argument("--size", default="1920x1080", help="output size, 0x0 for original")
    s.add_argument("--codec", default="hevc", choices=["h264", "hevc", "av1"])
    s.add_argument("--quality", default="ultra")
    s.add_argument("--bitrate", type=int, default=None, help="constant bitrate in kbps, e.g. 30000")
    s.set_defaults(fn=cmd_start)

    sub.add_parser("save", help="save the last N seconds").set_defaults(fn=cmd_save)

    sv = sub.add_parser("saved", help="internal: called after a save")
    sv.add_argument("path")
    sv.add_argument("kind")
    sv.set_defaults(fn=cmd_saved)

    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()