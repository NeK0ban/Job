"""Tests for config package."""

import os
import tempfile

import pytest

from config.settings import Settings, Thresholds


def test_default_settings():
    s = Settings()
    assert s.thresholds.cpu_warning == 70.0
    assert s.thresholds.cpu_critical == 90.0
    assert s.thresholds.memory_warning == 75.0
    assert s.thresholds.memory_critical == 90.0


def test_thresholds_defaults():
    t = Thresholds()
    assert t.cpu_warning == 70.0
    assert t.cpu_critical == 90.0
    assert t.memory_warning == 75.0
    assert t.memory_critical == 90.0
    assert t.disk_warning == 80.0
    assert t.disk_critical == 95.0


def test_thresholds_custom():
    t = Thresholds(cpu_warning=80.0, cpu_critical=95.0, memory_warning=85.0)
    assert t.cpu_warning == 80.0
    assert t.cpu_critical == 95.0
    assert t.memory_warning == 85.0


def test_settings_log_level():
    s = Settings(log_level="DEBUG")
    assert s.log_level == "DEBUG"


def test_settings_db_path():
    s = Settings(db_path="/tmp/test.db")
    assert s.db_path == "/tmp/test.db"


def test_settings_thresholds_is_dataclass():
    from dataclasses import fields
    s = Settings()
    field_names = [f.name for f in fields(s.thresholds)]
    assert "cpu_warning" in field_names
    assert "cpu_critical" in field_names
    assert "memory_warning" in field_names
    assert "memory_critical" in field_names
    assert "disk_warning" in field_names
    assert "disk_critical" in field_names


def test_settings_is_dataclass():
    from dataclasses import fields
    field_names = [f.name for f in fields(Settings)]
    assert "log_level" in field_names
    assert "db_path" in field_names
    assert "thresholds" in field_names
    assert "auth_enabled" in field_names
    assert "audit_enabled" in field_names
    assert "protected_processes" in field_names
