"""Automated tests for student enrollment, duplicate roll rejection, editing, and deactivation."""

from pathlib import Path
import pytest

from app.core.academic_service import AcademicService
from app.core.authentication import AuthenticationService
from app.core.student_service import StudentService
from app.database.db_manager import DatabaseManager


@pytest.fixture
def env(tmp_path: Path):
    db = DatabaseManager(tmp_path / "test_enroll.db")
    db.initialize()
    auth = AuthenticationService(db)
    admin = auth.authenticate("admin", "admin123")
    academic = AcademicService(db)
    student_svc = StudentService(db)
    dept_id = academic.list_departments()[0]["id"]
    year_id = academic.list_academic_years()[0]["id"]
    sem_id = academic.list_semesters(year_id)[0]["id"]
    sec_id = academic.list_sections()[0]["id"]
    return {
        "db": db,
        "admin": admin,
        "academic": academic,
        "student_svc": student_svc,
        "dept_id": dept_id,
        "year_id": year_id,
        "sem_id": sem_id,
        "sec_id": sec_id,
        "tmp_path": tmp_path,
    }


def test_enroll_and_reject_duplicate_roll(env) -> None:
    svc: StudentService = env["student_svc"]
    payload = svc.validate_student_payload(
        student_id="CS2026-001",
        roll_number="101",
        full_name="Rahul Sharma",
        department_id=env["dept_id"],
        academic_year_id=env["year_id"],
        semester_id=env["sem_id"],
        section_id=env["sec_id"],
        email="rahul@college.edu",
        phone="9876543210",
    )
    stu_pk = svc.enroll_student(
        payload=payload,
        lbph_label=1,
        sample_count=25,
        samples_dir=str(env["tmp_path"] / "face_1"),
        is_trained=True,
        actor=env["admin"],
    )
    assert stu_pk > 0

    # Same roll number in same class must be rejected
    dup_payload = svc.validate_student_payload(
        student_id="CS2026-002",
        roll_number="101",
        full_name="Aman Verma",
        department_id=env["dept_id"],
        academic_year_id=env["year_id"],
        semester_id=env["sem_id"],
        section_id=env["sec_id"],
        email="aman@college.edu",
        phone="9876543211",
    )
    with pytest.raises(ValueError, match="Roll Number"):
        svc.enroll_student(
            payload=dup_payload,
            lbph_label=2,
            sample_count=25,
            samples_dir=str(env["tmp_path"] / "face_2"),
            is_trained=True,
            actor=env["admin"],
        )


def test_edit_and_deactivate_preserve_student(env) -> None:
    svc: StudentService = env["student_svc"]
    payload = svc.validate_student_payload(
        student_id="CS2026-010",
        roll_number="110",
        full_name="Neha Singh",
        department_id=env["dept_id"],
        academic_year_id=env["year_id"],
        semester_id=env["sem_id"],
        section_id=env["sec_id"],
        email="neha@college.edu",
        phone="9876543212",
    )
    stu_pk = svc.enroll_student(
        payload=payload,
        lbph_label=10,
        sample_count=25,
        samples_dir=str(env["tmp_path"] / "face_10"),
        is_trained=True,
        actor=env["admin"],
    )

    svc.update_student(
        stu_pk,
        "110",
        "Neha K. Singh",
        env["dept_id"],
        env["year_id"],
        env["sem_id"],
        env["sec_id"],
        "neha.k@college.edu",
        "9876543212",
        env["admin"],
    )
    updated = svc.get_student(stu_pk)
    assert updated["full_name"] == "Neha K. Singh"

    svc.set_student_active(stu_pk, False, env["admin"])
    assert len(svc.list_students(active_only=True)) == 0
    assert len(svc.list_students(active_only=False)) == 1
