"""Главное окно приложения System Monitor.

Многопоточная архитектура:
- DataCollector собирает данные в фоновом потоке
- QTimer читает из thread-safe хранилища — 0ms блокировки GUI
- GUI никогда не вызывает psutil
"""

from __future__ import annotations

import logging
import time
from datetime import datetime
from typing import Optional

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QCloseEvent, QIcon, QKeySequence, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QMenu,
    QPlainTextEdit,
    QStatusBar,
    QSystemTrayIcon,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core.collector import DataCollector
from core.system_monitor import SystemMonitor
from .dashboard import Dashboard
from .process_table import ProcessTable
from .system_stats import SystemStats
from .settings_dialog import SettingsDialog

logger = logging.getLogger("system_monitor.gui.main")


class MainWindow(QMainWindow):
    """Главное окно приложения System Monitor."""

    data_updated = pyqtSignal(dict)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        # Фоновый сборщик — запускается сразу
        self._collector = DataCollector(interval_ms=1000)
        self._collector.start()

        # SystemMonitor — оборачивает collector
        self._monitor = SystemMonitor(collector=self._collector)

        self.setWindowTitle("System Monitor v0.1.0")
        self.setMinimumSize(1100, 700)
        self.resize(1200, 750)

        # Таймер GUI — читает данные каждые 250ms (не собирает!)
        self._gui_refresh_ms = 250
        self._refresh_counter = 0

        self._setup_ui()
        self._setup_menu()
        self._setup_status_bar()
        self._setup_tray()
        self._setup_shortcuts()

        # Таймер GUI — только чтение из thread-safe хранилища
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_gui)
        self._timer.start(self._gui_refresh_ms)

        self._refresh_gui()
        logger.info("Главное окно инициализировано")

    def _setup_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(4, 4, 4, 4)

        self.tabs = QTabWidget()
        self.tabs.setTabPosition(QTabWidget.TabPosition.North)
        self.tabs.setMovable(False)

        self.dashboard = Dashboard(self._monitor)
        self.tabs.addTab(self.dashboard, "Dashboard")

        self.process_table = ProcessTable(self._monitor)
        self.tabs.addTab(self.process_table, "Processes")

        self.system_stats = SystemStats(self._monitor)
        self.tabs.addTab(self.system_stats, "System Info")

        # Settings
        self.settings_widget = QWidget()
        self.settings_layout = QVBoxLayout(self.settings_widget)
        settings_label = QLabel("Settings available via menu: Settings - Preferences")
        settings_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.settings_layout.addWidget(settings_label)
        self.tabs.addTab(self.settings_widget, "Settings")

        # Errors (временная вкладка)
        self.errors_widget = QWidget()
        self.errors_layout = QVBoxLayout(self.errors_widget)
        self.errors_title = QLabel("System Errors (temporary tab)")
        self.errors_title.setStyleSheet("color: #f39c12; font-weight: bold; padding: 4px;")
        self.errors_log = QPlainTextEdit()
        self.errors_log.setReadOnly(True)
        self.errors_log.setMaximumBlockCount(500)
        self.errors_log.setStyleSheet("background-color: #1e1e1e; color: #d4d4d4; font-family: Consolas, monospace;")
        self.errors_layout.addWidget(self.errors_title)
        self.errors_layout.addWidget(self.errors_log)
        self.tabs.addTab(self.errors_widget, "Errors")

        layout.addWidget(self.tabs)

    def _setup_menu(self) -> None:
        menubar = self.menuBar()

        file_menu = menubar.addMenu("&File")
        exit_action = QAction("E&xit", self)
        exit_action.setShortcut(QKeySequence("Ctrl+Q"))
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        view_menu = menubar.addMenu("&View")
        refresh_action = QAction("&Refresh Now", self)
        refresh_action.setShortcut(QKeySequence("F5"))
        refresh_action.triggered.connect(self._refresh_gui)
        view_menu.addAction(refresh_action)

        view_menu.addSeparator()

        interval_menu = view_menu.addMenu("&Refresh Interval")
        for ms, label in [(250, "250ms"), (500, "500ms"), (1000, "1 sec"), (2000, "2 sec")]:
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(ms == self._gui_refresh_ms)
            action.triggered.connect(lambda checked, m=ms: self._set_refresh_interval(m))
            interval_menu.addAction(action)

        settings_menu = menubar.addMenu("&Settings")
        preferences_action = QAction("&Preferences...", self)
        preferences_action.setShortcut(QKeySequence("Ctrl+,"))
        preferences_action.triggered.connect(self._open_settings)
        settings_menu.addAction(preferences_action)

        help_menu = menubar.addMenu("&Help")
        about_action = QAction("&About", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    def _setup_status_bar(self) -> None:
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_label = QLabel("Ready")
        self.time_label = QLabel("")
        self.version_label = QLabel("v0.1.0")
        self.status_bar.addWidget(self.status_label, 1)
        self.status_bar.addWidget(self.time_label)
        self.status_bar.addPermanentWidget(self.version_label)

    def _setup_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setToolTip("System Monitor")
        pixmap = QPixmap(16, 16)
        pixmap.fill(Qt.GlobalColor.green)
        self.tray_icon.setIcon(QIcon(pixmap))
        tray_menu = QMenu()
        show_action = tray_menu.addAction("Show")
        show_action.triggered.connect(self.showNormal)
        quit_action = tray_menu.addAction("Quit")
        quit_action.triggered.connect(self.close)
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self._tray_activated)
        self.tray_icon.show()

    def _tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.showNormal()
            self.activateWindow()

    def _setup_shortcuts(self) -> None:
        pass

    def _refresh_gui(self) -> None:
        """Чтение данных из thread-safe хранилища — <1ms.

        Фоновый поток (DataCollector) собирает данные независимо.
        GUI только читает результат.
        """
        try:
            t0 = time.monotonic()

            # Все чтения — <1ms (thread-safe lock)
            cpu = self._monitor.get_cpu_usage()
            ram = self._monitor.get_ram_usage()
            gpu = self._monitor.get_gpu_usage()
            disk = self._monitor.get_disk_usage()
            disk_io = self._monitor.get_disk_io()
            net = self._monitor.get_network_io()
            alerts = self._monitor.check_thresholds()

            data = {
                "cpu": cpu,
                "ram": ram,
                "gpu": gpu,
                "disk": disk,
                "disk_usage": disk,
                "disk_io": disk_io,
                "network": net,
            }

            self.dashboard.update_data(data)
            self.system_stats.update_data(data)

            # Process table — реже (каждые 6 циклов = ~1.5с)
            self._refresh_counter += 1
            if self._refresh_counter >= 6:
                self._refresh_counter = 0
                self.process_table.refresh()

            # Статус-бар
            self.time_label.setText("Updated: " + datetime.now().strftime("%H:%M:%S"))

            if alerts:
                critical = [a for a in alerts if a["level"] == "CRITICAL"]
                if critical:
                    self.status_label.setText("ALERT: " + critical[0]["message"])
                else:
                    self.status_label.setText("Warning: " + alerts[0]["message"])
            else:
                self.status_label.setText("System OK")

            # Tray
            if hasattr(self, "tray_icon"):
                self.tray_icon.setToolTip(
                    f"CPU: {cpu.get('percent_total', 0):.0f}% | "
                    f"RAM: {ram.get('percent', 0):.0f}% | "
                    f"Disk: {disk.get('percent', 0):.0f}%"
                )

            elapsed_ms = (time.monotonic() - t0) * 1000
            self.errors_log.appendPlainText(f"[GUI] refresh: {elapsed_ms:.1f}ms")

            self.data_updated.emit(data)

        except Exception as e:
            logger.error("Ошибка обновления: %s", e)
            self.status_label.setText(f"Error: {e}")
            self.errors_log.appendPlainText(f"[ERROR] {e}")

    def _set_refresh_interval(self, ms: int) -> None:
        self._gui_refresh_ms = ms
        self._timer.start(ms)
        logger.info("Интервал GUI: %d ms", ms)

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self)
        dialog.exec()

    def _show_about(self) -> None:
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.about(
            self,
            "About System Monitor",
            "<h3>System Monitor v0.1.0</h3>"
            "<p>Multi-threaded system resource monitoring.</p>"
            "<ul>"
            "<li>Background data collector (1s interval)</li>"
            "<li>GUI reads from thread-safe storage (<1ms)</li>"
            "<li>Zero input lag</li>"
            "</ul>"
        )

    def closeEvent(self, event: QCloseEvent) -> None:
        self._timer.stop()
        self._collector.stop()
        if hasattr(self, "tray_icon"):
            self.tray_icon.hide()
        logger.info("Приложение закрыто")
        event.accept()
