import argparse
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

from clutch import config, games

CLIPS_DIR = Path.home() / "Videos" / "Clutch"
STATE_DIR = Path.home() / ".local" / "share" / "clutch"
HOOK = STATE_DIR / "on-saved.sh"
TOKEN = STATE_DIR / "portal.token"
POLL_SECONDS = 3


def write_hook():
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    clutch_bin = sys.argv[0] if os.path.isabs(sys.argv[0]) else (
        subprocess.run(["which", "clutch"], capture_output=True, text=True).stdout.strip()
    )
    HOOK.write_text(f'#!/bin/sh\nexec "{clutch_bin}" saved "$@"\n')
    HOOK.chmod(0o755)


def sink_inputs():
    env = dict(os.environ, LC_ALL="C")
    try:
        r = subprocess.run(
            ["pactl", "list", "sink-inputs"],
            capture_output=True, text=True, env=env, timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    found = []
    for block in r.stdout.split("Sink Input #")[1:]:
        name = re.search(r'application\.name = "(.*)"', block)
        binary = re.search(r'application\.process\.binary = "(.*)"', block)
        found.append((name.group(1) if name else "", binary.group(1) if binary else ""))
    return found


def detect_game_apps():
    return {n for n, b in sink_inputs() if n and b.lower().startswith("wine")}


def audio_args(detected):
    cfg = config.load()
    if not cfg["game_audio_only"]:
        return ["-a", "default_output"]
    manual = [a.strip() for a in cfg["game_audio_apps"].split(",") if a.strip()]
    apps = list(dict.fromkeys(manual + sorted(detected)))
    if not apps:
        print("Game audio only: waiting for a game. Recording without audio for now.", flush=True)
        return []
    return ["-a", "|".join(f"app:{a}" for a in apps)]


def build_cmd(args, detected):
    cmd = [
        "gpu-screen-recorder",
        "-w", args.target,
        "-s", args.size,
        "-f", str(args.fps),
        "-k", args.codec,
        "-cursor", args.cursor,
    ]
    if args.bitrate:
        cmd += ["-bm", "cbr", "-q", str(args.bitrate)]
    else:
        cmd += ["-q", args.quality]
    cmd += ["-c", "mp4", "-r", str(args.seconds)]
    cmd += audio_args(detected)
    cmd += ["-sc", str(HOOK), "-o", str(CLIPS_DIR)]
    if args.target == "portal":
        cmd += [
            "-restore-portal-session", "yes",
            "-portal-session-token-filepath", str(TOKEN),
        ]
    return cmd


def launch(args, detected):
    cmd = build_cmd(args, detected)
    print("Starting:", " ".join(cmd), flush=True)
    return subprocess.Popen(cmd)


def stop_proc(proc):
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def cmd_start(args):
    if not shutil.which("gpu-screen-recorder"):
        print("gpu-screen-recorder not found. Install it first.")
        sys.exit(1)
    CLIPS_DIR.mkdir(parents=True, exist_ok=True)
    write_hook()

    detected = detect_game_apps() if config.load()["game_audio_only"] else set()
    proc = launch(args, detected)

    def shutdown(*_):
        stop_proc(proc)
        sys.exit(0)

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    while True:
        time.sleep(POLL_SECONDS)
        code = proc.poll()
        if code is not None:
            sys.exit(code)
        if not config.load()["game_audio_only"]:
            continue
        new = detect_game_apps() - detected
        if new:
            detected |= new
            print("Detected game audio:", ", ".join(sorted(new)), flush=True)
            stop_proc(proc)
            proc = launch(args, detected)


def cmd_save(_args):
    r = subprocess.run(["pkill", "-SIGUSR1", "-f", "^gpu-screen-recorder"])
    if r.returncode != 0:
        print("Clutch is not running. Start it with: clutch start")
        sys.exit(1)


def notify(title, body):
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "-i", "camera-video", title, body])
    else:
        print("notify-send not found. Install libnotify-bin.", file=sys.stderr)


def cmd_saved(args):
    if args.kind != "replay":
        return
    src = Path(args.path)
    game = games.current_game()
    dest_dir = CLIPS_DIR / game
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / src.name
    shutil.move(str(src), str(dest))
    notify(f"Clutch: {game}", f"Clip saved: {dest.name}")
    if config.load().get("auto_preview", True):
        subprocess.Popen(
            [os.path.abspath(sys.argv[0]), "preview", str(dest)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )


def cmd_gui(args):
    src_dir = str(Path(__file__).resolve().parent.parent)
    env = dict(os.environ)
    env["PYTHONPATH"] = src_dir
    env["CLUTCH_BIN"] = os.path.abspath(sys.argv[0])
    extra = [args.path] if getattr(args, "path", None) else []
    os.execve(
        "/usr/bin/python3",
        ["/usr/bin/python3", "-m", "clutch.gui", *extra],
        env,
    )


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
    s.add_argument("--cursor", default="no", choices=["yes", "no"], help="record the mouse cursor")
    s.set_defaults(fn=cmd_start)

    sub.add_parser("save", help="save the last N seconds").set_defaults(fn=cmd_save)

    g = sub.add_parser("gui", help="open the Clutch window")
    g.set_defaults(fn=cmd_gui)

    pv = sub.add_parser("preview", help="open a clip in the preview window")
    pv.add_argument("path", nargs="?")
    pv.set_defaults(fn=cmd_gui)

    sv = sub.add_parser("saved", help="internal: called after a save")
    sv.add_argument("path")
    sv.add_argument("kind")
    sv.set_defaults(fn=cmd_saved)

    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()