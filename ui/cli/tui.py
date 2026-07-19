"""TUI интерфейс (rich)."""

from __future__ import annotations

import logging

from rich.console import Console
from rich.table import Table
from rich.live import Live

from core import SystemMonitor
from config import Settings
from utils.formatters import format_percent


class TUI:
    def __init__(self) -> None:
        self.console = Console()
        self.settings = Settings()
        self.monitor = SystemMonitor(self.settings)

    def render_dashboard(self) -> None:
        snapshot = self.monitor.get_snapshot()

        table = Table(title="System Monitor")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")

        table.add_row("CPU", format_percent(snapshot.cpu_percent))
        table.add_row("Memory", format_percent(snapshot.memory_percent))
        table.add_row("Disk", format_percent(snapshot.disk_percent))

        self.console.print(table)

    def run(self) -> None:
        try:
            with Live(self._build_table(), refresh_per_second=1) as live:
                while True:
                    live.update(self._build_table())
        except KeyboardInterrupt:
            pass

    def _build_table(self) -> Table:
        snapshot = self.monitor.get_snapshot()
        table = Table(title="System Monitor")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")
        table.add_row("CPU", format_percent(snapshot.cpu_percent))
        table.add_row("Memory", format_percent(snapshot.memory_percent))
        table.add_row("Disk", format_percent(snapshot.disk_percent))
        return table
