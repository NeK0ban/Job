"""GUI модуль — графический интерфейс на PyQt6."""

from .main_window import MainWindow
from .dashboard import Dashboard
from .process_table import ProcessTable
from .system_stats import SystemStats
from .settings_dialog import SettingsDialog
from .auth_dialog import AuthDialog

__all__ = [
    "MainWindow",
    "Dashboard",
    "ProcessTable",
    "SystemStats",
    "SettingsDialog",
    "AuthDialog",
]
