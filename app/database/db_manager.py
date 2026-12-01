"""SQLite database connection, transaction, and initialization manager."""

from contextlib import contextmanager
from datetime import datetime
import hashlib
import os
from pathlib import Path
import sqlite3
from typing import Iterator, Optional

from app.config import DB_PATH, DEFAULT_SETTINGS, ensure_directories
from app.database.schema import SCHEMA_SQL
from app.utils.logger import get_logger

logger = get_logger("database")


def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random salt."""
    if salt is None:
        salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"{salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash."""
    try:
        salt_hex, hash_hex = stored_hash.split("$", 1)
        salt = bytes.fromhex(salt_hex)
        expected = hash_password(password, salt).split("$", 1)[1]
        return hashlib.sha256(expected.encode()).digest() == hashlib.sha256(hash_hex.encode()).digest()
    except Exception:
        return False


class DatabaseManager:
    """Manages SQLite connections, transactions, schema creation, and seeding."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def get_connection(self) -> sqlite3.Connection:
        """Create a new SQLite connection with foreign keys and Row factory enabled."""
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Context manager providing an atomic SQLite transaction."""
        conn = self.get_connection()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        """Create schema tables, indexes, and seed essential reference data."""
        ensure_directories()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        with self.transaction() as conn:
            conn.executescript(SCHEMA_SQL)
            self._seed_defaults(conn, now)

        logger.info("Database initialized at %s", self.db_path)

    def _seed_defaults(self, conn: sqlite3.Connection, now: str) -> None:
        """Seed initial admin/teacher accounts, academic structure, and settings if empty."""
        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if user_count == 0:
            conn.execute(
                """
                INSERT INTO users (username, password_hash, full_name, role, is_active, created_at)
                VALUES (?, ?, ?, ?, 1, ?)
                """,
                ("admin", hash_password("admin123"), "System Administrator", "Admin", now),
            )
            conn.execute(
                """
                INSERT INTO users (username, password_hash, full_name, role, is_active, created_at)
                VALUES (?, ?, ?, ?, 1, ?)
                """,
                ("teacher", hash_password("teacher123"), "Faculty Member", "Teacher", now),
            )

        dept_count = conn.execute("SELECT COUNT(*) FROM departments").fetchone()[0]
        if dept_count == 0:
            departments = [
                ("Computer Science", "CS"),
                ("Information Technology", "IT"),
                ("Electronics & Communication", "ECE"),
                ("Mechanical Engineering", "ME"),
            ]
            for name, code in departments:
                conn.execute(
                    "INSERT INTO departments (name, code, is_active, created_at) VALUES (?, ?, 1, ?)",
                    (name, code, now),
                )

        year_count = conn.execute("SELECT COUNT(*) FROM academic_years").fetchone()[0]
        if year_count == 0:
            years = [
                ("1st Year", 1),
                ("2nd Year", 2),
                ("3rd Year", 3),
                ("4th Year", 4),
            ]
            for name, order in years:
                conn.execute(
                    "INSERT INTO academic_years (name, sort_order) VALUES (?, ?)",
                    (name, order),
                )

        sem_count = conn.execute("SELECT COUNT(*) FROM semesters").fetchone()[0]
        if sem_count == 0:
            year_rows = conn.execute(
                "SELECT id, sort_order FROM academic_years ORDER BY sort_order"
            ).fetchall()
            year_map = {row["sort_order"]: row["id"] for row in year_rows}
            semesters = [
                ("1st Semester", year_map[1], 1),
                ("2nd Semester", year_map[1], 2),
                ("3rd Semester", year_map[2], 3),
                ("4th Semester", year_map[2], 4),
                ("5th Semester", year_map[3], 5),
                ("6th Semester", year_map[3], 6),
                ("7th Semester", year_map[4], 7),
                ("8th Semester", year_map[4], 8),
            ]
            for name, year_id, order in semesters:
                conn.execute(
                    "INSERT INTO semesters (name, academic_year_id, sort_order) VALUES (?, ?, ?)",
                    (name, year_id, order),
                )

        sec_count = conn.execute("SELECT COUNT(*) FROM sections").fetchone()[0]
        if sec_count == 0:
            for sec in ("A", "B", "C"):
                conn.execute("INSERT INTO sections (name) VALUES (?)", (sec,))

        for key, value in DEFAULT_SETTINGS.items():
            conn.execute(
                """
                INSERT OR IGNORE INTO application_settings (key, value, updated_at)
                VALUES (?, ?, ?)
                """,
                (key, value, now),
            )
