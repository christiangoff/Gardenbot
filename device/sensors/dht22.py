"""
DHT22 temperature + humidity sensor driver.
Requires: adafruit-circuitpython-dht, RPi.GPIO (or libgpiod on newer systems)
"""
import logging
import time

log = logging.getLogger(__name__)


class DHT22Sensor:
    def __init__(self, gpio_pin: int):
        import board
        import adafruit_dht

        # Map integer GPIO number to board pin object
        pin = getattr(board, f"D{gpio_pin}", None)
        if pin is None:
            raise ValueError(f"Invalid GPIO pin: {gpio_pin}")

        self._dht = adafruit_dht.DHT22(pin, use_pulseio=False)
        self._gpio_pin = gpio_pin
        log.info("DHT22 ready on GPIO%d", gpio_pin)

    def read(self) -> dict:
        """Returns {'temperature_c': float, 'humidity_pct': float}."""
        # DHT22 sometimes needs a retry on transient read errors
        last_error = None
        for _ in range(3):
            try:
                temp = self._dht.temperature
                humidity = self._dht.humidity
                if temp is not None and humidity is not None:
                    return {
                        "temperature_c": round(float(temp), 2),
                        "humidity_pct": round(float(humidity), 2),
                    }
            except RuntimeError as e:
                last_error = e
                time.sleep(2)

        raise RuntimeError(f"DHT22 read failed after retries: {last_error}")

    def close(self):
        try:
            self._dht.exit()
        except Exception:
            pass
