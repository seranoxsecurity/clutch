import json
from pathlib import Path

PATH = Path.home() / ".config" / "clutch" / "config.json"
DEFAULTS = {
    "auto_preview": True,
    "game_audio_only": False,
    "game_audio_apps": "",
}


def load():
    try:
        data = json.loads(PATH.read_text())
    except (OSError, ValueError):
        data = {}
    return {**DEFAULTS, **data}


def save(cfg):
    PATH.parent.mkdir(parents=True, exist_ok=True)
    PATH.write_text(json.dumps(cfg, indent=2))