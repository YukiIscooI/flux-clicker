import threading
import traceback
from dataclasses import dataclass

MOUSE_BUTTONS = ("left", "right", "middle", "x1", "x2")


@dataclass(frozen=True)
class InputEvent:
    kind: str
    name: str
    pressed: bool
    injected: bool = False

    @property
    def id(self):
        return f"{self.kind}:{self.name}"


def split_id(input_id):
    kind, _, name = input_id.partition(":")
    return kind, name


class Backend:
    name = "none"

    def __init__(self):
        self._listeners = []
        self.suppress = frozenset()
        self.grab_enabled = False
        self.out_lock = threading.Lock()

    def add_listener(self, fn):
        self._listeners.append(fn)

    def emit(self, ev):
        for fn in self._listeners:
            try:
                fn(ev)
            except Exception:
                traceback.print_exc()

    def set_suppress(self, ids):
        self.suppress = frozenset(ids)

    def start(self):
        pass

    def stop(self):
        pass

    def mouse_down(self, button):
        raise NotImplementedError

    def mouse_up(self, button):
        raise NotImplementedError

    def key_down(self, key):
        raise NotImplementedError

    def key_up(self, key):
        raise NotImplementedError

    def press(self, input_id):
        kind, name = split_id(input_id)
        if kind == "mouse":
            self.mouse_down(name)
        else:
            self.key_down(name)

    def release(self, input_id):
        kind, name = split_id(input_id)
        if kind == "mouse":
            self.mouse_up(name)
        else:
            self.key_up(name)


class NullBackend(Backend):
    name = "disabled"

    def mouse_down(self, button):
        pass

    def mouse_up(self, button):
        pass

    def key_down(self, key):
        pass

    def key_up(self, key):
        pass
