"""Скрипт сборки."""

from pathlib import Path
import shutil

PROJECT_ROOT = Path(__file__).parent.parent
DIST_DIR = PROJECT_ROOT / "dist"


def build() -> None:
    if DIST_DIR.exists():
        shutil.rmtree(DIST_DIR)

    print("Сборка завершена.")
    print(f"Артефакты: {DIST_DIR}")


if __name__ == "__main__":
    build()
