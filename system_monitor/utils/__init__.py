"""Utils модуль — утилиты, логирование, форматирование."""

from .logger import setup_logger, get_logger
from .formatters import format_bytes, format_duration, format_percent, format_rate
from .helpers import get_platform, is_windows, is_linux, is_macos
from .constants import APP_NAME, APP_VERSION, LOG_FORMAT, LOG_DATE_FORMAT
from .exceptions import (
    SystemMonitorError,
    AuthenticationError,
    StorageError,
    ValidationError,
    ProcessGuardError,
    EncryptionError,
)

__all__ = [
    "setup_logger",
    "get_logger",
    "format_bytes",
    "format_duration",
    "format_percent",
    "format_rate",
    "get_platform",
    "is_windows",
    "is_linux",
    "is_macos",
    "APP_NAME",
    "APP_VERSION",
    "LOG_FORMAT",
    "LOG_DATE_FORMAT",
    "SystemMonitorError",
    "AuthenticationError",
    "StorageError",
    "ValidationError",
    "ProcessGuardError",
    "EncryptionError",
]
