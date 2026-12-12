import math

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QGuiApplication, QPainterPath, QPen
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from .background import RADIUS, Aurora
from .core import (DIM as DIM_TEXT, BG, BORDER, SURFACE, SURFACE2, DANGER, MUTED, OK, TEXT, WARN, Anim, T, alpha, clamp, ease_back, ease_out,
                   font, lerp, make_painter, mix, ticker)
from .icons import draw_icon
from .widgets import Hoverable, glow, gradient_text, rounded

W = QFont.Weight
NOPEN = Qt.PenStyle.NoPen


class WindowButton(Hoverable):
    clicked = Signal()

    def __init__(self, icon, danger=False, parent=None):
        super().__init__(parent)
        self.icon = icon
        self.danger = danger
        self.setFixedSize(34, 30)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        if self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def paintEvent(self, e):
        p = make_painter(self)
        h = self.hover.value
        r = QRectF(self.rect()).adjusted(3, 2, -3, -2)
        col = DANGER if self.danger else QColor(255, 255, 255)
        p.setPen(NOPEN)
        p.setBrush(alpha(col, (0.85 if self.danger else 0.08) * h))
        p.drawRoundedRect(r, 7, 7)
        draw_icon(p, self.icon, QRectF(r.center().x() - 6, r.center().y() - 6, 12, 12),
                  mix(MUTED, QColor(255, 255, 255), h), 1.7)


class TitleBar(QWidget):
    minimize = Signal()
    close = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(52)
        self.title = ""
        self.old = ""
        self.swap = Anim(self, 1, 520)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 8, 12, 0)
        lay.addStretch()
        mn = WindowButton("min")
        cl = WindowButton("close", danger=True)
        mn.clicked.connect(self.minimize.emit)
        cl.clicked.connect(self.close.emit)
        lay.addWidget(mn)
        lay.addWidget(cl)

    def setTitle(self, text):
        if text == self.title:
            return
        self.old, self.title = self.title, text
        self.swap.set(0)
        self.swap.to(1)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            handle = self.window().windowHandle()
            if handle:
                handle.startSystemMove()

    def paintEvent(self, e):
        p = make_painter(self)
        t = ease_out(self.swap.value)
        fnt = font(19, W.DemiBold)
        base = 35
        if self.old and t < 1:
            p.setOpacity(1 - t)
            p.setFont(fnt)
            p.setPen(TEXT)
            p.drawText(QPointF(30, base - 12 * t), self.old)
        p.setOpacity(t)
        p.setFont(fnt)
        p.setPen(TEXT)
        p.drawText(QPointF(30, base + 12 * (1 - t)), self.title)


class NavButton(Hoverable):
    clicked = Signal(int)

    def __init__(self, index, text, icon, parent=None):
        super().__init__(parent)
        self.index = index
        self.text = text
        self.icon = icon
        self.active = Anim(self, 0, 380)
        self.setFixedHeight(40)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        if self.rect().contains(e.position().toPoint()):
            self.clicked.emit(self.index)

    def paintEvent(self, e):
        p = make_painter(self)
        h, a = self.hover.value, self.active.value
        r = QRectF(self.rect()).adjusted(12, 3, -12, -3)
        if h > 0.01 and a < 0.99:
            p.setPen(NOPEN)
            p.setBrush(QColor(255, 255, 255, int(8 * h * (1 - a))))
            p.drawRoundedRect(r, 8, 8)
        col = mix(MUTED, QColor(255, 255, 255), max(a, h * 0.7))
        ix = r.left() + 14 + 3 * h
        draw_icon(p, self.icon, QRectF(ix, r.center().y() - 8, 16, 16), col, 1.6)
        p.setFont(font(13, W.Medium))
        p.setPen(col)
        p.drawText(QRectF(ix + 28, r.top(), r.width(), r.height()), Qt.AlignmentFlag.AlignVCenter,
                   self.text)


class Sidebar(QWidget):
    changed = Signal(int)

    def __init__(self, items, parent=None):
        super().__init__(parent)
        self.setFixedWidth(212)
        self.buttons = []
        self.index = 0
        self.ind = Anim(self, 0, 380, QEasingCurve.Type.OutCubic)
        self.stretch = Anim(self, 0, 300)
        self.t = 0.0
        self.status = ("Ready", OK, False)
        self.backend = ""
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 78, 0, 18)
        lay.setSpacing(2)
        for i, (text, icon) in enumerate(items):
            b = NavButton(i, text, icon)
            b.clicked.connect(self.select)
            lay.addWidget(b)
            self.buttons.append(b)
        lay.addStretch()
        self.buttons[0].active.set(1)
        ticker().tick.connect(self._tick)

    def _tick(self, dt):
        self.t += dt
        if self.isVisible() and self.status[2]:
            self.update()

    def setStatus(self, text, color, busy=False):
        self.status = (text, color, busy)
        self.update()

    def select(self, i, emit=True):
        if i == self.index:
            return
        self.buttons[self.index].active.to(0)
        self.buttons[i].active.to(1)
        self.index = i
        self.ind.to(i)
        self.stretch.set(1)
        self.stretch.to(0, 520)
        if emit:
            self.changed.emit(i)

    def paintEvent(self, e):
        p = make_painter(self)
        r = QRectF(self.rect())
        p.setPen(NOPEN)
        p.setBrush(QColor(255, 255, 255, 5))
        path = QPainterPath()
        path.addRoundedRect(r.adjusted(0.5, 0.5, RADIUS, -0.5), RADIUS, RADIUS)
        p.setClipRect(r)
        p.drawPath(path)
        p.setClipping(False)
        p.setPen(QPen(BORDER, 1))
        p.drawLine(QPointF(r.right() - 0.5, 0), QPointF(r.right() - 0.5, r.bottom()))

        # logo mark
        mark = QRectF(22, 26, 26, 26)
        p.setPen(NOPEN)
        p.setBrush(T.a)
        p.drawRoundedRect(mark, 7, 7)
        draw_icon(p, "bolt", mark.adjusted(6, 5, -6, -5), T.on, 1.0)
        p.setFont(font(16, W.DemiBold))
        p.setPen(TEXT)
        p.drawText(QPointF(58, 45), "Flux")
        p.setFont(font(11))
        p.setPen(DIM_TEXT)
        p.drawText(QPointF(98, 45), "clicker")

        # sliding selection
        if self.buttons:
            b0 = self.buttons[0].geometry()
            step = self.buttons[1].geometry().top() - b0.top() if len(self.buttons) > 1 else 42
            y = b0.top() + self.ind.value * step
            pill = QRectF(12, y + 3, r.width() - 24, b0.height() - 6)
            p.setPen(NOPEN)
            p.setBrush(QColor(255, 255, 255, 16))
            p.drawRoundedRect(pill, 8, 8)

        # status
        text, color, busy = self.status
        box = QRectF(12, r.bottom() - 66, r.width() - 24, 52)
        p.setPen(QPen(BORDER, 1))
        p.setBrush(QColor(255, 255, 255, 6))
        p.drawRoundedRect(box, 9, 9)
        dot = QPointF(box.left() + 16, box.top() + 19)
        if busy:
            beat = 0.5 + 0.5 * math.sin(self.t * 8)
            p.setPen(NOPEN)
            p.setBrush(alpha(color, 0.25 * beat))
            p.drawEllipse(dot, 7, 7)
        p.setPen(NOPEN)
        p.setBrush(color)
        p.drawEllipse(dot, 3.5, 3.5)
        p.setFont(font(12, W.DemiBold))
        p.setPen(TEXT)
        p.drawText(QPointF(box.left() + 30, box.top() + 23), text)
        p.setFont(font(11))
        p.setPen(MUTED)
        p.drawText(QPointF(box.left() + 30, box.top() + 40), self.backend)


class TransitionLayer(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.prog = Anim(self, 1, 340, QEasingCurve.Type.OutCubic)
        self.prog._a.finished.connect(self._done)
        self.old = self.new = None
        self.dir = 1
        self.on_done = None
        self.hide()

    def run(self, old, new, direction, on_done):
        self.old, self.new, self.dir, self.on_done = old, new, direction, on_done
        self.setGeometry(self.parentWidget().rect())
        self.raise_()
        self.show()
        self.prog.set(0)
        self.prog.to(1)
        if T.reduced:
            pass

    def finish(self):
        if self.isVisible():
            self.prog.set(1)
            self._done()

    def _done(self):
        if self.prog.value < 0.999:
            return
        self.hide()
        cb, self.on_done = self.on_done, None
        self.old = self.new = None
        if cb:
            cb()

    def paintEvent(self, e):
        if self.old is None:
            return
        p = make_painter(self)
        t = self.prog.value
        d = self.dir
        dpr = self.old.devicePixelRatio() or 1
        size = self.old.size() / dpr
        p.setOpacity(clamp(1 - t * 1.8))
        p.drawPixmap(QPointF(-d * 18 * t, 0), self.old)
        p.setOpacity(clamp(t * 1.2))
        p.drawPixmap(QPointF(d * 24 * (1 - t), 0), self.new)


class PageStack(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.pages = []
        self.index = 0
        self.layer = TransitionLayer(self)

    def add(self, page):
        page.setParent(self)
        page.setVisible(not self.pages)
        self.pages.append(page)
        self.layer.raise_()

    def resizeEvent(self, e):
        for pg in self.pages:
            pg.setGeometry(self.rect())
        self.layer.setGeometry(self.rect())

    def switch(self, i):
        if i == self.index:
            return
        self.layer.finish()
        old, new = self.pages[self.index], self.pages[i]
        new.setGeometry(self.rect())
        if new.layout():
            new.layout().activate()
        old_pm = old.grab()
        new_pm = new.grab()
        direction = 1 if i > self.index else -1
        old.hide()
        self.index = i
        self.layer.run(old_pm, new_pm, direction, lambda: new.show())


class ToastHost(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.toasts = []
        ticker().tick.connect(self._tick)

    def show_toast(self, title, body="", kind="info"):
        color = {"ok": OK, "warn": WARN, "error": DANGER}.get(kind)
        life = 2.9 + min(4.0, len(body) / 40)
        self.toasts.append({"title": title, "body": body, "color": color, "age": 0.0, "y": None,
                            "life": life})
        self.toasts = self.toasts[-4:]
        self.raise_()

    def _tick(self, dt):
        if not self.toasts:
            return
        for t in self.toasts:
            t["age"] += dt
        self.toasts = [t for t in self.toasts if t["age"] < t.get("life", 2.9) + 0.5]
        self.update()

    def paintEvent(self, e):
        if not self.toasts:
            return
        p = make_painter(self)
        w = 320
        body_font = font(11)
        fm = QFontMetricsF(body_font)
        y = self.height() - 22
        for i, t in enumerate(reversed(self.toasts)):
            body_h = 0
            if t["body"]:
                body_h = fm.boundingRect(QRectF(0, 0, w - 42, 200), Qt.TextFlag.TextWordWrap,
                                         t["body"]).height()
            h = 46 + body_h
            y -= h + 10
            target = y
            if t["y"] is None:
                t["y"] = target
            t["y"] += (target - t["y"]) * 0.2
            enter = ease_out(min(1.0, t["age"] / 0.35))
            leave = ease_out(clamp((t["age"] - t["life"]) / 0.5))
            x = self.width() - w - 22 + (1 - enter) * 40 + leave * 40
            r = QRectF(x, t["y"], w, h)
            p.setOpacity(clamp(enter) * clamp(1 - leave))
            col = t["color"] or T.a
            p.setPen(NOPEN)
            p.setBrush(QColor(0, 0, 0, 90))
            p.drawRoundedRect(r.translated(0, 4), 10, 10)
            p.setPen(QPen(QColor(255, 255, 255, 30), 1))
            p.setBrush(SURFACE2)
            p.drawRoundedRect(r, 10, 10)
            p.setPen(NOPEN)
            p.setBrush(col)
            p.drawEllipse(QPointF(r.left() + 15, r.top() + 21), 3.5, 3.5)
            p.setFont(font(13, W.DemiBold))
            p.setPen(TEXT)
            p.drawText(QPointF(r.left() + 26, r.top() + 26), t["title"])
            if t["body"]:
                p.setFont(body_font)
                p.setPen(MUTED)
                p.drawText(QRectF(r.left() + 26, r.top() + 34, w - 42, body_h + 4),
                           Qt.TextFlag.TextWordWrap, t["body"])
            life = clamp(1 - t["age"] / t["life"])
            p.setBrush(QColor(255, 255, 255, 40))
            p.drawRoundedRect(QRectF(r.left() + 12, r.bottom() - 3, (w - 24) * life, 1.5), 1, 1)


class IntroOverlay(QWidget):
    """Fades the window content in on launch."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.t = 0.0
        self.total = 0.5
        ticker().tick.connect(self._tick)

    def _tick(self, dt):
        self.t += dt
        if self.t >= self.total:
            ticker().tick.disconnect(self._tick)
            self.deleteLater()
            return
        self.update()

    def paintEvent(self, e):
        p = make_painter(self)
        k = 1 - ease_out(self.t / self.total)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), RADIUS, RADIUS)
        p.fillPath(path, alpha(BG, k))


class Hud(QWidget):
    """Small always on top pill that shows up while clicking."""

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(280, 64)
        self.vis = Anim(self, 0, 260, QEasingCurve.Type.OutCubic)
        self.vis._a.finished.connect(self._maybe_hide)
        self.text = ""
        self.t = 0.0
        ticker().tick.connect(self._tick)

    def _tick(self, dt):
        self.t += dt
        if self.isVisible():
            self.update()

    def present(self, on, text=""):
        if text:
            self.text = text
        if on:
            scr = QGuiApplication.primaryScreen().availableGeometry()
            self.move(scr.center().x() - self.width() // 2, scr.top() + 18)
            self.show()
        self.vis.to(1 if on else 0)

    def _maybe_hide(self):
        if self.vis.end == 0:
            self.hide()

    def paintEvent(self, e):
        p = make_painter(self)
        v = self.vis.value
        p.setOpacity(clamp(v))
        r = QRectF(14, 12, self.width() - 28, self.height() - 24)
        p.translate(r.center())
        p.scale(0.96 + 0.04 * v, 0.96 + 0.04 * v)
        p.translate(-r.center())
        p.setPen(QPen(QColor(255, 255, 255, 36), 1))
        p.setBrush(QColor(20, 20, 23, 240))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        beat = 0.5 + 0.5 * math.sin(self.t * 10)
        dot = QPointF(r.left() + 20, r.center().y())
        p.setPen(NOPEN)
        p.setBrush(alpha(T.a, 0.3 * beat))
        p.drawEllipse(dot, 7, 7)
        p.setBrush(T.a)
        p.drawEllipse(dot, 4, 4)
        p.setFont(font(12, W.Medium))
        p.setPen(TEXT)
        p.drawText(r.adjusted(36, 0, -10, 0), Qt.AlignmentFlag.AlignVCenter, self.text)


class MainWindow(QWidget):
    SHADOW = 14

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Flux")
        m = self.SHADOW
        self.resize(1120 + 2 * m, 720 + 2 * m)
        self.setMinimumSize(1020 + 2 * m, 680 + 2 * m)
        root = QVBoxLayout(self)
        root.setContentsMargins(m, m, m, m)
        self.shell = Aurora()
        root.addWidget(self.shell)
        lay = QHBoxLayout(self.shell)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.sidebar = Sidebar([("Clicker", "cursor"), ("Hotkeys", "keyboard"),
                                ("Macros", "macro"), ("Settings", "gear")])
        lay.addWidget(self.sidebar)
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        self.titlebar = TitleBar()
        self.titlebar.minimize.connect(self.showMinimized)
        self.titlebar.close.connect(self.close)
        right.addWidget(self.titlebar)
        self.stack = PageStack()
        right.addWidget(self.stack, 1)
        lay.addLayout(right, 1)
        self.toasts = ToastHost(self.shell)
        self.intro = IntroOverlay(self.shell)
        self.sidebar.changed.connect(self._page)
        T.changed.connect(self.update)
        self.names = ["Clicker", "Hotkeys", "Macros", "Settings"]
        self.titlebar.setTitle(self.names[0])

    def add_page(self, page):
        self.stack.add(page)
        self.toasts.raise_()

    def _page(self, i):
        self.stack.switch(i)
        self.titlebar.setTitle(self.names[i])

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.toasts.setGeometry(self.shell.rect())
        if self.intro is not None:
            try:
                self.intro.setGeometry(self.shell.rect())
                self.intro.raise_()
            except RuntimeError:
                self.intro = None

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == e.Type.WindowStateChange:
            if self.isMinimized():
                ticker().pause()
            else:
                ticker().run()

    def mousePressEvent(self, e):
        # bottom right corner works as a resize grip
        pos = e.position()
        if pos.x() > self.width() - 40 and pos.y() > self.height() - 40:
            handle = self.windowHandle()
            if handle:
                handle.startSystemResize(Qt.Edge.RightEdge | Qt.Edge.BottomEdge)

    def paintEvent(self, e):
        p = make_painter(self)
        m = self.SHADOW
        r = QRectF(self.rect()).adjusted(m, m, -m, -m)
        p.setPen(NOPEN)
        for i in range(m, 0, -2):
            p.setBrush(QColor(0, 0, 0, int(10 * (1 - i / m) ** 1.5) + 2))
            p.drawRoundedRect(r.adjusted(-i, -i + 4, i, i + 4), RADIUS + i, RADIUS + i)
