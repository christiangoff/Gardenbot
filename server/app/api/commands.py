import json
from datetime import datetime
from flask import Blueprint, request, jsonify, abort
from .. import db
from ..models import Device, Command
from ..utils import require_api_key, enqueue_command

bp = Blueprint("commands", __name__)

VALID_COMMANDS = {"water_on", "water_off", "capture_image", "reboot"}


@bp.route("/api/v1/devices/<device_id>/commands/pending", methods=["GET"])
@require_api_key
def get_pending_commands(device_id):
    Device.query.filter_by(device_id=device_id).first_or_404()

    commands = (
        Command.query
        .filter_by(device_id=device_id, status="pending")
        .order_by(Command.created_at.asc())
        .all()
    )
    # Mark as delivered
    now = datetime.utcnow()
    for cmd in commands:
        cmd.status = "delivered"
        cmd.delivered_at = now
    db.session.commit()

    return jsonify([c.to_dict() for c in commands])


@bp.route("/api/v1/devices/<device_id>/commands/ack", methods=["POST"])
@require_api_key
def ack_command(device_id):
    data = request.get_json(silent=True) or {}
    command_id = data.get("command_id")
    status = data.get("status")

    if not command_id or status not in ("acked", "failed"):
        abort(400, description="command_id and status ('acked'|'failed') are required")

    cmd = Command.query.filter_by(id=command_id, device_id=device_id).first_or_404()
    cmd.status = status
    cmd.acked_at = datetime.utcnow()
    db.session.commit()
    return jsonify(cmd.to_dict())


@bp.route("/api/v1/devices/<device_id>/commands", methods=["POST"])
@require_api_key
def issue_command(device_id):
    Device.query.filter_by(device_id=device_id).first_or_404()
    data = request.get_json(silent=True) or {}
    command = data.get("command", "").strip()

    if command not in VALID_COMMANDS:
        abort(400, description=f"Invalid command. Valid: {sorted(VALID_COMMANDS)}")

    cmd = enqueue_command(
        device_id=device_id,
        command=command,
        params=data.get("params", {}),
        created_by="user",
    )
    return jsonify(cmd.to_dict()), 201


@bp.route("/api/v1/devices/<device_id>/commands", methods=["GET"])
@require_api_key
def list_commands(device_id):
    Device.query.filter_by(device_id=device_id).first_or_404()
    limit = min(int(request.args.get("limit", 50)), 200)
    commands = (
        Command.query
        .filter_by(device_id=device_id)
        .order_by(Command.created_at.desc())
        .limit(limit)
        .all()
    )
    return jsonify([c.to_dict() for c in commands])
