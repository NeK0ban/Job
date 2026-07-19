"""Tests for core package."""

import os

import psutil

from core.hardware_info import HardwareInfo
from core.process_manager import ProcessInfo, ProcessManager

# ===================== process_manager =====================


def test_list_processes_not_empty():
    pm = ProcessManager()
    procs = pm.list_processes()
    assert len(procs) > 0


def test_process_info_fields():
    pm = ProcessManager()
    procs = pm.list_processes()
    p = procs[0]
    assert isinstance(p, ProcessInfo)
    assert isinstance(p.pid, int)
    assert isinstance(p.name, str)
    assert isinstance(p.status, str)
    assert isinstance(p.cpu_percent, float)
    assert isinstance(p.memory_percent, float)
    assert isinstance(p.memory_rss, int)
    assert isinstance(p.create_time, float)


def test_process_status_values():
    pm = ProcessManager()
    procs = pm.list_processes()
    valid = {"running", "sleeping", "stopped", "zombie", "idle", "disk-sleep", "tracing-stop"}
    for p in procs:
        assert p.status in valid, f"Invalid status: {p.status} for PID {p.pid}"


def test_process_cpu_non_negative():
    pm = ProcessManager()
    for p in pm.list_processes():
        assert p.cpu_percent >= 0.0


def test_process_memory_non_negative():
    pm = ProcessManager()
    for p in pm.list_processes():
        assert p.memory_percent >= 0.0
        assert p.memory_rss >= 0


def test_is_protected():
    pm = ProcessManager(protected=["python.exe", "System"])
    assert pm.is_protected("python.exe") is True
    assert pm.is_protected("System") is True
    assert pm.is_protected("notepad.exe") is False


def test_kill_nonexistent():
    pm = ProcessManager()
    assert pm.kill_process(99999999) is False


def test_kill_returns_bool():
    pm = ProcessManager()
    result = pm.kill_process(99999999)
    assert isinstance(result, bool)


def test_protected_blocks_kill():
    pm = ProcessManager(protected=["System"])
    my_pid = os.getpid()
    p = psutil.Process(my_pid)
    if p.name() == "System":
        assert pm.kill_process(my_pid) is False


# ===================== hardware_info =====================


def test_get_cpu():
    hw = HardwareInfo()
    cpu = hw.get_cpu()
    assert cpu.cores_physical > 0
    assert cpu.cores_logical > 0
    assert cpu.cores_logical >= cpu.cores_physical
    assert cpu.freq_current >= 0
    assert cpu.freq_max >= 0


def test_get_memory():
    hw = HardwareInfo()
    mem = hw.get_memory()
    assert mem.total > 0
    assert mem.available > 0
    assert mem.available <= mem.total
    assert mem.swap_total >= 0
    assert mem.swap_used >= 0


def test_get_disks():
    hw = HardwareInfo()
    disks = hw.get_disks()
    assert len(disks) > 0
    for d in disks:
        assert d.device
        assert d.mountpoint
        assert d.total > 0
        assert 0 <= d.used <= d.total
        assert d.fstype


def test_hardware_stability():
    hw = HardwareInfo()
    for _ in range(3):
        hw.get_cpu()
        hw.get_memory()
        hw.get_disks()


# ===================== system_monitor =====================


def test_system_monitor_cpu():
    from core.system_monitor import SystemMonitor
    m = SystemMonitor()
    cpu = m.get_cpu_usage()
    assert isinstance(cpu, dict)
    assert "percent_total" in cpu
    assert 0 <= cpu["percent_total"] <= 100
    m.close()


def test_system_monitor_ram():
    from core.system_monitor import SystemMonitor
    m = SystemMonitor()
    ram = m.get_ram_usage()
    assert isinstance(ram, dict)
    assert "percent" in ram
    assert 0 <= ram["percent"] <= 100
    m.close()


def test_system_monitor_disk():
    from core.system_monitor import SystemMonitor
    m = SystemMonitor()
    disk = m.get_disk_usage()
    assert isinstance(disk, dict)
    assert "percent" in disk
    assert 0 <= disk["percent"] <= 100
    m.close()


def test_system_monitor_network():
    from core.system_monitor import SystemMonitor
    m = SystemMonitor()
    net = m.get_network_io()
    assert isinstance(net, dict)
    assert "bytes_sent" in net
    assert "bytes_recv" in net
    assert net["bytes_sent"] >= 0
    assert net["bytes_recv"] >= 0
    m.close()


def test_system_monitor_thresholds():
    from core.system_monitor import SystemMonitor
    m = SystemMonitor()
    alerts = m.check_thresholds()
    assert isinstance(alerts, list)
    m.close()
