"""Automated tests for attendance sessions, duplicate prevention, review, and register."""

from pathlib import Path
import pytest

from app.core.academic_service import AcademicService
from app.core.attendance_service import AttendanceService
from app.core.authentication import AuthenticationService
from app.core.student_service import StudentService
from app.database.db_manager import DatabaseManager


@pytest.fixture
def setup_class(tmp_path: Path):
    db = DatabaseManager(tmp_path / "test_att.db")
    db.initialize()
    auth = AuthenticationService(db)
    teacher = auth.authenticate("teacher", "teacher123")
    academic = AcademicService(db)
    student_svc = StudentService(db)
    att_svc = AttendanceService(db)

    depts = academic.list_departments()
    dept1_id = depts[0]["id"]
    dept2_id = depts[1]["id"]
    year_id = academic.list_academic_years()[1]["id"]
    sem_id = academic.list_semesters(year_id)[0]["id"]
    sec_id = academic.list_sections()[0]["id"]

    sub_id = academic.create_subject("CS301", "Data Structures", teacher)
    academic.assign_subject(sub_id, dept1_id, year_id, sem_id, teacher)

    s1_payload = student_svc.validate_student_payload(
        "S1", "101", "Rahul Sharma", dept1_id, year_id, sem_id, sec_id, "r@c.edu", "9876543210"
    )
    s1_id = student_svc.enroll_student(s1_payload, 1, 25, str(tmp_path / "f1"), True, teacher)

    s2_payload = student_svc.validate_student_payload(
        "S2", "102", "Aman Verma", dept1_id, year_id, sem_id, sec_id, "a@c.edu", "9876543211"
    )
    s2_id = student_svc.enroll_student(s2_payload, 2, 25, str(tmp_path / "f2"), True, teacher)

    # Student from another department (must be rejected during dept1 session)
    other_payload = student_svc.validate_student_payload(
        "S3", "201", "Other Dept Student", dept2_id, year_id, sem_id, sec_id, "o@c.edu", "9876543212"
    )
    student_svc.enroll_student(other_payload, 3, 25, str(tmp_path / "f3"), True, teacher)

    return {
        "db": db,
        "teacher": teacher,
        "att_svc": att_svc,
        "dept1_id": dept1_id,
        "year_id": year_id,
        "sem_id": sem_id,
        "sec_id": sec_id,
        "sub_id": sub_id,
        "s1_id": s1_id,
        "s2_id": s2_id,
    }


def test_session_marking_duplicate_prevention_and_finalization(setup_class) -> None:
    att: AttendanceService = setup_class["att_svc"]
    teacher = setup_class["teacher"]

    sess = att.start_session(
        setup_class["dept1_id"],
        setup_class["year_id"],
        setup_class["sem_id"],
        setup_class["sec_id"],
        setup_class["sub_id"],
        teacher,
    )

    # Mark student 1 (label 1)
    r1 = att.mark_student_by_recognition(sess["id"], 1, 38.5)
    assert r1["marked"] is True

    # Duplicate marking in same session must be prevented
    r1_dup = att.mark_student_by_recognition(sess["id"], 1, 39.0)
    assert r1_dup["marked"] is False
    assert r1_dup.get("already_marked") is True

    # Student from another class (label 3) must be rejected
    r_other = att.mark_student_by_recognition(sess["id"], 3, 35.0)
    assert r_other["marked"] is False
    assert r_other.get("wrong_class") is True

    # Unknown label must be rejected
    r_unknown = att.mark_student_by_recognition(sess["id"], 999, 40.0)
    assert r_unknown["marked"] is False

    # Build review sheet: s1 Present, s2 Absent
    sheet = att.build_review_sheet(sess["id"])
    assert len(sheet) == 2
    assert sheet[0]["automatic_status"] == "Present"
    assert sheet[1]["automatic_status"] == "Absent"

    summary = att.finalize_session(sess["id"], sheet, teacher)
    assert summary["present"] == 1
    assert summary["absent"] == 1

    # Register reflects completed session accurately
    reg = att.get_class_register(
        setup_class["dept1_id"],
        setup_class["year_id"],
        setup_class["sem_id"],
        setup_class["sec_id"],
    )
    assert reg[0]["present_count"] == 1
    assert reg[0]["attendance_percentage"] == 100.0
    assert reg[1]["absent_count"] == 1
    assert reg[1]["attendance_percentage"] == 0.0
