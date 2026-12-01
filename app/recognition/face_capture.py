"""Threaded face sample capture worker for student enrollment and re-enrollment."""

from pathlib import Path
import shutil
import time

import cv2
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from app.config import FACE_DATA_DIR
from app.recognition.camera import CameraManager
from app.recognition.face_detector import FaceDetector
from app.utils.logger import get_logger

logger = get_logger("face_capture")


def bgr_to_qimage(frame) -> QImage:
    """Convert an OpenCV BGR frame to a Qt QImage."""
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    h, w, ch = rgb.shape
    bytes_per_line = ch * w
    return QImage(rgb.data, w, h, bytes_per_line, QImage.Format.Format_RGB888).copy()


class FaceCaptureWorker(QThread):
    """Background QThread that captures quality-checked face samples for enrollment."""

    frame_ready = Signal(QImage)
    status_changed = Signal(str, str)  # (camera_status, face_status)
    progress_updated = Signal(int, int)  # (captured_count, target_count)
    capture_completed = Signal(int, str)  # (captured_count, samples_dir)
    error_occurred = Signal(str)

    def __init__(
        self,
        lbph_label: int,
        camera_index: int = 0,
        target_samples: int = 25,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.lbph_label = lbph_label
        self.camera_index = camera_index
        self.target_samples = max(20, min(30, target_samples))
        self._running = True

    def stop(self) -> None:
        """Request the worker loop to stop cleanly."""
        self._running = False

    def run(self) -> None:
        camera = CameraManager(self.camera_index)
        samples_dir = FACE_DATA_DIR / f"student_{self.lbph_label}"
        temp_dir = FACE_DATA_DIR / f"_tmp_student_{self.lbph_label}"

        try:
            detector = FaceDetector()
            camera.open()
            self.status_changed.emit("Camera Connected", "Align your face in the frame")

            if temp_dir.exists():
                shutil.rmtree(temp_dir)
            temp_dir.mkdir(parents=True, exist_ok=True)

            captured = 0
            last_capture_ts = 0.0

            while self._running and captured < self.target_samples:
                ok, frame = camera.read_frame()
                if not ok or frame is None:
                    self.status_changed.emit("Camera Read Error", "Waiting for frame...")
                    time.sleep(0.05)
                    continue

                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                boxes = detector.detect_faces(gray)
                display = frame.copy()

                if not boxes:
                    self.status_changed.emit(
                        "Camera Active",
                        "No face detected — look directly at the camera",
                    )
                elif len(boxes) > 1:
                    for x, y, w, h in boxes:
                        cv2.rectangle(display, (x, y), (x + w, y + h), (0, 140, 255), 2)
                    self.status_changed.emit(
                        "Camera Active",
                        "Multiple faces detected — only one student should be in frame",
                    )
                else:
                    box = boxes[0]
                    x, y, w, h = box
                    is_good, quality_msg = detector.assess_quality(gray, box)
                    color = (34, 153, 84) if is_good else (0, 140, 255)
                    cv2.rectangle(display, (x, y), (x + w, y + h), color, 2)

                    if is_good:
                        now_ts = time.time()
                        if now_ts - last_capture_ts >= 0.22:
                            processed = detector.preprocess_face(gray, box)
                            sample_path = temp_dir / f"sample_{captured + 1:03d}.png"
                            if cv2.imwrite(str(sample_path), processed):
                                captured += 1
                                last_capture_ts = now_ts
                                self.progress_updated.emit(captured, self.target_samples)
                        guide = (
                            "Turn head slightly left/right"
                            if captured % 5 == 0
                            else "Hold steady — capturing samples"
                        )
                        self.status_changed.emit("Camera Active", f"{quality_msg} ({guide})")
                    else:
                        self.status_changed.emit("Camera Active", quality_msg)

                cv2.putText(
                    display,
                    f"Samples: {captured}/{self.target_samples}",
                    (14, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.75,
                    (27, 54, 93),
                    2,
                )
                self.frame_ready.emit(bgr_to_qimage(display))
                time.sleep(0.02)

            if captured >= self.target_samples and self._running:
                if samples_dir.exists():
                    shutil.rmtree(samples_dir)
                temp_dir.rename(samples_dir)
                self.status_changed.emit("Capture Complete", "All face samples saved locally.")
                self.capture_completed.emit(captured, str(samples_dir))
            else:
                if temp_dir.exists():
                    shutil.rmtree(temp_dir, ignore_errors=True)
                self.status_changed.emit("Capture Cancelled", "Enrollment was cancelled.")
        except Exception as exc:
            logger.exception("Face capture failed: %s", exc)
            if temp_dir.exists():
                shutil.rmtree(temp_dir, ignore_errors=True)
            self.error_occurred.emit(str(exc))
        finally:
            camera.release()
