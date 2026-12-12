"""Linux backend that talks to the kernel directly.

Works on Wayland and X11 alike: hotkeys are read from /dev/input and clicks
are written through a virtual uinput device.
"""
import os
import selectors
import threading
import time

import evdev
from evdev import InputDevice, UInput
from evdev import ecodes as E

from .base import Backend, InputEvent

PREFIX = "Flux Virtual"

MOUSE_CODES = {
    E.BTN_LEFT: "left", E.BTN_RIGHT: "right", E.BTN_MIDDLE: "middle",
    E.BTN_SIDE: "x1", E.BTN_EXTRA: "x2", E.BTN_BACK: "x1", E.BTN_FORWARD: "x2",
}
MOUSE_OUT = {"left": E.BTN_LEFT, "right": E.BTN_RIGHT, "middle": E.BTN_MIDDLE,
             "x1": E.BTN_SIDE, "x2": E.BTN_EXTRA}

SPECIAL = {
    "LEFTCTRL": "ctrl", "RIGHTCTRL": "ctrl", "LEFTSHIFT": "shift", "RIGHTSHIFT": "shift",
    "LEFTALT": "alt", "RIGHTALT": "alt", "LEFTMETA": "super", "RIGHTMETA": "super",
    "ESC": "esc", "ENTER": "enter", "BACKSPACE": "backspace", "CAPSLOCK": "caps_lock",
    "PAGEUP": "page_up", "PAGEDOWN": "page_down", "SYSRQ": "print_screen",
    "SCROLLLOCK": "scroll_lock", "NUMLOCK": "num_lock", "COMPOSE": "menu",
    "MINUS": "-", "EQUAL": "=", "LEFTBRACE": "[", "RIGHTBRACE": "]", "SEMICOLON": ";",
    "APOSTROPHE": "'", "GRAVE": "`", "BACKSLASH": "\\", "COMMA": ",", "DOT": ".",
    "SLASH": "/", "SPACE": "space", "TAB": "tab", "UP": "up", "DOWN": "down",
    "LEFT": "left", "RIGHT": "right", "HOME": "home", "END": "end",
    "INSERT": "insert", "DELETE": "delete", "PAUSE": "pause",
}


def _build_key_maps():
    code_to_name, name_to_code = {}, {}
    for code in range(1, 256):
        names = E.KEY.get(code)
        if not names:
            continue
        if isinstance(names, (list, tuple)):
            names = names[-1]
        raw = names[4:]
        if raw in SPECIAL:
            name = SPECIAL[raw]
        elif raw.startswith("KP") and raw[2:].isdigit():
            name = "num" + raw[2:]
        else:
            name = raw.lower()
        code_to_name[code] = name
        name_to_code.setdefault(name, code)
    return code_to_name, name_to_code


CODE_TO_NAME, NAME_TO_CODE = _build_key_maps()


class EvdevBackend(Backend):
    @staticmethod
    def available():
        if not os.path.exists("/dev/uinput"):
            return False, "the uinput kernel module is not loaded"
        if not os.access("/dev/uinput", os.W_OK):
            return False, "/dev/uinput is not writable"
        try:
            paths = evdev.list_devices()
        except OSError as exc:
            return False, str(exc)
        if not paths:
            return False, "no readable devices in /dev/input"
        return True, ""

    def __init__(self):
        super().__init__()
        self.name = "evdev + uinput"
        self._devices = {}
        self._is_mouse = {}
        self._proxies = {}
        self._sel = selectors.DefaultSelector()
        self._running = False
        self._dirty = True
        self._thread = None
        self._mouse_out = UInput(
            {E.EV_KEY: list(MOUSE_OUT.values()),
             E.EV_REL: [E.REL_X, E.REL_Y, E.REL_WHEEL, E.REL_HWHEEL]},
            name=f"{PREFIX} Mouse")
        self._kbd_out = UInput({E.EV_KEY: sorted(set(NAME_TO_CODE.values()))},
                               name=f"{PREFIX} Keyboard")

    def set_suppress(self, ids):
        super().set_suppress(ids)
        self._dirty = True

    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._loop, name="flux-evdev", daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(1.0)
        for path in list(self._devices):
            self._drop(path)
        for dev in (self._mouse_out, self._kbd_out):
            try:
                dev.close()
            except OSError:
                pass

    @property
    def _want_grab(self):
        return self.grab_enabled and any(i.startswith("mouse:") for i in self.suppress)

    def _rescan(self):
        present = set(evdev.list_devices())
        for path in list(self._devices):
            if path not in present:
                self._drop(path)
        for path in present - set(self._devices):
            try:
                dev = InputDevice(path)
            except OSError:
                continue
            if dev.name.startswith(PREFIX):
                dev.close()
                continue
            keys = dev.capabilities().get(E.EV_KEY, [])
            if not (E.BTN_LEFT in keys or E.KEY_A in keys or E.KEY_F6 in keys or E.BTN_SIDE in keys):
                dev.close()
                continue
            self._devices[path] = dev
            self._is_mouse[path] = E.BTN_LEFT in keys
            self._sel.register(dev, selectors.EVENT_READ, path)
        self._sync_grabs()

    def _sync_grabs(self):
        want = self._want_grab
        for path, dev in self._devices.items():
            should = want and self._is_mouse.get(path)
            if should and path not in self._proxies:
                proxy = None
                try:
                    proxy = UInput.from_device(dev, name=f"{PREFIX} Proxy")
                    dev.grab()
                    self._proxies[path] = proxy
                except (OSError, IOError):
                    if proxy:
                        proxy.close()
            elif not should and path in self._proxies:
                try:
                    dev.ungrab()
                except OSError:
                    pass
                self._proxies.pop(path).close()

    def _drop(self, path):
        dev = self._devices.pop(path, None)
        self._is_mouse.pop(path, None)
        proxy = self._proxies.pop(path, None)
        if dev is None:
            return
        try:
            self._sel.unregister(dev)
        except (KeyError, ValueError):
            pass
        if proxy:
            try:
                dev.ungrab()
            except OSError:
                pass
            proxy.close()
        try:
            dev.close()
        except OSError:
            pass

    def _loop(self):
        last_scan = 0.0
        while self._running:
            now = time.monotonic()
            if self._dirty or now - last_scan > 2.0:
                self._dirty = False
                last_scan = now
                try:
                    self._rescan()
                except OSError:
                    pass
            try:
                ready = self._sel.select(timeout=0.25)
            except (OSError, ValueError):
                ready = []
                time.sleep(0.1)
            for key, _ in ready:
                path = key.data
                dev = self._devices.get(path)
                if dev is None:
                    continue
                try:
                    events = list(dev.read())
                except BlockingIOError:
                    continue
                except OSError:
                    self._drop(path)
                    continue
                proxy = self._proxies.get(path)
                for ev in events:
                    self._handle(ev, proxy)

    def _handle(self, ev, proxy):
        iev = None
        if ev.type == E.EV_KEY and ev.value in (0, 1):
            if ev.code in MOUSE_CODES:
                iev = InputEvent("mouse", MOUSE_CODES[ev.code], ev.value == 1)
            else:
                iev = InputEvent("key", CODE_TO_NAME.get(ev.code, f"code{ev.code}"), ev.value == 1)
        if proxy is not None and not (iev and iev.id in self.suppress):
            try:
                proxy.write_event(ev)
            except OSError:
                pass
        if iev:
            self.emit(iev)

    def _write(self, dev, code, value):
        with self.out_lock:
            dev.write(E.EV_KEY, code, value)
            dev.syn()

    def mouse_down(self, button):
        self._write(self._mouse_out, MOUSE_OUT[button], 1)

    def mouse_up(self, button):
        self._write(self._mouse_out, MOUSE_OUT[button], 0)

    def key_down(self, key):
        code = NAME_TO_CODE.get(key)
        if code is not None:
            self._write(self._kbd_out, code, 1)

    def key_up(self, key):
        code = NAME_TO_CODE.get(key)
        if code is not None:
            self._write(self._kbd_out, code, 0)
