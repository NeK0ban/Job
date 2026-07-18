"""Таблица процессов с сортировкой, фильтрацией и управлением."""

from __future__ import annotations

import logging
import os
import signal
from typing import Any, Optional

import psutil
from PyQt6.QtCore import Qt, QTimer, pyqtSlot
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

logger = logging.getLogger("system_monitor.gui.process_table")


class ProcessTable(QWidget):
    """Таблица процессов с сортировкой, фильтрацией и Kill."""

    COLUMNS = ["PID", "Name", "Status", "CPU %", "RAM %", "RSS (MB)", "Threads"]

    def __init__(self, monitor: Any = None, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._monitor = monitor
        self._sort_column = 3  # CPU % по умолчанию
        self._sort_order = Qt.SortOrder.DescendingOrder
        self._filter_text = ""
        self._setup_ui()

    def _setup_ui(self) -> None:
        """Создаёт интерфейс таблицы."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)

        # Панель инструментов
        toolbar = QHBoxLayout()

        self.filter_input = QLineEdit()
        self.filter_input.setPlaceholderText("Filter by name...")
        self.filter_input.setClearButtonEnabled(True)
        self.filter_input.textChanged.connect(self._on_filter_changed)
        self.filter_input.setMaximumWidth(300)
        toolbar.addWidget(QLabel("Filter:"))
        toolbar.addWidget(self.filter_input)

        toolbar.addStretch()

        self.kill_button = QPushButton("Kill Process")
        self.kill_button.setEnabled(False)
        self.kill_button.clicked.connect(self._kill_selected)
        self.kill_button.setStyleSheet("""
            QPushButton {
                background-color: #e74c3c;
                color: white;
                border: none;
                padding: 6px 16px;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover { background-color: #c0392b; }
            QPushButton:disabled { background-color: #7f8c8d; }
        """)
        toolbar.addWidget(self.kill_button)

        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.clicked.connect(self.refresh)
        self.refresh_button.setStyleSheet("""
            QPushButton {
                background-color: #3498db;
                color: white;
                border: none;
                padding: 6px 16px;
                border-radius: 4px;
            }
            QPushButton:hover { background-color: #2980b9; }
        """)
        toolbar.addWidget(self.refresh_button)

        layout.addLayout(toolbar)

        # Таблица
        self.table = QTableWidget()
        self.table.setColumnCount(len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setSortingEnabled(True)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet("""
            QTableWidget {
                background-color: #2c3e50;
                color: #ecf0f1;
                gridline-color: #34495e;
                selection-background-color: #3498db;
                font-size: 12px;
            }
            QTableWidget::item { padding: 4px; }
            QHeaderView::section {
                background-color: #34495e;
                color: #ecf0f1;
                padding: 6px;
                border: 1px solid #2c3e50;
                font-weight: bold;
            }
            QTableWidget::item:selected { background-color: #3498db; }
        """)

        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)

        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        self.table.sortByColumn(3, Qt.SortOrder.DescendingOrder)

        layout.addWidget(self.table)

        # Статус
        self.status_label = QLabel("Processes: 0")
        self.status_label.setStyleSheet("color: #95a5a6; font-size: 11px;")
        layout.addWidget(self.status_label)

    def refresh(self) -> None:
        """Обновляет список процессов."""
        try:
            procs = []
            for p in psutil.process_iter(
                ["pid", "name", "status", "cpu_percent", "memory_percent", "memory_info", "num_threads"]
            ):
                try:
                    info = p.info
                    rss = 0
                    if info.get("memory_info"):
                        rss = info["memory_info"].rss // (1024 * 1024)

                    procs.append({
                        "pid": info["pid"],
                        "name": info["name"] or "Unknown",
                        "status": info["status"] or "unknown",
                        "cpu": info.get("cpu_percent") or 0.0,
                        "memory": info.get("memory_percent") or 0.0,
                        "rss": rss,
                        "threads": info.get("num_threads") or 0,
                    })
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue

            # Фильтрация
            if self._filter_text:
                procs = [p for p in procs if self._filter_text.lower() in p["name"].lower()]

            # Сортировка
            procs.sort(key=lambda x: list(x.values())[self._sort_column], reverse=True)

            # Заполнение таблицы
            self.table.setSortingEnabled(False)
            self.table.setRowCount(len(procs))

            for row, p in enumerate(procs):
                self.table.setItem(row, 0, self._create_item(str(p["pid"]), Qt.AlignmentFlag.AlignRight))
                self.table.setItem(row, 1, self._create_item(p["name"]))
                self.table.setItem(row, 2, self._create_item(p["status"]))

                cpu_item = self._create_item(f"{p['cpu']:.1f}", Qt.AlignmentFlag.AlignRight)
                if p["cpu"] > 50:
                    cpu_item.setForeground(QColor("#e74c3c"))
                elif p["cpu"] > 20:
                    cpu_item.setForeground(QColor("#f39c12"))
                self.table.setItem(row, 3, cpu_item)

                mem_item = self._create_item(f"{p['memory']:.1f}", Qt.AlignmentFlag.AlignRight)
                if p["memory"] > 50:
                    mem_item.setForeground(QColor("#e74c3c"))
                elif p["memory"] > 20:
                    mem_item.setForeground(QColor("#f39c12"))
                self.table.setItem(row, 4, mem_item)

                self.table.setItem(row, 5, self._create_item(str(p["rss"]), Qt.AlignmentFlag.AlignRight))
                self.table.setItem(row, 6, self._create_item(str(p["threads"]), Qt.AlignmentFlag.AlignRight))

            self.table.setSortingEnabled(True)
            self.status_label.setText(f"Processes: {len(procs)}")

        except Exception as e:
            logger.error("Ошибка обновления процессов: %s", e)

    def _create_item(self, text: str, alignment: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignLeft) -> QTableWidgetItem:
        """Создаёт QTableWidgetItem с выравниванием."""
        item = QTableWidgetItem(text)
        item.setTextAlignment(alignment)
        item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        return item

    def _on_filter_changed(self, text: str) -> None:
        """Обработчик изменения фильтра."""
        self._filter_text = text
        self.refresh()

    def _on_selection_changed(self) -> None:
        """Обработчик изменения выделения."""
        selected = self.table.selectedItems()
        self.kill_button.setEnabled(len(selected) > 0)

    def _kill_selected(self) -> None:
        """Завершает выделенный процесс."""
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
                QTimer.singleShot(500, self.refresh)
            except psutil.NoSuchProcess:
                QMessageBox.warning(self, "Error", f"Process {pid} not found")
            except psutil.AccessDenied:
                QMessageBox.warning(self, "Error", f"Access denied to process {pid}")

    def sortByColumn(self, column: int, order: Qt.SortOrder) -> None:  # noqa: N802
        """Сортирует по колонке."""
        self._sort_column = column
        self._sort_order = order
