"""Диалог настроек."""

from __future__ import annotations

import logging
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

logger = logging.getLogger("system_monitor.gui.settings_dialog")


class SettingsDialog(QDialog):
    """Диалог настроек приложения."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumSize(420, 380)
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)

        # General
        general_group = QGroupBox("General")
        general_form = QFormLayout()

        self.refresh_combo = QComboBox()
        self.refresh_combo.addItems(["1 sec", "2 sec", "5 sec", "10 sec"])
        self.refresh_combo.setCurrentIndex(1)
        general_form.addRow("Refresh interval:", self.refresh_combo)

        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Dark", "Light"])
        general_form.addRow("Theme:", self.theme_combo)

        general_group.setLayout(general_form)
        layout.addWidget(general_group)

        # Thresholds
        thresholds_group = QGroupBox("Alert Thresholds")
        thresholds_form = QFormLayout()

        self.cpu_warning = QSpinBox()
        self.cpu_warning.setRange(10, 100)
        self.cpu_warning.setValue(70)
        self.cpu_warning.setSuffix("%")
        thresholds_form.addRow("CPU Warning:", self.cpu_warning)

        self.cpu_critical = QSpinBox()
        self.cpu_critical.setRange(10, 100)
        self.cpu_critical.setValue(90)
        self.cpu_critical.setSuffix("%")
        thresholds_form.addRow("CPU Critical:", self.cpu_critical)

        self.ram_warning = QSpinBox()
        self.ram_warning.setRange(10, 100)
        self.ram_warning.setValue(70)
        self.ram_warning.setSuffix("%")
        thresholds_form.addRow("RAM Warning:", self.ram_warning)

        self.ram_critical = QSpinBox()
        self.ram_critical.setRange(10, 100)
        self.ram_critical.setValue(85)
        self.ram_critical.setSuffix("%")
        thresholds_form.addRow("RAM Critical:", self.ram_critical)

        self.disk_warning = QSpinBox()
        self.disk_warning.setRange(10, 100)
        self.disk_warning.setValue(75)
        self.disk_warning.setSuffix("%")
        thresholds_form.addRow("Disk Warning:", self.disk_warning)

        self.disk_critical = QSpinBox()
        self.disk_critical.setRange(10, 100)
        self.disk_critical.setValue(95)
        self.disk_critical.setSuffix("%")
        thresholds_form.addRow("Disk Critical:", self.disk_critical)

        thresholds_group.setLayout(thresholds_form)
        layout.addWidget(thresholds_group)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_settings(self) -> dict:
        """Возвращает текущие настройки."""
        intervals = [1000, 2000, 5000, 10000]
        return {
            "refresh_interval_ms": intervals[self.refresh_combo.currentIndex()],
            "theme": self.theme_combo.currentText().lower(),
            "cpu_warning": self.cpu_warning.value(),
            "cpu_critical": self.cpu_critical.value(),
            "ram_warning": self.ram_warning.value(),
            "ram_critical": self.ram_critical.value(),
            "disk_warning": self.disk_warning.value(),
            "disk_critical": self.disk_critical.value(),
        }
