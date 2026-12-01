"""Reusable PySide6 UI components for cards, headers, tables, and academic filters."""

from typing import Any, Callable, Dict, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.academic_service import AcademicService


class StatCard(QFrame):
    """Clean white KPI card displaying a metric title and live database value."""

    def __init__(self, title: str, accent_color: str = "#1B365D", parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.setMinimumHeight(88)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(4)

        self.title_label = QLabel(title)
        self.title_label.setStyleSheet("color: #64748B; font-size: 12px; font-weight: 600; background: transparent;")

        self.value_label = QLabel("0")
        self.value_label.setStyleSheet(
            f"color: {accent_color}; font-size: 24px; font-weight: 700; background: transparent;"
        )

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)

    def set_value(self, value: Any) -> None:
        self.value_label.setText(str(value))


class PageHeader(QWidget):
    """Consistent page title and subtitle header."""

    def __init__(self, title: str, subtitle: str = "", parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 6)
        layout.setSpacing(2)

        self.title_lbl = QLabel(title)
        self.title_lbl.setObjectName("PageTitle")
        self.subtitle_lbl = QLabel(subtitle)
        self.subtitle_lbl.setObjectName("PageSubtitle")

        layout.addWidget(self.title_lbl)
        if subtitle:
            layout.addWidget(self.subtitle_lbl)


class AcademicFilterBar(QFrame):
    """Reusable Department / Academic Year / Semester / Section selector bar."""

    selection_changed = Signal(dict)

    def __init__(
        self,
        academic_service: AcademicService,
        include_all_option: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.academic_service = academic_service
        self.include_all_option = include_all_option
        self._suppress_signals = False

        self.setObjectName("Card")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(12)

        self.dept_combo = QComboBox()
        self.year_combo = QComboBox()
        self.sem_combo = QComboBox()
        self.sec_combo = QComboBox()

        for label_text, combo in (
            ("Department", self.dept_combo),
            ("Academic Year", self.year_combo),
            ("Semester", self.sem_combo),
            ("Section", self.sec_combo),
        ):
            col = QVBoxLayout()
            col.setSpacing(3)
            lbl = QLabel(label_text)
            lbl.setStyleSheet("font-size: 11px; font-weight: 600; color: #475569; background: transparent;")
            col.addWidget(lbl)
            col.addWidget(combo)
            layout.addLayout(col, 1)

        self.dept_combo.currentIndexChanged.connect(self._on_changed)
        self.year_combo.currentIndexChanged.connect(self._on_year_changed)
        self.sem_combo.currentIndexChanged.connect(self._on_changed)
        self.sec_combo.currentIndexChanged.connect(self._on_changed)

        self.reload_options()

    def reload_options(self) -> None:
        self._suppress_signals = True
        try:
            prev = self.get_selection()

            self.dept_combo.clear()
            if self.include_all_option:
                self.dept_combo.addItem("All Departments", None)
            for d in self.academic_service.list_departments():
                self.dept_combo.addItem(d["name"], d["id"])

            self.year_combo.clear()
            if self.include_all_option:
                self.year_combo.addItem("All Years", None)
            for y in self.academic_service.list_academic_years():
                self.year_combo.addItem(y["name"], y["id"])

            self.sec_combo.clear()
            if self.include_all_option:
                self.sec_combo.addItem("All Sections", None)
            for s in self.academic_service.list_sections():
                self.sec_combo.addItem(s["name"], s["id"])

            self._populate_semesters(self.year_combo.currentData())

            self.set_selection(
                prev.get("department_id"),
                prev.get("academic_year_id"),
                prev.get("semester_id"),
                prev.get("section_id"),
                emit=False,
            )
        finally:
            self._suppress_signals = False

    def _populate_semesters(self, year_id: Optional[int]) -> None:
        self.sem_combo.clear()
        if self.include_all_option:
            self.sem_combo.addItem("All Semesters", None)
        for sem in self.academic_service.list_semesters(academic_year_id=year_id):
            self.sem_combo.addItem(sem["name"], sem["id"])

    def _on_year_changed(self) -> None:
        if self._suppress_signals:
            return
        self._suppress_signals = True
        try:
            self._populate_semesters(self.year_combo.currentData())
        finally:
            self._suppress_signals = False
        self._on_changed()

    def _on_changed(self) -> None:
        if not self._suppress_signals:
            self.selection_changed.emit(self.get_selection())

    def get_selection(self) -> Dict[str, Any]:
        return {
            "department_id": self.dept_combo.currentData(),
            "department_name": self.dept_combo.currentText(),
            "academic_year_id": self.year_combo.currentData(),
            "academic_year_name": self.year_combo.currentText(),
            "semester_id": self.sem_combo.currentData(),
            "semester_name": self.sem_combo.currentText(),
            "section_id": self.sec_combo.currentData(),
            "section_name": self.sec_combo.currentText(),
        }

    def set_selection(
        self,
        department_id: Optional[int],
        academic_year_id: Optional[int],
        semester_id: Optional[int],
        section_id: Optional[int],
        emit: bool = True,
    ) -> None:
        self._suppress_signals = True
        try:
            _select_combo_data(self.dept_combo, department_id)
            _select_combo_data(self.year_combo, academic_year_id)
            self._populate_semesters(self.year_combo.currentData())
            _select_combo_data(self.sem_combo, semester_id)
            _select_combo_data(self.sec_combo, section_id)
        finally:
            self._suppress_signals = False
        if emit:
            self.selection_changed.emit(self.get_selection())


def _select_combo_data(combo: QComboBox, target_data: Any) -> None:
    if target_data is None:
        return
    idx = combo.findData(target_data)
    if idx >= 0:
        combo.setCurrentIndex(idx)


def configure_table(table: QTableWidget, headers: list[str]) -> None:
    """Apply consistent styling, alternating rows, and stretch headers to a QTableWidget."""
    table.setColumnCount(len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    table.setSortingEnabled(False)


def show_error(parent: QWidget, title: str, message: str) -> None:
    QMessageBox.critical(parent, title, message)


def show_info(parent: QWidget, title: str, message: str) -> None:
    QMessageBox.information(parent, title, message)


def ask_confirm(parent: QWidget, title: str, message: str) -> bool:
    reply = QMessageBox.question(
        parent,
        title,
        message,
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No,
    )
    return reply == QMessageBox.StandardButton.Yes
