import threading
import uuid

from .timing import perf, precise_sleep

TAP_HOLD = 0.012


def new_macro(name="New macro"):
    return {"id": uuid.uuid4().hex[:10], "name": name, "trigger": "", "mode": "once",
            "repeat": 1, "steps": []}


class MacroPlayer:
    def __init__(self, backend, on_state=None):
        self.backend = backend
        self.on_state = on_state
        self.position = {}
        self._runs = {}
        self._lock = threading.Lock()

    def is_running(self, mid):
        return mid in self._runs

    def play(self, macro, loop=False):
        mid = macro["id"]
        with self._lock:
            if mid in self._runs:
                return
            stop = threading.Event()
            self._runs[mid] = stop
        steps = [dict(st) for st in macro.get("steps", [])]
        repeat = max(1, int(macro.get("repeat", 1) or 1))
        threading.Thread(target=self._run, args=(mid, steps, repeat, loop, stop),
                         name=f"flux-macro-{mid}", daemon=True).start()
        if self.on_state:
            self.on_state(mid, True)

    def stop(self, mid):
        with self._lock:
            ev = self._runs.get(mid)
        if ev:
            ev.set()

    def stop_all(self):
        with self._lock:
            events = list(self._runs.values())
        for ev in events:
            ev.set()

    def _run(self, mid, steps, repeat, loop, stop):
        held = set()
        try:
            rounds = 0
            while steps and not stop.is_set():
                for idx, step in enumerate(steps):
                    if stop.is_set():
                        break
                    self.position[mid] = idx
                    self._exec(step, held, stop)
                rounds += 1
                if not loop and rounds >= repeat:
                    break
                if not any(st.get("type") == "wait" for st in steps):
                    stop.wait(0.01)
        finally:
            for input_id in list(held):
                try:
                    self.backend.release(input_id)
                except Exception:
                    pass
            with self._lock:
                if self._runs.get(mid) is stop:
                    del self._runs[mid]
            self.position.pop(mid, None)
            if self.on_state:
                self.on_state(mid, False)

    def _exec(self, step, held, stop):
        kind = step.get("type")
        input_id = step.get("input", "mouse:left")
        if kind == "wait":
            precise_sleep(max(0, float(step.get("ms", 50))) / 1000.0, stop)
        elif kind == "tap":
            self.backend.press(input_id)
            precise_sleep(TAP_HOLD)
            self.backend.release(input_id)
        elif kind == "down":
            self.backend.press(input_id)
            held.add(input_id)
        elif kind == "up":
            self.backend.release(input_id)
            held.discard(input_id)


class MacroRecorder:
    def __init__(self):
        self.recording = False
        self.steps = []
        self._last = 0.0

    def start(self):
        self.steps = []
        self._last = perf()
        self.recording = True

    def feed(self, ev):
        now = perf()
        gap = int(round((now - self._last) * 1000))
        self._last = now
        if self.steps and gap >= 5:
            self.steps.append({"type": "wait", "ms": gap})
        self.steps.append({"type": "down" if ev.pressed else "up", "input": ev.id})

    def stop(self):
        self.recording = False
        return clean_recording(self.steps)


def clean_recording(steps):
    out, held = [], set()
    for st in steps:
        if st["type"] == "down":
            held.add(st["input"])
        elif st["type"] == "up":
            if st["input"] not in held:
                continue
            held.discard(st["input"])
        out.append(st)

    def trim_waits():
        while out and out[-1]["type"] == "wait":
            out.pop()

    # The click on the stop button gets recorded too, drop it.
    trim_waits()
    if out and out[-1] == {"type": "up", "input": "mouse:left"}:
        out.pop()
        trim_waits()
    if out and out[-1] == {"type": "down", "input": "mouse:left"}:
        out.pop()
        trim_waits()
    while out and out[0]["type"] == "wait":
        out.pop(0)

    merged, i = [], 0
    while i < len(out):
        st = out[i]
        if st["type"] == "down" and i + 2 < len(out):
            gap, nxt = out[i + 1], out[i + 2]
            if (gap["type"] == "wait" and gap["ms"] <= 80 and nxt["type"] == "up"
                    and nxt["input"] == st["input"]):
                merged.append({"type": "tap", "input": st["input"]})
                i += 3
                continue
        if st["type"] == "down" and i + 1 < len(out):
            nxt = out[i + 1]
            if nxt["type"] == "up" and nxt["input"] == st["input"]:
                merged.append({"type": "tap", "input": st["input"]})
                i += 2
                continue
        merged.append(st)
        i += 1
    return merged
