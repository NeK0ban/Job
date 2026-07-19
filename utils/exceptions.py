"""Пользовательские исключения."""


class SystemMonitorError(Exception):
    """Базовое исключение System Monitor."""


class AuthenticationError(SystemMonitorError):
    """Ошибка аутентификации."""


class StorageError(SystemMonitorError):
    """Ошибка хранилища данных."""


class ValidationError(SystemMonitorError):
    """Ошибка валидации данных."""


class ProcessGuardError(SystemMonitorError):
    """Ошибка защиты процесса."""


class EncryptionError(SystemMonitorError):
    """Ошибка шифрования."""
