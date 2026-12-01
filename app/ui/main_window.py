"""Main application window with top header, sidebar navigation, and stacked modules."""

from datetime import datetime
from typing import Any, Dict

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.config import APP_NAME
from app.core.academic_service import AcademicService
from app.core.attendance_service import AttendanceService
from app.core.authentication import AuthenticationService
from app.core.report_service import ReportService
from app.core.student_service import StudentService
from app.database.db_manager import DatabaseManager
from app.ui.attendance_register import AttendanceRegisterPage
from app.ui.attendance_scanner import TakeAttendancePage
from app.ui.dashboard import DashboardPage
from app.ui.defaulters import DefaultersPage
from app.ui.reports import ReportsPage
from app.ui.settings import SettingsPage
from app.ui.student_enrollment import StudentEnrollmentPage
from app.ui.student_management import StudentManagementPage
from app.ui.subject_management import SubjectManagementPage
from app.ui.widgets import ask_confirm


class MainWindow(QMainWindow):
    """Primary desktop window hosting header, navigation sidebar, and all functional modules."""

    logout_requested = Signal()

    def __init__(self, db: DatabaseManager, current_user: Dict[str, Any], parent=None) -> None:
        super().__init__(parent)
        self.db = db
        self.current_user = current_user

        self.auth_service = AuthenticationService(db)
        self.academic_service = AcademicService(db)
        self.student_service = StudentService(db)
        self.attendance_service = AttendanceService(db)
        self.report_service = ReportService(db)

        self.setWindowTitle(f"{APP_NAME} — {current_user['full_name']} ({current_user['role']})")
        self.resize(1320, 820)
        self.setMinimumSize(1080, 700)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Top Header
        root.addWidget(self._build_top_header())

        # Body: Sidebar + Content Stack
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self.nav_buttons: Dict[str, QPushButton] = {}
        body.addWidget(self._build_sidebar())

        self.stack = QStackedWidget()
        self.pages: Dict[str, QWidget] = {
            "dashboard": DashboardPage(self.academic_service, self.attendance_service),
            "attendance_register": AttendanceRegisterPage(
                self.academic_service, self.attendance_service, current_user
            ),
            "enroll_student": StudentEnrollmentPage(
                db, self.academic_service, self.student_service, self.attendance_service, current_user
            ),
            "take_attendance": TakeAttendancePage(
                db, self.academic_service, self.student_service, self.attendance_service, current_user
            ),
            "defaulters": DefaultersPage(db, self.academic_service, self.attendance_service),
            "student_management": StudentManagementPage(
                db, self.academic_service, self.student_service, self.attendance_service, current_user
            ),
            "subject_management": SubjectManagementPage(self.academic_service, current_user),
            "reports": ReportsPage(db, self.academic_service, self.report_service),
            "settings": SettingsPage(db, self.auth_service, current_user),
        }

        for page in self.pages.values():
            self.stack.addWidget(page)

        body.addWidget(self.stack, 1)
        root.addLayout(body, 1)

        # Wire cross-module signals
        dashboard: DashboardPage = self.pages["dashboard"]  # type: ignore
        dashboard.navigate_requested.connect(self.navigate_to)
        dashboard.academic_context_changed.connect(self._sync_academic_context)

        subj_mgmt: SubjectManagementPage = self.pages["subject_management"]  # type: ignore
        subj_mgmt.structure_updated.connect(self._on_structure_updated)

        # Live clock in header
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self._update_clock)
        self.clock_timer.start(1000)
        self._update_clock()

        self.navigate_to("dashboard")

    def _build_top_header(self) -> QFrame:
        header = QFrame()
        header.setObjectName("TopHeader")
        header.setFixedHeight(58)

        h = QHBoxLayout(header)
        h.setContentsMargins(18, 8, 18, 8)
        h.setSpacing(14)

        logo = QLabel(APP_NAME)
        logo.setStyleSheet(
            "font-size: 16px; font-weight: 800; color: #1B365D; letter-spacing: 0.5px; background: transparent;"
        )
        h.addWidget(logo)

        h.addStretch()

        self.clock_lbl = QLabel("")
        self.clock_lbl.setStyleSheet("color: #475569; font-weight: 600; background: transparent;")
        h.addWidget(self.clock_lbl)

        user_lbl = QLabel(
            f"User: {self.current_user['full_name']} ({self.current_user['role']})"
        )
        user_lbl.setStyleSheet(
            "background-color: #EFF6FF; color: #1B365D; border: 1px solid #BFDBFE; "
            "border-radius: 6px; padding: 5px 10px; font-weight: 600;"
        )
        h.addWidget(user_lbl)

        settings_btn = QPushButton("Settings")
        settings_btn.setObjectName("SecondaryBtn")
        settings_btn.clicked.connect(lambda: self.navigate_to("settings"))
        h.addWidget(settings_btn)

        logout_btn = QPushButton("Logout")
        logout_btn.setObjectName("DangerBtn")
        logout_btn.clicked.connect(self._logout)
        h.addWidget(logout_btn)

        return header

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(226)

        v = QVBoxLayout(sidebar)
        v.setContentsMargins(12, 16, 12, 16)
        v.setSpacing(6)

        nav_items = [
            ("Dashboard", "dashboard"),
            ("Attendance Register", "attendance_register"),
            ("Enroll Student", "enroll_student"),
            ("Take Attendance", "take_attendance"),
            ("Defaulters", "defaulters"),
            ("Student Management", "student_management"),
            ("Subject Management", "subject_management"),
            ("Reports", "reports"),
            ("Settings", "settings"),
        ]

        for label, key in nav_items:
            btn = QPushButton(label)
            btn.setObjectName("SidebarNavBtn")
            btn.setProperty("active", False)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, k=key: self.navigate_to(k))
            v.addWidget(btn)
            self.nav_buttons[key] = btn

        v.addStretch()
        footer = QLabel("Local Biometric Engine\nOpenCV LBPH + SQLite")
        footer.setStyleSheet("color: #94A3B8; font-size: 11px; background: transparent; padding: 6px;")
        v.addWidget(footer)
        return sidebar

    def _update_clock(self) -> None:
        self.clock_lbl.setText(datetime.now().strftime("%d-%m-%Y  |  %I:%M:%S %p"))

    def navigate_to(self, key: str) -> None:
        if key not in self.pages:
            return

        for btn_key, btn in self.nav_buttons.items():
            btn.setProperty("active", btn_key == key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        page = self.pages[key]
        self.stack.setCurrentWidget(page)

        # Refresh live data when switching pages
        if key == "dashboard":
            page.refresh_data()  # type: ignore
        elif key == "attendance_register":
            page.refresh_data()  # type: ignore
        elif key == "enroll_student":
            page.refresh_enrolled_table()  # type: ignore
        elif key == "take_attendance":
            page.reload_options()  # type: ignore
        elif key == "defaulters":
            page.refresh_data()  # type: ignore
        elif key == "student_management":
            page.refresh_data()  # type: ignore
        elif key == "subject_management":
            page.refresh_all()  # type: ignore
        elif key == "reports":
            page.generate_report()  # type: ignore
        elif key == "settings":
            page.refresh_audit_logs()  # type: ignore

    def _sync_academic_context(self, ctx: Dict[str, Any]) -> None:
        self.pages["attendance_register"].set_academic_context(ctx)  # type: ignore
        self.pages["enroll_student"].set_academic_context(ctx)  # type: ignore
        self.pages["take_attendance"].set_academic_context(ctx)  # type: ignore

    def _on_structure_updated(self) -> None:
        self.pages["dashboard"].reload_filters()  # type: ignore
        self.pages["enroll_student"].reload_dropdowns()  # type: ignore
        self.pages["take_attendance"].reload_options()  # type: ignore

    def _logout(self) -> None:
        if not ask_confirm(self, "Logout", "Are you sure you want to log out?"):
            return
        self.pages["take_attendance"].shutdown_camera()  # type: ignore
        self.logout_requested.emit()

    def closeEvent(self, event) -> None:
        self.pages["take_attendance"].shutdown_camera()  # type: ignore
        super().closeEvent(event)
