"""
Camera module supporting PiCamera2 (native) and USB webcams (via OpenCV).
Falls back gracefully when no camera hardware is present.
"""
import logging
import os
import tempfile
import time

log = logging.getLogger(__name__)


class CameraModule:
    def __init__(self, config: dict):
        self.enabled = config.get("enabled", False)
        self.resolution = tuple(config.get("resolution", [1280, 720]))
        self.rotation = config.get("rotation", 0)
        self.use_picamera2 = config.get("use_picamera2", True)
        self._camera = None

        if self.enabled:
            self._init_camera()

    def _init_camera(self):
        if self.use_picamera2:
            try:
                from picamera2 import Picamera2
                self._camera = Picamera2()
                cfg = self._camera.create_still_configuration(
                    main={"size": self.resolution}
                )
                self._camera.configure(cfg)
                self._camera.start()
                time.sleep(2)  # warm-up
                log.info("PiCamera2 initialized at %s", self.resolution)
                return
            except Exception as e:
                log.warning("PiCamera2 not available: %s. Trying OpenCV.", e)

        # Fallback: USB webcam via OpenCV
        try:
            import cv2
            cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                raise RuntimeError("No webcam found")
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.resolution[0])
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.resolution[1])
            self._camera = ("cv2", cap)
            log.info("OpenCV webcam initialized at %s", self.resolution)
        except Exception as e:
            log.error("Camera init failed: %s. Camera disabled.", e)
            self.enabled = False

    def capture(self, output_dir: str = None) -> str | None:
        """
        Capture a still image and save it to output_dir (or a temp dir).
        Returns the file path, or None on failure.
        """
        if not self.enabled:
            return None

        if output_dir is None:
            output_dir = tempfile.gettempdir()
        os.makedirs(output_dir, exist_ok=True)

        timestamp = time.strftime("%Y%m%d_%H%M%S")
        filepath = os.path.join(output_dir, f"capture_{timestamp}.jpg")

        try:
            if hasattr(self._camera, "capture_file"):
                # PiCamera2
                self._camera.capture_file(filepath)
            elif isinstance(self._camera, tuple) and self._camera[0] == "cv2":
                # OpenCV
                import cv2
                cap = self._camera[1]
                ret, frame = cap.read()
                if not ret:
                    raise RuntimeError("Failed to read frame from webcam")
                if self.rotation:
                    frame = _rotate_frame(frame, self.rotation)
                cv2.imwrite(filepath, frame)
            else:
                return None

            log.info("Captured image: %s", filepath)
            return filepath
        except Exception as e:
            log.error("Capture failed: %s", e)
            return None

    def close(self):
        if self._camera is None:
            return
        try:
            if hasattr(self._camera, "stop"):
                self._camera.stop()
            elif isinstance(self._camera, tuple) and self._camera[0] == "cv2":
                self._camera[1].release()
        except Exception:
            pass
        self._camera = None


def _rotate_frame(frame, degrees: int):
    import cv2
    rotations = {
        90: cv2.ROTATE_90_CLOCKWISE,
        180: cv2.ROTATE_180,
        270: cv2.ROTATE_90_COUNTERCLOCKWISE,
    }
    code = rotations.get(degrees % 360)
    return cv2.rotate(frame, code) if code is not None else frame
