"""Reporting service for Daily, Subject-wise, Student-wise, Section-wise, Monthly, and Defaulter reports."""

from typing import Any, Dict, List, Optional

from app.core.attendance_service import AttendanceService
from app.database.db_manager import DatabaseManager


class ReportService:
    """Generates structured attendance reports directly from SQLite."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.attendance_service = AttendanceService(db)

    def daily_report(
        self,
        date_from: str,
        date_to: str,
        department_id: Optional[int] = None,
        academic_year_id: Optional[int] = None,
        semester_id: Optional[int] = None,
        section_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        sql = """
            SELECT
                ases.session_date AS date,
                d.name AS department,
                ay.name AS academic_year,
                sem.name AS semester,
                sec.name AS section,
                sub.code || ' - ' || sub.name AS subject,
                ases.session_label AS session,
                COUNT(ar.id) AS total_students,
                COALESCE(SUM(CASE WHEN ar.final_status = 'Present' THEN 1 ELSE 0 END), 0) AS present_count,
                COALESCE(SUM(CASE WHEN ar.final_status = 'Absent' THEN 1 ELSE 0 END), 0) AS absent_count
            FROM attendance_sessions ases
            JOIN departments d ON d.id = ases.department_id
            JOIN academic_years ay ON ay.id = ases.academic_year_id
            JOIN semesters sem ON sem.id = ases.semester_id
            JOIN sections sec ON sec.id = ases.section_id
            JOIN subjects sub ON sub.id = ases.subject_id
            LEFT JOIN attendance_records ar ON ar.session_id = ases.id
            WHERE ases.status = 'Completed'
              AND ases.session_date BETWEEN ? AND ?
        """
        params: List[Any] = [date_from, date_to]
        if department_id is not None:
            sql += " AND ases.department_id = ?"
            params.append(department_id)
        if academic_year_id is not None:
            sql += " AND ases.academic_year_id = ?"
            params.append(academic_year_id)
        if semester_id is not None:
            sql += " AND ases.semester_id = ?"
            params.append(semester_id)
        if section_id is not None:
            sql += " AND ases.section_id = ?"
            params.append(section_id)

        sql += " GROUP BY ases.id ORDER BY ases.session_date DESC, ases.start_time DESC"
        with self.db.get_connection() as conn:
            rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
            for r in rows:
                total = r["total_students"] or 0
                r["percentage"] = f"{(r['present_count'] / total) * 100:.2f}%" if total > 0 else "N/A"
            return rows

    def subject_wise_report(
        self,
        date_from: str,
        date_to: str,
        department_id: Optional[int] = None,
        academic_year_id: Optional[int] = None,
        semester_id: Optional[int] = None,
        section_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        sql = """
            SELECT
                sub.code AS subject_code,
                sub.name AS subject_name,
                d.name AS department,
                ay.name AS academic_year,
                sem.name AS semester,
                sec.name AS section,
                COUNT(DISTINCT ases.id) AS total_sessions,
                COUNT(ar.id) AS total_marks,
                COALESCE(SUM(CASE WHEN ar.final_status = 'Present' THEN 1 ELSE 0 END), 0) AS present_marks,
                COALESCE(SUM(CASE WHEN ar.final_status = 'Absent' THEN 1 ELSE 0 END), 0) AS absent_marks
            FROM attendance_sessions ases
            JOIN subjects sub ON sub.id = ases.subject_id
            JOIN departments d ON d.id = ases.department_id
            JOIN academic_years ay ON ay.id = ases.academic_year_id
            JOIN semesters sem ON sem.id = ases.semester_id
            JOIN sections sec ON sec.id = ases.section_id
            LEFT JOIN attendance_records ar ON ar.session_id = ases.id
            WHERE ases.status = 'Completed'
              AND ases.session_date BETWEEN ? AND ?
        """
        params: List[Any] = [date_from, date_to]
        if department_id is not None:
            sql += " AND ases.department_id = ?"
            params.append(department_id)
        if academic_year_id is not None:
            sql += " AND ases.academic_year_id = ?"
            params.append(academic_year_id)
        if semester_id is not None:
            sql += " AND ases.semester_id = ?"
            params.append(semester_id)
        if section_id is not None:
            sql += " AND ases.section_id = ?"
            params.append(section_id)

        sql += " GROUP BY sub.id, d.id, ay.id, sem.id, sec.id ORDER BY sub.name"
        with self.db.get_connection() as conn:
            rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
            for r in rows:
                tm = r["total_marks"] or 0
                r["avg_attendance"] = f"{(r['present_marks'] / tm) * 100:.2f}%" if tm > 0 else "N/A"
            return rows

    def student_wise_report(
        self,
        date_from: str,
        date_to: str,
        department_id: Optional[int] = None,
        academic_year_id: Optional[int] = None,
        semester_id: Optional[int] = None,
        section_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        sql = """
            SELECT
                s.student_id,
                s.roll_number,
                s.full_name,
                d.name AS department,
                ay.name AS academic_year,
                sem.name AS semester,
                sec.name AS section,
                COUNT(ar.id) AS total_classes,
                COALESCE(SUM(CASE WHEN ar.final_status = 'Present' THEN 1 ELSE 0 END), 0) AS present_count,
                COALESCE(SUM(CASE WHEN ar.final_status = 'Absent' THEN 1 ELSE 0 END), 0) AS absent_count
            FROM students s
            JOIN departments d ON d.id = s.department_id
            JOIN academic_years ay ON ay.id = s.academic_year_id
            JOIN semesters sem ON sem.id = s.semester_id
            JOIN sections sec ON sec.id = s.section_id
            LEFT JOIN attendance_records ar ON ar.student_id = s.id
            LEFT JOIN attendance_sessions ases
                ON ases.id = ar.session_id
               AND ases.status = 'Completed'
               AND ases.session_date BETWEEN ? AND ?
            WHERE s.is_active = 1
        """
        params: List[Any] = [date_from, date_to]
        if department_id is not None:
            sql += " AND s.department_id = ?"
            params.append(department_id)
        if academic_year_id is not None:
            sql += " AND s.academic_year_id = ?"
            params.append(academic_year_id)
        if semester_id is not None:
            sql += " AND s.semester_id = ?"
            params.append(semester_id)
        if section_id is not None:
            sql += " AND s.section_id = ?"
            params.append(section_id)

        sql += " GROUP BY s.id ORDER BY s.roll_number"
        with self.db.get_connection() as conn:
            rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
            for r in rows:
                # Only count marks from sessions that matched the date filter
                total = r["present_count"] + r["absent_count"]
                r["total_classes"] = total
                r["percentage"] = f"{(r['present_count'] / total) * 100:.2f}%" if total > 0 else "N/A"
            return rows

    def section_wise_report(
        self,
        date_from: str,
        date_to: str,
        department_id: Optional[int] = None,
        academic_year_id: Optional[int] = None,
        semester_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        sql = """
            SELECT
                d.name AS department,
                ay.name AS academic_year,
                sem.name AS semester,
                sec.name AS section,
                COUNT(DISTINCT s.id) AS enrolled_students,
                COUNT(DISTINCT ases.id) AS total_sessions,
                COALESCE(SUM(CASE WHEN ar.final_status = 'Present' THEN 1 ELSE 0 END), 0) AS present_marks,
                COALESCE(SUM(CASE WHEN ar.final_status = 'Absent' THEN 1 ELSE 0 END), 0) AS absent_marks
            FROM departments d
            JOIN students s ON s.department_id = d.id AND s.is_active = 1
            JOIN academic_years ay ON ay.id = s.academic_year_id
            JOIN semesters sem ON sem.id = s.semester_id
            JOIN sections sec ON sec.id = s.section_id
            LEFT JOIN attendance_sessions ases
                ON ases.department_id = d.id
               AND ases.academic_year_id = ay.id
               AND ases.semester_id = sem.id
               AND ases.section_id = sec.id
               AND ases.status = 'Completed'
               AND ases.session_date BETWEEN ? AND ?
            LEFT JOIN attendance_records ar ON ar.session_id = ases.id AND ar.student_id = s.id
            WHERE 1=1
        """
        params: List[Any] = [date_from, date_to]
        if department_id is not None:
            sql += " AND d.id = ?"
            params.append(department_id)
        if academic_year_id is not None:
            sql += " AND ay.id = ?"
            params.append(academic_year_id)
        if semester_id is not None:
            sql += " AND sem.id = ?"
            params.append(semester_id)

        sql += " GROUP BY d.id, ay.id, sem.id, sec.id ORDER BY d.name, ay.sort_order, sem.sort_order, sec.name"
        with self.db.get_connection() as conn:
            rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
            for r in rows:
                total = r["present_marks"] + r["absent_marks"]
                r["avg_attendance"] = f"{(r['present_marks'] / total) * 100:.2f}%" if total > 0 else "N/A"
            return rows

    def monthly_report(
        self,
        date_from: str,
        date_to: str,
        department_id: Optional[int] = None,
        academic_year_id: Optional[int] = None,
        semester_id: Optional[int] = None,
        section_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        sql = """
            SELECT
                substr(ases.session_date, 1, 7) AS month,
                d.name AS department,
                ay.name AS academic_year,
                sem.name AS semester,
                sec.name AS section,
                COUNT(DISTINCT ases.id) AS total_sessions,
                COALESCE(SUM(CASE WHEN ar.final_status = 'Present' THEN 1 ELSE 0 END), 0) AS present_marks,
                COALESCE(SUM(CASE WHEN ar.final_status = 'Absent' THEN 1 ELSE 0 END), 0) AS absent_marks
            FROM attendance_sessions ases
            JOIN departments d ON d.id = ases.department_id
            JOIN academic_years ay ON ay.id = ases.academic_year_id
            JOIN semesters sem ON sem.id = ases.semester_id
            JOIN sections sec ON sec.id = ases.section_id
            LEFT JOIN attendance_records ar ON ar.session_id = ases.id
            WHERE ases.status = 'Completed'
              AND ases.session_date BETWEEN ? AND ?
        """
        params: List[Any] = [date_from, date_to]
        if department_id is not None:
            sql += " AND ases.department_id = ?"
            params.append(department_id)
        if academic_year_id is not None:
            sql += " AND ases.academic_year_id = ?"
            params.append(academic_year_id)
        if semester_id is not None:
            sql += " AND ases.semester_id = ?"
            params.append(semester_id)
        if section_id is not None:
            sql += " AND ases.section_id = ?"
            params.append(section_id)

        sql += " GROUP BY month, d.id, ay.id, sem.id, sec.id ORDER BY month DESC"
        with self.db.get_connection() as conn:
            rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
            for r in rows:
                total = r["present_marks"] + r["absent_marks"]
                r["avg_attendance"] = f"{(r['present_marks'] / total) * 100:.2f}%" if total > 0 else "N/A"
            return rows

    def defaulter_report(
        self,
        department_id: Optional[int] = None,
        academic_year_id: Optional[int] = None,
        semester_id: Optional[int] = None,
        section_id: Optional[int] = None,
        subject_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        return self.attendance_service.get_defaulters(
            department_id=department_id,
            academic_year_id=academic_year_id,
            semester_id=semester_id,
            section_id=section_id,
            subject_id=subject_id,
            only_defaulters=True,
        )
