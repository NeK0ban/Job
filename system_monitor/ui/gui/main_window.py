"""Главное окно приложения System Monitor.

Оптимизированная версия:
- get_snapshot() вызывается 1 раз — все данные уже в кэше
- check_thresholds() использует кэш — 0ms
- process_table обновляется каждые 3 цикла (не каждый)
- Импорт datetime вынесен наверх
"""

from __future__ import annotations

import logging
import sys
from datetime import datetime
from typing import Optional

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QCloseEvent, QIcon, QKeySequence, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QPlainTextEdit,
    QStatusBar,
    QSystemTrayIcon,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from core import SystemMonitor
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

        self._monitor = SystemMonitor()

        self.setWindowTitle("System Monitor v0.1.0")
        self.setMinimumSize(1100, 700)
        self.resize(1200, 750)

        # Таймер обновления (до _setup_menu)
        self._refresh_interval_ms = 2000
        self._refresh_counter = 0

        self._setup_ui()
        self._setup_menu()
        self._setup_status_bar()
        self._setup_tray()
        self._setup_shortcuts()

        # Таймер
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_data)
        self._timer.start(self._refresh_interval_ms)

        self._refresh_data()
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

        self.settings_widget = QWidget()
        self.settings_layout = QVBoxLayout(self.settings_widget)
        settings_label = QLabel("Настройки доступны через меню: Settings - Preferences")
        settings_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.settings_layout.addWidget(settings_label)
        self.tabs.addTab(self.settings_widget, "Settings")

        # Вкладка ошибок (временная)
        self.errors_widget = QWidget()
        self.errors_layout = QVBoxLayout(self.errors_widget)
        self.errors_log = QPlainTextEdit()
        self.errors_log.setReadOnly(True)
        self.errors_log.setMaximumBlockCount(500)
        self.errors_log.setStyleSheet("background-color: #1e1e1e; color: #d4d4d4; font-family: Consolas, monospace;")
        self.errors_clear_btn = QLabel("Ошибки системы (временная вкладка)")
        self.errors_clear_btn.setStyleSheet("color: #f39c12; font-weight: bold; padding: 4px;")
        self.errors_layout.addWidget(self.errors_clear_btn)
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
        refresh_action.triggered.connect(self._refresh_data)
        view_menu.addAction(refresh_action)

        view_menu.addSeparator()

        interval_menu = view_menu.addMenu("&Refresh Interval")
        for ms, label in [(1000, "1 sec"), (2000, "2 sec"), (5000, "5 sec"), (10000, "10 sec")]:
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(ms == self._refresh_interval_ms)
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

    def _refresh_data(self) -> None:
        """Обновляет данные на всех вкладках.

        Оптимизация:
        - Все данные берутся из кэша (0ms)
        - process_table обновляется каждые 3 цикла
        """
        try:
            # Все данные из кэша — мгновенно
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

            # Process table — обновляется реже (каждые 3-й цикл)
            self._refresh_counter += 1
            if self._refresh_counter >= 3:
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

            # Tray tooltip
            if hasattr(self, "tray_icon"):
                self.tray_icon.setToolTip(
                    f"CPU: {cpu.get('percent_total', 0):.0f}% | "
                    f"RAM: {ram.get('percent', 0):.0f}% | "
                    f"Disk: {disk.get('percent', 0):.0f}%"
                )

            self.data_updated.emit(data)

        except Exception as e:
            logger.error("Ошибка обновления: %s", e)
            self.status_label.setText(f"Error: {e}")
            self._log_error(str(e))

    def _log_error(self, msg: str) -> None:
        """Добавляет сообщение во вкладку ошибок."""
        from datetime import datetime
        ts = datetime.now().strftime("%H:%M:%S")
        self.errors_log.appendPlainText(f"[{ts}] {msg}")

    def _set_refresh_interval(self, ms: int) -> None:
        self._refresh_interval_ms = ms
        self._timer.start(ms)
        logger.info("Интервал обновления: %d ms", ms)

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self)
        dialog.exec()

    def _show_about(self) -> None:
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.about(
            self,
            "About System Monitor",
            "<h3>System Monitor v0.1.0</h3>"
            "<p>Professional system resource monitoring tool.</p>"
            "<ul>"
            "<li>CPU, RAM, GPU, Disk, Network monitoring</li>"
            "<li>Process management</li>"
            "<li>Real-time charts</li>"
            "<li>Alert system</li>"
            "</ul>"
        )

    def closeEvent(self, event: QCloseEvent) -> None:
        self._timer.stop()
        self._monitor.close()
        if hasattr(self, "tray_icon"):
            self.tray_icon.hide()
        logger.info("Приложение закрыто")
        event.accept()
