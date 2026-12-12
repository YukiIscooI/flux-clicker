from .router import parse_binding

MOUSE_NAMES = {"left": "Left Click", "right": "Right Click", "middle": "Middle Click",
               "x1": "Mouse Back", "x2": "Mouse Forward"}
MOUSE_SHORT = {"left": "Left", "right": "Right", "middle": "Middle", "x1": "M4", "x2": "M5"}
KEY_NAMES = {
    "ctrl": "Ctrl", "shift": "Shift", "alt": "Alt", "super": "Super", "esc": "Esc",
    "space": "Space", "enter": "Enter", "tab": "Tab", "backspace": "Backspace",
    "caps_lock": "Caps", "page_up": "PgUp", "page_down": "PgDn", "print_screen": "PrtSc",
    "delete": "Del", "insert": "Ins", "home": "Home", "end": "End",
    "up": "Up", "down": "Down", "left": "Left", "right": "Right",
    "scroll_lock": "ScrLk", "num_lock": "NumLk", "pause": "Pause", "menu": "Menu",
}


def input_label(input_id, short=False):
    kind, _, name = input_id.partition(":")
    if kind == "mouse":
        return (MOUSE_SHORT if short else MOUSE_NAMES).get(name, name.title())
    if name in KEY_NAMES:
        return KEY_NAMES[name]
    if name.startswith("num") and name[3:].isdigit():
        return "Num " + name[3:]
    return name.upper() if len(name) <= 3 else name.replace("_", " ").title()


def binding_parts(binding):
    """[(label, kind)] for drawing a binding as keycaps."""
    parsed = parse_binding(binding)
    if not parsed:
        return []
    mods, input_id = parsed
    order = ("ctrl", "shift", "alt", "super")
    parts = [(KEY_NAMES[m], "key") for m in order if m in mods]
    parts.append((input_label(input_id), input_id.partition(":")[0]))
    return parts


def binding_text(binding):
    parts = binding_parts(binding)
    return " + ".join(p[0] for p in parts) if parts else "Not set"
