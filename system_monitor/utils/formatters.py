"""Форматирование данных для отображения."""

from __future__ import annotations

from datetime import timedelta


def format_bytes(n: int) -> str:
    """Форматирует байты в читаемый вид.

    Args:
        n: Количество байт.

    Returns:
        Строка вида '1.5 GB', '256.0 MB' и т.д.
    """
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"


def format_duration(seconds: float) -> str:
    """Форматирует секунды в читаемую продолжительность.

    Args:
        seconds: Количество секунд.

    Returns:
        Строка вида '2d 5h 30m 15s'.
    """
    td = timedelta(seconds=int(seconds))
    days = td.days
    hours, rem = divmod(td.seconds, 3600)
    minutes, secs = divmod(rem, 60)

    parts: list[str] = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    parts.append(f"{secs}s")

    return " ".join(parts)


def format_percent(value: float) -> str:
    """Форматирует процент.

    Args:
        value: Значение процента (0.0 - 100.0).

    Returns:
        Строка вида '75.3%'.
    """
    return f"{value:.1f}%"


def format_rate(bytes_per_sec: int) -> str:
    """Форматирует скорость передачи данных.

    Args:
        bytes_per_sec: Байт в секунду.

    Returns:
        Строка вида '1.5 MB/s'.
    """
    return f"{format_bytes(bytes_per_sec)}/s"
