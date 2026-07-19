"""Диалог настроек — Glassmorphism UI."""

from __future__ import annotations

import logging
from typing import Any, Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from .theme import (
    ACCENT_BLUE,
    ACCENT_PURPLE,
    FONT_FAMILY,
    RADIUS_CARD,
    RADIUS_SMALL,
    STYLE_COMBO_BOX,
    STYLE_PUSH_BUTTON,
    STYLE_SPIN_BOX,
    SURFACE_BORDER,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
)

logger = logging.getLogger("system_monitor.gui.settings_dialog")


class SettingsDialog(QDialog):
    """Диалог настроек — Glassmorphism."""

    def __init__(self, collector: Any = None, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._collector = collector
        self.setWindowTitle("Settings")
        self.setMinimumSize(440, 420)
        self.setStyleSheet(f"""
            QDialog {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #7c3aed, stop:1 #1e1b4b);
            }}
        """)
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        title = QLabel("Settings")
        title.setStyleSheet(f"""
            color: {TEXT_PRIMARY};
            font-size: 20px;
            font-weight: 700;
            border: none;
        """)
        layout.addWidget(title)

        # General
        general_group = QGroupBox("General")
        general_group.setStyleSheet(f"""
            QGroupBox {{
                background-color: rgba(20, 15, 50, 0.65);
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: {RADIUS_CARD}px;
                padding: 16px;
                margin-top: 16px;
                font-weight: 600;
                color: {TEXT_PRIMARY};
                font-size: 14px;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 18px;
                padding: 0 8px;
                color: {TEXT_SECONDARY};
            }}
        """)
        general_form = QFormLayout()
        general_form.setSpacing(10)

        self.refresh_combo = QComboBox()
        self.refresh_combo.addItems(["250ms", "500ms", "1 sec", "2 sec", "5 sec"])
        self.refresh_combo.setCurrentIndex(2)
        self.refresh_combo.setStyleSheet(STYLE_COMBO_BOX)
        general_form.addRow(self._form_label("Collection interval:"), self.refresh_combo)

        general_group.setLayout(general_form)
        layout.addWidget(general_group)

        # Thresholds
        thresholds_group = QGroupBox("Alert Thresholds")
        thresholds_group.setStyleSheet(general_group.styleSheet())
        thresholds_form = QFormLayout()
        thresholds_form.setSpacing(10)

        self.cpu_warning = self._spin(10, 100, 70)
        thresholds_form.addRow(self._form_label("CPU Warning:"), self.cpu_warning)

        self.cpu_critical = self._spin(10, 100, 90)
        thresholds_form.addRow(self._form_label("CPU Critical:"), self.cpu_critical)

        self.ram_warning = self._spin(10, 100, 70)
        thresholds_form.addRow(self._form_label("RAM Warning:"), self.ram_warning)

        self.ram_critical = self._spin(10, 100, 85)
        thresholds_form.addRow(self._form_label("RAM Critical:"), self.ram_critical)

        self.disk_warning = self._spin(10, 100, 75)
        thresholds_form.addRow(self._form_label("Disk Warning:"), self.disk_warning)

        self.disk_critical = self._spin(10, 100, 95)
        thresholds_form.addRow(self._form_label("Disk Critical:"), self.disk_critical)

        thresholds_group.setLayout(thresholds_form)
        layout.addWidget(thresholds_group)

        # Buttons
        buttons_layout = QVBoxLayout()
        buttons_layout.setSpacing(8)

        ok_btn = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        ok_btn.setStyleSheet(STYLE_PUSH_BUTTON)
        ok_btn.accepted.connect(self._apply_and_accept)

        cancel_btn = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        cancel_btn.setStyleSheet(f"""
            QPushButton {{
                background: rgba(255, 255, 255, 0.08);
                color: {TEXT_SECONDARY};
                border: 1px solid rgba(255, 255, 255, 0.1);
                padding: 8px 20px;
                border-radius: {RADIUS_SMALL}px;
                font-size: 13px;
                font-weight: 600;
            }}
            QPushButton:hover {{
                background: rgba(255, 255, 255, 0.15);
            }}
        """)
        cancel_btn.rejected.connect(self.reject)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(ok_btn)
        layout.addLayout(btn_row)

        layout.addStretch()

    def _form_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 13px; border: none;")
        return lbl

    def _spin(self, lo: int, hi: int, val: int) -> QSpinBox:
        s = QSpinBox()
        s.setRange(lo, hi)
        s.setValue(val)
        s.setSuffix("%")
        s.setStyleSheet(STYLE_SPIN_BOX)
        return s

    def _apply_and_accept(self) -> None:
        intervals_ms = [250, 500, 1000, 2000, 5000]
        idx = self.refresh_combo.currentIndex()
        interval = intervals_ms[idx]

        if self._collector:
            self._collector.set_interval(interval)
            logger.info("Интервал сбора изменён на %dms", interval)

        logger.info(
            "Настройки применены: CPU warn=%d%% crit=%d%%, RAM warn=%d%% crit=%d%%, Disk warn=%d%% crit=%d%%",
            self.cpu_warning.value(), self.cpu_critical.value(),
            self.ram_warning.value(), self.ram_critical.value(),
            self.disk_warning.value(), self.disk_critical.value(),
        )
        self.accept()

    def get_settings(self) -> dict:
        intervals_ms = [250, 500, 1000, 2000, 5000]
        return {
            "collector_interval_ms": intervals_ms[self.refresh_combo.currentIndex()],
            "cpu_warning": self.cpu_warning.value(),
            "cpu_critical": self.cpu_critical.value(),
            "ram_warning": self.ram_warning.value(),
            "ram_critical": self.ram_critical.value(),
            "disk_warning": self.disk_warning.value(),
            "disk_critical": self.disk_critical.value(),
        }
