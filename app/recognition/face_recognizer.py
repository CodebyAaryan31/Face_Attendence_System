"""LBPH face recognizer engine and threaded live attendance scanner worker."""

from collections import deque
import time
from typing import Dict, Optional, Tuple

import cv2
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from app.config import LBPH_MODEL_PATH
from app.recognition.camera import CameraManager
from app.recognition.face_capture import bgr_to_qimage
from app.recognition.face_detector import FaceDetector
from app.utils.logger import get_logger

logger = get_logger("face_recognizer")


class LBPHRecognizerEngine:
    """Loads the trained LBPH model and predicts student labels with distance checks."""

    def __init__(self, distance_threshold: float = 65.0) -> None:
        self.distance_threshold = distance_threshold
        self.recognizer = cv2.face.LBPHFaceRecognizer_create()
        self.is_loaded = False

    def load(self) -> None:
        if not LBPH_MODEL_PATH.exists():
            raise FileNotFoundError(
                "No trained face recognition model found. Enroll at least one student first."
            )
        self.recognizer.read(str(LBPH_MODEL_PATH))
        self.is_loaded = True

    def predict(self, preprocessed_face) -> Tuple[Optional[int], float]:
        """Return (lbph_label, distance) if within threshold, else (None, distance)."""
        if not self.is_loaded:
            raise RuntimeError("LBPH model is not loaded.")
        label, distance = self.recognizer.predict(preprocessed_face)
        if float(distance) <= self.distance_threshold:
            return int(label), float(distance)
        return None, float(distance)


class AttendanceScannerWorker(QThread):
    """Background worker for live camera attendance recognition with frame stabilization."""

    frame_ready = Signal(QImage)
    status_changed = Signal(str)
    student_recognized = Signal(int, float)  # (lbph_label, distance)
    error_occurred = Signal(str)

    def __init__(
        self,
        camera_index: int = 0,
        distance_threshold: float = 65.0,
        consecutive_frames: int = 4,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.camera_index = camera_index
        self.distance_threshold = distance_threshold
        self.consecutive_frames = max(2, consecutive_frames)
        self._running = True
        self._paused = False
        self._label_names: Dict[int, str] = {}

    def set_known_labels(self, label_names: Dict[int, str]) -> None:
        """Optional map of lbph_label -> display name for bounding-box overlay."""
        self._label_names = dict(label_names)

    def set_paused(self, paused: bool) -> None:
        self._paused = paused

    def stop(self) -> None:
        self._running = False

    def run(self) -> None:
        camera = CameraManager(self.camera_index)
        try:
            detector = FaceDetector()
            engine = LBPHRecognizerEngine(distance_threshold=self.distance_threshold)
            engine.load()
            camera.open()
            self.status_changed.emit("Camera Active — Scanning for students...")

            recent_labels: deque = deque(maxlen=self.consecutive_frames)
            last_emitted: Dict[int, float] = {}

            while self._running:
                ok, frame = camera.read_frame()
                if not ok or frame is None:
                    self.status_changed.emit("Waiting for camera frame...")
                    time.sleep(0.05)
                    continue

                display = frame.copy()
                if self._paused:
                    cv2.putText(
                        display,
                        "SCANNER PAUSED",
                        (16, 36),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.8,
                        (0, 140, 255),
                        2,
                    )
                    self.frame_ready.emit(bgr_to_qimage(display))
                    time.sleep(0.08)
                    continue

                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                boxes = detector.detect_faces(gray)

                if not boxes:
                    recent_labels.clear()
                    self.status_changed.emit("Scanning — No face in frame")
                else:
                    # Evaluate the primary (largest) face
                    box = boxes[0]
                    x, y, w, h = box
                    is_good, quality_msg = detector.assess_quality(gray, box)

                    if not is_good:
                        recent_labels.clear()
                        cv2.rectangle(display, (x, y), (x + w, y + h), (0, 140, 255), 2)
                        self.status_changed.emit(f"Face detected — {quality_msg}")
                    else:
                        face_roi = detector.preprocess_face(gray, box)
                        label, dist = engine.predict(face_roi)

                        if label is None:
                            recent_labels.clear()
                            cv2.rectangle(display, (x, y), (x + w, y + h), (0, 0, 220), 2)
                            cv2.putText(
                                display,
                                f"Unknown (dist: {dist:.1f})",
                                (x, max(20, y - 8)),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                0.55,
                                (0, 0, 220),
                                2,
                            )
                            self.status_changed.emit(
                                f"Unknown face rejected (LBPH distance: {dist:.1f})"
                            )
                        else:
                            recent_labels.append(label)
                            name_hint = self._label_names.get(label, f"ID {label}")
                            stabilized = (
                                len(recent_labels) == self.consecutive_frames
                                and all(lbl == label for lbl in recent_labels)
                            )
                            color = (34, 153, 84) if stabilized else (210, 110, 25)
                            cv2.rectangle(display, (x, y), (x + w, y + h), color, 2)
                            cv2.putText(
                                display,
                                f"{name_hint} (dist: {dist:.1f})",
                                (x, max(20, y - 8)),
                                cv2.FONT_HERSHEY_SIMPLEX,
                                0.58,
                                color,
                                2,
                            )

                            if stabilized:
                                now_ts = time.time()
                                if now_ts - last_emitted.get(label, 0.0) >= 3.0:
                                    last_emitted[label] = now_ts
                                    self.student_recognized.emit(label, dist)
                                self.status_changed.emit(
                                    f"Recognized: {name_hint} (distance {dist:.1f})"
                                )
                            else:
                                self.status_changed.emit(
                                    f"Verifying {name_hint} ({len(recent_labels)}/{self.consecutive_frames})..."
                                )

                self.frame_ready.emit(bgr_to_qimage(display))
                time.sleep(0.025)
        except Exception as exc:
            logger.exception("Attendance scanner error: %s", exc)
            self.error_occurred.emit(str(exc))
        finally:
            camera.release()
