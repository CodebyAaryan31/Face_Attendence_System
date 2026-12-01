"""Application configuration and directory management."""

from pathlib import Path

APP_NAME = "SMART ATTENDANCE SYSTEM"
APP_VERSION = "1.0.0"

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "attendance.db"
FACE_DATA_DIR = DATA_DIR / "face_data"
TRAINED_MODELS_DIR = DATA_DIR / "trained_models"
LBPH_MODEL_PATH = TRAINED_MODELS_DIR / "lbph_model.yml"
LBPH_LABELS_PATH = TRAINED_MODELS_DIR / "label_map.json"
BACKUPS_DIR = DATA_DIR / "backups"
EXPORTS_DIR = DATA_DIR / "exports"
LOGS_DIR = DATA_DIR / "logs"

DEFAULT_SETTINGS = {
    "college_name": "Institute of Engineering & Technology",
    "attendance_threshold": "75.0",
    "camera_index": "0",
    "lbph_threshold": "65.0",
    "consecutive_frames": "4",
    "samples_per_student": "25",
}


def ensure_directories() -> None:
    """Create required local data and log directories if they do not exist."""
    for directory in (
        DATA_DIR,
        FACE_DATA_DIR,
        TRAINED_MODELS_DIR,
        BACKUPS_DIR,
        EXPORTS_DIR,
        LOGS_DIR,
    ):
        directory.mkdir(parents=True, exist_ok=True)
