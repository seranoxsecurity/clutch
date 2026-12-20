import os
import shlex
import subprocess
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, Gtk

from clutch import config

LIST_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"
ITEM_SCHEMA = LIST_SCHEMA + ".custom-keybinding"
BASE = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/"
LINK = Path.home() / ".local" / "bin" / "clutch"
CLIPS_DIR = Path.home() / "Videos" / "Clutch"

ACTIONS = [
    {"id": "clutch-save", "label": "Save clip", "args": "save"},
]


def latest_clip():
    clips = list(CLIPS_DIR.glob("*/*.mp4"))
    return max(clips, key=lambda p: p.stat().st_mtime) if clips else None


def ensure_link():
    target = Path(os.environ.get("CLUTCH_BIN", ""))
    if not target.is_file():
        return
    LINK.parent.mkdir(parents=True, exist_ok=True)
    if LINK.is_symlink() or LINK.exists():
        if LINK.resolve() == target.resolve():
            return
        LINK.unlink()
    LINK.symlink_to(target)


def schemas_available():
    src = Gio.SettingsSchemaSource.get_default()
    return src.lookup(LIST_SCHEMA, True) and src.lookup(ITEM_SCHEMA, True)


def item(action_id):
    return Gio.Settings.new_with_path(ITEM_SCHEMA, f"{BASE}{action_id}/")


def register(action_id):
    lst = Gio.Settings.new(LIST_SCHEMA)
    path = f"{BASE}{action_id}/"
    paths = lst.get_strv("custom-keybindings")
    if path not in paths:
        lst.set_strv("custom-keybindings", paths + [path])


def unregister(action_id):
    lst = Gio.Settings.new(LIST_SCHEMA)
    path = f"{BASE}{action_id}/"
    lst.set_strv("custom-keybindings", [p for p in lst.get_strv("custom-keybindings") if p != path])


def get_binding(action):
    return item(action["id"]).get_string("binding")


def set_binding(action, accel):
    if accel:
        ensure_link()
        register(action["id"])
        s = item(action["id"])
        s.set_string("name", f"Clutch: {action['label']}")
        s.set_string("command", f"{shlex.quote(str(LINK))} {action['args']}")
        s.set_string("binding", accel)
    else:
        item(action["id"]).set_string("binding", "")
        unregister(action["id"])
    Gio.Settings.sync()


def pretty(accel):
    if not accel:
        return "Not set"
    ok, key, mods = Gtk.accelerator_parse(accel)
    return Gtk.accelerator_get_label(key, mods) if ok else accel


def service_state():
    r = subprocess.run(
        ["systemctl", "--user", "is-active", "clutch.service"],
        capture_output=True, text=True,
    )
    return r.stdout.strip() or "unknown"


class ShortcutRow(Gtk.Box):
    def __init__(self, window, action):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.action = action
        self.capturing = False

        label = Gtk.Label(label=action["label"], xalign=0, hexpand=True)
        self.button = Gtk.Button(label=pretty(get_binding(action)))
        self.button.set_size_request(170, -1)
        self.button.connect("clicked", self.start_capture)
        clear = Gtk.Button(label="Clear")
        clear.connect("clicked", self.clear)

        self.append(label)
        self.append(self.button)
        self.append(clear)

        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self.on_key)
        window.add_controller(keys)

    def start_capture(self, _btn):
        self.capturing = True
        self.button.set_label("Press keys...")

    def stop_capture(self):
        self.capturing = False
        self.button.set_label(pretty(get_binding(self.action)))

    def clear(self, _btn):
        try:
            set_binding(self.action, "")
        except Exception as exc:
            print("Clutch: could not clear shortcut:", exc, file=sys.stderr)
        self.stop_capture()

    def on_key(self, _ctrl, keyval, _keycode, state):
        if not self.capturing:
            return False
        if keyval == Gdk.KEY_Escape:
            self.stop_capture()
            return True
        mods = state & Gtk.accelerator_get_default_mod_mask()
        keyval = Gdk.keyval_to_lower(keyval)
        if not Gtk.accelerator_valid(keyval, mods):
            return True
        is_fkey = Gdk.KEY_F1 <= keyval <= Gdk.KEY_F24
        if not mods and not is_fkey:
            self.button.set_label("Add Ctrl/Alt/Shift")
            return True
        accel = Gtk.accelerator_name(keyval, mods)
        print(f"Clutch: captured {accel}", file=sys.stderr)
        try:
            set_binding(self.action, accel)
        except Exception as exc:
            print("Clutch: could not save shortcut:", exc, file=sys.stderr)
            self.capturing = False
            self.button.set_label("Error, see terminal")
            return True
        self.stop_capture()
        return True


class ClutchApp(Gtk.Application):
    def __init__(self):
        super().__init__(
            application_id="io.github.clutch.Settings",
            flags=Gio.ApplicationFlags.HANDLES_OPEN,
        )
        self.win = None
        self.video = None
        self.clip_label = None
        self.audio_switch = None
        self.apps_entry = None

    def ensure_window(self):
        if self.win:
            return
        Gtk.Settings.get_default().set_property("gtk-application-prefer-dark-theme", True)
        cfg = config.load()

        win = Gtk.ApplicationWindow(application=self, title="Clutch")
        win.set_default_size(520, -1)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        for side in ("top", "bottom", "start", "end"):
            getattr(box, f"set_margin_{side}")(20)

        box.append(Gtk.Label(label="<b>Clutch</b>", use_markup=True, xalign=0))
        box.append(Gtk.Label(label=f"Replay buffer: {service_state()}", xalign=0))

        self.video = Gtk.Video()
        self.video.set_size_request(480, 270)
        box.append(self.video)
        self.clip_label = Gtk.Label(label="No clips yet", xalign=0)
        self.clip_label.add_css_class("dim-label")
        box.append(self.clip_label)

        pref = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        pref.append(Gtk.Label(label="Open preview after saving", xalign=0, hexpand=True))
        switch = Gtk.Switch(active=cfg["auto_preview"], valign=Gtk.Align.CENTER)
        switch.connect("notify::active", self.on_auto_preview)
        pref.append(switch)
        box.append(pref)

        audio = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        audio.append(Gtk.Label(label="Game audio only (privacy)", xalign=0, hexpand=True))
        self.audio_switch = Gtk.Switch(active=cfg["game_audio_only"], valign=Gtk.Align.CENTER)
        self.audio_switch.connect("notify::active", self.on_audio_changed)
        audio.append(self.audio_switch)
        box.append(audio)

        self.apps_entry = Gtk.Entry()
        self.apps_entry.set_text(cfg["game_audio_apps"])
        self.apps_entry.set_placeholder_text("Extra app names (optional), comma separated")
        self.apps_entry.connect("activate", self.on_audio_changed)
        box.append(self.apps_entry)
        audio_hint = Gtk.Label(
            label="Wine/Proton games are detected automatically. Add names here only for native games. Press Enter to apply.",
            xalign=0, wrap=True,
        )
        audio_hint.add_css_class("dim-label")
        box.append(audio_hint)

        for action in ACTIONS:
            box.append(ShortcutRow(win, action))
        hint = Gtk.Label(
            label="Click a shortcut, then press the new keys. Esc cancels.",
            xalign=0, wrap=True,
        )
        hint.add_css_class("dim-label")
        box.append(hint)

        win.set_child(box)
        self.win = win

    def on_auto_preview(self, switch, _param):
        cfg = config.load()
        cfg["auto_preview"] = switch.get_active()
        config.save(cfg)

    def on_audio_changed(self, *_args):
        cfg = config.load()
        cfg["game_audio_only"] = self.audio_switch.get_active()
        cfg["game_audio_apps"] = self.apps_entry.get_text().strip()
        config.save(cfg)
        subprocess.Popen(["systemctl", "--user", "restart", "clutch.service"])

    def show_clip(self, path, autoplay):
        self.ensure_window()
        self.video.set_autoplay(autoplay)
        self.video.set_filename(None)
        self.video.set_filename(str(path))
        self.clip_label.set_label(f"{path.parent.name} / {path.name}")
        self.win.present()

    def do_activate(self):
        self.ensure_window()
        clip = latest_clip()
        if clip:
            self.show_clip(clip, False)
        else:
            self.win.present()

    def do_open(self, files, n_files, hint):
        self.show_clip(Path(files[-1].get_path()), True)


def main():
    if not schemas_available():
        print("GNOME keyboard shortcut schemas not found. This needs GNOME.")
        sys.exit(1)
    sys.exit(ClutchApp().run(sys.argv))


if __name__ == "__main__":
    main()