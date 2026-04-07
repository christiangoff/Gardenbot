"""
Gardenbot IoT Device Client
----------------------------
Runs on a Raspberry Pi (or any Linux board) and:
  - Registers itself with the central Gardenbot server
  - Reads configured sensors on a schedule
  - Polls for commands (watering, camera, reboot)
  - Captures and uploads camera images on schedule
  - Handles relay (watering pump) safely in a background thread

Usage:
    python3 main.py [--config path/to/config.json]
"""
import argparse
import json
import logging
import os
import signal
import sys
import threading
import time

# ── Logging ────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("gardenbot.device")


def load_config(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


class GardenDevice:
    def __init__(self, config: dict):
        self.config = config
        self._stop = threading.Event()

        # Deferred imports so missing hardware libs don't crash startup
        from client import GardenClient
        from sensors import SensorManager
        from actuators.relay import RelayController
        from camera import CameraModule

        self.client = GardenClient(config)
        self.sensors = SensorManager(config["sensors"])
        self.relay = RelayController(config["relay"])
        self.camera = CameraModule(config["camera"])

    # ── Main loop ──────────────────────────────────────────────────────────

    def run(self):
        log.info("Starting Gardenbot device: %s", self.config["device_id"])

        # Register (retries until server is reachable)
        self._register_with_retry()

        reading_timer = time.monotonic() - self.config["reading_interval_seconds"]
        camera_timer = time.monotonic() - self.config.get("camera_interval_seconds", 3600)

        while not self._stop.is_set():
            now = time.monotonic()

            # Poll for pending commands
            try:
                commands = self.client.fetch_commands()
                for cmd in commands:
                    self._dispatch_command(cmd)
            except Exception as e:
                log.error("Command poll error: %s", e)

            # Post sensor reading
            if now - reading_timer >= self.config["reading_interval_seconds"]:
                try:
                    reading = self.sensors.read_all()
                    if reading:
                        self.client.post_reading(reading)
                        _log_reading(reading)
                    reading_timer = now
                except Exception as e:
                    log.error("Sensor read error: %s", e)

            # Scheduled camera capture
            camera_interval = self.config.get("camera_interval_seconds", 3600)
            if self.camera.enabled and (now - camera_timer >= camera_interval):
                try:
                    path = self.camera.capture()
                    if path:
                        self.client.upload_image(path, trigger="scheduled")
                        _cleanup_image(path)
                    camera_timer = now
                except Exception as e:
                    log.error("Camera capture error: %s", e)

            self._stop.wait(self.config["poll_interval_seconds"])

        log.info("Device shutting down cleanly.")
        self.camera.close()

    # ── Command dispatcher ────────────────────────────────────────────────

    def _dispatch_command(self, cmd: dict):
        command = cmd["command"]
        params = cmd.get("params", {})
        cmd_id = cmd["id"]
        log.info("Executing command: %s params=%s", command, params)

        try:
            if command == "water_on":
                duration = min(
                    int(params.get("duration_seconds", 30)),
                    self.config["relay"].get("max_duration_seconds", 300),
                )
                # Run in background thread so polling continues
                t = threading.Thread(
                    target=self.relay.water,
                    args=(duration,),
                    daemon=True,
                )
                t.start()

            elif command == "capture_image":
                path = self.camera.capture()
                if path:
                    self.client.upload_image(path, trigger="command")
                    _cleanup_image(path)
                else:
                    raise RuntimeError("Camera not available or capture failed")

            elif command == "reboot":
                log.warning("Rebooting system as requested.")
                self.client.ack_command(cmd_id, "acked")
                os.system("sudo reboot")
                return  # Won't reach here

            else:
                raise ValueError(f"Unknown command: {command}")

            self.client.ack_command(cmd_id, "acked")

        except Exception as e:
            log.error("Command %s failed: %s", command, e)
            self.client.ack_command(cmd_id, "failed", str(e))

    # ── Registration with retry ────────────────────────────────────────────

    def _register_with_retry(self):
        capabilities = self.sensors.capabilities() + self.relay.capabilities() + \
                       self.camera.capabilities()
        attempt = 0
        while not self._stop.is_set():
            result = self.client.register(capabilities)
            if result:
                return
            attempt += 1
            wait = min(2 ** attempt, 60)
            log.warning("Registration failed. Retrying in %ds (attempt %d)…", wait, attempt)
            self._stop.wait(wait)

    def stop(self, *_):
        log.info("Stop signal received.")
        self._stop.set()


# ── Helpers ────────────────────────────────────────────────────────────────

def _log_reading(reading: dict):
    parts = []
    if reading.get("temperature_c") is not None:
        parts.append(f"temp={reading['temperature_c']:.1f}°C")
    if reading.get("humidity_pct") is not None:
        parts.append(f"humidity={reading['humidity_pct']:.1f}%")
    if reading.get("soil_moisture") is not None:
        parts.append(f"soil={reading['soil_moisture']:.1f}%")
    if reading.get("light_lux") is not None:
        parts.append(f"light={reading['light_lux']:.0f}lx")
    log.info("Reading posted: %s", "  ".join(parts) if parts else "(empty)")


def _cleanup_image(path: str):
    """Delete a temporary image file after upload."""
    try:
        os.remove(path)
    except OSError:
        pass


# ── Entry point ────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Gardenbot IoT device client")
    parser.add_argument(
        "--config",
        default=os.path.join(os.path.dirname(__file__), "config.json"),
        help="Path to device config.json",
    )
    args = parser.parse_args()

    config = load_config(args.config)
    device = GardenDevice(config)

    # Graceful shutdown on SIGTERM / SIGINT
    signal.signal(signal.SIGTERM, device.stop)
    signal.signal(signal.SIGINT, device.stop)

    device.run()


if __name__ == "__main__":
    main()
