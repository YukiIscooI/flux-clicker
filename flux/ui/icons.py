import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainterPath, QPen


def draw_icon(p, name, r, color, width=1.8):
    p.save()
    p.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    x, y, w, h = r.x(), r.y(), r.width(), r.height()

    def P(fx, fy):
        return QPointF(x + fx * w, y + fy * h)

    def poly(*pts, close=True):
        path = QPainterPath(P(*pts[0]))
        for pt in pts[1:]:
            path.lineTo(P(*pt))
        if close:
            path.closeSubpath()
        return path

    if name == "cursor":
        p.drawPath(poly((.28, .1), (.28, .8), (.45, .64), (.57, .9), (.67, .85), (.56, .6), (.8, .6)))
    elif name == "keyboard":
        p.drawRoundedRect(QRectF(P(.06, .24), P(.94, .78)), w * .1, w * .1)
        for i in range(4):
            for j in range(2):
                c = P(.22 + i * .19, .40 + j * .15)
                p.drawPoint(c)
        p.drawLine(P(.32, .66), P(.68, .66))
    elif name == "macro":
        for i, fy in enumerate((.26, .5, .74)):
            p.drawLine(P(.42, fy), P(.9, fy))
        p.setBrush(color)
        p.drawPath(poly((.1, .16), (.1, .36), (.27, .26)))
        p.drawEllipse(P(.18, .5), w * .06, w * .06)
        p.drawEllipse(P(.18, .74), w * .06, w * .06)
    elif name == "gear":
        c = P(.5, .5)
        outer, inner = w * .3, w * .13
        p.drawEllipse(c, outer, outer)
        p.drawEllipse(c, inner, inner)
        pen = p.pen()
        pen.setWidthF(width * 2.0)
        p.setPen(pen)
        for i in range(8):
            a = i * math.pi / 4
            p.drawLine(QPointF(c.x() + math.cos(a) * outer, c.y() + math.sin(a) * outer),
                       QPointF(c.x() + math.cos(a) * w * .42, c.y() + math.sin(a) * w * .42))
    elif name == "play":
        p.setBrush(color)
        p.drawPath(poly((.3, .18), (.3, .82), (.82, .5)))
    elif name == "stop":
        p.setBrush(color)
        p.drawRoundedRect(QRectF(P(.25, .25), P(.75, .75)), w * .08, w * .08)
    elif name == "record":
        p.setBrush(color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(P(.5, .5), w * .26, w * .26)
    elif name == "plus":
        p.drawLine(P(.5, .2), P(.5, .8))
        p.drawLine(P(.2, .5), P(.8, .5))
    elif name == "trash":
        p.drawLine(P(.18, .28), P(.82, .28))
        p.drawPath(poly((.38, .28), (.42, .14), (.58, .14), (.62, .28), close=False))
        p.drawPath(poly((.26, .28), (.32, .88), (.68, .88), (.74, .28), close=False))
        p.drawLine(P(.44, .42), P(.44, .74))
        p.drawLine(P(.56, .42), P(.56, .74))
    elif name == "wait":
        p.drawEllipse(P(.5, .52), w * .34, w * .34)
        p.drawLine(P(.5, .52), P(.5, .32))
        p.drawLine(P(.5, .52), P(.64, .6))
        p.drawLine(P(.42, .08), P(.58, .08))
    elif name == "mouse":
        p.drawRoundedRect(QRectF(P(.26, .1), P(.74, .9)), w * .24, w * .24)
        p.drawLine(P(.5, .14), P(.5, .36))
    elif name == "key":
        p.drawRoundedRect(QRectF(P(.12, .2), P(.88, .8)), w * .14, w * .14)
        p.drawLine(P(.32, .64), P(.68, .64))
    elif name == "down_arrow":
        p.drawLine(P(.5, .15), P(.5, .85))
        p.drawPath(poly((.25, .6), (.5, .85), (.75, .6), close=False))
    elif name == "up_arrow":
        p.drawLine(P(.5, .85), P(.5, .15))
        p.drawPath(poly((.25, .4), (.5, .15), (.75, .4), close=False))
    elif name == "chev_up":
        p.drawPath(poly((.25, .62), (.5, .37), (.75, .62), close=False))
    elif name == "chev_down":
        p.drawPath(poly((.25, .38), (.5, .63), (.75, .38), close=False))
    elif name == "close":
        p.drawLine(P(.25, .25), P(.75, .75))
        p.drawLine(P(.75, .25), P(.25, .75))
    elif name == "min":
        p.drawLine(P(.25, .5), P(.75, .5))
    elif name == "bolt":
        p.setBrush(color)
        p.drawPath(poly((.58, .06), (.2, .56), (.48, .56), (.4, .94), (.8, .42), (.52, .42)))
    elif name == "folder":
        p.drawPath(poly((.1, .25), (.4, .25), (.48, .35), (.9, .35), (.9, .8), (.1, .8)))
    elif name == "reset":
        p.drawArc(QRectF(P(.18, .18), P(.82, .82)), 60 * 16, 280 * 16)
        p.drawPath(poly((.62, .1), (.74, .24), (.56, .3), close=False))
    p.restore()
