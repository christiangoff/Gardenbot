import json
from datetime import datetime
from flask import Blueprint, request, jsonify, abort
from .. import db
from ..models import Device, SensorReading
from ..utils import require_api_key, evaluate_alerts

bp = Blueprint("readings", __name__)

READING_FIELDS = [
    "temperature_c", "humidity_pct", "soil_moisture",
    "light_lux", "battery_pct",
]


@bp.route("/api/v1/readings", methods=["POST"])
@require_api_key
def post_reading():
    data = request.get_json(silent=True) or {}
    device_id = data.get("device_id", "").strip()
    if not device_id:
        abort(400, description="device_id is required")

    device = Device.query.filter_by(device_id=device_id).first_or_404()

    reading = SensorReading(
        device_id=device_id,
        raw_json=json.dumps(data),
    )
    for field in READING_FIELDS:
        if field in data and data[field] is not None:
            setattr(reading, field, float(data[field]))

    if "timestamp" in data:
        try:
            reading.recorded_at = datetime.fromisoformat(data["timestamp"])
        except (ValueError, TypeError):
            pass

    db.session.add(reading)
    device.last_seen = datetime.utcnow()
    db.session.commit()

    alerts_triggered = evaluate_alerts(reading, device_id)
    return jsonify({
        "reading_id": reading.id,
        "alerts_triggered": alerts_triggered,
    }), 201


@bp.route("/api/v1/readings/<device_id>", methods=["GET"])
@require_api_key
def get_readings(device_id):
    Device.query.filter_by(device_id=device_id).first_or_404()

    limit = min(int(request.args.get("limit", 100)), 1000)
    from_ts = request.args.get("from")
    to_ts = request.args.get("to")

    query = SensorReading.query.filter_by(device_id=device_id)
    if from_ts:
        query = query.filter(SensorReading.recorded_at >= datetime.fromisoformat(from_ts))
    if to_ts:
        query = query.filter(SensorReading.recorded_at <= datetime.fromisoformat(to_ts))

    readings = (
        query.order_by(SensorReading.recorded_at.desc())
        .limit(limit)
        .all()
    )
    return jsonify([r.to_dict() for r in reversed(readings)])


@bp.route("/api/v1/readings/<device_id>/latest", methods=["GET"])
@require_api_key
def get_latest_reading(device_id):
    Device.query.filter_by(device_id=device_id).first_or_404()
    reading = (
        SensorReading.query
        .filter_by(device_id=device_id)
        .order_by(SensorReading.recorded_at.desc())
        .first()
    )
    if not reading:
        return jsonify(None)
    return jsonify(reading.to_dict())
