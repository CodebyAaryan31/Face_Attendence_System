"""Take Attendance module: Setup screen, 2-column live LBPH scanner, and Manual Attendance."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QStackedWidget,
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
from app.recognition.face_recognizer import AttendanceScannerWorker
from app.ui.attendance_review import AttendanceReviewDialog
from app.ui.widgets import (
    AcademicFilterBar,
    PageHeader,
    configure_table,
    show_error,
    show_info,
)


class TakeAttendancePage(QWidget):
    """Attendance Session Setup and Live Two-Column Face Recognition Scanner."""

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
        self.current_user = current_user

        self.active_session: Optional[Dict[str, Any]] = None
        self.enrolled_students: List[Dict[str, Any]] = []
        self.roster_status: Dict[int, Dict[str, str]] = {}
        self.worker: Optional[AttendanceScannerWorker] = None
        self._paused = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        layout.addWidget(
            PageHeader(
                "Take Attendance",
                "Select class & subject, start a live camera recognition session, or record manual attendance.",
            )
        )

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_setup_page())
        self.stack.addWidget(self._build_scanner_page())
        layout.addWidget(self.stack, 1)

        self._load_assigned_subjects()

    def _build_setup_page(self) -> QWidget:
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(14)

        self.setup_filter = AcademicFilterBar(self.academic_service, include_all_option=False)
        self.setup_filter.selection_changed.connect(lambda _: self._load_assigned_subjects())
        v.addWidget(self.setup_filter)

        card = QFrame()
        card.setObjectName("Card")
        form = QFormLayout(card)
        form.setContentsMargins(20, 18, 20, 18)
        form.setSpacing(12)

        self.subject_combo = QComboBox()
        self.session_label_combo = QComboBox()
        self.session_label_combo.addItems(["Morning", "Afternoon", "Evening", "Extra Class"])

        self.eligible_count_lbl = QLabel("0 active students enrolled in selected class")
        self.eligible_count_lbl.setStyleSheet("color: #475569; font-weight: 600; background: transparent;")

        form.addRow("Subject (Assigned to Class) *:", self.subject_combo)
        form.addRow("Session Slot:", self.session_label_combo)
        form.addRow("Class Strength:", self.eligible_count_lbl)
        v.addWidget(card)

        btn_row = QHBoxLayout()
        self.manual_btn = QPushButton("Manual Attendance (Camera Fallback)")
        self.manual_btn.setObjectName("WarningBtn")
        self.manual_btn.setMinimumHeight(40)
        self.manual_btn.clicked.connect(self._start_manual_attendance)

        self.start_btn = QPushButton("START ATTENDANCE SESSION")
        self.start_btn.setObjectName("SuccessBtn")
        self.start_btn.setMinimumHeight(42)
        self.start_btn.clicked.connect(self._start_live_session)

        btn_row.addWidget(self.manual_btn)
        btn_row.addStretch()
        btn_row.addWidget(self.start_btn)
        v.addLayout(btn_row)
        v.addStretch()
        return page

    def _build_scanner_page(self) -> QWidget:
        page = QWidget()
        main_h = QHBoxLayout(page)
        main_h.setContentsMargins(0, 0, 0, 0)
        main_h.setSpacing(14)

        # LEFT PANEL: Live Camera & Controls
        left_card = QFrame()
        left_card.setObjectName("Card")
        left_v = QVBoxLayout(left_card)
        left_v.setContentsMargins(14, 14, 14, 14)
        left_v.setSpacing(10)

        self.recognition_banner = QLabel("Waiting for face recognition...")
        self.recognition_banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.recognition_banner.setMinimumHeight(34)
        self.recognition_banner.setStyleSheet(
            "background-color: #EFF6FF; color: #1B365D; border: 1px solid #BFDBFE; "
            "border-radius: 6px; font-weight: 600; padding: 6px;"
        )
        left_v.addWidget(self.recognition_banner)

        self.camera_preview = QLabel("Starting Camera...")
        self.camera_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.camera_preview.setMinimumSize(480, 380)
        self.camera_preview.setStyleSheet(
            "background-color: #0F172A; color: #E2E8F0; border-radius: 8px; font-size: 14px;"
        )
        left_v.addWidget(self.camera_preview, 1)

        self.scanner_status_lbl = QLabel("Status: Initializing...")
        self.scanner_status_lbl.setStyleSheet("color: #475569; font-weight: 600; background: transparent;")
        left_v.addWidget(self.scanner_status_lbl)

        ctrl_row = QHBoxLayout()
        self.pause_btn = QPushButton("Pause Camera")
        self.pause_btn.setObjectName("SecondaryBtn")
        self.pause_btn.clicked.connect(self._toggle_pause)

        self.end_btn = QPushButton("END ATTENDANCE SESSION")
        self.end_btn.setObjectName("DangerBtn")
        self.end_btn.setMinimumHeight(38)
        self.end_btn.clicked.connect(self._end_session_clicked)

        ctrl_row.addWidget(self.pause_btn)
        ctrl_row.addStretch()
        ctrl_row.addWidget(self.end_btn)
        left_v.addLayout(ctrl_row)

        # RIGHT PANEL: Session Info & Live Roster
        right_card = QFrame()
        right_card.setObjectName("Card")
        right_v = QVBoxLayout(right_card)
        right_v.setContentsMargins(14, 14, 14, 14)
        right_v.setSpacing(10)

        self.session_meta_lbl = QLabel("")
        self.session_meta_lbl.setWordWrap(True)
        self.session_meta_lbl.setStyleSheet(
            "background-color: #F8FAFC; border: 1px solid #DCE2EA; border-radius: 6px; "
            "padding: 10px; color: #1E293B; font-weight: 600;"
        )
        right_v.addWidget(self.session_meta_lbl)

        self.counts_lbl = QLabel("Total: 0  |  Present: 0  |  Remaining: 0")
        self.counts_lbl.setStyleSheet("font-size: 13px; font-weight: 700; color: #1B365D; background: transparent;")
        right_v.addWidget(self.counts_lbl)

        self.roster_table = QTableWidget()
        configure_table(self.roster_table, ["Roll No.", "Student Name", "Status", "Time"])
        right_v.addWidget(self.roster_table, 1)

        main_h.addWidget(left_card, 5)
        main_h.addWidget(right_card, 4)
        return page

    def set_academic_context(self, ctx: Dict[str, Any]) -> None:
        if self.active_session is not None:
            return
        self.setup_filter.set_selection(
            ctx.get("department_id"),
            ctx.get("academic_year_id"),
            ctx.get("semester_id"),
            ctx.get("section_id"),
            emit=False,
        )
        self._load_assigned_subjects()

    def reload_options(self) -> None:
        if self.active_session is None:
            self.setup_filter.reload_options()
            self._load_assigned_subjects()

    def _load_assigned_subjects(self) -> None:
        ctx = self.setup_filter.get_selection()
        self.subject_combo.clear()
        if None in (
            ctx.get("department_id"),
            ctx.get("academic_year_id"),
            ctx.get("semester_id"),
            ctx.get("section_id"),
        ):
            return

        assignments = self.academic_service.list_subject_assignments(
            department_id=ctx["department_id"],
            academic_year_id=ctx["academic_year_id"],
            semester_id=ctx["semester_id"],
            active_only=True,
        )
        for a in assignments:
            self.subject_combo.addItem(
                f"{a['subject_code']} - {a['subject_name']}", a["subject_id"]
            )

        students = self.student_service.list_students(
            department_id=ctx["department_id"],
            academic_year_id=ctx["academic_year_id"],
            semester_id=ctx["semester_id"],
            section_id=ctx["section_id"],
            active_only=True,
        )
        self.eligible_count_lbl.setText(
            f"{len(students)} active student(s) enrolled in selected class"
        )

    def _start_live_session(self) -> None:
        subject_id = self.subject_combo.currentData()
        if not subject_id:
            show_error(
                self,
                "No Subject Selected",
                "No subject is assigned to this Department/Year/Semester. Assign a subject in Subject Management first.",
            )
            return

        ctx = self.setup_filter.get_selection()
        try:
            session = self.attendance_service.start_session(
                department_id=ctx["department_id"],
                academic_year_id=ctx["academic_year_id"],
                semester_id=ctx["semester_id"],
                section_id=ctx["section_id"],
                subject_id=subject_id,
                teacher=self.current_user,
                session_label=self.session_label_combo.currentText(),
                is_manual=False,
            )
        except Exception as exc:
            show_error(self, "Cannot Start Session", str(exc))
            return

        self._prepare_scanner_ui(session)
        self._start_camera_worker()

    def _start_manual_attendance(self) -> None:
        subject_id = self.subject_combo.currentData()
        if not subject_id:
            show_error(self, "No Subject Selected", "Please select an assigned subject first.")
            return

        reason, ok = QInputDialog.getText(
            self,
            "Manual Attendance Session",
            "Enter reason for manual attendance (e.g., Camera unavailable):",
        )
        if not ok:
            return

        ctx = self.setup_filter.get_selection()
        try:
            session = self.attendance_service.start_session(
                department_id=ctx["department_id"],
                academic_year_id=ctx["academic_year_id"],
                semester_id=ctx["semester_id"],
                section_id=ctx["section_id"],
                subject_id=subject_id,
                teacher=self.current_user,
                session_label=self.session_label_combo.currentText(),
                is_manual=True,
                manual_reason=reason,
            )
        except Exception as exc:
            show_error(self, "Manual Session Error", str(exc))
            return

        review_rows = self.attendance_service.build_review_sheet(session["id"])
        dlg = AttendanceReviewDialog(session, review_rows, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            summary = self.attendance_service.finalize_session(
                session["id"], dlg.get_final_rows(), self.current_user
            )
            show_info(
                self,
                "Manual Attendance Saved",
                f"Session finalized!\nTotal: {summary['total']} | Present: {summary['present']} | Absent: {summary['absent']}",
            )
        else:
            self.attendance_service.cancel_session(session["id"], self.current_user)

    def _prepare_scanner_ui(self, session: Dict[str, Any]) -> None:
        self.active_session = session
        self._paused = False
        self.pause_btn.setText("Pause Camera")
        self.recognition_banner.setText("Scanner Active — Stand in front of the camera")
        self.recognition_banner.setStyleSheet(
            "background-color: #EFF6FF; color: #1B365D; border: 1px solid #BFDBFE; "
            "border-radius: 6px; font-weight: 600; padding: 6px;"
        )

        self.enrolled_students = self.student_service.list_students(
            department_id=session["department_id"],
            academic_year_id=session["academic_year_id"],
            semester_id=session["semester_id"],
            section_id=session["section_id"],
            active_only=True,
        )
        self.roster_status = {
            stu["id"]: {"status": "Pending", "time": "--"}
            for stu in self.enrolled_students
        }

        self.session_meta_lbl.setText(
            f"Department: {session['department_name']}\n"
            f"Class: {session['academic_year_name']} | {session['semester_name']} | Section {session['section_name']}\n"
            f"Subject: {session['subject_code']} - {session['subject_name']}\n"
            f"Session Start: {session['session_date']} {session['start_time']}"
        )
        self._refresh_roster_table()
        self.stack.setCurrentIndex(1)

    def _start_camera_worker(self) -> None:
        cam_idx = int(self.settings_repo.get("camera_index", "0"))
        dist_thresh = float(self.settings_repo.get("lbph_threshold", "65.0"))
        consec_frames = int(self.settings_repo.get("consecutive_frames", "4"))

        self.worker = AttendanceScannerWorker(
            camera_index=cam_idx,
            distance_threshold=dist_thresh,
            consecutive_frames=consec_frames,
            parent=self,
        )
        label_map = {
            stu["lbph_label"]: f"{stu['full_name']} ({stu['roll_number']})"
            for stu in self.enrolled_students
            if stu.get("lbph_label") is not None
        }
        self.worker.set_known_labels(label_map)
        self.worker.frame_ready.connect(self._on_frame)
        self.worker.status_changed.connect(
            lambda msg: self.scanner_status_lbl.setText(f"Status: {msg}")
        )
        self.worker.student_recognized.connect(self._on_student_recognized)
        self.worker.error_occurred.connect(self._on_camera_error)
        self.worker.start()

    def _on_frame(self, img: QImage) -> None:
        pix = QPixmap.fromImage(img).scaled(
            self.camera_preview.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.camera_preview.setPixmap(pix)

    def _on_student_recognized(self, lbph_label: int, distance: float) -> None:
        if not self.active_session:
            return
        res = self.attendance_service.mark_student_by_recognition(
            self.active_session["id"], lbph_label, distance
        )
        if res.get("marked"):
            stu = res["student"]
            self.roster_status[stu["id"]] = {
                "status": "Present",
                "time": res["marked_at"],
            }
            self._refresh_roster_table()
            self.recognition_banner.setText(
                f"Attendance Marked Successfully — {stu['full_name']} (Roll No. {stu['roll_number']})"
            )
            self.recognition_banner.setStyleSheet(
                "background-color: #DCFCE7; color: #166534; border: 1px solid #86EFAC; "
                "border-radius: 6px; font-weight: 700; padding: 6px;"
            )
        elif res.get("wrong_class"):
            self.recognition_banner.setText(res["reason"])
            self.recognition_banner.setStyleSheet(
                "background-color: #FEF3C7; color: #92400E; border: 1px solid #FDE68A; "
                "border-radius: 6px; font-weight: 600; padding: 6px;"
            )

    def _on_camera_error(self, message: str) -> None:
        self.scanner_status_lbl.setText(f"Camera Error: {message}")
        show_error(
            self,
            "Camera Error",
            f"{message}\n\nYou can still end this session and review/mark attendance manually.",
        )

    def _toggle_pause(self) -> None:
        if self.worker:
            self._paused = not self._paused
            self.worker.set_paused(self._paused)
            self.pause_btn.setText("Resume Camera" if self._paused else "Pause Camera")

    def _refresh_roster_table(self) -> None:
        total = len(self.enrolled_students)
        present = sum(
            1 for v in self.roster_status.values() if v["status"] == "Present"
        )
        remaining = total - present
        self.counts_lbl.setText(
            f"Total Enrolled: {total}   |   Present: {present}   |   Remaining: {remaining}"
        )

        self.roster_table.setRowCount(total)
        for r_idx, stu in enumerate(self.enrolled_students):
            st = self.roster_status.get(stu["id"], {"status": "Pending", "time": "--"})
            vals = [stu["roll_number"], stu["full_name"], st["status"], st["time"]]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if c_idx == 2:
                    item.setForeground(
                        QColor("#16A34A") if val == "Present" else QColor("#D97706")
                    )
                self.roster_table.setItem(r_idx, c_idx, item)

    def _stop_worker(self) -> None:
        if self.worker is not None:
            if self.worker.isRunning():
                self.worker.stop()
                self.worker.wait(3000)
            self.worker = None

    def _end_session_clicked(self) -> None:
        if not self.active_session:
            return
        self._stop_worker()

        msg = QMessageBox(self)
        msg.setWindowTitle("End Attendance Session")
        msg.setText("Do you want to manually review attendance before finalizing?")
        msg.setInformativeText(
            "Select 'Yes, Review Attendance' to verify or adjust Present/Absent statuses, "
            "or 'No, Finalize Attendance' to save now and mark remaining students absent."
        )
        yes_btn = msg.addButton("Yes, Review Attendance", QMessageBox.ButtonRole.AcceptRole)
        no_btn = msg.addButton("No, Finalize Attendance", QMessageBox.ButtonRole.DestructiveRole)
        cancel_btn = msg.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        msg.exec()

        clicked = msg.clickedButton()
        if clicked == cancel_btn:
            self._start_camera_worker()
            return

        review_rows = self.attendance_service.build_review_sheet(self.active_session["id"])
        if clicked == yes_btn:
            dlg = AttendanceReviewDialog(self.active_session, review_rows, self)
            if dlg.exec() != QDialog.DialogCode.Accepted:
                self._start_camera_worker()
                return
            review_rows = dlg.get_final_rows()

        try:
            summary = self.attendance_service.finalize_session(
                self.active_session["id"], review_rows, self.current_user
            )
            self.active_session = None
            self.stack.setCurrentIndex(0)
            show_info(
                self,
                "Session Finalized",
                f"Attendance session completed and saved!\n\n"
                f"Total Students: {summary['total']}\n"
                f"Present: {summary['present']}\n"
                f"Absent: {summary['absent']}",
            )
        except Exception as exc:
            show_error(self, "Finalization Error", str(exc))

    def shutdown_camera(self) -> None:
        """Ensure camera worker is stopped on window close or logout."""
        self._stop_worker()
