"""История замеров."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Optional

from .storage import Storage


class HistoryManager:
    def __init__(self, storage: Storage) -> None:
        self.logger = logging.getLogger("system_monitor.history")
        self._storage = storage

    def get_snapshots(self, hours: int = 24) -> list[dict]:
        since = (datetime.now() - timedelta(hours=hours)).isoformat()
        return self._storage.query(
            "SELECT * FROM system_snapshots WHERE timestamp > ? ORDER BY timestamp",
            (since,),
        )

    def get_alerts(self, hours: int = 24) -> list[dict]:
        since = (datetime.now() - timedelta(hours=hours)).isoformat()
        return self._storage.query(
            "SELECT * FROM alerts WHERE timestamp > ? ORDER BY timestamp DESC",
            (since,),
        )

    def cleanup(self, days: int = 90) -> int:
        since = (datetime.now() - timedelta(days=days)).isoformat()
        cursor = self._storage._conn.execute(
            "DELETE FROM system_snapshots WHERE timestamp < ?", (since,)
        )
        self._storage._conn.commit()
        return cursor.rowcount
