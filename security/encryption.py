"""Шифрование данных."""

from __future__ import annotations

import base64
import logging

from cryptography.fernet import Fernet


class Encryptor:
    def __init__(self, key: bytes | None = None) -> None:
        self.logger = logging.getLogger("system_monitor.encryption")
        self._key = key or Fernet.generate_key()
        self._fernet = Fernet(self._key)

    def encrypt(self, data: bytes) -> bytes:
        return self._fernet.encrypt(data)

    def decrypt(self, token: bytes) -> bytes:
        return self._fernet.decrypt(token)

    def encrypt_string(self, text: str) -> str:
        return base64.urlsafe_b64encode(self.encrypt(text.encode())).decode()

    def decrypt_string(self, token: str) -> str:
        return self.decrypt(base64.urlsafe_b64decode(token.encode())).decode()
