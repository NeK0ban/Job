"""Дашборд с графиками в реальном времени.

Отображает 4 графика: CPU, RAM, GPU, Disk.
Обновление каждые 2 секунды с цветными индикаторами.
"""

from __future__ import annotations

import logging
from collections import deque
from typing import Any, Optional

from PyQt6.QtCore import Qt, pyqtSlot
from PyQt6.QtGui import QColor, QFont, QPainter
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

logger = logging.getLogger("system_monitor.gui.dashboard")

# Максимум точек на графике
MAX_POINTS = 60

# Цвета
COLOR_CPU = "#3498db"
COLOR_RAM = "#2ecc71"
COLOR_GPU = "#e74c3c"
COLOR_DISK = "#f39c12"
COLOR_BG = "#2c3e50"
COLOR_TEXT = "#ecf0f1"
COLOR_CARD = "#34495e"


class MiniChart(QWidget):
    """Мини-график на QPainter."""

    def __init__(
        self,
        title: str,
        color: str = COLOR_CPU,
        max_value: float = 100.0,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.title = title
        self.color = QColor(color)
        self.max_value = max_value
        self.data: deque[float] = deque(maxlen=MAX_POINTS)
        self.current_value = 0.0
        self.min_value = 0.0
        self.max_seen = 0.0
        self.avg_value = 0.0
        self.setMinimumHeight(120)
        self.setMinimumWidth(200)

    def add_point(self, value: float) -> None:
        """Добавляет точку на график."""
        self.data.append(value)
        self.current_value = value
        if value < self.min_value or len(self.data) == 1:
            self.min_value = value
        if value > self.max_seen:
            self.max_seen = value
        self.avg_value = sum(self.data) / len(self.data) if self.data else 0.0
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        """Рисует график."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()

        # Фон
        painter.fillRect(0, 0, w, h, QColor(COLOR_CARD))

        # Заголовок + значение
        painter.setPen(QColor(COLOR_TEXT))
        font = QFont("Segoe UI", 10, QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(10, 18, self.title)

        font.setPointSize(14)
        painter.setFont(font)
        painter.drawText(w - 80, 20, f"{self.current_value:.1f}%")

        # Min/Avg/Max
        font.setPointSize(8)
        font.setWeight(QFont.Weight.Normal)
        painter.setFont(font)
        painter.setPen(QColor("#95a5a6"))
        painter.drawText(
            10, h - 8,
            f"Min: {self.min_value:.1f}  Avg: {self.avg_value:.1f}  Max: {self.max_seen:.1f}"
        )

        # График
        if len(self.data) > 1:
            chart_top = 30
            chart_bottom = h - 25
            chart_height = chart_bottom - chart_top
            step = w / (MAX_POINTS - 1)

            # Заливка под графиком
            from PyQt6.QtGui import QPolygonF
            from PyQt6.QtCore import QPointF

            points = []
            for i, val in enumerate(self.data):
                x = i * step
                y = chart_bottom - (val / self.max_value) * chart_height
                points.append(QPointF(x, y))

            # Закрыть полигон для заливки
            fill_points = list(points)
            fill_points.append(QPointF((len(self.data) - 1) * step, chart_bottom))
            fill_points.append(QPointF(0, chart_bottom))

            fill_color = QColor(self.color)
            fill_color.setAlpha(40)
            painter.setBrush(fill_color)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon(QPolygonF(fill_points))

            # Линия графика
            painter.setPen(self.color)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPolyline(QPolygonF(points))

        painter.end()


class StatCard(QFrame):
    """Карточка со статистикой."""

    def __init__(self, title: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet(f"""
            StatCard {{
                background-color: {COLOR_CARD};
                border-radius: 8px;
                padding: 10px;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)

        self.title_label = QLabel(title)
        self.title_label.setStyleSheet(f"color: #95a5a6; font-size: 11px;")
        layout.addWidget(self.title_label)

        self.value_label = QLabel("--")
        self.value_label.setStyleSheet(f"""
            color: {COLOR_TEXT};
            font-size: 22px;
            font-weight: bold;
        """)
        layout.addWidget(self.value_label)

        self.detail_label = QLabel("")
        self.detail_label.setStyleSheet("color: #7f8c8d; font-size: 10px;")
        layout.addWidget(self.detail_label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.setStyleSheet(f"""
            QProgressBar {{
                background-color: #1a252f;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background-color: {COLOR_CPU};
                border-radius: 3px;
            }}
        """)
        layout.addWidget(self.progress)

    def update_value(self, value: float, detail: str = "", color: str = COLOR_CPU) -> None:
        """Обновляет значение карточки."""
        self.value_label.setText(f"{value:.1f}%")
        self.detail_label.setText(detail)
        self.progress.setValue(int(value))
        self.progress.setStyleSheet(f"""
            QProgressBar {{
                background-color: #1a252f;
                border-radius: 3px;
            }}
            QProgressBar::chunk {{
                background-color: {color};
                border-radius: 3px;
            }}
        """)


class Dashboard(QWidget):
    """Дашборд с графиками и карточками."""

    def __init__(self, monitor: Any, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._monitor = monitor
        self._setup_ui()

    def _setup_ui(self) -> None:
        """Создаёт интерфейс дашборда."""
        self.setStyleSheet(f"background-color: {COLOR_BG};")

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(8)

        # Карточки
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(8)

        self.cpu_card = StatCard("CPU")
        self.ram_card = StatCard("RAM")
        self.gpu_card = StatCard("GPU")
        self.disk_card = StatCard("DISK")

        cards_layout.addWidget(self.cpu_card)
        cards_layout.addWidget(self.ram_card)
        cards_layout.addWidget(self.gpu_card)
        cards_layout.addWidget(self.disk_card)

        main_layout.addLayout(cards_layout)

        # Графики
        charts_layout = QGridLayout()
        charts_layout.setSpacing(8)

        self.cpu_chart = MiniChart("CPU Usage", COLOR_CPU)
        self.ram_chart = MiniChart("RAM Usage", COLOR_RAM)
        self.gpu_chart = MiniChart("GPU Usage", COLOR_GPU)
        self.disk_chart = MiniChart("Disk Usage", COLOR_DISK)

        charts_layout.addWidget(self.cpu_chart, 0, 0)
        charts_layout.addWidget(self.ram_chart, 0, 1)
        charts_layout.addWidget(self.gpu_chart, 1, 0)
        charts_layout.addWidget(self.disk_chart, 1, 1)

        main_layout.addLayout(charts_layout)

    @pyqtSlot(dict)
    def update_data(self, data: dict) -> None:
        """Обновляет дашборд новыми данными."""
        cpu = data.get("cpu", {})
        ram = data.get("ram", {})
        gpu = data.get("gpu", {})
        disk = data.get("disk_usage", data.get("disk", {}))
        disk_io = data.get("disk_io", {})
        net = data.get("network", {})

        cpu_pct = cpu.get("percent_total", 0.0)
        ram_pct = ram.get("percent", 0.0)
        gpu_pct = gpu.get("percent", 0.0) if gpu.get("available") else 0.0
        disk_pct = disk.get("percent", 0.0)

        # Карточки
        cores = cpu.get("cores_logical", 0)
        freq = cpu.get("freq_current", 0)
        self.cpu_card.update_value(
            cpu_pct,
            f"{cores} cores @ {freq:.0f} MHz",
            COLOR_CPU,
        )

        ram_total = ram.get("total", 0) // (1024 ** 3)
        ram_used = ram.get("used", 0) // (1024 ** 3)
        self.ram_card.update_value(
            ram_pct,
            f"{ram_used} / {ram_total} GB",
            COLOR_RAM,
        )

        if gpu.get("available"):
            gpu_name = gpu.get("name", "GPU")[:20]
            gpu_temp = gpu.get("temperature", 0)
            self.gpu_card.update_value(gpu_pct, f"{gpu_name} | {gpu_temp}C", COLOR_GPU)
        else:
            self.gpu_card.update_value(0, "Not available", "#7f8c8d")

        partitions = disk.get("partitions", [])
        mountpoint = partitions[0].get("mountpoint", "") if partitions else "C:\\"
        self.disk_card.update_value(disk_pct, mountpoint, COLOR_DISK)

        # Графики
        self.cpu_chart.add_point(cpu_pct)
        self.ram_chart.add_point(ram_pct)
        self.gpu_chart.add_point(gpu_pct)
        self.disk_chart.add_point(disk_pct)
