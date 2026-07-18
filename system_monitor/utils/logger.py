"""Модуль логирования System Monitor.

Предоставляет настроенный логгер с:
- Выводом в файл и консоль
- Цветным форматированием для CLI
- Ротацией файлов логов
- Уровнями DEBUG/INFO/WARNING/ERROR/CRITICAL
"""

from __future__ import annotations

import logging
import logging.handlers
import sys
from pathlib import Path
from typing import Optional


# Цветовые коды ANSI для консоли
COLORS: dict[str, str] = {
    "DEBUG": "\033[36m",      # Cyan
    "INFO": "\033[32m",       # Green
    "WARNING": "\033[33m",    # Yellow
    "ERROR": "\033[31m",      # Red
    "CRITICAL": "\033[35m",   # Magenta
    "RESET": "\033[0m",       # Reset
}

# Эмодзи для уровней логирования (для rich вывода)
LEVEL_ICONS: dict[str, str] = {
    "DEBUG": "[dim cyan]:[/]",
    "INFO": "[green]:check_mark:[/]",
    "WARNING": "[yellow]:warning:[/]",
    "ERROR": "[red]:cross_mark:[/]",
    "CRITICAL": "[bold red]:rotating_light:[/]",
}


class ColorFormatter(logging.Formatter):
    """Форматтер с ANSI цветами для консольного вывода."""

    def __init__(self, use_colors: bool = True) -> None:
        super().__init__()
        self.use_colors = use_colors

    def format(self, record: logging.LogRecord) -> str:
        levelname = record.levelname
        message = record.getMessage()

        if self.use_colors and levelname in COLORS:
            colored_level = f"{COLORS[levelname]}{levelname:8}{COLORS['RESET']}"
            colored_name = f"{COLORS['DEBUG']}{record.name}{COLORS['RESET']}"
            formatted = f"{colored_level} {colored_name} | {message}"
        else:
            formatted = f"{levelname:8} {record.name} | {message}"

        if record.exc_info and record.exc_info[0] is not None:
            formatted += "\n" + self.formatException(record.exc_info)

        return formatted


class FileFormatter(logging.Formatter):
    """Форматтер для файлового вывода (без цветов, с деталями)."""

    def __init__(self) -> None:
        super().__init__(
            fmt="%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

    def format(self, record: logging.LogRecord) -> str:
        formatted = super().format(record)
        if record.exc_info and record.exc_info[0] is not None:
            formatted += "\n" + self.formatException(record.exc_info)
        return formatted


def setup_logger(
    level: str = "DEBUG",
    log_file: Optional[str] = None,
    max_size_mb: int = 10,
    backup_count: int = 5,
    console_output: bool = True,
    color_output: bool = True,
) -> logging.Logger:
    """Настраивает и возвращает логгер приложения.

    Args:
        level: Уровень логирования (DEBUG, INFO, WARNING, ERROR, CRITICAL).
        log_file: Путь к файлу логов. Если None - только консоль.
        max_size_mb: Максимальный размер файла лога в МБ.
        backup_count: Количество резервных копий логов.
        console_output: Выводить ли в консоль.
        color_output: Использовать ли цветной вывод.

    Returns:
        Настроенный экземпляр logging.Logger.
    """
    logger = logging.getLogger("system_monitor")
    logger.setLevel(getattr(logging, level.upper(), logging.DEBUG))
    logger.handlers.clear()

    if console_output:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.DEBUG)
        console_handler.setFormatter(ColorFormatter(use_colors=color_output))
        logger.addHandler(console_handler)

    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = logging.handlers.RotatingFileHandler(
            filename=str(log_path),
            maxBytes=max_size_mb * 1024 * 1024,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(FileFormatter())
        logger.addHandler(file_handler)

    logger.propagate = False
    return logger


def get_logger(name: str) -> logging.Logger:
    """Возвращает дочерний логгер для конкретного модуля.

    Args:
        name: Имя модуля (например, 'core.process_manager').

    Returns:
        Экземпляр logging.Logger с префиксом 'system_monitor'.
    """
    return logging.getLogger(f"system_monitor.{name}")
