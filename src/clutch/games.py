import re
from pathlib import Path

IGNORE_IDS = {"0", "228980"}
KEYS = (b"SteamGameId=", b"SteamAppId=")
STEAM_ROOTS = [
    Path.home() / ".local/share/Steam",
    Path.home() / ".steam/steam",
    Path.home() / ".var/app/com.valvesoftware.Steam/.local/share/Steam",
]


def running_app_id():
    best = None
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit():
            continue
        try:
            env = (proc / "environ").read_bytes().split(b"\0")
        except OSError:
            continue
        for item in env:
            for key in KEYS:
                if item.startswith(key):
                    gid = item[len(key):].decode(errors="ignore")
                    if gid.isdigit() and gid not in IGNORE_IDS:
                        pid = int(proc.name)
                        if best is None or pid > best[0]:
                            best = (pid, gid)
    return best[1] if best else None


def steamapps_dirs():
    seen = set()
    for root in STEAM_ROOTS:
        base = root / "steamapps"
        if base.is_dir() and base.resolve() not in seen:
            seen.add(base.resolve())
            yield base
        vdf = base / "libraryfolders.vdf"
        if vdf.is_file():
            for m in re.finditer(r'"path"\s+"([^"]+)"', vdf.read_text(errors="ignore")):
                lib = Path(m.group(1)) / "steamapps"
                if lib.is_dir() and lib.resolve() not in seen:
                    seen.add(lib.resolve())
                    yield lib


def game_name(app_id):
    for base in steamapps_dirs():
        manifest = base / f"appmanifest_{app_id}.acf"
        if manifest.is_file():
            m = re.search(r'"name"\s+"([^"]+)"', manifest.read_text(errors="ignore"))
            if m:
                return m.group(1)
    return None


def safe(name):
    return re.sub(r'[\\/:*?"<>|]', "", name).strip() or "Desktop"


def current_game():
    app_id = running_app_id()
    if not app_id:
        return "Desktop"
    return safe(game_name(app_id) or f"Steam {app_id}")