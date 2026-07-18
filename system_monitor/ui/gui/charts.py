"""Графики производительности."""

from __future__ import annotations

from PyQt6.QtWidgets import QWidget, QVBoxLayout


class ChartsWidget(QWidget):
    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        self.placeholder = QLabel("Графики (в разработке)")
        layout.addWidget(self.placeholder)
