"""OpenCV VideoCapture wrapper and camera availability helpers."""

import sys
from typing import List, Optional, Tuple

import cv2
import numpy as np

from app.utils.logger import get_logger

logger = get_logger("camera")


class CameraManager:
    """Manages an OpenCV VideoCapture instance safely on Windows and other platforms."""

    def __init__(self, camera_index: int = 0) -> None:
        self.camera_index = camera_index
        self.cap: Optional[cv2.VideoCapture] = None

    def open(self) -> None:
        """Open the configured camera device or raise RuntimeError with clear details."""
        if self.cap is not None and self.cap.isOpened():
            return

        if sys.platform.startswith("win"):
            cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)
            if not cap.isOpened():
                cap.release()
                cap = cv2.VideoCapture(self.camera_index)
        else:
            cap = cv2.VideoCapture(self.camera_index)

        if not cap.isOpened():
            cap.release()
            raise RuntimeError(
                f"Unable to open camera (index {self.camera_index}). "
                "Verify that a webcam is connected and not in use by another application."
            )

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.cap = cap
        logger.info("Opened camera index %d", self.camera_index)

    def read_frame(self) -> Tuple[bool, Optional[np.ndarray]]:
        """Read a single BGR frame from the camera."""
        if self.cap is None or not self.cap.isOpened():
            return False, None
        ret, frame = self.cap.read()
        if not ret or frame is None:
            return False, None
        return True, frame

    def release(self) -> None:
        """Release the underlying VideoCapture resource."""
        if self.cap is not None:
            try:
                self.cap.release()
            except Exception as exc:
                logger.warning("Error releasing camera: %s", exc)
            finally:
                self.cap = None


def probe_available_cameras(max_index: int = 3) -> List[int]:
    """Return a list of camera indices that can be opened."""
    available: List[int] = []
    for idx in range(max_index + 1):
        mgr = CameraManager(idx)
        try:
            mgr.open()
            available.append(idx)
        except RuntimeError:
            continue
        finally:
            mgr.release()
    return available
