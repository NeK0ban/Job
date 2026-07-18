"""Импорт данных."""

from __future__ import annotations

import csv
import json
import logging
from typing import Any

from .storage import Storage


class DataImporter:
    def __init__(self, storage: Storage) -> None:
        self.logger = logging.getLogger("system_monitor.importer")
        self._storage = storage

    def import_csv(self, filepath: str) -> int:
        count = 0
        with open(filepath, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                self._storage.save_snapshot(row)
                count += 1
        return count

    def import_json(self, filepath: str) -> int:
        with open(filepath, encoding="utf-8") as f:
            data = json.load(f)
        count = 0
        for row in data:
            self._storage.save_snapshot(row)
            count += 1
        return count
