#!/bin/bash
# Установка System Monitor (Linux/macOS)

set -e

echo "Установка зависимостей..."
pip install -r requirements.txt

echo "Установка пакета..."
pip install -e .

echo "System Monitor установлен."
echo "Запуск: system-monitor status"
