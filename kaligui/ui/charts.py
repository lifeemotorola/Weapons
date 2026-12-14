"""Custom-painted visual components: radar sweep, radial gauges, donut, sparkline."""

from __future__ import annotations

import math
from typing import List, Sequence, Tuple

from PyQt5.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import (
    QBrush, QColor, QConicalGradient, QFont, QLinearGradient, QPainter,
    QPainterPath, QPen, QRadialGradient,
)
from PyQt5.QtWidgets import QLabel, QSizePolicy, QWidget

from ..icons import logo_pixmap, pixmap
from ..theme import Fonts, Palette


def _with_alpha(color: str, alpha: int) -> QColor:
    c = QColor(color)
    c.setAlpha(alpha)
    return c


class BrandLogo(QWidget):
    """Crisp gradient diamond logo."""

    def __init__(self, size: int = 36, parent=None) -> None:
        super().__init__(parent)
        self._size = size
        self.setFixedSize(size, size)

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.drawPixmap(0, 0, logo_pixmap(self._size, 2))
        p.end()


class RadarSweep(QWidget):
    """Animated radar display used as the dashboard hero visual."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setMinimumSize(250, 210)
        self._angle = 0.0
        self._dots: List[Tuple[float, float, float, str]] = [
            (0.42, -0.35, 5.2, Palette.ACCENT),
            (-0.55, 0.30, 4.0, Palette.BLUE),
            (0.30, 0.52, 3.4, Palette.MAGENTA),
            (-0.36, -0.48, 3.0, Palette.AMBER),
            (0.12, -0.62, 2.6, Palette.GREEN),
        ]
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.setInterval(33)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._timer.start()

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self._timer.stop()

    def _tick(self) -> None:
        self._angle = (self._angle + 1.6) % 360.0
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()
        side = min(w, h)
        cx, cy = w / 2.0, h / 2.0
        radius = side * 0.43

        # ambient glow behind the radar
        glow = QRadialGradient(cx, cy, radius * 1.7)
        glow.setColorAt(0.0, _with_alpha(Palette.ACCENT, 30))
        glow.setColorAt(0.55, _with_alpha(Palette.ACCENT_2, 16))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(QPointF(cx, cy), radius * 1.7, radius * 1.7)

        # concentric rings + cross hairs
        ring_pen = QPen(_with_alpha(Palette.ACCENT, 46))
        ring_pen.setWidthF(1.1)
        p.setBrush(Qt.NoBrush)
        for frac in (1.0, 0.72, 0.44):
            p.setPen(ring_pen)
            p.drawEllipse(QPointF(cx, cy), radius * frac, radius * frac)
        axis_pen = QPen(_with_alpha(Palette.ACCENT, 34))
        axis_pen.setWidthF(1.0)
        p.setPen(axis_pen)
        p.drawLine(QPointF(cx - radius, cy), QPointF(cx + radius, cy))
        p.drawLine(QPointF(cx, cy - radius), QPointF(cx, cy + radius))

        # rotating sweep wedge (conical gradient)
        sweep = QConicalGradient(cx, cy, -self._angle)
        sweep.setColorAt(0.0, _with_alpha(Palette.ACCENT, 120))
        sweep.setColorAt(0.14, _with_alpha(Palette.ACCENT, 26))
        sweep.setColorAt(0.26, QColor(0, 240, 200, 0))
        sweep.setColorAt(1.0, QColor(0, 240, 200, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(sweep))
        p.drawEllipse(QPointF(cx, cy), radius, radius)

        # leading edge line
        angle_rad = math.radians(-self._angle)
        ex = cx + math.cos(angle_rad) * radius
        ey = cy + math.sin(angle_rad) * radius
        edge_pen = QPen(_with_alpha(Palette.ACCENT, 220))
        edge_pen.setWidthF(1.8)
        p.setPen(edge_pen)
        p.drawLine(QPointF(cx, cy), QPointF(ex, ey))

        # illuminated blips
        for gx, gy, r, color in self._dots:
            bx, by = cx + gx * radius, cy + gy * radius
            p.setPen(Qt.NoPen)
            p.setBrush(_with_alpha(color, 48))
            p.drawEllipse(QPointF(bx, by), r * 3.2, r * 3.2)
            p.setBrush(QColor(color))
            p.drawEllipse(QPointF(bx, by), r, r)

        # core
        core = QRadialGradient(cx, cy, 12)
        core.setColorAt(0.0, QColor("#ffffff"))
        core.setColorAt(0.45, QColor(Palette.ACCENT))
        core.setColorAt(1.0, QColor(0, 240, 200, 0))
        p.setBrush(QBrush(core))
        p.drawEllipse(QPointF(cx, cy), 12, 12)
        p.end()


class RadialGauge(QWidget):
    """Ring gauge with a gradient arc and a centred value."""

    def __init__(self, value: float = 0.0, maximum: float = 1.0, color: str = Palette.ACCENT,
                 caption: str = "", parent=None) -> None:
        super().__init__(parent)
        self._value = value
        self._maximum = max(maximum, 0.0001)
        self._color = color
        self._caption = caption
        self.setMinimumSize(86, 86)

    def set_value(self, value: float, maximum: float = None, caption: str = None) -> None:
        self._value = max(0.0, value)
        if maximum is not None:
            self._maximum = max(maximum, 0.0001)
        if caption is not None:
            self._caption = caption
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height())
        cx, cy = self.width() / 2.0, self.height() / 2.0
        radius = side * 0.40
        thickness = max(6.0, side * 0.095)
        rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)

        # track
        track = QPen(QColor(Palette.SURFACE_3), thickness)
        track.setCapStyle(Qt.RoundCap)
        p.setPen(track)
        p.drawArc(rect, 225 * 16, -270 * 16)

        # value arc
        frac = min(1.0, max(0.0, self._value / self._maximum))
        if frac > 0.004:
            grad = QLinearGradient(cx - radius, cy - radius, cx + radius, cy + radius)
            grad.setColorAt(0.0, QColor(self._color))
            grad.setColorAt(1.0, QColor(Palette.ACCENT_2))
            arc = QPen(QBrush(grad), thickness)
            arc.setCapStyle(Qt.RoundCap)
            p.setPen(arc)
            p.drawArc(rect, 225 * 16, int(-270 * 16 * frac))

        # centre text
        p.setPen(QColor(Palette.TEXT))
        value_font = QFont(Fonts.ui(), max(11, int(side * 0.17)))
        value_font.setBold(True)
        p.setFont(value_font)
        p.drawText(QRectF(cx - radius, cy - radius * 0.62, radius * 2, radius * 1.24),
                   Qt.AlignCenter, self.text())

        if self._caption:
            cap_font = QFont(Fonts.ui(), max(7, int(side * 0.075)))
            cap_font.setLetterSpacing(QFont.AbsoluteSpacing, 1.0)
            p.setFont(cap_font)
            p.setPen(QColor(Palette.TEXT_MUTE))
            p.drawText(QRectF(cx - radius, cy + radius * 0.44, radius * 2, radius * 0.8),
                       Qt.AlignCenter, self._caption.upper())
        p.end()

    def text(self) -> str:
        return f"{int(round(self._value / self._maximum * 100))}%"


class DonutChart(QWidget):
    """Multi-segment donut chart with a legend list."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._segments: List[Tuple[str, float, str]] = []
        self.setMinimumSize(190, 190)

    def set_segments(self, segments: Sequence[Tuple[str, float, str]]) -> None:
        self._segments = [(label, max(0.0, float(value)), color) for label, value, color in segments]
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        legend_w = min(140, int(w * 0.5))
        chart_w = w - legend_w
        side = min(chart_w, h)
        cx, cy = chart_w / 2.0, h / 2.0
        radius = side * 0.40
        thickness = max(10.0, side * 0.14)
        rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)

        total = sum(value for _, value, _ in self._segments) or 1.0

        track = QPen(QColor(Palette.SURFACE_3), thickness)
        track.setCapStyle(Qt.FlatCap)
        p.setPen(track)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(rect)

        start = 90.0
        for _label, value, color in self._segments:
            span = 360.0 * value / total
            if span <= 0:
                continue
            pen = QPen(QColor(color), thickness)
            pen.setCapStyle(Qt.FlatCap)
            p.setPen(pen)
            p.drawArc(rect, int(start * 16), int(-span * 16))
            start -= span

        # centre total
        p.setPen(QColor(Palette.TEXT))
        vfont = QFont(Fonts.ui(), max(13, int(side * 0.2)))
        vfont.setBold(True)
        p.setFont(vfont)
        p.drawText(QRectF(cx - radius, cy - radius * 0.5, radius * 2, radius), Qt.AlignCenter, str(int(total)))
        cfont = QFont(Fonts.ui(), max(7, int(side * 0.08)))
        cfont.setLetterSpacing(QFont.AbsoluteSpacing, 1.0)
        p.setFont(cfont)
        p.setPen(QColor(Palette.TEXT_MUTE))
        p.drawText(QRectF(cx - radius, cy + radius * 0.05, radius * 2, radius * 0.7),
                   Qt.AlignCenter, "TOOLS")

        # legend
        lx = chart_w + 6
        row_h = 22
        top = (h - row_h * len(self._segments)) / 2.0
        lfont = QFont(Fonts.ui(), 9)
        p.setFont(lfont)
        for index, (label, value, color) in enumerate(self._segments):
            y = top + index * row_h
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(color))
            p.drawRoundedRect(QRectF(lx, y + 5, 9, 9), 2.5, 2.5)
            p.setPen(QColor(Palette.TEXT_DIM))
            p.drawText(QRectF(lx + 15, y, legend_w - 44, row_h), Qt.AlignVCenter | Qt.AlignLeft, label)
            p.setPen(QColor(Palette.TEXT))
            p.drawText(QRectF(lx + legend_w - 40, y, 36, row_h), Qt.AlignVCenter | Qt.AlignRight, str(int(value)))
        p.end()


class Sparkline(QWidget):
    """Compact filled sparkline for activity metrics."""

    def __init__(self, values: Sequence[float] = (), color: str = Palette.ACCENT, parent=None) -> None:
        super().__init__(parent)
        self._values = list(values) or [0.0]
        self._color = color
        self.setMinimumHeight(30)

    def set_values(self, values: Sequence[float]) -> None:
        self._values = list(values) or [0.0]
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        pad = 3.0
        values = self._values
        vmax = max(values) or 1.0
        vmin = min(values)
        span = (vmax - vmin) or 1.0
        step = (w - pad * 2) / max(1, len(values) - 1)

        points = []
        for i, v in enumerate(values):
            x = pad + i * step
            y = h - pad - ((v - vmin) / span) * (h - pad * 2 - 4)
            points.append(QPointF(x, y))

        line_path = QPainterPath(points[0])
        for pt in points[1:]:
            line_path.lineTo(pt)

        fill_path = QPainterPath(line_path)
        fill_path.lineTo(QPointF(points[-1].x(), h))
        fill_path.lineTo(QPointF(points[0].x(), h))
        fill_path.closeSubpath()

        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, _with_alpha(self._color, 90))
        grad.setColorAt(1.0, _with_alpha(self._color, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(grad))
        p.drawPath(fill_path)

        pen = QPen(QColor(self._color), 2.0)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(line_path)

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self._color))
        p.drawEllipse(points[-1], 3.0, 3.0)
        p.end()


class ActivityBars(QWidget):
    """Animated equalizer-style bars — decorative "system pulse"."""

    def __init__(self, bars: int = 22, color: str = Palette.ACCENT, parent=None) -> None:
        super().__init__(parent)
        self._bars = bars
        self._color = color
        self._phase = 0.0
        self._seed = [((i * 37) % 19) / 19.0 for i in range(bars)]
        self.setMinimumHeight(34)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.setInterval(60)

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._timer.start()

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self._timer.stop()

    def _tick(self) -> None:
        self._phase += 0.11
        self.update()

    def set_levels(self, levels) -> None:
        """Set bar intensities (any length; resampled to the bar count)."""
        levels = [max(0.0, min(1.0, float(v))) for v in levels] or [0.0]
        if len(levels) == self._bars:
            self._seed = levels
        else:
            # nearest-neighbour resample to exactly _bars entries
            count = self._bars
            self._seed = [levels[min(len(levels) - 1, int(i * len(levels) / count))] for i in range(count)]
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        n = self._bars
        gap = 3.0
        bar_w = max(2.0, (w - gap * (n - 1)) / n)
        p.setPen(Qt.NoPen)
        seed = self._seed or [0.0]
        for i in range(n):
            base = seed[i % len(seed)]
            level = 0.28 + 0.32 * base + 0.40 * abs(math.sin(self._phase + i * 0.55 + base * 3.0))
            level = min(1.0, level)
            bh = max(3.0, h * level)
            x = i * (bar_w + gap)
            y = h - bh
            grad = QLinearGradient(0, y, 0, h)
            grad.setColorAt(0.0, _with_alpha(self._color, 230))
            grad.setColorAt(1.0, _with_alpha(self._color_alt(), 40))
            p.setBrush(QBrush(grad))
            p.drawRoundedRect(QRectF(x, y, bar_w, bh), 2.0, 2.0)
        p.end()

    def _color_alt(self) -> str:
        return Palette.ACCENT_2


class IconTile(QWidget):
    """Large clickable action tile with an icon chip, title and hint."""

    clicked = pyqtSignal()

    def __init__(self, icon_name: str, title: str, hint: str, accent: str = Palette.ACCENT, parent=None) -> None:
        super().__init__(parent)
        self._icon_name = icon_name
        self._title = title
        self._hint = hint
        self._accent = accent
        self._hover = False
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(62)
        self.setAttribute(Qt.WA_Hover, True)

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton and self.rect().contains(event.pos()):
            self.clicked.emit()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        r = self.rect().adjusted(1, 1, -1, -1)

        bg = QColor(Palette.SURFACE_2 if self._hover else Palette.SURFACE)
        border = QColor(self._accent if self._hover else Palette.BORDER_HI)
        if self._hover:
            border.setAlpha(190)
        p.setPen(QPen(border, 1.2))
        p.setBrush(bg)
        p.drawRoundedRect(r, 11, 11)

        # icon chip
        chip = QRectF(12, (h - 38) / 2.0, 38, 38)
        chip_grad = QLinearGradient(chip.topLeft(), chip.bottomRight())
        c1 = QColor(self._accent)
        c1.setAlpha(52 if self._hover else 36)
        c2 = QColor(self._accent)
        c2.setAlpha(16)
        chip_grad.setColorAt(0.0, c1)
        chip_grad.setColorAt(1.0, c2)
        p.setPen(QPen(_with_alpha(self._accent, 120 if self._hover else 70), 1.0))
        p.setBrush(QBrush(chip_grad))
        p.drawRoundedRect(chip, 10, 10)

        pm = pixmap(self._icon_name, self._accent, 20, 2, 2.0)
        p.drawPixmap(int(chip.x() + 9), int(chip.y() + 9), pm)

        # texts (auto-shrink to fit the tile width)
        tx = chip.right() + 13
        avail = max(30.0, w - tx - 24)
        title_size = 11
        title_font = QFont(Fonts.ui(), title_size)
        title_font.setBold(True)
        from PyQt5.QtGui import QFontMetricsF

        while title_size > 8 and QFontMetricsF(title_font).horizontalAdvance(self._title) > avail:
            title_size -= 1
            title_font = QFont(Fonts.ui(), title_size)
            title_font.setBold(True)
        p.setFont(title_font)
        p.setPen(QColor(Palette.TEXT if self._hover else "#cfdcf5"))
        p.drawText(QRectF(tx, h / 2.0 - 17, avail, 18), Qt.AlignVCenter | Qt.AlignLeft, self._title)

        hint_size = 8
        hint_font = QFont(Fonts.ui(), hint_size)
        while hint_size > 7 and QFontMetricsF(hint_font).horizontalAdvance(self._hint) > avail:
            hint_size -= 1
            hint_font = QFont(Fonts.ui(), hint_size)
        p.setFont(hint_font)
        p.setPen(QColor(Palette.TEXT_MUTE))
        p.drawText(QRectF(tx, h / 2.0 + 1, avail, 16), Qt.AlignVCenter | Qt.AlignLeft, self._hint)

        # chevron on hover
        if self._hover:
            pm2 = pixmap("chevron_right", self._accent, 14, 2, 2.2)
            p.drawPixmap(int(w - 26), int(h / 2.0 - 7), pm2)
        p.end()


class Pill(QLabel):
    """Tiny rounded tag."""

    def __init__(self, text: str, color: str = Palette.BLUE, parent=None) -> None:
        super().__init__(text, parent)
        c = QColor(color)
        self.setStyleSheet(
            f"color: {color};"
            f"border: 1px solid rgba({c.red()},{c.green()},{c.blue()},110);"
            f"border-radius: 9px; padding: 2px 10px;"
            "font-size: 9px; font-weight: 800; letter-spacing: 1px;"
            "background: rgba({},{},{},26);".format(c.red(), c.green(), c.blue())
        )
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
