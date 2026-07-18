"""Валидация данных."""

from __future__ import annotations

import logging
import re
from typing import Any

from utils.exceptions import ValidationError


class Validator:
    def __init__(self) -> None:
        self.logger = logging.getLogger("system_monitor.validator")

    def validate_pid(self, pid: Any) -> int:
        if not isinstance(pid, int) or pid < 0:
            raise ValidationError(f"Некорректный PID: {pid}")
        return pid

    def validate_username(self, username: str) -> str:
        if not username or len(username) < 3:
            raise ValidationError("Имя пользователя должно содержать минимум 3 символа")
        if not re.match(r"^[a-zA-Z0-9_]+$", username):
            raise ValidationError("Имя пользователя содержит недопустимые символы")
        return username

    def validate_password(self, password: str) -> str:
        if len(password) < 8:
            raise ValidationError("Пароль должен содержать минимум 8 символов")
        return password

    def validate_percent(self, value: float) -> float:
        if not 0 <= value <= 100:
            raise ValidationError(f"Процент должен быть от 0 до 100: {value}")
        return value
