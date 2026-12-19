import argparse
import os
import signal
import subprocess
import sys
from pathlib import Path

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
    CLIPS_DIR.mkdir(parents=True, exist_ok=True)
    write_hook()
    cmd = [
        "gpu-screen-recorder",
        "-w", args.target,
        "-f", str(args.fps),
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
    path, kind = args.path, args.kind
    if kind != "replay":
        return
    subprocess.run(["notify-send", "-i", "camera-video", "Clutch", f"Clip saved: {Path(path).name}"])


def main():
    p = argparse.ArgumentParser(prog="clutch", description="Light instant-replay clipper")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("start", help="start the replay buffer")
    s.add_argument("--seconds", type=int, default=30)
    s.add_argument("--fps", type=int, default=60)
    s.add_argument("--target", default="portal")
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