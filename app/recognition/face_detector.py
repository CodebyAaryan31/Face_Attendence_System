"""Haar Cascade face detection, quality assessment, and preprocessing."""

from typing import List, Tuple

import cv2
import numpy as np

FACE_IMAGE_SIZE = (200, 200)


class FaceDetector:
    """Detects frontal faces using OpenCV Haar Cascade and evaluates sample quality."""

    def __init__(self) -> None:
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        self.cascade = cv2.CascadeClassifier(cascade_path)
        if self.cascade.empty():
            raise RuntimeError(f"Failed to load Haar Cascade from {cascade_path}")

    def detect_faces(self, gray_frame: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """Detect faces in a grayscale frame and return boxes sorted largest-first."""
        faces = self.cascade.detectMultiScale(
            gray_frame,
            scaleFactor=1.15,
            minNeighbors=5,
            minSize=(80, 80),
        )
        if len(faces) == 0:
            return []
        boxes = [(int(x), int(y), int(w), int(h)) for (x, y, w, h) in faces]
        boxes.sort(key=lambda b: b[2] * b[3], reverse=True)
        return boxes

    @staticmethod
    def assess_quality(
        gray_frame: np.ndarray, box: Tuple[int, int, int, int]
    ) -> Tuple[bool, str]:
        """Check face size, frame margins, brightness, and sharpness."""
        frame_h, frame_w = gray_frame.shape[:2]
        x, y, w, h = box

        if w < 90 or h < 90:
            return False, "Move closer to the camera."

        margin = 10
        if (
            x < margin
            or y < margin
            or (x + w) > (frame_w - margin)
            or (y + h) > (frame_h - margin)
        ):
            return False, "Center your face inside the frame."

        roi = gray_frame[y : y + h, x : x + w]
        mean_brightness = float(np.mean(roi))
        if mean_brightness < 45.0:
            return False, "Lighting too dark. Improve face illumination."
        if mean_brightness > 225.0:
            return False, "Lighting too bright. Reduce glare."

        laplacian_var = float(cv2.Laplacian(roi, cv2.CV_64F).var())
        if laplacian_var < 30.0:
            return False, "Image blurry. Hold steady."

        return True, "Good face quality."

    @staticmethod
    def preprocess_face(
        gray_frame: np.ndarray, box: Tuple[int, int, int, int]
    ) -> np.ndarray:
        """Crop, resize to 200x200, and equalize histogram for LBPH."""
        x, y, w, h = box
        roi = gray_frame[y : y + h, x : x + w]
        resized = cv2.resize(roi, FACE_IMAGE_SIZE, interpolation=cv2.INTER_AREA)
        return cv2.equalizeHist(resized)
