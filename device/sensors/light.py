"""
BH1750 ambient light sensor (I2C).
Returns illuminance in lux.

Wiring:
  VCC → 3.3V
  GND → GND
  SCL → GPIO3 (SCL)
  SDA → GPIO2 (SDA)
  ADDR → GND (address 0x23) or 3.3V (address 0x5C)

Requires: smbus2
"""
import logging
import time

log = logging.getLogger(__name__)

# BH1750 I2C commands
POWER_ON = 0x01
RESET = 0x07
CONT_HIGH_RES = 0x10   # Continuously measure at 1 lux resolution


class LightSensor:
    def __init__(self, config: dict):
        import smbus2
        addr_str = config.get("i2c_address", "0x23")
        self._address = int(addr_str, 16) if isinstance(addr_str, str) else int(addr_str)
        bus_num = int(config.get("i2c_bus", 1))

        self._bus = smbus2.SMBus(bus_num)
        self._bus.write_byte(self._address, POWER_ON)
        time.sleep(0.01)
        self._bus.write_byte(self._address, RESET)
        time.sleep(0.01)
        self._bus.write_byte(self._address, CONT_HIGH_RES)
        time.sleep(0.18)  # measurement time for high-res mode
        log.info("BH1750 light sensor at I2C address 0x%02X", self._address)

    def read(self) -> dict:
        """Returns {'light_lux': float}."""
        data = self._bus.read_i2c_block_data(self._address, CONT_HIGH_RES, 2)
        raw = (data[0] << 8) | data[1]
        lux = raw / 1.2   # BH1750 conversion factor
        return {"light_lux": round(lux, 1)}

    def close(self):
        try:
            self._bus.close()
        except Exception:
            pass
