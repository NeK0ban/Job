"""Установка пакета."""

from setuptools import setup, find_packages

setup(
    name="system-monitor",
    version="0.1.0",
    description="Мониторинг системных ресурсов и управления процессами",
    author="АСКУ-Сырье",
    packages=find_packages(),
    python_requires=">=3.10",
    install_requires=[
        "psutil>=5.9.0",
        "PyQt6>=6.5.0",
        "pyyaml>=6.0",
        "python-dotenv>=1.0.0",
        "click>=8.1.0",
        "rich>=13.0.0",
        "cryptography>=41.0.0",
    ],
    entry_points={
        "console_scripts": [
            "system-monitor=ui.cli.cli_main:cli",
        ],
    },
)
