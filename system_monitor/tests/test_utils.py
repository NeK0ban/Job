"""Tests for utils package."""

import os
import tempfile
import time

# ===================== constants =====================


def test_app_name():
    from utils.constants import APP_NAME
    assert APP_NAME == "System Monitor"


def test_app_version():
    from utils.constants import APP_VERSION
    assert isinstance(APP_VERSION, str)
    assert "." in APP_VERSION


# ===================== exceptions =====================


def test_exception_hierarchy():
    from utils.exceptions import (
        SystemMonitorError,
        AuthenticationError,
        StorageError,
        ValidationError,
        ProcessGuardError,
        EncryptionError,
    )
    assert issubclass(AuthenticationError, SystemMonitorError)
    assert issubclass(StorageError, SystemMonitorError)
    assert issubclass(ValidationError, SystemMonitorError)
    assert issubclass(ProcessGuardError, SystemMonitorError)
    assert issubclass(EncryptionError, SystemMonitorError)


def test_exception_message():
    from utils.exceptions import SystemMonitorError
    e = SystemMonitorError("test message")
    assert str(e) == "test message"


# ===================== formatters =====================


def test_format_bytes_zero():
    from utils.formatters import format_bytes
    assert format_bytes(0) == "0.0 B"


def test_format_bytes_kb():
    from utils.formatters import format_bytes
    assert format_bytes(1024) == "1.0 KB"


def test_format_bytes_mb():
    from utils.formatters import format_bytes
    assert format_bytes(1024**2) == "1.0 MB"


def test_format_bytes_gb():
    from utils.formatters import format_bytes
    assert format_bytes(1024**3) == "1.0 GB"


def test_format_bytes_tb():
    from utils.formatters import format_bytes
    assert format_bytes(1024**4) == "1.0 TB"


def test_format_bytes_negative():
    from utils.formatters import format_bytes
    assert format_bytes(-1024) == "-1.0 KB"


def test_format_bytes_fractional():
    from utils.formatters import format_bytes
    result = format_bytes(1536)
    assert "1.5 KB" in result


def test_format_percent():
    from utils.formatters import format_percent
    assert format_percent(0.0) == "0.0%"
    assert format_percent(75.3) == "75.3%"
    assert format_percent(100.0) == "100.0%"


def test_format_duration_zero():
    from utils.formatters import format_duration
    assert format_duration(0) == "0s"


def test_format_duration_seconds():
    from utils.formatters import format_duration
    assert format_duration(45) == "45s"


def test_format_duration_minutes():
    from utils.formatters import format_duration
    result = format_duration(90)
    assert "1m" in result
    assert "30s" in result


def test_format_duration_hours():
    from utils.formatters import format_duration
    result = format_duration(3661)
    assert "1h" in result
    assert "1m" in result
    assert "1s" in result


def test_format_duration_days():
    from utils.formatters import format_duration
    result = format_duration(90061)
    assert "1d" in result


def test_format_rate():
    from utils.formatters import format_rate
    assert format_rate(0) == "0.0 B/s"
    assert format_rate(1024) == "1.0 KB/s"
    assert format_rate(1024**2) == "1.0 MB/s"


# ===================== helpers =====================


def test_get_platform():
    from utils.helpers import get_platform
    assert get_platform() in ("windows", "linux", "darwin")


def test_is_windows():
    from utils.helpers import is_windows
    assert isinstance(is_windows(), bool)


# ===================== logger =====================


def test_setup_logger():
    from utils.logger import setup_logger
    logger = setup_logger("DEBUG", console_output=True)
    assert logger is not None
    logger.info("test message")


def test_get_logger():
    from utils.logger import get_logger
    logger = get_logger("test_module")
    assert logger is not None
    logger.info("test")
