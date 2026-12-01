"""Automated tests for SQLite schema, authentication, academic structure, and backup/restore."""

from pathlib import Path
import pytest

from app.core.academic_service import AcademicService
from app.core.authentication import AuthenticationService
from app.database.db_manager import DatabaseManager
from app.utils.backup import create_backup, restore_backup


@pytest.fixture
def db(tmp_path: Path) -> DatabaseManager:
    manager = DatabaseManager(tmp_path / "test_attendance.db")
    manager.initialize()
    return manager


def test_admin_and_teacher_login(db: DatabaseManager) -> None:
    auth = AuthenticationService(db)
    admin = auth.authenticate("admin", "admin123")
    assert admin["role"] == "Admin"
    assert "password_hash" not in admin

    teacher = auth.authenticate("teacher", "teacher123")
    assert teacher["role"] == "Teacher"

    with pytest.raises(ValueError):
        auth.authenticate("admin", "wrong_password")


def test_academic_structure_and_duplicate_subject_assignment(db: DatabaseManager) -> None:
    auth = AuthenticationService(db)
    admin = auth.authenticate("admin", "admin123")
    academic = AcademicService(db)

    dept_id = academic.create_department("Artificial Intelligence", "AI", admin)
    years = academic.list_academic_years()
    sems = academic.list_semesters(years[1]["id"])
    sub_id = academic.create_subject("AI301", "Machine Learning", admin)

    academic.assign_subject(sub_id, dept_id, years[1]["id"], sems[0]["id"], admin)
    assigned = academic.list_subject_assignments(dept_id, years[1]["id"], sems[0]["id"])
    assert len(assigned) == 1
    assert assigned[0]["subject_code"] == "AI301"

    with pytest.raises(ValueError):
        academic.assign_subject(sub_id, dept_id, years[1]["id"], sems[0]["id"], admin)


def test_backup_and_restore(tmp_path: Path, db: DatabaseManager) -> None:
    face_dir = tmp_path / "face_data"
    model_dir = tmp_path / "trained_models"
    backup_dir = tmp_path / "backups"
    face_dir.mkdir()
    model_dir.mkdir()
    (face_dir / "sample.png").write_bytes(b"fake-png-bytes")
    (model_dir / "lbph_model.yml").write_text("model-data", encoding="utf-8")

    archive = create_backup(backup_dir, db.db_path, face_dir, model_dir)
    assert archive.exists()

    # Wipe and restore
    (face_dir / "sample.png").unlink()
    restore_backup(archive, db.db_path, face_dir, model_dir)
    assert (face_dir / "sample.png").read_bytes() == b"fake-png-bytes"
    assert (model_dir / "lbph_model.yml").read_text(encoding="utf-8") == "model-data"
