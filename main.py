#!/usr/bin/env python3
"""System Monitor - Точка входа приложения.

Кроссплатформенная утилита для мониторинга системных ресурсов,
управления процессами и анализа производительности.

Usage:
    python main.py              # Запуск GUI по умолчанию
    python main.py --gui        # Запуск GUI
    python main.py --cli        # Запуск CLI
    python main.py --status     # Показать статус системы
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import yaml

from utils.logger import setup_logger

# Константы
APP_NAME = "System Monitor"
APP_VERSION = "0.1.0"
CONFIG_FILE = "config.yaml"


def load_config(config_path: str | Path | None = None) -> dict:
    """Загружает конфигурацию из YAML файла.

    Args:
        config_path: Путь к файлу конфигурации. Если None - ищет config.yaml
                     в текущей директории или рядом с main.py.

    Returns:
        Словарь с конфигурацией.

    Raises:
        FileNotFoundError: Если файл конфигурации не найден.
        yaml.YAMLError: Если файл содержит некорректный YAML.
    """
    if config_path is None:
        script_dir = Path(__file__).parent
        candidates = [
            Path(CONFIG_FILE),
            script_dir / CONFIG_FILE,
            script_dir.parent / CONFIG_FILE,
        ]
        for candidate in candidates:
            if candidate.exists():
                config_path = candidate
                break

    if config_path is None or not Path(config_path).exists():
        print(f"[ERROR] Файл конфигурации не найден. Создайте {CONFIG_FILE}")
        sys.exit(1)

    try:
        with open(config_path, encoding="utf-8") as f:
            config = yaml.safe_load(f)
        return config if isinstance(config, dict) else {}
    except yaml.YAMLError as e:
        print(f"[ERROR] Ошибка парсинга YAML: {e}")
        sys.exit(1)


def parse_args() -> tuple[argparse.Namespace, list[str]]:
    """Парсит аргументы командной строки.

    Returns:
        Кортеж (Namespace, remaining_args) — оставшиеся аргументы для click CLI.
    """
    parser = argparse.ArgumentParser(
        prog="system-monitor",
        description=f"{APP_NAME} v{APP_VERSION} - Мониторинг системных ресурсов",
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"{APP_NAME} v{APP_VERSION}",
    )

    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--gui",
        action="store_true",
        default=False,
        help="Запуск графического интерфейса (PyQt6)",
    )
    mode_group.add_argument(
        "--cli",
        action="store_true",
        default=False,
        help="Запуск консольного интерфейса",
    )
    mode_group.add_argument(
        "--status",
        action="store_true",
        default=False,
        help="Показать текущий статус системы и выйти",
    )

    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Путь к файлу конфигурации (по умолчанию: config.yaml)",
    )

    parser.add_argument(
        "--log-level",
        type=str,
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default=None,
        help="Уровень логирования (перезаписывает конфиг)",
    )

    args, remaining = parser.parse_known_args()
    return args, remaining


def run_gui(config: dict) -> int:
    """Запускает графический интерфейс.

    Args:
        config: Словарь конфигурации.

    Returns:
        Код возврата (0 - успех).
    """
    try:
        from PyQt6.QtWidgets import QApplication
        from ui.gui.main_window import MainWindow
    except ImportError:
        print("[ERROR] PyQt6 не установлен. Выполните: pip install PyQt6")
        return 1

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)

    window = MainWindow()
    window.show()

    return app.exec()


def run_cli(config: dict, args: list[str]) -> int:
    """Запускает консольный интерфейс.

    Args:
        config: Словарь конфигурации.
        args: Оставшиеся аргументы для click CLI.

    Returns:
        Код возврата (0 - успех).
    """
    try:
        from ui.cli.cli_main import cli
        cli(args=args, standalone_mode=False)
        return 0
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else 1
    except Exception as e:
        print(f"[ERROR] Ошибка CLI: {e}")
        return 1


def run_status(config: dict) -> int:
    """Показывает текущий статус системы.

    Args:
        config: Словарь конфигурации.

    Returns:
        Код возврата (0 - успех).
    """
    try:
        from core import SystemMonitor
        from utils.formatters import format_bytes, format_percent, format_duration

        with SystemMonitor() as monitor:
            snap = monitor.get_snapshot()

            gpu_line = ""
            if snap.gpu.available:
                gpu_line = (
                    f"  GPU:    {snap.gpu.name}\n"
                    f"          {format_percent(snap.gpu.percent)} "
                    f"({format_bytes(snap.gpu.memory_used)} / {format_bytes(snap.gpu.memory_total)}) "
                    f"| {snap.gpu.temperature}C | {snap.gpu.power_watts}W\n"
                )

            print(f"\n{'='*50}")
            print(f"  {APP_NAME} v{APP_VERSION}")
            print(f"{'='*50}\n")
            print(f"  CPU:    {format_percent(snap.cpu.percent_total)} "
                  f"({snap.cpu.cores_logical} cores @ {snap.cpu.freq_current:.0f} MHz)")
            print(f"  RAM:    {format_percent(snap.memory.percent)} "
                  f"({format_bytes(snap.memory.used)} / {format_bytes(snap.memory.total)})")
            if gpu_line:
                print(gpu_line, end="")
            print(f"  DISK:   {format_percent(snap.disk.usage_percent)} "
                  f"({format_bytes(snap.disk.usage_used)} / {format_bytes(snap.disk.usage_total)})")
            print(f"  UPTIME: {format_duration(snap.uptime_seconds)}")
            print(f"\n{'='*50}\n")

        return 0
    except Exception as e:
        print(f"[ERROR] {e}")
        return 1


def main() -> int:
    """Главная функция приложения.

    Returns:
        Код возврата (0 - успех, не 0 - ошибка).
    """
    args, remaining = parse_args()
    config = load_config(args.config)

    log_config = config.get("logging", {})
    log_level = args.log_level or log_config.get("level", "DEBUG")
    log_file = log_config.get("file")
    setup_logger(
        level=log_level,
        log_file=log_file,
        max_size_mb=log_config.get("max_size_mb", 10),
        backup_count=log_config.get("backup_count", 5),
        color_output=log_config.get("color_output", True),
    )

    logger = logging.getLogger("system_monitor.main")
    logger.info("Запуск %s v%s", APP_NAME, APP_VERSION)

    if args.status:
        return run_status(config)
    elif args.cli:
        return run_cli(config, remaining)
    else:
        return run_gui(config)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n[INFO] Завершение по Ctrl+C")
        sys.exit(0)
