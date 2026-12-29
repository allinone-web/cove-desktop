#!/usr/bin/env python3
"""Unified lightweight GTK4 top-bar popovers (Input / Sound / Battery) matching wifi-menu.py."""

import calendar
import datetime
import glob
import os
import re
import signal
import subprocess
import sys

os.environ.setdefault("GTK_A11Y", "none")
os.environ.setdefault("GSK_RENDERER", "cairo")

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

UID = os.getuid()
PID_FILE = f"/run/user/{UID}/waybar-bar-popover.pid"
WIFI_PID_FILE = f"/run/user/{UID}/waybar-wifi-menu.pid"

CSS = b"""
window.bar-popover {
  background-color: #1b1e25;
  color: #eef1f6;
  font-weight: 500;
  border: 1px solid #303540;
  border-radius: 10px;
}

.pop-card {
  padding: 6px;
}

.pop-header {
  padding: 3px 8px 4px 8px;
}

.pop-title {
  font-size: 1.04em;
  font-weight: 600;
  color: #f5f7fa;
}

.pop-sub {
  font-size: 0.90em;
  color: #9aa3b2;
  padding: 0 8px 4px 8px;
}

.pop-section {
  font-size: 0.85em;
  font-weight: 600;
  color: #828b9c;
  padding: 3px 8px 2px 8px;
}

.pop-sep {
  background-color: #2c313c;
  min-height: 1px;
  margin: 4px 6px;
}

.pop-kv {
  padding: 3px 8px;
}

.pop-k {
  font-size: 0.94em;
  color: #9aa3b2;
}

.pop-v {
  font-size: 0.94em;
  font-weight: 500;
  color: #eef1f6;
}

switch.pop-switch {
  min-width: 28px;
  min-height: 16px;
  border-radius: 999px;
  background-color: #363c48;
  border: none;
  padding: 0;
  box-shadow: none;
}

switch.pop-switch:checked {
  background-color: #6ea8fe;
}

switch.pop-switch > slider {
  min-width: 12px;
  min-height: 12px;
  margin: 2px;
  border-radius: 999px;
  background-color: #ffffff;
  border: none;
  box-shadow: none;
}

button.pop-row {
  background-image: none;
  background-color: transparent;
  border: none;
  border-radius: 6px;
  box-shadow: none;
  padding: 4px 8px;
  min-height: 26px;
  color: #e6eaf0;
}

button.pop-row:hover {
  background-image: none;
  background-color: #272c36;
  color: #ffffff;
}

button.pop-row:active {
  background-image: none;
  background-color: #313744;
}

.pop-check {
  font-size: 1em;
  font-weight: 600;
  color: #6ea8fe;
  min-width: 16px;
}

.pop-slider-box {
  padding: 2px 8px 4px 8px;
}

scale.pop-scale trough {
  min-height: 4px;
  border-radius: 999px;
  background-color: #323846;
}

scale.pop-scale highlight {
  min-height: 4px;
  border-radius: 999px;
  background-color: #6ea8fe;
}

scale.pop-scale slider {
  min-width: 14px;
  min-height: 14px;
  margin: -5px 0;
  border-radius: 999px;
  background-color: #ffffff;
  border: none;
  box-shadow: none;
}

.cal-dow {
  font-size: 0.84em;
  font-weight: 600;
  color: #828b9c;
  min-width: 28px;
  min-height: 22px;
}

.cal-day {
  font-size: 0.92em;
  font-weight: 500;
  color: #e6eaf0;
  min-width: 28px;
  min-height: 26px;
  border-radius: 999px;
}

.cal-day.muted {
  color: #555d6d;
}

.cal-day.today {
  background-color: #6ea8fe;
  color: #10141c;
  font-weight: 700;
}

button.cal-nav {
  background-image: none;
  background-color: transparent;
  border: none;
  border-radius: 6px;
  box-shadow: none;
  min-width: 24px;
  min-height: 24px;
  padding: 0 6px;
  color: #c8d0dc;
  font-weight: 600;
}

button.cal-nav:hover {
  background-color: #272c36;
  color: #ffffff;
}
"""


def _kill_pid_file(path: str) -> tuple[bool, str]:
    if not os.path.exists(path):
        return False, ""
    mode = ""
    killed = False
    try:
        parts = open(path, "r", encoding="utf-8").read().strip().split()
        pid = int(parts[0])
        mode = parts[1] if len(parts) > 1 else ""
        os.kill(pid, signal.SIGTERM)
        killed = True
    except (ValueError, ProcessLookupError, PermissionError, OSError):
        pass
    try:
        os.unlink(path)
    except OSError:
        pass
    return killed, mode


def handle_singleton(mode: str) -> bool:
    """Close any other open top-bar popover; return True if toggling the same mode off."""
    _kill_pid_file(WIFI_PID_FILE)
    killed, prev_mode = _kill_pid_file(PID_FILE)
    return killed and prev_mode == mode


def cleanup_pid() -> None:
    try:
        if os.path.exists(PID_FILE):
            parts = open(PID_FILE, "r", encoding="utf-8").read().strip().split()
            if parts and parts[0] == str(os.getpid()):
                os.unlink(PID_FILE)
    except OSError:
        pass


def run_cmd(args: list[str], timeout: float = 3.0) -> str:
    try:
        res = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        return res.stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def read_str(path: str, default: str = "") -> str:
    try:
        return open(path, "r", encoding="utf-8", errors="ignore").read().strip()
    except OSError:
        return default


def read_int(path: str, default: int = 0) -> int:
    try:
        return int(read_str(path))
    except ValueError:
        return default


def open_system_settings(win: Gtk.Window) -> None:
    subprocess.Popen(
        [os.path.expanduser("~/.local/bin/system-settings")],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    win.close()


def make_sep() -> Gtk.Box:
    sep = Gtk.Box()
    sep.add_css_class("pop-sep")
    return sep


def make_menu_row(label_text: str, checked: bool | None = None, on_click=None) -> Gtk.Button:
    btn = Gtk.Button()
    btn.add_css_class("pop-row")
    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)

    lbl = Gtk.Label(label=label_text, xalign=0.0)
    lbl.set_hexpand(True)
    lbl.set_ellipsize(Pango.EllipsizeMode.END)
    row.append(lbl)

    if checked is not None:
        chk = Gtk.Label(label="✓" if checked else "")
        chk.add_css_class("pop-check")
        row.append(chk)

    btn.set_child(row)
    if on_click is not None:
        btn.connect("clicked", on_click)
    return btn


def make_kv_row(key: str, val: str) -> Gtk.Box:
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
    box.add_css_class("pop-kv")
    lk = Gtk.Label(label=key, xalign=0.0)
    lk.add_css_class("pop-k")
    lk.set_hexpand(True)
    lv = Gtk.Label(label=val, xalign=1.0)
    lv.add_css_class("pop-v")
    box.append(lk)
    box.append(lv)
    return box


def _find_sni_item(target_id: str) -> tuple[str, str, str] | None:
    """Locate (bus_name, menu_path, title) for an SNI tray app by its Id."""
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    try:
        res = bus.call_sync(
            "org.kde.StatusNotifierWatcher",
            "/StatusNotifierWatcher",
            "org.freedesktop.DBus.Properties",
            "Get",
            GLib.Variant("(ss)", ("org.kde.StatusNotifierWatcher", "RegisteredStatusNotifierItems")),
            GLib.VariantType("(v)"),
            Gio.DBusCallFlags.NONE,
            2000,
            None,
        )
        items = res.unpack()[0]
    except GLib.Error:
        return None

    for item in items:
        if "/" not in item:
            continue
        dest, path = item.split("/", 1)
        path = "/" + path
        try:
            props = bus.call_sync(
                dest,
                path,
                "org.freedesktop.DBus.Properties",
                "GetAll",
                GLib.Variant("(s)", ("org.kde.StatusNotifierItem",)),
                GLib.VariantType("(a{sv})"),
                Gio.DBusCallFlags.NONE,
                1500,
                None,
            ).unpack()[0]
        except GLib.Error:
            continue
        sni_id = str(props.get("Id", ""))
        if sni_id.lower() == target_id.lower():
            menu_path = str(props.get("Menu", ""))
            title = str(props.get("Title", "") or sni_id)
            if title == "ViberPC":
                title = "Viber"
            return dest, menu_path, title
    return None


def _dbusmenu_event(dest: str, menu_path: str, item_id: int) -> None:
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        bus.call_sync(
            dest,
            menu_path,
            "com.canonical.dbusmenu",
            "Event",
            GLib.Variant("(isvu)", (item_id, "clicked", GLib.Variant("s", ""), 0)),
            None,
            Gio.DBusCallFlags.NONE,
            2000,
            None,
        )
    except GLib.Error:
        pass


class BarPopover(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application, mode: str, arg: str = "") -> None:
        super().__init__(application=app)
        self.mode = mode
        self.arg = arg
        self._was_active = False

        self.set_decorated(False)
        self.set_resizable(False)
        self.add_css_class("bar-popover")

        key_ctrl = Gtk.EventControllerKey()
        key_ctrl.connect("key-pressed", self._on_key)
        self.add_controller(key_ctrl)
        self.connect("notify::is-active", self._on_active_changed)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        card.add_css_class("pop-card")

        if mode == "input":
            self.set_default_size(210, -1)
            self._build_input(card)
        elif mode == "audio":
            self.set_default_size(265, -1)
            self._build_audio(card)
        elif mode == "clock":
            self.set_default_size(240, -1)
            self._build_clock(card)
        elif mode == "dbusmenu":
            self.set_default_size(215, -1)
            self._build_dbusmenu(card, arg)
        else:
            self.set_default_size(255, -1)
            self._build_battery(card)

        self.set_child(card)
        self.present()

    def _on_key(self, _ctrl, keyval, _keycode, _state) -> bool:
        if keyval == Gdk.KEY_Escape:
            self.close()
            return True
        return False

    def _on_active_changed(self, _win, _pspec) -> None:
        if self.is_active():
            self._was_active = True
        elif self._was_active:
            self.close()

    # ---------- INPUT METHOD ----------
    def _build_input(self, card: Gtk.Box) -> None:
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        hdr.add_css_class("pop-header")
        t = Gtk.Label(label="Input Method", xalign=0.0)
        t.add_css_class("pop-title")
        hdr.append(t)
        card.append(hdr)
        card.append(make_sep())

        cur = run_cmd(["fcitx5-remote", "-n"]).strip()
        is_cn = cur == "pinyin"

        def switch_im(flag: str):
            def _cb(_btn):
                subprocess.run(["fcitx5-remote", flag], check=False)
                self.close()
            return _cb

        card.append(make_menu_row("English", checked=not is_cn, on_click=switch_im("-c")))
        card.append(make_menu_row("中文拼音", checked=is_cn, on_click=switch_im("-o")))
        card.append(make_sep())
        card.append(make_menu_row("Input Settings…", on_click=lambda _b: open_system_settings(self)))

    # ---------- AUDIO / SOUND ----------
    def _probe_audio(self) -> tuple[float, bool, list[dict]]:
        vol_out = run_cmd(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
        m = re.search(r"Volume:\s*([0-9.]+)", vol_out)
        vol = float(m.group(1)) if m else 0.5
        muted = "[MUTED]" in vol_out

        sinks: list[dict] = []
        status = run_cmd(["wpctl", "status"])
        in_audio = False
        in_sinks = False
        for line in status.splitlines():
            if line.startswith("Audio"):
                in_audio = True
                continue
            if in_audio and line and not line[0].isspace() and not line.startswith("├") and not line.startswith("└") and not line.startswith("│"):
                break
            if in_audio and "Sinks:" in line:
                in_sinks = True
                continue
            if in_sinks:
                if "Sources:" in line or "Filters:" in line or "Streams:" in line:
                    break
                sm = re.search(r"(\*)?\s+(\d+)\.\s+(.+?)\s+\[vol:", line)
                if sm:
                    sinks.append({
                        "default": bool(sm.group(1)),
                        "id": sm.group(2),
                        "name": sm.group(3).strip(),
                    })
        return min(max(vol, 0.0), 1.0), muted, sinks

    def _build_audio(self, card: Gtk.Box) -> None:
        vol, muted, sinks = self._probe_audio()

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        hdr.add_css_class("pop-header")
        t = Gtk.Label(label="Sound", xalign=0.0)
        t.add_css_class("pop-title")
        t.set_hexpand(True)
        hdr.append(t)

        sw = Gtk.Switch()
        sw.add_css_class("pop-switch")
        sw.set_active(not muted)
        sw.set_valign(Gtk.Align.CENTER)
        sw.connect("state-set", lambda _s, active: (subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0" if active else "1"], check=False), False)[1])
        hdr.append(sw)
        card.append(hdr)

        sbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        sbox.add_css_class("pop-slider-box")
        pct_lbl = Gtk.Label(label=f"{int(round(vol * 100))}%", xalign=1.0)
        pct_lbl.add_css_class("pop-v")
        pct_lbl.set_width_chars(4)

        adj = Gtk.Adjustment(value=round(vol * 100), lower=0, upper=100, step_increment=5, page_increment=10)
        scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=adj)
        scale.add_css_class("pop-scale")
        scale.set_draw_value(False)
        scale.set_hexpand(True)

        def on_val_changed(sc: Gtk.Scale):
            v = int(round(sc.get_value()))
            pct_lbl.set_text(f"{v}%")
            subprocess.Popen(
                ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{v}%"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

        scale.connect("value-changed", on_val_changed)
        sbox.append(scale)
        sbox.append(pct_lbl)
        card.append(sbox)

        if sinks:
            card.append(make_sep())
            sec = Gtk.Label(label="Output", xalign=0.0)
            sec.add_css_class("pop-section")
            card.append(sec)

            def select_sink(sid: str):
                def _cb(_btn):
                    subprocess.run(["wpctl", "set-default", sid], check=False)
                    self.close()
                return _cb

            for s in sinks:
                card.append(make_menu_row(s["name"], checked=s["default"], on_click=select_sink(s["id"])))

        card.append(make_sep())
        card.append(make_menu_row("Sound Settings…", on_click=lambda _b: open_system_settings(self)))

    # ---------- BATTERY ----------
    def _build_battery(self, card: Gtk.Box) -> None:
        bat = "/sys/class/power_supply/BAT0"
        cap = read_int(f"{bat}/capacity", 0)
        status = read_str(f"{bat}/status", "Unknown")
        v_uv = read_int(f"{bat}/voltage_now", 0)
        i_ua = abs(read_int(f"{bat}/current_now", 0))
        watts = (v_uv * i_ua) / 1e12 if v_uv and i_ua else 0.0
        full = read_int(f"{bat}/charge_full", 0)
        design = read_int(f"{bat}/charge_full_design", 0)
        health = (full / design * 100.0) if full and design else 0.0
        cycles = read_int(f"{bat}/cycle_count", 0)
        temp_c = read_int(f"{bat}/temp", 0) / 10.0

        pl1_w = read_int("/sys/class/powercap/intel-rapl:0/constraint_0_power_limit_uw", 0) / 1e6
        tcc = -1
        for cd in sorted(glob.glob("/sys/class/thermal/cooling_device*")):
            if read_str(f"{cd}/type") == "TCC Offset":
                tcc = read_int(f"{cd}/cur_state", -1)
                break

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        hdr.add_css_class("pop-header")
        t = Gtk.Label(label="Battery", xalign=0.0)
        t.add_css_class("pop-title")
        t.set_hexpand(True)
        p = Gtk.Label(label=f"{cap}%", xalign=1.0)
        p.add_css_class("pop-title")
        hdr.append(t)
        hdr.append(p)
        card.append(hdr)

        if status == "Charging":
            sub_txt = f"Charging · +{watts:.1f} W" if watts > 0.1 else "Charging"
        elif status == "Discharging":
            sub_txt = f"On Battery · -{watts:.1f} W" if watts > 0.1 else "On Battery"
        else:
            sub_txt = status
        sub = Gtk.Label(label=sub_txt, xalign=0.0)
        sub.add_css_class("pop-sub")
        card.append(sub)

        card.append(make_sep())
        if health > 0:
            cond = "Normal" if health >= 80 else "Service"
            card.append(make_kv_row("Condition", f"{cond} · {health:.0f}%"))
        if cycles > 0:
            card.append(make_kv_row("Cycle Count", str(cycles)))
        if temp_c > 0:
            card.append(make_kv_row("Temperature", f"{temp_c:.1f}°C"))
        if pl1_w > 0:
            ceil_txt = f" · {100 - tcc}°C" if tcc >= 0 else ""
            card.append(make_kv_row("Power Wall", f"PL1 {pl1_w:.1f}W{ceil_txt}"))

        card.append(make_sep())
        card.append(make_menu_row("Battery Settings…", on_click=lambda _b: open_system_settings(self)))

    # ---------- CLOCK / CALENDAR ----------
    def _build_clock(self, card: Gtk.Box) -> None:
        today = datetime.date.today()
        state = {"y": today.year, "m": today.month}

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        hdr.add_css_class("pop-header")
        title_lbl = Gtk.Label(xalign=0.0)
        title_lbl.add_css_class("pop-title")
        title_lbl.set_hexpand(True)

        prev_btn = Gtk.Button(label="‹")
        prev_btn.add_css_class("cal-nav")
        next_btn = Gtk.Button(label="›")
        next_btn.add_css_class("cal-nav")

        hdr.append(title_lbl)
        hdr.append(prev_btn)
        hdr.append(next_btn)
        card.append(hdr)
        card.append(make_sep())

        grid_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        grid_wrap.set_margin_start(4)
        grid_wrap.set_margin_end(4)
        grid_wrap.set_margin_bottom(4)
        card.append(grid_wrap)

        cal = calendar.Calendar(firstweekday=6)  # Sunday first (macOS style)

        def render() -> None:
            while (child := grid_wrap.get_first_child()) is not None:
                grid_wrap.remove(child)

            y, m = state["y"], state["m"]
            title_lbl.set_text(f"{y}年{m}月")

            grid = Gtk.Grid()
            grid.set_row_spacing(2)
            grid.set_column_spacing(2)
            grid.set_column_homogeneous(True)

            for col, name in enumerate(["日", "一", "二", "三", "四", "五", "六"]):
                lbl = Gtk.Label(label=name)
                lbl.add_css_class("cal-dow")
                grid.attach(lbl, col, 0, 1, 1)

            for r, week in enumerate(cal.monthdatescalendar(y, m), start=1):
                for c, d in enumerate(week):
                    lbl = Gtk.Label(label=str(d.day))
                    lbl.add_css_class("cal-day")
                    if d.month != m:
                        lbl.add_css_class("muted")
                    if d == today:
                        lbl.add_css_class("today")
                    grid.attach(lbl, c, r, 1, 1)

            grid_wrap.append(grid)

        def shift(delta: int):
            def _cb(_btn):
                m = state["m"] + delta
                y = state["y"]
                if m < 1:
                    m, y = 12, y - 1
                elif m > 12:
                    m, y = 1, y + 1
                state["y"], state["m"] = y, m
                render()
            return _cb

        prev_btn.connect("clicked", shift(-1))
        next_btn.connect("clicked", shift(1))
        render()

    # ---------- UNIVERSAL DBUSMENU TAKEOVER ----------
    def _build_dbusmenu(self, card: Gtk.Box, target_id: str) -> None:
        found = _find_sni_item(target_id)
        if not found or not found[1]:
            hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            hdr.add_css_class("pop-header")
            t = Gtk.Label(label=target_id, xalign=0.0)
            t.add_css_class("pop-title")
            hdr.append(t)
            card.append(hdr)
            sub = Gtk.Label(label="Not running", xalign=0.0)
            sub.add_css_class("pop-sub")
            card.append(sub)
            return

        dest, menu_path, title = found
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        hdr.add_css_class("pop-header")
        t = Gtk.Label(label=title, xalign=0.0)
        t.add_css_class("pop-title")
        hdr.append(t)
        card.append(hdr)
        card.append(make_sep())

        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        try:
            bus.call_sync(
                dest,
                menu_path,
                "com.canonical.dbusmenu",
                "AboutToShow",
                GLib.Variant("(i)", (0,)),
                GLib.VariantType("(b)"),
                Gio.DBusCallFlags.NONE,
                1000,
                None,
            )
        except GLib.Error:
            pass

        try:
            layout = bus.call_sync(
                dest,
                menu_path,
                "com.canonical.dbusmenu",
                "GetLayout",
                GLib.Variant("(iias)", (0, -1, [])),
                GLib.VariantType("(u(ia{sv}av))"),
                Gio.DBusCallFlags.NONE,
                2000,
                None,
            ).unpack()
            children = layout[1][2]
        except GLib.Error:
            children = []

        for child in children:
            item_id, props, _sub = child
            if props.get("visible", True) is False:
                continue
            if props.get("type") == "separator":
                card.append(make_sep())
                continue
            raw_lbl = str(props.get("label", ""))
            lbl = raw_lbl.replace("__", "\x00").replace("_", "").replace("\x00", "_")
            if not lbl:
                continue
            enabled = props.get("enabled", True) is not False
            toggle_type = str(props.get("toggle-type", ""))
            checked = None
            if toggle_type in ("checkmark", "radio"):
                checked = int(props.get("toggle-state", 0)) == 1

            if not enabled:
                sub = Gtk.Label(label=lbl, xalign=0.0)
                sub.add_css_class("pop-sub")
                card.append(sub)
            else:
                def on_item(_btn, iid=item_id):
                    _dbusmenu_event(dest, menu_path, iid)
                    self.close()
                card.append(make_menu_row(lbl, checked=checked, on_click=on_item))


class PopoverApp(Gtk.Application):
    def __init__(self, mode: str, arg: str = "") -> None:
        if mode == "input":
            app_id = "org.local.BarPopoverLeft"
        elif mode == "dbusmenu":
            app_id = "org.local.BarPopoverTray"
        elif mode == "clock":
            app_id = "org.local.BarPopoverCenter"
        else:
            app_id = "org.local.BarPopoverRight"
        super().__init__(
            application_id=app_id,
            flags=Gio.ApplicationFlags.NON_UNIQUE,
        )
        self.mode = mode
        self.arg = arg
        self.win: BarPopover | None = None

    def do_activate(self) -> None:
        if self.win is None:
            provider = Gtk.CssProvider()
            provider.load_from_data(CSS)
            Gtk.StyleContext.add_provider_for_display(
                Gdk.Display.get_default(),
                provider,
                Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
            )
            self.win = BarPopover(self, self.mode, self.arg)
        else:
            self.win.present()


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "battery"
    arg = sys.argv[2] if len(sys.argv) > 2 else ""
    if mode not in ("input", "audio", "battery", "clock", "dbusmenu"):
        print(f"Usage: {sys.argv[0]} [input|audio|battery|clock|dbusmenu <sni-id>]", file=sys.stderr)
        return 1

    key = f"{mode}:{arg}" if arg else mode
    if handle_singleton(key):
        return 0

    with open(PID_FILE, "w", encoding="utf-8") as f:
        f.write(f"{os.getpid()} {key}")

    app = PopoverApp(mode, arg)
    signal.signal(signal.SIGTERM, lambda *_: GLib.idle_add(app.quit))
    try:
        return app.run(None)
    finally:
        cleanup_pid()


if __name__ == "__main__":
    sys.exit(main())
