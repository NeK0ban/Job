"""Модуль мониторинга системных ресурсов.

Предоставляет реалтаймовый сбор метрик:
- CPU (общий + по ядрам + частота + температура)
- RAM (total/used/available/percent + swap)
- GPU (NVIDIA через pynvml, опционально)
- Disk I/O (read/write rates + usage по партициям)
- Network I/O (send/recv rates + соединения)
- System uptime и load average

Все методы возвращают dict с полем 'timestamp' для удобства
сериализации и сохранения в БД.
"""

from __future__ import annotations

import logging
import sys
import time
from dataclasses import asdict, dataclass
from typing import Any, Optional

import psutil

logger = logging.getLogger("system_monitor.core.monitor")

# ---------------------------------------------------------------------------
# Попытка импорта pynvml для мониторинга GPU
# ---------------------------------------------------------------------------
try:
    import pynvml

    NVML_AVAILABLE = True
except ImportError:
    NVML_AVAILABLE = False
    logger.debug("pynvml не установлен — мониторинг GPU отключён")

# ---------------------------------------------------------------------------
# Константы
# ---------------------------------------------------------------------------
_CACHE_TTL: float = 1.0  # Время жизни кэша в секундах


# ---------------------------------------------------------------------------
# Data-классы (внутреннее представление)
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class CpuInfo:
    """Информация о процессоре."""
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
    """Информация об оперативной памяти."""
    total: int
    used: int
    available: int
    percent: float
    swap_total: int
    swap_used: int
    swap_percent: float


@dataclass(frozen=True, slots=True)
class GpuInfo:
    """Информация о GPU (NVIDIA)."""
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
    """Информация об отдельном дисковом разделе."""
    device: str
    mountpoint: str
    fstype: str
    total: int
    used: int
    free: int
    percent: float


@dataclass(frozen=True, slots=True)
class DiskInfo:
    """Сводная информация о дисках."""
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
    """Информация о сети."""
    bytes_sent: int
    bytes_recv: int
    packets_sent: int
    packets_recv: int
    connections_count: int
    interfaces: dict[str, Any]


@dataclass(frozen=True, slots=True)
class SystemSnapshot:
    """Полный снимок состояния системы."""
    timestamp: float
    cpu: CpuInfo
    memory: MemoryInfo
    gpu: GpuInfo
    disk: DiskInfo
    network: NetworkInfo
    boot_time: float
    uptime_seconds: float


# ---------------------------------------------------------------------------
# Кэш
# ---------------------------------------------------------------------------

@dataclass
class _CacheEntry:
    """Запись кэша с временной меткой."""
    timestamp: float
    data: Any


# ---------------------------------------------------------------------------
# Основной класс
# ---------------------------------------------------------------------------

class SystemMonitor:
    """Класс мониторинга системных ресурсов.

    Поддерживает два интерфейса:
    - Dataclass: ``get_cpu()``, ``get_memory()``, ``get_snapshot()``
    - Dict: ``get_cpu_usage()``, ``get_ram_usage()``, ``get_gpu_usage()``

    Все dict-методы содержат поле ``timestamp`` (Unix timestamp).

    Пример использования::

        monitor = SystemMonitor()
        data = monitor.get_cpu_usage()
        print(f"CPU: {data['percent_total']}%")

        # Или через dataclass
        snap = monitor.get_snapshot()
        print(f"CPU: {snap.cpu.percent_total}%")
    """

    def __init__(self, cache_ttl: float = _CACHE_TTL) -> None:
        self._cache_ttl = cache_ttl
        self._cache: dict[str, _CacheEntry] = {}
        self._prev_io: Optional[dict[str, float]] = None
        self._prev_io_time: Optional[float] = None
        self._nvml_initialized = False
        self._init_nvml()

    def _init_nvml(self) -> None:
        """Инициализирует pynvml если доступен."""
        if not NVML_AVAILABLE:
            return
        try:
            pynvml.nvmlInit()
            self._nvml_initialized = True
            logger.debug("pynvml инициализирован успешно")
        except pynvml.NVMLError as e:
            logger.warning("Не удалось инициализировать pynvml: %s", e)
            self._nvml_initialized = False

    def _get_cached(self, key: str) -> Optional[Any]:
        """Возвращает кэшированное значение если оно ещё актуально."""
        entry = self._cache.get(key)
        if entry and (time.time() - entry.timestamp) < self._cache_ttl:
            return entry.data
        return None

    def _set_cached(self, key: str, data: Any) -> None:
        """Сохраняет значение в кэш."""
        self._cache[key] = _CacheEntry(timestamp=time.time(), data=data)

    # -----------------------------------------------------------------------
    # CPU
    # -----------------------------------------------------------------------

    def get_cpu_usage(self) -> dict[str, Any]:
        """Собирает данные о процессоре.

        Returns:
            Dict с ключами:
                - timestamp (float): Unix timestamp
                - percent_total (float): Общая загрузка CPU в %
                - percent_per_core (list[float]): Загрузка по каждому ядру
                - freq_current (float): Текущая частота в MHz
                - freq_max (float): Максимальная частота в MHz
                - cores_physical (int): Физические ядра
                - cores_logical (int): Логические ядра
                - load_avg (list[float]): Load average [1m, 5m, 15m]
                - temperature (float | None): Температура CPU в C (если доступна)

        Пример::

            >>> monitor = SystemMonitor()
            >>> cpu = monitor.get_cpu_usage()
            >>> print(f"CPU: {cpu['percent_total']}%, {cpu['cores_logical']} cores")
        """
        cached = self._get_cached("cpu")
        if cached is not None:
            return cached

        try:
            percent_total = psutil.cpu_percent(interval=0.5)
        except Exception as e:
            logger.error("Ошибка чтения CPU percent: %s", e)
            percent_total = 0.0

        try:
            percent_per_core = psutil.cpu_percent(interval=0, percpu=True)
        except Exception as e:
            logger.error("Ошибка чтения CPU per-core: %s", e)
            percent_per_core = []

        try:
            freq = psutil.cpu_freq()
            freq_current = freq.current if freq else 0.0
            freq_max = freq.max if freq and freq.max > 0 else freq_current
        except Exception as e:
            logger.error("Ошибка чтения CPU freq: %s", e)
            freq_current = 0.0
            freq_max = 0.0

        cores_physical = psutil.cpu_count(logical=False) or 0
        cores_logical = psutil.cpu_count(logical=True) or 0

        try:
            load = psutil.getloadavg()
            load_avg = [load[0], load[1], load[2]]
        except (AttributeError, OSError):
            # getloadavg() недоступен на Windows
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
        """Пытается получить температуру CPU.

        Returns:
            Температура в градусах Цельсия или None если недоступна.
        """
        try:
            temps = psutil.sensors_temperatures()
            if not temps:
                return None
            # Ищем доступный датчик
            for name in ("coretemp", "k10temp", "cpu_thermal", "acpitz"):
                if name in temps and temps[name]:
                    return temps[name][0].current
            # Берём первый доступный
            for name, entries in temps.items():
                if entries:
                    return entries[0].current
        except (AttributeError, OSError, IndexError):
            pass
        return None

    # -----------------------------------------------------------------------
    # RAM
    # -----------------------------------------------------------------------

    def get_ram_usage(self) -> dict[str, Any]:
        """Собирает данные об оперативной памяти.

        Returns:
            Dict с ключами:
                - timestamp (float): Unix timestamp
                - total (int): Всего байт
                - used (int): Использовано байт
                - available (int): Доступно байт
                - percent (float): Использование в %
                - swap_total (int): Всего swap байт
                - swap_used (int): Использовано swap байт
                - swap_percent (float): Swap использование в %

        Пример::

            >>> ram = monitor.get_ram_usage()
            >>> gb_used = ram['used'] / (1024**3)
            >>> print(f"RAM: {gb_used:.1f} GB ({ram['percent']}%)")
        """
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
        except Exception as e:
            logger.error("Ошибка чтения swap: %s", e)
            swap = type("Swap", (), {"total": 0, "used": 0, "percent": 0.0})()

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
    # GPU
    # -----------------------------------------------------------------------

    def get_gpu_usage(self) -> dict[str, Any]:
        """Собирает данные о GPU (NVIDIA через pynvml).

        Returns:
            Dict с ключами:
                - timestamp (float): Unix timestamp
                - available (bool): Доступен ли GPU
                - name (str): Название GPU
                - percent (float): Загрузка GPU в %
                - memory_total (int): VRAM всего байт
                - memory_used (int): VRAM использовано байт
                - memory_percent (float): VRAM использование в %
                - temperature (int): Температура GPU в C
                - power_watts (float): Потребление в Ваттах
                - fan_speed (int): Скорость вентилятора в %

        Пример::

            >>> gpu = monitor.get_gpu_usage()
            >>> if gpu['available']:
            ...     print(f"GPU: {gpu['name']} {gpu['percent']}%")
        """
        cached = self._get_cached("gpu")
        if cached is not None:
            return cached

        if not self._nvml_initialized:
            result = {
                "timestamp": time.time(),
                "available": False,
                "name": "",
                "percent": 0.0,
                "memory_total": 0,
                "memory_used": 0,
                "memory_percent": 0.0,
                "temperature": 0,
                "power_watts": 0.0,
                "fan_speed": 0,
            }
            self._set_cached("gpu", result)
            return result

        try:
            handle = pynvml.nvmlDeviceGetHandleByIndex(0)

            # Название
            try:
                name_bytes = pynvml.nvmlDeviceGetName(handle)
                name = name_bytes.decode("utf-8") if isinstance(name_bytes, bytes) else str(name_bytes)
            except pynvml.NVMLError:
                name = "Unknown GPU"

            # Загрузка GPU
            try:
                util = pynvml.nvmlDeviceGetUtilizationRates(handle)
                percent = float(util.gpu)
            except pynvml.NVMLError:
                percent = 0.0

            # Память GPU
            try:
                mem_info = pynvml.nvmlDeviceGetMemoryInfo(handle)
                memory_total = mem_info.total
                memory_used = mem_info.used
                memory_percent = (memory_used / memory_total * 100) if memory_total > 0 else 0.0
            except pynvml.NVMLError:
                memory_total = 0
                memory_used = 0
                memory_percent = 0.0

            # Температура
            try:
                temperature = pynvml.nvmlDeviceGetTemperature(handle, pynvml.NVML_TEMPERATURE_GPU)
            except pynvml.NVMLError:
                temperature = 0

            # Мощность
            try:
                power = pynvml.nvmlDeviceGetPowerUsage(handle) / 1000.0
            except pynvml.NVMLError:
                power = 0.0

            # Вентилятор
            try:
                fan_speed = pynvml.nvmlDeviceGetFanSpeed(handle)
            except pynvml.NVMLError:
                fan_speed = 0

            result = {
                "timestamp": time.time(),
                "available": True,
                "name": name,
                "percent": percent,
                "memory_total": memory_total,
                "memory_used": memory_used,
                "memory_percent": round(memory_percent, 1),
                "temperature": temperature,
                "power_watts": round(power, 1),
                "fan_speed": fan_speed,
            }

        except pynvml.NVMLError as e:
            logger.warning("Ошибка чтения GPU: %s", e)
            result = {
                "timestamp": time.time(),
                "available": False,
                "name": "",
                "percent": 0.0,
                "memory_total": 0,
                "memory_used": 0,
                "memory_percent": 0.0,
                "temperature": 0,
                "power_watts": 0.0,
                "fan_speed": 0,
            }

        self._set_cached("gpu", result)
        return result

    # -----------------------------------------------------------------------
    # Disk
    # -----------------------------------------------------------------------

    def get_disk_usage(self) -> dict[str, Any]:
        """Собирает данные об использовании дисков по разделам.

        Returns:
            Dict с ключами:
                - timestamp (float): Unix timestamp
                - total (int): Всего байт (основной раздел)
                - used (int): Использовано байт
                - free (int): Свободно байт
                - percent (float): Использование в %
                - partitions (list[dict]): Информация по каждому разделу

        Пример::

            >>> disk = monitor.get_disk_usage()
            >>> for p in disk['partitions']:
            ...     print(f"{p['mountpoint']}: {p['percent']}%")
        """
        cached = self._get_cached("disk_usage")
        if cached is not None:
            return cached

        try:
            if sys.platform == "win32":
                usage = psutil.disk_usage("C:\\")
            else:
                usage = psutil.disk_usage("/")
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
        """Собирает информацию по всем дисковым разделам."""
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
        return partitions

    def get_disk_io(self) -> dict[str, Any]:
        """Собирает данные о скорости чтения/записи диска.

        Возвращает абсолютные счётчики и скорость (байт/сек)
        с момента последнего вызова.

        Returns:
            Dict с ключами:
                - timestamp (float): Unix timestamp
                - read_bytes (int): Всего прочитано байт
                - write_bytes (int): Всего записано байт
                - read_count (int): Количество операций чтения
                - write_count (int): Количество операций записи
                - read_rate (float): Скорость чтения байт/сек
                - write_rate (float): Скорость записи байт/сек

        Пример::

            >>> io = monitor.get_disk_io()
            >>> print(f"Read: {io['read_rate']/1024:.0f} KB/s")
        """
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
        read_count = io.read_count if io else 0
        write_count = io.write_count if io else 0

        # Расчёт скорости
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
            "read_count": read_count,
            "write_count": write_count,
            "read_rate": read_rate,
            "write_rate": write_rate,
        }

        self._set_cached("disk_io", result)
        return result

    # -----------------------------------------------------------------------
    # Network
    # -----------------------------------------------------------------------

    def get_network_io(self) -> dict[str, Any]:
        """Собирает данные о сетевом трафике.

        Returns:
            Dict с ключами:
                - timestamp (float): Unix timestamp
                - bytes_sent (int): Всего отправлено байт
                - bytes_recv (int): Всего получено байт
                - packets_sent (int): Пакетов отправлено
                - packets_recv (int): Пакетов получено
                - connections_count (int): Количество активных соединений
                - interfaces (dict): Трафик по интерфейсам

        Пример::

            >>> net = monitor.get_network_io()
            >>> mb_sent = net['bytes_sent'] / (1024**2)
            >>> print(f"Sent: {mb_sent:.1f} MB, Connections: {net['connections_count']}")
        """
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

        bytes_sent = io.bytes_sent if io else 0
        bytes_recv = io.bytes_recv if io else 0
        packets_sent = io.packets_sent if io else 0
        packets_recv = io.packets_recv if io else 0

        # Количество активных соединений
        try:
            connections = len(psutil.net_connections(kind="inet"))
        except (psutil.AccessDenied, PermissionError):
            connections = 0

        # Трафик по интерфейсам
        interfaces = self._get_network_interfaces()

        result = {
            "timestamp": time.time(),
            "bytes_sent": bytes_sent,
            "bytes_recv": bytes_recv,
            "packets_sent": packets_sent,
            "packets_recv": packets_recv,
            "connections_count": connections,
            "interfaces": interfaces,
        }

        self._set_cached("network", result)
        return result

    def _get_network_interfaces(self) -> dict[str, dict[str, int]]:
        """Собирает трафик по сетевым интерфейсам."""
        interfaces: dict[str, dict[str, int]] = {}
        try:
            per_nic = psutil.net_io_counters(pernic=True)
            for name, counters in per_nic.items():
                interfaces[name] = {
                    "bytes_sent": counters.bytes_sent,
                    "bytes_recv": counters.bytes_recv,
                    "packets_sent": counters.packets_sent,
                    "packets_recv": counters.packets_recv,
                }
        except Exception as e:
            logger.warning("Ошибка чтения per-nic stats: %s", e)
        return interfaces

    # -----------------------------------------------------------------------
    # Полный снимок (dataclass)
    # -----------------------------------------------------------------------

    def get_snapshot(self) -> SystemSnapshot:
        """Собирает полный снимок состояния системы (dataclass).

        Returns:
            SystemSnapshot со всеми метриками.
        """
        now = time.time()
        boot = psutil.boot_time()

        cpu_data = self.get_cpu_usage()
        ram_data = self.get_ram_usage()
        gpu_data = self.get_gpu_usage()
        disk_io = self.get_disk_io()
        disk_usage = self.get_disk_usage()
        net_data = self.get_network_io()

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
                partitions=[
                    DiskPartitionInfo(**p) for p in disk_usage["partitions"]
                ],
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
    # Проверка порогов
    # -----------------------------------------------------------------------

    def check_thresholds(
        self,
        thresholds: Optional[dict[str, float]] = None,
    ) -> list[dict[str, str]]:
        """Проверяет текущие метрики на превышение порогов.

        Args:
            thresholds: Словарь порогов. Ключи: cpu_warning, cpu_critical,
                        ram_warning, ram_critical, gpu_warning, gpu_critical,
                        disk_warning, disk_critical. Если None — дефолты.

        Returns:
            Список алертов [{'level': 'WARNING'|'CRITICAL', 'message': '...'}].
        """
        if thresholds is None:
            thresholds = {
                "cpu_warning": 70.0, "cpu_critical": 90.0,
                "ram_warning": 70.0, "ram_critical": 85.0,
                "gpu_warning": 70.0, "gpu_critical": 90.0,
                "disk_warning": 75.0, "disk_critical": 95.0,
            }

        cpu = self.get_cpu_usage()
        ram = self.get_ram_usage()
        gpu = self.get_gpu_usage()
        disk = self.get_disk_usage()

        alerts: list[dict[str, str]] = []

        # CPU
        cpu_pct = cpu["percent_total"]
        if cpu_pct >= thresholds.get("cpu_critical", 90.0):
            alerts.append({"level": "CRITICAL", "message": f"CPU {cpu_pct:.1f}%"})
        elif cpu_pct >= thresholds.get("cpu_warning", 70.0):
            alerts.append({"level": "WARNING", "message": f"CPU {cpu_pct:.1f}%"})

        # RAM
        ram_pct = ram["percent"]
        if ram_pct >= thresholds.get("ram_critical", 85.0):
            alerts.append({"level": "CRITICAL", "message": f"RAM {ram_pct:.1f}%"})
        elif ram_pct >= thresholds.get("ram_warning", 70.0):
            alerts.append({"level": "WARNING", "message": f"RAM {ram_pct:.1f}%"})

        # GPU
        if gpu["available"]:
            gpu_pct = gpu["percent"]
            if gpu_pct >= thresholds.get("gpu_critical", 90.0):
                alerts.append({"level": "CRITICAL", "message": f"GPU {gpu_pct:.1f}%"})
            elif gpu_pct >= thresholds.get("gpu_warning", 70.0):
                alerts.append({"level": "WARNING", "message": f"GPU {gpu_pct:.1f}%"})

        # Disk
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
        """Очищает кэш метрик."""
        self._cache.clear()

    def close(self) -> None:
        """Освобождает ресурсы (pynvml)."""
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
