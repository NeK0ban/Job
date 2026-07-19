"""Информация о железе."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import psutil


@dataclass
class CPUInfo:
    brand: str
    cores_physical: int
    cores_logical: int
    freq_current: float
    freq_max: float


@dataclass
class MemoryInfo:
    total: int
    available: int
    swap_total: int
    swap_used: int


@dataclass
class DiskInfo:
    device: str
    mountpoint: str
    total: int
    used: int
    fstype: str


class HardwareInfo:
    def __init__(self) -> None:
        self.logger = logging.getLogger("system_monitor.hardware")

    def get_cpu(self) -> CPUInfo:
        freq = psutil.cpu_freq()
        return CPUInfo(
            brand="Unknown",
            cores_physical=psutil.cpu_count(logical=False) or 0,
            cores_logical=psutil.cpu_count(logical=True) or 0,
            freq_current=freq.current if freq else 0.0,
            freq_max=freq.max if freq else 0.0,
        )

    def get_memory(self) -> MemoryInfo:
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        return MemoryInfo(
            total=mem.total,
            available=mem.available,
            swap_total=swap.total,
            swap_used=swap.used,
        )

    def get_disks(self) -> list[DiskInfo]:
        disks: list[DiskInfo] = []
        for part in psutil.disk_partitions():
            try:
                usage = psutil.disk_usage(part.mountpoint)
                disks.append(DiskInfo(
                    device=part.device,
                    mountpoint=part.mountpoint,
                    total=usage.total,
                    used=usage.used,
                    fstype=part.fstype,
                ))
            except PermissionError:
                continue
        return disks
