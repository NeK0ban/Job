"""Главное окно — Glassmorphism UI с градиентным фоном и фоновыми blobs."""

from __future__ import annotations

import logging
import math
import time
from datetime import datetime
from typing import Optional

from PyQt6.QtCore import Qt, QTimer, QThread, QPointF, pyqtSignal
from PyQt6.QtGui import (
    QAction, QCloseEvent, QIcon, QKeySequence, QPixmap,
    QColor, QRadialGradient, QBrush, QPainter, QPaintEvent,
)
from PyQt6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QMenu,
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
from .theme import (
    ACCENT_BLUE,
    ACCENT_PURPLE,
    BG_GRADIENT_END,
    BG_GRADIENT_START,
    FONT_FAMILY,
    RADIUS_CARD,
    STYLE_MENU_BAR,
    STYLE_STATUS_BAR,
    STYLE_TAB_WIDGET,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    TEXT_MUTED,
)

logger = logging.getLogger("system_monitor.gui.main")


class BackgroundBlobs(QWidget):
    """Виджет-фон с мягкими цветовыми пятнами (blobs)."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._animate)
        self._timer.start(80)
        # Позиции и цвета blob'ов
        self._blobs = [
            {"x": 0.15, "y": 0.25, "r": 280, "color": QColor(167, 139, 250, 28), "speed": 0.3},
            {"x": 0.82, "y": 0.18, "r": 240, "color": QColor(96, 165, 250, 22), "speed": 0.2},
            {"x": 0.50, "y": 0.75, "r": 320, "color": QColor(139, 92, 246, 20), "speed": 0.25},
            {"x": 0.25, "y": 0.80, "r": 200, "color": QColor(244, 114, 182, 16), "speed": 0.15},
        ]

    def _animate(self) -> None:
        self._phase += 0.02
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()

        # Градиентный фон
        from PyQt6.QtGui import QLinearGradient
        bg = QLinearGradient(0, 0, w, h)
        bg.setColorAt(0, QColor(BG_GRADIENT_START))
        bg.setColorAt(1, QColor(BG_GRADIENT_END))
        p.fillRect(0, 0, w, h, bg)

        # Blobs
        for blob in self._blobs:
            bx = blob["x"] * w + math.sin(self._phase * blob["speed"]) * 40
            by = blob["y"] * h + math.cos(self._phase * blob["speed"] * 0.7) * 30
            r = blob["r"]
            grad = QRadialGradient(bx, by, r)
            c = blob["color"]
            grad.setColorAt(0, QColor(c.red(), c.green(), c.blue(), c.alpha()))
            grad.setColorAt(0.5, QColor(c.red(), c.green(), c.blue(), c.alpha() // 2))
            grad.setColorAt(1, QColor(c.red(), c.green(), c.blue(), 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(grad))
            p.drawEllipse(QPointF(bx, by), r, r)

        p.end()


class _ProcessWorker(QThread):
    """Фоновый поток для обновления таблицы процессов."""

    finished = pyqtSignal(list)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

    def run(self) -> None:
        import psutil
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
        self.finished.emit(procs)


class MainWindow(QMainWindow):
    """Главное окно — Glassmorphism с градиентным фоном."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._collector = DataCollector(interval_ms=1000)
        self._collector.start()
        self._monitor = SystemMonitor(collector=self._collector)

        self.setWindowTitle("System Monitor v0.1.0")
        self.setMinimumSize(1100, 700)
        self.resize(1200, 750)

        self._gui_refresh_ms = 1000
        self._refresh_counter = 0
        self._process_worker: Optional[_ProcessWorker] = None

        self._setup_ui()
        self._setup_menu()
        self._setup_status_bar()
        self._setup_tray()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._refresh_gui)
        self._timer.start(self._gui_refresh_ms)

        self._refresh_gui()
        logger.info("Главное окно инициализировано")

    def _setup_ui(self) -> None:
        self.setStyleSheet("QMainWindow { background: transparent; }")

        central = QWidget()
        central.setStyleSheet("background: transparent;")
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)

        # Background blobs
        self._bg_blobs = BackgroundBlobs(self)
        self._bg_blobs.lower()

        # Content container
        content = QWidget()
        content.setStyleSheet("background: transparent;")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(12, 6, 12, 6)

        # Tabs
        self.tabs = QTabWidget()
        self.tabs.setStyleSheet(STYLE_TAB_WIDGET)
        self.tabs.setTabPosition(QTabWidget.TabPosition.North)

        self.dashboard = Dashboard(self._monitor)
        self.tabs.addTab(self.dashboard, "\u2302 Dashboard")

        self.process_table = ProcessTable(self._monitor)
        self.tabs.addTab(self.process_table, "\u2630 Processes")

        self.system_stats = SystemStats(self._monitor)
        self.tabs.addTab(self.system_stats, "\u2699 System Info")

        self.settings_widget = QWidget()
        self.settings_widget.setStyleSheet("background: transparent;")
        settings_layout = QVBoxLayout(self.settings_widget)
        settings_label = QLabel("Open Settings via menu: Settings \u2192 Preferences")
        settings_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        settings_label.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 14px; border: none;")
        settings_layout.addWidget(settings_label)
        self.tabs.addTab(self.settings_widget, "\u2699 Settings")

        content_layout.addWidget(self.tabs)
        layout.addWidget(content)

    def _setup_menu(self) -> None:
        self.setStyleSheet(self.styleSheet() + STYLE_MENU_BAR)
        menubar = self.menuBar()
        menubar.setStyleSheet(STYLE_MENU_BAR)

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
        self.status_bar.setStyleSheet(STYLE_STATUS_BAR)
        self.setStatusBar(self.status_bar)

        self.status_label = QLabel("Ready")
        self.status_label.setStyleSheet(f"color: {TEXT_SECONDARY}; border: none;")
        self.time_label = QLabel("")
        self.time_label.setStyleSheet(f"color: {TEXT_MUTED}; border: none;")
        self.version_label = QLabel("v0.1.0")
        self.version_label.setStyleSheet(f"color: {TEXT_MUTED}; border: none;")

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

    def _refresh_gui(self) -> None:
        try:
            t0 = time.monotonic()
            d = self._monitor._collector.get_data()

            cpu = {
                "percent_total": d.cpu_percent,
                "freq_current": d.cpu_freq_current,
                "cores_logical": d.cpu_cores_logical,
                "load_avg": d.cpu_load_avg,
                "temperature": d.cpu_temperature,
            }
            ram = {
                "total": d.ram_total, "used": d.ram_used,
                "percent": d.ram_percent,
            }
            gpu = {
                "available": d.gpu_available, "name": d.gpu_name,
                "percent": d.gpu_percent, "temperature": d.gpu_temperature,
            }
            disk = {
                "total": d.disk_total, "used": d.disk_used,
                "free": d.disk_free, "percent": d.disk_percent,
                "partitions": d.disk_partitions,
            }
            disk_io = {
                "read_rate": d.disk_read_rate, "write_rate": d.disk_write_rate,
            }
            net = {
                "bytes_sent": d.net_bytes_sent, "bytes_recv": d.net_bytes_recv,
                "connections_count": d.net_connections,
            }

            data = {
                "cpu": cpu, "ram": ram, "gpu": gpu,
                "disk": disk, "disk_usage": disk,
                "disk_io": disk_io, "network": net,
            }

            self.dashboard.update_data(data)
            self.system_stats.update_data(data)

            # Process table — фоном каждые 3 сек
            self._refresh_counter += 1
            if self._refresh_counter >= 3 and self._process_worker is None:
                self._refresh_counter = 0
                self._start_process_refresh()

            # Alerts
            alerts = self._monitor.check_thresholds()
            if alerts:
                critical = [a for a in alerts if a["level"] == "CRITICAL"]
                if critical:
                    self.status_label.setText("\u26a0 CRITICAL: " + critical[0]["message"])
                    self.status_label.setStyleSheet("color: #f87171; font-weight: bold; border: none; font-size: 12px;")
                else:
                    self.status_label.setText("\u26a0 Warning: " + alerts[0]["message"])
                    self.status_label.setStyleSheet("color: #fb923c; border: none; font-size: 12px;")
            else:
                self.status_label.setText("\u2713 System OK")
                self.status_label.setStyleSheet("color: #34d399; border: none; font-size: 12px;")

            self.time_label.setText(datetime.now().strftime("%H:%M:%S"))

            if hasattr(self, "tray_icon"):
                self.tray_icon.setToolTip(
                    f"CPU: {cpu.get('percent_total', 0):.0f}% | "
                    f"RAM: {ram.get('percent', 0):.0f}% | "
                    f"Disk: {disk.get('percent', 0):.0f}%"
                )

            elapsed_ms = (time.monotonic() - t0) * 1000
            logger.info("GUI refresh: %.1fms", elapsed_ms)

        except Exception as e:
            logger.error("Ошибка обновления: %s", e)
            self.status_label.setText(f"Error: {e}")
            self.status_label.setStyleSheet(f"color: #f87171; border: none;")

    def _start_process_refresh(self) -> None:
        self._process_worker = _ProcessWorker(self)
        self._process_worker.finished.connect(self._on_processes_loaded)
        self._process_worker.start()

    def _on_processes_loaded(self, procs: list) -> None:
        self.process_table.update_processes(procs)
        self._process_worker = None

    def _set_refresh_interval(self, ms: int) -> None:
        self._gui_refresh_ms = ms
        self._timer.start(ms)
        logger.info("Интервал GUI: %d ms", ms)

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self._collector, parent=self)
        dialog.exec()

    def _show_about(self) -> None:
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.about(
            self,
            "About System Monitor",
            "<h3>System Monitor v0.1.0</h3>"
            "<p>Glassmorphism UI with background data collection.</p>"
        )

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if hasattr(self, "_bg_blobs"):
            self._bg_blobs.resize(self.width(), self.height())

    def closeEvent(self, event: QCloseEvent) -> None:
        self._timer.stop()
        if self._process_worker and self._process_worker.isRunning():
            self._process_worker.quit()
            self._process_worker.wait(1000)
        self._collector.stop()
        if hasattr(self, "tray_icon"):
            self.tray_icon.hide()
        logger.info("Приложение закрыто")
        event.accept()
