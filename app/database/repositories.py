"""Repository classes encapsulating SQLite queries and mutations."""

from datetime import datetime
import sqlite3
from typing import Any, Dict, List, Optional

from app.database.db_manager import DatabaseManager


def _rows_to_dicts(rows: List[sqlite3.Row]) -> List[Dict[str, Any]]:
    return [dict(row) for row in rows]


def _row_to_dict(row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
    return dict(row) if row is not None else None


class BaseRepository:
    """Base repository holding a DatabaseManager reference."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    @staticmethod
    def now_str() -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class UserRepository(BaseRepository):
    """Data access for users and audit logs."""

    def get_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE username = ?", (username,)
            ).fetchone()
            return _row_to_dict(row)

    def get_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            return _row_to_dict(row)

    def list_users(self, include_inactive: bool = False) -> List[Dict[str, Any]]:
        query = "SELECT id, username, full_name, role, is_active, created_at FROM users"
        if not include_inactive:
            query += " WHERE is_active = 1"
        query += " ORDER BY role, full_name"
        with self.db.get_connection() as conn:
            return _rows_to_dicts(conn.execute(query).fetchall())

    def create_user(
        self, username: str, password_hash: str, full_name: str, role: str
    ) -> int:
        now = self.now_str()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO users (username, password_hash, full_name, role, is_active, created_at)
                VALUES (?, ?, ?, ?, 1, ?)
                """,
                (username, password_hash, full_name, role, now),
            )
            return int(cur.lastrowid)

    def update_user_status(self, user_id: int, is_active: int) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE users SET is_active = ? WHERE id = ?", (is_active, user_id)
            )

    def update_password(self, user_id: int, password_hash: str) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (password_hash, user_id),
            )

    def log_audit(
        self,
        user_id: Optional[int],
        username: str,
        action_type: str,
        entity_type: str,
        entity_id: Optional[int],
        details: str,
        conn: Optional[sqlite3.Connection] = None,
    ) -> None:
        now = self.now_str()
        sql = """
            INSERT INTO attendance_audit_logs
            (user_id, username, action_type, entity_type, entity_id, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        params = (user_id, username, action_type, entity_type, entity_id, details, now)
        if conn is not None:
            conn.execute(sql, params)
        else:
            with self.db.transaction() as new_conn:
                new_conn.execute(sql, params)

    def list_audit_logs(self, limit: int = 200) -> List[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM attendance_audit_logs
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return _rows_to_dicts(rows)


class SettingsRepository(BaseRepository):
    """Data access for key-value application settings."""

    def get_all(self) -> Dict[str, str]:
        with self.db.get_connection() as conn:
            rows = conn.execute("SELECT key, value FROM application_settings").fetchall()
            return {row["key"]: row["value"] for row in rows}

    def get(self, key: str, default: str = "") -> str:
        with self.db.get_connection() as conn:
            row = conn.execute(
                "SELECT value FROM application_settings WHERE key = ?", (key,)
            ).fetchone()
            return row["value"] if row else default

    def set_many(self, values: Dict[str, str]) -> None:
        now = self.now_str()
        with self.db.transaction() as conn:
            for key, value in values.items():
                conn.execute(
                    """
                    INSERT INTO application_settings (key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                    """,
                    (key, str(value), now),
                )


class AcademicRepository(BaseRepository):
    """Data access for departments, years, semesters, sections, and subjects."""

    def list_departments(self, active_only: bool = True) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM departments"
        if active_only:
            sql += " WHERE is_active = 1"
        sql += " ORDER BY name"
        with self.db.get_connection() as conn:
            return _rows_to_dicts(conn.execute(sql).fetchall())

    def create_department(self, name: str, code: str) -> int:
        now = self.now_str()
        with self.db.transaction() as conn:
            cur = conn.execute(
                "INSERT INTO departments (name, code, is_active, created_at) VALUES (?, ?, 1, ?)",
                (name, code.upper(), now),
            )
            return int(cur.lastrowid)

    def list_academic_years(self) -> List[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            return _rows_to_dicts(
                conn.execute(
                    "SELECT * FROM academic_years ORDER BY sort_order"
                ).fetchall()
            )

    def list_semesters(self, academic_year_id: Optional[int] = None) -> List[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            if academic_year_id is not None:
                rows = conn.execute(
                    "SELECT * FROM semesters WHERE academic_year_id = ? ORDER BY sort_order",
                    (academic_year_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM semesters ORDER BY sort_order"
                ).fetchall()
            return _rows_to_dicts(rows)

    def list_sections(self) -> List[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            return _rows_to_dicts(
                conn.execute("SELECT * FROM sections ORDER BY name").fetchall()
            )

    def create_section(self, name: str) -> int:
        with self.db.transaction() as conn:
            cur = conn.execute(
                "INSERT INTO sections (name) VALUES (?)", (name.upper(),)
            )
            return int(cur.lastrowid)

    def list_subjects(self, active_only: bool = True) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM subjects"
        if active_only:
            sql += " WHERE is_active = 1"
        sql += " ORDER BY code, name"
        with self.db.get_connection() as conn:
            return _rows_to_dicts(conn.execute(sql).fetchall())

    def create_subject(self, code: str, name: str) -> int:
        now = self.now_str()
        with self.db.transaction() as conn:
            cur = conn.execute(
                "INSERT INTO subjects (code, name, is_active, created_at) VALUES (?, ?, 1, ?)",
                (code.upper(), name, now),
            )
            return int(cur.lastrowid)

    def update_subject(self, subject_id: int, code: str, name: str) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE subjects SET code = ?, name = ? WHERE id = ?",
                (code.upper(), name, subject_id),
            )

    def subject_has_attendance_history(self, subject_id: int) -> bool:
        with self.db.get_connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM attendance_sessions WHERE subject_id = ? LIMIT 1",
                (subject_id,),
            ).fetchone()
            return row is not None

    def set_subject_active(self, subject_id: int, is_active: int) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE subjects SET is_active = ? WHERE id = ?",
                (is_active, subject_id),
            )

    def assign_subject(
        self, subject_id: int, department_id: int, academic_year_id: int, semester_id: int
    ) -> int:
        now = self.now_str()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO subject_assignments
                (subject_id, department_id, academic_year_id, semester_id, is_active, created_at)
                VALUES (?, ?, ?, ?, 1, ?)
                """,
                (subject_id, department_id, academic_year_id, semester_id, now),
            )
            return int(cur.lastrowid)

    def deactivate_assignment(self, assignment_id: int, is_active: int = 0) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE subject_assignments SET is_active = ? WHERE id = ?",
                (is_active, assignment_id),
            )

    def list_subject_assignments(
        self,
        department_id: Optional[int] = None,
        academic_year_id: Optional[int] = None,
        semester_id: Optional[int] = None,
        active_only: bool = True,
    ) -> List[Dict[str, Any]]:
        clauses = []
        params: List[Any] = []
        if active_only:
            clauses.append("sa.is_active = 1 AND sub.is_active = 1")
        if department_id is not None:
            clauses.append("sa.department_id = ?")
            params.append(department_id)
        if academic_year_id is not None:
            clauses.append("sa.academic_year_id = ?")
            params.append(academic_year_id)
        if semester_id is not None:
            clauses.append("sa.semester_id = ?")
            params.append(semester_id)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT
                sa.id AS assignment_id,
                sa.subject_id,
                sub.code AS subject_code,
                sub.name AS subject_name,
                sa.department_id,
                d.name AS department_name,
                sa.academic_year_id,
                ay.name AS academic_year_name,
                sa.semester_id,
                sem.name AS semester_name,
                sa.is_active AS assignment_active,
                sub.is_active AS subject_active
            FROM subject_assignments sa
            JOIN subjects sub ON sub.id = sa.subject_id
            JOIN departments d ON d.id = sa.department_id
            JOIN academic_years ay ON ay.id = sa.academic_year_id
            JOIN semesters sem ON sem.id = sa.semester_id
            {where_sql}
            ORDER BY d.name, ay.sort_order, sem.sort_order, sub.name
        """
        with self.db.get_connection() as conn:
            return _rows_to_dicts(conn.execute(sql, params).fetchall())


class StudentRepository(BaseRepository):
    """Data access for students and their local biometric profiles."""

    def get_student(self, student_db_id: int) -> Optional[Dict[str, Any]]:
        sql = """
            SELECT
                s.*,
                d.name AS department_name,
                d.code AS department_code,
                ay.name AS academic_year_name,
                sem.name AS semester_name,
                sec.name AS section_name,
                fp.lbph_label,
                fp.sample_count,
                fp.samples_dir,
                fp.is_trained,
                fp.last_trained_at
            FROM students s
            JOIN departments d ON d.id = s.department_id
            JOIN academic_years ay ON ay.id = s.academic_year_id
            JOIN semesters sem ON sem.id = s.semester_id
            JOIN sections sec ON sec.id = s.section_id
            LEFT JOIN face_profiles fp ON fp.student_id = s.id
            WHERE s.id = ?
        """
        with self.db.get_connection() as conn:
            return _row_to_dict(conn.execute(sql, (student_db_id,)).fetchone())

    def list_students(
        self,
        department_id: Optional[int] = None,
        academic_year_id: Optional[int] = None,
        semester_id: Optional[int] = None,
        section_id: Optional[int] = None,
        search: str = "",
        active_only: bool = True,
    ) -> List[Dict[str, Any]]:
        clauses = []
        params: List[Any] = []
        if active_only:
            clauses.append("s.is_active = 1")
        if department_id is not None:
            clauses.append("s.department_id = ?")
            params.append(department_id)
        if academic_year_id is not None:
            clauses.append("s.academic_year_id = ?")
            params.append(academic_year_id)
        if semester_id is not None:
            clauses.append("s.semester_id = ?")
            params.append(semester_id)
        if section_id is not None:
            clauses.append("s.section_id = ?")
            params.append(section_id)
        if search.strip():
            like = f"%{search.strip()}%"
            clauses.append(
                "(s.full_name LIKE ? OR s.roll_number LIKE ? OR s.student_id LIKE ? OR s.email LIKE ?)"
            )
            params.extend([like, like, like, like])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT
                s.*,
                d.name AS department_name,
                d.code AS department_code,
                ay.name AS academic_year_name,
                sem.name AS semester_name,
                sec.name AS section_name,
                COALESCE(fp.sample_count, 0) AS sample_count,
                COALESCE(fp.is_trained, 0) AS is_trained,
                fp.lbph_label,
                fp.samples_dir
            FROM students s
            JOIN departments d ON d.id = s.department_id
            JOIN academic_years ay ON ay.id = s.academic_year_id
            JOIN semesters sem ON sem.id = s.semester_id
            JOIN sections sec ON sec.id = s.section_id
            LEFT JOIN face_profiles fp ON fp.student_id = s.id
            {where_sql}
            ORDER BY d.name, ay.sort_order, sem.sort_order, sec.name, s.roll_number
        """
        with self.db.get_connection() as conn:
            return _rows_to_dicts(conn.execute(sql, params).fetchall())

    def get_next_lbph_label(self) -> int:
        with self.db.get_connection() as conn:
            row = conn.execute(
                "SELECT COALESCE(MAX(lbph_label), 0) + 1 AS next_label FROM face_profiles"
            ).fetchone()
            return int(row["next_label"])

    def create_student_with_face(
        self,
        student_id: str,
        roll_number: str,
        full_name: str,
        department_id: int,
        academic_year_id: int,
        semester_id: int,
        section_id: int,
        email: str,
        phone: str,
        lbph_label: int,
        sample_count: int,
        samples_dir: str,
        is_trained: bool,
    ) -> int:
        now = self.now_str()
        today = datetime.now().strftime("%Y-%m-%d")
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO students (
                    student_id, roll_number, full_name,
                    department_id, academic_year_id, semester_id, section_id,
                    email, phone, enrollment_date, is_active, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (
                    student_id,
                    roll_number,
                    full_name,
                    department_id,
                    academic_year_id,
                    semester_id,
                    section_id,
                    email,
                    phone,
                    today,
                    now,
                    now,
                ),
            )
            new_student_pk = int(cur.lastrowid)
            conn.execute(
                """
                INSERT INTO face_profiles (
                    student_id, lbph_label, sample_count, samples_dir,
                    is_trained, last_trained_at, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_student_pk,
                    lbph_label,
                    sample_count,
                    samples_dir,
                    1 if is_trained else 0,
                    now if is_trained else None,
                    now,
                    now,
                ),
            )
            return new_student_pk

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
    ) -> None:
        now = self.now_str()
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE students
                SET roll_number = ?, full_name = ?,
                    department_id = ?, academic_year_id = ?, semester_id = ?, section_id = ?,
                    email = ?, phone = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    roll_number,
                    full_name,
                    department_id,
                    academic_year_id,
                    semester_id,
                    section_id,
                    email,
                    phone,
                    now,
                    student_db_id,
                ),
            )

    def set_student_active(self, student_db_id: int, is_active: int) -> None:
        now = self.now_str()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE students SET is_active = ?, updated_at = ? WHERE id = ?",
                (is_active, now, student_db_id),
            )

    def upsert_face_profile(
        self,
        student_db_id: int,
        lbph_label: int,
        sample_count: int,
        samples_dir: str,
        is_trained: bool,
    ) -> None:
        now = self.now_str()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO face_profiles (
                    student_id, lbph_label, sample_count, samples_dir,
                    is_trained, last_trained_at, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(student_id) DO UPDATE SET
                    sample_count = excluded.sample_count,
                    samples_dir = excluded.samples_dir,
                    is_trained = excluded.is_trained,
                    last_trained_at = excluded.last_trained_at,
                    updated_at = excluded.updated_at
                """,
                (
                    student_db_id,
                    lbph_label,
                    sample_count,
                    samples_dir,
                    1 if is_trained else 0,
                    now if is_trained else None,
                    now,
                    now,
                ),
            )

    def mark_all_profiles_trained(self) -> None:
        now = self.now_str()
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE face_profiles
                SET is_trained = 1, last_trained_at = ?, updated_at = ?
                WHERE sample_count > 0
                """,
                (now, now),
            )

    def list_trained_face_profiles(self) -> List[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT fp.*, s.full_name, s.roll_number, s.student_id AS student_code,
                       s.department_id, s.academic_year_id, s.semester_id, s.section_id,
                       s.is_active
                FROM face_profiles fp
                JOIN students s ON s.id = fp.student_id
                WHERE s.is_active = 1 AND fp.sample_count > 0
                ORDER BY fp.lbph_label
                """
            ).fetchall()
            return _rows_to_dicts(rows)

    def get_by_lbph_label(self, lbph_label: int) -> Optional[Dict[str, Any]]:
        with self.db.get_connection() as conn:
            row = conn.execute(
                """
                SELECT s.*, fp.lbph_label
                FROM face_profiles fp
                JOIN students s ON s.id = fp.student_id
                WHERE fp.lbph_label = ? AND s.is_active = 1
                """,
                (lbph_label,),
            ).fetchone()
            return _row_to_dict(row)


class AttendanceRepository(BaseRepository):
    """Data access for attendance sessions, records, register, and reports."""

    def create_session(
        self,
        department_id: int,
        academic_year_id: int,
        semester_id: int,
        section_id: int,
        subject_id: int,
        teacher_id: int,
        session_date: str,
        session_label: str,
        start_time: str,
        is_manual: bool = False,
        manual_reason: str = "",
    ) -> int:
        now = self.now_str()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO attendance_sessions (
                    department_id, academic_year_id, semester_id, section_id,
                    subject_id, teacher_id, session_date, session_label,
                    start_time, status, is_manual, manual_reason, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Active', ?, ?, ?)
                """,
                (
                    department_id,
                    academic_year_id,
                    semester_id,
                    section_id,
                    subject_id,
                    teacher_id,
                    session_date,
                    session_label,
                    start_time,
                    1 if is_manual else 0,
                    manual_reason,
                    now,
                ),
            )
            return int(cur.lastrowid)

    def get_session(self, session_id: int) -> Optional[Dict[str, Any]]:
        sql = """
            SELECT
                ases.*,
                d.name AS department_name,
                ay.name AS academic_year_name,
                sem.name AS semester_name,
                sec.name AS section_name,
                sub.code AS subject_code,
                sub.name AS subject_name,
                u.full_name AS teacher_name
            FROM attendance_sessions ases
            JOIN departments d ON d.id = ases.department_id
            JOIN academic_years ay ON ay.id = ases.academic_year_id
            JOIN semesters sem ON sem.id = ases.semester_id
            JOIN sections sec ON sec.id = ases.section_id
            JOIN subjects sub ON sub.id = ases.subject_id
            JOIN users u ON u.id = ases.teacher_id
            WHERE ases.id = ?
        """
        with self.db.get_connection() as conn:
            return _row_to_dict(conn.execute(sql, (session_id,)).fetchone())

    def mark_student_automatic(
        self,
        session_id: int,
        student_db_id: int,
        confidence_distance: float,
    ) -> bool:
        """Insert a Present record for an active session; returns False if already marked."""
        now = self.now_str()
        with self.db.transaction() as conn:
            sess = conn.execute(
                "SELECT status FROM attendance_sessions WHERE id = ?", (session_id,)
            ).fetchone()
            if not sess or sess["status"] != "Active":
                return False

            existing = conn.execute(
                "SELECT id FROM attendance_records WHERE session_id = ? AND student_id = ?",
                (session_id, student_db_id),
            ).fetchone()
            if existing is not None:
                return False

            conn.execute(
                """
                INSERT INTO attendance_records (
                    session_id, student_id, automatic_status, final_status,
                    marked_at, confidence_distance, is_manual_override,
                    override_reason, updated_by, updated_at
                )
                VALUES (?, ?, 'Present', 'Present', ?, ?, 0, '', NULL, ?)
                """,
                (session_id, student_db_id, now, confidence_distance, now),
            )
            return True

    def get_session_records(self, session_id: int) -> List[Dict[str, Any]]:
        sql = """
            SELECT
                ar.*,
                s.student_id AS student_code,
                s.roll_number,
                s.full_name
            FROM attendance_records ar
            JOIN students s ON s.id = ar.student_id
            WHERE ar.session_id = ?
            ORDER BY s.roll_number
        """
        with self.db.get_connection() as conn:
            return _rows_to_dicts(conn.execute(sql, (session_id,)).fetchall())

    def finalize_session(
        self,
        session_id: int,
        final_rows: List[Dict[str, Any]],
        user_id: int,
        username: str,
        end_time: str,
    ) -> None:
        """Finalize an active session atomically, saving all student statuses and audit logs."""
        now = self.now_str()
        with self.db.transaction() as conn:
            sess = conn.execute(
                "SELECT status FROM attendance_sessions WHERE id = ?", (session_id,)
            ).fetchone()
            if not sess:
                raise ValueError("Attendance session not found.")
            if sess["status"] != "Active":
                raise ValueError("Only active sessions can be finalized.")

            manual_changes = 0
            for item in final_rows:
                stu_id = item["student_db_id"]
                auto_status = item["automatic_status"]
                final_status = item["final_status"]
                override_reason = item.get("override_reason", "").strip()
                is_override = 1 if auto_status != final_status and auto_status != "Pending" else 0
                if item.get("is_manual_override"):
                    is_override = 1
                if is_override:
                    manual_changes += 1

                existing = conn.execute(
                    "SELECT id FROM attendance_records WHERE session_id = ? AND student_id = ?",
                    (session_id, stu_id),
                ).fetchone()

                if existing:
                    conn.execute(
                        """
                        UPDATE attendance_records
                        SET final_status = ?,
                            is_manual_override = ?,
                            override_reason = ?,
                            updated_by = ?,
                            updated_at = ?
                        WHERE session_id = ? AND student_id = ?
                        """,
                        (
                            final_status,
                            is_override,
                            override_reason,
                            user_id,
                            now,
                            session_id,
                            stu_id,
                        ),
                    )
                else:
                    marked_at = now if final_status == "Present" else None
                    conn.execute(
                        """
                        INSERT INTO attendance_records (
                            session_id, student_id, automatic_status, final_status,
                            marked_at, confidence_distance, is_manual_override,
                            override_reason, updated_by, updated_at
                        )
                        VALUES (?, ?, ?, ?, ?, NULL, ?, ?, ?, ?)
                        """,
                        (
                            session_id,
                            stu_id,
                            auto_status,
                            final_status,
                            marked_at,
                            is_override,
                            override_reason,
                            user_id,
                            now,
                        ),
                    )

            conn.execute(
                """
                UPDATE attendance_sessions
                SET status = 'Completed', end_time = ?, finalized_at = ?
                WHERE id = ?
                """,
                (end_time, now, session_id),
            )

            conn.execute(
                """
                INSERT INTO attendance_audit_logs
                (user_id, username, action_type, entity_type, entity_id, details, created_at)
                VALUES (?, ?, 'FINALIZE_SESSION', 'attendance_session', ?, ?, ?)
                """,
                (
                    user_id,
                    username,
                    session_id,
                    f"Session finalized with {len(final_rows)} records ({manual_changes} manual changes).",
                    now,
                ),
            )

    def cancel_session(self, session_id: int, user_id: int, username: str) -> None:
        now = self.now_str()
        end_time = datetime.now().strftime("%H:%M:%S")
        with self.db.transaction() as conn:
            conn.execute(
                """
                UPDATE attendance_sessions
                SET status = 'Cancelled', end_time = ?
                WHERE id = ? AND status = 'Active'
                """,
                (end_time, session_id),
            )
            conn.execute(
                """
                INSERT INTO attendance_audit_logs
                (user_id, username, action_type, entity_type, entity_id, details, created_at)
                VALUES (?, ?, 'CANCEL_SESSION', 'attendance_session', ?, 'Session cancelled before finalization.', ?)
                """,
                (user_id, username, session_id, now),
            )

    def correct_completed_record(
        self,
        session_id: int,
        student_db_id: int,
        new_status: str,
        reason: str,
        user_id: int,
        username: str,
    ) -> None:
        """Authorized correction of a completed session record with mandatory audit log."""
        now = self.now_str()
        with self.db.transaction() as conn:
            sess = conn.execute(
                "SELECT status FROM attendance_sessions WHERE id = ?", (session_id,)
            ).fetchone()
            if not sess or sess["status"] != "Completed":
                raise ValueError("Only completed sessions can be corrected via audit override.")

            rec = conn.execute(
                "SELECT final_status FROM attendance_records WHERE session_id = ? AND student_id = ?",
                (session_id, student_db_id),
            ).fetchone()
            if not rec:
                raise ValueError("Attendance record not found for student in this session.")

            old_status = rec["final_status"]
            conn.execute(
                """
                UPDATE attendance_records
                SET final_status = ?, is_manual_override = 1, override_reason = ?,
                    updated_by = ?, updated_at = ?
                WHERE session_id = ? AND student_id = ?
                """,
                (new_status, reason, user_id, now, session_id, student_db_id),
            )
            conn.execute(
                """
                INSERT INTO attendance_audit_logs
                (user_id, username, action_type, entity_type, entity_id, details, created_at)
                VALUES (?, ?, 'CORRECT_ATTENDANCE', 'attendance_record', ?, ?, ?)
                """,
                (
                    user_id,
                    username,
                    session_id,
                    f"Student #{student_db_id} changed {old_status} -> {new_status}. Reason: {reason}",
                    now,
                ),
            )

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
        clauses = []
        params: List[Any] = []
        if department_id is not None:
            clauses.append("ases.department_id = ?")
            params.append(department_id)
        if academic_year_id is not None:
            clauses.append("ases.academic_year_id = ?")
            params.append(academic_year_id)
        if semester_id is not None:
            clauses.append("ases.semester_id = ?")
            params.append(semester_id)
        if section_id is not None:
            clauses.append("ases.section_id = ?")
            params.append(section_id)
        if subject_id is not None:
            clauses.append("ases.subject_id = ?")
            params.append(subject_id)
        if date_from:
            clauses.append("ases.session_date >= ?")
            params.append(date_from)
        if date_to:
            clauses.append("ases.session_date <= ?")
            params.append(date_to)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"""
            SELECT
                ases.*,
                d.name AS department_name,
                ay.name AS academic_year_name,
                sem.name AS semester_name,
                sec.name AS section_name,
                sub.code AS subject_code,
                sub.name AS subject_name,
                u.full_name AS teacher_name,
                COUNT(ar.id) AS total_students,
                SUM(CASE WHEN ar.final_status = 'Present' THEN 1 ELSE 0 END) AS present_count,
                SUM(CASE WHEN ar.final_status = 'Absent' THEN 1 ELSE 0 END) AS absent_count
            FROM attendance_sessions ases
            JOIN departments d ON d.id = ases.department_id
            JOIN academic_years ay ON ay.id = ases.academic_year_id
            JOIN semesters sem ON sem.id = ases.semester_id
            JOIN sections sec ON sec.id = ases.section_id
            JOIN subjects sub ON sub.id = ases.subject_id
            JOIN users u ON u.id = ases.teacher_id
            LEFT JOIN attendance_records ar ON ar.session_id = ases.id
            {where_sql}
            GROUP BY ases.id
            ORDER BY ases.session_date DESC, ases.start_time DESC, ases.id DESC
        """
        with self.db.get_connection() as conn:
            return _rows_to_dicts(conn.execute(sql, params).fetchall())

    def get_dashboard_stats(
        self,
        department_id: Optional[int],
        academic_year_id: Optional[int],
        semester_id: Optional[int],
        section_id: Optional[int],
        today_date: str,
    ) -> Dict[str, Any]:
        """Compute live dashboard statistics from SQLite for the selected academic context."""
        with self.db.get_connection() as conn:
            if None in (department_id, academic_year_id, semester_id, section_id):
                return {
                    "total_students": 0,
                    "total_subjects": 0,
                    "total_classes": 0,
                    "present_today": 0,
                    "absent_today": 0,
                    "overall_percentage": 0.0,
                }

            total_students = conn.execute(
                """
                SELECT COUNT(*) FROM students
                WHERE department_id = ? AND academic_year_id = ?
                  AND semester_id = ? AND section_id = ? AND is_active = 1
                """,
                (department_id, academic_year_id, semester_id, section_id),
            ).fetchone()[0]

            total_subjects = conn.execute(
                """
                SELECT COUNT(*) FROM subject_assignments sa
                JOIN subjects sub ON sub.id = sa.subject_id
                WHERE sa.department_id = ? AND sa.academic_year_id = ?
                  AND sa.semester_id = ? AND sa.is_active = 1 AND sub.is_active = 1
                """,
                (department_id, academic_year_id, semester_id),
            ).fetchone()[0]

            total_classes = conn.execute(
                """
                SELECT COUNT(*) FROM attendance_sessions
                WHERE department_id = ? AND academic_year_id = ?
                  AND semester_id = ? AND section_id = ? AND status = 'Completed'
                """,
                (department_id, academic_year_id, semester_id, section_id),
            ).fetchone()[0]

            today_row = conn.execute(
                """
                SELECT
                    COALESCE(SUM(CASE WHEN ar.final_status = 'Present' THEN 1 ELSE 0 END), 0) AS present_today,
                    COALESCE(SUM(CASE WHEN ar.final_status = 'Absent' THEN 1 ELSE 0 END), 0) AS absent_today
                FROM attendance_records ar
                JOIN attendance_sessions ases ON ases.id = ar.session_id
                WHERE ases.department_id = ? AND ases.academic_year_id = ?
                  AND ases.semester_id = ? AND ases.section_id = ?
                  AND ases.status = 'Completed' AND ases.session_date = ?
                """,
                (department_id, academic_year_id, semester_id, section_id, today_date),
            ).fetchone()

            overall_row = conn.execute(
                """
                SELECT
                    COUNT(ar.id) AS total_marks,
                    COALESCE(SUM(CASE WHEN ar.final_status = 'Present' THEN 1 ELSE 0 END), 0) AS present_marks
                FROM attendance_records ar
                JOIN attendance_sessions ases ON ases.id = ar.session_id
                JOIN students s ON s.id = ar.student_id
                WHERE ases.department_id = ? AND ases.academic_year_id = ?
                  AND ases.semester_id = ? AND ases.section_id = ?
                  AND ases.status = 'Completed' AND s.is_active = 1
                """,
                (department_id, academic_year_id, semester_id, section_id),
            ).fetchone()

            total_marks = overall_row["total_marks"] or 0
            present_marks = overall_row["present_marks"] or 0
            overall_pct = round((present_marks / total_marks) * 100.0, 2) if total_marks > 0 else 0.0

            return {
                "total_students": int(total_students),
                "total_subjects": int(total_subjects),
                "total_classes": int(total_classes),
                "present_today": int(today_row["present_today"]),
                "absent_today": int(today_row["absent_today"]),
                "overall_percentage": overall_pct,
            }

    def get_class_register(
        self,
        department_id: int,
        academic_year_id: int,
        semester_id: int,
        section_id: int,
        search: str = "",
    ) -> List[Dict[str, Any]]:
        """Return all active students in the class with aggregated Completed-session attendance."""
        clauses = [
            "s.department_id = ?",
            "s.academic_year_id = ?",
            "s.semester_id = ?",
            "s.section_id = ?",
            "s.is_active = 1",
        ]
        params: List[Any] = [department_id, academic_year_id, semester_id, section_id]
        if search.strip():
            like = f"%{search.strip()}%"
            clauses.append("(s.full_name LIKE ? OR s.roll_number LIKE ? OR s.student_id LIKE ?)")
            params.extend([like, like, like])

        where_sql = " AND ".join(clauses)
        sql = f"""
            SELECT
                s.id AS student_db_id,
                s.student_id,
                s.roll_number,
                s.full_name,
                d.name AS department_name,
                ay.name AS academic_year_name,
                sem.name AS semester_name,
                sec.name AS section_name,
                COUNT(CASE WHEN ases.status = 'Completed' THEN ar.id END) AS total_classes,
                COALESCE(SUM(CASE WHEN ases.status = 'Completed' AND ar.final_status = 'Present' THEN 1 ELSE 0 END), 0) AS present_count,
                COALESCE(SUM(CASE WHEN ases.status = 'Completed' AND ar.final_status = 'Absent' THEN 1 ELSE 0 END), 0) AS absent_count
            FROM students s
            JOIN departments d ON d.id = s.department_id
            JOIN academic_years ay ON ay.id = s.academic_year_id
            JOIN semesters sem ON sem.id = s.semester_id
            JOIN sections sec ON sec.id = s.section_id
            LEFT JOIN attendance_records ar ON ar.student_id = s.id
            LEFT JOIN attendance_sessions ases ON ases.id = ar.session_id
            WHERE {where_sql}
            GROUP BY s.id
            ORDER BY s.roll_number
        """
        with self.db.get_connection() as conn:
            rows = _rows_to_dicts(conn.execute(sql, params).fetchall())
            for r in rows:
                total = r["total_classes"] or 0
                present = r["present_count"] or 0
                r["attendance_percentage"] = round((present / total) * 100.0, 2) if total > 0 else None
            return rows

    def get_student_subject_summary(self, student_db_id: int) -> List[Dict[str, Any]]:
        """Subject-wise attendance summary for a single student across Completed sessions."""
        sql = """
            SELECT
                sub.id AS subject_id,
                sub.code AS subject_code,
                sub.name AS subject_name,
                COUNT(ar.id) AS total_classes,
                COALESCE(SUM(CASE WHEN ar.final_status = 'Present' THEN 1 ELSE 0 END), 0) AS present_count,
                COALESCE(SUM(CASE WHEN ar.final_status = 'Absent' THEN 1 ELSE 0 END), 0) AS absent_count
            FROM students s
            JOIN subject_assignments sa
                ON sa.department_id = s.department_id
               AND sa.academic_year_id = s.academic_year_id
               AND sa.semester_id = s.semester_id
               AND sa.is_active = 1
            JOIN subjects sub ON sub.id = sa.subject_id AND sub.is_active = 1
            LEFT JOIN attendance_sessions ases
                ON ases.subject_id = sub.id
               AND ases.department_id = s.department_id
               AND ases.academic_year_id = s.academic_year_id
               AND ases.semester_id = s.semester_id
               AND ases.section_id = s.section_id
               AND ases.status = 'Completed'
            LEFT JOIN attendance_records ar
                ON ar.session_id = ases.id
               AND ar.student_id = s.id
            WHERE s.id = ?
            GROUP BY sub.id
            ORDER BY sub.name
        """
        with self.db.get_connection() as conn:
            rows = _rows_to_dicts(conn.execute(sql, (student_db_id,)).fetchall())
            for r in rows:
                total = r["total_classes"] or 0
                present = r["present_count"] or 0
                r["attendance_percentage"] = round((present / total) * 100.0, 2) if total > 0 else None
            return rows

    def get_student_date_history(self, student_db_id: int) -> List[Dict[str, Any]]:
        """Date-wise attendance history for a student across Completed sessions."""
        sql = """
            SELECT
                ases.id AS session_id,
                ases.session_date,
                ases.session_label,
                ases.start_time,
                sub.code AS subject_code,
                sub.name AS subject_name,
                ar.final_status,
                ar.automatic_status,
                ar.is_manual_override,
                ar.override_reason
            FROM attendance_records ar
            JOIN attendance_sessions ases ON ases.id = ar.session_id
            JOIN subjects sub ON sub.id = ases.subject_id
            WHERE ar.student_id = ? AND ases.status = 'Completed'
            ORDER BY ases.session_date DESC, ases.start_time DESC
        """
        with self.db.get_connection() as conn:
            return _rows_to_dicts(conn.execute(sql, (student_db_id,)).fetchall())

    def get_subject_wise_defaulters(
        self,
        department_id: Optional[int] = None,
        academic_year_id: Optional[int] = None,
        semester_id: Optional[int] = None,
        section_id: Optional[int] = None,
        subject_id: Optional[int] = None,
        threshold: float = 75.0,
    ) -> List[Dict[str, Any]]:
        """Calculate subject-wise attendance and classify Eligible / Defaulter / Not Applicable."""
        clauses = ["s.is_active = 1", "sa.is_active = 1", "sub.is_active = 1"]
        params: List[Any] = []
        if department_id is not None:
            clauses.append("s.department_id = ?")
            params.append(department_id)
        if academic_year_id is not None:
            clauses.append("s.academic_year_id = ?")
            params.append(academic_year_id)
        if semester_id is not None:
            clauses.append("s.semester_id = ?")
            params.append(semester_id)
        if section_id is not None:
            clauses.append("s.section_id = ?")
            params.append(section_id)
        if subject_id is not None:
            clauses.append("sub.id = ?")
            params.append(subject_id)

        where_sql = " AND ".join(clauses)
        sql = f"""
            SELECT
                s.id AS student_db_id,
                s.student_id,
                s.roll_number,
                s.full_name,
                d.name AS department_name,
                ay.name AS academic_year_name,
                sem.name AS semester_name,
                sec.name AS section_name,
                sub.id AS subject_id,
                sub.code AS subject_code,
                sub.name AS subject_name,
                COUNT(ar.id) AS total_classes,
                COALESCE(SUM(CASE WHEN ar.final_status = 'Present' THEN 1 ELSE 0 END), 0) AS present_count,
                COALESCE(SUM(CASE WHEN ar.final_status = 'Absent' THEN 1 ELSE 0 END), 0) AS absent_count
            FROM students s
            JOIN departments d ON d.id = s.department_id
            JOIN academic_years ay ON ay.id = s.academic_year_id
            JOIN semesters sem ON sem.id = s.semester_id
            JOIN sections sec ON sec.id = s.section_id
            JOIN subject_assignments sa
                ON sa.department_id = s.department_id
               AND sa.academic_year_id = s.academic_year_id
               AND sa.semester_id = s.semester_id
            JOIN subjects sub ON sub.id = sa.subject_id
            LEFT JOIN attendance_sessions ases
                ON ases.subject_id = sub.id
               AND ases.department_id = s.department_id
               AND ases.academic_year_id = s.academic_year_id
               AND ases.semester_id = s.semester_id
               AND ases.section_id = s.section_id
               AND ases.status = 'Completed'
            LEFT JOIN attendance_records ar
                ON ar.session_id = ases.id
               AND ar.student_id = s.id
            WHERE {where_sql}
            GROUP BY s.id, sub.id
            ORDER BY s.roll_number, sub.name
        """
        with self.db.get_connection() as conn:
            rows = _rows_to_dicts(conn.execute(sql, params).fetchall())
            for r in rows:
                total = r["total_classes"] or 0
                present = r["present_count"] or 0
                if total == 0:
                    r["attendance_percentage"] = None
                    r["status"] = "Not Applicable"
                else:
                    pct = round((present / total) * 100.0, 2)
                    r["attendance_percentage"] = pct
                    r["status"] = "Eligible" if pct >= threshold else "Defaulter"
            return rows
