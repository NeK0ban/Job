"""Экспорт данных (CSV/JSON/XML)."""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import Any

from .storage import Storage


class DataExporter:
    def __init__(self, storage: Storage) -> None:
        self.logger = logging.getLogger("system_monitor.exporter")
        self._storage = storage

    def export_csv(self, filepath: str, table: str = "system_snapshots", limit: int = 10_000) -> int:
        rows = self._storage.query(f"SELECT * FROM {table} ORDER BY id DESC LIMIT ?", (limit,))
        if not rows:
            return 0
        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        return len(rows)

    def export_json(self, filepath: str, table: str = "system_snapshots", limit: int = 10_000) -> int:
        rows = self._storage.query(f"SELECT * FROM {table} ORDER BY id DESC LIMIT ?", (limit,))
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(rows, f, indent=2, ensure_ascii=False, default=str)
        return len(rows)
