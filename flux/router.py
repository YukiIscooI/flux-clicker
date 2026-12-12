MODIFIERS = ("ctrl", "shift", "alt", "super")
PRIMARY = ("mouse:left", "mouse:right")


def parse_binding(binding):
    if not binding:
        return None
    for marker in ("key:", "mouse:"):
        i = binding.find(marker)
        if i != -1:
            mods = frozenset(m for m in binding[:i].split("+") if m)
            return mods, binding[i:]
    return None


class InputRouter:
    """Turns raw input events into clicker and macro actions."""

    def __init__(self, cfg, engine, player, recorder):
        self.cfg = cfg
        self.engine = engine
        self.player = player
        self.recorder = recorder
        self.mods = set()
        self.down = set()
        self.on_raw = None
        self._capture = None

    def begin_capture(self, callback, allow_primary=False):
        self._capture = (callback, allow_primary)

    def cancel_capture(self):
        self._capture = None

    def handle(self, ev):
        if ev.kind == "key" and ev.name in MODIFIERS:
            (self.mods.add if ev.pressed else self.mods.discard)(ev.name)
        repeat = ev.pressed and ev.id in self.down
        if ev.pressed:
            self.down.add(ev.id)
        else:
            self.down.discard(ev.id)
        if repeat:
            return
        if self.on_raw:
            self.on_raw(ev)

        if self._capture:
            if ev.pressed:
                self._captured(ev)
            return
        if self.recorder.recording:
            if not ev.injected:
                self.recorder.feed(ev)
            return
        if ev.injected:
            return
        if ev.pressed:
            self._press(ev)
        else:
            self._release(ev)

    def _captured(self, ev):
        callback, allow_primary = self._capture
        if ev.id in PRIMARY and not allow_primary:
            return
        if ev.kind == "key" and ev.name in MODIFIERS:
            return
        self._capture = None
        if ev.id == "key:esc":
            callback(None)
            return
        prefix = ""
        if ev.kind == "key":
            prefix = "".join(m + "+" for m in MODIFIERS if m in self.mods)
        callback(prefix + ev.id)

    def _targets(self):
        out = []
        bindings = self.cfg.data["bindings"]
        for action in ("toggle", "hold", "stop"):
            parsed = parse_binding(bindings.get(action, ""))
            if parsed:
                out.append((action, parsed[0], parsed[1], None))
        for macro in self.cfg.data["macros"]:
            parsed = parse_binding(macro.get("trigger", ""))
            if parsed:
                out.append(("macro", parsed[0], parsed[1], macro))
        return out

    def _press(self, ev):
        held = frozenset(self.mods)
        hits = [t for t in self._targets() if t[2] == ev.id and t[1] <= held]
        if not hits:
            return
        best = max(len(t[1]) for t in hits)
        for action, mods, _, macro in hits:
            if len(mods) == best:
                self._fire(action, macro, True)

    def _release(self, ev):
        for action, _, input_id, macro in self._targets():
            if input_id == ev.id:
                self._fire(action, macro, False)

    def _fire(self, action, macro, pressed):
        if action == "toggle":
            if pressed:
                self.engine.toggle("toggle")
        elif action == "hold":
            if pressed:
                self.engine.start("hold")
            elif self.engine.source == "hold":
                self.engine.stop()
        elif action == "stop":
            if pressed:
                self.engine.stop()
                self.player.stop_all()
        elif action == "macro":
            mode = macro.get("mode", "once")
            mid = macro["id"]
            if mode == "once":
                if pressed:
                    self.player.play(macro, loop=False)
            elif mode == "hold":
                if pressed:
                    self.player.play(macro, loop=True)
                else:
                    self.player.stop(mid)
            elif mode == "toggle" and pressed:
                if self.player.is_running(mid):
                    self.player.stop(mid)
                else:
                    self.player.play(macro, loop=True)
