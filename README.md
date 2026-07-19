<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-blue?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-lightgrey?style=for-the-badge" alt="Platform">
  <img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" alt="License">
  <img src="https://img.shields.io/badge/Status-Active-brightgreen?style=for-the-badge" alt="Status">
</p>

<h1 align="center">⚡ System Monitor</h1>

<p align="center">
  Кроссплатформенная утилита для мониторинга системных ресурсов,<br>
  управления процессами и анализа производительности в реальном времени.
</p>

<p align="center">
  <a href="#-возможности">Возможности</a> •
  <a href="#-установка">Установка</a> •
  <a href="#-использование">Использование</a> •
  <a href="#-архитектура">Архитектура</a> •
  <a href="#-тестирование">Тестирование</a>
</p>

---

## ✨ Возможности

### 🖥️ Мониторинг ресурсов
- **CPU** — загрузка tổng и по ядрам, частота, температура, load average
- **RAM** — использование памяти и swap
- **GPU** — загрузка, память, температура, обороты вентилятора (NVIDIA via NVML)
- **Disk** — использование дисков, скорость чтения/записи, разделы
- **Network** — отправка/приём данных, количество соединений

### 📊 GUI — Glassmorphism интерфейс
- Круговые индикаторы с градиентной обводкой и glow-эффектами
- Графики в реальном времени с gradient lines
- Цветовая кодировка по уровню нагрузки (зелёный → жёлтый → оранжевый → красный)
- Анимированные фоновые blobs
- Hover-эффекты с поднятием карточек
- Пульсация при критических значениях (>90%)

### ⌨️ CLI интерфейс
- `status` — текущий статус системы
- `processes` — список процессов
- `kill <PID>` — завершение процесса
- `history` — история метрик
- `export` — экспорт данных (CSV/JSON)

### 🔒 Безопасность
- Аутентификация пользователей (bcrypt)
- Шифрование данных (Fernet/AES)
- Аудит действий
- Защита системных процессов

### 💾 Хранение данных
- SQLite для метрик и истории
- Экспорт в CSV/JSON
- Импорт данных
- Автоматические миграции схемы

---

## 🚀 Установка

### Требования
- Python 3.10+
- Операционная система: Windows, Linux или macOS

### Установка зависимостей

```bash
# Клонировать репозиторий
git clone https://github.com/username/system-monitor.git
cd system-monitor

# Установить зависимости
pip install -r requirements.txt
```

### Быстрый старт

```bash
# Запуск GUI
python main.py --gui

# Запуск CLI
python main.py --cli status

# Показать статус системы
python main.py --status
```

---

## 📖 Использование

### GUI режим

```bash
python main.py --gui
```

Открывает окно с Glassmorphism интерфейсом:
- **Dashboard** — круговые индикаторы, карточки и графики
- **Processes** — таблица процессов с фильтрацией и сортировкой
- **System Info** — подробная информация о системе
- **Settings** — настройки интервалов и порогов алертов

### CLI режим

```bash
# Текущий статус
python main.py --cli status

# Список процессов (топ 20 по CPU)
python main.py --cli processes

# Завершить процесс
python main.py --cli kill 1234

# Экспорт данных
python main.py --cli export --format csv --output data.csv
```

### Конфигурация

Файл `config.yaml`:

```yaml
logging:
  level: INFO
  file: logs/system_monitor.log
  max_size_mb: 10
  backup_count: 5
```

Переменные окружения (`.env`):

```bash
SYSTEM_MONITOR_LOG_LEVEL=INFO
SYSTEM_MONITOR_DB_PATH=data/monitor.db
SYSTEM_MONITOR_AUTH=true
```

---

## 🏗️ Архитектура

```
Job/
├── main.py                 # Точка входа
├── config.yaml             # Конфигурация
├── pyproject.toml          # Метаданные проекта
├── requirements.txt        # Зависимости
│
├── core/                   # Ядро системы
│   ├── collector.py        # Фоновый сборщик метрик
│   ├── system_monitor.py   # Обёртка SystemMonitor
│   ├── process_manager.py  # Управление процессами
│   ├── hardware_info.py    # Информация о железе
│   ├── alerts.py           # Система алертов
│   └── performance_analyzer.py
│
├── ui/                     # Интерфейс
│   ├── gui/                # Графический интерфейс
│   │   ├── main_window.py  # Главное окно
│   │   ├── dashboard.py    # Дашборд с графиками
│   │   ├── process_table.py
│   │   ├── system_stats.py
│   │   ├── settings_dialog.py
│   │   └── theme.py        # Единая тема (цвета, стили)
│   └── cli/                # Консольный интерфейс
│       ├── cli_main.py     # Click CLI
│       └── commands.py     # Команды
│
├── data/                   # Хранение данных
│   ├── storage.py          # SQLite CRUD
│   ├── database.py         # Модели БД
│   ├── history.py          # История метрик
│   ├── exporter.py         # Экспорт CSV/JSON
│   └── importer.py         # Импорт данных
│
├── security/               # Безопасность
│   ├── auth.py             # Аутентификация
│   ├── encryption.py       # Шифрование
│   ├── audit_log.py        # Аудит
│   └── process_guard.py    # Защита процессов
│
├── utils/                  # Утилиты
│   ├── logger.py           # Логирование
│   ├── formatters.py       # Форматирование
│   ├── helpers.py          # Вспомогательные функции
│   └── exceptions.py       # Исключения
│
├── config/                 # Конфигурация
│   └── settings.py         # Загрузчик настроек
│
└── tests/                  # Тесты (104 теста)
    ├── test_core.py
    ├── test_data.py
    ├── test_security.py
    ├── test_utils.py
    └── test_config.py
```

### Многопоточная архитектура

```
┌─────────────────────────────────────────────────┐
│                   GUI (QTimer)                   │
│         Чтение из thread-safe хранилища         │
└─────────────────────┬───────────────────────────┘
                      │ <1ms
┌─────────────────────▼───────────────────────────┐
│              SystemMonitor (обёртка)             │
│         Единый интерфейс для всех данных         │
└─────────────────────┬───────────────────────────┘
                      │ get_data() → copy.copy()
┌─────────────────────▼───────────────────────────┐
│            DataCollector (фоновый поток)         │
│         Сбор psutil метрик каждую секунду       │
└─────────────────────┬───────────────────────────┘
                      │
              ┌───────▼───────┐
              │    psutil     │
              └───────────────┘
```

**Ключевые принципы:**
- GUI **никогда** не вызывает psutil напрямую
- `get_data()` возвращает **копию** данных (thread-safe)
- Фоновый поток работает независимо от GUI
- Нулевая блокировка GUI (<1ms на чтение)

---

## 🧪 Тестирование

```bash
# Запуск всех тестов
python -m pytest tests/ -v

# Запуск с покрытием
python -m pytest tests/ --cov=core --cov=security --cov=data --cov=utils

# Только быстрые тесты
python -m pytest tests/ -m "not slow"

# Windows
run_tests.bat
```

### Тестирование на PyPy

```bash
# PyPy 7.3+ (Python 3.11)
C:\pypy3.11-v7.3.23-win64\pypy3.exe -m pytest tests/ -v
```

**Результаты:** 104/104 тестов проходят на CPython 3.14 и PyPy 3.11

---

## 🎨 Дизайн-система

### Цветовая палитра

| Элемент | Цвет | Описание |
|---------|------|----------|
| Фон | `#667eea → #1e1b4b` | Градиент фиолетовый → синий |
| Поверхности | `rgba(20, 15, 50, 0.70)` | Glassmorphism |
| CPU | `#a78bfa` | Неоновый фиолетовый |
| RAM | `#34d399` | Изумрудный |
| GPU | `#f87171` | Красный |
| Disk | `#fb923c` | Оранжевый |

### Цветовая кодировка нагрузки

| Уровень | Диапазон | Цвет |
|---------|----------|------|
| Норма | 0–50% | 🟢 Зелёный |
| Внимание | 50–80% | 🟡 Жёлтый |
| Высокая | 80–95% | 🟠 Оранжевый |
| Критично | 95%+ | 🔴 Красный + пульсация |

---

## 📋 Требования

### Основные зависимости

| Пакет | Версия | Назначение |
|-------|--------|------------|
| psutil | ≥5.9.0 | Сбор системных метрик |
| PyQt6 | ≥6.5.0 | Графический интерфейс |
| pynvml | ≥11.5.0 | Мониторинг NVIDIA GPU |
| bcrypt | ≥4.0.0 | Хэширование паролей |
| cryptography | ≥41.0.0 | Шифрование данных |
| click | ≥8.0.0 | CLI интерфейс |
| pyyaml | ≥6.0 | Конфигурация |
| rich | ≥13.0.0 | Форматированный вывод |

---

## 📄 Лицензия

MIT License — свободное использование и модификация.

---

## 👥 Участники

- **NeKoban** — Разработка и дизайн

---

<p align="center">
  Сделано с ❤️ для тех, кто следит за своими системами
</p>
