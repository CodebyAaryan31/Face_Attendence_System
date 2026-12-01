"""Manual attendance review sheet dialog before finalizing an attendance session."""

from typing import Any, Dict, List

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from app.ui.widgets import configure_table


class AttendanceReviewDialog(QDialog):
    """Full attendance review sheet allowing Present/Absent toggles and correction reasons."""

    def __init__(
        self,
        session_info: Dict[str, Any],
        review_rows: List[Dict[str, Any]],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.session_info = session_info
        self.review_rows = [dict(r) for r in review_rows]
        self._status_combos: List[QComboBox] = []
        self._reason_inputs: List[QLineEdit] = []

        self.setWindowTitle("Review & Finalize Attendance")
        self.resize(880, 580)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)

        header = QLabel(
            f"Session Review: {session_info['subject_code']} - {session_info['subject_name']}  |  "
            f"{session_info['department_name']} {session_info['academic_year_name']} "
            f"({session_info['semester_name']}, Sec {session_info['section_name']})"
        )
        header.setStyleSheet("font-size: 14px; font-weight: 700; color: #1B365D; background: transparent;")
        layout.addWidget(header)

        self.summary_lbl = QLabel("")
        self.summary_lbl.setStyleSheet("color: #475569; font-weight: 600; background: transparent;")
        layout.addWidget(self.summary_lbl)

        self.table = QTableWidget()
        configure_table(
            self.table,
            ["Roll No.", "Student Name", "Automatic Status", "Final Status", "Correction Reason (Optional)"],
        )
        self.table.setRowCount(len(self.review_rows))

        for r_idx, row in enumerate(self.review_rows):
            roll_item = QTableWidgetItem(row["roll_number"])
            roll_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            name_item = QTableWidgetItem(row["full_name"])
            auto_item = QTableWidgetItem(row["automatic_status"])
            auto_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            auto_item.setForeground(
                QColor("#16A34A") if row["automatic_status"] == "Present" else QColor("#DC2626")
            )

            self.table.setItem(r_idx, 0, roll_item)
            self.table.setItem(r_idx, 1, name_item)
            self.table.setItem(r_idx, 2, auto_item)

            combo = QComboBox()
            combo.addItems(["Present", "Absent"])
            combo.setCurrentText(row["final_status"])
            combo.currentTextChanged.connect(self._update_summary)
            self._status_combos.append(combo)
            self.table.setCellWidget(r_idx, 3, combo)

            reason_edit = QLineEdit(row.get("override_reason", ""))
            reason_edit.setPlaceholderText("Reason if manually changed...")
            self._reason_inputs.append(reason_edit)
            self.table.setCellWidget(r_idx, 4, reason_edit)
            self.table.setRowHeight(r_idx, 36)

        layout.addWidget(self.table, 1)

        btn_row = QHBoxLayout()
        cancel_btn = QPushButton("Back to Scanner")
        cancel_btn.setObjectName("SecondaryBtn")
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("Save && Finalize Attendance")
        save_btn.setObjectName("SuccessBtn")
        save_btn.setMinimumHeight(38)
        save_btn.clicked.connect(self._save_and_accept)

        btn_row.addWidget(cancel_btn)
        btn_row.addStretch()
        btn_row.addWidget(save_btn)
        layout.addLayout(btn_row)

        self._update_summary()

    def _update_summary(self) -> None:
        present = sum(1 for c in self._status_combos if c.currentText() == "Present")
        total = len(self._status_combos)
        self.summary_lbl.setText(
            f"Total Students: {total}   |   Present: {present}   |   Absent: {total - present}"
        )

    def _save_and_accept(self) -> None:
        for idx, row in enumerate(self.review_rows):
            new_status = self._status_combos[idx].currentText()
            reason = self._reason_inputs[idx].text().strip()
            row["final_status"] = new_status
            row["override_reason"] = reason
            row["is_manual_override"] = new_status != row["automatic_status"]
        self.accept()

    def get_final_rows(self) -> List[Dict[str, Any]]:
        return self.review_rows
