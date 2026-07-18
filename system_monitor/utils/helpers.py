"""Вспомогательные функции."""

import platform
import sys


def get_platform() -> str:
    return platform.system().lower()


def is_windows() -> bool:
    return sys.platform == "win32"


def is_linux() -> bool:
    return sys.platform.startswith("linux")


def is_macos() -> bool:
    return sys.platform == "darwin"
