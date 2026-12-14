"""Custom-painted visuals for Kali Forge Prime."""

from __future__ import annotations

import math
from typing import Dict, List, Sequence, Tuple

from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import (
    QBrush, QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath,
    QPen, QRadialGradient,
)
from PyQt5.QtWidgets import QWidget

from ..theme import Fonts, Palette

SEVERITIES = ["critical", "high", "medium", "low", "info"]


def _alpha(color: str, a: int) -> QColor:
    c = QColor(color)
    c.setAlpha(a)
    return c


class ScoreRing(QWidget):
    """Exposure score ring — 0 (calm) to 100 (critical exposure)."""

    def __init__(self, score: int = 0, parent=None) -> None:
        super().__init__(parent)
        self._score = max(0, min(100, int(score)))
        self.setMinimumSize(200, 200)

    def set_score(self, score: int) -> None:
        score = max(0, min(100, int(score)))
        if score != self._score:
            self._score = score
            self.update()

    def score_color(self) -> str:
        if self._score >= 70:
            return Palette.SEVERITY["critical"]
        if self._score >= 40:
            return Palette.SEVERITY["high"]
        if self._score >= 15:
            return Palette.SEVERITY["medium"]
        if self._score > 0:
            return Palette.SEVERITY["low"]
        return Palette.GREEN

    def grade(self) -> str:
        if self._score >= 70:
            return "CRITICAL EXPOSURE"
        if self._score >= 40:
            return "ELEVATED"
        if self._score >= 15:
            return "MODERATE"
        if self._score > 0:
            return "LOW"
        return "CLEAN"

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height())
        cx, cy = self.width() / 2.0, self.height() / 2.0
        radius = side * 0.38
        thickness = max(10.0, side * 0.10)
        rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
        color = self.score_color()

        # ambient glow
        glow = QRadialGradient(cx, cy, radius * 1.9)
        glow.setColorAt(0.0, _alpha(color, 42))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(QPointF(cx, cy), radius * 1.9, radius * 1.9)

        # track
        track = QPen(QColor(Palette.SURFACE_3), thickness)
        track.setCapStyle(Qt.RoundCap)
        p.setPen(track)
        p.setBrush(Qt.NoBrush)
        p.drawArc(rect, -90 * 16, 360 * 16)

        # tick marks
        tick_pen = QPen(_alpha(Palette.TEXT_MUTE, 90), 1.2)
        p.setPen(tick_pen)
        for i in range(60):
            ang = math.radians(i * 6 - 90)
            r1 = radius + thickness * 0.72
            r2 = r1 + (4.0 if i % 5 == 0 else 2.0)
            p.drawLine(
                QPointF(cx + math.cos(ang) * r1, cy + math.sin(ang) * r1),
                QPointF(cx + math.cos(ang) * r2, cy + math.sin(ang) * r2),
            )

        # value arc
        frac = self._score / 100.0
        if frac > 0.002:
            grad = QLinearGradient(cx - radius, cy - radius, cx + radius, cy + radius)
            grad.setColorAt(0.0, QColor(Palette.ACCENT))
            grad.setColorAt(1.0, QColor(color))
            arc = QPen(QBrush(grad), thickness)
            arc.setCapStyle(Qt.RoundCap)
            p.setPen(arc)
            p.drawArc(rect, 90 * 16, int(-360 * 16 * frac))

        # number
        p.setPen(QColor(Palette.TEXT))
        cap = QFont(Fonts.ui(), max(7, int(side * 0.048)))
        cap.setLetterSpacing(QFont.AbsoluteSpacing, 1.2)
        p.setFont(cap)
        p.setPen(QColor(Palette.TEXT_MUTE))
        p.drawText(QRectF(cx - radius, cy - radius * 0.60, radius * 2, radius * 0.32),
                   Qt.AlignCenter, "SCORE / 100")
        vf = QFont(Fonts.ui(), max(20, int(side * 0.21)))
        vf.setBold(True)
        p.setFont(vf)
        p.setPen(QColor(Palette.TEXT))
        p.drawText(QRectF(cx - radius, cy - radius * 0.34, radius * 2, radius * 0.86),
                   Qt.AlignCenter, str(self._score))
        sf = QFont(Fonts.mono(), max(8, int(side * 0.068)))
        sf.setBold(True)
        p.setFont(sf)
        p.setPen(QColor(color))
        p.drawText(QRectF(cx - radius, cy + radius * 0.40, radius * 2, radius * 0.34),
                   Qt.AlignCenter, self.grade())
        p.end()


class SeverityBars(QWidget):
    """Five horizontal severity lanes sized against the largest count."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._counts: Dict[str, int] = {s: 0 for s in SEVERITIES}
        self.setMinimumHeight(144)
        self.setMaximumHeight(160)

    def set_counts(self, counts: Dict[str, int]) -> None:
        self._counts = {s: int(counts.get(s, 0)) for s in SEVERITIES}
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        h = self.height()
        lane_h = h / len(SEVERITIES)
        vmax = max(self._counts.values()) or 1
        label_font = QFont(Fonts.ui(), 9)
        label_font.setBold(True)
        p.setFont(label_font)
        num_font = QFont(Fonts.mono(), 9)
        num_font.setBold(True)
        label_w = 78.0
        count_w = 34.0
        bar_x = label_w
        bar_w = max(20.0, w - label_w - count_w - 8)
        for i, sev in enumerate(SEVERITIES):
            y = i * lane_h
            count = self._counts[sev]
            color = Palette.SEVERITY[sev]
            p.setFont(label_font)
            p.setPen(QColor(color if count else Palette.TEXT_MUTE))
            p.drawText(QRectF(0, y, label_w - 10, lane_h), Qt.AlignVCenter | Qt.AlignLeft, sev.upper())
            # track
            track = QRectF(bar_x, y + lane_h / 2 - 5, bar_w, 10)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(Palette.SURFACE_3))
            p.drawRoundedRect(track, 5, 5)
            # fill
            frac = count / vmax if count else 0.0
            if frac > 0:
                fill_w = max(10.0, track.width() * frac)
                fill = QRectF(track.x(), track.y(), fill_w, track.height())
                grad = QLinearGradient(fill.topLeft(), fill.topRight())
                grad.setColorAt(0.0, _alpha(color, 150))
                grad.setColorAt(1.0, QColor(color))
                p.setBrush(QBrush(grad))
                p.drawRoundedRect(fill, 5, 5)
                glow = QRadialGradient(fill.right(), fill.center().y(), fill.height() * 1.6)
                glow.setColorAt(0.0, _alpha(color, 90))
                glow.setColorAt(1.0, QColor(0, 0, 0, 0))
                p.setBrush(QBrush(glow))
                p.drawEllipse(QPointF(fill.right(), fill.center().y()), fill.height() * 1.6, fill.height() * 1.6)
            p.setFont(num_font)
            p.setPen(QColor(Palette.TEXT if count else Palette.TEXT_MUTE))
            p.drawText(QRectF(w - count_w, y, count_w, lane_h), Qt.AlignVCenter | Qt.AlignRight, str(count))
        p.end()


class Sparkline(QWidget):
    """Filled sparkline for a time series."""

    def __init__(self, values: Sequence[float] = (), color: str = Palette.ACCENT, parent=None) -> None:
        super().__init__(parent)
        self._values = list(values) or [0.0]
        self._color = color
        self.setMinimumHeight(44)

    def set_values(self, values: Sequence[float], color: str = "") -> None:
        self._values = list(values) or [0.0]
        if color:
            self._color = color
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        pad = 4.0
        values = self._values
        vmax = max(values) or 1.0
        vmin = min(0.0, min(values))
        span = (vmax - vmin) or 1.0
        step = (w - pad * 2) / max(1, len(values) - 1)
        points = []
        for i, v in enumerate(values):
            x = pad + i * step
            y = h - pad - ((v - vmin) / span) * (h - pad * 2 - 6)
            points.append(QPointF(x, y))
        if len(points) == 1:
            points.append(QPointF(w - pad, points[0].y()))
        line = QPainterPath(points[0])
        for pt in points[1:]:
            line.lineTo(pt)
        area = QPainterPath(line)
        area.lineTo(QPointF(points[-1].x(), h))
        area.lineTo(QPointF(points[0].x(), h))
        area.closeSubpath()
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, _alpha(self._color, 110))
        grad.setColorAt(1.0, _alpha(self._color, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(grad))
        p.drawPath(area)
        pen = QPen(QColor(self._color), 2.0)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawPath(line)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(self._color))
        p.drawEllipse(points[-1], 3.0, 3.0)
        p.end()


class AssetGraph(QWidget):
    """Hub-and-spoke map of the workspace: hub → assets → findings."""

    clicked = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._assets: List[Tuple[str, int, int]] = []   # host, open ports, finding count (weighted)
        self._hover = -1
        self._nodes: List[Tuple[float, float, str]] = []
        self.setMinimumHeight(300)
        self.setMouseTracking(True)

    def set_data(self, assets, findings) -> None:
        sev_weight = {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}
        by_host: Dict[str, int] = {}
        for f in findings:
            if f.target:
                by_host[f.target] = by_host.get(f.target, 0) + sev_weight.get(f.severity, 1)
        entries = []
        for host, asset in sorted(assets.items()):
            entries.append((host, len(asset.ports), by_host.get(host, 0)))
        self._assets = entries[:26]
        self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        idx = -1
        for i, (x, y, _host) in enumerate(self._nodes):
            if math.hypot(event.pos().x() - x, event.pos().y() - y) <= 16:
                idx = i
                break
        if idx != self._hover:
            self._hover = idx
            self.setCursor(Qt.PointingHandCursor if idx >= 0 else Qt.ArrowCursor)
            self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = -1
        self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton and 0 <= self._hover < len(self._nodes):
            self.clicked.emit(self._nodes[self._hover][2])

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        rmax = min(w, h) * 0.33
        self._nodes = []

        # background rings
        ring_pen = QPen(_alpha(Palette.ACCENT, 26))
        ring_pen.setWidthF(1.0)
        p.setPen(ring_pen)
        p.setBrush(Qt.NoBrush)
        for frac in (0.45, 0.75, 1.0):
            p.drawEllipse(QPointF(cx, cy), rmax * frac, rmax * frac)

        glow = QRadialGradient(cx, cy, rmax * 1.5)
        glow.setColorAt(0.0, _alpha(Palette.ACCENT, 26))
        glow.setColorAt(0.55, _alpha(Palette.ACCENT_2, 14))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(QPointF(cx, cy), rmax * 1.5, rmax * 1.5)

        # edges
        count = len(self._assets)
        for i, (host, ports, risk) in enumerate(self._assets):
            angle = -math.pi / 2 + (2 * math.pi * i / max(1, count))
            radius = rmax * (1.0 if risk >= 3 else 0.8 if risk >= 1 else 0.62)
            nx = cx + math.cos(angle) * radius
            ny = cy + math.sin(angle) * radius
            self._nodes.append((nx, ny, host))
            color = (Palette.SEVERITY["high"] if risk >= 3 else
                     Palette.SEVERITY["medium"] if risk >= 1 else Palette.ACCENT)
            edge = QPen(_alpha(color, 140 if i == self._hover else 70))
            edge.setWidthF(1.8 if i == self._hover else 1.1)
            p.setPen(edge)
            p.drawLine(QPointF(cx, cy), QPointF(nx, ny))

        if not self._assets:
            # clean empty state: no hub, just rings + prompt
            p.setPen(QColor(Palette.TEXT_MUTE))
            f = QFont(Fonts.ui(), 10)
            p.setFont(f)
            p.drawText(self.rect(), Qt.AlignCenter, "No assets yet — run the Auto-Recon pipeline to populate the map")
            p.end()
            return

        # hub
        hub_r = 26.0
        hub_grad = QRadialGradient(cx - 6, cy - 8, hub_r * 1.6)
        hub_grad.setColorAt(0.0, QColor("#4ee6ff"))
        hub_grad.setColorAt(0.6, QColor(Palette.ACCENT))
        hub_grad.setColorAt(1.0, QColor(Palette.ACCENT_2))
        p.setPen(QPen(_alpha(Palette.ACCENT, 200), 1.4))
        p.setBrush(QBrush(hub_grad))
        p.drawEllipse(QPointF(cx, cy), hub_r, hub_r)
        p.setPen(QColor("#03131a"))
        hf = QFont(Fonts.mono(), 9)
        hf.setBold(True)
        p.setFont(hf)
        p.drawText(QRectF(cx - hub_r, cy - hub_r, hub_r * 2, hub_r * 2), Qt.AlignCenter,
                   str(count))

        # nodes
        label_font = QFont(Fonts.mono(), 8)
        p.setFont(label_font)
        for i, ((nx, ny, host), (_h, ports, risk)) in enumerate(zip(self._nodes, self._assets)):
            color = (Palette.SEVERITY["high"] if risk >= 3 else
                     Palette.SEVERITY["medium"] if risk >= 1 else Palette.ACCENT)
            r = 12.0 if i == self._hover else 9.0
            p.setPen(Qt.NoPen)
            p.setBrush(_alpha(color, 46))
            p.drawEllipse(QPointF(nx, ny), r * 2.0, r * 2.0)
            p.setPen(QPen(_alpha(color, 220), 1.4))
            p.setBrush(QColor(Palette.SURFACE_2))
            p.drawEllipse(QPointF(nx, ny), r, r)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(color))
            p.drawEllipse(QPointF(nx, ny), r * 0.42, r * 0.42)
            # label
            label = host if len(host) <= 22 else host[:20] + "…"
            p.setPen(QColor(Palette.TEXT if i == self._hover else Palette.TEXT_DIM))
            fm = QFontMetricsF(label_font)
            tw = fm.horizontalAdvance(label)
            lx = min(max(4.0, nx - tw / 2), w - tw - 4)
            ly = ny + r + 4
            if ly > h - 12:
                ly = ny - r - 16
            p.drawText(QRectF(lx, ly, tw + 4, 14), Qt.AlignCenter, label)

        p.end()


class DonutStat(QWidget):
    """Compact donut used for status breakdowns (findings triage)."""

    def __init__(self, segments: Sequence[Tuple[str, float, str]] = (), total_label: str = "",
                 parent=None) -> None:
        super().__init__(parent)
        self._segments = list(segments)
        self._total_label = total_label
        self.setMinimumSize(150, 150)

    def set_segments(self, segments: Sequence[Tuple[str, float, str]], total_label: str = "") -> None:
        self._segments = list(segments)
        if total_label:
            self._total_label = total_label
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        side = min(self.width(), self.height())
        cx, cy = self.width() / 2.0, self.height() / 2.0
        radius = side * 0.36
        thickness = max(10.0, side * 0.13)
        rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)
        total = sum(v for _, v, _ in self._segments) or 1.0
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
        p.setPen(QColor(Palette.TEXT))
        vf = QFont(Fonts.ui(), max(14, int(side * 0.16)))
        vf.setBold(True)
        p.setFont(vf)
        p.drawText(QRectF(cx - radius, cy - radius * 0.58, radius * 2, radius * 0.95),
                   Qt.AlignCenter, str(int(sum(v for _, v, _ in self._segments))))
        if self._total_label:
            cf = QFont(Fonts.ui(), max(7, int(side * 0.058)))
            cf.setLetterSpacing(QFont.AbsoluteSpacing, 1.0)
            p.setFont(cf)
            p.setPen(QColor(Palette.TEXT_MUTE))
            p.drawText(QRectF(cx - radius, cy + radius * 0.34, radius * 2, radius * 0.42),
                       Qt.AlignCenter, self._total_label.upper())
        p.end()
