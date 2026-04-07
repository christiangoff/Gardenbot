"""
Analog soil moisture sensor via MCP3008 ADC (SPI).
Converts raw ADC voltage to 0–100 % using per-device calibration values.

Wiring (MCP3008 to Raspberry Pi):
  VDD  → 3.3V
  VREF → 3.3V
  AGND → GND
  DGND → GND
  CLK  → GPIO11 (SCLK)
  DOUT → GPIO9  (MISO)
  DIN  → GPIO10 (MOSI)
  CS   → GPIO8  (CE0)
Sensor output → CH0 (or configured adc_channel)
"""
import logging

log = logging.getLogger(__name__)

VREF = 3.3          # Reference voltage
ADC_RESOLUTION = 1023


class SoilMoistureSensor:
    def __init__(self, config: dict):
        import spidev
        self._channel = int(config["adc_channel"])
        self._dry = float(config["dry_value"])   # voltage in dry air
        self._wet = float(config["wet_value"])   # voltage in water

        self._spi = spidev.SpiDev()
        self._spi.open(0, 0)
        self._spi.max_speed_hz = 1_350_000
        log.info("MCP3008 soil sensor on channel %d (dry=%.2fV, wet=%.2fV)",
                 self._channel, self._dry, self._wet)

    def _read_raw(self) -> float:
        """Read ADC and return voltage."""
        r = self._spi.xfer2([1, (8 + self._channel) << 4, 0])
        raw = ((r[1] & 3) << 8) + r[2]
        return raw * VREF / ADC_RESOLUTION

    def read(self) -> dict:
        """Returns {'soil_moisture': float} — percentage 0–100."""
        voltage = self._read_raw()
        # Map: dry (low moisture) → 0%, wet (high moisture) → 100%
        if self._dry == self._wet:
            pct = 50.0
        else:
            pct = (self._dry - voltage) / (self._dry - self._wet) * 100.0
        pct = max(0.0, min(100.0, pct))
        return {"soil_moisture": round(pct, 2)}

    def close(self):
        try:
            self._spi.close()
        except Exception:
            pass
