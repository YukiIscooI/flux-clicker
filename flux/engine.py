import random
import threading

from .timing import perf, precise_sleep, wait_until


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


class ClickEngine:
    def __init__(self, backend, settings, on_state=None):
        self.backend = backend
        self.settings = settings
        self.on_state = on_state
        self.count = 0
        self.active = False
        self.source = ""
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None

    def toggle(self, source="toggle"):
        if self.active and not self._stop.is_set():
            self.stop()
        else:
            self.start(source)

    def start(self, source="toggle"):
        with self._lock:
            if self.active and not self._stop.is_set():
                return
            previous = self._thread
            stop = threading.Event()
            self._stop = stop
            self.active = True
            self.source = source
            self._thread = threading.Thread(target=self._run, args=(stop, previous),
                                            name="flux-clicker", daemon=True)
            self._thread.start()
        self._notify(True, source)

    def stop(self):
        with self._lock:
            self._stop.set()

    def _notify(self, active, source):
        if self.on_state:
            self.on_state(active, source)

    def _run(self, stop, previous):
        if previous is not None:
            previous.join(1.0)
        s = self.settings
        done = 0
        next_at = perf()
        try:
            while not stop.is_set():
                cps = _clamp(float(s.get("cps", 10)), 0.1, 1000.0)
                interval = 1.0 / cps
                jitter = _clamp(float(s.get("jitter", 0)), 0, 90) / 100.0
                if jitter:
                    interval *= 1.0 + random.uniform(-jitter, jitter)
                hold = min(max(0.0, float(s.get("hold_ms", 10)) / 1000.0), interval * 0.45)
                button = s.get("button", "left")
                presses = 2 if s.get("click_type") == "double" else 1

                for i in range(presses):
                    self.backend.mouse_down(button)
                    precise_sleep(hold)
                    self.backend.mouse_up(button)
                    if i + 1 < presses:
                        precise_sleep(min(0.035, interval * 0.25))

                done += 1
                self.count += 1
                limit = int(s.get("limit", 0) or 0)
                if limit and done >= limit:
                    break

                next_at += interval
                now = perf()
                if next_at < now - 0.25:
                    next_at = now
                wait_until(next_at, stop)
        finally:
            with self._lock:
                current = self._stop is stop
                if current:
                    self.active = False
                    self.source = ""
            if current:
                self._notify(False, "")
