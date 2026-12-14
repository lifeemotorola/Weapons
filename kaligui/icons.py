"""Programmatic vector icon engine for Kali Forge.

Every icon is drawn at runtime with QPainter on a 24×24 design grid and rendered
at 2× device pixel ratio so it stays razor-sharp on HiDPI displays. No binary
image assets are shipped or needed, and icon colours can be re-tinted freely
(e.g. dim → accent for the active navigation item).
"""

from __future__ import annotations

from functools import lru_cache
from typing import Dict, Tuple

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import (
    QBrush, QColor, QConicalGradient, QIcon, QLinearGradient, QPainter,
    QPainterPath, QPen, QPixmap, QPolygonF,
)

_GRID = 24.0


# ---------------------------------------------------------------------------
# Low-level drawing helpers
# ---------------------------------------------------------------------------

def _pen(color: QColor, width: float = 1.9, alpha: int = 255) -> QPen:
    c = QColor(color)
    c.setAlpha(alpha)
    pen = QPen(c)
    pen.setWidthF(width)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _line(p: QPainter, x1, y1, x2, y2) -> None:
    p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def _rrect(p: QPainter, x, y, w, h, r) -> None:
    p.drawRoundedRect(QRectF(x, y, w, h), r, r)


def _poly(p: QPainter, points, close=True) -> None:
    poly = QPolygonF([QPointF(x, y) for x, y in points])
    if close:
        p.drawPolygon(poly)
    else:
        p.drawPolyline(poly)


# ---------------------------------------------------------------------------
# Individual glyphs (drawn inside a 24×24 box)
# ---------------------------------------------------------------------------

def _icon_dashboard(p: QPainter) -> None:
    for x, y in ((3.5, 3.5), (13.5, 3.5), (3.5, 13.5)):
        _rrect(p, x, y, 7, 7, 2)
    p.setBrush(p.pen().color())
    _rrect(p, 13.5, 13.5, 7, 7, 2)


def _icon_scan(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 12), 9, 9)
    p.drawEllipse(QPointF(12, 12), 5, 5)
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(12, 12), 1.6, 1.6)
    p.setBrush(Qt.NoBrush)
    _line(p, 12, 12, 19, 7)
    p.drawEllipse(QPointF(17.2, 8.6), 1.4, 1.4)


def _icon_dns(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 12), 9, 9)
    _line(p, 3, 12, 21, 12)
    p.drawEllipse(QPointF(12, 12), 4.2, 9)
    _line(p, 7.4, 6.2, 16.6, 6.2)
    _line(p, 7.4, 17.8, 16.6, 17.8)


def _icon_tls(p: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(12, 2.8)
    path.lineTo(20, 5.6)
    path.lineTo(20, 11.2)
    path.cubicTo(20, 16.4, 16.6, 20.0, 12, 21.4)
    path.cubicTo(7.4, 20.0, 4, 16.4, 4, 11.2)
    path.lineTo(4, 5.6)
    path.closeSubpath()
    p.drawPath(path)
    _poly(p, ((8.2, 11.8), (11.0, 14.6), (16.0, 9.2)), close=False)


def _icon_headers(p: QPainter) -> None:
    _rrect(p, 3.5, 4.0, 17, 4.4, 1.6)
    _rrect(p, 3.5, 9.8, 17, 4.4, 1.6)
    _rrect(p, 3.5, 15.6, 17, 4.4, 1.6)
    p.setBrush(p.pen().color())
    for y in (6.2, 12.0, 17.8):
        p.drawEllipse(QPointF(7.0, y), 1.0, 1.0)


def _icon_subdomains(p: QPainter) -> None:
    top = QPointF(12, 4.5)
    left = QPointF(5, 18)
    right = QPointF(19, 18)
    mid = QPointF(12, 12)
    _line(p, top.x(), top.y(), mid.x(), mid.y())
    _line(p, mid.x(), mid.y(), left.x(), left.y())
    _line(p, mid.x(), mid.y(), right.x(), right.y())
    p.setBrush(p.pen().color())
    for pt in (top, left, right, mid):
        p.drawEllipse(pt, 2.1, 2.1)


def _icon_passwords(p: QPainter) -> None:
    p.drawEllipse(QPointF(7.5, 15.5), 4.2, 4.2)
    _line(p, 10.4, 12.6, 20.2, 2.8)
    _line(p, 16.4, 6.6, 19.0, 9.2)
    _line(p, 13.4, 9.6, 15.6, 11.8)


def _icon_nmap(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 12), 8.4, 8.4)
    for x1, y1, x2, y2 in (
        (12, 1.6, 12, 5.2), (12, 18.8, 12, 22.4),
        (1.6, 12, 5.2, 12), (18.8, 12, 22.4, 12),
    ):
        _line(p, x1, y1, x2, y2)
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(12, 12), 2.2, 2.2)


def _icon_whois(p: QPainter) -> None:
    _rrect(p, 4.2, 3.2, 12.4, 15.4, 2.2)
    _line(p, 7.6, 7.4, 13.2, 7.4)
    _line(p, 7.6, 10.8, 11.6, 10.8)
    p.drawEllipse(QPointF(16.2, 15.8), 4.0, 4.0)
    _line(p, 19.1, 18.7, 21.6, 21.2)


def _icon_theharvester(p: QPainter) -> None:
    _rrect(p, 3.2, 5.6, 14.4, 10.6, 2.0)
    _poly(p, ((4.4, 7.2), (10.4, 12.0), (16.4, 7.2)), close=False)
    p.drawEllipse(QPointF(16.4, 16.0), 3.8, 3.8)
    _line(p, 19.2, 18.8, 21.4, 21.0)


def _icon_gobuster(p: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(3.2, 6.4)
    path.lineTo(9.2, 6.4)
    path.lineTo(10.8, 8.4)
    path.lineTo(17.2, 8.4)
    path.lineTo(17.2, 12.0)
    path.moveTo(3.2, 6.4)
    path.lineTo(3.2, 18.6)
    path.lineTo(11.0, 18.6)
    p.drawPath(path)
    p.drawEllipse(QPointF(16.2, 16.2), 3.8, 3.8)
    _line(p, 19.1, 19.1, 21.4, 21.4)


def _icon_nikto(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 13.6), 5.0, 6.0)
    _line(p, 12, 7.6, 12, 4.4)
    _line(p, 12, 4.4, 14.6, 2.6)
    _line(p, 8.2, 10.2, 4.4, 8.2)
    _line(p, 15.8, 10.2, 19.6, 8.2)
    _line(p, 7.6, 13.2, 3.4, 13.2)
    _line(p, 16.4, 13.2, 20.6, 13.2)
    _line(p, 8.2, 17.2, 4.6, 19.2)
    _line(p, 15.8, 17.2, 19.4, 19.2)


def _icon_sqlmap(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 5.6), 7.4, 3.0)
    _line(p, 4.6, 5.6, 4.6, 12.0)
    _line(p, 19.4, 5.6, 19.4, 12.0)
    path = QPainterPath()
    path.moveTo(4.6, 12.0)
    path.arcTo(QRectF(4.6, 9.0, 14.8, 6.0), 180, -180)
    p.drawPath(path)
    _line(p, 4.6, 12.0, 4.6, 18.2)
    _line(p, 19.4, 12.0, 19.4, 18.2)
    path2 = QPainterPath()
    path2.moveTo(4.6, 18.2)
    path2.arcTo(QRectF(4.6, 15.2, 14.8, 6.0), 180, -180)
    p.drawPath(path2)


def _icon_hydra(p: QPainter) -> None:
    # Padlock body + shackle, plus two side keyholes to suggest "many heads".
    _rrect(p, 5.2, 10.6, 13.6, 9.8, 2.4)
    path = QPainterPath()
    path.moveTo(8.2, 10.6)
    path.lineTo(8.2, 7.6)
    path.cubicTo(8.2, 4.2, 15.8, 4.2, 15.8, 7.6)
    path.lineTo(15.8, 10.6)
    p.drawPath(path)
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(12, 14.6), 1.7, 1.7)
    _line(p, 12, 15.8, 12, 17.8)


def _icon_hashcat(p: QPainter) -> None:
    _line(p, 9.4, 3.6, 7.4, 20.4)
    _line(p, 16.6, 3.6, 14.6, 20.4)
    _line(p, 4.0, 9.0, 20.4, 9.0)
    _line(p, 3.6, 15.0, 20.0, 15.0)


def _icon_wpscan(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 12), 9, 9)
    _poly(p, ((6.8, 8.8), (9.2, 15.4), (12, 10.2), (14.8, 15.4), (17.2, 8.8)), close=False)


def _icon_launcher(p: QPainter) -> None:
    _rrect(p, 3.0, 4.4, 18.0, 15.2, 2.6)
    _poly(p, ((7.2, 9.6), (10.6, 12.2), (7.2, 14.8)), close=False)
    _line(p, 12.6, 15.0, 16.6, 15.0)


def _icon_terminal(p: QPainter) -> None:
    _icon_launcher(p)


def _icon_play(p: QPainter) -> None:
    p.setBrush(p.pen().color())
    _poly(p, ((7.4, 4.6), (19.6, 12.0), (7.4, 19.4)))


def _icon_stop(p: QPainter) -> None:
    p.setBrush(p.pen().color())
    _rrect(p, 5.6, 5.6, 12.8, 12.8, 2.6)


def _icon_copy(p: QPainter) -> None:
    _rrect(p, 8.4, 8.4, 11.6, 11.6, 2.2)
    path = QPainterPath()
    path.moveTo(15.6, 8.4)
    path.lineTo(15.6, 6.6)
    path.cubicTo(15.6, 5.4, 14.8, 4.6, 13.6, 4.6)
    path.lineTo(6.8, 4.6)
    path.cubicTo(5.6, 4.6, 4.8, 5.4, 4.8, 6.6)
    path.lineTo(4.8, 13.4)
    path.cubicTo(4.8, 14.6, 5.6, 15.4, 6.8, 15.4)
    path.lineTo(8.4, 15.4)
    p.drawPath(path)


def _icon_save(p: QPainter) -> None:
    _line(p, 12, 3.6, 12, 14.4)
    _poly(p, ((8.2, 10.8), (12, 14.6), (15.8, 10.8)), close=False)
    _poly(p, ((4.4, 16.4), (4.4, 19.0), (19.6, 19.0), (19.6, 16.4)), close=False)


def _icon_trash(p: QPainter) -> None:
    _line(p, 4.4, 6.8, 19.6, 6.8)
    _poly(p, ((9.2, 6.8), (9.8, 4.2), (14.2, 4.2), (14.8, 6.8)), close=False)
    _poly(p, ((6.4, 6.8), (7.4, 19.6), (16.6, 19.6), (17.6, 6.8)), close=False)
    _line(p, 10.0, 10.2, 10.0, 16.2)
    _line(p, 14.0, 10.2, 14.0, 16.2)


def _icon_refresh(p: QPainter) -> None:
    rect = QRectF(4.4, 4.4, 15.2, 15.2)
    path = QPainterPath()
    path.arcMoveTo(rect, 62)
    path.arcTo(rect, 62, 258)
    p.drawPath(path)
    _poly(p, ((17.6, 3.8), (18.4, 8.4), (13.8, 7.6)), close=False)


def _icon_search(p: QPainter) -> None:
    p.drawEllipse(QPointF(10.6, 10.6), 6.4, 6.4)
    _line(p, 15.4, 15.4, 20.8, 20.8)


def _icon_check(p: QPainter) -> None:
    _poly(p, ((4.6, 12.6), (9.8, 17.8), (19.6, 6.4)), close=False)


def _icon_x(p: QPainter) -> None:
    _line(p, 5.6, 5.6, 18.4, 18.4)
    _line(p, 18.4, 5.6, 5.6, 18.4)


def _icon_warning(p: QPainter) -> None:
    _poly(p, ((12, 3.4), (21.4, 19.6), (2.6, 19.6)))
    _line(p, 12, 9.6, 12, 14.4)
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(12, 17.0), 1.0, 1.0)


def _icon_shield(p: QPainter) -> None:
    _icon_tls(p)


def _icon_bolt(p: QPainter) -> None:
    _poly(p, ((13.6, 2.8), (5.2, 13.6), (11.2, 13.6), (10.0, 21.2), (18.8, 10.2), (12.8, 10.2)))


def _icon_clock(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 12), 8.8, 8.8)
    _poly(p, ((12, 6.8), (12, 12.2), (15.8, 14.4)), close=False)


def _icon_chevron_down(p: QPainter) -> None:
    _poly(p, ((5.6, 9.0), (12, 15.4), (18.4, 9.0)), close=False)


def _icon_chevron_right(p: QPainter) -> None:
    _poly(p, ((9.0, 5.6), (15.4, 12), (9.0, 18.4)), close=False)


def _icon_bolt_circle(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 12), 9, 9)
    _poly(p, ((13.2, 6.2), (8.2, 12.6), (11.6, 12.6), (10.8, 17.8), (15.8, 11.0), (12.4, 11.0)))


def _icon_list(p: QPainter) -> None:
    for y in (6.4, 12.0, 17.6):
        p.setBrush(p.pen().color())
        p.drawEllipse(QPointF(5.4, y), 1.5, 1.5)
        p.setBrush(Qt.NoBrush)
        _line(p, 9.6, y, 20.0, y)


def _icon_sparkle(p: QPainter) -> None:
    _poly(p, ((12, 2.8), (14.2, 9.8), (21.2, 12.0), (14.2, 14.2), (12, 21.2), (9.8, 14.2), (2.8, 12.0), (9.8, 9.8)))
    _poly(p, ((18.6, 3.2), (19.4, 5.4), (21.6, 6.2), (19.4, 7.0), (18.6, 9.2), (17.8, 7.0), (15.6, 6.2), (17.8, 5.4)))


def _icon_crosshair_alt(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 12), 8.6, 8.6)
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(12, 12), 1.4, 1.4)
    p.setBrush(Qt.NoBrush)
    _line(p, 12, 2.4, 12, 8.0)
    _line(p, 12, 16.0, 12, 21.6)
    _line(p, 2.4, 12, 8.0, 12)
    _line(p, 16.0, 12, 21.6, 12)


def _icon_folder(p: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(3.2, 6.6)
    path.lineTo(9.0, 6.6)
    path.lineTo(10.6, 8.6)
    path.lineTo(20.8, 8.6)
    path.lineTo(20.8, 18.6)
    path.lineTo(3.2, 18.6)
    path.closeSubpath()
    p.drawPath(path)


def _icon_dot(p: QPainter) -> None:
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(12, 12), 4.6, 4.6)


def _icon_academy(p: QPainter) -> None:
    # graduation cap
    _poly(p, ((12, 3.6), (21.4, 8.2), (12, 12.8), (2.6, 8.2)))
    _poly(p, ((6.4, 10.6), (6.4, 15.2), (12, 18.2), (17.6, 15.2), (17.6, 10.6)), close=False)
    _line(p, 20.4, 8.8, 20.4, 14.4)
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(20.4, 15.4), 1.1, 1.1)


def _icon_bulb(p: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(12, 3.2)
    path.cubicTo(7.6, 3.2, 5.2, 6.4, 5.2, 9.6)
    path.cubicTo(5.2, 12.4, 7.2, 13.6, 8.4, 15.2)
    path.cubicTo(9.0, 16.0, 9.2, 17.0, 9.2, 18.0)
    path.lineTo(14.8, 18.0)
    path.cubicTo(14.8, 17.0, 15.0, 16.0, 15.6, 15.2)
    path.cubicTo(16.8, 13.6, 18.8, 12.4, 18.8, 9.6)
    path.cubicTo(18.8, 6.4, 16.4, 3.2, 12, 3.2)
    path.closeSubpath()
    p.drawPath(path)
    _line(p, 9.8, 20.6, 14.2, 20.6)
    _line(p, 12, 7.2, 12, 11.0)


def _icon_target(p: QPainter) -> None:
    p.drawEllipse(QPointF(12, 12), 9, 9)
    p.drawEllipse(QPointF(12, 12), 5.0, 5.0)
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(12, 12), 1.5, 1.5)
    p.setBrush(Qt.NoBrush)
    _line(p, 12, 1.4, 12, 6.0)
    _line(p, 12, 18.0, 12, 22.6)
    _line(p, 1.4, 12, 6.0, 12)
    _line(p, 18.0, 12, 22.6, 12)


def _icon_book(p: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(3.6, 5.4)
    path.cubicTo(6.4, 4.4, 9.6, 4.6, 12, 6.2)
    path.cubicTo(14.4, 4.6, 17.6, 4.4, 20.4, 5.4)
    path.lineTo(20.4, 18.4)
    path.cubicTo(17.6, 17.4, 14.4, 17.6, 12, 19.2)
    path.cubicTo(9.6, 17.6, 6.4, 17.4, 3.6, 18.4)
    path.closeSubpath()
    p.drawPath(path)
    _line(p, 12, 6.2, 12, 19.2)


def _icon_rocket(p: QPainter) -> None:
    path = QPainterPath()
    path.moveTo(12, 2.8)
    path.cubicTo(16.4, 5.6, 18.0, 10.2, 17.0, 15.4)
    path.lineTo(12, 18.4)
    path.lineTo(7.0, 15.4)
    path.cubicTo(6.0, 10.2, 7.6, 5.6, 12, 2.8)
    path.closeSubpath()
    p.drawPath(path)
    p.drawEllipse(QPointF(12, 9.4), 2.0, 2.0)
    _poly(p, ((8.2, 15.0), (5.6, 18.6), (9.4, 17.6)), close=False)
    _poly(p, ((15.8, 15.0), (18.4, 18.6), (14.6, 17.6)), close=False)
    _line(p, 12, 18.8, 12, 21.6)


DRAWERS: Dict[str, callable] = {
    "dashboard": _icon_dashboard,
    "scan": _icon_scan,
    "dns": _icon_dns,
    "tls": _icon_tls,
    "headers": _icon_headers,
    "subdomains": _icon_subdomains,
    "passwords": _icon_passwords,
    "nmap": _icon_nmap,
    "whois": _icon_whois,
    "theharvester": _icon_theharvester,
    "gobuster": _icon_gobuster,
    "nikto": _icon_nikto,
    "sqlmap": _icon_sqlmap,
    "hydra": _icon_hydra,
    "hashcat": _icon_hashcat,
    "wpscan": _icon_wpscan,
    "launcher": _icon_launcher,
    "terminal": _icon_terminal,
    "play": _icon_play,
    "stop": _icon_stop,
    "copy": _icon_copy,
    "save": _icon_save,
    "trash": _icon_trash,
    "refresh": _icon_refresh,
    "search": _icon_search,
    "check": _icon_check,
    "x": _icon_x,
    "warning": _icon_warning,
    "shield": _icon_shield,
    "bolt": _icon_bolt,
    "clock": _icon_clock,
    "chevron_down": _icon_chevron_down,
    "chevron_right": _icon_chevron_right,
    "bolt_circle": _icon_bolt_circle,
    "list": _icon_list,
    "sparkle": _icon_sparkle,
    "crosshair": _icon_crosshair_alt,
    "folder": _icon_folder,
    "dot": _icon_dot,
    "academy": _icon_academy,
    "bulb": _icon_bulb,
    "target": _icon_target,
    "book": _icon_book,
    "rocket": _icon_rocket,
}


def register_drawers(mapping: Dict[str, callable]) -> None:
    """Register additional icon drawers (used by companion apps like Prime)."""
    DRAWERS.update(mapping)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

@lru_cache(maxsize=512)
def _render_pixmap(name: str, color_hex: str, size: int, dpr: int, weight: float) -> QPixmap:
    px_size = max(1, int(round(size * dpr)))
    pixmap = QPixmap(px_size, px_size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    painter.scale(px_size / _GRID, px_size / _GRID)
    painter.setPen(_pen(QColor(color_hex), weight))
    painter.setBrush(Qt.NoBrush)
    drawer = DRAWERS.get(name, _icon_terminal)
    drawer(painter)
    painter.end()
    pixmap.setDevicePixelRatio(dpr)
    return pixmap


def pixmap(name: str, color: str = "#e6edf7", size: int = 20, dpr: int = 2, weight: float = 1.9) -> QPixmap:
    """Return a (cached) crisp QPixmap for *name*."""
    return _render_pixmap(name, color, int(size), int(dpr), float(weight))


def icon(name: str, color: str = "#e6edf7", size: int = 20, active_color: str = "", weight: float = 1.9) -> QIcon:
    """Return a QIcon with normal/selected/disabled states rendered."""
    qicon = QIcon()
    qicon.addPixmap(pixmap(name, color, size, weight=weight), QIcon.Normal, QIcon.Off)
    qicon.addPixmap(pixmap(name, active_color or color, size, weight=weight), QIcon.Normal, QIcon.On)
    qicon.addPixmap(pixmap(name, active_color or color, size, weight=weight), QIcon.Active, QIcon.On)
    disabled = QColor(color)
    disabled.setAlpha(110)
    qicon.addPixmap(pixmap(name, disabled.name(), size, weight=weight), QIcon.Disabled, QIcon.Off)
    return qicon


def logo_pixmap(size: int = 34, dpr: int = 2) -> QPixmap:
    """Brand mark: layered gradient diamonds with a glowing core."""
    px = size * dpr
    pixmap = QPixmap(px, px)
    pixmap.fill(Qt.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.scale(px / 48.0, px / 48.0)

    # outer diamond — teal → violet gradient
    grad = QLinearGradient(4, 4, 44, 44)
    grad.setColorAt(0.0, QColor("#22d3ee"))
    grad.setColorAt(0.55, QColor("#6366f1"))
    grad.setColorAt(1.0, QColor("#a855f7"))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(grad))
    path = QPainterPath()
    path.moveTo(24, 2.5)
    path.lineTo(45.5, 24)
    path.lineTo(24, 45.5)
    path.lineTo(2.5, 24)
    path.closeSubpath()
    p.drawPath(path)

    # inner cut-out diamond
    p.setBrush(QColor("#070b16"))
    inner = QPainterPath()
    inner.moveTo(24, 10.5)
    inner.lineTo(37.5, 24)
    inner.lineTo(24, 37.5)
    inner.lineTo(10.5, 24)
    inner.closeSubpath()
    p.drawPath(inner)

    # glowing core dot
    core = QLinearGradient(18, 18, 30, 30)
    core.setColorAt(0.0, QColor("#67e8f9"))
    core.setColorAt(1.0, QColor("#c084fc"))
    p.setBrush(QBrush(core))
    p.drawEllipse(QPointF(24, 24), 5.6, 5.6)
    p.setBrush(QColor("#ffffff"))
    p.drawEllipse(QPointF(24, 24), 1.9, 1.9)
    p.end()
    pixmap.setDevicePixelRatio(dpr)
    return pixmap


def app_icon() -> QIcon:
    qicon = QIcon()
    for size in (16, 24, 32, 48, 64, 128):
        qicon.addPixmap(logo_pixmap(size // 2 if size >= 32 else size, 2))
    return qicon
