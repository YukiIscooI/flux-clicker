import math
import random
from collections import deque

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (QColor, QConicalGradient, QDoubleValidator, QFont, QFontMetricsF,
                           QLinearGradient, QPainterPath, QPen, QRadialGradient)
from PySide6.QtWidgets import QLineEdit, QSizePolicy, QVBoxLayout, QWidget

from ..names import binding_parts
from .core import (BG, BORDER, DANGER, DIM, MUTED, SURFACE, SURFACE2, TEXT, Anim, T, alpha, clamp, ease_back, ease_out,
                   font, lerp, make_painter, mix, ticker)
from .icons import draw_icon

W = QFont.Weight
NOPEN = Qt.PenStyle.NoPen


def rounded(rect, radius):
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    return path


def glow(p, rect, radius, color, spread=10, strength=0.35, steps=6):
    """Kept for API compatibility; the flat theme draws no glow."""
    return


def gradient_text(p, x, y, text, fnt, g=None, color=None):
    path = QPainterPath()
    path.addText(x, y, fnt, text)
    p.save()
    p.setPen(NOPEN)
    p.setBrush(color or TEXT)
    p.drawPath(path)
    p.restore()


class Hoverable(QWidget):
    """Base for custom widgets with hover and press easing."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.hover = Anim(self, 0, 220)
        self.press = Anim(self, 0, 140)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def enterEvent(self, e):
        self.hover.to(1)

    def leaveEvent(self, e):
        self.hover.to(0)
        self.press.to(0)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.press.to(1, 90)

    def mouseReleaseEvent(self, e):
        self.press.to(0, 260)


class Card(QWidget):
    def __init__(self, title="", subtitle="", parent=None):
        super().__init__(parent)
        self.title = title
        self.subtitle = subtitle
        self.hover = Anim(self, 0, 260)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(18, 46 if title else 16, 18, 16)
        self.body.setSpacing(12)

    def enterEvent(self, e):
        self.hover.to(1)

    def leaveEvent(self, e):
        self.hover.to(0)

    def paintEvent(self, e):
        p = make_painter(self)
        h = self.hover.value
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(mix(BORDER, QColor(255, 255, 255, 40), h), 1))
        p.setBrush(SURFACE)
        p.drawRoundedRect(r, 12, 12)
        if self.title:
            fnt = font(13, W.DemiBold)
            p.setFont(fnt)
            p.setPen(TEXT)
            p.drawText(QPointF(18, 29), self.title)
            if self.subtitle:
                tw = QFontMetricsF(fnt).horizontalAdvance(self.title)
                p.setFont(font(12))
                p.setPen(MUTED)
                p.drawText(QPointF(18 + tw + 10, 29), self.subtitle)


class Label(QWidget):
    """Plain text label painted by hand so it matches everything else."""

    def __init__(self, text="", size=12, color=MUTED, weight=W.Normal, wrap=False, center=False,
                 parent=None):
        super().__init__(parent)
        self.center = center
        self._text = text
        self.size = size
        self.color = color
        self.weight = weight
        self.wrap = wrap
        self.fade = Anim(self, 1, 260)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._relayout()

    def text(self):
        return self._text

    def setText(self, text, animate=False):
        if text == self._text:
            return
        self._text = text
        if animate:
            self.fade.set(0)
            self.fade.to(1)
        self._relayout()
        self.update()

    def _relayout(self):
        fm = QFontMetricsF(font(self.size, self.weight))
        if self.wrap:
            width = max(120, self.width() or 300)
            rect = fm.boundingRect(QRectF(0, 0, width, 2000), Qt.TextFlag.TextWordWrap, self._text)
            self.setFixedHeight(int(rect.height()) + 4)
        else:
            self.setFixedHeight(int(fm.height()) + 4)

    def resizeEvent(self, e):
        if self.wrap:
            self._relayout()

    def sizeHint(self):
        fm = QFontMetricsF(font(self.size, self.weight))
        return QSize(int(fm.horizontalAdvance(self._text)) + 4, int(fm.height()) + 4)

    def paintEvent(self, e):
        p = make_painter(self)
        f = self.fade.value
        p.setOpacity(f)
        p.setFont(font(self.size, self.weight))
        p.setPen(self.color)
        r = QRectF(self.rect()).translated(0, (1 - f) * 6)
        flags = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        if self.center:
            flags = Qt.AlignmentFlag.AlignCenter
        if self.wrap:
            flags = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap
        p.drawText(r, flags, self._text)


class Toggle(Hoverable):
    toggled = Signal(bool)

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self._checked = checked
        self.pos = Anim(self, 1 if checked else 0, 300, QEasingCurve.Type.OutBack, 0.9)
        self.setFixedSize(50, 28)

    def isChecked(self):
        return self._checked

    def setChecked(self, value, emit=False):
        value = bool(value)
        if value == self._checked:
            return
        self._checked = value
        self.pos.to(1 if value else 0)
        if emit:
            self.toggled.emit(value)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.setChecked(not self._checked, emit=True)

    def paintEvent(self, e):
        p = make_painter(self)
        t = self.pos.value
        on = clamp(t)
        r = QRectF(4, 5, self.width() - 8, self.height() - 10)
        rad = r.height() / 2
        p.setPen(NOPEN)
        p.setBrush(QColor(255, 255, 255, int(24 + 12 * self.hover.value)))
        p.drawRoundedRect(r, rad, rad)
        p.setOpacity(on)
        p.setBrush(T.a)
        p.drawRoundedRect(r, rad, rad)
        p.setOpacity(1)
        d = r.height() - 4
        stretch = 5 * self.press.value
        x = lerp(r.left() + 2, r.right() - 2 - d - stretch, t)
        knob = QRectF(x, r.top() + 2, d + stretch, d)
        p.setBrush(mix(QColor(205, 205, 212), T.on, on))
        p.drawRoundedRect(knob, d / 2, d / 2)


class Slider(Hoverable):
    valueChanged = Signal(float)

    def __init__(self, lo, hi, value, log=False, decimals=0, suffix="", parent=None):
        super().__init__(parent)
        self.lo, self.hi, self.log = lo, hi, log
        self.decimals, self.suffix = decimals, suffix
        self._value = float(value)
        self.disp = Anim(self, self._frac(value), 220)
        self.drag = False
        self.setMinimumHeight(46)
        self.setMinimumWidth(140)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.WheelFocus)

    def value(self):
        return self._value

    def _frac(self, v):
        v = clamp(v, self.lo, self.hi)
        if self.log:
            return (math.log(v) - math.log(self.lo)) / (math.log(self.hi) - math.log(self.lo))
        return (v - self.lo) / (self.hi - self.lo)

    def _from_frac(self, f):
        f = clamp(f)
        if self.log:
            v = math.exp(math.log(self.lo) + f * (math.log(self.hi) - math.log(self.lo)))
        else:
            v = self.lo + f * (self.hi - self.lo)
        return round(v, self.decimals)

    def setValue(self, v, emit=False, animate=True):
        v = clamp(round(float(v), self.decimals), self.lo, self.hi)
        changed = v != self._value
        self._value = v
        if animate:
            self.disp.to(self._frac(v))
        else:
            self.disp.set(self._frac(v))
        if emit and changed:
            self.valueChanged.emit(v)

    def _track(self):
        return QRectF(12, self.height() - 17, self.width() - 24, 6)

    def _set_from_x(self, x, animate):
        tr = self._track()
        self.setValue(self._from_frac((x - tr.left()) / tr.width()), emit=True, animate=animate)

    def mousePressEvent(self, e):
        super().mousePressEvent(e)
        if e.button() == Qt.MouseButton.LeftButton:
            self.drag = True
            self._set_from_x(e.position().x(), True)

    def mouseMoveEvent(self, e):
        if self.drag:
            self._set_from_x(e.position().x(), False)

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        self.drag = False

    def wheelEvent(self, e):
        step = 1 if e.angleDelta().y() > 0 else -1
        f = self._frac(self._value) + step * 0.02
        self.setValue(self._from_frac(f), emit=True)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Right, Qt.Key.Key_Up):
            self.setValue(self._from_frac(self._frac(self._value) + 0.02), emit=True)
        elif e.key() in (Qt.Key.Key_Left, Qt.Key.Key_Down):
            self.setValue(self._from_frac(self._frac(self._value) - 0.02), emit=True)
        else:
            super().keyPressEvent(e)

    def paintEvent(self, e):
        p = make_painter(self)
        tr = self._track()
        f = clamp(self.disp.value)
        h, pr = self.hover.value, self.press.value
        p.setPen(NOPEN)
        p.setBrush(QColor(255, 255, 255, 26))
        p.drawRoundedRect(tr, 2, 2)
        fill = QRectF(tr.left(), tr.top(), max(4, tr.width() * f), tr.height())
        p.setBrush(T.a)
        p.drawRoundedRect(fill, 2, 2)

        cx = tr.left() + tr.width() * f
        cy = tr.center().y()
        knob_r = 7 + 1.5 * h + 1 * pr
        if h > 0.01:
            p.setBrush(alpha(T.a, 0.14 * h))
            p.drawEllipse(QPointF(cx, cy), knob_r + 6 * h, knob_r + 6 * h)
        p.setPen(QPen(QColor(0, 0, 0, 90), 1))
        p.setBrush(QColor(245, 245, 247))
        p.drawEllipse(QPointF(cx, cy), knob_r, knob_r)

        show = max(h * 0.9, pr)
        if show > 0.01:
            text = f"{self._value:.{self.decimals}f}{self.suffix}"
            fnt = font(11, W.DemiBold)
            tw = QFontMetricsF(fnt).horizontalAdvance(text) + 14
            bx = clamp(cx - tw / 2, 0, self.width() - tw)
            by = cy - 32 - 3 * show
            p.setOpacity(show)
            bubble = QRectF(bx, by, tw, 20)
            p.setBrush(SURFACE2)
            p.setPen(QPen(BORDER, 1))
            p.drawRoundedRect(bubble, 6, 6)
            p.setFont(fnt)
            p.setPen(TEXT)
            p.drawText(bubble, Qt.AlignmentFlag.AlignCenter, text)


def line_edit_style():
    return (f"QLineEdit {{ background: rgba(255,255,255,0.05); border: 1px solid rgba(255,255,255,0.10);"
            f" border-radius: 8px; padding: 6px 10px; color: {TEXT.name()};"
            f" selection-background-color: #3a3a42; font-size: 13px; }}"
            f" QLineEdit:hover {{ border: 1px solid rgba(255,255,255,0.18); }}"
            f" QLineEdit:focus {{ border: 1px solid rgba(255,255,255,0.32); background: rgba(255,255,255,0.07); }}")


class TextBox(QLineEdit):
    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setStyleSheet(line_edit_style())
        self.setFont(font(13))
        T.settled.connect(lambda: self.setStyleSheet(line_edit_style()))


class NumberBox(TextBox):
    valueChanged = Signal(float)

    def __init__(self, lo, hi, value, decimals=0, suffix="", width=86, parent=None):
        super().__init__("", parent)
        self.lo, self.hi, self.decimals, self.suffix = lo, hi, decimals, suffix
        self.setValidator(QDoubleValidator(lo, hi, decimals))
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedWidth(width)
        self._value = None
        self.setValue(value)
        self.editingFinished.connect(self._commit)

    def setValue(self, v):
        self._value = float(v)
        if not self.hasFocus():
            self.setText(f"{v:.{self.decimals}f}")

    def _commit(self):
        try:
            v = clamp(round(float(self.text().replace(",", ".")), self.decimals), self.lo, self.hi)
        except ValueError:
            v = self._value
        self.setText(f"{v:.{self.decimals}f}")
        if v != self._value:
            self._value = v
            self.valueChanged.emit(v)


class Segmented(QWidget):
    changed = Signal(int)

    def __init__(self, options, index=0, parent=None):
        super().__init__(parent)
        self.options = list(options)
        self.index = index
        self.pos = Anim(self, max(index, 0), 360, QEasingCurve.Type.OutCubic)
        self.show_pill = Anim(self, 1 if index >= 0 else 0, 260)
        self.hover_i = -1
        self.hovers = [Anim(self, 0, 180) for _ in self.options]
        self.setMouseTracking(True)
        self.setFixedHeight(36)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        fm = QFontMetricsF(font(13, W.Medium))
        self.setMinimumWidth(int(sum(fm.horizontalAdvance(o) + 26 for o in self.options)) + 8)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def setIndex(self, i, emit=False):
        if i == self.index:
            return
        self.index = i
        if i >= 0:
            if self.show_pill.value < 0.05:
                self.pos.set(i)
            else:
                self.pos.to(i)
        self.show_pill.to(1 if i >= 0 else 0)
        if emit:
            self.changed.emit(i)

    def _seg(self):
        return (self.width() - 6) / len(self.options)

    def _hit(self, x):
        return int(clamp((x - 3) // self._seg(), 0, len(self.options) - 1))

    def mouseMoveEvent(self, e):
        i = self._hit(e.position().x())
        if i != self.hover_i:
            if 0 <= self.hover_i < len(self.hovers):
                self.hovers[self.hover_i].to(0)
            self.hovers[i].to(1)
            self.hover_i = i

    def leaveEvent(self, e):
        for h in self.hovers:
            h.to(0)
        self.hover_i = -1

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.setIndex(self._hit(e.position().x()), emit=True)

    def paintEvent(self, e):
        p = make_painter(self)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(BORDER, 1))
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawRoundedRect(r, 9, 9)
        seg = self._seg()
        for i, h in enumerate(self.hovers):
            if h.value > 0.01:
                p.setPen(NOPEN)
                p.setBrush(QColor(255, 255, 255, int(8 * h.value)))
                p.drawRoundedRect(QRectF(3 + i * seg, 3, seg, r.height() - 5), 7, 7)
        sp = self.show_pill.value
        if sp > 0.01:
            pill = QRectF(3 + self.pos.value * seg, 3, seg, r.height() - 5)
            p.setOpacity(sp)
            p.setPen(QPen(QColor(255, 255, 255, 22), 1))
            p.setBrush(QColor(52, 52, 58))
            p.drawRoundedRect(pill, 7, 7)
            p.setOpacity(1)
        p.setFont(font(13, W.Medium))
        for i, opt in enumerate(self.options):
            near = clamp(1 - abs(i - self.pos.value)) * sp
            p.setPen(mix(MUTED, TEXT, max(near, self.hovers[i].value * 0.5)))
            p.drawText(QRectF(3 + i * seg, 0, seg, self.height()), Qt.AlignmentFlag.AlignCenter, opt)


class PillButton(Hoverable):
    clicked = Signal()

    def __init__(self, text, icon=None, kind="ghost", parent=None):
        super().__init__(parent)
        self._text = text
        self._icon = icon
        self.kind = kind
        self.ripples = []
        self.pulse = 0.0
        self.pulsing = False
        self.armed = True
        self.setFixedHeight(38)
        self._resize()
        ticker().tick.connect(self._tick)

    def setText(self, text):
        self._text = text
        self._resize()
        self.update()

    def setIcon(self, icon):
        self._icon = icon
        self._resize()
        self.update()

    def setKind(self, kind):
        self.kind = kind
        self.update()

    def _resize(self):
        fm = QFontMetricsF(font(13, W.DemiBold))
        w = fm.horizontalAdvance(self._text) + 32 + (22 if self._icon else 0)
        if not self._text:
            w = 38
        self.setMinimumWidth(int(w))

    def sizeHint(self):
        return QSize(self.minimumWidth(), 38)

    def _tick(self, dt):
        if self.pulsing:
            self.pulse += dt
        if self.ripples:
            for r in self.ripples:
                r[2] += dt
            self.ripples = [r for r in self.ripples if r[2] < 0.6]
        if (self.ripples or self.pulsing) and self.isVisible():
            self.update()

    def disarm(self):
        """Ignore clicks until the cursor leaves and comes back (our own clicks land here)."""
        if self.underMouse():
            self.armed = False

    def enterEvent(self, e):
        super().enterEvent(e)
        self.armed = True

    def mouseReleaseEvent(self, e):
        super().mouseReleaseEvent(e)
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            if not self.armed:
                return
            self.ripples.append([e.position().x(), e.position().y(), 0.0])
            self.clicked.emit()

    def paintEvent(self, e):
        p = make_painter(self)
        h, pr = self.hover.value, self.press.value
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        s = 1 - 0.05 * pr
        p.translate(r.center())
        p.scale(s, s)
        p.translate(-r.center())
        path = rounded(r, 9)
        if self.kind == "primary":
            p.fillPath(path, mix(T.a, QColor(255, 255, 255), 0.12 * h))
            fg = T.on
        elif self.kind == "danger":
            pulse = 0.5 + 0.5 * math.sin(self.pulse * 5) if self.pulsing else 0
            p.fillPath(path, alpha(DANGER, 0.10 + 0.08 * h + 0.18 * pulse))
            p.setPen(QPen(alpha(DANGER, 0.45 + 0.3 * pulse), 1))
            p.drawPath(path)
            fg = QColor(255, 196, 190)
        else:
            p.fillPath(path, QColor(255, 255, 255, int(8 + 10 * h)))
            p.setPen(QPen(mix(BORDER, QColor(255, 255, 255, 50), h), 1))
            p.drawPath(path)
            fg = mix(MUTED, TEXT, 0.55 + 0.45 * h)
        if self.ripples:
            p.save()
            p.setClipPath(path)
            p.setPen(NOPEN)
            for x, y, age in self.ripples:
                t = age / 0.6
                p.setBrush(alpha(fg, 0.22 * (1 - t)))
                rad = ease_out(t) * r.width()
                p.drawEllipse(QPointF(x, y), rad, rad)
            p.restore()
        fm = QFontMetricsF(font(13, W.DemiBold))
        tw = fm.horizontalAdvance(self._text)
        total = tw + (22 if self._icon and self._text else (16 if self._icon else 0))
        x = r.center().x() - total / 2
        if self._icon:
            draw_icon(p, self._icon, QRectF(x, r.center().y() - 8, 16, 16), fg, 1.7)
            x += 22
        p.setFont(font(13, W.DemiBold))
        p.setPen(fg)
        p.drawText(QRectF(x, r.top(), tw + 2, r.height()), Qt.AlignmentFlag.AlignVCenter, self._text)


class IconButton(PillButton):
    def __init__(self, icon, kind="ghost", parent=None):
        super().__init__("", icon, kind, parent)
        self.setFixedSize(34, 34)


class BindButton(Hoverable):
    requestCapture = Signal(object)
    cleared = Signal()

    def __init__(self, binding="", parent=None):
        super().__init__(parent)
        self.binding = binding
        self.capturing = Anim(self, 0, 300)
        self.flash = Anim(self, 0, 700)
        self.t = 0.0
        self.setFixedHeight(40)
        self.setMinimumWidth(210)
        self.setToolTip("Click to set, right click to clear")
        ticker().tick.connect(self._tick)

    def _tick(self, dt):
        if self.capturing.value > 0.01:
            self.t += dt
            if self.isVisible():
                self.update()

    def setBinding(self, binding, flash=True):
        self.binding = binding or ""
        if flash:
            self.flash.set(1)
            self.flash.to(0)
        self.update()

    def setCapturing(self, on):
        self.capturing.to(1 if on else 0)

    def mousePressEvent(self, e):
        super().mousePressEvent(e)
        if e.button() == Qt.MouseButton.LeftButton:
            self.requestCapture.emit(self)
        elif e.button() == Qt.MouseButton.RightButton:
            self.setBinding("")
            self.cleared.emit()

    def paintEvent(self, e):
        p = make_painter(self)
        c, h = self.capturing.value, self.hover.value
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = rounded(r, 9)
        p.fillPath(path, QColor(0, 0, 0, 60))
        p.fillPath(path, QColor(255, 255, 255, int(8 * h)))
        if self.flash.value > 0.01:
            p.fillPath(path, alpha(T.a, 0.16 * self.flash.value))
        p.setPen(QPen(mix(BORDER, QColor(255, 255, 255, 50), h), 1))
        p.drawPath(path)
        if c > 0.01:
            beat = 0.55 + 0.45 * math.sin(self.t * 5)
            p.setPen(QPen(alpha(T.a, c * beat), 1.5))
            p.drawPath(path)
            p.setOpacity(c)
            dots = "." * (1 + int(self.t * 3) % 3)
            p.setFont(font(13))
            p.setPen(TEXT)
            p.drawText(r.adjusted(14, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter,
                       f"Press a key or mouse button{dots}")
            p.setOpacity(1 - c)
        parts = binding_parts(self.binding)
        if not parts:
            p.setFont(font(13))
            p.setPen(DIM)
            p.drawText(r.adjusted(14, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, "Not set")
            return
        x = r.left() + 8
        fnt = font(12, W.DemiBold)
        fm = QFontMetricsF(fnt)
        for i, (label, kind) in enumerate(parts):
            if i:
                p.setPen(MUTED)
                p.setFont(font(12))
                p.drawText(QRectF(x, r.top(), 14, r.height()), Qt.AlignmentFlag.AlignCenter, "+")
                x += 16
            w = fm.horizontalAdvance(label) + 18 + (16 if kind == "mouse" else 0)
            cap = QRectF(x, r.top() + 7, w, r.height() - 14)
            p.setPen(NOPEN)
            p.setBrush(QColor(0, 0, 0, 120))
            p.drawRoundedRect(cap.translated(0, 1.5), 6, 6)
            p.setBrush(QColor(44, 44, 50))
            p.setPen(QPen(QColor(255, 255, 255, 30), 1))
            p.drawRoundedRect(cap, 6, 6)
            tx = cap.left() + 9
            if kind == "mouse":
                draw_icon(p, "mouse", QRectF(tx - 1, cap.center().y() - 6.5, 13, 13), MUTED, 1.5)
                tx += 16
            p.setFont(fnt)
            p.setPen(TEXT)
            p.drawText(QRectF(tx, cap.top(), w, cap.height()), Qt.AlignmentFlag.AlignVCenter, label)
            x += w + 4


class Stat(QWidget):
    def __init__(self, label, decimals=0, parent=None):
        super().__init__(parent)
        self.label = label
        self.decimals = decimals
        self.val = Anim(self, 0, 450)
        self.bump = Anim(self, 0, 500)
        self.setFixedHeight(74)
        self.setMinimumWidth(92)

    def setValue(self, v):
        if round(v, self.decimals) != round(self.val.end, self.decimals) and v > self.val.end:
            self.bump.set(1)
            self.bump.to(0)
        self.val.to(v)

    def paintEvent(self, e):
        p = make_painter(self)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(mix(BORDER, alpha(T.a, 0.6), self.bump.value * 0.5), 1))
        p.setBrush(SURFACE)
        p.drawRoundedRect(r, 10, 10)
        p.setFont(font(11, W.Medium))
        p.setPen(MUTED)
        p.drawText(QPointF(r.left() + 14, r.top() + 24), self.label)
        v = self.val.value
        text = f"{v:,.{self.decimals}f}"
        lift = 2 * self.bump.value
        gradient_text(p, r.left() + 14, r.top() + 56 - lift, text, font(22, W.DemiBold))


class LiveGraph(QWidget):
    RATE = 20

    def __init__(self, parent=None):
        super().__init__(parent)
        self.samples = deque([0.0] * 120, maxlen=120)
        self.scale = 10.0
        self.phase = 0.0
        self.t = 0.0
        self.setMinimumHeight(110)
        ticker().tick.connect(self._tick)

    def push(self, v):
        self.samples.append(float(v))
        self.phase = 0.0

    def _tick(self, dt):
        self.t += dt
        self.phase = min(1.0, self.phase + dt * self.RATE)
        target = max(10.0, max(self.samples) * 1.25)
        self.scale += (target - self.scale) * min(1.0, dt * 4)
        if self.isVisible():
            self.update()

    def paintEvent(self, e):
        p = make_painter(self)
        r = QRectF(self.rect()).adjusted(0, 6, 0, -4)
        p.setPen(QPen(QColor(255, 255, 255, 10), 1))
        for i in range(1, 4):
            y = r.top() + r.height() * i / 4
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
        n = len(self.samples)
        step = r.width() / (n - 2)
        pts = []
        for i, v in enumerate(self.samples):
            x = r.left() + (i - self.phase) * step
            y = r.bottom() - (v / self.scale) * r.height()
            pts.append(QPointF(x, y))
        line = QPainterPath(pts[0])
        for a, b in zip(pts, pts[1:]):
            mid = (a + b) / 2
            line.quadTo(a, mid)
        line.lineTo(pts[-1])
        area = QPainterPath(line)
        area.lineTo(pts[-1].x(), r.bottom())
        area.lineTo(pts[0].x(), r.bottom())
        area.closeSubpath()
        p.save()
        p.setClipRect(r.adjusted(0, -6, 0, 4))
        fill = QLinearGradient(0, r.top(), 0, r.bottom())
        fill.setColorAt(0, alpha(T.a, 0.14))
        fill.setColorAt(1, alpha(T.a, 0.0))
        p.fillPath(area, fill)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(T.a, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(line)
        last = pts[-1]
        p.setPen(QPen(BG, 2))
        p.setBrush(T.a)
        p.drawEllipse(last, 3.5, 3.5)
        p.restore()
        p.setFont(font(11))
        p.setPen(MUTED)
        p.drawText(QRectF(r.right() - 140, r.top() - 4, 136, 16), Qt.AlignmentFlag.AlignRight,
                   f"Peak {max(self.samples):.0f} CPS")


class PowerButton(QWidget):
    """Start/stop button wrapped in a 270 degree gauge that tracks live CPS."""

    clicked = Signal()
    SWEEP = 270.0
    START = 225.0

    def __init__(self, parent=None):
        super().__init__(parent)
        self.active = Anim(self, 0, 420, QEasingCurve.Type.InOutCubic)
        self.hover = Anim(self, 0, 200)
        self.press = Anim(self, 0, 120)
        self.count = Anim(self, 0, 200)
        self.t = 0.0
        self.level = 0.0
        self.kick = 0.0
        self.ripples = []
        self.cps = 0.0
        self.target = 10.0
        self.armed = True
        self.count_left = 0.0
        self.count_total = 1.0
        self.setFixedSize(280, 280)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        ticker().tick.connect(self._tick)

    def setActive(self, on):
        self.active.to(1 if on else 0)
        self.ripples.append(0.0)
        if on and self.underMouse():
            self.armed = False

    def setCountdown(self, left, total=3.0):
        self.count_left = left
        self.count_total = total
        self.count.to(1 if left > 0 else 0)

    def spark(self, n=1):
        self.kick = 1.0

    def _inside(self, pos):
        d = pos - QPointF(self.width() / 2, self.height() / 2)
        return math.hypot(d.x(), d.y()) < 92

    def mouseMoveEvent(self, e):
        self.hover.to(1 if self._inside(e.position()) else 0)

    def enterEvent(self, e):
        self.setMouseTracking(True)

    def leaveEvent(self, e):
        self.hover.to(0)
        self.press.to(0)
        self.armed = True

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self._inside(e.position()) and self.armed:
            self.press.to(1, 90)

    def mouseReleaseEvent(self, e):
        was = self.press.end > 0.5
        self.press.to(0, 320)
        if was and e.button() == Qt.MouseButton.LeftButton and self._inside(e.position()):
            self.clicked.emit()

    def _tick(self, dt):
        self.t += dt
        goal = clamp(self.cps / max(0.1, self.target) * 0.82) * self.active.value
        self.level += (goal - self.level) * min(1.0, dt * 7)
        self.kick = max(0.0, self.kick - dt * 5)
        self.ripples = [r + dt for r in self.ripples if r + dt < 0.9]
        if self.isVisible() and (self.active.value > 0.001 or self.level > 0.001 or self.ripples
                                 or self.count.value > 0.001 or self.kick > 0):
            self.update()

    def _arc(self, p, rect, start_frac, span_frac):
        p.drawArc(rect, int((self.START - self.SWEEP * start_frac) * 16),
                  int(-self.SWEEP * span_frac * 16))

    def paintEvent(self, e):
        p = make_painter(self)
        a, h, pr = self.active.value, self.hover.value, self.press.value
        c = QPointF(self.width() / 2, self.height() / 2)
        R = 82 * (1 - 0.035 * pr)
        G = 112

        # dial ticks
        n = 54
        for i in range(n + 1):
            f = i / n
            ang = math.radians(self.START - self.SWEEP * f)
            major = i % 9 == 0
            lit = f <= self.level + 1e-3 and self.level > 0.01
            r1, r2 = G + 9, G + (17 if major else 13)
            col = alpha(T.a, 0.9) if lit else (QColor(255, 255, 255, 70 if major else 34))
            p.setPen(QPen(col, 1.6 if major else 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(QPointF(c.x() + math.cos(ang) * r1, c.y() - math.sin(ang) * r1),
                       QPointF(c.x() + math.cos(ang) * r2, c.y() - math.sin(ang) * r2))

        # gauge track and fill
        arc = QRectF(c.x() - G, c.y() - G, G * 2, G * 2)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 18), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        self._arc(p, arc, 0, 1)
        if self.level > 0.004:
            p.setPen(QPen(T.a, 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            self._arc(p, arc, 0, self.level)
            ang = math.radians(self.START - self.SWEEP * self.level)
            tip = QPointF(c.x() + math.cos(ang) * G, c.y() - math.sin(ang) * G)
            p.setPen(QPen(BG, 2))
            p.setBrush(QColor(245, 245, 247))
            p.drawEllipse(tip, 5, 5)

        # countdown runs on the gauge
        cd = self.count.value
        if cd > 0.01:
            frac = clamp(self.count_left / self.count_total)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(alpha(T.a, cd), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            self._arc(p, arc, 0, frac)

        # ripples
        p.setBrush(Qt.BrushStyle.NoBrush)
        for age in self.ripples:
            k = age / 0.9
            p.setPen(QPen(alpha(T.a, 0.35 * (1 - k)), 1.5))
            rr = R + ease_out(k) * 26
            p.drawEllipse(c, rr, rr)

        # button face
        border = mix(QColor(255, 255, 255, 30), QColor(255, 255, 255, 70), max(h, self.kick * 0.8))
        border = mix(border, alpha(T.a, 0.9), a * 0.7)
        p.setPen(QPen(border, 1.2))
        face = QLinearGradient(c.x(), c.y() - R, c.x(), c.y() + R)
        face.setColorAt(0, QColor(34, 34, 38))
        face.setColorAt(1, QColor(22, 22, 25))
        p.setBrush(face)
        p.drawEllipse(c, R, R)
        if h > 0.01:
            p.setPen(NOPEN)
            p.setBrush(QColor(255, 255, 255, int(8 * h)))
            p.drawEllipse(c, R, R)

        # play triangle morphs into a stop square
        s = 16
        tri = [(-0.7, -1.0), (-0.7, 1.0), (1.05, 0.0), (1.05, 0.0)]
        sq = [(-0.75, -0.75), (-0.75, 0.75), (0.75, 0.75), (0.75, -0.75)]
        cy = c.y() - 14 - 4 * a
        icon = QPainterPath()
        for i, (pa, pb) in enumerate(zip(tri, sq)):
            x = c.x() + lerp(pa[0], pb[0], a) * s * (1 - 0.35 * a)
            y = cy + lerp(pa[1], pb[1], a) * s * (1 - 0.35 * a)
            if i == 0:
                icon.moveTo(x, y)
            else:
                icon.lineTo(x, y)
        icon.closeSubpath()
        icol = mix(TEXT, T.a, a)
        p.setPen(QPen(icol, 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(icol)
        p.drawPath(icon)

        idle = (1 - a) * (1 - cd)
        if idle > 0.01:
            p.setFont(font(12, W.DemiBold, 2))
            p.setPen(alpha(MUTED, idle))
            p.drawText(QRectF(c.x() - 80, c.y() + 18, 160, 22), Qt.AlignmentFlag.AlignCenter, "START")
        if a > 0.01 and cd < 0.5:
            p.setOpacity(a)
            gradient_text_centered(p, QRectF(c.x() - 80, c.y() + 8, 160, 30),
                                   f"{self.cps:.0f}", font(26, W.DemiBold))
            p.setFont(font(10, W.DemiBold, 2))
            p.setPen(MUTED)
            p.drawText(QRectF(c.x() - 80, c.y() + 38, 160, 16), Qt.AlignmentFlag.AlignCenter, "CPS")
            p.setOpacity(1)
        if cd > 0.01:
            n = max(1, math.ceil(self.count_left))
            sub = self.count_left - math.floor(self.count_left - 1e-6)
            pop = 1 + 0.2 * ease_out(sub)
            p.save()
            p.setOpacity(cd)
            p.translate(c.x(), c.y() + 26)
            p.scale(pop, pop)
            p.setFont(font(24, W.DemiBold))
            p.setPen(TEXT)
            p.drawText(QRectF(-40, -16, 80, 32), Qt.AlignmentFlag.AlignCenter, str(n))
            p.restore()


def gradient_text_centered(p, rect, text, fnt):
    fm = QFontMetricsF(fnt)
    w = fm.horizontalAdvance(text)
    x = rect.center().x() - w / 2
    y = rect.center().y() + fm.ascent() / 2 - 2
    p.setPen(TEXT)
    p.setFont(fnt)
    p.drawText(QPointF(x, y), text)


class InputMonitor(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.chips = []
        self.held = set()
        self.setFixedHeight(56)
        ticker().tick.connect(self._tick)

    def feed(self, kind, name, pressed, label):
        input_id = f"{kind}:{name}"
        if pressed:
            self.held.add(input_id)
            self.chips.append({"id": input_id, "label": label, "kind": kind, "age": 0.0, "x": None})
            self.chips = self.chips[-14:]
        else:
            self.held.discard(input_id)

    def _tick(self, dt):
        if not self.chips:
            return
        for c in self.chips:
            if c["id"] not in self.held:
                c["age"] += dt
        self.chips = [c for c in self.chips if c["age"] < 5]
        if self.isVisible():
            self.update()

    def paintEvent(self, e):
        p = make_painter(self)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.fillPath(rounded(r, 9), QColor(0, 0, 0, 60))
        if not self.chips:
            p.setFont(font(12))
            p.setPen(DIM)
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, "Press anything to see how Flux reads it")
            return
        fnt = font(12, W.DemiBold)
        fm = QFontMetricsF(fnt)
        x = r.right() - 10
        p.setClipRect(r)
        for c in reversed(self.chips):
            w = fm.horizontalAdvance(c["label"]) + 20 + (16 if c["kind"] == "mouse" else 0)
            target = x - w
            if c["x"] is None:
                c["x"] = target + 60
            c["x"] += (target - c["x"]) * 0.22
            fade = 1 - clamp((c["age"] - 3.5) / 1.5)
            held = c["id"] in self.held
            cap = QRectF(c["x"], r.top() + 12, w, r.height() - 24)
            p.setOpacity(fade)
            if held:
                p.setPen(NOPEN)
                p.setBrush(T.a)
            else:
                p.setPen(QPen(QColor(255, 255, 255, 30), 1))
                p.setBrush(QColor(44, 44, 50))
            p.drawRoundedRect(cap, 8, 8)
            tx = cap.left() + 10
            if c["kind"] == "mouse":
                draw_icon(p, "mouse", QRectF(tx - 1, cap.center().y() - 6.5, 13, 13),
                          T.on if held else MUTED, 1.5)
                tx += 16
            p.setFont(fnt)
            p.setPen(T.on if held else TEXT)
            p.drawText(QRectF(tx, cap.top(), w, cap.height()), Qt.AlignmentFlag.AlignVCenter, c["label"])
            x = target - 8
            if x < r.left():
                break
