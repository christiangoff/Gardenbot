"""
Mock sensor that returns slowly drifting simulated values.
Use this for development and testing without physical hardware.
"""
import math
import random
import time


class MockSensor:
    """Returns realistic-looking simulated garden sensor data."""

    def __init__(self):
        self._start = time.monotonic()

    def read(self) -> dict:
        t = time.monotonic() - self._start

        # Slow sine-wave drift + small random noise
        temperature_c = 20.0 + 5.0 * math.sin(t / 600) + random.gauss(0, 0.3)
        humidity_pct = 60.0 + 15.0 * math.sin(t / 800 + 1) + random.gauss(0, 0.5)
        soil_moisture = 45.0 + 20.0 * math.sin(t / 1200 + 2) + random.gauss(0, 0.5)
        light_lux = max(0.0, 500.0 + 400.0 * math.sin(t / 300) + random.gauss(0, 20))

        return {
            "temperature_c": round(temperature_c, 2),
            "humidity_pct": round(max(0.0, min(100.0, humidity_pct)), 2),
            "soil_moisture": round(max(0.0, min(100.0, soil_moisture)), 2),
            "light_lux": round(light_lux, 1),
        }
