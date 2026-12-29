#!/usr/bin/env bash
# Zero-polling event-driven SNI presence indicator for Waybar (0% CPU when idle).
set -u

TARGET_ID="${1:-}"
LABEL="${2:-}"
[[ -z "$TARGET_ID" || -z "$LABEL" ]] && exit 1

trap 'kill $(jobs -p) 2>/dev/null || true' EXIT INT TERM

last="unset"

check_present() {
    python3 - "$TARGET_ID" <<'PY' 2>/dev/null
import sys
import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

target = sys.argv[1].lower()
bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
try:
    items = bus.call_sync(
        "org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher",
        "org.freedesktop.DBus.Properties", "Get",
        GLib.Variant("(ss)", ("org.kde.StatusNotifierWatcher", "RegisteredStatusNotifierItems")),
        GLib.VariantType("(v)"), Gio.DBusCallFlags.NONE, 1500, None
    ).unpack()[0]
except Exception:
    sys.exit(1)

for item in items:
    if "/" not in item:
        continue
    dest, path = item.split("/", 1)
    try:
        sni_id = bus.call_sync(
            dest, "/" + path,
            "org.freedesktop.DBus.Properties", "Get",
            GLib.Variant("(ss)", ("org.kde.StatusNotifierItem", "Id")),
            GLib.VariantType("(v)"), Gio.DBusCallFlags.NONE, 1000, None
        ).unpack()[0]
        if str(sni_id).lower() == target:
            sys.exit(0)
    except Exception:
        continue
sys.exit(1)
PY
}

emit() {
    local state
    if check_present; then
        state="on"
    else
        state="off"
    fi
    if [[ "$state" != "$last" ]]; then
        last="$state"
        if [[ "$state" == "on" ]]; then
            printf '{"text":"%s"}\n' "$LABEL"
        else
            printf '{"text":""}\n'
        fi
    fi
}

emit

while IFS= read -r line; do
    if [[ "$line" == *"StatusNotifierItemRegistered"* || "$line" == *"StatusNotifierItemUnregistered"* ]]; then
        emit
    fi
done < <(dbus-monitor --session "type='signal',interface='org.kde.StatusNotifierWatcher'" 2>/dev/null)
