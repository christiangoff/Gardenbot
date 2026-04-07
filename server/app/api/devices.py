import json
from datetime import datetime
from flask import Blueprint, request, jsonify, abort, current_app
from .. import db
from ..models import Device
from ..utils import require_api_key

bp = Blueprint("devices", __name__)


@bp.route("/api/v1/devices/register", methods=["POST"])
@require_api_key
def register_device():
    data = request.get_json(silent=True) or {}
    device_id = data.get("device_id", "").strip()
    name = data.get("name", "").strip()
    if not device_id or not name:
        abort(400, description="device_id and name are required")

    device = Device.query.filter_by(device_id=device_id).first()
    if device:
        # Update existing device on re-registration
        device.name = name
        device.location = data.get("location", device.location)
        device.device_type = data.get("device_type", device.device_type)
        device.ip_address = request.remote_addr
        device.firmware = data.get("firmware", device.firmware)
        device.capabilities = json.dumps(data.get("capabilities", device.get_capabilities()))
        device.last_seen = datetime.utcnow()
        device.is_active = True
    else:
        device = Device(
            device_id=device_id,
            name=name,
            location=data.get("location", ""),
            device_type=data.get("device_type", "sensor_node"),
            ip_address=request.remote_addr,
            firmware=data.get("firmware"),
            capabilities=json.dumps(data.get("capabilities", [])),
            last_seen=datetime.utcnow(),
        )
        db.session.add(device)

    db.session.commit()
    return jsonify({
        "device_id": device.device_id,
        "api_key": current_app.config["API_KEY"],
        "server_time": datetime.utcnow().isoformat(),
        "poll_interval_seconds": current_app.config["POLL_INTERVAL_SECONDS"],
    }), 200


@bp.route("/api/v1/devices", methods=["GET"])
@require_api_key
def list_devices():
    devices = Device.query.order_by(Device.name).all()
    return jsonify([d.to_dict() for d in devices])


@bp.route("/api/v1/devices/<device_id>", methods=["GET"])
@require_api_key
def get_device(device_id):
    device = Device.query.filter_by(device_id=device_id).first_or_404()
    from ..models import SensorReading
    latest = (
        SensorReading.query
        .filter_by(device_id=device_id)
        .order_by(SensorReading.recorded_at.desc())
        .first()
    )
    result = device.to_dict()
    result["latest_reading"] = latest.to_dict() if latest else None
    return jsonify(result)


@bp.route("/api/v1/devices/<device_id>", methods=["PUT"])
@require_api_key
def update_device(device_id):
    device = Device.query.filter_by(device_id=device_id).first_or_404()
    data = request.get_json(silent=True) or {}
    if "name" in data:
        device.name = data["name"]
    if "location" in data:
        device.location = data["location"]
    if "is_active" in data:
        device.is_active = bool(data["is_active"])
    db.session.commit()
    return jsonify(device.to_dict())


@bp.route("/api/v1/devices/<device_id>", methods=["DELETE"])
@require_api_key
def delete_device(device_id):
    device = Device.query.filter_by(device_id=device_id).first_or_404()
    device.is_active = False
    db.session.commit()
    return jsonify({"deleted": device_id})


@bp.route("/api/v1/health", methods=["GET"])
def health():
    count = Device.query.filter_by(is_active=True).count()
    return jsonify({
        "status": "ok",
        "server_time": datetime.utcnow().isoformat(),
        "active_devices": count,
    })
