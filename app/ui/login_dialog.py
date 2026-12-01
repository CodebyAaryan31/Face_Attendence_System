"""Login dialog for Administrator and Teacher authentication."""

from typing import Any, Dict, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from app.config import APP_NAME
from app.core.authentication import AuthenticationService


class LoginDialog(QDialog):
    """Modal login dialog authenticating users against SQLite."""

    def __init__(self, auth_service: AuthenticationService, parent=None) -> None:
        super().__init__(parent)
        self.auth_service = auth_service
        self.logged_in_user: Optional[Dict[str, Any]] = None

        self.setWindowTitle(f"{APP_NAME} — Login")
        self.setFixedSize(420, 350)
        self.setModal(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 28, 28, 24)
        root.setSpacing(14)

        card = QFrame()
        card.setObjectName("Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 22, 24, 22)
        card_layout.setSpacing(12)

        title = QLabel(APP_NAME)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 17px; font-weight: 700; color: #1B365D; background: transparent;")

        subtitle = QLabel("Sign in with your Administrator or Teacher account")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("font-size: 12px; color: #64748B; background: transparent;")

        self.username_input = QLineEdit()
        self.username_input.setPlaceholderText("Username (e.g. admin or teacher)")

        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Password")
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.returnPressed.connect(self._attempt_login)

        self.error_label = QLabel("")
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet("color: #DC2626; font-size: 12px; background: transparent;")
        self.error_label.setVisible(False)

        self.login_btn = QPushButton("Sign In")
        self.login_btn.setMinimumHeight(36)
        self.login_btn.clicked.connect(self._attempt_login)

        hint_lbl = QLabel("Default Admin: admin / admin123   |   Teacher: teacher / teacher123")
        hint_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint_lbl.setStyleSheet("font-size: 11px; color: #64748B; background: transparent;")

        card_layout.addWidget(title)
        card_layout.addWidget(subtitle)
        card_layout.addSpacing(6)
        card_layout.addWidget(self.username_input)
        card_layout.addWidget(self.password_input)
        card_layout.addWidget(self.error_label)
        card_layout.addWidget(self.login_btn)
        card_layout.addWidget(hint_lbl)

        root.addWidget(card)

    def _attempt_login(self) -> None:
        self.error_label.setVisible(False)
        try:
            user = self.auth_service.authenticate(
                self.username_input.text(), self.password_input.text()
            )
            self.logged_in_user = user
            self.accept()
        except ValueError as exc:
            self.error_label.setText(str(exc))
            self.error_label.setVisible(True)
        except Exception as exc:
            self.error_label.setText(f"Login failed: {exc}")
            self.error_label.setVisible(True)
