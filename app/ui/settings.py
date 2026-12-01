"""Settings, Backup & Restore, User Management, and Audit Logs module."""

from pathlib import Path
from typing import Any, Dict

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.config import APP_NAME, APP_VERSION, BACKUPS_DIR, DATA_DIR
from app.core.authentication import AuthenticationService
from app.database.db_manager import DatabaseManager
from app.database.repositories import SettingsRepository, UserRepository
from app.recognition.camera import probe_available_cameras
from app.recognition.model_trainer import LBPHModelTrainer
from app.ui.widgets import (
    PageHeader,
    ask_confirm,
    configure_table,
    show_error,
    show_info,
)
from app.utils.backup import create_backup, restore_backup


class SettingsPage(QWidget):
    """Application settings, backup/restore, user management, and audit logs."""

    settings_saved = Signal()

    def __init__(
        self,
        db: DatabaseManager,
        auth_service: AuthenticationService,
        current_user: Dict[str, Any],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.auth_service = auth_service
        self.settings_repo = SettingsRepository(db)
        self.user_repo = UserRepository(db)
        self.current_user = current_user

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        layout.addWidget(
            PageHeader(
                "System Settings & Administration",
                "Configure recognition parameters, backup/restore data, manage users, and inspect audit logs.",
            )
        )

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_general_tab(), "General & Recognition")
        self.tabs.addTab(self._build_backup_tab(), "Backup & Restore")
        if current_user.get("role") == "Admin":
            self.tabs.addTab(self._build_users_tab(), "User Management")
        self.tabs.addTab(self._build_audit_tab(), "Audit Logs")
        layout.addWidget(self.tabs, 1)

        self.load_settings()
        self.refresh_audit_logs()
        if current_user.get("role") == "Admin":
            self.refresh_users()

    def _build_general_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(12)

        card = QFrame()
        card.setObjectName("Card")
        form = QFormLayout(card)
        form.setContentsMargins(18, 16, 18, 16)
        form.setSpacing(10)

        self.college_input = QLineEdit()
        self.threshold_spin = QDoubleSpinBox()
        self.threshold_spin.setRange(10.0, 100.0)
        self.threshold_spin.setDecimals(1)
        self.threshold_spin.setSuffix(" %")

        cam_row = QHBoxLayout()
        self.camera_spin = QSpinBox()
        self.camera_spin.setRange(0, 10)
        probe_btn = QPushButton("Detect Cameras")
        probe_btn.setObjectName("SecondaryBtn")
        probe_btn.clicked.connect(self._probe_cameras)
        cam_row.addWidget(self.camera_spin)
        cam_row.addWidget(probe_btn)
        cam_row.addStretch()

        self.lbph_spin = QDoubleSpinBox()
        self.lbph_spin.setRange(20.0, 150.0)
        self.lbph_spin.setDecimals(1)

        self.frames_spin = QSpinBox()
        self.frames_spin.setRange(2, 15)

        self.samples_spin = QSpinBox()
        self.samples_spin.setRange(20, 30)

        form.addRow("College / Institution Name:", self.college_input)
        form.addRow("Default Attendance Threshold:", self.threshold_spin)
        form.addRow("Camera Device Index:", cam_row)
        form.addRow("LBPH Distance Threshold (lower = stricter):", self.lbph_spin)
        form.addRow("Stabilization Consecutive Frames:", self.frames_spin)
        form.addRow("Face Samples Per Student (20-30):", self.samples_spin)
        v.addWidget(card)

        btn_row = QHBoxLayout()
        retrain_btn = QPushButton("Retrain LBPH Model Now")
        retrain_btn.setObjectName("SecondaryBtn")
        retrain_btn.clicked.connect(self._retrain_model)

        save_btn = QPushButton("Save Settings")
        save_btn.setObjectName("SuccessBtn")
        save_btn.clicked.connect(self._save_settings)
        btn_row.addWidget(retrain_btn)
        btn_row.addStretch()
        btn_row.addWidget(save_btn)
        v.addLayout(btn_row)

        info_lbl = QLabel(
            f"{APP_NAME} v{APP_VERSION}  |  Local Data Directory: {DATA_DIR}"
        )
        info_lbl.setStyleSheet("color: #64748B; font-size: 12px; background: transparent;")
        v.addWidget(info_lbl)
        v.addStretch()
        return tab

    def _build_backup_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(14)

        card = QFrame()
        card.setObjectName("Card")
        cv = QVBoxLayout(card)
        cv.setContentsMargins(18, 16, 18, 16)
        cv.setSpacing(10)

        desc = QLabel(
            "Create a full local backup (.zip) containing the SQLite database (attendance.db), "
            "enrolled face sample images (face_data/), and trained LBPH recognition model (trained_models/)."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #334155; background: transparent;")
        cv.addWidget(desc)

        row = QHBoxLayout()
        backup_btn = QPushButton("Create Full Backup (.zip)")
        backup_btn.setObjectName("SuccessBtn")
        backup_btn.clicked.connect(self._create_backup)

        restore_btn = QPushButton("Restore from Backup (.zip)")
        restore_btn.setObjectName("WarningBtn")
        restore_btn.clicked.connect(self._restore_backup)

        row.addWidget(backup_btn)
        row.addWidget(restore_btn)
        row.addStretch()
        cv.addLayout(row)

        v.addWidget(card)
        v.addStretch()
        return tab

    def _build_users_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(10)

        add_card = QFrame()
        add_card.setObjectName("Card")
        row = QHBoxLayout(add_card)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(8)

        self.u_name = QLineEdit()
        self.u_name.setPlaceholderText("Username")
        self.u_full = QLineEdit()
        self.u_full.setPlaceholderText("Full Name")
        self.u_pass = QLineEdit()
        self.u_pass.setPlaceholderText("Password (min 6 chars)")
        self.u_pass.setEchoMode(QLineEdit.EchoMode.Password)
        self.u_role = QComboBox()
        self.u_role.addItems(["Teacher", "Admin"])
        add_btn = QPushButton("Create User")
        add_btn.setObjectName("SuccessBtn")
        add_btn.clicked.connect(self._create_user)

        row.addWidget(self.u_name)
        row.addWidget(self.u_full)
        row.addWidget(self.u_pass)
        row.addWidget(self.u_role)
        row.addWidget(add_btn)
        v.addWidget(add_card)

        self.users_table = QTableWidget()
        configure_table(self.users_table, ["ID", "Username", "Full Name", "Role", "Status", "Created At"])
        v.addWidget(self.users_table, 1)
        return tab

    def _build_audit_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(10)

        top = QHBoxLayout()
        ref_btn = QPushButton("Refresh Audit Logs")
        ref_btn.setObjectName("SecondaryBtn")
        ref_btn.clicked.connect(self.refresh_audit_logs)
        top.addStretch()
        top.addWidget(ref_btn)
        v.addLayout(top)

        self.audit_table = QTableWidget()
        configure_table(
            self.audit_table,
            ["Timestamp", "User", "Action", "Entity", "Entity ID", "Details"],
        )
        v.addWidget(self.audit_table, 1)
        return tab

    def load_settings(self) -> None:
        s = self.settings_repo.get_all()
        self.college_input.setText(s.get("college_name", "Institute of Engineering & Technology"))
        self.threshold_spin.setValue(float(s.get("attendance_threshold", "75.0")))
        self.camera_spin.setValue(int(s.get("camera_index", "0")))
        self.lbph_spin.setValue(float(s.get("lbph_threshold", "65.0")))
        self.frames_spin.setValue(int(s.get("consecutive_frames", "4")))
        self.samples_spin.setValue(int(s.get("samples_per_student", "25")))

    def _save_settings(self) -> None:
        self.settings_repo.set_many(
            {
                "college_name": self.college_input.text().strip() or "Smart Attendance System",
                "attendance_threshold": str(self.threshold_spin.value()),
                "camera_index": str(self.camera_spin.value()),
                "lbph_threshold": str(self.lbph_spin.value()),
                "consecutive_frames": str(self.frames_spin.value()),
                "samples_per_student": str(self.samples_spin.value()),
            }
        )
        self.user_repo.log_audit(
            self.current_user["id"],
            self.current_user["username"],
            "UPDATE_SETTINGS",
            "application_settings",
            None,
            "Updated application and recognition settings.",
        )
        self.refresh_audit_logs()
        self.settings_saved.emit()
        show_info(self, "Settings Saved", "Application settings saved successfully.")

    def _probe_cameras(self) -> None:
        cams = probe_available_cameras(3)
        if cams:
            show_info(self, "Cameras Detected", f"Available camera indices: {', '.join(map(str, cams))}")
        else:
            show_error(self, "No Camera Found", "No accessible webcam was detected on indices 0-3.")

    def _retrain_model(self) -> None:
        try:
            students, samples = LBPHModelTrainer(self.db).train()
            show_info(
                self,
                "Training Complete",
                f"LBPH model retrained on {students} student(s) using {samples} samples.",
            )
        except Exception as exc:
            show_error(self, "Training Error", str(exc))

    def _create_backup(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Select Backup Folder", str(BACKUPS_DIR)
        )
        if not folder:
            return
        try:
            archive = create_backup(destination_dir=Path(folder))
            self.user_repo.log_audit(
                self.current_user["id"],
                self.current_user["username"],
                "CREATE_BACKUP",
                "backup",
                None,
                f"Created backup archive {archive.name}",
            )
            self.refresh_audit_logs()
            show_info(self, "Backup Created", f"Backup saved successfully:\n{archive}")
        except Exception as exc:
            show_error(self, "Backup Failed", str(exc))

    def _restore_backup(self) -> None:
        if self.current_user.get("role") != "Admin":
            show_error(self, "Permission Denied", "Only Administrators can restore backups.")
            return
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select Backup Archive", str(BACKUPS_DIR), "Zip Archives (*.zip)"
        )
        if not file_path:
            return
        if not ask_confirm(
            self,
            "Confirm Restore",
            "Restoring a backup will replace the current database and biometric files.\n"
            "Do you want to continue?",
        ):
            return
        try:
            restore_backup(Path(file_path))
            show_info(
                self,
                "Restore Complete",
                "Backup restored successfully. Please restart the application to reload all data.",
            )
        except Exception as exc:
            show_error(self, "Restore Failed", str(exc))

    def refresh_users(self) -> None:
        users = self.auth_service.list_users(include_inactive=True)
        self.users_table.setRowCount(len(users))
        for r_idx, u in enumerate(users):
            vals = [
                str(u["id"]),
                u["username"],
                u["full_name"],
                u["role"],
                "Active" if u["is_active"] else "Inactive",
                u["created_at"],
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.users_table.setItem(r_idx, c_idx, item)

    def _create_user(self) -> None:
        try:
            self.auth_service.create_user(
                self.u_name.text(),
                self.u_pass.text(),
                self.u_full.text(),
                self.u_role.currentText(),
                self.current_user,
            )
            self.u_name.clear()
            self.u_full.clear()
            self.u_pass.clear()
            self.refresh_users()
            self.refresh_audit_logs()
            show_info(self, "User Created", "New user account created successfully.")
        except Exception as exc:
            show_error(self, "Error", str(exc))

    def refresh_audit_logs(self) -> None:
        logs = self.user_repo.list_audit_logs(200)
        self.audit_table.setRowCount(len(logs))
        for r_idx, log in enumerate(logs):
            vals = [
                log["created_at"],
                log["username"],
                log["action_type"],
                log["entity_type"],
                str(log["entity_id"] or "--"),
                log["details"],
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                if c_idx < 5:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.audit_table.setItem(r_idx, c_idx, item)
