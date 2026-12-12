import sys

from pynput import keyboard, mouse

from .base import Backend, InputEvent

IS_WIN = sys.platform == "win32"

KEY_ALIASES = {
    "ctrl_l": "ctrl", "ctrl_r": "ctrl",
    "shift_l": "shift", "shift_r": "shift",
    "alt_l": "alt", "alt_r": "alt", "alt_gr": "alt",
    "cmd": "super", "cmd_l": "super", "cmd_r": "super",
}
X11_BUTTONS = {"button8": "x1", "button9": "x2"}

WM_MBUTTONDOWN, WM_MBUTTONUP = 0x0207, 0x0208
WM_XBUTTONDOWN, WM_XBUTTONUP = 0x020B, 0x020C
LLMHF_INJECTED = 0x01


def _button_name(btn):
    name = getattr(btn, "name", str(btn))
    return X11_BUTTONS.get(name, name)


def _button(name):
    if hasattr(mouse.Button, name):
        return getattr(mouse.Button, name)
    fallback = {"x1": "button8", "x2": "button9"}.get(name, name)
    return getattr(mouse.Button, fallback)


def _key_name(key):
    if isinstance(key, keyboard.Key):
        return KEY_ALIASES.get(key.name, key.name)
    char = getattr(key, "char", None)
    vk = getattr(key, "vk", None)
    if IS_WIN and vk is not None:
        if 0x41 <= vk <= 0x5A or 0x30 <= vk <= 0x39:
            return chr(vk).lower()
        if 0x60 <= vk <= 0x69:
            return f"num{vk - 0x60}"
    if char and len(char) == 1 and char.isprintable():
        return char.lower()
    if vk is not None:
        return f"vk{vk}"
    return "unknown"


def _key(name):
    if name == "super":
        name = "cmd"
    if name in keyboard.Key.__members__:
        return keyboard.Key[name]
    if name.startswith("vk") and name[2:].isdigit():
        return keyboard.KeyCode.from_vk(int(name[2:]))
    if IS_WIN and name.startswith("num") and name[3:].isdigit():
        return keyboard.KeyCode.from_vk(0x60 + int(name[3:]))
    return keyboard.KeyCode.from_char(name)


class PynputBackend(Backend):
    def __init__(self):
        super().__init__()
        self.name = "Win32 hooks" if IS_WIN else "X11 (pynput)"
        self.grab_enabled = IS_WIN
        self._mouse = mouse.Controller()
        self._keyboard = keyboard.Controller()
        self._ml = None
        self._kl = None
        self._skip_next = False

    def start(self):
        extra = {"win32_event_filter": self._win_filter} if IS_WIN else {}
        self._ml = mouse.Listener(on_click=self._on_click, **extra)
        self._kl = keyboard.Listener(on_press=self._on_press, on_release=self._on_release)
        self._ml.start()
        self._kl.start()

    def stop(self):
        for listener in (self._ml, self._kl):
            if listener:
                listener.stop()

    def _on_click(self, x, y, button, pressed, injected=False):
        if self._skip_next:
            self._skip_next = False
            return
        self.emit(InputEvent("mouse", _button_name(button), pressed, bool(injected)))

    def _on_press(self, key, injected=False):
        self.emit(InputEvent("key", _key_name(key), True, bool(injected)))

    def _on_release(self, key, injected=False):
        self.emit(InputEvent("key", _key_name(key), False, bool(injected)))

    def _win_filter(self, msg, data):
        # Runs inside the low level hook, so the trigger button can be
        # swallowed before the browser turns it into back/forward.
        self._skip_next = False
        name = None
        pressed = False
        if msg in (WM_XBUTTONDOWN, WM_XBUTTONUP):
            name = {1: "x1", 2: "x2"}.get((data.mouseData >> 16) & 0xFFFF)
            pressed = msg == WM_XBUTTONDOWN
        elif msg in (WM_MBUTTONDOWN, WM_MBUTTONUP):
            name = "middle"
            pressed = msg == WM_MBUTTONDOWN
        if (name and self.grab_enabled and f"mouse:{name}" in self.suppress
                and not data.flags & LLMHF_INJECTED):
            self.emit(InputEvent("mouse", name, pressed))
            self._skip_next = True
            self._ml.suppress_event()
        return True

    def mouse_down(self, button):
        with self.out_lock:
            self._mouse.press(_button(button))

    def mouse_up(self, button):
        with self.out_lock:
            self._mouse.release(_button(button))

    def key_down(self, key):
        with self.out_lock:
            self._keyboard.press(_key(key))

    def key_up(self, key):
        with self.out_lock:
            self._keyboard.release(_key(key))
