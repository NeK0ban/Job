"""Информация о системе — Glassmorphism UI."""

from __future__ import annotations

import logging
import platform
from typing import Any, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .theme import (
    ACCENT_BLUE,
    ACCENT_GREEN,
    ACCENT_ORANGE,
    ACCENT_PURPLE,
    FONT_FAMILY,
    FONT_FAMILY_MONO,
    RADIUS_CARD,
    SURFACE_BORDER,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
)

logger = logging.getLogger("system_monitor.gui.system_stats")

STYLE_INFO_CARD = f"""
    QGroupBox {{
        background-color: rgba(18, 12, 48, 0.70);
        border: 1px solid rgba(255, 255, 255, 0.08);
        border-radius: {RADIUS_CARD}px;
        padding: 16px;
        margin-top: 16px;
        font-weight: 600;
        color: {TEXT_PRIMARY};
        font-size: 14px;
    }}
    QGroupBox:hover {{
        border: 1px solid rgba(167, 139, 250, 0.25);
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 18px;
        padding: 0 8px;
        color: {TEXT_SECONDARY};
    }}
"""


class InfoCard(QGroupBox):
    """Карточка с информацией — Glassmorphism."""

    def __init__(self, title: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(title, parent)
        self.setStyleSheet(STYLE_INFO_CARD)
        self._layout = QGridLayout(self)
        self._layout.setSpacing(8)
        self._row = 0

    def add_field(self, label: str, value: str) -> QLabel:
        lbl = QLabel(f"{label}:")
        lbl.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 12px; font-weight: 400; border: none;")
        val = QLabel(value)
        val.setStyleSheet(f"color: {ACCENT_BLUE}; font-size: 12px; font-weight: 600; border: none;")
        self._layout.addWidget(lbl, self._row, 0)
        self._layout.addWidget(val, self._row, 1)
        self._row += 1
        return val


class SystemStats(QWidget):
    """Виджет информации о системе — Glassmorphism."""

    def __init__(self, monitor: Any = None, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._monitor = monitor
        self._labels: dict[str, QLabel] = {}
        self._setup_ui()

    def _setup_ui(self) -> None:
        self.setStyleSheet("background: transparent;")

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("""
            QScrollArea { border: none; background-color: transparent; }
            QScrollBar:vertical {
                background: rgba(20, 15, 50, 0.4);
                width: 8px;
                border-radius: 4px;
            }
            QScrollBar::handle:vertical {
                background: rgba(167, 139, 250, 0.4);
                border-radius: 4px;
                min-height: 30px;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
        """)

        container = QWidget()
        container.setStyleSheet("background-color: transparent;")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(12)

        # System
        sys_card = InfoCard("System")
        sys_card.add_field("OS", platform.platform())
        sys_card.add_field("Python", platform.python_version())
        sys_card.add_field("Machine", platform.machine())
        sys_card.add_field("Processor", platform.processor() or "N/A")
        layout.addWidget(sys_card)

        # CPU
        cpu_card = InfoCard("CPU")
        self._labels["cpu_cores_physical"] = cpu_card.add_field("Physical Cores", "--")
        self._labels["cpu_cores_logical"] = cpu_card.add_field("Logical Cores", "--")
        self._labels["cpu_freq_current"] = cpu_card.add_field("Current Frequency", "--")
        self._labels["cpu_freq_max"] = cpu_card.add_field("Max Frequency", "--")
        self._labels["cpu_temp"] = cpu_card.add_field("Temperature", "--")
        self._labels["cpu_load_1"] = cpu_card.add_field("Load Average (1m)", "--")
        self._labels["cpu_load_5"] = cpu_card.add_field("Load Average (5m)", "--")
        layout.addWidget(cpu_card)

        # Memory
        mem_card = InfoCard("Memory")
        self._labels["mem_total"] = mem_card.add_field("Total", "--")
        self._labels["mem_used"] = mem_card.add_field("Used", "--")
        self._labels["mem_available"] = mem_card.add_field("Available", "--")
        self._labels["mem_percent"] = mem_card.add_field("Usage", "--")
        self._labels["swap_total"] = mem_card.add_field("Swap Total", "--")
        self._labels["swap_used"] = mem_card.add_field("Swap Used", "--")
        layout.addWidget(mem_card)

        # GPU
        gpu_card = InfoCard("GPU")
        self._labels["gpu_name"] = gpu_card.add_field("Name", "--")
        self._labels["gpu_percent"] = gpu_card.add_field("Usage", "--")
        self._labels["gpu_mem_total"] = gpu_card.add_field("Memory Total", "--")
        self._labels["gpu_mem_used"] = gpu_card.add_field("Memory Used", "--")
        self._labels["gpu_temp"] = gpu_card.add_field("Temperature", "--")
        self._labels["gpu_power"] = gpu_card.add_field("Power", "--")
        self._labels["gpu_fan"] = gpu_card.add_field("Fan Speed", "--")
        layout.addWidget(gpu_card)

        # Disk
        disk_card = InfoCard("Disk")
        self._labels["disk_total"] = disk_card.add_field("Total", "--")
        self._labels["disk_used"] = disk_card.add_field("Used", "--")
        self._labels["disk_free"] = disk_card.add_field("Free", "--")
        self._labels["disk_percent"] = disk_card.add_field("Usage", "--")
        self._labels["disk_read_rate"] = disk_card.add_field("Read Rate", "--")
        self._labels["disk_write_rate"] = disk_card.add_field("Write Rate", "--")
        layout.addWidget(disk_card)

        # Network
        net_card = InfoCard("Network")
        self._labels["net_sent"] = net_card.add_field("Total Sent", "--")
        self._labels["net_recv"] = net_card.add_field("Total Received", "--")
        self._labels["net_conns"] = net_card.add_field("Connections", "--")
        layout.addWidget(net_card)

        # Partitions
        self.partitions_card = InfoCard("Disk Partitions")
        layout.addWidget(self.partitions_card)

        layout.addStretch()

        scroll.setWidget(container)
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll)

    def _format_bytes(self, n: int) -> str:
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if abs(n) < 1024:
                return f"{n:.1f} {unit}"
            n /= 1024
        return f"{n:.1f} PB"

    def update_data(self, data: dict) -> None:
        cpu = data.get("cpu", {})
        ram = data.get("ram", {})
        gpu = data.get("gpu", {})
        disk = data.get("disk", data.get("disk_usage", {}))
        disk_io = data.get("disk_io", {})
        net = data.get("network", {})

        self._set("cpu_cores_physical", str(cpu.get("cores_physical", "--")))
        self._set("cpu_cores_logical", str(cpu.get("cores_logical", "--")))
        self._set("cpu_freq_current", f"{cpu.get('freq_current', 0):.0f} MHz")
        self._set("cpu_freq_max", f"{cpu.get('freq_max', 0):.0f} MHz")
        temp = cpu.get("temperature")
        self._set("cpu_temp", f"{temp:.1f} C" if temp else "N/A")
        load = cpu.get("load_avg", [0, 0, 0])
        self._set("cpu_load_1", f"{load[0]:.2f}")
        self._set("cpu_load_5", f"{load[1]:.2f}")

        self._set("mem_total", self._format_bytes(ram.get("total", 0)))
        self._set("mem_used", self._format_bytes(ram.get("used", 0)))
        self._set("mem_available", self._format_bytes(ram.get("available", 0)))
        self._set("mem_percent", f"{ram.get('percent', 0):.1f}%")
        self._set("swap_total", self._format_bytes(ram.get("swap_total", 0)))
        self._set("swap_used", self._format_bytes(ram.get("swap_used", 0)))

        if gpu.get("available"):
            self._set("gpu_name", gpu.get("name", "--"))
            self._set("gpu_percent", f"{gpu.get('percent', 0):.1f}%")
            self._set("gpu_mem_total", self._format_bytes(gpu.get("memory_total", 0)))
            self._set("gpu_mem_used", self._format_bytes(gpu.get("memory_used", 0)))
            self._set("gpu_temp", f"{gpu.get('temperature', 0)} C")
            self._set("gpu_power", f"{gpu.get('power_watts', 0):.1f} W")
            self._set("gpu_fan", f"{gpu.get('fan_speed', 0)}%")
        else:
            for k in ("gpu_name", "gpu_percent", "gpu_mem_total", "gpu_mem_used", "gpu_temp", "gpu_power", "gpu_fan"):
                self._set(k, "Not available" if k == "gpu_name" else "--")

        self._set("disk_total", self._format_bytes(disk.get("total", 0)))
        self._set("disk_used", self._format_bytes(disk.get("used", 0)))
        self._set("disk_free", self._format_bytes(disk.get("free", disk.get("usage_free", 0))))
        self._set("disk_percent", f"{disk.get('percent', 0):.1f}%")
        self._set("disk_read_rate", f"{disk_io.get('read_rate', 0):.0f} B/s")
        self._set("disk_write_rate", f"{disk_io.get('write_rate', 0):.0f} B/s")

        self._set("net_sent", self._format_bytes(net.get("bytes_sent", 0)))
        self._set("net_recv", self._format_bytes(net.get("bytes_recv", 0)))
        self._set("net_conns", str(net.get("connections_count", 0)))

        partitions = disk.get("partitions", [])
        for i, p in enumerate(partitions[:8]):
            label = f"p{i}"
            if label not in self._labels:
                self.partitions_card.add_field(
                    p.get("mountpoint", f"Part {i}"),
                    f"{p.get('percent', 0):.1f}% ({p.get('fstype', '?')})",
                )

    def _set(self, key: str, value: str) -> None:
        if key in self._labels:
            self._labels[key].setText(value)
