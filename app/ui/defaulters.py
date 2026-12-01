"""Defaulters module calculating subject-wise 75% eligibility and Excel export."""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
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
from app.core.attendance_service import AttendanceService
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


class DefaultersPage(QWidget):
    """Subject-wise attendance defaulter calculator and Excel exporter."""

    def __init__(
        self,
        db: DatabaseManager,
        academic_service: AcademicService,
        attendance_service: AttendanceService,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.db = db
        self.academic_service = academic_service
        self.attendance_service = attendance_service
        self.settings_repo = SettingsRepository(db)
        self._rows: List[Dict[str, Any]] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        layout.addWidget(
            PageHeader(
                "Defaulters List",
                "Subject-wise attendance calculation against the configurable threshold (default 75%).",
            )
        )

        self.filter_bar = AcademicFilterBar(academic_service, include_all_option=True)
        self.filter_bar.selection_changed.connect(lambda _: self._reload_subjects_and_table())
        layout.addWidget(self.filter_bar)

        ctrl_card = QFrame()
        ctrl_card.setObjectName("Card")
        ctrl_row = QHBoxLayout(ctrl_card)
        ctrl_row.setContentsMargins(14, 10, 14, 10)
        ctrl_row.setSpacing(12)

        ctrl_row.addWidget(QLabel("Subject:"))
        self.subject_combo = QComboBox()
        self.subject_combo.setMinimumWidth(220)
        self.subject_combo.currentIndexChanged.connect(lambda _: self.refresh_data())
        ctrl_row.addWidget(self.subject_combo)

        self.only_defaulters_cb = QCheckBox("Show Defaulters Only (< Threshold)")
        self.only_defaulters_cb.setChecked(True)
        self.only_defaulters_cb.stateChanged.connect(lambda _: self.refresh_data())
        ctrl_row.addWidget(self.only_defaulters_cb)

        ctrl_row.addStretch()

        refresh_btn = QPushButton("Refresh")
        refresh_btn.setObjectName("SecondaryBtn")
        refresh_btn.clicked.connect(self.refresh_data)
        ctrl_row.addWidget(refresh_btn)

        export_btn = QPushButton("EXPORT DEFAULTERS TO EXCEL")
        export_btn.setObjectName("SuccessBtn")
        export_btn.clicked.connect(self._export_excel)
        ctrl_row.addWidget(export_btn)

        layout.addWidget(ctrl_card)

        self.table = QTableWidget()
        configure_table(
            self.table,
            [
                "Roll No.",
                "Student Name",
                "Department",
                "Section",
                "Subject",
                "Present",
                "Total Classes",
                "Attendance %",
                "Status",
            ],
        )
        layout.addWidget(self.table, 1)

        self._reload_subjects_and_table()

    def _reload_subjects_and_table(self) -> None:
        ctx = self.filter_bar.get_selection()
        prev_sub = self.subject_combo.currentData()
        self.subject_combo.blockSignals(True)
        self.subject_combo.clear()
        self.subject_combo.addItem("All Subjects", None)
        seen = set()
        for a in self.academic_service.list_subject_assignments(
            department_id=ctx.get("department_id"),
            academic_year_id=ctx.get("academic_year_id"),
            semester_id=ctx.get("semester_id"),
            active_only=True,
        ):
            if a["subject_id"] not in seen:
                seen.add(a["subject_id"])
                self.subject_combo.addItem(
                    f"{a['subject_code']} - {a['subject_name']}", a["subject_id"]
                )
        idx = self.subject_combo.findData(prev_sub)
        if idx >= 0:
            self.subject_combo.setCurrentIndex(idx)
        self.subject_combo.blockSignals(False)
        self.refresh_data()

    def refresh_data(self) -> None:
        ctx = self.filter_bar.get_selection()
        self._rows = self.attendance_service.get_defaulters(
            department_id=ctx.get("department_id"),
            academic_year_id=ctx.get("academic_year_id"),
            semester_id=ctx.get("semester_id"),
            section_id=ctx.get("section_id"),
            subject_id=self.subject_combo.currentData(),
            only_defaulters=self.only_defaulters_cb.isChecked(),
        )
        self.table.setRowCount(len(self._rows))
        for r_idx, row in enumerate(self._rows):
            pct = (
                f"{row['attendance_percentage']:.2f}%"
                if row["attendance_percentage"] is not None
                else "N/A"
            )
            vals = [
                row["roll_number"],
                row["full_name"],
                row["department_name"],
                row["section_name"],
                f"{row['subject_code']} - {row['subject_name']}",
                str(row["present_count"]),
                str(row["total_classes"]),
                pct,
                row["status"],
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if c_idx == 8:
                    if val == "Defaulter":
                        item.setForeground(QColor("#DC2626"))
                    elif val == "Eligible":
                        item.setForeground(QColor("#16A34A"))
                    else:
                        item.setForeground(QColor("#64748B"))
                self.table.setItem(r_idx, c_idx, item)

    def _export_excel(self) -> None:
        if not self._rows:
            show_error(self, "No Data", "There are no rows to export for the current filter.")
            return

        folder = QFileDialog.getExistingDirectory(
            self, "Select Destination Folder", str(EXPORTS_DIR)
        )
        if not folder:
            return

        ctx = self.filter_bar.get_selection()
        college_name = self.settings_repo.get("college_name", "Smart Attendance System")
        threshold = self.attendance_service.get_attendance_threshold()
        filename = f"defaulters_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        out_path = Path(folder) / filename

        headers = [
            "Roll No.",
            "Student ID",
            "Student Name",
            "Department",
            "Year",
            "Semester",
            "Section",
            "Subject",
            "Present",
            "Total Classes",
            "Attendance %",
            "Status",
        ]
        excel_rows = [
            [
                r["roll_number"],
                r["student_id"],
                r["full_name"],
                r["department_name"],
                r["academic_year_name"],
                r["semester_name"],
                r["section_name"],
                f"{r['subject_code']} - {r['subject_name']}",
                r["present_count"],
                r["total_classes"],
                f"{r['attendance_percentage']:.2f}%"
                if r["attendance_percentage"] is not None
                else "N/A",
                r["status"],
            ]
            for r in self._rows
        ]
        metadata = [
            ("Department", ctx.get("department_name", "All")),
            ("Academic Year", ctx.get("academic_year_name", "All")),
            ("Semester", ctx.get("semester_name", "All")),
            ("Section", ctx.get("section_name", "All")),
            ("Subject", self.subject_combo.currentText()),
            ("Threshold", f"{threshold:.1f}%"),
        ]

        try:
            export_table_to_excel(
                file_path=out_path,
                title="Attendance Defaulters Report",
                college_name=college_name,
                metadata_lines=metadata,
                headers=headers,
                rows=excel_rows,
                highlight_col_index=11,
            )
            show_info(self, "Export Complete", f"Excel report saved to:\n{out_path}")
        except Exception as exc:
            show_error(self, "Export Failed", str(exc))
