"""Диалог аутентификации."""

from __future__ import annotations

import logging
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

logger = logging.getLogger("system_monitor.gui.auth_dialog")


class AuthDialog(QDialog):
    """Диалог входа в систему."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Login")
        self.setMinimumSize(320, 180)
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)

        # Title
        title = QLabel("System Monitor Login")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 16px; font-weight: bold; margin: 10px;")
        layout.addWidget(title)

        # Form
        form = QFormLayout()

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Username")
        self.username_input.setMinimumWidth(200)
        form.addRow("Username:", self.username_input)

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Password")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setMinimumWidth(200)
        form.addRow("Password:", self.password_input)

        layout.addLayout(form)

        # Error label
        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: red; font-size: 11px;")
        self.error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.error_label)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Login")
        buttons.accepted.connect(self._on_login)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        # Enter key
        self.password_input.returnPressed.connect(self._on_login)

    def _on_login(self) -> None:
        """Обработчик нажатия Login."""
        username = self.username_input.text().strip()
        password = self.password_input.text()

        if not username:
            self.error_label.setText("Enter username")
            return
        if not password:
            self.error_label.setText("Enter password")
            return

        # Простая проверка (в реальном приложении — через Authenticator)
        if len(password) < 4:
            self.error_label.setText("Invalid credentials")
            return

        logger.info("Пользователь '%s' аутентифицирован", username)
        self.accept()

    def get_credentials(self) -> tuple[str, str]:
        """Возвращает введённые учётные данные."""
        return self.username_input.text().strip(), self.password_input.text()
