import json
from datetime import datetime
from . import db


class Device(db.Model):
    __tablename__ = "devices"

    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(64), unique=True, nullable=False)
    name = db.Column(db.String(128), nullable=False)
    location = db.Column(db.String(256))
    device_type = db.Column(db.String(64), nullable=False, default="sensor_node")
    ip_address = db.Column(db.String(45))
    firmware = db.Column(db.String(32))
    capabilities = db.Column(db.Text, nullable=False, default="[]")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    last_seen = db.Column(db.DateTime)
    registered_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def get_capabilities(self):
        return json.loads(self.capabilities or "[]")

    def to_dict(self):
        return {
            "id": self.id,
            "device_id": self.device_id,
            "name": self.name,
            "location": self.location,
            "device_type": self.device_type,
            "ip_address": self.ip_address,
            "firmware": self.firmware,
            "capabilities": self.get_capabilities(),
            "is_active": self.is_active,
            "last_seen": self.last_seen.isoformat() if self.last_seen else None,
            "registered_at": self.registered_at.isoformat(),
        }


class SensorReading(db.Model):
    __tablename__ = "sensor_readings"

    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(64), db.ForeignKey("devices.device_id"), nullable=False)
    recorded_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    temperature_c = db.Column(db.Float)
    humidity_pct = db.Column(db.Float)
    soil_moisture = db.Column(db.Float)
    light_lux = db.Column(db.Float)
    battery_pct = db.Column(db.Float)
    raw_json = db.Column(db.Text)

    __table_args__ = (
        db.Index("idx_readings_device_time", "device_id", "recorded_at"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "device_id": self.device_id,
            "recorded_at": self.recorded_at.isoformat(),
            "temperature_c": self.temperature_c,
            "humidity_pct": self.humidity_pct,
            "soil_moisture": self.soil_moisture,
            "light_lux": self.light_lux,
            "battery_pct": self.battery_pct,
        }


class Command(db.Model):
    __tablename__ = "commands"

    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(64), db.ForeignKey("devices.device_id"), nullable=False)
    command = db.Column(db.String(64), nullable=False)
    params = db.Column(db.Text, nullable=False, default="{}")
    status = db.Column(db.String(16), nullable=False, default="pending")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    delivered_at = db.Column(db.DateTime)
    acked_at = db.Column(db.DateTime)
    created_by = db.Column(db.String(32), nullable=False, default="user")

    __table_args__ = (
        db.Index("idx_commands_device_status", "device_id", "status"),
    )

    def get_params(self):
        return json.loads(self.params or "{}")

    def to_dict(self):
        return {
            "id": self.id,
            "device_id": self.device_id,
            "command": self.command,
            "params": self.get_params(),
            "status": self.status,
            "created_at": self.created_at.isoformat(),
            "delivered_at": self.delivered_at.isoformat() if self.delivered_at else None,
            "acked_at": self.acked_at.isoformat() if self.acked_at else None,
            "created_by": self.created_by,
        }


class WateringSchedule(db.Model):
    __tablename__ = "watering_schedules"

    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(64), db.ForeignKey("devices.device_id"), nullable=False)
    name = db.Column(db.String(128), nullable=False)
    cron_expression = db.Column(db.String(64), nullable=False)
    duration_seconds = db.Column(db.Integer, nullable=False, default=60)
    is_enabled = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "device_id": self.device_id,
            "name": self.name,
            "cron_expression": self.cron_expression,
            "duration_seconds": self.duration_seconds,
            "is_enabled": self.is_enabled,
            "created_at": self.created_at.isoformat(),
        }


class AlertRule(db.Model):
    __tablename__ = "alert_rules"

    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(64), db.ForeignKey("devices.device_id"), nullable=True)
    metric = db.Column(db.String(32), nullable=False)
    condition = db.Column(db.String(4), nullable=False)
    threshold = db.Column(db.Float, nullable=False)
    action = db.Column(db.String(16), nullable=False, default="log")
    is_enabled = db.Column(db.Boolean, nullable=False, default=True)

    def to_dict(self):
        return {
            "id": self.id,
            "device_id": self.device_id,
            "metric": self.metric,
            "condition": self.condition,
            "threshold": self.threshold,
            "action": self.action,
            "is_enabled": self.is_enabled,
        }


class AlertEvent(db.Model):
    __tablename__ = "alert_events"

    id = db.Column(db.Integer, primary_key=True)
    rule_id = db.Column(db.Integer, db.ForeignKey("alert_rules.id"), nullable=False)
    device_id = db.Column(db.String(64), nullable=False)
    metric = db.Column(db.String(32), nullable=False)
    value = db.Column(db.Float, nullable=False)
    message = db.Column(db.Text, nullable=False)
    triggered_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    resolved_at = db.Column(db.DateTime)

    def to_dict(self):
        return {
            "id": self.id,
            "rule_id": self.rule_id,
            "device_id": self.device_id,
            "metric": self.metric,
            "value": self.value,
            "message": self.message,
            "triggered_at": self.triggered_at.isoformat(),
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
        }


class CameraImage(db.Model):
    __tablename__ = "camera_images"

    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(64), db.ForeignKey("devices.device_id"), nullable=False)
    filename = db.Column(db.String(256), unique=True, nullable=False)
    filepath = db.Column(db.String(512), nullable=False)
    file_size = db.Column(db.Integer)
    captured_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    trigger = db.Column(db.String(16), nullable=False, default="scheduled")

    __table_args__ = (
        db.Index("idx_images_device_time", "device_id", "captured_at"),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "device_id": self.device_id,
            "filename": self.filename,
            "filepath": self.filepath,
            "file_size": self.file_size,
            "captured_at": self.captured_at.isoformat(),
            "trigger": self.trigger,
            "url": f"/static/uploads/images/{self.filename}",
        }
