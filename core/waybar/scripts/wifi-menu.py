#!/usr/bin/env python3
"""Native GTK4 Wi-Fi popover with crisp fractional scaling and zero translucency overhead."""

import os
import re
import signal
import subprocess
import sys
import threading

os.environ.setdefault("GTK_A11Y", "none")
os.environ.setdefault("GSK_RENDERER", "cairo")

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

PID_FILE = f"/run/user/{os.getuid()}/waybar-wifi-menu.pid"
SIGNAL_ICON = "󰢾"
LOCK_ICON = "󰌾"

CSS = b"""
window.wifi-popover {
  background-color: #1b1e25;
  color: #eef1f6;
  font-weight: 500;
  border: 1px solid #303540;
  border-radius: 10px;
}

.wifi-card {
  padding: 6px;
}

.wifi-header {
  padding: 3px 8px 5px 8px;
}

.wifi-title {
  font-size: 1.04em;
  font-weight: 600;
  color: #f5f7fa;
}

.wifi-sep {
  background-color: #2c313c;
  min-height: 1px;
  margin: 4px 6px;
}

switch.wifi-switch {
  min-width: 28px;
  min-height: 16px;
  border-radius: 999px;
  background-color: #363c48;
  border: none;
  padding: 0;
  box-shadow: none;
}

switch.wifi-switch:checked {
  background-color: #6ea8fe;
}

switch.wifi-switch > slider {
  min-width: 12px;
  min-height: 12px;
  margin: 2px;
  border-radius: 999px;
  background-color: #ffffff;
  border: none;
  box-shadow: none;
}

button.wifi-row {
  background-image: none;
  background-color: transparent;
  border: none;
  border-radius: 6px;
  box-shadow: none;
  padding: 4px 8px;
  min-height: 26px;
  color: #e6eaf0;
}

button.wifi-row:hover {
  background-image: none;
  background-color: #272c36;
}

button.wifi-row:active {
  background-image: none;
  background-color: #313744;
}

button.wifi-row.active-net {
  color: #ffffff;
}

.wifi-sig {
  font-family: "JetBrainsMono Nerd Font Propo", sans-serif;
  font-size: 1em;
  min-width: 15px;
  color: #f2f4f8;
}

.wifi-ssid {
  font-size: 1em;
  font-weight: 500;
}

.wifi-check {
  font-size: 1em;
  font-weight: 600;
  color: #6ea8fe;
}

.wifi-lock {
  font-family: "JetBrainsMono Nerd Font Propo", sans-serif;
  font-size: 0.88em;
  color: #68707f;
}

.wifi-muted {
  font-size: 0.96em;
  color: #828998;
  padding: 6px 8px;
}

.wifi-inline {
  background-color: #232730;
  border-radius: 7px;
  padding: 7px 8px;
  margin: 2px 2px 4px 2px;
}

.wifi-inline-label {
  font-size: 0.92em;
  color: #c2c8d4;
}

entry.wifi-entry {
  background-image: none;
  background-color: #14171d;
  border: 1px solid #353b47;
  border-radius: 6px;
  padding: 3px 8px;
  min-height: 26px;
  font-size: 1em;
  color: #f5f7fa;
  caret-color: #6ea8fe;
  box-shadow: none;
}

entry.wifi-entry:focus-within {
  border-color: #6ea8fe;
}

button.wifi-btn {
  background-image: none;
  background-color: #2e3440;
  border: none;
  border-radius: 5px;
  padding: 4px 10px;
  min-height: 24px;
  font-size: 0.94em;
  font-weight: 500;
  color: #eef1f6;
  box-shadow: none;
}

button.wifi-btn:hover {
  background-image: none;
  background-color: #3a4252;
  color: #ffffff;
}

button.wifi-btn.primary {
  background-image: none;
  background-color: #3b82f6;
  color: #ffffff;
  font-weight: 600;
}

button.wifi-btn.primary:hover {
  background-image: none;
  background-color: #2563eb;
  color: #ffffff;
}

button.wifi-btn.danger {
  color: #ff9494;
}

button.wifi-menu-row {
  background-image: none;
  background-color: transparent;
  border: none;
  border-radius: 6px;
  box-shadow: none;
  padding: 4px 8px;
  min-height: 25px;
  font-size: 0.96em;
  font-weight: 500;
  color: #e6eaf0;
}

button.wifi-menu-row:hover {
  background-image: none;
  background-color: #272c36;
  color: #ffffff;
}

button.wifi-menu-row:active {
  background-image: none;
  background-color: #313744;
}

button.wifi-menu-row:disabled {
  color: #7c8494;
}

scrollbar slider {
  min-width: 3px;
  border-radius: 3px;
  background-color: #3d4452;
}
"""


def toggle_existing() -> bool:
    if not os.path.exists(PID_FILE):
        return False
    try:
        pid = int(open(PID_FILE).read().strip())
        os.kill(pid, signal.SIGTERM)
        try:
            os.unlink(PID_FILE)
        except OSError:
            pass
        return True
    except (ValueError, ProcessLookupError, PermissionError, OSError):
        try:
            os.unlink(PID_FILE)
        except OSError:
            pass
        return False


def notify(title: str, body: str = "") -> None:
    cmd = ["notify-send", "-a", "Wi-Fi", "-t", "2400", title]
    if body:
        cmd.append(body)
    subprocess.run(cmd, check=False)


def run_nmcli(args: list[str], timeout: int = 18) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["nmcli", *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def unescape_terse(line: str) -> list[str]:
    parts = re.split(r"(?<!\\):", line)
    return [p.replace(r"\:", ":").replace(r"\\", "\\") for p in parts]


def get_wifi_enabled() -> bool:
    return run_nmcli(["radio", "wifi"]).stdout.strip().lower() == "enabled"


def get_saved_wifi() -> set[str]:
    res = run_nmcli(["-t", "-f", "NAME,TYPE", "connection", "show"])
    names: set[str] = set()
    for line in res.stdout.splitlines():
        if not line:
            continue
        cols = unescape_terse(line)
        if len(cols) >= 2 and cols[1] == "802-11-wireless":
            names.add(cols[0])
    return names


def fetch_networks(rescan: bool = False) -> tuple[bool, list[dict], set[str]]:
    enabled = get_wifi_enabled()
    if not enabled:
        return False, [], set()
    res = run_nmcli(
        [
            "-t",
            "-f",
            "IN-USE,SIGNAL,SECURITY,SSID",
            "device",
            "wifi",
            "list",
            "--rescan",
            "yes" if rescan else "no",
        ],
        timeout=20,
    )
    by_ssid: dict[str, dict] = {}
    for line in res.stdout.splitlines():
        if not line:
            continue
        cols = unescape_terse(line)
        if len(cols) < 4:
            continue
        in_use = cols[0].strip() == "*"
        try:
            sig = int(cols[1].strip() or "0")
        except ValueError:
            sig = 0
        security = cols[2].strip()
        ssid = ":".join(cols[3:]).strip()
        if not ssid:
            continue
        prev = by_ssid.get(ssid)
        if prev is None:
            by_ssid[ssid] = {
                "ssid": ssid,
                "signal": sig,
                "secured": bool(security and security != "--"),
                "in_use": in_use,
            }
        else:
            prev["in_use"] = prev["in_use"] or in_use
            if sig > prev["signal"]:
                prev["signal"] = sig
            prev["secured"] = prev["secured"] or bool(security and security != "--")

    nets = sorted(
        by_ssid.values(),
        key=lambda n: (not n["in_use"], -n["signal"], n["ssid"].lower()),
    )
    return True, nets, get_saved_wifi()


class WifiPopover(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="Wi-Fi")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_default_size(244, -1)
        self.add_css_class("wifi-popover")

        self._seen_active = False
        self._updating_switch = False
        self._busy = False
        self._saved: set[str] = set()
        self._expanded_ssid: str | None = None
        self._password_net: dict | None = None

        self.connect("notify::is-active", self._on_active_changed)
        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key_ctrl)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.set_size_request(244, -1)
        card.add_css_class("wifi-card")
        self.set_child(card)

        # Header
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        header.add_css_class("wifi-header")
        title = Gtk.Label(label="Wi-Fi", xalign=0)
        title.set_hexpand(True)
        title.add_css_class("wifi-title")
        header.append(title)

        self.switch = Gtk.Switch()
        self.switch.add_css_class("wifi-switch")
        self.switch.set_valign(Gtk.Align.CENTER)
        self.switch.connect("state-set", self._on_switch_toggled)
        header.append(self.switch)
        card.append(header)

        sep1 = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        sep1.add_css_class("wifi-sep")
        card.append(sep1)

        # Network list (only enables scrolling when needed, eliminating empty space)
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.NEVER)
        self.scroll.set_propagate_natural_height(True)
        self.scroll.set_min_content_height(0)
        self.scroll.set_max_content_height(196)
        self.list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.scroll.set_child(self.list_box)
        card.append(self.scroll)

        # Inline password holder
        self.inline_holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.append(self.inline_holder)

        sep2 = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        sep2.add_css_class("wifi-sep")
        card.append(sep2)

        # Menu actions (standard macOS single-column rows)
        menu_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)

        self.rescan_btn, self._rescan_lbl = self._make_menu_row("Rescan")
        self.rescan_btn.connect("clicked", lambda *_: self.reload_async(rescan=True))
        menu_box.append(self.rescan_btn)

        settings_btn, _ = self._make_menu_row("Settings")
        settings_btn.connect("clicked", self._open_settings)
        menu_box.append(settings_btn)
        card.append(menu_box)

        sep3 = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        sep3.add_css_class("wifi-sep")
        card.append(sep3)

        # Direct 1-click system power rows
        power_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)

        restart_btn, _ = self._make_menu_row("Restart")
        restart_btn.connect("clicked", lambda *_: self._exec_power("reboot"))
        power_box.append(restart_btn)

        shutdown_btn, _ = self._make_menu_row("Shut Down")
        shutdown_btn.connect("clicked", lambda *_: self._exec_power("poweroff"))
        power_box.append(shutdown_btn)

        card.append(power_box)

        self._render_status("Loading")
        self.present()
        self.reload_async(rescan=False)

    def _on_active_changed(self, _win: Gtk.Window, _pspec: object) -> None:
        if self.is_active():
            self._seen_active = True
        elif self._seen_active:
            self.close()

    def _make_menu_row(self, text: str) -> tuple[Gtk.Button, Gtk.Label]:
        btn = Gtk.Button()
        btn.add_css_class("wifi-menu-row")
        lbl = Gtk.Label(label=text, xalign=0)
        lbl.set_hexpand(True)
        btn.set_child(lbl)
        return btn, lbl

    def _exec_power(self, mode: str) -> None:
        cmd = ["systemctl", "reboot" if mode == "reboot" else "poweroff"]
        subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        self.close()

    def _on_key_pressed(self, _ctrl: object, keyval: int, _keycode: int, _state: object) -> bool:
        if keyval == Gdk.KEY_Escape:
            if self._password_net is not None:
                self._clear_inline()
                return True
            self.close()
            return True
        return False

    def _clear_box(self, box: Gtk.Box) -> None:
        child = box.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            box.remove(child)
            child = nxt

    def _clear_inline(self) -> None:
        self._password_net = None
        self._clear_box(self.inline_holder)

    def _render_status(self, text: str) -> None:
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.NEVER)
        self._clear_box(self.list_box)
        lbl = Gtk.Label(label=text, xalign=0)
        lbl.add_css_class("wifi-muted")
        self.list_box.append(lbl)

    def _on_switch_toggled(self, _switch: Gtk.Switch, state: bool) -> bool:
        if self._updating_switch:
            return False
        self._clear_inline()
        self._expanded_ssid = None
        self._render_status("Turning Wi-Fi On" if state else "Wi-Fi Off")

        def worker() -> None:
            run_nmcli(["radio", "wifi", "on" if state else "off"])
            GLib.idle_add(self.reload_async, state)

        threading.Thread(target=worker, daemon=True).start()
        return False

    def reload_async(self, rescan: bool = False) -> None:
        if self._busy:
            return
        self._busy = True
        self.rescan_btn.set_sensitive(False)
        self._rescan_lbl.set_label("Scanning..." if rescan else "Rescan")

        def worker() -> None:
            data = fetch_networks(rescan=rescan)
            GLib.idle_add(self._apply_networks, *data)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_networks(self, enabled: bool, nets: list[dict], saved: set[str]) -> bool:
        self._busy = False
        self._saved = saved
        self.rescan_btn.set_sensitive(enabled)
        self._rescan_lbl.set_label("Rescan")

        self._updating_switch = True
        self.switch.set_active(enabled)
        self.switch.set_state(enabled)
        self._updating_switch = False

        if not enabled:
            self._render_status("Wi-Fi Off")
            return False

        if not nets:
            self._render_status("No Networks")
            return False

        self.scroll.set_policy(
            Gtk.PolicyType.NEVER,
            Gtk.PolicyType.AUTOMATIC if len(nets) > 6 else Gtk.PolicyType.NEVER,
        )

        self._clear_box(self.list_box)
        for net in nets:
            btn = Gtk.Button()
            btn.add_css_class("wifi-row")
            btn.set_tooltip_text(f"{net['ssid']} ({net['signal']}%)")
            if net["in_use"]:
                btn.add_css_class("active-net")

            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            sig_lbl = Gtk.Label(label=SIGNAL_ICON, xalign=0.5)
            sig_lbl.add_css_class("wifi-sig")
            row.append(sig_lbl)

            ssid_lbl = Gtk.Label(label=net["ssid"], xalign=0)
            ssid_lbl.set_hexpand(True)
            ssid_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            ssid_lbl.add_css_class("wifi-ssid")
            row.append(ssid_lbl)

            if net["in_use"]:
                chk = Gtk.Label(label="✓")
                chk.add_css_class("wifi-check")
                row.append(chk)
            elif net["secured"]:
                lck = Gtk.Label(label=LOCK_ICON)
                lck.add_css_class("wifi-lock")
                row.append(lck)

            btn.set_child(row)
            btn.connect("clicked", self._on_net_clicked, net)
            self.list_box.append(btn)

            if net["in_use"] and self._expanded_ssid == net["ssid"]:
                self.list_box.append(self._build_active_actions(net["ssid"]))

        return False

    def _build_active_actions(self, ssid: str) -> Gtk.Box:
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        box.set_homogeneous(True)
        box.add_css_class("wifi-inline")

        disc = Gtk.Button(label="Disconnect")
        disc.add_css_class("wifi-btn")
        disc.connect("clicked", lambda *_: self._run_action(["connection", "down", "id", ssid], f"Disconnected from {ssid}"))
        box.append(disc)

        forget = Gtk.Button(label="Forget")
        forget.add_css_class("wifi-btn")
        forget.add_css_class("danger")
        forget.connect("clicked", lambda *_: self._run_action(["connection", "delete", "id", ssid], f"Forgot {ssid}"))
        box.append(forget)
        return box

    def _run_action(self, nm_args: list[str], ok_msg: str) -> None:
        self._expanded_ssid = None
        self._render_status("Updating")

        def worker() -> None:
            res = run_nmcli(nm_args, timeout=20)
            if res.returncode == 0:
                notify("Wi-Fi", ok_msg)
            else:
                notify("Wi-Fi Error", res.stderr.strip())
            GLib.idle_add(self.reload_async, False)

        threading.Thread(target=worker, daemon=True).start()

    def _on_net_clicked(self, _btn: Gtk.Button, net: dict) -> None:
        ssid = net["ssid"]
        if net["in_use"]:
            self._clear_inline()
            self._expanded_ssid = None if self._expanded_ssid == ssid else ssid
            self.reload_async(rescan=False)
            return

        self._expanded_ssid = None
        if ssid in self._saved or not net["secured"]:
            self._clear_inline()
            self._connect_async(net, password=None)
        else:
            self._show_password_box(net)

    def _show_password_box(self, net: dict) -> None:
        self._clear_inline()
        self._password_net = net
        ssid = net["ssid"]

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.add_css_class("wifi-inline")

        lbl = Gtk.Label(label=f"Password for {ssid}", xalign=0)
        lbl.set_ellipsize(Pango.EllipsizeMode.END)
        lbl.add_css_class("wifi-inline-label")
        box.append(lbl)

        entry = Gtk.Entry()
        entry.set_visibility(False)
        entry.set_placeholder_text("Password")
        entry.add_css_class("wifi-entry")
        box.append(entry)

        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        btns.set_homogeneous(True)
        cancel = Gtk.Button(label="Cancel")
        cancel.add_css_class("wifi-btn")
        cancel.connect("clicked", lambda *_: self._clear_inline())
        btns.append(cancel)

        ok = Gtk.Button(label="Join")
        ok.add_css_class("wifi-btn")
        ok.add_css_class("primary")

        def submit(*_args: object) -> None:
            pwd = entry.get_text()
            if not pwd:
                return
            self._clear_inline()
            self._connect_async(net, password=pwd)

        ok.connect("clicked", submit)
        entry.connect("activate", submit)
        btns.append(ok)
        box.append(btns)

        self.inline_holder.append(box)
        entry.grab_focus()

    def _connect_async(self, net: dict, password: str | None) -> None:
        ssid = net["ssid"]
        self._render_status(f"Joining {ssid}")

        def worker() -> None:
            if password is None and ssid in self._saved:
                res = run_nmcli(["connection", "up", "id", ssid], timeout=25)
                if res.returncode == 0:
                    notify("Wi-Fi Connected", ssid)
                    GLib.idle_add(self.close)
                    return
                if net["secured"]:
                    GLib.idle_add(self._fallback_password, net)
                    return
                notify("Connection Failed", ssid)
                GLib.idle_add(self.reload_async, False)
                return

            if password is not None and ssid in self._saved:
                run_nmcli(["connection", "delete", "id", ssid])

            cmd = ["device", "wifi", "connect", ssid]
            if password is not None:
                cmd += ["password", password]
            res = run_nmcli(cmd, timeout=25)
            if res.returncode == 0:
                notify("Wi-Fi Connected", ssid)
                GLib.idle_add(self.close)
            else:
                if password is not None:
                    run_nmcli(["connection", "delete", "id", ssid])
                notify("Connection Failed", ssid)
                GLib.idle_add(self.reload_async, False)

        threading.Thread(target=worker, daemon=True).start()

    def _fallback_password(self, net: dict) -> bool:
        self.reload_async(rescan=False)
        self._show_password_box(net)
        return False

    def _open_settings(self, _btn: Gtk.Button) -> None:
        subprocess.Popen(
            [os.path.expanduser("~/.local/bin/system-settings")],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        self.close()


class WifiApp(Gtk.Application):
    def __init__(self) -> None:
        super().__init__(
            application_id="org.local.WifiPopover",
            flags=Gio.ApplicationFlags.NON_UNIQUE,
        )
        self.win: WifiPopover | None = None

    def do_activate(self) -> None:
        if self.win is None:
            provider = Gtk.CssProvider()
            provider.load_from_data(CSS)
            Gtk.StyleContext.add_provider_for_display(
                Gdk.Display.get_default(),
                provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )
            self.win = WifiPopover(self)
        else:
            self.win.present()


def cleanup_pid() -> None:
    try:
        if os.path.exists(PID_FILE) and open(PID_FILE).read().strip() == str(os.getpid()):
            os.unlink(PID_FILE)
    except OSError:
        pass


def main() -> int:
    if toggle_existing():
        return 0

    with open(PID_FILE, "w") as f:
        f.write(str(os.getpid()))

    app = WifiApp()
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGTERM, lambda: (app.quit(), False)[1])
    try:
        return app.run(None)
    finally:
        cleanup_pid()


if __name__ == "__main__":
    sys.exit(main())
