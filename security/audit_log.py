"""Журнал аудита."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class AuditEntry:
    timestamp: str
    user: str
    action: str
    resource: str
    details: Optional[str] = None
    ip_address: Optional[str] = None


class AuditLogger:
    def __init__(self) -> None:
        self.logger = logging.getLogger("system_monitor.audit")
        self._entries: list[AuditEntry] = []

    def log(self, user: str, action: str, resource: str, details: Optional[str] = None) -> AuditEntry:
        entry = AuditEntry(
            timestamp=datetime.now().isoformat(),
            user=user,
            action=action,
            resource=resource,
            details=details,
        )
        self._entries.append(entry)
        self.logger.info("AUDIT: %s %s %s by %s", action, resource, details or "", user)
        return entry

    def get_entries(self, limit: int = 100) -> list[AuditEntry]:
        return self._entries[-limit:]

    def export_json(self) -> str:
        return json.dumps([e.__dict__ for e in self._entries], indent=2, ensure_ascii=False)
