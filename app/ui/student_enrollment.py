"""Student Enrollment module with live face capture, LBPH training, and Enrolled Students tab."""

from typing import Any, Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QTabWidget,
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
from app.recognition.face_capture import FaceCaptureWorker
from app.recognition.model_trainer import LBPHModelTrainer
from app.ui.attendance_register import StudentProfileDialog
from app.ui.widgets import (
    PageHeader,
    ask_confirm,
    configure_table,
    show_error,
    show_info,
)


class FaceCaptureDialog(QDialog):
    """Modal camera dialog for capturing 20-30 quality-checked face samples."""

    def __init__(
        self,
        student_name: str,
        lbph_label: int,
        camera_index: int = 0,
        target_samples: int = 25,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Face Capture — {student_name}")
        self.setFixedSize(720, 620)
        self.setModal(True)

        self.captured_count: int = 0
        self.samples_dir: str = ""
        self._completed = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        self.camera_status_lbl = QLabel("Camera Status: Initializing...")
        self.camera_status_lbl.setStyleSheet("font-weight: 600; color: #1B365D; background: transparent;")
        self.face_status_lbl = QLabel("Face Detection: Waiting for camera...")
        self.face_status_lbl.setStyleSheet("font-weight: 600; color: #2563EB; background: transparent;")

        status_row = QHBoxLayout()
        status_row.addWidget(self.camera_status_lbl)
        status_row.addStretch()
        status_row.addWidget(self.face_status_lbl)
        layout.addLayout(status_row)

        self.preview_lbl = QLabel("Opening Camera...")
        self.preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_lbl.setMinimumSize(640, 440)
        self.preview_lbl.setStyleSheet(
            "background-color: #0F172A; color: #E2E8F0; border-radius: 8px; font-size: 14px;"
        )
        layout.addWidget(self.preview_lbl, 1)

        prog_row = QHBoxLayout()
        self.sample_count_lbl = QLabel(f"Captured Samples: 0 / {target_samples}")
        self.sample_count_lbl.setStyleSheet("font-weight: 600; background: transparent;")
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, target_samples)
        self.progress_bar.setValue(0)
        prog_row.addWidget(self.sample_count_lbl)
        prog_row.addWidget(self.progress_bar, 1)
        layout.addLayout(prog_row)

        btn_row = QHBoxLayout()
        self.cancel_btn = QPushButton("Cancel Capture")
        self.cancel_btn.setObjectName("DangerBtn")
        self.cancel_btn.clicked.connect(self._cancel)
        btn_row.addStretch()
        btn_row.addWidget(self.cancel_btn)
        layout.addLayout(btn_row)

        self.worker = FaceCaptureWorker(
            lbph_label=lbph_label,
            camera_index=camera_index,
            target_samples=target_samples,
            parent=self,
        )
        self.worker.frame_ready.connect(self._on_frame)
        self.worker.status_changed.connect(self._on_status)
        self.worker.progress_updated.connect(self._on_progress)
        self.worker.capture_completed.connect(self._on_completed)
        self.worker.error_occurred.connect(self._on_error)
        self.worker.start()

    def _on_frame(self, img: QImage) -> None:
        pix = QPixmap.fromImage(img).scaled(
            self.preview_lbl.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.preview_lbl.setPixmap(pix)

    def _on_status(self, cam_status: str, face_status: str) -> None:
        self.camera_status_lbl.setText(f"Camera: {cam_status}")
        self.face_status_lbl.setText(f"Detection: {face_status}")

    def _on_progress(self, captured: int, target: int) -> None:
        self.sample_count_lbl.setText(f"Captured Samples: {captured} / {target}")
        self.progress_bar.setValue(captured)

    def _on_completed(self, count: int, samples_dir: str) -> None:
        self._completed = True
        self.captured_count = count
        self.samples_dir = samples_dir
        self.accept()

    def _on_error(self, message: str) -> None:
        show_error(self, "Camera / Capture Error", message)
        self.reject()

    def _cancel(self) -> None:
        self.worker.stop()
        self.worker.wait(3000)
        self.reject()

    def closeEvent(self, event) -> None:
        if self.worker.isRunning():
            self.worker.stop()
            self.worker.wait(3000)
        super().closeEvent(event)


class EditStudentDialog(QDialog):
    """Dialog to edit student details without altering attendance history."""

    def __init__(
        self,
        academic_service: AcademicService,
        student_service: StudentService,
        student: Dict[str, Any],
        current_user: Dict[str, Any],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.academic_service = academic_service
        self.student_service = student_service
        self.student = student
        self.current_user = current_user

        self.setWindowTitle(f"Edit Student — {student['full_name']}")
        self.setFixedWidth(460)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self.sid_lbl = QLabel(student["student_id"])
        self.sid_lbl.setStyleSheet("font-weight: 600; color: #1B365D; background: transparent;")
        self.name_input = QLineEdit(student["full_name"])
        self.roll_input = QLineEdit(student["roll_number"])
        self.email_input = QLineEdit(student["email"])
        self.phone_input = QLineEdit(student["phone"])

        self.dept_combo = QComboBox()
        for d in academic_service.list_departments():
            self.dept_combo.addItem(d["name"], d["id"])
        self.dept_combo.setCurrentIndex(max(0, self.dept_combo.findData(student["department_id"])))

        self.year_combo = QComboBox()
        for y in academic_service.list_academic_years():
            self.year_combo.addItem(y["name"], y["id"])
        self.year_combo.setCurrentIndex(max(0, self.year_combo.findData(student["academic_year_id"])))

        self.sem_combo = QComboBox()
        self._load_semesters()
        self.sem_combo.setCurrentIndex(max(0, self.sem_combo.findData(student["semester_id"])))
        self.year_combo.currentIndexChanged.connect(self._load_semesters)

        self.sec_combo = QComboBox()
        for s in academic_service.list_sections():
            self.sec_combo.addItem(s["name"], s["id"])
        self.sec_combo.setCurrentIndex(max(0, self.sec_combo.findData(student["section_id"])))

        form.addRow("Student ID:", self.sid_lbl)
        form.addRow("Full Name:", self.name_input)
        form.addRow("Roll Number:", self.roll_input)
        form.addRow("Department:", self.dept_combo)
        form.addRow("Academic Year:", self.year_combo)
        form.addRow("Semester:", self.sem_combo)
        form.addRow("Section:", self.sec_combo)
        form.addRow("Email:", self.email_input)
        form.addRow("Phone:", self.phone_input)
        layout.addLayout(form)

        btn_row = QHBoxLayout()
        save_btn = QPushButton("Save Changes")
        save_btn.setObjectName("SuccessBtn")
        save_btn.clicked.connect(self._save)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("SecondaryBtn")
        cancel_btn.clicked.connect(self.reject)
        btn_row.addStretch()
        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

    def _load_semesters(self) -> None:
        self.sem_combo.clear()
        for sem in self.academic_service.list_semesters(self.year_combo.currentData()):
            self.sem_combo.addItem(sem["name"], sem["id"])

    def _save(self) -> None:
        try:
            self.student_service.update_student(
                student_db_id=self.student["id"],
                roll_number=self.roll_input.text(),
                full_name=self.name_input.text(),
                department_id=self.dept_combo.currentData(),
                academic_year_id=self.year_combo.currentData(),
                semester_id=self.sem_combo.currentData(),
                section_id=self.sec_combo.currentData(),
                email=self.email_input.text(),
                phone=self.phone_input.text(),
                actor=self.current_user,
            )
            self.accept()
        except Exception as exc:
            show_error(self, "Validation Error", str(exc))


class StudentEnrollmentPage(QWidget):
    """Enroll Student page with New Enrollment (Form + Face Capture) and Enrolled Students tabs."""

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
                "Student Enrollment",
                "Register new students with live biometric face capture and train the LBPH recognition model.",
            )
        )

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_enroll_tab(), "Enroll New Student")
        self.tabs.addTab(self._build_enrolled_tab(), "Enrolled Students")
        layout.addWidget(self.tabs, 1)

        self.reload_dropdowns()
        self.refresh_enrolled_table()

    def _build_enroll_tab(self) -> QWidget:
        tab = QWidget()
        outer = QVBoxLayout(tab)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(12)

        card = QFrame()
        card.setObjectName("Card")
        form_layout = QFormLayout(card)
        form_layout.setContentsMargins(20, 18, 20, 18)
        form_layout.setSpacing(10)

        self.full_name_input = QLineEdit()
        self.full_name_input.setPlaceholderText("e.g. Rahul Sharma")
        self.roll_input = QLineEdit()
        self.roll_input.setPlaceholderText("e.g. 101")
        self.student_id_input = QLineEdit()
        self.student_id_input.setPlaceholderText("e.g. CS2026-101")

        self.dept_combo = QComboBox()
        self.year_combo = QComboBox()
        self.sem_combo = QComboBox()
        self.sec_combo = QComboBox()
        self.year_combo.currentIndexChanged.connect(self._on_year_changed)

        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("student@college.edu")
        self.phone_input = QLineEdit()
        self.phone_input.setPlaceholderText("e.g. 9876543210")

        form_layout.addRow("Full Name *:", self.full_name_input)
        form_layout.addRow("Roll Number *:", self.roll_input)
        form_layout.addRow("Student ID *:", self.student_id_input)
        form_layout.addRow("Department *:", self.dept_combo)
        form_layout.addRow("Academic Year *:", self.year_combo)
        form_layout.addRow("Semester *:", self.sem_combo)
        form_layout.addRow("Section *:", self.sec_combo)
        form_layout.addRow("Email Address *:", self.email_input)
        form_layout.addRow("Phone Number *:", self.phone_input)

        outer.addWidget(card)

        self.enroll_status_lbl = QLabel("")
        self.enroll_status_lbl.setStyleSheet("font-weight: 600; color: #1B365D; background: transparent;")
        outer.addWidget(self.enroll_status_lbl)

        btn_row = QHBoxLayout()
        clear_btn = QPushButton("Clear Form")
        clear_btn.setObjectName("SecondaryBtn")
        clear_btn.clicked.connect(self._clear_form)

        self.capture_enroll_btn = QPushButton("CAPTURE FACE && ENROLL")
        self.capture_enroll_btn.setObjectName("SuccessBtn")
        self.capture_enroll_btn.setMinimumHeight(40)
        self.capture_enroll_btn.clicked.connect(self._start_capture_and_enroll)

        btn_row.addWidget(clear_btn)
        btn_row.addStretch()
        btn_row.addWidget(self.capture_enroll_btn)
        outer.addLayout(btn_row)
        outer.addStretch()
        return tab

    def _build_enrolled_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(10)

        top = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search enrolled students by Name, Roll No, or ID...")
        self.search_input.textChanged.connect(lambda _: self.refresh_enrolled_table())
        top.addWidget(self.search_input, 1)

        for label, slot, obj in (
            ("View Profile / Attendance", self._view_profile, ""),
            ("Edit Details", self._edit_student, "SecondaryBtn"),
            ("Re-enroll Face", self._reenroll_face, "WarningBtn"),
            ("Deactivate", self._deactivate_student, "DangerBtn"),
        ):
            btn = QPushButton(label)
            if obj:
                btn.setObjectName(obj)
            btn.clicked.connect(slot)
            top.addWidget(btn)
        v.addLayout(top)

        self.enrolled_table = QTableWidget()
        configure_table(
            self.enrolled_table,
            [
                "Student ID",
                "Roll No.",
                "Full Name",
                "Department",
                "Year",
                "Semester",
                "Section",
                "Face Samples",
                "Model Trained",
            ],
        )
        v.addWidget(self.enrolled_table, 1)
        return tab

    def reload_dropdowns(self) -> None:
        self.dept_combo.clear()
        for d in self.academic_service.list_departments():
            self.dept_combo.addItem(d["name"], d["id"])

        self.year_combo.clear()
        for y in self.academic_service.list_academic_years():
            self.year_combo.addItem(y["name"], y["id"])

        self._on_year_changed()

        self.sec_combo.clear()
        for s in self.academic_service.list_sections():
            self.sec_combo.addItem(s["name"], s["id"])

    def _on_year_changed(self) -> None:
        self.sem_combo.clear()
        year_id = self.year_combo.currentData()
        for sem in self.academic_service.list_semesters(year_id):
            self.sem_combo.addItem(sem["name"], sem["id"])

    def set_academic_context(self, ctx: Dict[str, Any]) -> None:
        for combo, key in (
            (self.dept_combo, "department_id"),
            (self.year_combo, "academic_year_id"),
            (self.sec_combo, "section_id"),
        ):
            idx = combo.findData(ctx.get(key))
            if idx >= 0:
                combo.setCurrentIndex(idx)
        self._on_year_changed()
        sem_idx = self.sem_combo.findData(ctx.get("semester_id"))
        if sem_idx >= 0:
            self.sem_combo.setCurrentIndex(sem_idx)

    def _clear_form(self) -> None:
        self.full_name_input.clear()
        self.roll_input.clear()
        self.student_id_input.clear()
        self.email_input.clear()
        self.phone_input.clear()
        self.enroll_status_lbl.clear()

    def _start_capture_and_enroll(self) -> None:
        try:
            payload = self.student_service.validate_student_payload(
                student_id=self.student_id_input.text(),
                roll_number=self.roll_input.text(),
                full_name=self.full_name_input.text(),
                department_id=self.dept_combo.currentData(),
                academic_year_id=self.year_combo.currentData(),
                semester_id=self.sem_combo.currentData(),
                section_id=self.sec_combo.currentData(),
                email=self.email_input.text(),
                phone=self.phone_input.text(),
            )
            self.student_service.check_uniqueness(
                payload["student_id"],
                payload["roll_number"],
                payload["department_id"],
                payload["academic_year_id"],
                payload["semester_id"],
                payload["section_id"],
            )
        except Exception as exc:
            show_error(self, "Validation Error", str(exc))
            return

        lbph_label = self.student_service.get_next_lbph_label()
        cam_idx = int(self.settings_repo.get("camera_index", "0"))
        target_samples = int(self.settings_repo.get("samples_per_student", "25"))

        dlg = FaceCaptureDialog(
            student_name=payload["full_name"],
            lbph_label=lbph_label,
            camera_index=cam_idx,
            target_samples=target_samples,
            parent=self,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted or dlg.captured_count <= 0:
            self.enroll_status_lbl.setText("Enrollment cancelled — biometric capture was not completed.")
            return

        try:
            self.enroll_status_lbl.setText("Saving student record and training LBPH recognition model...")
            student_pk = self.student_service.enroll_student(
                payload=payload,
                lbph_label=lbph_label,
                sample_count=dlg.captured_count,
                samples_dir=dlg.samples_dir,
                is_trained=False,
                actor=self.current_user,
            )
            trained_students, total_samples = self.trainer.train()
            self.enroll_status_lbl.setText(
                f"Student Successfully Enrolled! (ID #{student_pk}, {dlg.captured_count} samples; "
                f"Model trained on {trained_students} student(s) / {total_samples} samples)"
            )
            show_info(
                self,
                "Enrollment Complete",
                "Student Successfully Enrolled!",
            )
            self._clear_form()
            self.refresh_enrolled_table()
        except Exception as exc:
            show_error(self, "Enrollment Failed", str(exc))
            self.enroll_status_lbl.setText(f"Error: {exc}")

    def refresh_enrolled_table(self) -> None:
        self._students = self.student_service.list_students(
            search=self.search_input.text(), active_only=True
        )
        self.enrolled_table.setRowCount(len(self._students))
        for r_idx, stu in enumerate(self._students):
            vals = [
                stu["student_id"],
                stu["roll_number"],
                stu["full_name"],
                stu["department_name"],
                stu["academic_year_name"],
                stu["semester_name"],
                stu["section_name"],
                str(stu["sample_count"]),
                "Yes" if stu["is_trained"] else "No",
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.enrolled_table.setItem(r_idx, c_idx, item)

    def _selected_student(self) -> Optional[Dict[str, Any]]:
        row = self.enrolled_table.currentRow()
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
            self.refresh_enrolled_table()
            show_info(self, "Updated", "Student details updated. Attendance history preserved.")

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
                self.refresh_enrolled_table()
                show_info(self, "Re-enrolled", "Face samples updated and LBPH model retrained.")
            except Exception as exc:
                show_error(self, "Re-enrollment Error", str(exc))

    def _deactivate_student(self) -> None:
        stu = self._selected_student()
        if not stu:
            return
        if not ask_confirm(
            self,
            "Deactivate Student",
            f"Deactivate {stu['full_name']} ({stu['roll_number']})?\n"
            "Historical attendance records will be preserved.",
        ):
            return
        self.student_service.set_student_active(stu["id"], False, self.current_user)
        self.refresh_enrolled_table()
        show_info(self, "Deactivated", "Student deactivated. Attendance history preserved.")
