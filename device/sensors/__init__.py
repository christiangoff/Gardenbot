"""
Sensor manager — loads enabled sensors from config and reads them all.
"""
import logging

log = logging.getLogger(__name__)


class SensorManager:
    def __init__(self, sensor_config: dict):
        self._sensors: dict = {}
        self._capabilities: list[str] = []

        # Mock sensors (for testing without hardware)
        if sensor_config.get("mock", {}).get("enabled"):
            from .mock import MockSensor
            self._sensors["mock"] = MockSensor()
            self._capabilities.append("mock")
            log.info("Mock sensors enabled")

        # DHT22 — temperature + humidity
        if sensor_config.get("dht22", {}).get("enabled"):
            try:
                from .dht22 import DHT22Sensor
                self._sensors["dht22"] = DHT22Sensor(sensor_config["dht22"]["gpio_pin"])
                self._capabilities.append("dht22")
                log.info("DHT22 sensor enabled on GPIO %d",
                         sensor_config["dht22"]["gpio_pin"])
            except Exception as e:
                log.error("DHT22 init failed: %s", e)

        # Soil moisture (analog via MCP3008 ADC)
        if sensor_config.get("soil_moisture", {}).get("enabled"):
            try:
                from .soil_moisture import SoilMoistureSensor
                self._sensors["soil"] = SoilMoistureSensor(
                    sensor_config["soil_moisture"]
                )
                self._capabilities.append("soil_moisture")
                log.info("Soil moisture sensor enabled on ADC channel %d",
                         sensor_config["soil_moisture"]["adc_channel"])
            except Exception as e:
                log.error("Soil moisture sensor init failed: %s", e)

        # BH1750 light sensor (I2C)
        if sensor_config.get("light", {}).get("enabled"):
            try:
                from .light import LightSensor
                self._sensors["light"] = LightSensor(sensor_config["light"])
                self._capabilities.append("light")
                log.info("BH1750 light sensor enabled")
            except Exception as e:
                log.error("Light sensor init failed: %s", e)

    def read_all(self) -> dict:
        """Read all active sensors. Returns merged dict ready for POST /api/v1/readings."""
        reading: dict = {}
        for name, sensor in self._sensors.items():
            try:
                data = sensor.read()
                reading.update(data)
            except Exception as e:
                log.warning("Sensor '%s' read failed: %s", name, e)
        return reading

    def capabilities(self) -> list[str]:
        return list(self._capabilities)
