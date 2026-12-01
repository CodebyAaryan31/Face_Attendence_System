"""Academic structure and subject assignment service."""

import sqlite3
from typing import Any, Dict, List, Optional

from app.database.db_manager import DatabaseManager
from app.database.repositories import AcademicRepository, UserRepository
from app.utils.validators import validate_required


class AcademicService:
    """Manages departments, academic years, semesters, sections, and subjects."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.repo = AcademicRepository(db)
        self.user_repo = UserRepository(db)

    def list_departments(self, active_only: bool = True) -> List[Dict[str, Any]]:
        return self.repo.list_departments(active_only=active_only)

    def create_department(
        self, name: str, code: str, actor: Optional[Dict[str, Any]] = None
    ) -> int:
        clean_name = validate_required(name, "Department Name")
        clean_code = validate_required(code, "Department Code").upper()
        try:
            dept_id = self.repo.create_department(clean_name, clean_code)
        except sqlite3.IntegrityError as exc:
            raise ValueError("A department with this name or code already exists.") from exc

        if actor:
            self.user_repo.log_audit(
                actor["id"],
                actor["username"],
                "CREATE_DEPARTMENT",
                "department",
                dept_id,
                f"Created department {clean_name} ({clean_code}).",
            )
        return dept_id

    def list_academic_years(self) -> List[Dict[str, Any]]:
        return self.repo.list_academic_years()

    def list_semesters(self, academic_year_id: Optional[int] = None) -> List[Dict[str, Any]]:
        return self.repo.list_semesters(academic_year_id=academic_year_id)

    def list_sections(self) -> List[Dict[str, Any]]:
        return self.repo.list_sections()

    def create_section(
        self, name: str, actor: Optional[Dict[str, Any]] = None
    ) -> int:
        clean_name = validate_required(name, "Section Name").upper()
        try:
            sec_id = self.repo.create_section(clean_name)
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Section '{clean_name}' already exists.") from exc
        if actor:
            self.user_repo.log_audit(
                actor["id"],
                actor["username"],
                "CREATE_SECTION",
                "section",
                sec_id,
                f"Created section {clean_name}.",
            )
        return sec_id

    def list_subjects(self, active_only: bool = True) -> List[Dict[str, Any]]:
        return self.repo.list_subjects(active_only=active_only)

    def create_subject(
        self, code: str, name: str, actor: Optional[Dict[str, Any]] = None
    ) -> int:
        clean_code = validate_required(code, "Subject Code").upper()
        clean_name = validate_required(name, "Subject Name")
        try:
            sub_id = self.repo.create_subject(clean_code, clean_name)
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Subject code '{clean_code}' already exists.") from exc

        if actor:
            self.user_repo.log_audit(
                actor["id"],
                actor["username"],
                "CREATE_SUBJECT",
                "subject",
                sub_id,
                f"Created subject {clean_code} - {clean_name}.",
            )
        return sub_id

    def update_subject(
        self,
        subject_id: int,
        code: str,
        name: str,
        actor: Optional[Dict[str, Any]] = None,
    ) -> None:
        clean_code = validate_required(code, "Subject Code").upper()
        clean_name = validate_required(name, "Subject Name")
        try:
            self.repo.update_subject(subject_id, clean_code, clean_name)
        except sqlite3.IntegrityError as exc:
            raise ValueError(f"Subject code '{clean_code}' already exists.") from exc

        if actor:
            self.user_repo.log_audit(
                actor["id"],
                actor["username"],
                "UPDATE_SUBJECT",
                "subject",
                subject_id,
                f"Updated subject #{subject_id} to {clean_code} - {clean_name}.",
            )

    def deactivate_subject(
        self, subject_id: int, is_active: bool, actor: Optional[Dict[str, Any]] = None
    ) -> None:
        self.repo.set_subject_active(subject_id, 1 if is_active else 0)
        if actor:
            action = "ACTIVATE_SUBJECT" if is_active else "DEACTIVATE_SUBJECT"
            self.user_repo.log_audit(
                actor["id"],
                actor["username"],
                action,
                "subject",
                subject_id,
                f"Set subject #{subject_id} active={is_active}.",
            )

    def assign_subject(
        self,
        subject_id: int,
        department_id: int,
        academic_year_id: int,
        semester_id: int,
        actor: Optional[Dict[str, Any]] = None,
    ) -> int:
        try:
            assignment_id = self.repo.assign_subject(
                subject_id, department_id, academic_year_id, semester_id
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError(
                "This subject is already assigned to the selected department, year, and semester."
            ) from exc

        if actor:
            self.user_repo.log_audit(
                actor["id"],
                actor["username"],
                "ASSIGN_SUBJECT",
                "subject_assignment",
                assignment_id,
                f"Assigned subject #{subject_id} to dept={department_id}, year={academic_year_id}, sem={semester_id}.",
            )
        return assignment_id

    def set_assignment_active(
        self, assignment_id: int, is_active: bool, actor: Optional[Dict[str, Any]] = None
    ) -> None:
        self.repo.deactivate_assignment(assignment_id, 1 if is_active else 0)
        if actor:
            self.user_repo.log_audit(
                actor["id"],
                actor["username"],
                "UPDATE_SUBJECT_ASSIGNMENT",
                "subject_assignment",
                assignment_id,
                f"Set assignment #{assignment_id} active={is_active}.",
            )

    def list_subject_assignments(
        self,
        department_id: Optional[int] = None,
        academic_year_id: Optional[int] = None,
        semester_id: Optional[int] = None,
        active_only: bool = True,
    ) -> List[Dict[str, Any]]:
        return self.repo.list_subject_assignments(
            department_id=department_id,
            academic_year_id=academic_year_id,
            semester_id=semester_id,
            active_only=active_only,
        )
