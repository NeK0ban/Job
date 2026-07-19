"""Права доступа."""

from __future__ import annotations

import logging
from enum import Enum
from typing import Optional


class Permission(Enum):
    READ = "read"
    WRITE = "write"
    EXECUTE = "execute"
    ADMIN = "admin"


class PermissionManager:
    def __init__(self) -> None:
        self.logger = logging.getLogger("system_monitor.permissions")
        self._role_permissions: dict[str, set[Permission]] = {
            "viewer": {Permission.READ},
            "operator": {Permission.READ, Permission.WRITE},
            "admin": {Permission.READ, Permission.WRITE, Permission.EXECUTE, Permission.ADMIN},
        }
        self._user_roles: dict[str, str] = {}

    def assign_role(self, username: str, role: str) -> None:
        if role not in self._role_permissions:
            raise ValueError(f"Неизвестная роль: {role}")
        self._user_roles[username] = role

    def get_role(self, username: str) -> Optional[str]:
        return self._user_roles.get(username)

    def has_permission(self, username: str, permission: Permission) -> bool:
        role = self._user_roles.get(username)
        if not role:
            return False
        return permission in self._role_permissions.get(role, set())
