"""Backup and restore utilities for SQLite database and local biometric data."""

from datetime import datetime
from pathlib import Path
import shutil
import sqlite3
import tempfile
import zipfile

from app.config import BACKUPS_DIR, DB_PATH, FACE_DATA_DIR, TRAINED_MODELS_DIR


def create_backup(
    destination_dir: Path = BACKUPS_DIR,
    db_path: Path = DB_PATH,
    face_data_dir: Path = FACE_DATA_DIR,
    trained_models_dir: Path = TRAINED_MODELS_DIR,
) -> Path:
    """Create a zip backup containing a consistent SQLite snapshot and biometric files."""
    destination_dir = Path(destination_dir)
    destination_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    archive_path = destination_dir / f"smart_attendance_backup_{timestamp}.zip"

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_db = Path(tmp_dir) / "attendance.db"
        if db_path.exists():
            src_conn = sqlite3.connect(str(db_path))
            dst_conn = sqlite3.connect(str(tmp_db))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
                src_conn.close()

        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            if tmp_db.exists():
                zf.write(tmp_db, arcname="attendance.db")

            for folder_name, folder_path in (
                ("face_data", face_data_dir),
                ("trained_models", trained_models_dir),
            ):
                if folder_path.exists():
                    for file_path in folder_path.rglob("*"):
                        if file_path.is_file():
                            rel = file_path.relative_to(folder_path)
                            zf.write(file_path, arcname=f"{folder_name}/{rel.as_posix()}")

    return archive_path


def restore_backup(
    archive_path: Path,
    db_path: Path = DB_PATH,
    face_data_dir: Path = FACE_DATA_DIR,
    trained_models_dir: Path = TRAINED_MODELS_DIR,
) -> None:
    """Validate and restore SQLite database and biometric directories from a zip backup."""
    archive_path = Path(archive_path)
    if not archive_path.exists() or not zipfile.is_zipfile(archive_path):
        raise ValueError("Selected file is not a valid backup archive.")

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_root = Path(tmp_dir)
        with zipfile.ZipFile(archive_path, "r") as zf:
            names = zf.namelist()
            if "attendance.db" not in names:
                raise ValueError("Backup archive does not contain attendance.db.")
            zf.extractall(tmp_root)

        extracted_db = tmp_root / "attendance.db"
        # Basic SQLite integrity check before overwriting live DB
        check_conn = sqlite3.connect(str(extracted_db))
        try:
            res = check_conn.execute("PRAGMA integrity_check;").fetchone()
            if not res or res[0] != "ok":
                raise ValueError("Backup database failed integrity check.")
        finally:
            check_conn.close()

        # Remove WAL/SHM sidecar files if present before replacing DB
        for suffix in ("-wal", "-shm"):
            sidecar = Path(f"{db_path}{suffix}")
            if sidecar.exists():
                sidecar.unlink()

        db_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(extracted_db, db_path)

        for folder_name, target_dir in (
            ("face_data", face_data_dir),
            ("trained_models", trained_models_dir),
        ):
            extracted_folder = tmp_root / folder_name
            if target_dir.exists():
                shutil.rmtree(target_dir)
            target_dir.mkdir(parents=True, exist_ok=True)
            if extracted_folder.exists():
                shutil.copytree(extracted_folder, target_dir, dirs_exist_ok=True)
