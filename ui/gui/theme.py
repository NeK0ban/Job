"""Цвета, шрифты и стили — единая тема приложения.

Glassmorphism + Neon Glow + Gradients
"""

from __future__ import annotations

import math
from PyQt6.QtCore import Qt, QPointF, QRectF
from PyQt6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QRadialGradient,
    QPainter,
    QPainterPath,
    QPen,
    QBrush,
)
from PyQt6.QtWidgets import QWidget

# ── ЦВЕТОВАЯ ПАЛИТРА ──────────────────────────────────────────────
BG_GRADIENT_START = "#667eea"
BG_GRADIENT_END = "#1e1b4b"
BG_SOLID = "#0f0a2e"

SURFACE_BG = "rgba(20, 15, 50, 0.70)"
SURFACE_BG_HOVER = "rgba(30, 22, 70, 0.82)"
SURFACE_BORDER = "rgba(255, 255, 255, 0.08)"
SURFACE_BORDER_HOVER = "rgba(255, 255, 255, 0.18)"

ACCENT_PURPLE = "#a78bfa"
ACCENT_BLUE = "#60a5fa"
ACCENT_PINK = "#f472b6"
ACCENT_GREEN = "#34d399"
ACCENT_YELLOW = "#fbbf24"
ACCENT_ORANGE = "#fb923c"
ACCENT_RED = "#f87171"

TEXT_PRIMARY = "#ffffff"
TEXT_SECONDARY = "#a5b4fc"
TEXT_MUTED = "#6366a0"

GLOW_PURPLE = "rgba(139, 92, 246, 0.5)"
GLOW_BLUE = "rgba(96, 165, 250, 0.4)"
GLOW_PINK = "rgba(244, 114, 182, 0.3)"
GLOW_GREEN = "rgba(52, 211, 153, 0.4)"
GLOW_RED = "rgba(248, 113, 113, 0.5)"

GRADIENT_BUTTON = "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #7c3aed, stop:1 #60a5fa)"
GRADIENT_BUTTON_HOVER = "qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8b5cf6, stop:1 #818cf8)"

FONT_FAMILY = "Segoe UI"
FONT_FAMILY_MONO = "Cascadia Code, Consolas, monospace"

RADIUS_CARD = 24
RADIUS_ELEMENT = 14
RADIUS_SMALL = 10
RADIUS_PILL = 20
RADIUS_CIRCLE = 999

# ── ЦВЕТОВАЯ КОДИРОВКА ПО УРОВНЮ ─────────────────────────────────
def level_color(pct: float) -> str:
    """Возвращает цвет по уровню нагрузки 0-100."""
    if pct <= 50:
        return ACCENT_GREEN
    elif pct <= 80:
        return ACCENT_YELLOW
    elif pct <= 95:
        return ACCENT_ORANGE
    else:
        return ACCENT_RED


def level_glow(pct: float) -> str:
    """Возвращает glow-цвет по уровню нагрузки."""
    if pct <= 50:
        return GLOW_GREEN
    elif pct <= 80:
        return "rgba(251, 191, 36, 0.35)"
    elif pct <= 95:
        return "rgba(251, 146, 60, 0.4)"
    else:
        return GLOW_RED


def level_qcolor(pct: float) -> QColor:
    return QColor(level_color(pct))


# ── ШРИФТЫ ────────────────────────────────────────────────────────
def font_bold(size: int = 16) -> QFont:
    f = QFont(FONT_FAMILY, size)
    f.setWeight(QFont.Weight.Bold)
    return f


def font_regular(size: int = 14) -> QFont:
    return QFont(FONT_FAMILY, size)


def font_mono(size: int = 13) -> QFont:
    return QFont(FONT_FAMILY_MONO, size)


# ── PAINTING HELPERS ──────────────────────────────────────────────
def draw_glow_circle(
    painter: QPainter,
    cx: float, cy: float, radius: float,
    color: QColor,
    intensity: float = 0.4,
) -> None:
    """Рисует мягкое свечение вокруг круга."""
    glow = QRadialGradient(cx, cy, radius + 8)
    glow.setColorAt(0.7, QColor(color.red(), color.green(), color.blue(), int(255 * intensity * 0.6)))
    glow.setColorAt(0.85, QColor(color.red(), color.green(), color.blue(), int(255 * intensity * 0.3)))
    glow.setColorAt(1.0, QColor(color.red(), color.green(), color.blue(), 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(glow))
    painter.drawEllipse(QPointF(cx, cy), radius + 8, radius + 8)


def draw_inner_glow(
    painter: QPainter,
    cx: float, cy: float, radius: float,
    color: QColor,
    intensity: float = 0.15,
) -> None:
    """Внутреннее свечение внутри круга."""
    glow = QRadialGradient(cx, cy - radius * 0.2, radius * 0.8)
    glow.setColorAt(0, QColor(color.red(), color.green(), color.blue(), int(255 * intensity)))
    glow.setColorAt(0.6, QColor(color.red(), color.green(), color.blue(), int(255 * intensity * 0.3)))
    glow.setColorAt(1, QColor(color.red(), color.green(), color.blue(), 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(glow))
    painter.drawEllipse(QPointF(cx, cy), radius - 2, radius - 2)


def draw_gradient_arc(
    painter: QPainter,
    rect: QRectF,
    pct: float,
    color_start: QColor,
    color_end: QColor,
    width: float = 6,
    glow_color: QColor | None = None,
) -> None:
    """Рисует градиентную дугу прогресса с опциональным свечением."""
    span = int(-360 * pct * 16)
    if span == 0:
        return

    # Glow под дугой
    if glow_color:
        glow_pen = QPen(QBrush(glow_color), width + 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(glow_pen)
        painter.drawArc(rect, 90 * 16, span)

    # Градиентная дуга
    grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
    grad.setColorAt(0, color_start)
    grad.setColorAt(1, color_end)
    pen = QPen(QBrush(grad), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawArc(rect, 90 * 16, span)


def draw_text_glow(
    painter: QPainter,
    rect: QRectF,
    text: str,
    font: QFont,
    color: QColor,
    glow_radius: int = 8,
) -> None:
    """Рисует текст со свечением — чётко и различимо."""
    painter.setFont(font)
    # Мягкая тень (смещение вниз-вправо)
    shadow = QColor(0, 0, 0, 60)
    painter.setPen(QPen(shadow))
    painter.drawText(QRectF(rect.x() + 1, rect.y() + 2, rect.width(), rect.height()),
                     Qt.AlignmentFlag.AlignCenter, text)
    # Основной текст — жирный, чёткий
    painter.setPen(QPen(QColor(color)))
    painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)


def draw_dot_glow(
    painter: QPainter,
    pos: QPointF,
    radius: float,
    color: QColor,
) -> None:
    """Точка с glow-эффектом."""
    glow = QRadialGradient(pos.x(), pos.y(), radius * 3)
    glow.setColorAt(0, QColor(color.red(), color.green(), color.blue(), 160))
    glow.setColorAt(0.4, QColor(color.red(), color.green(), color.blue(), 60))
    glow.setColorAt(1, QColor(color.red(), color.green(), color.blue(), 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QBrush(glow))
    painter.drawEllipse(pos, radius * 3, radius * 3)
    painter.setBrush(QBrush(color))
    painter.drawEllipse(pos, radius, radius)


# ── QSS СТИЛИ ─────────────────────────────────────────────────────

STYLE_MENU_BAR = f"""
QMenuBar {{
    background-color: rgba(15, 10, 46, 0.88);
    color: {TEXT_PRIMARY};
    border-bottom: 1px solid rgba(255,255,255,0.06);
    padding: 4px 8px;
    font-size: 13px;
}}
QMenuBar::item {{
    padding: 6px 14px;
    border-radius: {RADIUS_SMALL}px;
}}
QMenuBar::item:selected {{
    background-color: rgba(167, 139, 250, 0.22);
}}
QMenu {{
    background-color: rgba(20, 15, 50, 0.96);
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255,255,255,0.10);
    border-radius: {RADIUS_ELEMENT}px;
    padding: 6px;
}}
QMenu::item {{
    padding: 8px 24px;
    border-radius: {RADIUS_SMALL}px;
}}
QMenu::item:selected {{
    background-color: rgba(167, 139, 250, 0.28);
}}
QMenu::separator {{
    height: 1px;
    background: rgba(255,255,255,0.06);
    margin: 4px 12px;
}}
"""

STYLE_TAB_WIDGET = f"""
QTabWidget::pane {{
    border: none;
    background: transparent;
}}
QTabBar {{
    background: transparent;
}}
QTabBar::tab {{
    background: rgba(30, 22, 70, 0.55);
    color: {TEXT_SECONDARY};
    padding: 10px 28px;
    margin: 2px 4px;
    border-radius: {RADIUS_ELEMENT}px;
    font-size: 13px;
    font-weight: 600;
    border: 1px solid rgba(255,255,255,0.06);
}}
QTabBar::tab:selected {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 rgba(167, 139, 250, 0.30), stop:1 rgba(96, 165, 250, 0.25));
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(167, 139, 250, 0.45);
}}
QTabBar::tab:hover {{
    background: rgba(167, 139, 250, 0.18);
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(167, 139, 250, 0.25);
}}
"""

STYLE_STATUS_BAR = f"""
QStatusBar {{
    background-color: rgba(15, 10, 46, 0.88);
    color: {TEXT_SECONDARY};
    border-top: 1px solid rgba(255,255,255,0.06);
    padding: 4px 12px;
    font-size: 12px;
}}
"""

STYLE_TABLE = f"""
QTableWidget {{
    background-color: rgba(12, 8, 38, 0.65);
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: {RADIUS_CARD}px;
    gridline-color: rgba(167, 139, 250, 0.10);
    selection-background-color: rgba(167, 139, 250, 0.28);
    font-size: 13px;
    outline: none;
}}
QTableWidget::item {{
    padding: 8px 6px;
    border-bottom: 1px solid rgba(255,255,255,0.03);
}}
QTableWidget::item:selected {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 rgba(167, 139, 250, 0.22), stop:1 rgba(96, 165, 250, 0.18));
}}
QHeaderView::section {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(40, 30, 80, 0.75), stop:1 rgba(25, 18, 55, 0.70));
    color: {TEXT_SECONDARY};
    padding: 10px 8px;
    border: none;
    border-bottom: 2px solid rgba(167, 139, 250, 0.30);
    font-weight: 600;
    font-size: 12px;
}}
"""

STYLE_LINE_EDIT = f"""
QLineEdit {{
    background-color: rgba(12, 8, 38, 0.65);
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: {RADIUS_SMALL}px;
    padding: 8px 14px;
    font-size: 13px;
    selection-background-color: rgba(167, 139, 250, 0.4);
}}
QLineEdit:focus {{
    border: 1px solid rgba(167, 139, 250, 0.55);
}}
QLineEdit::placeholder {{
    color: {TEXT_MUTED};
}}
"""

STYLE_PUSH_BUTTON = f"""
QPushButton {{
    background: {GRADIENT_BUTTON};
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(167, 139, 250, 0.3);
    padding: 8px 20px;
    border-radius: {RADIUS_SMALL}px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton:hover {{
    background: {GRADIENT_BUTTON_HOVER};
    border: 1px solid rgba(167, 139, 250, 0.5);
}}
QPushButton:pressed {{
    background-color: rgba(124, 58, 237, 0.8);
}}
QPushButton:disabled {{
    background-color: rgba(50, 50, 80, 0.4);
    color: {TEXT_MUTED};
    border: 1px solid rgba(255,255,255,0.04);
}}
"""

STYLE_PUSH_BUTTON_DANGER = f"""
QPushButton {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #dc2626, stop:1 #ef4444);
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(248, 113, 113, 0.3);
    padding: 8px 20px;
    border-radius: {RADIUS_SMALL}px;
    font-size: 13px;
    font-weight: 600;
}}
QPushButton:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #ef4444, stop:1 #f87171);
    border: 1px solid rgba(248, 113, 113, 0.5);
}}
QPushButton:disabled {{
    background-color: rgba(50, 50, 80, 0.4);
    color: {TEXT_MUTED};
    border: 1px solid rgba(255,255,255,0.04);
}}
"""

STYLE_COMBO_BOX = f"""
QComboBox {{
    background-color: rgba(12, 8, 38, 0.65);
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: {RADIUS_SMALL}px;
    padding: 8px 14px;
    font-size: 13px;
    min-width: 120px;
}}
QComboBox:hover {{
    border: 1px solid rgba(167, 139, 250, 0.4);
}}
QComboBox::drop-down {{
    border: none;
    width: 28px;
}}
QComboBox QAbstractItemView {{
    background-color: rgba(20, 15, 50, 0.96);
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255,255,255,0.10);
    border-radius: {RADIUS_SMALL}px;
    selection-background-color: rgba(167, 139, 250, 0.30);
    padding: 4px;
}}
"""

STYLE_SPIN_BOX = f"""
QSpinBox {{
    background-color: rgba(12, 8, 38, 0.65);
    color: {TEXT_PRIMARY};
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: {RADIUS_SMALL}px;
    padding: 6px 10px;
    font-size: 13px;
}}
QSpinBox:hover {{
    border: 1px solid rgba(167, 139, 250, 0.4);
}}
QSpinBox::up-button, QSpinBox::down-button {{
    background-color: rgba(167, 139, 250, 0.20);
    border: none;
    width: 20px;
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{
    background-color: rgba(167, 139, 250, 0.38);
}}
"""

STYLE_SCROLL_AREA = f"""
QScrollArea {{
    border: none;
    background-color: transparent;
}}
QScrollBar:vertical {{
    background: rgba(20, 15, 50, 0.35);
    width: 8px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical {{
    background: rgba(167, 139, 250, 0.38);
    border-radius: 4px;
    min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{
    background: rgba(167, 139, 250, 0.60);
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar:horizontal {{
    background: rgba(20, 15, 50, 0.35);
    height: 8px;
    border-radius: 4px;
}}
QScrollBar::handle:horizontal {{
    background: rgba(167, 139, 250, 0.38);
    border-radius: 4px;
    min-width: 30px;
}}
"""
