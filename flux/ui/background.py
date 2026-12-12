from PySide6.QtCore import QEasingCurve, QRectF, Qt
from PySide6.QtGui import QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from .core import BG, BORDER, Anim, make_painter

RADIUS = 14


class Aurora(QWidget):
    """Window body. Flat on purpose; the motion lives in the controls."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.energy = Anim(self, 0, 600, QEasingCurve.Type.InOutCubic)

    def burst(self, pos, strength=1.0):
        pass

    def paintEvent(self, e):
        p = make_painter(self)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(r, RADIUS, RADIUS)
        p.fillPath(path, BG)
        p.setPen(QPen(BORDER, 1))
        p.drawPath(path)
