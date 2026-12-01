"""Attendance session lifecycle, automatic marking, review, and analytics."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from app.database.db_manager import DatabaseManager
from app.database.repositories import (
    AttendanceRepository,
    SettingsRepository,
    StudentRepository,
    UserRepository,
)
from app.utils.validators import validate_required


class AttendanceService:
    """Orchestrates attendance sessions, validation, finalization, and defaulters."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.repo = AttendanceRepository(db)
        self.student_repo = StudentRepository(db)
        self.settings_repo = SettingsRepository(db)
        self.user_repo = UserRepository(db)

    def get_attendance_threshold(self) -> float:
        raw = self.settings_repo.get("attendance_threshold", "75.0")
        try:
            return float(raw)
        except ValueError:
            return 75.0

    def start_session(
        self,
        department_id: int,
        academic_year_id: int,
        semester_id: int,
        section_id: int,
        subject_id: int,
        teacher: Dict[str, Any],
        session_label: str = "",
        is_manual: bool = False,
        manual_reason: str = "",
    ) -> Dict[str, Any]:
        students = self.student_repo.list_students(
            department_id=department_id,
            academic_year_id=academic_year_id,
            semester_id=semester_id,
            section_id=section_id,
            active_only=True,
        )
        if not students:
            raise ValueError(
                "No active students are enrolled in the selected Department/Year/Semester/Section."
            )

        now_dt = datetime.now()
        session_date = now_dt.strftime("%Y-%m-%d")
        start_time = now_dt.strftime("%H:%M:%S")
        if not session_label:
            session_label = "Morning" if now_dt.hour < 12 else ("Afternoon" if now_dt.hour < 17 else "Evening")

        if is_manual:
            manual_reason = validate_required(manual_reason, "Reason for manual attendance")

        session_id = self.repo.create_session(
            department_id=department_id,
            academic_year_id=academic_year_id,
            semester_id=semester_id,
            section_id=section_id,
            subject_id=subject_id,
            teacher_id=teacher["id"],
            session_date=session_date,
            session_label=session_label,
            start_time=start_time,
            is_manual=is_manual,
            manual_reason=manual_reason,
        )
        self.user_repo.log_audit(
            teacher["id"],
            teacher["username"],
            "START_SESSION",
            "attendance_session",
            session_id,
            f"Started {'manual' if is_manual else 'live'} session #{session_id} for subject #{subject_id}.",
        )
        session = self.repo.get_session(session_id)
        assert session is not None
        return session

    def mark_student_by_recognition(
        self,
        session_id: int,
        lbph_label: int,
        confidence_distance: float,
    ) -> Dict[str, Any]:
        """Validate class membership and active session, then mark Present once."""
        session = self.repo.get_session(session_id)
        if not session or session["status"] != "Active":
            return {"marked": False, "reason": "Session is not active."}

        student = self.student_repo.get_by_lbph_label(lbph_label)
        if not student:
            return {"marked": False, "reason": "Unknown or inactive student."}

        # Ensure student belongs to the exact academic class of this session
        if (
            student["department_id"] != session["department_id"]
            or student["academic_year_id"] != session["academic_year_id"]
            or student["semester_id"] != session["semester_id"]
            or student["section_id"] != session["section_id"]
        ):
            return {
                "marked": False,
                "reason": f"{student['full_name']} belongs to another class.",
                "wrong_class": True,
                "student": student,
            }

        inserted = self.repo.mark_student_automatic(
            session_id=session_id,
            student_db_id=student["id"],
            confidence_distance=confidence_distance,
        )
        if not inserted:
            return {
                "marked": False,
                "already_marked": True,
                "student": student,
                "reason": "Already marked in this session.",
            }

        return {
            "marked": True,
            "already_marked": False,
            "student": student,
            "marked_at": datetime.now().strftime("%I:%M %p"),
        }

    def build_review_sheet(self, session_id: int) -> List[Dict[str, Any]]:
        """Build full class roster with automatic statuses for review/finalization."""
        session = self.repo.get_session(session_id)
        if not session:
            raise ValueError("Attendance session not found.")

        students = self.student_repo.list_students(
            department_id=session["department_id"],
            academic_year_id=session["academic_year_id"],
            semester_id=session["semester_id"],
            section_id=session["section_id"],
            active_only=True,
        )
        recorded = {
            rec["student_id"]: rec for rec in self.repo.get_session_records(session_id)
        }

        sheet: List[Dict[str, Any]] = []
        for stu in students:
            rec = recorded.get(stu["id"])
            if rec:
                auto_status = rec["automatic_status"]
                final_status = rec["final_status"]
                marked_at = rec["marked_at"]
            else:
                auto_status = "Absent"
                final_status = "Absent"
                marked_at = None

            sheet.append(
                {
                    "student_db_id": stu["id"],
                    "student_code": stu["student_id"],
                    "roll_number": stu["roll_number"],
                    "full_name": stu["full_name"],
                    "automatic_status": auto_status,
                    "final_status": final_status,
                    "marked_at": marked_at,
                    "override_reason": rec["override_reason"] if rec else "",
                }
            )
        return sheet

    def finalize_session(
        self,
        session_id: int,
        review_rows: List[Dict[str, Any]],
        actor: Dict[str, Any],
    ) -> Dict[str, Any]:
        end_time = datetime.now().strftime("%H:%M:%S")
        self.repo.finalize_session(
            session_id=session_id,
            final_rows=review_rows,
            user_id=actor["id"],
            username=actor["username"],
            end_time=end_time,
        )
        session = self.repo.get_session(session_id)
        present_count = sum(1 for r in review_rows if r["final_status"] == "Present")
        absent_count = sum(1 for r in review_rows if r["final_status"] == "Absent")
        return {
            "session": session,
            "total": len(review_rows),
            "present": present_count,
            "absent": absent_count,
        }

    def cancel_session(self, session_id: int, actor: Dict[str, Any]) -> None:
        self.repo.cancel_session(session_id, actor["id"], actor["username"])

    def correct_completed_record(
        self,
        session_id: int,
        student_db_id: int,
        new_status: str,
        reason: str,
        actor: Dict[str, Any],
    ) -> None:
        if new_status not in ("Present", "Absent"):
            raise ValueError("Status must be Present or Absent.")
        clean_reason = validate_required(reason, "Correction Reason")
        self.repo.correct_completed_record(
            session_id=session_id,
            student_db_id=student_db_id,
            new_status=new_status,
            reason=clean_reason,
            user_id=actor["id"],
            username=actor["username"],
        )

    def get_dashboard_stats(
        self,
        department_id: Optional[int],
        academic_year_id: Optional[int],
        semester_id: Optional[int],
        section_id: Optional[int],
    ) -> Dict[str, Any]:
        today = datetime.now().strftime("%Y-%m-%d")
        return self.repo.get_dashboard_stats(
            department_id, academic_year_id, semester_id, section_id, today
        )

    def get_class_register(
        self,
        department_id: int,
        academic_year_id: int,
        semester_id: int,
        section_id: int,
        search: str = "",
    ) -> List[Dict[str, Any]]:
        return self.repo.get_class_register(
            department_id, academic_year_id, semester_id, section_id, search
        )

    def get_student_profile_attendance(self, student_db_id: int) -> Dict[str, Any]:
        student = self.student_repo.get_student(student_db_id)
        if not student:
            raise ValueError("Student not found.")
        subject_summary = self.repo.get_student_subject_summary(student_db_id)
        date_history = self.repo.get_student_date_history(student_db_id)
        return {
            "student": student,
            "subjects": subject_summary,
            "history": date_history,
        }

    def get_defaulters(
        self,
        department_id: Optional[int] = None,
        academic_year_id: Optional[int] = None,
        semester_id: Optional[int] = None,
        section_id: Optional[int] = None,
        subject_id: Optional[int] = None,
        only_defaulters: bool = False,
    ) -> List[Dict[str, Any]]:
        threshold = self.get_attendance_threshold()
        rows = self.repo.get_subject_wise_defaulters(
            department_id=department_id,
            academic_year_id=academic_year_id,
            semester_id=semester_id,
            section_id=section_id,
            subject_id=subject_id,
            threshold=threshold,
        )
        if only_defaulters:
            return [r for r in rows if r["status"] == "Defaulter"]
        return rows

    def list_sessions(
        self,
        department_id: Optional[int] = None,
        academic_year_id: Optional[int] = None,
        semester_id: Optional[int] = None,
        section_id: Optional[int] = None,
        subject_id: Optional[int] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        return self.repo.list_sessions(
            department_id=department_id,
            academic_year_id=academic_year_id,
            semester_id=semester_id,
            section_id=section_id,
            subject_id=subject_id,
            date_from=date_from,
            date_to=date_to,
        )

    def get_session_details(self, session_id: int) -> Dict[str, Any]:
        session = self.repo.get_session(session_id)
        if not session:
            raise ValueError("Session not found.")
        records = self.repo.get_session_records(session_id)
        return {"session": session, "records": records}
