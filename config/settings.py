"""Загрузчик конфигурации."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


CONFIG_DIR = Path(__file__).parent
PROJECT_ROOT = CONFIG_DIR.parent


@dataclass
class Thresholds:
    cpu_warning: float = 70.0
    cpu_critical: float = 90.0
    memory_warning: float = 75.0
    memory_critical: float = 90.0
    disk_warning: float = 80.0
    disk_critical: float = 95.0


@dataclass
class Settings:
    log_level: str = "INFO"
    db_path: str = str(PROJECT_ROOT / "data" / "monitor.db")
    thresholds: Thresholds = field(default_factory=Thresholds)
    protected_processes: list[str] = field(default_factory=list)
    auth_enabled: bool = True
    audit_enabled: bool = True

    def __post_init__(self) -> None:
        self._load_from_env()
        self._load_yaml()

    def _load_from_env(self) -> None:
        self.log_level = os.getenv("SYSTEM_MONITOR_LOG_LEVEL", self.log_level)
        self.db_path = os.getenv("SYSTEM_MONITOR_DB_PATH", self.db_path)
        self.auth_enabled = os.getenv("SYSTEM_MONITOR_AUTH", "true").lower() == "true"

    def _load_yaml(self) -> None:
        thresholds_path = CONFIG_DIR / "thresholds.yaml"
        if thresholds_path.exists():
            with open(thresholds_path, encoding="utf-8") as f:
                data: dict[str, Any] = yaml.safe_load(f) or {}
            t = data.get("thresholds", {})
            self.thresholds = Thresholds(
                cpu_warning=t.get("cpu_warning", self.thresholds.cpu_warning),
                cpu_critical=t.get("cpu_critical", self.thresholds.cpu_critical),
                memory_warning=t.get("memory_warning", self.thresholds.memory_warning),
                memory_critical=t.get("memory_critical", self.thresholds.memory_critical),
                disk_warning=t.get("disk_warning", self.thresholds.disk_warning),
                disk_critical=t.get("disk_critical", self.thresholds.disk_critical),
            )

        protected_path = CONFIG_DIR / "protected_processes.yaml"
        if protected_path.exists():
            with open(protected_path, encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            self.protected_processes = data.get("processes", [])
