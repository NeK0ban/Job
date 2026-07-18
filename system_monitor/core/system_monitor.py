"""Модуль мониторинга системных ресурсов.

Оптимизированная версия:
- Неблокирующий сбор CPU (interval=None)
- Раздельный TTL кэш: быстрые метрики 1с, тяжёлые 5с
- net_connections кэшируется отдельно (5с TTL)
- check_thresholds использует уже собранные данные
"""

from __future__ import annotations

import logging
import sys
import time
from dataclasses import dataclass
from typing import Any, Optional

import psutil

logger = logging.getLogger("system_monitor.core.monitor")

try:
    import pynvml
    NVML_AVAILABLE = True
except ImportError:
    NVML_AVAILABLE = False

# TTL для разных типов данных
_FAST_TTL: float = 1.0       # CPU, RAM, GPU — обновляются часто
_MEDIUM_TTL: float = 3.0     # Disk usage, Network summary
_SLOW_TTL: float = 5.0       # Disk partitions, net_connections, boot_time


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


@dataclass
class _CacheEntry:
    timestamp: float
    data: Any


class SystemMonitor:
    """Оптимизированный мониторинг системных ресурсов."""

    def __init__(self, cache_ttl: float = _FAST_TTL) -> None:
        self._cache_ttl = cache_ttl
        self._cache: dict[str, _CacheEntry] = {}
        self._prev_io: Optional[dict[str, float]] = None
        self._prev_io_time: Optional[float] = None
        self._nvml_initialized = False
        self._nvml_tried = False
        self._init_nvml()

    def _init_nvml(self) -> None:
        if not NVML_AVAILABLE or self._nvml_tried:
            return
        self._nvml_tried = True
        try:
            pynvml.nvmlInit()
            self._nvml_initialized = True
        except pynvml.NVMLError:
            self._nvml_initialized = False

    def _get_cached(self, key: str, ttl: float | None = None) -> Optional[Any]:
        ttl = ttl if ttl is not None else self._cache_ttl
        entry = self._cache.get(key)
        if entry and (time.time() - entry.timestamp) < ttl:
            return entry.data
        return None

    def _set_cached(self, key: str, data: Any) -> None:
        self._cache[key] = _CacheEntry(timestamp=time.time(), data=data)

    # -----------------------------------------------------------------------
    # CPU (неблокирующий)
    # -----------------------------------------------------------------------

    def get_cpu_usage(self) -> dict[str, Any]:
        cached = self._get_cached("cpu")
        if cached is not None:
            return cached

        # interval=None — неблокирующий, возвращает долю с момента прошлого вызова
        percent_total = psutil.cpu_percent(interval=None) or 0.0

        try:
            percent_per_core = psutil.cpu_percent(interval=None, percpu=True) or []
        except Exception:
            percent_per_core = []

        try:
            freq = psutil.cpu_freq()
            freq_current = freq.current if freq else 0.0
            freq_max = freq.max if freq and freq.max > 0 else freq_current
        except Exception:
            freq_current = 0.0
            freq_max = 0.0

        cores_physical = psutil.cpu_count(logical=False) or 0
        cores_logical = psutil.cpu_count(logical=True) or 0

        try:
            load = psutil.getloadavg()
            load_avg = [load[0], load[1], load[2]]
        except (AttributeError, OSError):
            load_avg = [0.0, 0.0, 0.0]

        temperature = self._get_cpu_temperature()

        result = {
            "timestamp": time.time(),
            "percent_total": percent_total,
            "percent_per_core": percent_per_core,
            "freq_current": freq_current,
            "freq_max": freq_max,
            "cores_physical": cores_physical,
            "cores_logical": cores_logical,
            "load_avg": load_avg,
            "temperature": temperature,
        }

        self._set_cached("cpu", result)
        return result

    def _get_cpu_temperature(self) -> Optional[float]:
        try:
            temps = psutil.sensors_temperatures()
            if not temps:
                return None
            for name in ("coretemp", "k10temp", "cpu_thermal", "acpitz"):
                if name in temps and temps[name]:
                    return temps[name][0].current
            for entries in temps.values():
                if entries:
                    return entries[0].current
        except (AttributeError, OSError, IndexError):
            pass
        return None

    # -----------------------------------------------------------------------
    # RAM (быстрый)
    # -----------------------------------------------------------------------

    def get_ram_usage(self) -> dict[str, Any]:
        cached = self._get_cached("ram")
        if cached is not None:
            return cached

        try:
            mem = psutil.virtual_memory()
        except Exception as e:
            logger.error("Ошибка чтения RAM: %s", e)
            return {"timestamp": time.time(), "total": 0, "used": 0,
                    "available": 0, "percent": 0.0,
                    "swap_total": 0, "swap_used": 0, "swap_percent": 0.0}

        try:
            swap = psutil.swap_memory()
        except Exception:
            swap = type("S", (), {"total": 0, "used": 0, "percent": 0.0})()

        result = {
            "timestamp": time.time(),
            "total": mem.total,
            "used": mem.used,
            "available": mem.available,
            "percent": mem.percent,
            "swap_total": swap.total,
            "swap_used": swap.used,
            "swap_percent": swap.percent,
        }

        self._set_cached("ram", result)
        return result

    # -----------------------------------------------------------------------
    # GPU (кэшируется дольше — 5с)
    # -----------------------------------------------------------------------

    def get_gpu_usage(self) -> dict[str, Any]:
        cached = self._get_cached("gpu", ttl=_SLOW_TTL)
        if cached is not None:
            return cached

        if not self._nvml_initialized:
            result = {
                "timestamp": time.time(),
                "available": False, "name": "", "percent": 0.0,
                "memory_total": 0, "memory_used": 0, "memory_percent": 0.0,
                "temperature": 0, "power_watts": 0.0, "fan_speed": 0,
            }
            self._set_cached("gpu", result)
            return result

        try:
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            try:
                name_bytes = pynvml.nvmlDeviceGetName(handle)
                name = name_bytes.decode("utf-8") if isinstance(name_bytes, bytes) else str(name_bytes)
            except pynvml.NVMLError:
                name = "Unknown GPU"

            try:
                percent = float(pynvml.nvmlDeviceGetUtilizationRates(handle).gpu)
            except pynvml.NVMLError:
                percent = 0.0

            try:
                mi = pynvml.nvmlDeviceGetMemoryInfo(handle)
                memory_total, memory_used = mi.total, mi.used
                memory_percent = (memory_used / memory_total * 100) if memory_total > 0 else 0.0
            except pynvml.NVMLError:
                memory_total = memory_used = 0
                memory_percent = 0.0

            try:
                temperature = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
            except pynvml.NVMLError:
                temperature = 0

            try:
                power = pynvml.nvmlDeviceGetPowerUsage(handle) / 1000.0
            except pynvml.NVMLError:
                power = 0.0

            try:
                fan_speed = pynvml.nvmlDeviceGetFanSpeed(handle)
            except pynvml.NVMLError:
                fan_speed = 0

            result = {
                "timestamp": time.time(), "available": True, "name": name,
                "percent": percent,
                "memory_total": memory_total, "memory_used": memory_used,
                "memory_percent": round(memory_percent, 1),
                "temperature": temperature, "power_watts": round(power, 1),
                "fan_speed": fan_speed,
            }
        except pynvml.NVMLError:
            result = {
                "timestamp": time.time(), "available": False, "name": "",
                "percent": 0.0, "memory_total": 0, "memory_used": 0,
                "memory_percent": 0.0, "temperature": 0,
                "power_watts": 0.0, "fan_speed": 0,
            }

        self._set_cached("gpu", result)
        return result

    # -----------------------------------------------------------------------
    # Disk (средний TTL)
    # -----------------------------------------------------------------------

    def get_disk_usage(self) -> dict[str, Any]:
        cached = self._get_cached("disk_usage", ttl=_MEDIUM_TTL)
        if cached is not None:
            return cached

        try:
            usage = psutil.disk_usage("C:\\" if sys.platform == "win32" else "/")
        except Exception as e:
            logger.error("Ошибка чтения disk usage: %s", e)
            return {"timestamp": time.time(), "total": 0, "used": 0,
                    "free": 0, "percent": 0.0, "partitions": []}

        partitions = self._get_disk_partitions()

        result = {
            "timestamp": time.time(),
            "total": usage.total,
            "used": usage.used,
            "free": usage.free,
            "percent": usage.percent,
            "partitions": partitions,
        }

        self._set_cached("disk_usage", result)
        return result

    def _get_disk_partitions(self) -> list[dict[str, Any]]:
        cached = self._get_cached("disk_partitions", ttl=_SLOW_TTL)
        if cached is not None:
            return cached

        partitions = []
        try:
            for part in psutil.disk_partitions(all=False):
                try:
                    usage = psutil.disk_usage(part.mountpoint)
                    partitions.append({
                        "device": part.device,
                        "mountpoint": part.mountpoint,
                        "fstype": part.fstype,
                        "total": usage.total,
                        "used": usage.used,
                        "free": usage.free,
                        "percent": usage.percent,
                    })
                except (PermissionError, OSError):
                    continue
        except Exception as e:
            logger.warning("Ошибка чтения partitions: %s", e)

        self._set_cached("disk_partitions", partitions)
        return partitions

    def get_disk_io(self) -> dict[str, Any]:
        cached = self._get_cached("disk_io")
        if cached is not None:
            return cached

        now = time.time()

        try:
            io = psutil.disk_io_counters()
        except Exception as e:
            logger.error("Ошибка чтения disk I/O: %s", e)
            return {"timestamp": now, "read_bytes": 0, "write_bytes": 0,
                    "read_count": 0, "write_count": 0,
                    "read_rate": 0.0, "write_rate": 0.0}

        read_bytes = io.read_bytes if io else 0
        write_bytes = io.write_bytes if io else 0

        read_rate = 0.0
        write_rate = 0.0
        if self._prev_io is not None and self._prev_io_time is not None:
            dt = now - self._prev_io_time
            if dt > 0:
                read_rate = max(0.0, (read_bytes - self._prev_io.get("read_bytes", read_bytes)) / dt)
                write_rate = max(0.0, (write_bytes - self._prev_io.get("write_bytes", write_bytes)) / dt)

        self._prev_io = {"read_bytes": read_bytes, "write_bytes": write_bytes}
        self._prev_io_time = now

        result = {
            "timestamp": now,
            "read_bytes": read_bytes,
            "write_bytes": write_bytes,
            "read_count": io.read_count if io else 0,
            "write_count": io.write_count if io else 0,
            "read_rate": read_rate,
            "write_rate": write_rate,
        }

        self._set_cached("disk_io", result)
        return result

    # -----------------------------------------------------------------------
    # Network (net_connections кэшируется 5с)
    # -----------------------------------------------------------------------

    def get_network_io(self) -> dict[str, Any]:
        cached = self._get_cached("network")
        if cached is not None:
            return cached

        try:
            io = psutil.net_io_counters()
        except Exception as e:
            logger.error("Ошибка чтения network I/O: %s", e)
            return {"timestamp": time.time(), "bytes_sent": 0, "bytes_recv": 0,
                    "packets_sent": 0, "packets_recv": 0,
                    "connections_count": 0, "interfaces": {}}

        # net_connections — медленный и требует admin, кэшируем дольше
        connections_cached = self._get_cached("net_connections", ttl=_SLOW_TTL)
        if connections_cached is not None:
            connections = connections_cached
        else:
            try:
                connections = len(psutil.net_connections(kind="inet"))
            except (psutil.AccessDenied, PermissionError):
                connections = 0
            self._set_cached("net_connections", connections)

        interfaces = self._get_network_interfaces()

        result = {
            "timestamp": time.time(),
            "bytes_sent": io.bytes_sent if io else 0,
            "bytes_recv": io.bytes_recv if io else 0,
            "packets_sent": io.packets_sent if io else 0,
            "packets_recv": io.packets_recv if io else 0,
            "connections_count": connections,
            "interfaces": interfaces,
        }

        self._set_cached("network", result)
        return result

    def _get_network_interfaces(self) -> dict[str, dict[str, int]]:
        cached = self._get_cached("net_interfaces", ttl=_MEDIUM_TTL)
        if cached is not None:
            return cached

        interfaces: dict[str, dict[str, int]] = {}
        try:
            for name, c in psutil.net_io_counters(pernic=True).items():
                interfaces[name] = {
                    "bytes_sent": c.bytes_sent,
                    "bytes_recv": c.bytes_recv,
                    "packets_sent": c.packets_sent,
                    "packets_recv": c.packets_recv,
                }
        except Exception as e:
            logger.warning("Ошибка чтения per-nic stats: %s", e)

        self._set_cached("net_interfaces", interfaces)
        return interfaces

    # -----------------------------------------------------------------------
    # Полный снимок (использует кэш — быстрый)
    # -----------------------------------------------------------------------

    def get_snapshot(self) -> SystemSnapshot:
        now = time.time()

        # Все данные уже в кэше после предыдущих вызовов
        cpu_data = self.get_cpu_usage()
        ram_data = self.get_ram_usage()
        gpu_data = self.get_gpu_usage()
        disk_io = self.get_disk_io()
        disk_usage = self.get_disk_usage()
        net_data = self.get_network_io()

        # boot_time кэшируется на 60с
        boot_cached = self._get_cached("boot_time", ttl=60.0)
        if boot_cached is not None:
            boot = boot_cached
        else:
            boot = psutil.boot_time()
            self._set_cached("boot_time", boot)

        return SystemSnapshot(
            timestamp=now,
            cpu=CpuInfo(
                percent_total=cpu_data["percent_total"],
                percent_per_core=cpu_data["percent_per_core"],
                freq_current=cpu_data["freq_current"],
                freq_max=cpu_data["freq_max"],
                cores_physical=cpu_data["cores_physical"],
                cores_logical=cpu_data["cores_logical"],
                load_avg_1m=cpu_data["load_avg"][0],
                load_avg_5m=cpu_data["load_avg"][1],
                load_avg_15m=cpu_data["load_avg"][2],
                temperature=cpu_data["temperature"],
            ),
            memory=MemoryInfo(
                total=ram_data["total"],
                used=ram_data["used"],
                available=ram_data["available"],
                percent=ram_data["percent"],
                swap_total=ram_data["swap_total"],
                swap_used=ram_data["swap_used"],
                swap_percent=ram_data["swap_percent"],
            ),
            gpu=GpuInfo(
                available=gpu_data["available"],
                name=gpu_data["name"],
                percent=gpu_data["percent"],
                memory_total=gpu_data["memory_total"],
                memory_used=gpu_data["memory_used"],
                memory_percent=gpu_data["memory_percent"],
                temperature=gpu_data["temperature"],
                power_watts=gpu_data["power_watts"],
                fan_speed=gpu_data["fan_speed"],
            ),
            disk=DiskInfo(
                usage_percent=disk_usage["percent"],
                usage_total=disk_usage["total"],
                usage_used=disk_usage["used"],
                usage_free=disk_usage["free"],
                read_bytes=disk_io["read_bytes"],
                write_bytes=disk_io["write_bytes"],
                read_count=disk_io["read_count"],
                write_count=disk_io["write_count"],
                partitions=[DiskPartitionInfo(**p) for p in disk_usage["partitions"]],
            ),
            network=NetworkInfo(
                bytes_sent=net_data["bytes_sent"],
                bytes_recv=net_data["bytes_recv"],
                packets_sent=net_data["packets_sent"],
                packets_recv=net_data["packets_recv"],
                connections_count=net_data["connections_count"],
                interfaces=net_data["interfaces"],
            ),
            boot_time=boot,
            uptime_seconds=now - boot,
        )

    # -----------------------------------------------------------------------
    # Проверка порогов (использует кэш!)
    # -----------------------------------------------------------------------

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

        # Все данные уже в кэше — вызовы вернут мгновенно
        cpu = self.get_cpu_usage()
        ram = self.get_ram_usage()
        gpu = self.get_gpu_usage()
        disk = self.get_disk_usage()

        alerts: list[dict[str, str]] = []

        cpu_pct = cpu["percent_total"]
        if cpu_pct >= thresholds.get("cpu_critical", 90.0):
            alerts.append({"level": "CRITICAL", "message": f"CPU {cpu_pct:.1f}%"})
        elif cpu_pct >= thresholds.get("cpu_warning", 70.0):
            alerts.append({"level": "WARNING", "message": f"CPU {cpu_pct:.1f}%"})

        ram_pct = ram["percent"]
        if ram_pct >= thresholds.get("ram_critical", 85.0):
            alerts.append({"level": "CRITICAL", "message": f"RAM {ram_pct:.1f}%"})
        elif ram_pct >= thresholds.get("ram_warning", 70.0):
            alerts.append({"level": "WARNING", "message": f"RAM {ram_pct:.1f}%"})

        if gpu["available"]:
            gpu_pct = gpu["percent"]
            if gpu_pct >= thresholds.get("gpu_critical", 90.0):
                alerts.append({"level": "CRITICAL", "message": f"GPU {gpu_pct:.1f}%"})
            elif gpu_pct >= thresholds.get("gpu_warning", 70.0):
                alerts.append({"level": "WARNING", "message": f"GPU {gpu_pct:.1f}%"})

        disk_pct = disk["percent"]
        if disk_pct >= thresholds.get("disk_critical", 95.0):
            alerts.append({"level": "CRITICAL", "message": f"DISK {disk_pct:.1f}%"})
        elif disk_pct >= thresholds.get("disk_warning", 75.0):
            alerts.append({"level": "WARNING", "message": f"DISK {disk_pct:.1f}%"})

        return alerts

    # -----------------------------------------------------------------------
    # Утилиты
    # -----------------------------------------------------------------------

    def clear_cache(self) -> None:
        self._cache.clear()

    def close(self) -> None:
        if self._nvml_initialized:
            try:
                pynvml.nvmlShutdown()
            except pynvml.NVMLError:
                pass
            self._nvml_initialized = False

    def __enter__(self) -> "SystemMonitor":
        return self

    def __exit__(self, *args) -> None:
        self.close()
