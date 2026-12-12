import time

from PySide6.QtCore import QEasingCurve, QObject, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter

PALETTES = {
    "Graphite": ("#ececef", "#ececef"),
    "Orange": ("#ff6b2c", "#ff6b2c"),
    "Red": ("#f04438", "#f04438"),
    "Green": ("#2fbf71", "#2fbf71"),
    "Amber": ("#f5a524", "#f5a524"),
    "Blue": ("#3d7bfd", "#3d7bfd"),
}
DEFAULT_ACCENT = "Graphite"

BG = QColor(13, 13, 15)
SURFACE = QColor(20, 20, 23)
SURFACE2 = QColor(30, 30, 34)
BORDER = QColor(255, 255, 255, 22)
TEXT = QColor(236, 236, 239)
MUTED = QColor(142, 142, 150)
DIM = QColor(78, 78, 86)
DANGER = QColor(240, 68, 56)
OK = QColor(47, 191, 113)
WARN = QColor(245, 165, 36)

FAMILIES = ["Inter", "Segoe UI Variable Display", "Segoe UI", "SF Pro Display",
            "Cantarell", "Noto Sans", "DejaVu Sans"]


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    t = clamp(t)
    return QColor.fromRgbF(lerp(c1.redF(), c2.redF(), t), lerp(c1.greenF(), c2.greenF(), t),
                           lerp(c1.blueF(), c2.blueF(), t), lerp(c1.alphaF(), c2.alphaF(), t))


def alpha(c, a):
    c = QColor(c)
    c.setAlphaF(clamp(a))
    return c


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_back(t, s=1.7):
    t = clamp(t) - 1
    return t * t * ((s + 1) * t + s) + 1


def font(size, weight=QFont.Weight.Normal, spacing=0.0):
    f = QFont()
    f.setFamilies(FAMILIES)
    f.setPixelSize(int(size))
    f.setWeight(weight)
    if spacing:
        f.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    return f


def make_painter(widget):
    p = QPainter(widget)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing
                     | QPainter.RenderHint.SmoothPixmapTransform)
    return p


class Theme(QObject):
    changed = Signal()
    settled = Signal()

    def __init__(self):
        super().__init__()
        self.name = DEFAULT_ACCENT
        self.a, self.b = (QColor(c) for c in PALETTES[self.name])
        self.reduced = False
        self._from = self._to = (QColor(self.a), QColor(self.b))
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setDuration(900)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._anim.valueChanged.connect(self._step)
        self._anim.finished.connect(self.settled.emit)

    def set_palette(self, name, animate=True):
        name = name if name in PALETTES else DEFAULT_ACCENT
        self.name = name
        target = tuple(QColor(c) for c in PALETTES[name])
        if not animate:
            self.a, self.b = target
            self.changed.emit()
            self.settled.emit()
            return
        self._from = (QColor(self.a), QColor(self.b))
        self._to = target
        self._anim.stop()
        self._anim.start()

    def _step(self, t):
        self.a = mix(self._from[0], self._to[0], t)
        self.b = mix(self._from[1], self._to[1], t)
        self.changed.emit()

    def ms(self, base):
        return int(base * 0.5) if self.reduced else int(base)

    def grad(self, x1, y1, x2, y2, opacity=1.0):
        g = QLinearGradient(x1, y1, x2, y2)
        g.setColorAt(0, alpha(self.a, opacity))
        g.setColorAt(1, alpha(self.b, opacity))
        return g

    @property
    def mid(self):
        return mix(self.a, self.b, 0.5)

    @property
    def on(self):
        """Text colour that reads well on top of the accent."""
        c = self.a
        lum = 0.2126 * c.redF() + 0.7152 * c.greenF() + 0.0722 * c.blueF()
        return QColor(14, 14, 16) if lum > 0.55 else QColor(255, 255, 255)


T = Theme()


class Ticker(QObject):
    tick = Signal(float)

    def __init__(self):
        super().__init__()
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._fire)
        self._last = time.perf_counter()
        self.fps = 60

    def run(self, fps=None):
        self.fps = fps or self.fps
        self._last = time.perf_counter()
        self._timer.start(max(1, int(1000 / self.fps)))

    def pause(self):
        self._timer.stop()

    def _fire(self):
        now = time.perf_counter()
        dt = min(0.1, now - self._last)
        self._last = now
        self.tick.emit(dt)


_ticker = None


def ticker():
    global _ticker
    if _ticker is None:
        _ticker = Ticker()
    return _ticker


class Anim(QObject):
    """A float that eases toward a target and repaints its widget as it goes."""

    def __init__(self, widget, value=0.0, duration=260, easing=QEasingCurve.Type.OutCubic,
                 overshoot=None):
        super().__init__(widget)
        self.widget = widget
        self.value = float(value)
        self.end = float(value)
        self.duration = duration
        self.curve = QEasingCurve(easing)
        if overshoot is not None:
            self.curve.setOvershoot(overshoot)
        self._a = QVariantAnimation(self)
        self._a.valueChanged.connect(self._step)

    def to(self, end, duration=None):
        end = float(end)
        running = self._a.state() == QVariantAnimation.State.Running
        if end == self.end and (running or self.value == end):
            return
        self.end = end
        self._a.stop()
        d = T.ms(self.duration if duration is None else duration)
        if d <= 0 or abs(self.value - end) < 1e-6:
            self.value = end
            self.widget.update()
            return
        self._a.setDuration(d)
        self._a.setEasingCurve(self.curve)
        self._a.setStartValue(self.value)
        self._a.setEndValue(end)
        self._a.start()

    def set(self, value):
        self._a.stop()
        self.value = self.end = float(value)
        self.widget.update()

    def _step(self, v):
        self.value = float(v)
        self.widget.update()
