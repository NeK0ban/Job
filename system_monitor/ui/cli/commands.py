"""CLI команды."""

from __future__ import annotations

import logging

import psutil

from core import SystemMonitor, ProcessManager
from data import Storage, HistoryManager, DataExporter
from config import Settings
from utils.formatters import format_bytes, format_percent


class Commands:
    @staticmethod
    def status() -> None:
        settings = Settings()
        monitor = SystemMonitor(settings)
        snapshot = monitor.get_snapshot()

        print(f"CPU:    {format_percent(snapshot.cpu_percent)}")
        print(f"RAM:    {format_percent(snapshot.memory_percent)} ({format_bytes(snapshot.memory_used)} / {format_bytes(snapshot.memory_total)})")
        print(f"DISK:   {format_percent(snapshot.disk_percent)} ({format_bytes(snapshot.disk_used)} / {format_bytes(snapshot.disk_total)})")
        print(f"NET:    ↑{format_bytes(snapshot.net_sent)} ↓{format_bytes(snapshot.net_recv)}")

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
        settings = Settings()
        storage = Storage(settings.db_path)
        hm = HistoryManager(storage)
        snapshots = hm.get_snapshots(hours)
        print(f"Записей за {hours}ч: {len(snapshots)}")
        storage.close()

    @staticmethod
    def export_data(fmt: str, output: str, limit: int) -> None:
        settings = Settings()
        storage = Storage(settings.db_path)
        exporter = DataExporter(storage)
        if fmt == "csv":
            count = exporter.export_csv(output, limit=limit)
        else:
            count = exporter.export_json(output, limit=limit)
        print(f"Экспортировано {count} записей в {output}")
        storage.close()
