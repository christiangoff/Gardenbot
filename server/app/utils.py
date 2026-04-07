import json
import operator
import logging
from datetime import datetime
from functools import wraps
from flask import request, current_app, abort

log = logging.getLogger(__name__)

OPERATORS = {
    "lt": operator.lt,
    "gt": operator.gt,
    "lte": operator.le,
    "gte": operator.ge,
}

METRIC_LABELS = {
    "temperature_c": "Temperature (°C)",
    "humidity_pct": "Humidity (%)",
    "soil_moisture": "Soil Moisture (%)",
    "light_lux": "Light (lux)",
    "battery_pct": "Battery (%)",
}


def require_api_key(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        key = request.headers.get("X-API-Key")
        if key != current_app.config["API_KEY"]:
            abort(401, description="Invalid or missing API key")
        return f(*args, **kwargs)
    return decorated


def evaluate_alerts(reading, device_id):
    """
    Evaluate all matching alert rules against a new reading.
    Fires alert actions (log, water) and records AlertEvent rows.
    Returns list of triggered rule IDs.
    """
    from .models import AlertRule, AlertEvent, Command, db

    rules = AlertRule.query.filter(
        db.or_(AlertRule.device_id == device_id, AlertRule.device_id.is_(None)),
        AlertRule.is_enabled.is_(True),
    ).all()

    triggered = []
    for rule in rules:
        value = getattr(reading, rule.metric, None)
        if value is None:
            continue
        op = OPERATORS.get(rule.condition)
        if op and op(value, rule.threshold):
            label = METRIC_LABELS.get(rule.metric, rule.metric)
            message = (
                f"{label} is {value:.1f} "
                f"({rule.condition} threshold {rule.threshold})"
            )
            event = AlertEvent(
                rule_id=rule.id,
                device_id=device_id,
                metric=rule.metric,
                value=value,
                message=message,
            )
            db.session.add(event)
            if rule.action == "water":
                enqueue_command(device_id, "water_on",
                                {"duration_seconds": 30}, created_by="alert")
            log.warning("Alert triggered for %s: %s", device_id, message)
            triggered.append(rule.id)

    db.session.commit()
    return triggered


def enqueue_command(device_id, command, params=None, created_by="user"):
    """Insert a pending command row for the given device."""
    from .models import Command, db

    cmd = Command(
        device_id=device_id,
        command=command,
        params=json.dumps(params or {}),
        created_by=created_by,
    )
    db.session.add(cmd)
    db.session.commit()
    return cmd


def prune_images(device_id, keep=200):
    """Delete oldest images beyond the keep limit for a device."""
    from .models import CameraImage, db
    import os

    total = CameraImage.query.filter_by(device_id=device_id).count()
    if total <= keep:
        return

    oldest = (
        CameraImage.query
        .filter_by(device_id=device_id)
        .order_by(CameraImage.captured_at.asc())
        .limit(total - keep)
        .all()
    )
    for img in oldest:
        full_path = os.path.join(
            current_app.config["IMAGE_UPLOAD_DIR"], img.filename
        )
        try:
            os.remove(full_path)
        except OSError:
            pass
        db.session.delete(img)
    db.session.commit()
