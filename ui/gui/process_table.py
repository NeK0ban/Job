"""Таблица процессов — Glassmorphism UI."""

from __future__ import annotations

import logging
from typing import Any, Optional

import psutil
from PyQt6.QtCore import Qt, pyqtSlot
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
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
    FONT_FAMILY,
    RADIUS_CARD,
    RADIUS_SMALL,
    STYLE_LINE_EDIT,
    STYLE_PUSH_BUTTON,
    STYLE_PUSH_BUTTON_DANGER,
    STYLE_TABLE,
    SURFACE_BORDER,
    TEXT_MUTED,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    level_color,
)

logger = logging.getLogger("system_monitor.gui.process_table")


class ProcessTable(QWidget):
    """Таблица процессов — Glassmorphism."""

    COLUMNS = ["PID", "Name", "Status", "CPU %", "RAM %", "RSS (MB)", "Threads"]

    def __init__(self, monitor: Any = None, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._monitor = monitor
        self._filter_text = ""
        self._all_procs: list[dict] = []
        self._setup_ui()

    def _setup_ui(self) -> None:
        self.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)

        filter_label = QLabel("Filter:")
        filter_label.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px; font-weight: 600; border: none;")
        toolbar.addWidget(filter_label)

        self.filter_input = QLineEdit()
        self.filter_input.setPlaceholderText("Search processes...")
        self.filter_input.setClearButtonEnabled(True)
        self.filter_input.textChanged.connect(self._on_filter_changed)
        self.filter_input.setMaximumWidth(280)
        self.filter_input.setStyleSheet(STYLE_LINE_EDIT)
        toolbar.addWidget(self.filter_input)

        toolbar.addStretch()

        self.kill_button = QPushButton("Kill Process")
        self.kill_button.setEnabled(False)
        self.kill_button.clicked.connect(self._kill_selected)
        self.kill_button.setStyleSheet(STYLE_PUSH_BUTTON_DANGER)
        toolbar.addWidget(self.kill_button)

        layout.addLayout(toolbar)

        # Таблица
        self.table = QTableWidget()
        self.table.setColumnCount(len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet(STYLE_TABLE)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)

        self.table.verticalHeader().setVisible(False)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(3, Qt.SortOrder.DescendingOrder)

        layout.addWidget(self.table)

        self.status_label = QLabel("Processes: loading...")
        self.status_label.setStyleSheet(f"color: {TEXT_MUTED}; font-size: 11px; border: none;")
        layout.addWidget(self.status_label)

    def update_processes(self, procs: list[dict]) -> None:
        if self._filter_text:
            procs = [p for p in procs if self._filter_text.lower() in p["name"].lower()]

        self._all_procs = procs

        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(procs))

        for row, p in enumerate(procs):
            self.table.setItem(row, 0, self._create_item(str(p["pid"]), Qt.AlignmentFlag.AlignRight))
            self.table.setItem(row, 1, self._create_item(p["name"]))
            self.table.setItem(row, 2, self._create_item(p["status"]))

            cpu_item = self._create_item(f"{p['cpu']:.1f}", Qt.AlignmentFlag.AlignRight)
            cpu_item.setForeground(QColor(level_color(p['cpu'])))
            self.table.setItem(row, 3, cpu_item)

            mem_item = self._create_item(f"{p['memory']:.1f}", Qt.AlignmentFlag.AlignRight)
            mem_item.setForeground(QColor(level_color(p['memory'])))
            self.table.setItem(row, 4, mem_item)

            self.table.setItem(row, 5, self._create_item(str(p["rss"]), Qt.AlignmentFlag.AlignRight))
            self.table.setItem(row, 6, self._create_item(str(p["threads"]), Qt.AlignmentFlag.AlignRight))

        self.table.setSortingEnabled(True)
        self.status_label.setText(f"Processes: {len(procs)}")

    def _create_item(self, text: str, alignment: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignLeft) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        item.setTextAlignment(alignment)
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        return item

    def _on_filter_changed(self, text: str) -> None:
        self._filter_text = text
        if self._all_procs:
            self.update_processes(self._all_procs)

    def _on_selection_changed(self) -> None:
        selected = self.table.selectedItems()
        self.kill_button.setEnabled(len(selected) > 0)

    def _kill_selected(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            return

        pid_item = self.table.item(row, 0)
        name_item = self.table.item(row, 1)
        if not pid_item or not name_item:
            return

        pid = int(pid_item.text())
        name = name_item.text()

        reply = QMessageBox.question(
            self,
            "Kill Process",
            f"Terminate process {name} (PID: {pid})?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if reply == QMessageBox.StandardButton.Yes:
            try:
                p = psutil.Process(pid)
                p.terminate()
                logger.info("Процесс %s (PID: %d) завершён", name, pid)
            except psutil.NoSuchProcess:
                QMessageBox.warning(self, "Error", f"Process {pid} not found")
            except psutil.AccessDenied:
                QMessageBox.warning(self, "Error", f"Access denied to process {pid}")
