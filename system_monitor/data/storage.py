"""Модуль хранения данных System Monitor.

Предоставляет:
- 4 таблицы: system_stats, process_snapshots, users, audit_log
- CRUD операции с error handling
- Миграции схемы (version-based)
- Индексы для производительности
- Автоматическая очистка старых данных
"""

from __future__ import annotations

import logging
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Generator, Optional

logger = logging.getLogger("system_monitor.data.storage")

# ---------------------------------------------------------------------------
# Версия схемы
# ---------------------------------------------------------------------------
CURRENT_SCHEMA_VERSION: int = 2


# ---------------------------------------------------------------------------
# SQL для создания таблиц
# ---------------------------------------------------------------------------
_SCHEMA_SQL = """
-- Системные замеры
CREATE TABLE IF NOT EXISTS system_stats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    cpu_usage REAL DEFAULT 0.0,
    ram_usage REAL DEFAULT 0.0,
    gpu_usage REAL DEFAULT 0.0,
    disk_read INTEGER DEFAULT 0,
    disk_write INTEGER DEFAULT 0,
    net_sent INTEGER DEFAULT 0,
    net_recv INTEGER DEFAULT 0
);

-- Снимки процессов
CREATE TABLE IF NOT EXISTS process_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    pid INTEGER NOT NULL,
    name TEXT NOT NULL,
    status TEXT DEFAULT 'unknown',
    cpu_percent REAL DEFAULT 0.0,
    memory_percent REAL DEFAULT 0.0,
    memory_rss INTEGER DEFAULT 0
);

-- Пользователи
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- Журнал аудита
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    user_id INTEGER,
    username TEXT DEFAULT 'system',
    action TEXT NOT NULL,
    details TEXT DEFAULT '',
    ip_address TEXT DEFAULT ''
);

-- Версия схемы
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY
);

-- Индексы
CREATE INDEX IF NOT EXISTS idx_stats_timestamp ON system_stats(timestamp);
CREATE INDEX IF NOT EXISTS idx_stats_cpu ON system_stats(cpu_usage);
CREATE INDEX IF NOT EXISTS idx_processes_timestamp ON process_snapshots(timestamp);
CREATE INDEX IF NOT EXISTS idx_processes_pid ON process_snapshots(pid);
CREATE INDEX IF NOT EXISTS idx_processes_name ON process_snapshots(name);
CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_log(timestamp);
CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_log(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_log(action);
"""


class Storage:
    """SQLite хранилище данных с миграциями и индексами.

    Потокобезопасен:每个 операция блокирует锁.

    Пример использования::

        storage = Storage("./data/monitor.db")
        storage.insert_system_stats({"cpu_usage": 45.2, "ram_usage": 67.8})
        rows = storage.get_stats_by_period(start, end)
        storage.cleanup_old_data(days=30)
    """

    def __init__(self, db_path: str = "./data/monitor.db") -> None:
        self._db_path = db_path
        self._lock = threading.Lock()
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)

        self._conn = sqlite3.connect(db_path, check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")

        self._init_schema()
        self._migrate()
        logger.debug("Storage инициализирован: %s", db_path)

    # -----------------------------------------------------------------------
    # Инициализация и миграции
    # -----------------------------------------------------------------------

    def _init_schema(self) -> None:
        """Создаёт таблицы и индексы."""
        cur = self._conn.cursor()
        try:
            for stmt in _SCHEMA_SQL.split(";"):
                stmt = stmt.strip()
                if stmt:
                    cur.execute(stmt)
        finally:
            cur.close()
        self._conn.commit()

    def _migrate(self) -> None:
        """Выполняет миграции схемы до текущей версии."""
        cur = self._conn.cursor()
        try:
            try:
                row = cur.execute("SELECT version FROM schema_version LIMIT 1").fetchone()
                current = row["version"] if row else 0
            except sqlite3.OperationalError:
                current = 0
                cur.execute("INSERT OR IGNORE INTO schema_version (version) VALUES (0)")

            if current < 1:
                self._migrate_v1()
            if current < 2:
                self._migrate_v2()

            cur.execute("DELETE FROM schema_version")
            cur.execute("INSERT INTO schema_version (version) VALUES (?)", (CURRENT_SCHEMA_VERSION,))
        finally:
            cur.close()
        self._conn.commit()
        logger.info("Схема обновлена до версии %d", CURRENT_SCHEMA_VERSION)

    def _migrate_v1(self) -> None:
        """Миграция v1: добавление индексов."""
        logger.info("Миграция v1: индексы")
        cur = self._conn.cursor()
        try:
            for stmt in (
                "CREATE INDEX IF NOT EXISTS idx_stats_timestamp ON system_stats(timestamp)",
                "CREATE INDEX IF NOT EXISTS idx_processes_timestamp ON process_snapshots(timestamp)",
                "CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_log(timestamp)",
            ):
                cur.execute(stmt)
        finally:
            cur.close()

    def _migrate_v2(self) -> None:
        """Миграция v2: добавление users/audit_log если нет."""
        logger.info("Миграция v2: users + audit_log")
        cur = self._conn.cursor()
        try:
            for stmt in (
                """CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    failed_attempts INTEGER NOT NULL DEFAULT 0,
                    locked_until TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )""",
                """CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    user_id INTEGER,
                    username TEXT DEFAULT 'system',
                    action TEXT NOT NULL,
                    details TEXT DEFAULT '',
                    ip_address TEXT DEFAULT ''
                )""",
                "CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)",
                "CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_log(user_id)",
            ):
                cur.execute(stmt)
        finally:
            cur.close()

    @contextmanager
    def _cursor(self) -> Generator[sqlite3.Cursor, None, None]:
        """Контекст-менеджер для безопасной работы с курсором."""
        with self._lock:
            cursor = self._conn.cursor()
            try:
                yield cursor
            except Exception:
                raise
            finally:
                cursor.close()

    # -----------------------------------------------------------------------
    # system_stats
    # -----------------------------------------------------------------------

    def insert_system_stats(self, data: dict[str, Any]) -> int:
        """Добавляет запись о системных замерах.

        Args:
            data: Словарь с ключами: cpu_usage, ram_usage, gpu_usage,
                  disk_read, disk_write, net_sent, net_recv.

        Returns:
            ID вставленной записи.
        """
        now = datetime.now(timezone.utc).isoformat()
        with self._cursor() as cur:
            cur.execute(
                """INSERT INTO system_stats
                   (timestamp, cpu_usage, ram_usage, gpu_usage, disk_read, disk_write, net_sent, net_recv)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    now,
                    data.get("cpu_usage", 0.0),
                    data.get("ram_usage", 0.0),
                    data.get("gpu_usage", 0.0),
                    data.get("disk_read", 0),
                    data.get("disk_write", 0),
                    data.get("net_sent", 0),
                    data.get("net_recv", 0),
                ),
            )
            return cur.lastrowid or 0

    def insert_process_snapshot(self, processes: list[dict[str, Any]]) -> int:
        """Добавляет снимок процессов.

        Args:
            processes: Список словарей с ключами: pid, name, status,
                       cpu_percent, memory_percent, memory_rss.

        Returns:
            Количество вставленных записей.
        """
        if not processes:
            return 0
        now = datetime.now(timezone.utc).isoformat()
        with self._cursor() as cur:
            cur.executemany(
                """INSERT INTO process_snapshots
                   (timestamp, pid, name, status, cpu_percent, memory_percent, memory_rss)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                [
                    (
                        now,
                        p.get("pid", 0),
                        p.get("name", "unknown"),
                        p.get("status", "unknown"),
                        p.get("cpu_percent", 0.0),
                        p.get("memory_percent", 0.0),
                        p.get("memory_rss", 0),
                    )
                    for p in processes
                ],
            )
            return cur.rowcount

    def get_stats_by_period(
        self,
        start: datetime,
        end: datetime,
        limit: int = 10000,
    ) -> list[dict[str, Any]]:
        """Получает системные замеры за период.

        Args:
            start: Начало периода.
            end: Конец периода.
            limit: Максимум записей.

        Returns:
            Список словарей с данными.
        """
        start_str = start.isoformat()
        end_str = end.isoformat()
        with self._cursor() as cur:
            cur.execute(
                """SELECT * FROM system_stats
                   WHERE timestamp >= ? AND timestamp <= ?
                   ORDER BY timestamp DESC LIMIT ?""",
                (start_str, end_str, limit),
            )
            return [dict(row) for row in cur.fetchall()]

    def get_process_snapshots(
        self,
        start: datetime,
        end: datetime,
        pid: Optional[int] = None,
        limit: int = 10000,
    ) -> list[dict[str, Any]]:
        """Получает снимки процессов за период.

        Args:
            start: Начало периода.
            end: Конец периода.
            pid: Фильтр по PID (опционально).
            limit: Максимум записей.

        Returns:
            Список словарей.
        """
        start_str = start.isoformat()
        end_str = end.isoformat()
        with self._cursor() as cur:
            if pid is not None:
                cur.execute(
                    """SELECT * FROM process_snapshots
                       WHERE timestamp >= ? AND timestamp <= ? AND pid = ?
                       ORDER BY timestamp DESC LIMIT ?""",
                    (start_str, end_str, pid, limit),
                )
            else:
                cur.execute(
                    """SELECT * FROM process_snapshots
                       WHERE timestamp >= ? AND timestamp <= ?
                       ORDER BY timestamp DESC LIMIT ?""",
                    (start_str, end_str, limit),
                )
            return [dict(row) for row in cur.fetchall()]

    # -----------------------------------------------------------------------
    # users
    # -----------------------------------------------------------------------

    def insert_user(self, username: str, password_hash: str) -> int:
        """Добавляет пользователя.

        Args:
            username: Имя пользователя.
            password_hash: bcrypt hash пароля.

        Returns:
            ID пользователя.
        """
        now = datetime.now(timezone.utc).isoformat()
        with self._cursor() as cur:
            cur.execute(
                """INSERT INTO users (username, password_hash, is_active, failed_attempts,
                                      locked_until, created_at, updated_at)
                   VALUES (?, ?, 1, 0, NULL, ?, ?)""",
                (username, password_hash, now, now),
            )
            return cur.lastrowid or 0

    def get_user(self, username: str) -> Optional[dict[str, Any]]:
        """Получает пользователя по имени.

        Args:
            username: Имя пользователя.

        Returns:
            Словарь с данными пользователя или None.
        """
        with self._cursor() as cur:
            cur.execute("SELECT * FROM users WHERE username = ?", (username,))
            row = cur.fetchone()
            return dict(row) if row else None

    def get_user_by_id(self, user_id: int) -> Optional[dict[str, Any]]:
        """Получает пользователя по ID.

        Args:
            user_id: ID пользователя.

        Returns:
            Словарь или None.
        """
        with self._cursor() as cur:
            cur.execute("SELECT * FROM users WHERE id = ?", (user_id,))
            row = cur.fetchone()
            return dict(row) if row else None

    _USER_UPDATE_FIELDS = frozenset({"password_hash", "is_active", "failed_attempts", "locked_until"})

    def update_user(self, username: str, **fields: Any) -> bool:
        """Обновляет поля пользователя.

        Args:
            username: Имя пользователя.
            **fields: Поля для обновления.

        Returns:
            True если обновлено.

        Raises:
            ValueError: Если передано несуществующее поле.
        """
        if not fields:
            return False
        invalid = set(fields.keys()) - self._USER_UPDATE_FIELDS
        if invalid:
            raise ValueError(f"Недопустимые поля для users: {invalid}")
        now = datetime.now(timezone.utc).isoformat()
        fields["updated_at"] = now
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        values = list(fields.values()) + [username]
        with self._cursor() as cur:
            cur.execute(f"UPDATE users SET {set_clause} WHERE username = ?", values)
            return cur.rowcount > 0

    def delete_user(self, username: str) -> bool:
        """Удаляет пользователя.

        Args:
            username: Имя пользователя.

        Returns:
            True если удалён.
        """
        with self._cursor() as cur:
            cur.execute("DELETE FROM users WHERE username = ?", (username,))
            return cur.rowcount > 0

    def list_users(self) -> list[dict[str, Any]]:
        """Возвращает список всех пользователей."""
        with self._cursor() as cur:
            cur.execute("SELECT id, username, is_active, failed_attempts, created_at FROM users")
            return [dict(row) for row in cur.fetchall()]

    # -----------------------------------------------------------------------
    # audit_log
    # -----------------------------------------------------------------------

    def insert_audit_log(
        self,
        action: str,
        user_id: Optional[int] = None,
        username: str = "system",
        details: str = "",
        ip_address: str = "",
    ) -> int:
        """Добавляет запись в журнал аудита.

        Args:
            action: Действие (login, logout, kill_process, etc.).
            user_id: ID пользователя.
            username: Имя пользователя.
            details: Дополнительные детали.
            ip_address: IP адрес.

        Returns:
            ID записи.
        """
        now = datetime.now(timezone.utc).isoformat()
        with self._cursor() as cur:
            cur.execute(
                """INSERT INTO audit_log (timestamp, user_id, username, action, details, ip_address)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (now, user_id, username, action, details, ip_address),
            )
            return cur.lastrowid or 0

    def get_audit_log(
        self,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
        user_id: Optional[int] = None,
        action: Optional[str] = None,
        limit: int = 1000,
    ) -> list[dict[str, Any]]:
        """Получает записи журнала аудита.

        Args:
            start: Начало периода.
            end: Конец периода.
            user_id: Фильтр по пользователю.
            action: Фильтр по действию.
            limit: Максимум записей.

        Returns:
            Список записей.
        """
        conditions = []
        params: list[Any] = []

        if start:
            conditions.append("timestamp >= ?")
            params.append(start.isoformat())
        if end:
            conditions.append("timestamp <= ?")
            params.append(end.isoformat())
        if user_id is not None:
            conditions.append("user_id = ?")
            params.append(user_id)
        if action:
            conditions.append("action = ?")
            params.append(action)

        where = " AND ".join(conditions) if conditions else "1=1"
        params.append(limit)

        with self._cursor() as cur:
            cur.execute(
                f"SELECT * FROM audit_log WHERE {where} ORDER BY timestamp DESC LIMIT ?",
                params,
            )
            return [dict(row) for row in cur.fetchall()]

    # -----------------------------------------------------------------------
    # Очистка и статистика
    # -----------------------------------------------------------------------

    def cleanup_old_data(self, days: int = 30) -> dict[str, int]:
        """Удаляет данные старше N дней.

        Args:
            days: Количество дней хранения.

        Returns:
            Словарь {'system_stats': N, 'process_snapshots': M, 'audit_log': K}.
        """
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        result = {}

        with self._cursor() as cur:
            cur.execute("DELETE FROM system_stats WHERE timestamp < ?", (cutoff,))
            result["system_stats"] = cur.rowcount

            cur.execute("DELETE FROM process_snapshots WHERE timestamp < ?", (cutoff,))
            result["process_snapshots"] = cur.rowcount

            cur.execute("DELETE FROM audit_log WHERE timestamp < ?", (cutoff,))
            result["audit_log"] = cur.rowcount

        logger.info("Очистка за %d дней: %s", days, result)
        return result

    def create_indexes(self) -> None:
        """Создаёт индексы (вызывается при первом запуске)."""
        cur = self._conn.cursor()
        try:
            for stmt in (
                "CREATE INDEX IF NOT EXISTS idx_stats_timestamp ON system_stats(timestamp)",
                "CREATE INDEX IF NOT EXISTS idx_stats_cpu ON system_stats(cpu_usage)",
                "CREATE INDEX IF NOT EXISTS idx_processes_timestamp ON process_snapshots(timestamp)",
                "CREATE INDEX IF NOT EXISTS idx_processes_pid ON process_snapshots(pid)",
                "CREATE INDEX IF NOT EXISTS idx_processes_name ON process_snapshots(name)",
                "CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)",
                "CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_log(timestamp)",
                "CREATE INDEX IF NOT EXISTS idx_audit_user ON audit_log(user_id)",
                "CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_log(action)",
            ):
                cur.execute(stmt)
        finally:
            cur.close()
        self._conn.commit()
        logger.debug("Индексы созданы")

    def get_table_stats(self) -> dict[str, int]:
        """Возвращает количество записей в каждой таблице."""
        tables = ["system_stats", "process_snapshots", "users", "audit_log"]
        result = {}
        with self._cursor() as cur:
            for table in tables:
                cur.execute(f"SELECT COUNT(*) as cnt FROM {table}")
                row = cur.fetchone()
                result[table] = row["cnt"] if row else 0
        return result

    def get_db_size(self) -> int:
        """Возвращает размер БД в байтах (включая WAL и SHM файлы)."""
        try:
            p = Path(self._db_path)
            if not p.exists():
                return 0
            size = p.stat().st_size
            for suffix in ("-wal", "-shm"):
                wp = p.with_suffix(p.suffix + suffix)
                if wp.exists():
                    size += wp.stat().st_size
            return size
        except OSError:
            return 0

    # -----------------------------------------------------------------------
    # Утилиты
    # -----------------------------------------------------------------------

    def execute(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        """Выполняет произвольный SQL запрос.

        Args:
            sql: SQL запрос.
            params: Параметры запроса.

        Returns:
            Список словарей.
        """
        with self._cursor() as cur:
            cur.execute(sql, params)
            try:
                return [dict(row) for row in cur.fetchall()]
            except sqlite3.ProgrammingError:
                return []

    def vacuum(self) -> None:
        """Оптимизирует БД (закрывает и переоткрывает соединение)."""
        self._conn.close()
        try:
            conn = sqlite3.connect(self._db_path, isolation_level=None)
            try:
                conn.execute("VACUUM")
            finally:
                conn.close()
        finally:
            self._conn = sqlite3.connect(self._db_path, check_same_thread=False, isolation_level=None)
            self._conn.row_factory = sqlite3.Row
        logger.debug("VACUUM выполнен")

    def close(self) -> None:
        """Закрывает соединение."""
        self._conn.close()
        logger.debug("Storage закрыт: %s", self._db_path)

    def __enter__(self) -> "Storage":
        return self

    def __exit__(self, *args) -> None:
        self.close()
