"""Student enrollment, validation, profile management, and deactivation service."""

import sqlite3
from typing import Any, Dict, List, Optional

from app.database.db_manager import DatabaseManager
from app.database.repositories import StudentRepository, UserRepository
from app.utils.validators import validate_email, validate_phone, validate_required


class StudentService:
    """Manages student records and biometric profile references."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.repo = StudentRepository(db)
        self.user_repo = UserRepository(db)

    def validate_student_payload(
        self,
        student_id: str,
        roll_number: str,
        full_name: str,
        department_id: Optional[int],
        academic_year_id: Optional[int],
        semester_id: Optional[int],
        section_id: Optional[int],
        email: str,
        phone: str,
    ) -> Dict[str, Any]:
        clean_sid = validate_required(student_id, "Student ID")
        clean_roll = validate_required(roll_number, "Roll Number")
        clean_name = validate_required(full_name, "Full Name")
        if not department_id:
            raise ValueError("Department is required.")
        if not academic_year_id:
            raise ValueError("Academic Year is required.")
        if not semester_id:
            raise ValueError("Semester is required.")
        if not section_id:
            raise ValueError("Section is required.")
        clean_email = validate_email(email, required=True)
        clean_phone = validate_phone(phone, required=True)

        return {
            "student_id": clean_sid,
            "roll_number": clean_roll,
            "full_name": clean_name,
            "department_id": int(department_id),
            "academic_year_id": int(academic_year_id),
            "semester_id": int(semester_id),
            "section_id": int(section_id),
            "email": clean_email,
            "phone": clean_phone,
        }

    def check_uniqueness(
        self,
        student_id: str,
        roll_number: str,
        department_id: int,
        academic_year_id: int,
        semester_id: int,
        section_id: int,
        exclude_student_db_id: Optional[int] = None,
    ) -> None:
        """Verify student_id is globally unique and roll_number is unique within the class."""
        with self.db.get_connection() as conn:
            sid_row = conn.execute(
                "SELECT id FROM students WHERE student_id = ?", (student_id,)
            ).fetchone()
            if sid_row and sid_row["id"] != exclude_student_db_id:
                raise ValueError(f"Student ID '{student_id}' is already registered.")

            roll_row = conn.execute(
                """
                SELECT id FROM students
                WHERE roll_number = ? AND department_id = ?
                  AND academic_year_id = ? AND semester_id = ? AND section_id = ?
                """,
                (roll_number, department_id, academic_year_id, semester_id, section_id),
            ).fetchone()
            if roll_row and roll_row["id"] != exclude_student_db_id:
                raise ValueError(
                    f"Roll Number '{roll_number}' already exists in this Department/Year/Semester/Section."
                )

    def get_next_lbph_label(self) -> int:
        return self.repo.get_next_lbph_label()

    def enroll_student(
        self,
        payload: Dict[str, Any],
        lbph_label: int,
        sample_count: int,
        samples_dir: str,
        is_trained: bool,
        actor: Optional[Dict[str, Any]] = None,
    ) -> int:
        if sample_count <= 0:
            raise ValueError("Biometric face samples must be captured before enrollment.")

        self.check_uniqueness(
            payload["student_id"],
            payload["roll_number"],
            payload["department_id"],
            payload["academic_year_id"],
            payload["semester_id"],
            payload["section_id"],
        )

        try:
            student_pk = self.repo.create_student_with_face(
                student_id=payload["student_id"],
                roll_number=payload["roll_number"],
                full_name=payload["full_name"],
                department_id=payload["department_id"],
                academic_year_id=payload["academic_year_id"],
                semester_id=payload["semester_id"],
                section_id=payload["section_id"],
                email=payload["email"],
                phone=payload["phone"],
                lbph_label=lbph_label,
                sample_count=sample_count,
                samples_dir=samples_dir,
                is_trained=is_trained,
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError(
                "Duplicate Student ID or Roll Number detected in this academic class."
            ) from exc

        if actor:
            self.user_repo.log_audit(
                actor["id"],
                actor["username"],
                "ENROLL_STUDENT",
                "student",
                student_pk,
                f"Enrolled {payload['full_name']} ({payload['roll_number']}) with {sample_count} face samples.",
            )
        return student_pk

    def update_student(
        self,
        student_db_id: int,
        roll_number: str,
        full_name: str,
        department_id: int,
        academic_year_id: int,
        semester_id: int,
        section_id: int,
        email: str,
        phone: str,
        actor: Optional[Dict[str, Any]] = None,
    ) -> None:
        existing = self.repo.get_student(student_db_id)
        if not existing:
            raise ValueError("Student not found.")

        clean_roll = validate_required(roll_number, "Roll Number")
        clean_name = validate_required(full_name, "Full Name")
        clean_email = validate_email(email, required=True)
        clean_phone = validate_phone(phone, required=True)

        self.check_uniqueness(
            existing["student_id"],
            clean_roll,
            department_id,
            academic_year_id,
            semester_id,
            section_id,
            exclude_student_db_id=student_db_id,
        )

        self.repo.update_student(
            student_db_id,
            clean_roll,
            clean_name,
            department_id,
            academic_year_id,
            semester_id,
            section_id,
            clean_email,
            clean_phone,
        )
        if actor:
            self.user_repo.log_audit(
                actor["id"],
                actor["username"],
                "UPDATE_STUDENT",
                "student",
                student_db_id,
                f"Updated student #{student_db_id} ({clean_name}, Roll {clean_roll}).",
            )

    def set_student_active(
        self,
        student_db_id: int,
        is_active: bool,
        actor: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.repo.set_student_active(student_db_id, 1 if is_active else 0)
        if actor:
            action = "ACTIVATE_STUDENT" if is_active else "DEACTIVATE_STUDENT"
            self.user_repo.log_audit(
                actor["id"],
                actor["username"],
                action,
                "student",
                student_db_id,
                f"Set student #{student_db_id} active={is_active}. Historical attendance preserved.",
            )

    def update_face_profile(
        self,
        student_db_id: int,
        lbph_label: int,
        sample_count: int,
        samples_dir: str,
        is_trained: bool,
        actor: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.repo.upsert_face_profile(
            student_db_id, lbph_label, sample_count, samples_dir, is_trained
        )
        if actor:
            self.user_repo.log_audit(
                actor["id"],
                actor["username"],
                "REENROLL_FACE",
                "face_profile",
                student_db_id,
                f"Re-enrolled face samples ({sample_count}) for student #{student_db_id}.",
            )

    def get_student(self, student_db_id: int) -> Optional[Dict[str, Any]]:
        return self.repo.get_student(student_db_id)

    def list_students(
        self,
        department_id: Optional[int] = None,
        academic_year_id: Optional[int] = None,
        semester_id: Optional[int] = None,
        section_id: Optional[int] = None,
        search: str = "",
        active_only: bool = True,
    ) -> List[Dict[str, Any]]:
        return self.repo.list_students(
            department_id=department_id,
            academic_year_id=academic_year_id,
            semester_id=semester_id,
            section_id=section_id,
            search=search,
            active_only=active_only,
        )
