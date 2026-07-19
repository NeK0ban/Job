"""Управление процессами."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

import psutil


@dataclass
class ProcessInfo:
    pid: int
    name: str
    status: str
    cpu_percent: float
    memory_percent: float
    memory_rss: int
    create_time: float


class ProcessManager:
    def __init__(self, protected: Optional[list[str]] = None) -> None:
        self.logger = logging.getLogger("system_monitor.process_manager")
        self.protected = protected or []

    def list_processes(self) -> list[ProcessInfo]:
        procs: list[ProcessInfo] = []
        for p in psutil.process_iter(["pid", "name", "status", "cpu_percent", "memory_percent", "memory_info", "create_time"]):
            try:
                info = p.info
                procs.append(ProcessInfo(
                    pid=info["pid"],
                    name=info["name"],
                    status=info["status"],
                    cpu_percent=info["cpu_percent"] or 0.0,
                    memory_percent=info["memory_percent"] or 0.0,
                    memory_rss=info["memory_info"].rss if info["memory_info"] else 0,
                    create_time=info["create_time"],
                ))
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return procs

    def is_protected(self, name: str) -> bool:
        return name in self.protected

    def kill_process(self, pid: int) -> bool:
        try:
            p = psutil.Process(pid)
            if self.is_protected(p.name()):
                self.logger.warning("Попытка убить защищённый процесс: %s", p.name())
                return False
            p.terminate()
            return True
        except psutil.NoSuchProcess:
            return False
