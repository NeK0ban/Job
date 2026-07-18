"""Система оповещений."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Callable, Optional


class AlertLevel(Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class Alert:
    level: AlertLevel
    message: str
    timestamp: datetime
    source: str


class AlertManager:
    def __init__(self) -> None:
        self.logger = logging.getLogger("system_monitor.alerts")
        self._handlers: list[Callable[[Alert], None]] = []
        self._history: list[Alert] = []

    def add_handler(self, handler: Callable[[Alert], None]) -> None:
        self._handlers.append(handler)

    def fire(self, level: AlertLevel, message: str, source: str = "system") -> Alert:
        alert = Alert(level=level, message=message, timestamp=datetime.now(), source=source)
        self._history.append(alert)
        for h in self._handlers:
            try:
                h(alert)
            except Exception:
                self.logger.exception("Ошибка в обработчике оповещений")
        return alert

    def get_history(self, limit: int = 100) -> list[Alert]:
        return self._history[-limit:]
