"""Entry point for the Smart Face Attendance Management System."""

import sys

from PySide6.QtWidgets import QApplication, QDialog

from app.config import APP_NAME, ensure_directories
from app.core.authentication import AuthenticationService
from app.database.db_manager import DatabaseManager
from app.ui.login_dialog import LoginDialog
from app.ui.main_window import MainWindow
from app.ui.styles import LIGHT_STYLESHEET
from app.utils.logger import get_logger, setup_logging


def main() -> int:
    """Initialize local directories, SQLite database, and launch the PySide6 desktop app."""
    setup_logging()
    logger = get_logger("main")
    ensure_directories()

    db = DatabaseManager()
    db.initialize()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyleSheet(LIGHT_STYLESHEET)

    auth_service = AuthenticationService(db)

    while True:
        login_dlg = LoginDialog(auth_service)
        if login_dlg.exec() != QDialog.DialogCode.Accepted or not login_dlg.logged_in_user:
            logger.info("Application exited from login dialog.")
            return 0

        main_win = MainWindow(db, login_dlg.logged_in_user)
        should_relogin = False

        def _on_logout() -> None:
            nonlocal should_relogin
            should_relogin = True
            main_win.close()

        main_win.logout_requested.connect(_on_logout)
        main_win.show()
        app.exec()

        if not should_relogin:
            logger.info("Application closed cleanly.")
            return 0


if __name__ == "__main__":
    sys.exit(main())
