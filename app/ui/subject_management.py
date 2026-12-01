"""Subject Management & Academic Structure configuration module."""

from typing import Any, Dict, List

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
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
from app.ui.widgets import (
    PageHeader,
    ask_confirm,
    configure_table,
    show_error,
    show_info,
)


class SubjectManagementPage(QWidget):
    """Manage subjects, class assignments, departments, and sections."""

    structure_updated = Signal()

    def __init__(
        self,
        academic_service: AcademicService,
        current_user: Dict[str, Any],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.academic_service = academic_service
        self.current_user = current_user
        self._subjects: List[Dict[str, Any]] = []
        self._assignments: List[Dict[str, Any]] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)

        layout.addWidget(
            PageHeader(
                "Subject & Academic Management",
                "Create subjects, assign them to Department / Year / Semester, and manage departments or sections.",
            )
        )

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_subjects_tab(), "Subjects Catalog")
        self.tabs.addTab(self._build_assignments_tab(), "Assign Subjects to Classes")
        self.tabs.addTab(self._build_structure_tab(), "Departments & Sections")
        layout.addWidget(self.tabs, 1)

        self.refresh_all()

    def _build_subjects_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(10)

        add_card = QFrame()
        add_card.setObjectName("Card")
        row = QHBoxLayout(add_card)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(10)

        self.sub_code_input = QLineEdit()
        self.sub_code_input.setPlaceholderText("Subject Code (e.g. CS301)")
        self.sub_code_input.setMaximumWidth(180)
        self.sub_name_input = QLineEdit()
        self.sub_name_input.setPlaceholderText("Subject Name (e.g. Data Structures)")
        add_btn = QPushButton("Add Subject")
        add_btn.setObjectName("SuccessBtn")
        add_btn.clicked.connect(self._add_subject)

        row.addWidget(self.sub_code_input)
        row.addWidget(self.sub_name_input, 1)
        row.addWidget(add_btn)
        v.addWidget(add_card)

        act_row = QHBoxLayout()
        edit_btn = QPushButton("Edit Selected Subject")
        edit_btn.setObjectName("SecondaryBtn")
        edit_btn.clicked.connect(self._edit_subject)
        toggle_btn = QPushButton("Deactivate / Activate Subject")
        toggle_btn.setObjectName("WarningBtn")
        toggle_btn.clicked.connect(self._toggle_subject)
        act_row.addWidget(edit_btn)
        act_row.addWidget(toggle_btn)
        act_row.addStretch()
        v.addLayout(act_row)

        self.subjects_table = QTableWidget()
        configure_table(self.subjects_table, ["ID", "Subject Code", "Subject Name", "Status", "Created At"])
        v.addWidget(self.subjects_table, 1)
        return tab

    def _build_assignments_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(10)

        card = QFrame()
        card.setObjectName("Card")
        row = QHBoxLayout(card)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(10)

        self.assign_sub_combo = QComboBox()
        self.assign_dept_combo = QComboBox()
        self.assign_year_combo = QComboBox()
        self.assign_sem_combo = QComboBox()
        self.assign_year_combo.currentIndexChanged.connect(self._reload_assign_semesters)

        assign_btn = QPushButton("Assign Subject")
        assign_btn.setObjectName("SuccessBtn")
        assign_btn.clicked.connect(self._assign_subject)

        for lbl_txt, w in (
            ("Subject", self.assign_sub_combo),
            ("Department", self.assign_dept_combo),
            ("Year", self.assign_year_combo),
            ("Semester", self.assign_sem_combo),
        ):
            col = QVBoxLayout()
            col.setSpacing(2)
            lbl = QLabel(lbl_txt)
            lbl.setStyleSheet("font-size: 11px; font-weight: 600; color: #475569; background: transparent;")
            col.addWidget(lbl)
            col.addWidget(w)
            row.addLayout(col, 1)

        row.addWidget(assign_btn)
        v.addWidget(card)

        act = QHBoxLayout()
        deact_btn = QPushButton("Deactivate Selected Assignment")
        deact_btn.setObjectName("DangerBtn")
        deact_btn.clicked.connect(self._deactivate_assignment)
        act.addStretch()
        act.addWidget(deact_btn)
        v.addLayout(act)

        self.assign_table = QTableWidget()
        configure_table(
            self.assign_table,
            ["Subject Code", "Subject Name", "Department", "Academic Year", "Semester", "Status"],
        )
        v.addWidget(self.assign_table, 1)
        return tab

    def _build_structure_tab(self) -> QWidget:
        tab = QWidget()
        v = QVBoxLayout(tab)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(12)

        dept_card = QFrame()
        dept_card.setObjectName("Card")
        dl = QHBoxLayout(dept_card)
        dl.setContentsMargins(14, 10, 14, 10)
        dl.setSpacing(10)
        self.dept_name_input = QLineEdit()
        self.dept_name_input.setPlaceholderText("New Department Name (e.g. Civil Engineering)")
        self.dept_code_input = QLineEdit()
        self.dept_code_input.setPlaceholderText("Code (e.g. CE)")
        self.dept_code_input.setMaximumWidth(120)
        add_dept_btn = QPushButton("Add Department")
        add_dept_btn.clicked.connect(self._add_department)
        dl.addWidget(self.dept_name_input, 1)
        dl.addWidget(self.dept_code_input)
        dl.addWidget(add_dept_btn)
        v.addWidget(dept_card)

        sec_card = QFrame()
        sec_card.setObjectName("Card")
        sl = QHBoxLayout(sec_card)
        sl.setContentsMargins(14, 10, 14, 10)
        sl.setSpacing(10)
        self.sec_name_input = QLineEdit()
        self.sec_name_input.setPlaceholderText("New Section Name (e.g. D)")
        add_sec_btn = QPushButton("Add Section")
        add_sec_btn.clicked.connect(self._add_section)
        sl.addWidget(self.sec_name_input, 1)
        sl.addWidget(add_sec_btn)
        v.addWidget(sec_card)

        self.dept_table = QTableWidget()
        configure_table(self.dept_table, ["ID", "Department Name", "Code", "Status"])
        v.addWidget(self.dept_table, 1)
        return tab

    def _reload_assign_semesters(self) -> None:
        self.assign_sem_combo.clear()
        year_id = self.assign_year_combo.currentData()
        for sem in self.academic_service.list_semesters(year_id):
            self.assign_sem_combo.addItem(sem["name"], sem["id"])

    def refresh_all(self) -> None:
        self._subjects = self.academic_service.list_subjects(active_only=False)
        self.subjects_table.setRowCount(len(self._subjects))
        for r_idx, s in enumerate(self._subjects):
            vals = [
                str(s["id"]),
                s["code"],
                s["name"],
                "Active" if s["is_active"] else "Inactive",
                s["created_at"],
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.subjects_table.setItem(r_idx, c_idx, item)

        self.assign_sub_combo.clear()
        for s in self.academic_service.list_subjects(active_only=True):
            self.assign_sub_combo.addItem(f"{s['code']} - {s['name']}", s["id"])

        self.assign_dept_combo.clear()
        depts = self.academic_service.list_departments(active_only=False)
        for d in depts:
            if d["is_active"]:
                self.assign_dept_combo.addItem(d["name"], d["id"])

        self.assign_year_combo.clear()
        for y in self.academic_service.list_academic_years():
            self.assign_year_combo.addItem(y["name"], y["id"])
        self._reload_assign_semesters()

        self._assignments = self.academic_service.list_subject_assignments(active_only=False)
        self.assign_table.setRowCount(len(self._assignments))
        for r_idx, a in enumerate(self._assignments):
            vals = [
                a["subject_code"],
                a["subject_name"],
                a["department_name"],
                a["academic_year_name"],
                a["semester_name"],
                "Active" if a["assignment_active"] else "Inactive",
            ]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.assign_table.setItem(r_idx, c_idx, item)

        self.dept_table.setRowCount(len(depts))
        for r_idx, d in enumerate(depts):
            vals = [str(d["id"]), d["name"], d["code"], "Active" if d["is_active"] else "Inactive"]
            for c_idx, val in enumerate(vals):
                item = QTableWidgetItem(val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.dept_table.setItem(r_idx, c_idx, item)

    def _add_subject(self) -> None:
        try:
            self.academic_service.create_subject(
                self.sub_code_input.text(), self.sub_name_input.text(), self.current_user
            )
            self.sub_code_input.clear()
            self.sub_name_input.clear()
            self.refresh_all()
            self.structure_updated.emit()
            show_info(self, "Success", "Subject added successfully.")
        except Exception as exc:
            show_error(self, "Error", str(exc))

    def _edit_subject(self) -> None:
        row = self.subjects_table.currentRow()
        if row < 0 or row >= len(self._subjects):
            show_error(self, "No Selection", "Select a subject to edit.")
            return
        sub = self._subjects[row]
        new_code, ok1 = QInputDialog.getText(
            self, "Edit Subject Code", "Subject Code:", text=sub["code"]
        )
        if not ok1:
            return
        new_name, ok2 = QInputDialog.getText(
            self, "Edit Subject Name", "Subject Name:", text=sub["name"]
        )
        if not ok2:
            return
        try:
            self.academic_service.update_subject(
                sub["id"], new_code, new_name, self.current_user
            )
            self.refresh_all()
            self.structure_updated.emit()
        except Exception as exc:
            show_error(self, "Update Failed", str(exc))

    def _toggle_subject(self) -> None:
        row = self.subjects_table.currentRow()
        if row < 0 or row >= len(self._subjects):
            show_error(self, "No Selection", "Select a subject first.")
            return
        sub = self._subjects[row]
        new_state = not bool(sub["is_active"])
        verb = "Activate" if new_state else "Deactivate"
        if not ask_confirm(
            self,
            f"{verb} Subject",
            f"{verb} {sub['code']} - {sub['name']}?\nHistorical attendance is always preserved.",
        ):
            return
        self.academic_service.deactivate_subject(sub["id"], new_state, self.current_user)
        self.refresh_all()
        self.structure_updated.emit()

    def _assign_subject(self) -> None:
        sub_id = self.assign_sub_combo.currentData()
        dept_id = self.assign_dept_combo.currentData()
        year_id = self.assign_year_combo.currentData()
        sem_id = self.assign_sem_combo.currentData()
        if None in (sub_id, dept_id, year_id, sem_id):
            show_error(self, "Missing Selection", "Select subject, department, year, and semester.")
            return
        try:
            self.academic_service.assign_subject(
                sub_id, dept_id, year_id, sem_id, self.current_user
            )
            self.refresh_all()
            self.structure_updated.emit()
            show_info(self, "Assigned", "Subject assigned to academic class.")
        except Exception as exc:
            show_error(self, "Assignment Failed", str(exc))

    def _deactivate_assignment(self) -> None:
        row = self.assign_table.currentRow()
        if row < 0 or row >= len(self._assignments):
            show_error(self, "No Selection", "Select an assignment row first.")
            return
        a = self._assignments[row]
        new_state = not bool(a["assignment_active"])
        self.academic_service.set_assignment_active(
            a["assignment_id"], new_state, self.current_user
        )
        self.refresh_all()
        self.structure_updated.emit()

    def _add_department(self) -> None:
        if self.current_user.get("role") != "Admin":
            show_error(self, "Permission Denied", "Only Administrators can add departments.")
            return
        try:
            self.academic_service.create_department(
                self.dept_name_input.text(), self.dept_code_input.text(), self.current_user
            )
            self.dept_name_input.clear()
            self.dept_code_input.clear()
            self.refresh_all()
            self.structure_updated.emit()
            show_info(self, "Success", "Department added.")
        except Exception as exc:
            show_error(self, "Error", str(exc))

    def _add_section(self) -> None:
        if self.current_user.get("role") != "Admin":
            show_error(self, "Permission Denied", "Only Administrators can add sections.")
            return
        try:
            self.academic_service.create_section(self.sec_name_input.text(), self.current_user)
            self.sec_name_input.clear()
            self.refresh_all()
            self.structure_updated.emit()
            show_info(self, "Success", "Section added.")
        except Exception as exc:
            show_error(self, "Error", str(exc))
