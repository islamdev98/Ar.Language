# -*- coding: utf-8 -*-
"""أيقونات المحرر — مرسومة برمجيًا بـ QPainter (بدون ملفات خارجية)."""

from __future__ import annotations

import math

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)

DEFAULT_COLOR = "#d5d9e0"


def _new_painter(size: int):
    pix = QPixmap(size * 2, size * 2)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    scale = (size * 2) / 24.0
    p.scale(scale, scale)
    return pix, p


def _pen(color: str, width: float = 1.9) -> QPen:
    pen = QPen(QColor(color), width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


def _fill(color: str, alpha: int = 255) -> QBrush:
    c = QColor(color)
    c.setAlpha(alpha)
    return QBrush(c)


def _draw(name: str, color: str, bg: str = "#25262b") -> QPixmap:
    size = 22
    pix, p = _new_painter(size)
    pen = _pen(color)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)

    if name == "new":
        path = QPainterPath()
        path.moveTo(6, 3)
        path.lineTo(14, 3)
        path.lineTo(19, 8)
        path.lineTo(19, 21)
        path.lineTo(6, 21)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(14, 3), QPointF(14, 8))
        p.drawLine(QPointF(14, 8), QPointF(19, 8))
        p.drawLine(QPointF(9.5, 14.5), QPointF(15.5, 14.5))
        p.drawLine(QPointF(12.5, 11.5), QPointF(12.5, 17.5))

    elif name == "open" or name == "folder":
        path = QPainterPath()
        path.moveTo(3, 8)
        path.lineTo(3, 19.5)
        path.lineTo(21, 19.5)
        path.lineTo(21, 9.5)
        path.lineTo(11.5, 9.5)
        path.lineTo(9.5, 7)
        path.lineTo(4, 7)
        path.quadTo(3, 7, 3, 8)
        path.closeSubpath()
        p.setBrush(_fill(color, 45))
        p.drawPath(path)

    elif name == "save" or name == "save_as":
        p.drawRoundedRect(QRectF(4, 4, 16, 16), 2.2, 2.2)
        p.drawLine(QPointF(8, 4), QPointF(8, 9))
        p.drawLine(QPointF(8, 9), QPointF(15, 9))
        p.drawLine(QPointF(15, 9), QPointF(15, 4))
        p.drawRoundedRect(QRectF(7, 13, 10, 7), 1.2, 1.2)
        if name == "save_as":
            p.setPen(_pen(bg, 3.2))
            p.drawLine(QPointF(16.2, 14.8), QPointF(19.8, 18.4))
            p.setPen(_pen(color))
            p.drawLine(QPointF(15.5, 18), QPointF(19.5, 18))
            p.drawLine(QPointF(19.5, 14.5), QPointF(19.5, 18))

    elif name == "run":
        poly = QPolygonF([QPointF(7, 4.5), QPointF(19, 12), QPointF(7, 19.5)])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_fill(color))
        p.drawPolygon(poly)

    elif name == "stop":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_fill(color))
        p.drawRoundedRect(QRectF(6, 6, 12, 12), 2.0, 2.0)

    elif name == "search":
        p.drawEllipse(QPointF(10.5, 10.5), 5.6, 5.6)
        p.setPen(_pen(color, 2.3))
        p.drawLine(QPointF(14.8, 14.8), QPointF(19.6, 19.6))

    elif name == "settings":
        p.drawEllipse(QPointF(12, 12), 3.6, 3.6)
        for i in range(8):
            ang = i * math.pi / 4
            x1 = 12 + math.cos(ang) * 5.6
            y1 = 12 + math.sin(ang) * 5.6
            x2 = 12 + math.cos(ang) * 7.6
            y2 = 12 + math.sin(ang) * 7.6
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    elif name == "explorer":
        p.drawRoundedRect(QRectF(3.5, 4.5, 17, 15), 2, 2)
        p.drawLine(QPointF(9, 4.5), QPointF(9, 19.5))
        p.drawLine(QPointF(3.5, 8), QPointF(9, 8))

    elif name == "terminal":
        p.drawRoundedRect(QRectF(3.5, 4.5, 17, 15), 2, 2)
        p.drawLine(QPointF(7, 9), QPointF(10.5, 12))
        p.drawLine(QPointF(10.5, 12), QPointF(7, 15))
        p.drawLine(QPointF(12, 15.5), QPointF(17, 15.5))

    elif name == "clear":
        p.drawLine(QPointF(4, 7), QPointF(20, 7))
        p.drawLine(QPointF(9, 7), QPointF(9, 4.5))
        p.drawLine(QPointF(9, 4.5), QPointF(15, 4.5))
        p.drawLine(QPointF(15, 4.5), QPointF(15, 7))
        p.drawLine(QPointF(6, 7), QPointF(7, 20))
        p.drawLine(QPointF(7, 20), QPointF(17, 20))
        p.drawLine(QPointF(17, 20), QPointF(18, 7))
        p.drawLine(QPointF(10, 10.5), QPointF(10, 16.5))
        p.drawLine(QPointF(14, 10.5), QPointF(14, 16.5))

    elif name == "error":
        p.drawEllipse(QPointF(12, 12), 8.5, 8.5)
        p.drawLine(QPointF(9, 9), QPointF(15, 15))
        p.drawLine(QPointF(15, 9), QPointF(9, 15))

    elif name == "warning":
        path = QPainterPath()
        path.moveTo(12, 4)
        path.lineTo(21, 19.5)
        path.lineTo(3, 19.5)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(12, 9.5), QPointF(12, 14.5))
        p.setBrush(_fill(color))
        p.drawEllipse(QPointF(12, 17), 0.9, 0.9)

    elif name == "help":
        p.drawEllipse(QPointF(12, 12), 8.5, 8.5)
        font = QFont("Segoe UI", 10)
        font.setBold(True)
        font.setPixelSize(13)
        p.setFont(font)
        p.drawText(QRectF(3, 3, 18, 18), Qt.AlignmentFlag.AlignCenter, "?")

    elif name == "close":
        p.drawLine(QPointF(7, 7), QPointF(17, 17))
        p.drawLine(QPointF(17, 7), QPointF(7, 17))

    elif name == "export":
        p.drawLine(QPointF(12, 4), QPointF(12, 14))
        p.drawLine(QPointF(8, 10.5), QPointF(12, 14.5))
        p.drawLine(QPointF(16, 10.5), QPointF(12, 14.5))
        path = QPainterPath()
        path.moveTo(4, 15.5)
        path.lineTo(4, 19)
        path.lineTo(20, 19)
        path.lineTo(20, 15.5)
        p.drawPath(path)

    elif name == "exe":
        p.drawPolygon(
            QPolygonF([QPointF(12, 3.5), QPointF(20, 8), QPointF(12, 12.5), QPointF(4, 8)])
        )
        p.drawLine(QPointF(4, 8), QPointF(4, 16))
        p.drawLine(QPointF(4, 16), QPointF(12, 20.5))
        p.drawLine(QPointF(12, 20.5), QPointF(20, 16))
        p.drawLine(QPointF(20, 16), QPointF(20, 8))
        p.drawLine(QPointF(12, 12.5), QPointF(12, 20.5))

    elif name == "refresh":
        p.drawArc(QRectF(5, 5, 14, 14), 50 * 16, 280 * 16)
        ang = math.radians(-40)
        x = 12 + math.cos(ang) * 7
        y = 12 + math.sin(ang) * 7
        p.drawLine(QPointF(x, y), QPointF(x - 3.2, y - 0.6))
        p.drawLine(QPointF(x, y), QPointF(x + 0.4, y - 3.2))

    elif name == "theme":
        p.drawEllipse(QPointF(12, 12), 8, 8)
        path = QPainterPath()
        path.moveTo(12, 4)
        path.arcTo(QRectF(4, 4, 16, 16), 90, -180)
        path.closeSubpath()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_fill(color))
        p.drawPath(path)

    elif name == "list":
        for y in (7, 12, 17):
            p.drawLine(QPointF(9, y), QPointF(20, y))
            p.setBrush(_fill(color))
            p.drawEllipse(QPointF(5, y), 1.2, 1.2)

    elif name == "book":
        path = QPainterPath()
        path.moveTo(4, 5)
        path.quadTo(8, 3.8, 12, 5.5)
        path.quadTo(16, 3.8, 20, 5)
        path.lineTo(20, 19)
        path.quadTo(16, 17.8, 12, 19.5)
        path.quadTo(8, 17.8, 4, 19)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(12, 5.5), QPointF(12, 19.5))

    elif name == "check":
        p.setPen(_pen(color, 2.4))
        p.drawLine(QPointF(5, 12.5), QPointF(10, 17.5))
        p.drawLine(QPointF(10, 17.5), QPointF(19, 7))

    elif name == "python":
        p.setPen(_pen(color, 2.0))
        p.drawLine(QPointF(9, 6), QPointF(4, 12))
        p.drawLine(QPointF(4, 12), QPointF(9, 18))
        p.drawLine(QPointF(15, 6), QPointF(20, 12))
        p.drawLine(QPointF(20, 12), QPointF(15, 18))
        p.drawLine(QPointF(13.5, 5), QPointF(10.5, 19))

    p.end()
    return pix


def make_icon(name: str, color: str = DEFAULT_COLOR, bg: str = "#25262b") -> QIcon:
    icon = QIcon()
    pix = _draw(name, color, bg)
    icon.addPixmap(pix)
    return icon


def app_icon() -> QIcon:
    """أيقونة التطبيق: مربع متدرج بأحرف ar."""
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        pix = QPixmap(size, size)
        pix.fill(Qt.GlobalColor.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        grad = QLinearGradient(0, 0, size, size)
        grad.setColorAt(0.0, QColor("#3b82f6"))
        grad.setColorAt(1.0, QColor("#8b5cf6"))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(grad))
        radius = size * 0.22
        p.drawRoundedRect(QRectF(0, 0, size, size), radius, radius)
        font = QFont("Segoe UI")
        font.setBold(True)
        font.setPixelSize(int(size * 0.46))
        p.setFont(font)
        p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(0, 0, size, size * 0.94), Qt.AlignmentFlag.AlignCenter, "ar")
        p.end()
        icon.addPixmap(pix)
    return icon
