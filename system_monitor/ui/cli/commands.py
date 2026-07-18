"""CLI команды."""

from __future__ import annotations

import logging

import psutil

from core import SystemMonitor, ProcessManager
from utils.formatters import format_bytes, format_percent


class Commands:
    @staticmethod
    def status() -> None:
        monitor = SystemMonitor()
        monitor.wait_for_first_collection(timeout=5.0)
        snapshot = monitor.get_snapshot()

        print(f"CPU:    {format_percent(snapshot.cpu.percent_total)} "
              f"({snapshot.cpu.cores_logical} cores @ {snapshot.cpu.freq_current:.0f} MHz)")
        print(f"RAM:    {format_percent(snapshot.memory.percent)} "
              f"({format_bytes(snapshot.memory.used)} / {format_bytes(snapshot.memory.total)})")
        print(f"DISK:   {format_percent(snapshot.disk.usage_percent)} "
              f"({format_bytes(snapshot.disk.usage_used)} / {format_bytes(snapshot.disk.usage_total)})")
        print(f"NET:    UP:{format_bytes(snapshot.network.bytes_sent)} DOWN:{format_bytes(snapshot.network.bytes_recv)}")
        monitor.close()

    @staticmethod
    def process_list() -> None:
        pm = ProcessManager()
        procs = pm.list_processes()
        print(f"{'PID':>8} {'NAME':<20} {'STATUS':<12} {'CPU%':>6} {'MEM%':>6}")
        print("-" * 60)
        for p in sorted(procs, key=lambda x: x.cpu_percent, reverse=True)[:20]:
            print(f"{p.pid:>8} {p.name:<20} {p.status:<12} {p.cpu_percent:>6.1f} {p.memory_percent:>6.1f}")

    @staticmethod
    def process_kill(pid: int) -> None:
        pm = ProcessManager()
        if pm.kill_process(pid):
            print(f"Процесс {pid} завершён")
        else:
            print(f"Не удалось завершить процесс {pid}")

    @staticmethod
    def history(hours: int) -> None:
        print(f"[INFO] История за {hours}ч — требует Storage (пока не реализовано)")

    @staticmethod
    def export_data(fmt: str, output: str, limit: int) -> None:
        print(f"[INFO] Экспорт в {fmt} — требует Storage (пока не реализовано)")
