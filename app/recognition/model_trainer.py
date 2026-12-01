"""LBPH face recognition model trainer using local face sample directories."""

import json
from pathlib import Path
from typing import Dict, List, Tuple

import cv2
import numpy as np

from app.config import LBPH_LABELS_PATH, LBPH_MODEL_PATH, TRAINED_MODELS_DIR
from app.database.db_manager import DatabaseManager
from app.database.repositories import StudentRepository
from app.utils.logger import get_logger

logger = get_logger("model_trainer")


class LBPHModelTrainer:
    """Trains and persists the OpenCV LBPHFaceRecognizer model from local face samples."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.student_repo = StudentRepository(db)

    def train(self) -> Tuple[int, int]:
        """Train LBPH model on all active students with saved face samples.

        Returns (num_students_trained, total_samples_used).
        """
        profiles = self.student_repo.list_trained_face_profiles()
        faces: List[np.ndarray] = []
        labels: List[int] = []
        label_map: Dict[str, Dict[str, str]] = {}
        trained_students = 0

        for prof in profiles:
            samples_dir = Path(prof["samples_dir"])
            if not samples_dir.exists():
                continue
            image_paths = sorted(samples_dir.glob("*.png"))
            if not image_paths:
                continue

            student_samples = 0
            for img_path in image_paths:
                img = cv2.imread(str(img_path), cv2.IMREAD_GRAYSCALE)
                if img is None:
                    continue
                if img.shape != (200, 200):
                    img = cv2.resize(img, (200, 200), interpolation=cv2.INTER_AREA)
                faces.append(img)
                labels.append(int(prof["lbph_label"]))
                student_samples += 1

            if student_samples > 0:
                trained_students += 1
                label_map[str(prof["lbph_label"])] = {
                    "student_db_id": str(prof["student_id"]),
                    "student_code": prof["student_code"],
                    "roll_number": prof["roll_number"],
                    "full_name": prof["full_name"],
                }

        if not faces:
            raise ValueError("No usable face samples found to train the recognition model.")

        recognizer = cv2.face.LBPHFaceRecognizer_create(
            radius=1, neighbors=8, grid_x=8, grid_y=8
        )
        recognizer.train(faces, np.array(labels, dtype=np.int32))

        TRAINED_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        recognizer.write(str(LBPH_MODEL_PATH))
        LBPH_LABELS_PATH.write_text(json.dumps(label_map, indent=2), encoding="utf-8")

        self.student_repo.mark_all_profiles_trained()
        logger.info(
            "LBPH model trained: %d students, %d total samples",
            trained_students,
            len(faces),
        )
        return trained_students, len(faces)
