"""
HTTP client for communicating with the Gardenbot Flask server.
"""
import logging
import os
from pathlib import Path

import requests

log = logging.getLogger(__name__)

TIMEOUT_SHORT = 10   # seconds — registration, readings, commands
TIMEOUT_UPLOAD = 30  # seconds — image uploads


class GardenClient:
    def __init__(self, config: dict):
        self.base = config["server_url"].rstrip("/")
        self.device_id = config["device_id"]
        self._config = config
        self._session = requests.Session()
        self._session.headers.update({"X-API-Key": config["api_key"]})

    # ── Device registration ────────────────────────────────────────────────

    def register(self, capabilities: list[str]) -> dict:
        payload = {
            "device_id": self.device_id,
            "name": self._config["device_name"],
            "location": self._config.get("location", ""),
            "firmware": self._config.get("firmware", "1.0.0"),
            "capabilities": capabilities,
        }
        try:
            resp = self._session.post(
                f"{self.base}/api/v1/devices/register",
                json=payload,
                timeout=TIMEOUT_SHORT,
            )
            resp.raise_for_status()
            data = resp.json()
            log.info("Registered with server. Poll interval: %ds",
                     data.get("poll_interval_seconds", 30))
            return data
        except requests.RequestException as e:
            log.error("Registration failed: %s", e)
            return {}

    # ── Sensor readings ────────────────────────────────────────────────────

    def post_reading(self, reading: dict) -> list:
        """POST a sensor reading. Returns list of triggered alert rule IDs."""
        payload = {"device_id": self.device_id, **reading}
        try:
            resp = self._session.post(
                f"{self.base}/api/v1/readings",
                json=payload,
                timeout=TIMEOUT_SHORT,
            )
            resp.raise_for_status()
            alerts = resp.json().get("alerts_triggered", [])
            if alerts:
                log.warning("Alerts triggered: %s", alerts)
            return alerts
        except requests.RequestException as e:
            log.warning("Failed to post reading: %s", e)
            return []

    # ── Commands ───────────────────────────────────────────────────────────

    def fetch_commands(self) -> list[dict]:
        """Poll for pending commands. Returns list of command dicts."""
        try:
            resp = self._session.get(
                f"{self.base}/api/v1/devices/{self.device_id}/commands/pending",
                timeout=TIMEOUT_SHORT,
            )
            resp.raise_for_status()
            commands = resp.json()
            if commands:
                log.info("Received %d command(s)", len(commands))
            return commands
        except requests.RequestException as e:
            log.warning("Failed to fetch commands: %s", e)
            return []

    def ack_command(self, command_id: int, status: str, message: str = "") -> None:
        """Acknowledge execution of a command."""
        try:
            self._session.post(
                f"{self.base}/api/v1/devices/{self.device_id}/commands/ack",
                json={"command_id": command_id, "status": status, "message": message},
                timeout=TIMEOUT_SHORT,
            )
        except requests.RequestException as e:
            log.warning("Failed to ack command %d: %s", command_id, e)

    # ── Camera images ──────────────────────────────────────────────────────

    def upload_image(self, filepath: str, trigger: str = "scheduled") -> bool:
        """Upload a captured image to the server. Returns True on success."""
        if not os.path.isfile(filepath):
            log.error("Image file not found: %s", filepath)
            return False
        try:
            with open(filepath, "rb") as f:
                resp = self._session.post(
                    f"{self.base}/api/v1/images",
                    data={"device_id": self.device_id, "trigger": trigger},
                    files={"image": (Path(filepath).name, f, "image/jpeg")},
                    timeout=TIMEOUT_UPLOAD,
                )
            resp.raise_for_status()
            log.info("Image uploaded: %s", resp.json().get("filename"))
            return True
        except requests.RequestException as e:
            log.warning("Failed to upload image: %s", e)
            return False
