"""Attendance Register, Student Attendance Profile, and Session History inspection."""

from typing import Any, Dict, List

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPushButton,
    QTabWidget,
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
    configure_table,
    show_error,
    show_info,
)


class StudentProfileDialog(QDialog):
    """Detailed Student Attendance Profile showing personal info, subject summary, and date history."""

    def __init__(
        self,
        attendance_service: AttendanceService,
        student_db_id: int,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Student Attendance Profile")
        self.resize(860, 620)

        data = attendance_service.get_student_profile_attendance(student_db_id)
        stu = data["student"]
        subjects = data["subjects"]
        history = data["history"]

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        # Personal & Academic Info Card
        info_card = QFrame()
        info_card.setObjectName("Card")
        grid = QGridLayout(info_card)
        grid.setContentsMargins(16, 12, 16, 12)
        grid.setSpacing(8)

        face_status = (
            f"Enrolled ({stu.get('sample_count', 0)} samples, Trained)"
            if stu.get("is_trained")
            else (
                f"Captured ({stu.get('sample_count', 0)} samples, Pending Training)"
                if stu.get("sample_count")
                else "Not Enrolled"
            )
        )

        fields = [
            ("Student Name:", stu["full_name"]),
            ("Roll Number:", stu["roll_number"]),
            ("Student ID:", stu["student_id"]),
            ("Department:", stu["department_name"]),
            ("Academic Year:", stu["academic_year_name"]),
            ("Semester:", stu["semester_name"]),
            ("Section:", stu["section_name"]),
            ("Enrollment Date:", stu["enrollment_date"]),
            ("Email:", stu["email"]),
            ("Phone:", stu["phone"]),
            ("Face Status:", face_status),
            ("Account Status:", "Active" if stu["is_active"] else "Deactivated"),
        ]
        for idx, (k, v) in enumerate(fields):
            row, col = divmod(idx, 2)
            lbl_k = QLabel(k)
            lbl_k.setStyleSheet("font-weight: 600; color: #475569; background: transparent;")
            lbl_v = QLabel(str(v))
            lbl_v.setStyleSheet("color: #1E293B; background: transparent;")
            grid.addWidget(lbl_k, row, col * 2)
            grid.addWidget(lbl_v, row, col * 2 + 1)

        layout.addWidget(info_card)

        # Subject-wise Summary Table
        sub_lbl = QLabel("Subject-Wise Attendance Summary (Completed Sessions Only)")
        sub_lbl.setObjectName("SectionTitle")
        layout.addWidget(sub_lbl)

        sub_table = QTableWidget()
        configure_table(
            sub_table,
            ["Subject Code", "Subject Name", "Total Classes", "Present", "Absent", "Attendance %"],
        )
        sub_table.setRowCount(len(subjects))
        for r_idx, s_row in enumerate(subjects):
            pct = (
                f"{s_row['attendance_percentage']:.2f}%"
                if s_row["attendance_percentage"] is not None
                else "N/A (0 classes)"
            )
            vals = [
                s_row["subject_code"],
                s_row["subject_name"],
                str(s_row["total_classes"]),
                str(s_row["present_count"]),
                str(s_row["absent_count"]),
                pct,
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                sub_table.setItem(r_idx, c_idx, item)
        sub_table.setMaximumHeight(180)
        layout.addWidget(sub_table)

        # Date-wise History Table
        hist_lbl = QLabel("Date-Wise Attendance History")
        hist_lbl.setObjectName("SectionTitle")
        layout.addWidget(hist_lbl)

        hist_table = QTableWidget()
        configure_table(
            hist_table,
            ["Date", "Subject", "Session", "Status", "Override Note"],
        )
        hist_table.setRowCount(len(history))
        for r_idx, h_row in enumerate(history):
            note = h_row["override_reason"] if h_row["is_manual_override"] else ""
            vals = [
                h_row["session_date"],
                f"{h_row['subject_code']} - {h_row['subject_name']}",
                h_row["session_label"],
                h_row["final_status"],
                note,
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if c_idx == 3:
                    item.setForeground(
                        QColor("#16A34A") if val == "Present" else QColor("#DC2626")
                    )
                hist_table.setItem(r_idx, c_idx, item)
        layout.addWidget(hist_table, 1)

        close_btn = QPushButton("Close")
        close_btn.setObjectName("SecondaryBtn")
        close_btn.clicked.connect(self.accept)
        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)


class SessionDetailsDialog(QDialog):
    """Inspect a completed attendance session and perform authorized audited corrections."""

    def __init__(
        self,
        attendance_service: AttendanceService,
        session_id: int,
        current_user: Dict[str, Any],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.attendance_service = attendance_service
        self.session_id = session_id
        self.current_user = current_user
        self.records: List[Dict[str, Any]] = []

        self.setWindowTitle(f"Attendance Session #{session_id} Details")
        self.resize(780, 540)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        self.header_lbl = QLabel("")
        self.header_lbl.setStyleSheet("font-weight: 600; color: #1B365D; background: transparent;")
        layout.addWidget(self.header_lbl)

        self.table = QTableWidget()
        configure_table(
            self.table,
            ["Roll No.", "Student Name", "Automatic Status", "Final Status", "Override Reason"],
        )
        layout.addWidget(self.table, 1)

        btn_row = QHBoxLayout()
        self.correct_btn = QPushButton("Correct Selected Student Status (Audited)")
        self.correct_btn.setObjectName("WarningBtn")
        self.correct_btn.clicked.connect(self._correct_selected)
        close_btn = QPushButton("Close")
        close_btn.setObjectName("SecondaryBtn")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(self.correct_btn)
        btn_row.addStretch()
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

        self._load()

    def _load(self) -> None:
        data = self.attendance_service.get_session_details(self.session_id)
        sess = data["session"]
        self.records = data["records"]

        self.header_lbl.setText(
            f"{sess['session_date']} | {sess['subject_code']} - {sess['subject_name']} | "
            f"{sess['department_name']} {sess['academic_year_name']} Sec {sess['section_name']} | "
            f"Status: {sess['status']}"
        )
        self.correct_btn.setEnabled(sess["status"] == "Completed")

        self.table.setRowCount(len(self.records))
        for r_idx, rec in enumerate(self.records):
            vals = [
                rec["roll_number"],
                rec["full_name"],
                rec["automatic_status"],
                rec["final_status"],
                rec["override_reason"] or "",
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(r_idx, c_idx, item)

    def _correct_selected(self) -> None:
        row = self.table.currentRow()
        if row < 0 or row >= len(self.records):
            show_error(self, "No Selection", "Please select a student row to correct.")
            return
        rec = self.records[row]
        new_status = "Absent" if rec["final_status"] == "Present" else "Present"
        reason, ok = QInputDialog.getText(
            self,
            "Authorized Attendance Correction",
            f"Change {rec['full_name']} ({rec['roll_number']}) from {rec['final_status']} to {new_status}.\n"
            "Enter mandatory reason for audit log:",
        )
        if not ok:
            return
        try:
            self.attendance_service.correct_completed_record(
                session_id=self.session_id,
                student_db_id=rec["student_id"],
                new_status=new_status,
                reason=reason,
                actor=self.current_user,
            )
            self._load()
            show_info(self, "Updated", "Attendance record updated and logged in audit history.")
        except Exception as exc:
            show_error(self, "Correction Failed", str(exc))


class AttendanceRegisterPage(QWidget):
    """Attendance Register table and Session History viewer."""

    def __init__(
        self,
        academic_service: AcademicService,
        attendance_service: AttendanceService,
        current_user: Dict[str, Any],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.academic_service = academic_service
        self.attendance_service = attendance_service
        self.current_user = current_user
        self._register_rows: List[Dict[str, Any]] = []
        self._session_rows: List[Dict[str, Any]] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        layout.addWidget(
            PageHeader(
                "Attendance Register & Session History",
                "Inspect class-wide attendance percentages, individual student profiles, and completed sessions.",
            )
        )

        self.filter_bar = AcademicFilterBar(academic_service, include_all_option=False)
        self.filter_bar.selection_changed.connect(lambda _: self.refresh_data())
        layout.addWidget(self.filter_bar)

        self.tabs = QTabWidget()

        # Tab 1: Class Register
        reg_tab = QWidget()
        reg_layout = QVBoxLayout(reg_tab)
        reg_layout.setContentsMargins(12, 12, 12, 12)
        reg_layout.setSpacing(10)

        search_row = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by Student Name, Roll Number, or Student ID...")
        self.search_input.textChanged.connect(lambda _: self._load_register())
        refresh_btn = QPushButton("Refresh")
        refresh_btn.setObjectName("SecondaryBtn")
        refresh_btn.clicked.connect(self.refresh_data)
        profile_btn = QPushButton("View Student Profile")
        profile_btn.clicked.connect(self._open_selected_profile)
        search_row.addWidget(self.search_input, 1)
        search_row.addWidget(refresh_btn)
        search_row.addWidget(profile_btn)
        reg_layout.addLayout(search_row)

        self.register_table = QTableWidget()
        configure_table(
            self.register_table,
            [
                "Student ID",
                "Roll No.",
                "Student Name",
                "Department",
                "Year",
                "Semester",
                "Section",
                "Attendance %",
                "Present",
                "Absent",
                "Total Classes",
            ],
        )
        self.register_table.doubleClicked.connect(self._open_selected_profile)
        reg_layout.addWidget(self.register_table, 1)

        hint = QLabel("Tip: Double-click any student row to open their complete Student Attendance Profile.")
        hint.setStyleSheet("color: #64748B; font-size: 11px; background: transparent;")
        reg_layout.addWidget(hint)
        self.tabs.addTab(reg_tab, "Class Attendance Register")

        # Tab 2: Session History
        hist_tab = QWidget()
        hist_layout = QVBoxLayout(hist_tab)
        hist_layout.setContentsMargins(12, 12, 12, 12)
        hist_layout.setSpacing(10)

        hist_top = QHBoxLayout()
        inspect_btn = QPushButton("Inspect / Correct Selected Session")
        inspect_btn.clicked.connect(self._inspect_selected_session)
        hist_top.addStretch()
        hist_top.addWidget(inspect_btn)
        hist_layout.addLayout(hist_top)

        self.sessions_table = QTableWidget()
        configure_table(
            self.sessions_table,
            [
                "Date",
                "Subject",
                "Section",
                "Start Time",
                "End Time",
                "Total",
                "Present",
                "Absent",
                "Status",
            ],
        )
        self.sessions_table.doubleClicked.connect(self._inspect_selected_session)
        hist_layout.addWidget(self.sessions_table, 1)
        self.tabs.addTab(hist_tab, "Session History")

        layout.addWidget(self.tabs, 1)

    def set_academic_context(self, ctx: Dict[str, Any]) -> None:
        self.filter_bar.set_selection(
            ctx.get("department_id"),
            ctx.get("academic_year_id"),
            ctx.get("semester_id"),
            ctx.get("section_id"),
            emit=False,
        )
        self.refresh_data()

    def refresh_data(self) -> None:
        self._load_register()
        self._load_sessions()

    def _load_register(self) -> None:
        ctx = self.filter_bar.get_selection()
        if None in (
            ctx.get("department_id"),
            ctx.get("academic_year_id"),
            ctx.get("semester_id"),
            ctx.get("section_id"),
        ):
            self._register_rows = []
            self.register_table.setRowCount(0)
            return

        self._register_rows = self.attendance_service.get_class_register(
            ctx["department_id"],
            ctx["academic_year_id"],
            ctx["semester_id"],
            ctx["section_id"],
            search=self.search_input.text(),
        )
        self.register_table.setRowCount(len(self._register_rows))
        for r_idx, row in enumerate(self._register_rows):
            pct = (
                f"{row['attendance_percentage']:.2f}%"
                if row["attendance_percentage"] is not None
                else "N/A"
            )
            vals = [
                row["student_id"],
                row["roll_number"],
                row["full_name"],
                row["department_name"],
                row["academic_year_name"],
                row["semester_name"],
                row["section_name"],
                pct,
                str(row["present_count"]),
                str(row["absent_count"]),
                str(row["total_classes"]),
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.register_table.setItem(r_idx, c_idx, item)

    def _load_sessions(self) -> None:
        ctx = self.filter_bar.get_selection()
        self._session_rows = self.attendance_service.list_sessions(
            department_id=ctx.get("department_id"),
            academic_year_id=ctx.get("academic_year_id"),
            semester_id=ctx.get("semester_id"),
            section_id=ctx.get("section_id"),
        )
        self.sessions_table.setRowCount(len(self._session_rows))
        for r_idx, s in enumerate(self._session_rows):
            vals = [
                s["session_date"],
                f"{s['subject_code']} - {s['subject_name']}",
                s["section_name"],
                s["start_time"],
                s["end_time"] or "--",
                str(s["total_students"] or 0),
                str(s["present_count"] or 0),
                str(s["absent_count"] or 0),
                s["status"],
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.sessions_table.setItem(r_idx, c_idx, item)

    def _open_selected_profile(self) -> None:
        row = self.register_table.currentRow()
        if row < 0 or row >= len(self._register_rows):
            show_error(self, "No Selection", "Please select a student from the register.")
            return
        stu_db_id = self._register_rows[row]["student_db_id"]
        dlg = StudentProfileDialog(self.attendance_service, stu_db_id, self)
        dlg.exec()

    def _inspect_selected_session(self) -> None:
        row = self.sessions_table.currentRow()
        if row < 0 or row >= len(self._session_rows):
            show_error(self, "No Selection", "Please select a session from the table.")
            return
        sess_id = self._session_rows[row]["id"]
        dlg = SessionDetailsDialog(
            self.attendance_service, sess_id, self.current_user, self
        )
        dlg.exec()
        self.refresh_data()
