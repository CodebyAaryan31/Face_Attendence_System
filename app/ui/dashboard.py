"""Main Dashboard page with Academic Selection Panel, live SQLite KPIs, and quick navigation."""

from typing import Any, Callable, Dict

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.academic_service import AcademicService
from app.core.attendance_service import AttendanceService
from app.ui.widgets import (
    AcademicFilterBar,
    PageHeader,
    StatCard,
    configure_table,
)


class DashboardPage(QWidget):
    """Dashboard displaying academic workspace selector, live statistics, and module shortcuts."""

    navigate_requested = Signal(str)
    academic_context_changed = Signal(dict)

    def __init__(
        self,
        academic_service: AcademicService,
        attendance_service: AttendanceService,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.academic_service = academic_service
        self.attendance_service = attendance_service

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(14)

        layout.addWidget(
            PageHeader(
                "Academic Dashboard",
                "Select Department, Academic Year, Semester, and Section to load live class metrics.",
            )
        )

        self.filter_bar = AcademicFilterBar(academic_service, include_all_option=False)
        self.filter_bar.selection_changed.connect(self._on_context_changed)
        layout.addWidget(self.filter_bar)

        # 6 Live KPI Cards (3x2 grid)
        kpi_grid = QGridLayout()
        kpi_grid.setSpacing(12)

        self.card_students = StatCard("Total Enrolled Students", "#1B365D")
        self.card_subjects = StatCard("Total Assigned Subjects", "#2563EB")
        self.card_classes = StatCard("Total Classes Conducted", "#1B365D")
        self.card_present = StatCard("Present Today (Marks)", "#16A34A")
        self.card_absent = StatCard("Absent Today (Marks)", "#DC2626")
        self.card_overall = StatCard("Overall Attendance %", "#2563EB")

        kpi_grid.addWidget(self.card_students, 0, 0)
        kpi_grid.addWidget(self.card_subjects, 0, 1)
        kpi_grid.addWidget(self.card_classes, 0, 2)
        kpi_grid.addWidget(self.card_present, 1, 0)
        kpi_grid.addWidget(self.card_absent, 1, 1)
        kpi_grid.addWidget(self.card_overall, 1, 2)
        layout.addLayout(kpi_grid)

        # Quick Module Navigation Bar
        nav_card = QFrame()
        nav_card.setObjectName("Card")
        nav_layout = QVBoxLayout(nav_card)
        nav_layout.setContentsMargins(16, 12, 16, 12)
        nav_layout.setSpacing(10)

        nav_title = QLabel("Quick Actions")
        nav_title.setObjectName("SectionTitle")
        nav_layout.addWidget(nav_title)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        quick_modules = [
            ("Take Attendance", "take_attendance", "SuccessBtn"),
            ("Attendance Register", "attendance_register", ""),
            ("Enroll Student", "enroll_student", ""),
            ("Defaulters", "defaulters", "WarningBtn"),
            ("Reports", "reports", "SecondaryBtn"),
        ]
        for label, key, obj_name in quick_modules:
            btn = QPushButton(label)
            if obj_name:
                btn.setObjectName(obj_name)
            btn.setMinimumHeight(36)
            btn.clicked.connect(lambda _=False, k=key: self.navigate_requested.emit(k))
            btn_row.addWidget(btn)
        nav_layout.addLayout(btn_row)
        layout.addWidget(nav_card)

        # Recent Sessions Table
        recent_card = QFrame()
        recent_card.setObjectName("Card")
        recent_layout = QVBoxLayout(recent_card)
        recent_layout.setContentsMargins(16, 12, 16, 12)
        recent_layout.setSpacing(8)

        recent_title = QLabel("Recent Attendance Sessions (Selected Class)")
        recent_title.setObjectName("SectionTitle")
        recent_layout.addWidget(recent_title)

        self.recent_table = QTableWidget()
        configure_table(
            self.recent_table,
            ["Date", "Subject", "Session", "Start Time", "Present", "Absent", "Status"],
        )
        recent_layout.addWidget(self.recent_table)
        layout.addWidget(recent_card, 1)

    def get_academic_context(self) -> Dict[str, Any]:
        return self.filter_bar.get_selection()

    def _on_context_changed(self, ctx: Dict[str, Any]) -> None:
        self.refresh_data()
        self.academic_context_changed.emit(ctx)

    def reload_filters(self) -> None:
        self.filter_bar.reload_options()
        self.refresh_data()

    def refresh_data(self) -> None:
        ctx = self.filter_bar.get_selection()
        stats = self.attendance_service.get_dashboard_stats(
            ctx.get("department_id"),
            ctx.get("academic_year_id"),
            ctx.get("semester_id"),
            ctx.get("section_id"),
        )
        self.card_students.set_value(stats["total_students"])
        self.card_subjects.set_value(stats["total_subjects"])
        self.card_classes.set_value(stats["total_classes"])
        self.card_present.set_value(stats["present_today"])
        self.card_absent.set_value(stats["absent_today"])
        self.card_overall.set_value(f"{stats['overall_percentage']:.2f}%")

        sessions = self.attendance_service.list_sessions(
            department_id=ctx.get("department_id"),
            academic_year_id=ctx.get("academic_year_id"),
            semester_id=ctx.get("semester_id"),
            section_id=ctx.get("section_id"),
        )[:10]

        self.recent_table.setRowCount(len(sessions))
        for r_idx, sess in enumerate(sessions):
            vals = [
                sess["session_date"],
                f"{sess['subject_code']} - {sess['subject_name']}",
                sess["session_label"],
                sess["start_time"],
                str(sess["present_count"] or 0),
                str(sess["absent_count"] or 0),
                sess["status"],
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.recent_table.setItem(r_idx, c_idx, item)
