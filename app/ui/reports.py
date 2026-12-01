"""Attendance Reports module supporting 6 report types and OpenPyXL Excel export."""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.config import EXPORTS_DIR
from app.core.academic_service import AcademicService
from app.core.report_service import ReportService
from app.database.db_manager import DatabaseManager
from app.database.repositories import SettingsRepository
from app.ui.widgets import (
    AcademicFilterBar,
    PageHeader,
    configure_table,
    show_error,
    show_info,
)
from app.utils.excel_export import export_table_to_excel


class ReportsPage(QWidget):
    """Generates Daily, Subject-wise, Student-wise, Section-wise, Monthly, and Defaulter reports."""

    REPORT_TYPES = [
        "Daily Attendance Report",
        "Subject-Wise Attendance Report",
        "Student-Wise Attendance Report",
        "Section-Wise Attendance Report",
        "Monthly Attendance Report",
        "Defaulter Report",
    ]

    def __init__(
        self,
        db: DatabaseManager,
        academic_service: AcademicService,
        report_service: ReportService,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.academic_service = academic_service
        self.report_service = report_service
        self.settings_repo = SettingsRepository(db)
        self._headers: List[str] = []
        self._table_rows: List[List[Any]] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        layout.addWidget(
            PageHeader(
                "Attendance Reports",
                "Generate verified reports from SQLite attendance records and export to Excel.",
            )
        )

        self.filter_bar = AcademicFilterBar(academic_service, include_all_option=True)
        layout.addWidget(self.filter_bar)

        ctrl_card = QFrame()
        ctrl_card.setObjectName("Card")
        ctrl = QHBoxLayout(ctrl_card)
        ctrl.setContentsMargins(14, 10, 14, 10)
        ctrl.setSpacing(10)

        ctrl.addWidget(QLabel("Report Type:"))
        self.report_combo = QComboBox()
        self.report_combo.addItems(self.REPORT_TYPES)
        self.report_combo.setMinimumWidth(220)
        ctrl.addWidget(self.report_combo)

        ctrl.addWidget(QLabel("From:"))
        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDisplayFormat("yyyy-MM-dd")
        self.date_from.setDate(QDate.currentDate().addMonths(-1))
        ctrl.addWidget(self.date_from)

        ctrl.addWidget(QLabel("To:"))
        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDisplayFormat("yyyy-MM-dd")
        self.date_to.setDate(QDate.currentDate())
        ctrl.addWidget(self.date_to)

        ctrl.addStretch()

        gen_btn = QPushButton("Generate Report")
        gen_btn.clicked.connect(self.generate_report)
        ctrl.addWidget(gen_btn)

        export_btn = QPushButton("Export to Excel")
        export_btn.setObjectName("SuccessBtn")
        export_btn.clicked.connect(self._export_excel)
        ctrl.addWidget(export_btn)

        layout.addWidget(ctrl_card)

        self.table = QTableWidget()
        layout.addWidget(self.table, 1)

        self.generate_report()

    def generate_report(self) -> None:
        rtype = self.report_combo.currentText()
        ctx = self.filter_bar.get_selection()
        d_from = self.date_from.date().toString("yyyy-MM-dd")
        d_to = self.date_to.date().toString("yyyy-MM-dd")
        dept_id = ctx.get("department_id")
        year_id = ctx.get("academic_year_id")
        sem_id = ctx.get("semester_id")
        sec_id = ctx.get("section_id")

        if rtype == "Daily Attendance Report":
            data = self.report_service.daily_report(d_from, d_to, dept_id, year_id, sem_id, sec_id)
            self._headers = ["Date", "Department", "Year", "Semester", "Section", "Subject", "Session", "Total", "Present", "Absent", "Attendance %"]
            self._table_rows = [
                [r["date"], r["department"], r["academic_year"], r["semester"], r["section"], r["subject"], r["session"], r["total_students"], r["present_count"], r["absent_count"], r["percentage"]]
                for r in data
            ]
        elif rtype == "Subject-Wise Attendance Report":
            data = self.report_service.subject_wise_report(d_from, d_to, dept_id, year_id, sem_id, sec_id)
            self._headers = ["Code", "Subject", "Department", "Year", "Semester", "Section", "Sessions", "Present Marks", "Absent Marks", "Avg Attendance"]
            self._table_rows = [
                [r["subject_code"], r["subject_name"], r["department"], r["academic_year"], r["semester"], r["section"], r["total_sessions"], r["present_marks"], r["absent_marks"], r["avg_attendance"]]
                for r in data
            ]
        elif rtype == "Student-Wise Attendance Report":
            data = self.report_service.student_wise_report(d_from, d_to, dept_id, year_id, sem_id, sec_id)
            self._headers = ["Student ID", "Roll No.", "Name", "Department", "Year", "Semester", "Section", "Total Classes", "Present", "Absent", "Attendance %"]
            self._table_rows = [
                [r["student_id"], r["roll_number"], r["full_name"], r["department"], r["academic_year"], r["semester"], r["section"], r["total_classes"], r["present_count"], r["absent_count"], r["percentage"]]
                for r in data
            ]
        elif rtype == "Section-Wise Attendance Report":
            data = self.report_service.section_wise_report(d_from, d_to, dept_id, year_id, sem_id)
            self._headers = ["Department", "Year", "Semester", "Section", "Enrolled Students", "Sessions", "Present Marks", "Absent Marks", "Avg Attendance"]
            self._table_rows = [
                [r["department"], r["academic_year"], r["semester"], r["section"], r["enrolled_students"], r["total_sessions"], r["present_marks"], r["absent_marks"], r["avg_attendance"]]
                for r in data
            ]
        elif rtype == "Monthly Attendance Report":
            data = self.report_service.monthly_report(d_from, d_to, dept_id, year_id, sem_id, sec_id)
            self._headers = ["Month", "Department", "Year", "Semester", "Section", "Sessions", "Present Marks", "Absent Marks", "Avg Attendance"]
            self._table_rows = [
                [r["month"], r["department"], r["academic_year"], r["semester"], r["section"], r["total_sessions"], r["present_marks"], r["absent_marks"], r["avg_attendance"]]
                for r in data
            ]
        else:
            data = self.report_service.defaulter_report(dept_id, year_id, sem_id, sec_id)
            self._headers = ["Roll No.", "Student ID", "Name", "Department", "Section", "Subject", "Present", "Total Classes", "Attendance %", "Status"]
            self._table_rows = [
                [
                    r["roll_number"],
                    r["student_id"],
                    r["full_name"],
                    r["department_name"],
                    r["section_name"],
                    f"{r['subject_code']} - {r['subject_name']}",
                    r["present_count"],
                    r["total_classes"],
                    f"{r['attendance_percentage']:.2f}%" if r["attendance_percentage"] is not None else "N/A",
                    r["status"],
                ]
                for r in data
            ]

        configure_table(self.table, self._headers)
        self.table.setRowCount(len(self._table_rows))
        for r_idx, row in enumerate(self._table_rows):
            for c_idx, val in enumerate(row):
                item = QTableWidgetItem(str(val))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(r_idx, c_idx, item)

    def _export_excel(self) -> None:
        if not self._table_rows:
            show_error(self, "No Data", "Generate a report with data before exporting.")
            return
        folder = QFileDialog.getExistingDirectory(
            self, "Select Destination Folder", str(EXPORTS_DIR)
        )
        if not folder:
            return

        rtype = self.report_combo.currentText()
        safe_name = rtype.lower().replace(" ", "_").replace("-", "_")
        out_path = Path(folder) / f"{safe_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        ctx = self.filter_bar.get_selection()
        college_name = self.settings_repo.get("college_name", "Smart Attendance System")
        metadata = [
            ("Department", ctx.get("department_name", "All")),
            ("Academic Year", ctx.get("academic_year_name", "All")),
            ("Semester", ctx.get("semester_name", "All")),
            ("Section", ctx.get("section_name", "All")),
            ("Date Range", f"{self.date_from.date().toString('yyyy-MM-dd')} to {self.date_to.date().toString('yyyy-MM-dd')}"),
        ]
        try:
            export_table_to_excel(
                file_path=out_path,
                title=rtype,
                college_name=college_name,
                metadata_lines=metadata,
                headers=self._headers,
                rows=self._table_rows,
            )
            show_info(self, "Export Complete", f"Report exported to:\n{out_path}")
        except Exception as exc:
            show_error(self, "Export Error", str(exc))
