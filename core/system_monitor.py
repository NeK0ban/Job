"""Модуль мониторинга системных ресурсов.

Многопоточная архитектура:
- DataCollector работает в фоновом потоке
- SystemMonitor читает из thread-safe хранилища — 0ms блокировки
- GUI никогда не вызывает psutil напрямую
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any, Optional

from .collector import CollectedData, DataCollector

logger = logging.getLogger("system_monitor.core.monitor")


@dataclass(frozen=True, slots=True)
class CpuInfo:
    percent_total: float
    percent_per_core: list[float]
    freq_current: float
    freq_max: float
    cores_physical: int
    cores_logical: int
    load_avg_1m: float
    load_avg_5m: float
    load_avg_15m: float
    temperature: Optional[float]


@dataclass(frozen=True, slots=True)
class MemoryInfo:
    total: int
    used: int
    available: int
    percent: float
    swap_total: int
    swap_used: int
    swap_percent: float


@dataclass(frozen=True, slots=True)
class GpuInfo:
    available: bool
    name: str = ""
    percent: float = 0.0
    memory_total: int = 0
    memory_used: int = 0
    memory_percent: float = 0.0
    temperature: int = 0
    power_watts: float = 0.0
    fan_speed: int = 0


@dataclass(frozen=True, slots=True)
class DiskPartitionInfo:
    device: str
    mountpoint: str
    fstype: str
    total: int
    used: int
    free: int
    percent: float


@dataclass(frozen=True, slots=True)
class DiskInfo:
    usage_percent: float
    usage_total: int
    usage_used: int
    usage_free: int
    read_bytes: int
    write_bytes: int
    read_count: int
    write_count: int
    partitions: list[DiskPartitionInfo]


@dataclass(frozen=True, slots=True)
class NetworkInfo:
    bytes_sent: int
    bytes_recv: int
    packets_sent: int
    packets_recv: int
    connections_count: int
    interfaces: dict[str, Any]


@dataclass(frozen=True, slots=True)
class SystemSnapshot:
    timestamp: float
    cpu: CpuInfo
    memory: MemoryInfo
    gpu: GpuInfo
    disk: DiskInfo
    network: NetworkInfo
    boot_time: float
    uptime_seconds: float


class SystemMonitor:
    """Многопоточный мониторинг системных ресурсов.

    - DataCollector собирает данные в фоновом потоке
    - get_*() методы читают из thread-safe хранилища — <1ms
    - GUI никогда не блокируется
    """

    def __init__(self, collector: Optional[DataCollector] = None) -> None:
        self._collector = collector or DataCollector()
        self._owns_collector = collector is None
        if self._owns_collector:
            self._collector.start()

    def wait_for_first_collection(self, timeout: float = 5.0) -> bool:
        """Блокируется до первого сбора данных или timeout."""
        return self._collector.wait_for_first_collection(timeout=timeout)

    def get_cpu_usage(self) -> dict[str, Any]:
        d = self._collector.get_data()
        return {
            "timestamp": d.timestamp,
            "percent_total": d.cpu_percent,
            "percent_per_core": d.cpu_per_core,
            "freq_current": d.cpu_freq_current,
            "freq_max": d.cpu_freq_max,
            "cores_physical": d.cpu_cores_physical,
            "cores_logical": d.cpu_cores_logical,
            "load_avg": d.cpu_load_avg,
            "temperature": d.cpu_temperature,
        }

    def get_ram_usage(self) -> dict[str, Any]:
        d = self._collector.get_data()
        return {
            "timestamp": d.timestamp,
            "total": d.ram_total,
            "used": d.ram_used,
            "available": d.ram_available,
            "percent": d.ram_percent,
            "swap_total": d.swap_total,
            "swap_used": d.swap_used,
            "swap_percent": d.swap_percent,
        }

    def get_gpu_usage(self) -> dict[str, Any]:
        d = self._collector.get_data()
        return {
            "timestamp": d.timestamp,
            "available": d.gpu_available,
            "name": d.gpu_name,
            "percent": d.gpu_percent,
            "memory_total": d.gpu_memory_total,
            "memory_used": d.gpu_memory_used,
            "memory_percent": round(d.gpu_memory_percent, 1),
            "temperature": d.gpu_temperature,
            "power_watts": round(d.gpu_power_watts, 1),
            "fan_speed": d.gpu_fan_speed,
        }

    def get_disk_usage(self) -> dict[str, Any]:
        d = self._collector.get_data()
        return {
            "timestamp": d.timestamp,
            "total": d.disk_total,
            "used": d.disk_used,
            "free": d.disk_free,
            "percent": d.disk_percent,
            "partitions": d.disk_partitions,
        }

    def get_disk_io(self) -> dict[str, Any]:
        d = self._collector.get_data()
        return {
            "timestamp": d.timestamp,
            "read_bytes": d.disk_read_bytes,
            "write_bytes": d.disk_write_bytes,
            "read_count": 0,
            "write_count": 0,
            "read_rate": d.disk_read_rate,
            "write_rate": d.disk_write_rate,
        }

    def get_network_io(self) -> dict[str, Any]:
        d = self._collector.get_data()
        return {
            "timestamp": d.timestamp,
            "bytes_sent": d.net_bytes_sent,
            "bytes_recv": d.net_bytes_recv,
            "packets_sent": d.net_packets_sent,
            "packets_recv": d.net_packets_recv,
            "connections_count": d.net_connections,
            "interfaces": d.net_interfaces,
        }

    def get_snapshot(self) -> SystemSnapshot:
        d = self._collector.get_data()
        return SystemSnapshot(
            timestamp=d.timestamp,
            cpu=CpuInfo(
                percent_total=d.cpu_percent,
                percent_per_core=d.cpu_per_core,
                freq_current=d.cpu_freq_current,
                freq_max=d.cpu_freq_max,
                cores_physical=d.cpu_cores_physical,
                cores_logical=d.cpu_cores_logical,
                load_avg_1m=d.cpu_load_avg[0],
                load_avg_5m=d.cpu_load_avg[1],
                load_avg_15m=d.cpu_load_avg[2],
                temperature=d.cpu_temperature,
            ),
            memory=MemoryInfo(
                total=d.ram_total,
                used=d.ram_used,
                available=d.ram_available,
                percent=d.ram_percent,
                swap_total=d.swap_total,
                swap_used=d.swap_used,
                swap_percent=d.swap_percent,
            ),
            gpu=GpuInfo(
                available=d.gpu_available,
                name=d.gpu_name,
                percent=d.gpu_percent,
                memory_total=d.gpu_memory_total,
                memory_used=d.gpu_memory_used,
                memory_percent=d.gpu_memory_percent,
                temperature=d.gpu_temperature,
                power_watts=d.gpu_power_watts,
                fan_speed=d.gpu_fan_speed,
            ),
            disk=DiskInfo(
                usage_percent=d.disk_percent,
                usage_total=d.disk_total,
                usage_used=d.disk_used,
                usage_free=d.disk_free,
                read_bytes=d.disk_read_bytes,
                write_bytes=d.disk_write_bytes,
                read_count=0,
                write_count=0,
                partitions=[
                    DiskPartitionInfo(**p) for p in d.disk_partitions
                ],
            ),
            network=NetworkInfo(
                bytes_sent=d.net_bytes_sent,
                bytes_recv=d.net_bytes_recv,
                packets_sent=d.net_packets_sent,
                packets_recv=d.net_packets_recv,
                connections_count=d.net_connections,
                interfaces=d.net_interfaces,
            ),
            boot_time=d.boot_time,
            uptime_seconds=d.uptime_seconds,
        )

    def check_thresholds(
        self,
        thresholds: Optional[dict[str, float]] = None,
    ) -> list[dict[str, str]]:
        if thresholds is None:
            thresholds = {
                "cpu_warning": 70.0, "cpu_critical": 90.0,
                "ram_warning": 70.0, "ram_critical": 85.0,
                "gpu_warning": 70.0, "gpu_critical": 90.0,
                "disk_warning": 75.0, "disk_critical": 95.0,
            }

        d = self._collector.get_data()
        alerts: list[dict[str, str]] = []

        if d.cpu_percent >= thresholds.get("cpu_critical", 90.0):
            alerts.append({"level": "CRITICAL", "message": f"CPU {d.cpu_percent:.1f}%"})
        elif d.cpu_percent >= thresholds.get("cpu_warning", 70.0):
            alerts.append({"level": "WARNING", "message": f"CPU {d.cpu_percent:.1f}%"})

        if d.ram_percent >= thresholds.get("ram_critical", 85.0):
            alerts.append({"level": "CRITICAL", "message": f"RAM {d.ram_percent:.1f}%"})
        elif d.ram_percent >= thresholds.get("ram_warning", 70.0):
            alerts.append({"level": "WARNING", "message": f"RAM {d.ram_percent:.1f}%"})

        if d.gpu_available:
            if d.gpu_percent >= thresholds.get("gpu_critical", 90.0):
                alerts.append({"level": "CRITICAL", "message": f"GPU {d.gpu_percent:.1f}%"})
            elif d.gpu_percent >= thresholds.get("gpu_warning", 70.0):
                alerts.append({"level": "WARNING", "message": f"GPU {d.gpu_percent:.1f}%"})

        if d.disk_percent >= thresholds.get("disk_critical", 95.0):
            alerts.append({"level": "CRITICAL", "message": f"DISK {d.disk_percent:.1f}%"})
        elif d.disk_percent >= thresholds.get("disk_warning", 75.0):
            alerts.append({"level": "WARNING", "message": f"DISK {d.disk_percent:.1f}%"})

        return alerts

    def clear_cache(self) -> None:
        """Совместимость — в многопоточной архитектуре кэш не нужен."""
        pass

    def close(self) -> None:
        if self._owns_collector:
            self._collector.stop()

    def __enter__(self) -> "SystemMonitor":
        return self

    def __exit__(self, *args) -> None:
        self.close()
