"""Student Management module for searching, editing, re-enrolling, and deactivating students."""

from typing import Any, Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.core.academic_service import AcademicService
from app.core.attendance_service import AttendanceService
from app.core.student_service import StudentService
from app.database.db_manager import DatabaseManager
from app.database.repositories import SettingsRepository
from app.recognition.model_trainer import LBPHModelTrainer
from app.ui.attendance_register import StudentProfileDialog
from app.ui.student_enrollment import EditStudentDialog, FaceCaptureDialog
from app.ui.widgets import (
    AcademicFilterBar,
    PageHeader,
    ask_confirm,
    configure_table,
    show_error,
    show_info,
)


class StudentManagementPage(QWidget):
    """Administrator/Teacher directory for managing student records and face profiles."""

    def __init__(
        self,
        db: DatabaseManager,
        academic_service: AcademicService,
        student_service: StudentService,
        attendance_service: AttendanceService,
        current_user: Dict[str, Any],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.academic_service = academic_service
        self.student_service = student_service
        self.attendance_service = attendance_service
        self.settings_repo = SettingsRepository(db)
        self.trainer = LBPHModelTrainer(db)
        self.current_user = current_user
        self._students: List[Dict[str, Any]] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        layout.addWidget(
            PageHeader(
                "Student Management",
                "Search, filter, update details, re-enroll face data, or deactivate students without losing attendance history.",
            )
        )

        self.filter_bar = AcademicFilterBar(academic_service, include_all_option=True)
        self.filter_bar.selection_changed.connect(lambda _: self.refresh_data())
        layout.addWidget(self.filter_bar)

        ctrl_card = QFrame()
        ctrl_card.setObjectName("Card")
        ctrl = QHBoxLayout(ctrl_card)
        ctrl.setContentsMargins(14, 10, 14, 10)
        ctrl.setSpacing(10)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search by Name, Roll No., Student ID, or Email...")
        self.search_input.textChanged.connect(lambda _: self.refresh_data())
        ctrl.addWidget(self.search_input, 1)

        self.show_inactive_cb = QCheckBox("Include Deactivated")
        self.show_inactive_cb.stateChanged.connect(lambda _: self.refresh_data())
        ctrl.addWidget(self.show_inactive_cb)

        for label, slot, obj in (
            ("View Profile & History", self._view_profile, ""),
            ("Edit Info", self._edit_student, "SecondaryBtn"),
            ("Re-enroll Face", self._reenroll_face, "WarningBtn"),
            ("Toggle Active", self._toggle_active, "DangerBtn"),
        ):
            btn = QPushButton(label)
            if obj:
                btn.setObjectName(obj)
            btn.clicked.connect(slot)
            ctrl.addWidget(btn)

        layout.addWidget(ctrl_card)

        self.table = QTableWidget()
        configure_table(
            self.table,
            [
                "Student ID",
                "Roll No.",
                "Full Name",
                "Department",
                "Year",
                "Semester",
                "Section",
                "Email",
                "Face Samples",
                "Status",
            ],
        )
        self.table.doubleClicked.connect(self._view_profile)
        layout.addWidget(self.table, 1)

        self.refresh_data()

    def refresh_data(self) -> None:
        ctx = self.filter_bar.get_selection()
        self._students = self.student_service.list_students(
            department_id=ctx.get("department_id"),
            academic_year_id=ctx.get("academic_year_id"),
            semester_id=ctx.get("semester_id"),
            section_id=ctx.get("section_id"),
            search=self.search_input.text(),
            active_only=not self.show_inactive_cb.isChecked(),
        )
        self.table.setRowCount(len(self._students))
        for r_idx, s in enumerate(self._students):
            vals = [
                s["student_id"],
                s["roll_number"],
                s["full_name"],
                s["department_name"],
                s["academic_year_name"],
                s["semester_name"],
                s["section_name"],
                s["email"],
                str(s["sample_count"]),
                "Active" if s["is_active"] else "Deactivated",
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(r_idx, c_idx, item)

    def _selected_student(self) -> Optional[Dict[str, Any]]:
        row = self.table.currentRow()
        if row < 0 or row >= len(self._students):
            show_error(self, "No Selection", "Please select a student from the table.")
            return None
        return self._students[row]

    def _view_profile(self) -> None:
        stu = self._selected_student()
        if stu:
            StudentProfileDialog(self.attendance_service, stu["id"], self).exec()

    def _edit_student(self) -> None:
        stu = self._selected_student()
        if not stu:
            return
        dlg = EditStudentDialog(
            self.academic_service, self.student_service, stu, self.current_user, self
        )
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.refresh_data()
            show_info(self, "Saved", "Student information updated successfully.")

    def _reenroll_face(self) -> None:
        stu = self._selected_student()
        if not stu:
            return
        lbph_label = stu.get("lbph_label") or self.student_service.get_next_lbph_label()
        cam_idx = int(self.settings_repo.get("camera_index", "0"))
        target_samples = int(self.settings_repo.get("samples_per_student", "25"))

        dlg = FaceCaptureDialog(
            student_name=stu["full_name"],
            lbph_label=lbph_label,
            camera_index=cam_idx,
            target_samples=target_samples,
            parent=self,
        )
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.captured_count > 0:
            try:
                self.student_service.update_face_profile(
                    stu["id"], lbph_label, dlg.captured_count, dlg.samples_dir, False, self.current_user
                )
                self.trainer.train()
                self.refresh_data()
                show_info(self, "Re-enrolled", "Face samples updated and recognition model retrained.")
            except Exception as exc:
                show_error(self, "Error", str(exc))

    def _toggle_active(self) -> None:
        stu = self._selected_student()
        if not stu:
            return
        new_active = not bool(stu["is_active"])
        verb = "Activate" if new_active else "Deactivate"
        if not ask_confirm(
            self,
            f"{verb} Student",
            f"{verb} {stu['full_name']} ({stu['roll_number']})?\n"
            "All attendance history will remain intact.",
        ):
            return
        self.student_service.set_student_active(stu["id"], new_active, self.current_user)
        self.refresh_data()
        show_info(self, "Updated", f"Student {verb.lower()}d successfully.")
