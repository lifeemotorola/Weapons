"""Prime icon set — extends the shared vector icon engine with new glyphs.

Uses the same 24×24 grid / 2× DPR rendering approach as kali-forge so the two
apps look like siblings, while each app carries its own brand mark.
"""

from __future__ import annotations

from typing import Dict

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import (
    QBrush, QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPixmap,
)

from kaligui import icons as base
from kaligui.icons import _line, _poly, _rrect


# ---------------------------------------------------------------------------
# Prime glyphs (24×24 design grid)
# ---------------------------------------------------------------------------

def _icon_graph(p: QPainter) -> None:
    # network graph nodes
    nodes = [(5, 6), (19, 6), (12, 12), (5, 18), (19, 18)]
    edges = [(0, 2), (1, 2), (2, 3), (2, 4), (0, 3), (1, 4)]
    for a, b in edges:
        _line(p, nodes[a][0], nodes[a][1], nodes[b][0], nodes[b][1])
    p.setBrush(p.pen().color())
    for x, y in nodes:
        p.drawEllipse(QPointF(x, y), 2.3, 2.3)


def _icon_findings(p: QPainter) -> None:
    # shield with alert mark
    path = QPainterPath()
    path.moveTo(12, 2.8)
    path.lineTo(20, 5.6)
    path.lineTo(20, 11.2)
    path.cubicTo(20, 16.4, 16.6, 20.0, 12, 21.4)
    path.cubicTo(7.4, 20.0, 4, 16.4, 4, 11.2)
    path.lineTo(4, 5.6)
    path.closeSubpath()
    p.drawPath(path)
    _line(p, 12, 8.0, 12, 12.8)
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(12, 15.6), 1.1, 1.1)


def _icon_crypto(p: QPainter) -> None:
    # key with tag: circle + shaft + teeth
    p.drawEllipse(QPointF(7.6, 12), 4.4, 4.4)
    _line(p, 11.4, 12, 21.0, 12)
    _line(p, 17.2, 12, 17.2, 15.6)
    _line(p, 20.2, 12, 20.2, 14.4)
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(7.6, 12), 1.4, 1.4)


def _icon_pipeline(p: QPainter) -> None:
    # three stage nodes connected with arrows
    for x in (4.0, 10.4, 16.8):
        _rrect(p, x, 8.6, 5.4, 6.8, 1.8)
    _line(p, 9.2, 12.0, 10.6, 12.0)
    _line(p, 15.6, 12.0, 17.0, 12.0)
    p.setBrush(p.pen().color())
    for x in (4.0, 10.4, 16.8):
        p.drawEllipse(QPointF(x + 2.7, 12.0), 1.0, 1.0)


def _icon_monitor(p: QPainter) -> None:
    # pulse line inside a frame
    _rrect(p, 2.8, 4.6, 18.4, 12.8, 2.2)
    _poly(p, ((5.6, 11.2), (8.6, 11.2), (10.4, 7.6), (12.6, 14.8), (14.4, 11.2), (18.4, 11.2)), close=False)
    _line(p, 8.4, 20.2, 15.6, 20.2)
    _line(p, 12, 17.4, 12, 20.2)


def _icon_report(p: QPainter) -> None:
    # document with bar chart
    path = QPainterPath()
    path.moveTo(5.0, 3.2)
    path.lineTo(14.2, 3.2)
    path.lineTo(19.2, 8.2)
    path.lineTo(19.2, 20.8)
    path.lineTo(5.0, 20.8)
    path.closeSubpath()
    p.drawPath(path)
    _poly(p, ((14.2, 3.2), (14.2, 8.2), (19.2, 8.2)), close=False)
    _line(p, 8.4, 17.2, 8.4, 14.2)
    _line(p, 11.6, 17.2, 11.6, 11.6)
    _line(p, 14.8, 17.2, 14.8, 13.0)


def _icon_ops(p: QPainter) -> None:
    # operations: hexagon with command prompt chevron
    _poly(p, ((12, 2.6), (20.4, 7.4), (20.4, 16.6), (12, 21.4), (3.6, 16.6), (3.6, 7.4)))
    _poly(p, ((8.2, 9.4), (11.4, 12.0), (8.2, 14.6)), close=False)
    _line(p, 12.8, 14.8, 16.2, 14.8)


def _icon_engagement(p: QPainter) -> None:
    # briefcase
    _rrect(p, 3.0, 7.2, 18.0, 13.0, 2.6)
    path = QPainterPath()
    path.moveTo(8.6, 7.2)
    path.lineTo(8.6, 5.4)
    path.cubicTo(8.6, 4.4, 9.4, 3.6, 10.4, 3.6)
    path.lineTo(13.6, 3.6)
    path.cubicTo(14.6, 3.6, 15.4, 4.4, 15.4, 5.4)
    path.lineTo(15.4, 7.2)
    p.drawPath(path)
    _line(p, 3.0, 12.4, 21.0, 12.4)
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(12.0, 12.4), 1.3, 1.3)


def _icon_flow(p: QPainter) -> None:
    # branching workflow
    _line(p, 6.0, 5.0, 6.0, 19.0)
    _line(p, 6.0, 12.0, 13.0, 12.0)
    _line(p, 13.0, 12.0, 13.0, 6.6)
    _line(p, 13.0, 12.0, 13.0, 17.4)
    p.setBrush(p.pen().color())
    for x, y in ((6.0, 4.6), (13.0, 6.2), (13.0, 17.8), (6.0, 19.4)):
        p.drawEllipse(QPointF(x, y), 2.0, 2.0)


def _icon_clock_badge(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 12), 8.8, 8.8)
    _poly(p, ((12, 6.8), (12, 12.2), (15.8, 14.4)), close=False)


PRIME_ICONS: Dict[str, callable] = {
    "graph": _icon_graph,
    "findings": _icon_findings,
    "crypto": _icon_crypto,
    "pipeline": _icon_pipeline,
    "monitor": _icon_monitor,
    "report": _icon_report,
    "ops": _icon_ops,
    "engagement": _icon_engagement,
    "flow": _icon_flow,
}

base.register_drawers(PRIME_ICONS)


# ---------------------------------------------------------------------------
# Public helpers (delegate to the shared engine)
# ---------------------------------------------------------------------------

def pixmap(name: str, color: str = "#eaf1ff", size: int = 20, dpr: int = 2, weight: float = 1.9) -> QPixmap:
    return base.pixmap(name, color, size, dpr, weight)


def icon(name: str, color: str = "#eaf1ff", size: int = 20, active_color: str = "", weight: float = 1.9) -> QIcon:
    return base.icon(name, color, size, active_color, weight)


def logo_pixmap(size: int = 40, dpr: int = 2) -> QPixmap:
    """Prime brand mark: hexagon prism with an electric core."""
    px = size * dpr
    pixmap = QPixmap(px, px)
    pixmap.fill(Qt.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.scale(px / 48.0, px / 48.0)

    grad = QLinearGradient(4, 4, 44, 44)
    grad.setColorAt(0.0, QColor("#00d9ff"))
    grad.setColorAt(0.55, QColor("#4f7cff"))
    grad.setColorAt(1.0, QColor("#a855f7"))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(grad))
    outer = QPainterPath()
    outer.moveTo(24, 2.0)
    outer.lineTo(43.0, 13.0)
    outer.lineTo(43.0, 35.0)
    outer.lineTo(24, 46.0)
    outer.lineTo(5.0, 35.0)
    outer.lineTo(5.0, 13.0)
    outer.closeSubpath()
    p.drawPath(outer)

    p.setBrush(QColor("#050816"))
    inner = QPainterPath()
    inner.moveTo(24, 9.4)
    inner.lineTo(36.8, 16.6)
    inner.lineTo(36.8, 31.4)
    inner.lineTo(24, 38.6)
    inner.lineTo(11.2, 31.4)
    inner.lineTo(11.2, 16.6)
    inner.closeSubpath()
    p.drawPath(inner)

    core = QLinearGradient(16, 16, 32, 32)
    core.setColorAt(0.0, QColor("#7ef0ff"))
    core.setColorAt(1.0, QColor("#b08cff"))
    p.setBrush(QBrush(core))
    p.drawEllipse(QPointF(24, 24), 6.2, 6.2)
    p.setBrush(QColor("#ffffff"))
    p.drawEllipse(QPointF(24, 24), 2.0, 2.0)
    p.end()
    pixmap.setDevicePixelRatio(dpr)
    return pixmap


def app_icon() -> QIcon:
    qicon = QIcon()
    for size in (16, 24, 32, 48, 64, 128):
        qicon.addPixmap(logo_pixmap(size // 2 if size >= 32 else size, 2))
    return qicon
