"""Модели БД (SQLAlchemy - опционально)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class SystemSnapshotModel:
    id: Optional[int] = None
    timestamp: str = ""
    cpu_percent: float = 0.0
    memory_percent: float = 0.0
    memory_used: int = 0
    memory_total: int = 0
    disk_percent: float = 0.0
    disk_used: int = 0
    disk_total: int = 0
    net_sent: int = 0
    net_recv: int = 0


@dataclass
class AlertModel:
    id: Optional[int] = None
    timestamp: str = ""
    level: str = ""
    message: str = ""
    source: str = ""
