"""Главное окно приложения System Monitor.

Предоставляет:
- Menu Bar (File, View, Settings, Help)
- Tab Widget (Dashboard, Processes, System Info, Settings)
- Status Bar (время, статус, версия)
- Горячие клавиши (F5, Ctrl+Q)
- Tray icon
- Темная тема
"""

from __future__ import annotations

import logging
import sys
from typing import Optional

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QCloseEvent, QIcon, QKeySequence, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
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

    # Сигнал обновления данных
    data_updated = pyqtSignal(dict)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        # Ядро мониторинга
        self._monitor = SystemMonitor()

        # Настройка окна
        self.setWindowTitle("System Monitor v0.1.0")
        self.setMinimumSize(1100, 700)
        self.resize(1200, 750)

        # Таймер обновления (до _setup_menu, т.к. меню ссылается на _refresh_interval_ms)
        self._refresh_interval_ms = 2000
        self._timer = QTimer(self)

        # Центральный виджет
        self._setup_ui()

        # Меню
        self._setup_menu()

        # Статус-бар
        self._setup_status_bar()

        # Tray icon
        self._setup_tray()

        # Горячие клавиши
        self._setup_shortcuts()
        self._timer.timeout.connect(self._refresh_data)
        self._timer.start(self._refresh_interval_ms)

        # Первое обновление
        self._refresh_data()

        logger.info("Главное окно инициализировано")

    # -------------------------------------------------------------------
    # UI
    # -------------------------------------------------------------------

    def _setup_ui(self) -> None:
        """Создаёт центральный виджет с вкладками."""
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(4, 4, 4, 4)

        # Табы
        self.tabs = QTabWidget()
        self.tabs.setTabPosition(QTabWidget.TabPosition.North)
        self.tabs.setMovable(False)

        # Dashboard
        self.dashboard = Dashboard(self._monitor)
        self.tabs.addTab(self.dashboard, "Dashboard")

        # Processes
        self.process_table = ProcessTable(self._monitor)
        self.tabs.addTab(self.process_table, "Processes")

        # System Info
        self.system_stats = SystemStats(self._monitor)
        self.tabs.addTab(self.system_stats, "System Info")

        # Settings placeholder
        self.settings_widget = QWidget()
        self.settings_layout = QVBoxLayout(self.settings_widget)
        settings_label = QLabel("Настройки доступны через меню: Settings → Preferences")
        settings_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.settings_layout.addWidget(settings_label)
        self.tabs.addTab(self.settings_widget, "Settings")

        layout.addWidget(self.tabs)

    # -------------------------------------------------------------------
    # Menu Bar
    # -------------------------------------------------------------------

    def _setup_menu(self) -> None:
        """Создаёт Menu Bar."""
        menubar = self.menuBar()

        # File
        file_menu = menubar.addMenu("&File")

        exit_action = QAction("E&xit", self)
        exit_action.setShortcut(QKeySequence("Ctrl+Q"))
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        # View
        view_menu = menubar.addMenu("&View")

        refresh_action = QAction("&Refresh Now", self)
        refresh_action.setShortcut(QKeySequence("F5"))
        refresh_action.triggered.connect(self._refresh_data)
        view_menu.addAction(refresh_action)

        view_menu.addSeparator()

        # Подменю интервала обновления
        interval_menu = view_menu.addMenu("&Refresh Interval")
        for ms, label in [(1000, "1 sec"), (2000, "2 sec"), (5000, "5 sec"), (10000, "10 sec")]:
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(ms == self._refresh_interval_ms)
            action.triggered.connect(lambda checked, m=ms: self._set_refresh_interval(m))
            interval_menu.addAction(action)

        # Settings
        settings_menu = menubar.addMenu("&Settings")

        preferences_action = QAction("&Preferences...", self)
        preferences_action.setShortcut(QKeySequence("Ctrl+,"))
        preferences_action.triggered.connect(self._open_settings)
        settings_menu.addAction(preferences_action)

        # Help
        help_menu = menubar.addMenu("&Help")

        about_action = QAction("&About", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

    # -------------------------------------------------------------------
    # Status Bar
    # -------------------------------------------------------------------

    def _setup_status_bar(self) -> None:
        """Создаёт Status Bar."""
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        self.status_label = QLabel("Ready")
        self.time_label = QLabel("")
        self.version_label = QLabel("v0.1.0")

        self.status_bar.addWidget(self.status_label, 1)
        self.status_bar.addWidget(self.time_label)
        self.status_bar.addPermanentWidget(self.version_label)

    # -------------------------------------------------------------------
    # Tray Icon
    # -------------------------------------------------------------------

    def _setup_tray(self) -> None:
        """Создаёт системный трей-икон."""
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setToolTip("System Monitor")

        # Простой pixmap вместо иконки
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
        """Обработчик клика по трей-икону."""
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.showNormal()
            self.activateWindow()

    # -------------------------------------------------------------------
    # Shortcuts
    # -------------------------------------------------------------------

    def _setup_shortcuts(self) -> None:
        """Горячие клавиши настраиваются через Menu Bar."""
        pass

    # -------------------------------------------------------------------
    # Обновление данных
    # -------------------------------------------------------------------

    def _refresh_data(self) -> None:
        """Обновляет данные на всех вкладках."""
        try:
            snapshot = self._monitor.get_snapshot()
            data = {
                "snapshot": snapshot,
                "cpu": self._monitor.get_cpu_usage(),
                "ram": self._monitor.get_ram_usage(),
                "gpu": self._monitor.get_gpu_usage(),
                "disk": self._monitor.get_disk_usage(),
                "disk_io": self._monitor.get_disk_io(),
                "network": self._monitor.get_network_io(),
            }

            # Обновление Dashboard
            self.dashboard.update_data(data)

            # Обновление Process Table
            self.process_table.refresh()

            # Обновление System Info
            self.system_stats.update_data(data)

            # Статус-бар
            from datetime import datetime
            now = datetime.now().strftime("%H:%M:%S")
            self.time_label.setText(f"Updated: {now}")

            # Алерты
            alerts = self._monitor.check_thresholds()
            if alerts:
                critical = [a for a in alerts if a["level"] == "CRITICAL"]
                if critical:
                    self.status_label.setText(f"ALERT: {critical[0]['message']}")
                else:
                    self.status_label.setText(f"Warning: {alerts[0]['message']}")
            else:
                self.status_label.setText("System OK")

            # Tray tooltip
            if hasattr(self, "tray_icon"):
                snap = snapshot
                tooltip = (
                    f"CPU: {snap.cpu.percent_total:.0f}% | "
                    f"RAM: {snap.memory.percent:.0f}% | "
                    f"Disk: {snap.disk.usage_percent:.0f}%"
                )
                self.tray_icon.setToolTip(tooltip)

            self.data_updated.emit(data)

        except Exception as e:
            logger.error("Ошибка обновления: %s", e)
            self.status_label.setText(f"Error: {e}")

    def _set_refresh_interval(self, ms: int) -> None:
        """Устанавливает интервал обновления."""
        self._refresh_interval_ms = ms
        self._timer.start(ms)
        logger.info("Интервал обновления: %d ms", ms)

    # -------------------------------------------------------------------
    # Диалоги
    # -------------------------------------------------------------------

    def _open_settings(self) -> None:
        """Открывает диалог настроек."""
        dialog = SettingsDialog(self)
        dialog.exec()

    def _show_about(self) -> None:
        """Показывает окно About."""
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.about(
            self,
            "About System Monitor",
            "<h3>System Monitor v0.1.0</h3>"
            "<p>Professional system resource monitoring tool.</p>"
            "<p>Features:</p>"
            "<ul>"
            "<li>CPU, RAM, GPU, Disk, Network monitoring</li>"
            "<li>Process management</li>"
            "<li>Real-time charts</li>"
            "<li>Alert system</li>"
            "</ul>"
        )

    # -------------------------------------------------------------------
    # Закрытие
    # -------------------------------------------------------------------

    def closeEvent(self, event: QCloseEvent) -> None:
        """Обработчик закрытия окна."""
        self._timer.stop()
        self._monitor.close()
        if hasattr(self, "tray_icon"):
            self.tray_icon.hide()
        logger.info("Приложение закрыто")
        event.accept()
