"""Анализ производительности."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from collections import deque

from .system_monitor import SystemSnapshot


@dataclass
class PerformanceTrend:
    cpu_avg: float = 0.0
    memory_avg: float = 0.0
    cpu_peak: float = 0.0
    memory_peak: float = 0.0
    samples: int = 0


class PerformanceAnalyzer:
    def __init__(self, window_size: int = 60) -> None:
        self.logger = logging.getLogger("system_monitor.performance")
        self._cpu_history: deque[float] = deque(maxlen=window_size)
        self._mem_history: deque[float] = deque(maxlen=window_size)

    def record(self, snapshot: SystemSnapshot) -> None:
        self._cpu_history.append(snapshot.cpu_percent)
        self._mem_history.append(snapshot.memory_percent)

    def get_trend(self) -> PerformanceTrend:
        if not self._cpu_history:
            return PerformanceTrend()
        return PerformanceTrend(
            cpu_avg=sum(self._cpu_history) / len(self._cpu_history),
            memory_avg=sum(self._mem_history) / len(self._mem_history),
            cpu_peak=max(self._cpu_history),
            memory_peak=max(self._mem_history),
            samples=len(self._cpu_history),
        )
