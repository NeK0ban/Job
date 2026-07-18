"""CLI точка входа."""

from __future__ import annotations

import click

from .commands import Commands


@click.group()
@click.version_option(version="0.1.0")
def cli() -> None:
    """System Monitor - CLI интерфейс."""


@cli.command()
def status() -> None:
    """Показать статус системы."""
    Commands.status()


@cli.command()
def processes() -> None:
    """Список процессов."""
    Commands.process_list()


@cli.command()
@click.argument("pid", type=int)
def kill(pid: int) -> None:
    """Завершить процесс по PID."""
    Commands.process_kill(pid)


@cli.command()
@click.option("--hours", default=24, help="Количество часов")
def history(hours: int) -> None:
    """Показать историю."""
    Commands.history(hours)


@cli.command()
@click.option("--format", "fmt", default="csv", type=click.Choice(["csv", "json"]))
@click.option("--output", default="export.csv")
@click.option("--limit", default=10000)
def export(fmt: str, output: str, limit: int) -> None:
    """Экспорт данных."""
    Commands.export_data(fmt, output, limit)
