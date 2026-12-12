import sys
import time
from collections import deque

from PySide6.QtCore import QObject, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication

from . import backends
from .config import Config
from .engine import ClickEngine
from .macros import MacroPlayer, MacroRecorder
from .names import binding_text
from .router import InputRouter, parse_binding
from .timing import enable_fine_timer
from .ui.core import OK, T, WARN, font, ticker
from .ui.icons import draw_icon
from .ui.pages import ClickerPage, HotkeysPage, MacrosPage, SettingsPage
from .ui.window import Hud, MainWindow

COUNTDOWN = 3.0


class Bridge(QObject):
    engine_state = Signal(bool, str)
    input_event = Signal(str, str, bool)
    capture_done = Signal(str)
    macro_state = Signal(str, bool)


class Controller(QObject):
    def __init__(self):
        super().__init__()
        self.cfg = Config()
        self.bridge = Bridge()
        self.backend, self.backend_note = backends.create()
        self.backend_kind = "x11" if self.backend.name.startswith("X11") else "native"
        self.engine = ClickEngine(self.backend, self.cfg.data["clicker"],
                                  on_state=lambda a, s: self.bridge.engine_state.emit(a, s))
        self.player = MacroPlayer(self.backend,
                                  on_state=lambda m, r: self.bridge.macro_state.emit(m, r))
        self.recorder = MacroRecorder()
        self.router = InputRouter(self.cfg, self.engine, self.player, self.recorder)
        self.router.on_raw = lambda ev: self.bridge.input_event.emit(ev.kind, ev.name, ev.pressed)
        self.backend.add_listener(self.router.handle)

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(500)
        self._save_timer.timeout.connect(self._save)

        self._capture_btn = None
        self._capture_cb = None
        self._capture_timeout = QTimer(self)
        self._capture_timeout.setSingleShot(True)
        self._capture_timeout.timeout.connect(self._capture_expired)
        self.bridge.capture_done.connect(self._capture_finished)

        self.countdown_target = None
        self._countdown_end = 0.0
        self._countdown_cb = None
        self._countdown_view = None
        self._countdown_timer = QTimer(self)
        self._countdown_timer.setInterval(30)
        self._countdown_timer.timeout.connect(self._countdown_step)

        self.window = None
        self.hud = None
        self.pages = []
        self._hist = deque()
        self._last_count = 0
        self._last_burst = 0.0
        self._live_timer = QTimer(self)
        self._live_timer.setInterval(50)
        self._live_timer.timeout.connect(self._live)

    # setup
    def build_ui(self):
        T.reduced = self.cfg.data["reduced_motion"]
        T.set_palette(self.cfg.data["accent"], animate=False)
        self.window = MainWindow()
        self.window.setWindowIcon(app_icon())
        self.clicker = ClickerPage(self)
        self.hotkeys = HotkeysPage(self)
        self.macros = MacrosPage(self)
        self.settings = SettingsPage(self)
        self.pages = [self.clicker, self.hotkeys, self.macros, self.settings]
        for page in self.pages:
            self.window.add_page(page)
        self.hud = Hud()
        self.window.sidebar.backend = self.backend.name
        self._idle_status()
        self.bridge.engine_state.connect(self._engine_state)
        self.bridge.macro_state.connect(self._macro_state)
        self.apply_on_top()
        self.apply_motion()
        self.bindings_changed(save=False)
        self.backend.start()
        self._live_timer.start()
        if self.backend_note:
            QTimer.singleShot(1800, lambda: self.toast("Limited input access", self.backend_note, "warn"))
        return self.window

    def shutdown(self):
        self.engine.stop()
        self.player.stop_all()
        self._save()
        try:
            self.backend.stop()
        except Exception:
            pass

    # persistence
    def save_later(self):
        self._save_timer.start()

    def _save(self):
        try:
            self.cfg.save()
        except OSError:
            pass

    def reset(self):
        self.engine.stop()
        self.player.stop_all()
        self.cfg.reset()
        self.engine.settings = self.cfg.data["clicker"]
        T.set_palette(self.cfg.data["accent"])
        for page in self.pages:
            page.reload()
        self.apply_motion()
        self.apply_on_top()
        self.bindings_changed()
        self.toast("Settings reset", "Back to the defaults", "warn")

    # feedback
    def toast(self, title, body="", kind=""):
        if self.window:
            self.window.toasts.show_toast(title, body, kind)

    def apply_motion(self):
        T.reduced = self.cfg.data["reduced_motion"]
        ticker().run(30 if T.reduced else 60)

    def apply_on_top(self):
        w = self.window
        on = self.cfg.data["always_on_top"]
        if w and bool(w.windowFlags() & Qt.WindowType.WindowStaysOnTopHint) != on:
            visible = w.isVisible()
            w.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, on)
            if visible:
                w.show()

    def bindings_changed(self, save=True):
        ids = set()
        triggers = list(self.cfg.data["bindings"].values())
        triggers += [m.get("trigger", "") for m in self.cfg.data["macros"]]
        for b in triggers:
            parsed = parse_binding(b)
            if parsed and parsed[1] in ("mouse:x1", "mouse:x2", "mouse:middle"):
                ids.add(parsed[1])
        self.backend.grab_enabled = self.cfg.data["block_triggers"] and self.backend_kind != "x11"
        self.backend.set_suppress(ids)
        if self.pages:
            self.clicker.refresh_hint()
        if save:
            self.save_later()

    # key capture
    def capture(self, button, callback, allow_primary=False):
        if self.recorder.recording:
            self.toast("Busy recording", "Stop the recording first", "warn")
            return
        if self._capture_btn is not None:
            self._capture_btn.setCapturing(False)
        self._capture_btn = button
        self._capture_cb = callback
        button.setCapturing(True)
        self.router.begin_capture(lambda r: self.bridge.capture_done.emit("\0" if r is None else r),
                                  allow_primary)
        self._capture_timeout.start(8000)

    def _capture_finished(self, result):
        btn, cb = self._capture_btn, self._capture_cb
        self._capture_btn = self._capture_cb = None
        self._capture_timeout.stop()
        if btn is not None:
            btn.setCapturing(False)
        if cb and result != "\0":
            cb(result)

    def _capture_expired(self):
        self.router.cancel_capture()
        self._capture_finished("\0")

    # countdown before starting from inside the app
    def power_pressed(self):
        if self.engine.active:
            self.engine.stop()
        elif self.countdown_target == "clicker":
            self.cancel_countdown()
        else:
            self.start_countdown("clicker", lambda: self.engine.start("button"),
                                 self.clicker.set_countdown)

    def start_countdown(self, target, callback, view):
        self.cancel_countdown()
        self.countdown_target = target
        self._countdown_cb = callback
        self._countdown_view = view
        self._countdown_end = time.perf_counter() + COUNTDOWN
        self._countdown_timer.start()
        self._countdown_step()

    def cancel_countdown(self):
        if self.countdown_target is None:
            return
        view = self._countdown_view
        self.countdown_target = None
        self._countdown_timer.stop()
        if view:
            view(0)
        if view == self.clicker.set_countdown:
            self.clicker.set_active(False, "")

    def _countdown_step(self):
        left = self._countdown_end - time.perf_counter()
        view = self._countdown_view
        if left <= 0:
            cb = self._countdown_cb
            self.countdown_target = None
            self._countdown_timer.stop()
            if view:
                view(0)
            if cb:
                cb()
        elif view:
            view(left)

    # live state
    def _engine_state(self, active, source):
        self.clicker.set_active(active, source)
        self.window.shell.energy.to(1 if active else 0)
        if active:
            self.window.sidebar.setStatus("Clicking", T.b, True)
            if self.cfg.data["hud"]:
                self.hud.present(True, self._hud_text(0))
        else:
            self._idle_status()
            self.hud.present(False)
            self.save_later()

    def _macro_state(self, mid, running):
        name = next((m.get("name", "") for m in self.cfg.data["macros"] if m["id"] == mid), "")
        if running:
            self.window.sidebar.setStatus("Macro running", T.a, True)
        elif not self.engine.active:
            self._idle_status()

    def _idle_status(self):
        if self.backend_note:
            self.window.sidebar.setStatus("Limited", WARN)
        else:
            self.window.sidebar.setStatus("Ready", OK)

    def _hud_text(self, cps):
        return f"CLICKING  ·  {cps:.0f} CPS  ·  {binding_text(self.cfg.data['bindings'].get('toggle', ''))} to stop"

    def _live(self):
        now = time.perf_counter()
        count = self.engine.count
        self._hist.append((now, count))
        while len(self._hist) > 2 and now - self._hist[0][0] > 1.0:
            self._hist.popleft()
        span = now - self._hist[0][0]
        cps = (count - self._hist[0][1]) / span if span > 0.15 else 0.0
        new = count - self._last_count
        self._last_count = count
        if new:
            self.cfg.data["stats"]["total"] += new
            if now - self._last_burst > 0.12:
                self._last_burst = now
                btn = self.clicker.power
                if btn.isVisible():
                    c = btn.mapTo(self.window.shell, QPointF(btn.width() / 2, btn.height() / 2))
                    self.window.shell.burst(c, 0.6 + min(0.6, cps / 200))
        self.clicker.live(cps, new, count, self.cfg.data["stats"]["total"])
        if self.engine.active and self.hud.isVisible():
            self.hud.text = self._hud_text(cps)


def app_icon():
    pm = QPixmap(256, 256)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(T.grad(0, 0, 256, 256))
    p.drawRoundedRect(QRectF(16, 16, 224, 224), 60, 60)
    draw_icon(p, "bolt", QRectF(68, 48, 120, 160), QColor(255, 255, 255), 1)
    p.end()
    return QIcon(pm)


def main():
    enable_fine_timer()
    app = QApplication(sys.argv)
    app.setApplicationName("Flux")
    app.setApplicationDisplayName("Flux")
    app.setDesktopFileName("flux-clicker")
    app.setFont(font(13))
    ctl = Controller()
    win = ctl.build_ui()
    app.aboutToQuit.connect(ctl.shutdown)
    win.show()
    return app.exec()
