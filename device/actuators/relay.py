"""
Relay controller for watering pump.

The relay is driven via a GPIO pin. active_low=True means pulling the pin
LOW energises the relay (common for opto-isolated relay boards).

Safety features:
  - max_duration_seconds cap enforced here, not just in the command handler
  - Thread lock prevents concurrent watering cycles
  - Relay is always de-energised in the finally block

Wiring example (5V relay module):
  IN  → GPIO17 (BCM)
  VCC → 5V
  GND → GND
  COM → one side of pump power supply
  NO  → pump positive wire (Normally Open — circuit closed when relay fires)
"""
import logging
import threading
import time

log = logging.getLogger(__name__)

# Graceful fallback when RPi.GPIO is unavailable (dev machines)
try:
    import RPi.GPIO as GPIO
    GPIO.setmode(GPIO.BCM)
    GPIO.setwarnings(False)
    _GPIO_AVAILABLE = True
except ImportError:
    GPIO = None
    _GPIO_AVAILABLE = False


class RelayController:
    def __init__(self, config: dict):
        self._pin = int(config.get("gpio_pin", 17))
        self._active_low = bool(config.get("active_low", True))
        self._max_duration = int(config.get("max_duration_seconds", 300))
        self._enabled = bool(config.get("enabled", False))
        self._lock = threading.Lock()
        self._is_on = False

        if self._enabled:
            if _GPIO_AVAILABLE:
                GPIO.setup(self._pin, GPIO.OUT)
                self._set(False)
                log.info("Relay on GPIO%d (active_low=%s, max=%ds)",
                         self._pin, self._active_low, self._max_duration)
            else:
                log.warning("RPi.GPIO not available — relay will run in simulation mode")

    def _set(self, state: bool):
        """Energise (True) or de-energise (False) the relay."""
        self._is_on = state
        if _GPIO_AVAILABLE and self._enabled:
            level = (not state) if self._active_low else state
            GPIO.output(self._pin, level)

    def water(self, duration_seconds: int):
        """
        Open the relay for duration_seconds, then close it.
        Capped at max_duration_seconds. Thread-safe.
        """
        if not self._enabled:
            log.info("[SIM] Watering for %ds (relay disabled)", duration_seconds)
            time.sleep(duration_seconds)
            return

        duration = min(int(duration_seconds), self._max_duration)
        with self._lock:
            log.info("Watering ON for %ds", duration)
            try:
                self._set(True)
                time.sleep(duration)
            finally:
                self._set(False)
                log.info("Watering OFF")

    @property
    def is_on(self) -> bool:
        return self._is_on

    def capabilities(self) -> list[str]:
        return ["relay"] if self._enabled else []

    def cleanup(self):
        if _GPIO_AVAILABLE and self._enabled:
            self._set(False)
            GPIO.cleanup(self._pin)
