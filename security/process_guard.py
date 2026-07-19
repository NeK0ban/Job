"""Защита процессов."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

import psutil


@dataclass
class GuardRule:
    process_name: str
    min_restart_delay: int = 30
    max_restarts: int = 3
    restart_count: int = 0


class ProcessGuard:
    def __init__(self) -> None:
        self.logger = logging.getLogger("system_monitor.process_guard")
        self._rules: dict[str, GuardRule] = {}

    def add_rule(self, rule: GuardRule) -> None:
        self._rules[rule.process_name] = rule

    def is_guarded(self, process_name: str) -> bool:
        return process_name in self._rules

    def check_and_restart(self, process_name: str, pid: int) -> Optional[int]:
        rule = self._rules.get(process_name)
        if not rule:
            return None
        try:
            p = psutil.Process(pid)
            if p.status() == psutil.STATUS_ZOMBIE:
                if rule.restart_count >= rule.max_restarts:
                    self.logger.error("Превышен лимит перезапусков: %s", process_name)
                    return None
                rule.restart_count += 1
                p.terminate()
                self.logger.info("Перезапуск процесса: %s (попытка %d)", process_name, rule.restart_count)
                return pid
        except psutil.NoSuchProcess:
            pass
        return None
