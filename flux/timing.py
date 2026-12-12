import sys
import time

perf = time.perf_counter


def enable_fine_timer():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.winmm.timeBeginPeriod(1)
        except Exception:
            pass


def wait_until(target, stop=None):
    """Sleep until perf_counter() reaches target, waking early if stop is set."""
    while True:
        remaining = target - perf()
        if remaining <= 0 or (stop is not None and stop.is_set()):
            return
        if remaining > 0.003:
            if stop is not None:
                stop.wait(remaining - 0.002)
            else:
                time.sleep(remaining - 0.002)
        else:
            time.sleep(0)


def precise_sleep(seconds, stop=None):
    if seconds > 0:
        wait_until(perf() + seconds, stop)
