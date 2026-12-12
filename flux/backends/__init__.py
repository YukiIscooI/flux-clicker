import os
import sys

from .base import Backend, InputEvent, NullBackend

SETUP_HINT = "Run scripts/linux-setup.sh once and log back in."


def create():
    """Pick the best input backend for this machine. Returns (backend, note)."""
    if not sys.platform.startswith("linux"):
        from .pynput_backend import PynputBackend
        return PynputBackend(), ""

    reasons = []
    try:
        from .evdev_backend import EvdevBackend
        ok, why = EvdevBackend.available()
        if ok:
            try:
                return EvdevBackend(), ""
            except OSError as exc:
                reasons.append(str(exc))
        else:
            reasons.append(why)
    except ImportError:
        reasons.append("python-evdev is not installed")

    wayland = os.environ.get("XDG_SESSION_TYPE") == "wayland" or "WAYLAND_DISPLAY" in os.environ
    why = "; ".join(reasons)
    try:
        from .pynput_backend import PynputBackend
        backend = PynputBackend()
    except Exception as exc:
        return NullBackend(), f"No input backend could start ({why}; {exc}). {SETUP_HINT}"
    if wayland:
        return backend, (f"Wayland without uinput access ({why}), so clicks and hotkeys only "
                         f"reach X11 apps. {SETUP_HINT}")
    return backend, ""
