"""Модуль аутентификации и управления пользователями.

Предоставляет:
- Регистрацию пользователей с валидацией паролей
- Аутентификацию с bcrypt хэшированием
- Управление сессиями (токены с expiration)
- Блокировку аккаунтов при brute-force
- Аудит всех действий
- Хранение в SQLite (таблицы users + sessions)
"""

from __future__ import annotations

import logging
import re
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import bcrypt

logger = logging.getLogger("system_monitor.security.auth")

# ---------------------------------------------------------------------------
# Константы
# ---------------------------------------------------------------------------
BCRYPT_COST: int = 12
TOKEN_EXPIRY_HOURS: int = 24
MAX_LOGIN_ATTEMPTS: int = 3
LOCKOUT_MINUTES: int = 15
MIN_PASSWORD_LENGTH: int = 8


# ---------------------------------------------------------------------------
# Data-классы
# ---------------------------------------------------------------------------

@dataclass(frozen=True, slots=True)
class User:
    """Модель пользователя."""
    id: int
    username: str
    password_hash: str
    is_active: bool
    failed_attempts: int
    locked_until: Optional[str]
    created_at: str
    updated_at: str


@dataclass(frozen=True, slots=True)
class Session:
    """Модель сессии."""
    token: str
    user_id: int
    username: str
    created_at: str
    expires_at: str
    is_active: bool


# ---------------------------------------------------------------------------
# Исключения
# ---------------------------------------------------------------------------

class AuthError(Exception):
    """Базовая ошибка аутентификации."""


class UserNotFoundError(AuthError):
    """Пользователь не найден."""


class InvalidCredentialsError(AuthError):
    """Неверные учётные данные."""


class AccountLockedError(AuthError):
    """Аккаунт заблокирован."""


class PasswordValidationError(AuthError):
    """Пароль не прошёл валидацию."""


class UserAlreadyExistsError(AuthError):
    """Пользователь уже существует."""


# ---------------------------------------------------------------------------
# Основной класс
# ---------------------------------------------------------------------------

class Authenticator:
    """Менеджер аутентификации с хранением в SQLite.

    Пример использования::

        auth = Authenticator("./data/auth.db")
        auth.register_user("admin", "SecurePass123")
        token = auth.login("admin", "SecurePass123")
        username = auth.validate_token(token)
        auth.logout(token)
    """

    def __init__(self, db_path: str = "./data/auth.db") -> None:
        self._db_path = db_path
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._init_schema()
        logger.debug("Authenticator инициализирован: %s", db_path)

    def _init_schema(self) -> None:
        """Создаёт таблицы users и sessions если их нет."""
        self._conn.executescript("""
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

            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                username TEXT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );

            CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
            CREATE INDEX IF NOT EXISTS idx_sessions_active ON sessions(is_active);
            CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
        """)
        self._conn.commit()

    # -----------------------------------------------------------------------
    # Валидация
    # -----------------------------------------------------------------------

    def _validate_password(self, password: str) -> None:
        """Проверяет сложность пароля.

        Требования:
        - Минимум 8 символов
        - Хотя бы одна заглавная буква
        - Хотя бы одна строчная буква
        - Хотя бы одна цифра

        Raises:
            PasswordValidationError: Если пароль не прошёл валидацию.
        """
        if len(password) < MIN_PASSWORD_LENGTH:
            raise PasswordValidationError(
                f"Пароль должен содержать минимум {MIN_PASSWORD_LENGTH} символов"
            )
        if not re.search(r"[A-Z]", password):
            raise PasswordValidationError("Пароль должен содержать хотя бы одну заглавную букву")
        if not re.search(r"[a-z]", password):
            raise PasswordValidationError("Пароль должен содержать хотя бы одну строчную букву")
        if not re.search(r"\d", password):
            raise PasswordValidationError("Пароль должен содержать хотя бы одну цифру")

    def _validate_username(self, username: str) -> None:
        """Проверяет имя пользователя.

        Raises:
            PasswordValidationError: Если имя некорректно.
        """
        if not username or len(username) < 3:
            raise PasswordValidationError("Имя пользователя минимум 3 символа")
        if len(username) > 32:
            raise PasswordValidationError("Имя пользователя максимум 32 символа")
        if not re.match(r"^[a-zA-Z0-9_]+$", username):
            raise PasswordValidationError("Имя пользователя: только латиница, цифры, _")

    @staticmethod
    def _hash_password(password: str) -> str:
        """Хэширует пароль через bcrypt.

        Returns:
            bcrypt hash строка.
        """
        return bcrypt.hashpw(
            password.encode("utf-8"),
            bcrypt.gensalt(rounds=BCRYPT_COST),
        ).decode("utf-8")

    @staticmethod
    def _check_password(password: str, password_hash: str) -> bool:
        """Проверяет парольagainst bcrypt hash.

        Returns:
            True если пароль совпадает.
        """
        return bcrypt.checkpw(
            password.encode("utf-8"),
            password_hash.encode("utf-8"),
        )

    @staticmethod
    def _now() -> str:
        """Текущее время в ISO формате."""
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _generate_token() -> str:
        """Генерирует UUID v4 токен."""
        return str(uuid.uuid4())

    # -----------------------------------------------------------------------
    # Регистрация
    # -----------------------------------------------------------------------

    def register_user(self, username: str, password: str) -> bool:
        """Регистрирует нового пользователя.

        Args:
            username: Имя пользователя (3-32 символа, [a-zA-Z0-9_]).
            password: Пароль (минимум 8 символов, заглавная + строчная + цифра).

        Returns:
            True если пользователь создан.

        Raises:
            UserAlreadyExistsError: Если пользователь уже существует.
            PasswordValidationError: Если имя/пароль не прошли валидацию.
        """
        self._validate_username(username)
        self._validate_password(password)

        # Проверка уникальности
        existing = self._conn.execute(
            "SELECT id FROM users WHERE username = ?", (username,)
        ).fetchone()
        if existing:
            raise UserAlreadyExistsError(f"Пользователь '{username}' уже существует")

        now = self._now()
        password_hash = self._hash_password(password)

        cursor = self._conn.execute(
            """INSERT INTO users (username, password_hash, is_active, failed_attempts,
                                  locked_until, created_at, updated_at)
               VALUES (?, ?, 1, 0, NULL, ?, ?)""",
            (username, password_hash, now, now),
        )
        self._conn.commit()

        logger.info("Пользователь '%s' зарегистрирован (id=%d)", username, cursor.lastrowid)
        return True

    # -----------------------------------------------------------------------
    # Вход
    # -----------------------------------------------------------------------

    def login(self, username: str, password: str) -> str:
        """Аутентифицирует пользователя и возвращает токен.

        Args:
            username: Имя пользователя.
            password: Пароль.

        Returns:
            UUID v4 токен.

        Raises:
            UserNotFoundError: Если пользователь не найден.
            InvalidCredentialsError: Если пароль неверен.
            AccountLockedError: Если аккаунт заблокирован.
        """
        now = self._now()

        # Атомарное чтение + проверка блокировки
        row = self._conn.execute(
            """SELECT id, username, password_hash, is_active, failed_attempts, locked_until
               FROM users WHERE username = ?""",
            (username,),
        ).fetchone()

        if row is None:
            raise UserNotFoundError(f"Пользователь '{username}' не найден")

        user_id = row["id"]
        password_hash = row["password_hash"]
        is_active = bool(row["is_active"])
        failed_attempts = row["failed_attempts"]
        locked_until = row["locked_until"]

        if not is_active:
            raise InvalidCredentialsError("Аккаунт деактивирован")

        # Проверка блокировки
        if locked_until:
            lock_dt = datetime.fromisoformat(locked_until)
            if datetime.now(timezone.utc) < lock_dt:
                raise AccountLockedError(
                    f"Аккаунт '{username}' заблокирован до {locked_until}"
                )
            # Время истекло — разблокируем
            self._conn.execute(
                "UPDATE users SET locked_until = NULL, failed_attempts = 0, updated_at = ? WHERE id = ?",
                (now, user_id),
            )
            self._conn.commit()
            failed_attempts = 0

        # Проверка пароля
        if not self._check_password(password, password_hash):
            failed_attempts += 1
            if failed_attempts >= MAX_LOGIN_ATTEMPTS:
                new_locked = (
                    datetime.now(timezone.utc) + timedelta(minutes=LOCKOUT_MINUTES)
                ).isoformat()
                self._conn.execute(
                    """UPDATE users SET failed_attempts = ?, locked_until = ?, updated_at = ?
                       WHERE id = ?""",
                    (failed_attempts, new_locked, now, user_id),
                )
                self._conn.commit()
                logger.warning("Аккаунт '%s' заблокирован (3 неудачные попытки)", username)
                raise AccountLockedError(
                    f"Аккаунт '{username}' заблокирован на {LOCKOUT_MINUTES} минут"
                )
            else:
                self._conn.execute(
                    "UPDATE users SET failed_attempts = ?, updated_at = ? WHERE id = ?",
                    (failed_attempts, now, user_id),
                )
                self._conn.commit()
                raise InvalidCredentialsError(
                    f"Неверный пароль. Осталось попыток: {MAX_LOGIN_ATTEMPTS - failed_attempts}"
                )

        # Успешный вход — сброс failed_attempts
        self._conn.execute(
            "UPDATE users SET failed_attempts = 0, locked_until = NULL, updated_at = ? WHERE id = ?",
            (now, user_id),
        )
        self._conn.commit()

        # Создание сессии
        user = User(
            id=user_id,
            username=username,
            password_hash=password_hash,
            is_active=True,
            failed_attempts=0,
            locked_until=None,
            created_at="",
            updated_at=now,
        )
        token = self._create_session(user)

        logger.info("Пользователь '%s' вошёл в систему", username)
        return token

    # -----------------------------------------------------------------------
    # Выход
    # -----------------------------------------------------------------------

    def logout(self, token: str) -> bool:
        """Деактивирует сессию по токену.

        Args:
            token: Токен сессии.

        Returns:
            True если сессия деактивирована.
        """
        cursor = self._conn.execute(
            "UPDATE sessions SET is_active = 0 WHERE token = ? AND is_active = 1",
            (token,),
        )
        self._conn.commit()

        if cursor.rowcount > 0:
            logger.info("Сессия деактивирована: %s...", token[:8])
            return True
        return False

    # -----------------------------------------------------------------------
    # Валидация токена
    # -----------------------------------------------------------------------

    def validate_token(self, token: str) -> Optional[str]:
        """Проверяет валидность токена.

        Args:
            token: Токен сессии.

        Returns:
            Имя пользователя если токен валиден, иначе None.
        """
        now = self._now()
        row = self._conn.execute(
            """SELECT username FROM sessions
               WHERE token = ? AND is_active = 1 AND expires_at > ?""",
            (token, now),
        ).fetchone()

        if row:
            return row["username"]
        return None

    # -----------------------------------------------------------------------
    # Смена пароля
    # -----------------------------------------------------------------------

    def change_password(
        self, username: str, old_password: str, new_password: str
    ) -> bool:
        """Меняет пароль пользователя.

        Args:
            username: Имя пользователя.
            old_password: Текущий пароль.
            new_password: Новый пароль.

        Returns:
            True если пароль изменён.

        Raises:
            UserNotFoundError: Если пользователь не найден.
            InvalidCredentialsError: Если старый пароль неверен.
            PasswordValidationError: Если новый пароль не прошёл валидацию.
        """
        user = self._get_user(username)
        if user is None:
            raise UserNotFoundError(f"Пользователь '{username}' не найден")

        if not self._check_password(old_password, user.password_hash):
            raise InvalidCredentialsError("Старый пароль неверен")

        self._validate_password(new_password)
        new_hash = self._hash_password(new_password)
        now = self._now()

        self._conn.execute(
            "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
            (new_hash, now, user.id),
        )
        self._conn.commit()

        # Инвалидация всех сессий пользователя
        self._conn.execute(
            "UPDATE sessions SET is_active = 0 WHERE user_id = ?", (user.id,)
        )
        self._conn.commit()

        logger.info("Пароль пользователя '%s' изменён", username)
        return True

    # -----------------------------------------------------------------------
    # Блокировка
    # -----------------------------------------------------------------------

    def is_locked(self, username: str) -> bool:
        """Проверяет заблокирован ли аккаунт.

        Args:
            username: Имя пользователя.

        Returns:
            True если аккаунт заблокирован.
        """
        user = self._get_user(username)
        if user is None or user.locked_until is None:
            return False

        locked_until = datetime.fromisoformat(user.locked_until)
        now = datetime.now(timezone.utc)

        if now < locked_until:
            return True

        # Время блокировки истекло — разблокируем
        self._unlock_account(username)
        return False

    def reset_failed_attempts(self, username: str) -> bool:
        """Сбрасывает счётчик неудачных попыток.

        Args:
            username: Имя пользователя.

        Returns:
            True если счётчик сброшен.
        """
        return self._reset_failed_attempts_db(username)

    # -----------------------------------------------------------------------
    # Получение информации
    # -----------------------------------------------------------------------

    def get_user(self, username: str) -> Optional[User]:
        """Возвращает информацию о пользователе (публичный метод).

        Args:
            username: Имя пользователя.

        Returns:
            User или None.
        """
        return self._get_user(username)

    def get_active_sessions(self, username: str) -> list[Session]:
        """Возвращает активные сессии пользователя.

        Args:
            username: Имя пользователя.

        Returns:
            Список активных сессий.
        """
        now = self._now()
        rows = self._conn.execute(
            """SELECT token, user_id, username, created_at, expires_at, is_active
               FROM sessions
               WHERE username = ? AND is_active = 1 AND expires_at > ?
               ORDER BY created_at DESC""",
            (username, now),
        ).fetchall()

        return [
            Session(
                token=r["token"],
                user_id=r["user_id"],
                username=r["username"],
                created_at=r["created_at"],
                expires_at=r["expires_at"],
                is_active=bool(r["is_active"]),
            )
            for r in rows
        ]

    def cleanup_expired_sessions(self) -> int:
        """Удаляет истёкшие сессии.

        Returns:
            Количество удалённых сессий.
        """
        now = self._now()
        cursor = self._conn.execute(
            "DELETE FROM sessions WHERE expires_at <= ? OR is_active = 0",
            (now,),
        )
        self._conn.commit()
        count = cursor.rowcount
        if count > 0:
            logger.debug("Очищено %d истёкших сессий", count)
        return count

    # -----------------------------------------------------------------------
    # Внутренние методы (SQLite)
    # -----------------------------------------------------------------------

    def _get_user(self, username: str) -> Optional[User]:
        """Получает пользователя из БД."""
        row = self._conn.execute(
            """SELECT id, username, password_hash, is_active, failed_attempts,
                      locked_until, created_at, updated_at
               FROM users WHERE username = ?""",
            (username,),
        ).fetchone()

        if row is None:
            return None

        return User(
            id=row["id"],
            username=row["username"],
            password_hash=row["password_hash"],
            is_active=bool(row["is_active"]),
            failed_attempts=row["failed_attempts"],
            locked_until=row["locked_until"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _create_session(self, user: User) -> str:
        """Создаёт новую сессию и возвращает токен."""
        token = self._generate_token()
        now = datetime.now(timezone.utc)
        expires = now + timedelta(hours=TOKEN_EXPIRY_HOURS)

        self._conn.execute(
            """INSERT INTO sessions (token, user_id, username, created_at, expires_at, is_active)
               VALUES (?, ?, ?, ?, ?, 1)""",
            (token, user.id, user.username, now.isoformat(), expires.isoformat()),
        )
        self._conn.commit()

        logger.debug("Сессия создана для '%s', expires: %s", user.username, expires.isoformat())
        return token

    def _increment_failed_attempts(self, username: str) -> None:
        """Увеличивает счётчик неудачных попыток."""
        self._conn.execute(
            """UPDATE users SET failed_attempts = failed_attempts + 1,
                                updated_at = ?
               WHERE username = ?""",
            (self._now(), username),
        )
        self._conn.commit()

    def _reset_failed_attempts_db(self, username: str) -> bool:
        """Сбрасывает счётчик неудачных попыток (внутренний)."""
        cursor = self._conn.execute(
            """UPDATE users SET failed_attempts = 0, locked_until = NULL,
                                updated_at = ?
               WHERE username = ? AND (failed_attempts > 0 OR locked_until IS NOT NULL)""",
            (self._now(), username),
        )
        self._conn.commit()
        return cursor.rowcount > 0

    def _lock_account(self, username: str) -> None:
        """Блокирует аккаунт на LOCKOUT_MINUTES."""
        locked_until = (
            datetime.now(timezone.utc) + timedelta(minutes=LOCKOUT_MINUTES)
        ).isoformat()

        self._conn.execute(
            """UPDATE users SET locked_until = ?, updated_at = ?
               WHERE username = ?""",
            (locked_until, self._now(), username),
        )
        self._conn.commit()
        logger.warning("Аккаунт '%s' заблокирован до %s", username, locked_until)

    def _unlock_account(self, username: str) -> None:
        """Разблокирует аккаунт."""
        self._conn.execute(
            """UPDATE users SET locked_until = NULL, failed_attempts = 0,
                                updated_at = ?
               WHERE username = ?""",
            (self._now(), username),
        )
        self._conn.commit()
        logger.info("Аккаунт '%s' разблокирован", username)

    # -----------------------------------------------------------------------
    # Закрытие
    # -----------------------------------------------------------------------

    def close(self) -> None:
        """Закрывает соединение с БД."""
        self._conn.close()

    def __enter__(self) -> "Authenticator":
        return self

    def __exit__(self, *args) -> None:
        self.close()
