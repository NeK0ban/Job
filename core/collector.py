"""Фоновый сборщик системных метрик.

Архитектура:
- DataCollector работает в отдельном потоке
- Собирает метрики с настраиваемым интервалом (по умолчанию 1с)
- GUI читает из thread-safe хранилища — копия данных, 0ms блокировки
- Сигнал data_ready эмитится после каждого сбора
"""

from __future__ import annotations

import copy
import logging
import sys
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Optional

import psutil

logger = logging.getLogger("system_monitor.collector")

try:
    import pynvml
    NVML_AVAILABLE = True
except ImportError:
    NVML_AVAILABLE = False


@dataclass
class CollectedData:
    """Собранные данные — thread-safe запись."""
    timestamp: float = 0.0

    # CPU
    cpu_percent: float = 0.0
    cpu_per_core: list[float] = field(default_factory=list)
    cpu_freq_current: float = 0.0
    cpu_freq_max: float = 0.0
    cpu_cores_physical: int = 0
    cpu_cores_logical: int = 0
    cpu_load_avg: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    cpu_temperature: Optional[float] = None

    # RAM
    ram_total: int = 0
    ram_used: int = 0
    ram_available: int = 0
    ram_percent: float = 0.0
    swap_total: int = 0
    swap_used: int = 0
    swap_percent: float = 0.0

    # GPU
    gpu_available: bool = False
    gpu_name: str = ""
    gpu_percent: float = 0.0
    gpu_memory_total: int = 0
    gpu_memory_used: int = 0
    gpu_memory_percent: float = 0.0
    gpu_temperature: int = 0
    gpu_power_watts: float = 0.0
    gpu_fan_speed: int = 0

    # Disk
    disk_total: int = 0
    disk_used: int = 0
    disk_free: int = 0
    disk_percent: float = 0.0
    disk_read_bytes: int = 0
    disk_write_bytes: int = 0
    disk_read_rate: float = 0.0
    disk_write_rate: float = 0.0
    disk_partitions: list[dict[str, Any]] = field(default_factory=list)

    # Network
    net_bytes_sent: int = 0
    net_bytes_recv: int = 0
    net_packets_sent: int = 0
    net_packets_recv: int = 0
    net_connections: int = 0
    net_interfaces: dict[str, dict[str, int]] = field(default_factory=dict)

    # System
    boot_time: float = 0.0
    uptime_seconds: float = 0.0


class DataCollector:
    """Фоновый сборщик метрик.

    Запускает поток, который periodically собирает данные.
    GUI читает через get_data() — возвращает копию, 0ms блокировки.
    """

    def __init__(self, interval_ms: int = 1000) -> None:
        self._interval_ms = interval_ms
        self._data = CollectedData()
        self._lock = threading.Lock()
        self._running = False
        self._thread: Optional[threading.Thread] = None

        # CPU cache — один вызов cpu_percent для per-core
        self._cpu_primed = False

        # Disk I/O rate cache
        self._prev_io: Optional[dict[str, float]] = None
        self._prev_io_time: Optional[float] = None

        # Partitions cache (обновляем раз в 30с)
        self._cached_partitions: list[dict[str, Any]] = []
        self._partitions_last_time: float = 0.0

        # Swap cache (обновляем раз в 10с)
        self._cached_swap_total: int = 0
        self._cached_swap_used: int = 0
        self._cached_swap_percent: float = 0.0
        self._swap_last_time: float = 0.0

        # GPU NVML
        self._nvml_initialized = False
        self._nvml_tried = False
        self._nvml_handle: Any = None

        # First collection event
        self._first_collected = threading.Event()

        # GPU cache (обновляем раз в 3с)
        self._gpu_last_time: float = 0.0

        # Инициализируем pynvml
        self._init_nvml()

    def _init_nvml(self) -> None:
        if not NVML_AVAILABLE or self._nvml_tried:
            return
        self._nvml_tried = True
        try:
            pynvml.nvmlInit()
            self._nvml_initialized = True
            self._nvml_handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        except (pynvml.NVMLError, Exception):
            self._nvml_initialized = False

    def start(self) -> None:
        """Запускает фоновый поток сбора данных."""
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._collect_loop, daemon=True, name="DataCollector")
        self._thread.start()
        logger.info("DataCollector запущен (интервал=%dms)", self._interval_ms)

    def stop(self) -> None:
        """Останавливает фоновый поток."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None
        if self._nvml_initialized:
            try:
                pynvml.nvmlShutdown()
            except pynvml.NVMLError:
                pass
            self._nvml_initialized = False
            self._nvml_handle = None
        logger.info("DataCollector остановлен")

    def set_interval(self, ms: int) -> None:
        """Меняет интервал сбора данных."""
        self._interval_ms = max(100, ms)

    def wait_for_first_collection(self, timeout: float = 5.0) -> bool:
        """Блокируется до первого сбора данных или timeout."""
        return self._first_collected.wait(timeout=timeout)

    def get_data(self) -> CollectedData:
        """Чтение данных — thread-safe, возвращает копию."""
        with self._lock:
            return copy.copy(self._data)

    def _collect_loop(self) -> None:
        """Основной цикл сбора данных."""
        # Первый вызов cpu_percent для инициализации дельты
        psutil.cpu_percent(interval=None)
        try:
            psutil.cpu_percent(interval=None, percpu=True)
        except Exception:
            pass
        self._cpu_primed = True

        while self._running:
            try:
                t0 = time.monotonic()
                self._collect_all()
                elapsed_ms = (time.monotonic() - t0) * 1000
                if elapsed_ms > 200:
                    logger.warning("Сбор занял %.1fms", elapsed_ms)

                if not self._first_collected.is_set():
                    self._first_collected.set()

                # Ждём до следующего цикла
                sleep_time = max(0, (self._interval_ms / 1000.0) - (time.monotonic() - t0))
                if sleep_time > 0:
                    time.sleep(sleep_time)
            except Exception as e:
                logger.error("Ошибка в цикле сбора: %s", e)
                time.sleep(0.5)

    def _collect_all(self) -> None:
        """Собирает все метрики и записывает в CollectedData."""
        now = time.time()
        data = CollectedData(timestamp=now)

        self._collect_cpu(data)
        self._collect_ram(data)
        self._collect_gpu(data)
        self._collect_disk(data)
        self._collect_network(data)
        self._collect_system(data)

        with self._lock:
            self._data = data

    def _collect_cpu(self, data: CollectedData) -> None:
        # Один вызов percpu — получаем и per-core и total
        try:
            per_core = psutil.cpu_percent(interval=None, percpu=True)
            if per_core:
                data.cpu_per_core = per_core
                data.cpu_percent = sum(per_core) / len(per_core)
            else:
                data.cpu_percent = psutil.cpu_percent(interval=None) or 0.0
        except Exception:
            data.cpu_percent = 0.0
            data.cpu_per_core = []

        try:
            freq = psutil.cpu_freq()
            if freq:
                data.cpu_freq_current = freq.current
                data.cpu_freq_max = freq.max if freq.max > 0 else freq.current
        except Exception:
            pass

        data.cpu_cores_physical = psutil.cpu_count(logical=False) or 0
        data.cpu_cores_logical = psutil.cpu_count(logical=True) or 0

        try:
            load = psutil.getloadavg()
            data.cpu_load_avg = [load[0], load[1], load[2]]
        except (AttributeError, OSError):
            pass

        try:
            temps = psutil.sensors_temperatures()
            if temps:
                for name in ("coretemp", "k10temp", "cpu_thermal"):
                    if name in temps and temps[name]:
                        data.cpu_temperature = temps[name][0].current
                        break
        except (AttributeError, OSError):
            pass

    def _collect_ram(self, data: CollectedData) -> None:
        try:
            mem = psutil.virtual_memory()
            data.ram_total = mem.total
            data.ram_used = mem.used
            data.ram_available = mem.available
            data.ram_percent = mem.percent
        except Exception:
            pass

        # Swap — кэшируем на 10с
        now = time.monotonic()
        if now - self._swap_last_time >= 10.0:
            try:
                swap = psutil.swap_memory()
                self._cached_swap_total = swap.total
                self._cached_swap_used = swap.used
                self._cached_swap_percent = swap.percent
                self._swap_last_time = now
            except Exception:
                pass

        data.swap_total = self._cached_swap_total
        data.swap_used = self._cached_swap_used
        data.swap_percent = self._cached_swap_percent

    def _collect_gpu(self, data: CollectedData) -> None:
        if not self._nvml_initialized or self._nvml_handle is None:
            return

        try:
            handle = self._nvml_handle
            data.gpu_available = True

            try:
                name = pynvml.nvmlDeviceGetName(handle)
                data.gpu_name = name.decode("utf-8") if isinstance(name, bytes) else str(name)
            except pynvml.NVMLError:
                data.gpu_name = "Unknown GPU"

            try:
                data.gpu_percent = float(pynvml.nvmlDeviceGetUtilizationRates(handle).gpu)
            except pynvml.NVMLError:
                pass

            try:
                mi = pynvml.nvmlDeviceGetMemoryInfo(handle)
                data.gpu_memory_total = mi.total
                data.gpu_memory_used = mi.used
                data.gpu_memory_percent = (mi.used / mi.total * 100) if mi.total > 0 else 0.0
            except pynvml.NVMLError:
                pass

            try:
                data.gpu_temperature = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
            except pynvml.NVMLError:
                pass

            try:
                data.gpu_power_watts = pynvml.nvmlDeviceGetPowerUsage(handle) / 1000.0
            except pynvml.NVMLError:
                pass

            try:
                data.gpu_fan_speed = pynvml.nvmlDeviceGetFanSpeed(handle)
            except pynvml.NVMLError:
                pass

        except pynvml.NVMLError:
            data.gpu_available = False

    def _collect_disk(self, data: CollectedData) -> None:
        try:
            usage = psutil.disk_usage("C:\\" if sys.platform == "win32" else "/")
            data.disk_total = usage.total
            data.disk_used = usage.used
            data.disk_free = usage.free
            data.disk_percent = usage.percent
        except Exception:
            pass

        # Partitions — кэшируем на 30с
        now = time.monotonic()
        if now - self._partitions_last_time > 30.0:
            self._partitions_last_time = now
            partitions = []
            try:
                for part in psutil.disk_partitions(all=False):
                    try:
                        u = psutil.disk_usage(part.mountpoint)
                        partitions.append({
                            "device": part.device,
                            "mountpoint": part.mountpoint,
                            "fstype": part.fstype,
                            "total": u.total,
                            "used": u.used,
                            "free": u.free,
                            "percent": u.percent,
                        })
                    except (PermissionError, OSError):
                        continue
            except Exception:
                pass
            self._cached_partitions = partitions

        data.disk_partitions = self._cached_partitions

        try:
            io = psutil.disk_io_counters()
            if io:
                data.disk_read_bytes = io.read_bytes
                data.disk_write_bytes = io.write_bytes

                now_mono = time.monotonic()
                if self._prev_io and self._prev_io_time:
                    dt = now_mono - self._prev_io_time
                    if dt > 0.5:
                        data.disk_read_rate = max(0.0, (io.read_bytes - self._prev_io.get("read_bytes", io.read_bytes)) / dt)
                        data.disk_write_rate = max(0.0, (io.write_bytes - self._prev_io.get("write_bytes", io.write_bytes)) / dt)
                        self._prev_io = {"read_bytes": io.read_bytes, "write_bytes": io.write_bytes}
                        self._prev_io_time = now_mono
                else:
                    self._prev_io = {"read_bytes": io.read_bytes, "write_bytes": io.write_bytes}
                    self._prev_io_time = now_mono
        except Exception:
            pass

    def _collect_network(self, data: CollectedData) -> None:
        try:
            io = psutil.net_io_counters()
            if io:
                data.net_bytes_sent = io.bytes_sent
                data.net_bytes_recv = io.bytes_recv
                data.net_packets_sent = io.packets_sent
                data.net_packets_recv = io.packets_recv
        except Exception:
            pass

        try:
            data.net_connections = len(psutil.net_connections(kind="inet"))
        except (psutil.AccessDenied, PermissionError):
            pass

        try:
            for name, c in psutil.net_io_counters(pernic=True).items():
                data.net_interfaces[name] = {
                    "bytes_sent": c.bytes_sent,
                    "bytes_recv": c.bytes_recv,
                    "packets_sent": c.packets_sent,
                    "packets_recv": c.packets_recv,
                }
        except Exception:
            pass

    def _collect_system(self, data: CollectedData) -> None:
        try:
            data.boot_time = psutil.boot_time()
            data.uptime_seconds = time.time() - data.boot_time
        except Exception:
            pass
