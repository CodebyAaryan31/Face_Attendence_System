"""Automated tests for 75% defaulter calculations, zero-class handling, and Excel export."""

from pathlib import Path
import pytest

from app.core.academic_service import AcademicService
from app.core.attendance_service import AttendanceService
from app.core.authentication import AuthenticationService
from app.core.student_service import StudentService
from app.database.db_manager import DatabaseManager
from app.utils.excel_export import export_table_to_excel


def test_defaulters_75_rule_and_zero_classes(tmp_path: Path) -> None:
    db = DatabaseManager(tmp_path / "test_def.db")
    db.initialize()
    auth = AuthenticationService(db)
    admin = auth.authenticate("admin", "admin123")
    academic = AcademicService(db)
    student_svc = StudentService(db)
    att = AttendanceService(db)

    dept_id = academic.list_departments()[0]["id"]
    year_id = academic.list_academic_years()[0]["id"]
    sem_id = academic.list_semesters(year_id)[0]["id"]
    sec_id = academic.list_sections()[0]["id"]

    sub_conducted = academic.create_subject("CS101", "Programming", admin)
    sub_zero = academic.create_subject("CS102", "Zero Class Lab", admin)
    academic.assign_subject(sub_conducted, dept_id, year_id, sem_id, admin)
    academic.assign_subject(sub_zero, dept_id, year_id, sem_id, admin)

    s_payload = student_svc.validate_student_payload(
        "STU1", "101", "Test Student", dept_id, year_id, sem_id, sec_id, "t@c.edu", "9876543210"
    )
    stu_id = student_svc.enroll_student(s_payload, 1, 25, str(tmp_path / "f1"), True, admin)

    # Conduct 4 sessions in CS101: Present in 2, Absent in 2 -> 50% (Defaulter)
    for idx in range(4):
        sess = att.start_session(dept_id, year_id, sem_id, sec_id, sub_conducted, admin)
        if idx < 2:
            att.mark_student_by_recognition(sess["id"], 1, 35.0)
        sheet = att.build_review_sheet(sess["id"])
        att.finalize_session(sess["id"], sheet, admin)

    all_rows = att.get_defaulters(dept_id, year_id, sem_id, sec_id, only_defaulters=False)
    by_code = {r["subject_code"]: r for r in all_rows}

    assert by_code["CS101"]["attendance_percentage"] == 50.0
    assert by_code["CS101"]["status"] == "Defaulter"

    # Zero-class subject must show Not Applicable and NOT be classified as Defaulter
    assert by_code["CS102"]["total_classes"] == 0
    assert by_code["CS102"]["status"] == "Not Applicable"

    defaulters_only = att.get_defaulters(dept_id, year_id, sem_id, sec_id, only_defaulters=True)
    assert len(defaulters_only) == 1
    assert defaulters_only[0]["subject_code"] == "CS101"

    # Verify Excel export creates a valid .xlsx file
    xlsx_path = export_table_to_excel(
        file_path=tmp_path / "defaulters.xlsx",
        title="Defaulters Report",
        college_name="Test College",
        metadata_lines=[("Threshold", "75.0%")],
        headers=["Roll No.", "Name", "Subject", "Attendance %", "Status"],
        rows=[
            [
                r["roll_number"],
                r["full_name"],
                r["subject_name"],
                f"{r['attendance_percentage']:.2f}%",
                r["status"],
            ]
            for r in defaulters_only
        ],
        highlight_col_index=4,
    )
    assert xlsx_path.exists()
    assert xlsx_path.stat().st_size > 0
