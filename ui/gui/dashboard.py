"""Дашборд с графиками — Glassmorphism + Neon Glow UI."""

from __future__ import annotations

import math
import logging
from collections import deque
from typing import Any, Optional

from PyQt6.QtCore import Qt, QPointF, QRectF, QTimer, pyqtSlot
from PyQt6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPen,
    QBrush,
    QLinearGradient,
    QRadialGradient,
    QPainterPath,
    QPolygonF,
)
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from .theme import (
    ACCENT_BLUE,
    ACCENT_GREEN,
    ACCENT_ORANGE,
    ACCENT_PURPLE,
    ACCENT_RED,
    ACCENT_YELLOW,
    BG_SOLID,
    FONT_FAMILY,
    FONT_FAMILY_MONO,
    GLOW_BLUE,
    GLOW_GREEN,
    GLOW_PURPLE,
    GLOW_RED,
    RADIUS_CARD,
    SURFACE_BG,
    SURFACE_BORDER,
    SURFACE_BORDER_HOVER,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    draw_glow_circle,
    draw_inner_glow,
    draw_gradient_arc,
    draw_text_glow,
    draw_dot_glow,
    level_color,
    level_glow,
    level_qcolor,
)

logger = logging.getLogger("system_monitor.gui.dashboard")

MAX_POINTS = 60


# ── КРУГЛОЙ ИНДИКАТОР ────────────────────────────────────────────
class CircularProgress(QWidget):
    """Круговой индикатор: двойное кольцо, inner glow, gradient arc, pulse."""

    def __init__(
        self,
        title: str,
        color: str = ACCENT_PURPLE,
        icon_text: str = "",
        max_value: float = 100.0,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.title = title
        self.icon_text = icon_text
        self._base_color = QColor(color)
        self.max_value = max_value
        self.current_value = 0.0
        self._pulse_phase = 0.0
        self._hover = False
        self.setMinimumSize(165, 165)
        self.setMaximumSize(185, 185)
        self.setMouseTracking(True)

        # Пульсация
        self._pulse_timer = QTimer(self)
        self._pulse_timer.timeout.connect(self._pulse_tick)
        self._pulse_timer.start(50)

    def set_value(self, value: float) -> None:
        self.current_value = min(value, self.max_value)
        self.update()

    def _pulse_tick(self) -> None:
        if self.current_value > 90:
            self._pulse_phase += 0.15
            if self._pulse_phase > 2 * math.pi:
                self._pulse_phase -= 2 * math.pi
            self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        outer_r = min(w, h) / 2 - 10
        inner_r = outer_r - 7

        pct = self.current_value / self.max_value if self.max_value > 0 else 0
        color = level_qcolor(self.current_value)
        glow = QColor(level_glow(self.current_value))

        # Внешнее свечение
        pulse_intensity = 0.35
        if self.current_value > 90:
            pulse_intensity = 0.35 + 0.2 * abs(math.sin(self._pulse_phase))
        draw_glow_circle(p, cx, cy, outer_r, color, pulse_intensity)

        # Внешнее кольцо — тёмный фон с тонкой границей
        outer_bg = QPainterPath()
        outer_bg.addEllipse(QPointF(cx, cy), outer_r, outer_r)
        p.setPen(QPen(QColor(255, 255, 255, 18), 1.0))
        p.setBrush(QColor(12, 8, 38, 200))
        p.drawPath(outer_bg)

        # Внутреннее кольцо
        inner_bg = QPainterPath()
        inner_bg.addEllipse(QPointF(cx, cy), inner_r, inner_r)
        p.setPen(QPen(QColor(255, 255, 255, 10), 0.5))
        p.setBrush(QColor(18, 12, 48, 180))
        p.drawPath(inner_bg)

        # Inner glow
        draw_inner_glow(p, cx, cy, inner_r, color, 0.12)

        # Прогресс-дуга (внешняя)
        arc_outer = QRectF(cx - outer_r, cy - outer_r, outer_r * 2, outer_r * 2)
        draw_gradient_arc(p, arc_outer, pct, color, QColor(ACCENT_BLUE), 5, glow)

        # Значение в центре
        value_text = f"{self.current_value:.0f}%"
        value_rect = QRectF(cx - inner_r, cy - inner_r * 0.55, inner_r * 2, inner_r * 1.1)
        value_font = QFont(FONT_FAMILY, 26, QFont.Weight.Bold)
        draw_text_glow(p, value_rect, value_text, value_font, color, 6)

        # Заголовок + иконка
        title_rect = QRectF(8, h - 28, w - 16, 22)
        p.setPen(QColor(TEXT_SECONDARY))
        p.setFont(QFont(FONT_FAMILY, 10, QFont.Weight.DemiBold))
        display_title = f"{self.icon_text} {self.title}" if self.icon_text else self.title
        p.drawText(title_rect, Qt.AlignmentFlag.AlignCenter, display_title)

        p.end()


# ── МИНИ-ГРАФИК ──────────────────────────────────────────────────
class MiniChart(QWidget):
    """График с gradient line, glow-dot, color-coded stats, hover."""

    def __init__(
        self,
        title: str,
        color: str = ACCENT_PURPLE,
        max_value: float = 100.0,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.title = title
        self._base_color = QColor(color)
        self.max_value = max_value
        self.data: deque[float] = deque(maxlen=MAX_POINTS)
        self.current_value = 0.0
        self.min_value = 0.0
        self.max_seen = 0.0
        self.avg_value = 0.0
        self.setMinimumHeight(150)
        self.setMinimumWidth(230)
        self._hover = False
        self.setMouseTracking(True)

    def add_point(self, value: float) -> None:
        self.data.append(value)
        self.current_value = value
        if value < self.min_value or len(self.data) == 1:
            self.min_value = value
        if value > self.max_seen:
            self.max_seen = value
        self.avg_value = sum(self.data) / len(self.data) if self.data else 0.0
        self.update()

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        self.update()

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()

        # Glassmorphism фон
        bg = QPainterPath()
        bg.addRoundedRect(QRectF(0, 0, w, h), 22, 22)
        border_alpha = 24 if self._hover else 12
        p.setPen(QPen(QColor(255, 255, 255, border_alpha), 1))
        p.setBrush(QColor(18, 12, 48, 190 if self._hover else 165))
        p.drawPath(bg)

        # Hover glow
        if self._hover:
            glow_color = QColor(self._base_color)
            glow_color.setAlpha(30)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(glow_color)
            p.drawRoundedRect(QRectF(1, 1, w - 2, h - 2), 22, 22)

        # Заголовок
        p.setPen(QColor(TEXT_SECONDARY))
        p.setFont(QFont(FONT_FAMILY, 10, QFont.Weight.DemiBold))
        p.drawText(QRectF(18, 12, w - 90, 20), Qt.AlignmentFlag.AlignLeft, self.title)

        # Значение — цвет по уровню, крупно и чётко
        val_color = level_qcolor(self.current_value)
        p.setPen(QColor(val_color))
        p.setFont(QFont(FONT_FAMILY, 18, QFont.Weight.Bold))
        p.drawText(QRectF(w - 90, 6, 78, 30), Qt.AlignmentFlag.AlignRight, f"{self.current_value:.1f}%")

        # Min / Avg / Max — цветовая кодировка
        y_stats = h - 26
        p.setFont(QFont(FONT_FAMILY, 9))
        stats_x = 18
        for label, val, val_color in [
            ("min ", self.min_value, level_qcolor(self.min_value)),
            ("  avg ", self.avg_value, level_qcolor(self.avg_value)),
            ("  max ", self.max_seen, level_qcolor(self.max_seen)),
        ]:
            p.setPen(QColor(TEXT_MUTED))
            p.drawText(QRectF(stats_x, y_stats, 80, 18), Qt.AlignmentFlag.AlignLeft, label)
            stats_x += p.fontMetrics().horizontalAdvance(label)
            p.setPen(QColor(val_color))
            text = f"{val:.0f}"
            p.drawText(QRectF(stats_x, y_stats, 40, 18), Qt.AlignmentFlag.AlignLeft, text)
            stats_x += p.fontMetrics().horizontalAdvance(text)

        # График
        if len(self.data) > 1:
            chart_top = 40
            chart_bottom = h - 32
            chart_h = chart_bottom - chart_top
            step = w / (MAX_POINTS - 1)

            pts = []
            for i, val in enumerate(self.data):
                x = i * step
                y = chart_bottom - (val / self.max_value) * chart_h
                pts.append(QPointF(x, y))

            # Заливка под линией
            fill_pts = list(pts)
            fill_pts.append(QPointF((len(self.data) - 1) * step, chart_bottom))
            fill_pts.append(QPointF(0, chart_bottom))

            fill_grad = QLinearGradient(0, chart_top, 0, chart_bottom)
            fill_color = QColor(self._base_color)
            fill_color.setAlpha(40)
            fill_grad.setColorAt(0, fill_color)
            fill_color_end = QColor(self._base_color)
            fill_color_end.setAlpha(5)
            fill_grad.setColorAt(1, fill_color_end)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(fill_grad))
            p.drawPolygon(QPolygonF(fill_pts))

            # Градиентная линия
            line_grad = QLinearGradient(0, 0, w, 0)
            line_grad.setColorAt(0, self._base_color)
            line_grad.setColorAt(1, QColor(ACCENT_BLUE))
            p.setPen(QPen(QBrush(line_grad), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolyline(QPolygonF(pts))

            # Glow-dot на последней точке
            color = level_qcolor(self.current_value)
            draw_dot_glow(p, pts[-1], 4.5, color)

        p.end()


# ── КАРТОЧКА СТАТИСТИКИ ──────────────────────────────────────────
class StatCard(QFrame):
    """Карточка: hover-lift, glow border, gradient accent, level color."""

    def __init__(self, title: str, color: str = ACCENT_PURPLE, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._base_color = color
        self._hover = False
        self._last_progress_color = ""
        self.setMouseTracking(True)
        self.setMinimumHeight(105)
        self._apply_style(hover=False)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 14, 20, 14)
        layout.setSpacing(3)

        # Accent-линия сверху
        self.accent_bar = QLabel()
        self.accent_bar.setFixedHeight(3)
        self.accent_bar.setStyleSheet(f"""
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 {color}, stop:1 {ACCENT_BLUE});
            border: none;
            border-radius: 2px;
        """)
        layout.addWidget(self.accent_bar)

        self.title_label = QLabel(title)
        self.title_label.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px; font-weight: 600; border: none; letter-spacing: 1px;")
        layout.addWidget(self.title_label)

        self.value_label = QLabel("--")
        self.value_label.setStyleSheet(f"""
            color: {TEXT_PRIMARY};
            font-family: 'Cascadia Code', 'Consolas', monospace;
            font-size: 30px;
            font-weight: 700;
            border: none;
        """)
        layout.addWidget(self.value_label)

        self.detail_label = QLabel("")
        self.detail_label.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px; border: none;")
        layout.addWidget(self.detail_label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(5)
        self._update_progress_style(color)
        layout.addWidget(self.progress)

    def _apply_style(self, hover: bool) -> None:
        if hover:
            self.setStyleSheet(f"""
                QFrame {{
                    background-color: rgba(30, 22, 70, 0.78);
                    border: 1px solid rgba(167, 139, 250, 0.30);
                    border-radius: {RADIUS_CARD}px;
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QFrame {{
                    background-color: rgba(20, 15, 50, 0.68);
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    border-radius: {RADIUS_CARD}px;
                }}
            """)

    def _update_progress_style(self, color: str) -> None:
        self.progress.setStyleSheet(f"""
            QProgressBar {{
                background-color: rgba(12, 8, 38, 0.55);
                border: none;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {color}, stop:1 {ACCENT_BLUE});
                border-radius: 3px;
            }}
        """)

    def enterEvent(self, event) -> None:  # noqa: N802
        self._hover = True
        self._apply_style(hover=True)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self._hover = False
        self._apply_style(hover=False)

    def update_value(self, value: float, detail: str = "", color: str = ACCENT_PURPLE) -> None:
        dynamic_color = level_color(value)
        self.value_label.setText(f"{value:.1f}%")
        self.value_label.setStyleSheet(f"""
            color: {dynamic_color};
            font-family: 'Cascadia Code', 'Consolas', monospace;
            font-size: 30px;
            font-weight: 700;
            border: none;
        """)
        self.detail_label.setText(detail)
        self.progress.setValue(int(value))

        # Accent bar
        self.accent_bar.setStyleSheet(f"""
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 {dynamic_color}, stop:1 {ACCENT_BLUE});
            border: none;
            border-radius: 2px;
        """)

        if dynamic_color != self._last_progress_color:
            self._last_progress_color = dynamic_color
            self._update_progress_style(dynamic_color)


# ── ДАШБОРД ──────────────────────────────────────────────────────
class Dashboard(QWidget):
    """Дашборд: круговые индикаторы + карточки + графики."""

    def __init__(self, monitor: Any, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._monitor = monitor
        self._setup_ui()

    def _setup_ui(self) -> None:
        self.setStyleSheet("background: transparent;")
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 12, 16, 12)
        main_layout.setSpacing(14)

        # Круговые индикаторы
        circles_layout = QHBoxLayout()
        circles_layout.setSpacing(14)

        self.cpu_circle = CircularProgress("CPU", ACCENT_PURPLE, icon_text="\u2699")
        self.ram_circle = CircularProgress("RAM", ACCENT_GREEN, icon_text="\u26A1")
        self.gpu_circle = CircularProgress("GPU", ACCENT_RED, icon_text="\u25B2")
        self.disk_circle = CircularProgress("DISK", ACCENT_ORANGE, icon_text="\u25C7")

        circles_layout.addWidget(self.cpu_circle)
        circles_layout.addWidget(self.ram_circle)
        circles_layout.addWidget(self.gpu_circle)
        circles_layout.addWidget(self.disk_circle)

        main_layout.addLayout(circles_layout)

        # Карточки
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(14)

        self.cpu_card = StatCard("CPU", ACCENT_PURPLE)
        self.ram_card = StatCard("RAM", ACCENT_GREEN)
        self.gpu_card = StatCard("GPU", ACCENT_RED)
        self.disk_card = StatCard("DISK", ACCENT_ORANGE)

        cards_layout.addWidget(self.cpu_card)
        cards_layout.addWidget(self.ram_card)
        cards_layout.addWidget(self.gpu_card)
        cards_layout.addWidget(self.disk_card)

        main_layout.addLayout(cards_layout)

        # Графики
        charts_layout = QGridLayout()
        charts_layout.setSpacing(14)

        self.cpu_chart = MiniChart("CPU Usage", ACCENT_PURPLE)
        self.ram_chart = MiniChart("RAM Usage", ACCENT_GREEN)
        self.gpu_chart = MiniChart("GPU Usage", ACCENT_RED)
        self.disk_chart = MiniChart("Disk Usage", ACCENT_ORANGE)

        charts_layout.addWidget(self.cpu_chart, 0, 0)
        charts_layout.addWidget(self.ram_chart, 0, 1)
        charts_layout.addWidget(self.gpu_chart, 1, 0)
        charts_layout.addWidget(self.disk_chart, 1, 1)

        main_layout.addLayout(charts_layout)

    @pyqtSlot(dict)
    def update_data(self, data: dict) -> None:
        cpu = data.get("cpu", {})
        ram = data.get("ram", {})
        gpu = data.get("gpu", {})
        disk = data.get("disk_usage", data.get("disk", {}))

        cpu_pct = cpu.get("percent_total", 0.0)
        ram_pct = ram.get("percent", 0.0)
        gpu_pct = gpu.get("percent", 0.0) if gpu.get("available") else 0.0
        disk_pct = disk.get("percent", 0.0)

        self.cpu_circle.set_value(cpu_pct)
        self.ram_circle.set_value(ram_pct)
        self.gpu_circle.set_value(gpu_pct)
        self.disk_circle.set_value(disk_pct)

        cores = cpu.get("cores_logical", 0)
        freq = cpu.get("freq_current", 0)
        self.cpu_card.update_value(cpu_pct, f"{cores} cores @ {freq:.0f} MHz", ACCENT_PURPLE)

        ram_total = ram.get("total", 0) // (1024 ** 3)
        ram_used = ram.get("used", 0) // (1024 ** 3)
        self.ram_card.update_value(ram_pct, f"{ram_used} / {ram_total} GB", ACCENT_GREEN)

        if gpu.get("available"):
            gpu_name = gpu.get("name", "GPU")[:20]
            gpu_temp = gpu.get("temperature", 0)
            self.gpu_card.update_value(gpu_pct, f"{gpu_name} | {gpu_temp}\u00b0C", ACCENT_RED)
        else:
            self.gpu_card.update_value(0, "Not available", TEXT_MUTED)

        partitions = disk.get("partitions", [])
        mountpoint = partitions[0].get("mountpoint", "") if partitions else "C:\\"
        self.disk_card.update_value(disk_pct, mountpoint, ACCENT_ORANGE)

        self.cpu_chart.add_point(cpu_pct)
        self.ram_chart.add_point(ram_pct)
        self.gpu_chart.add_point(gpu_pct)
        self.disk_chart.add_point(disk_pct)
