from datetime import datetime
from flask import Blueprint, request, jsonify, abort
from .. import db
from ..models import AlertRule, AlertEvent
from ..utils import require_api_key

bp = Blueprint("alerts", __name__)

VALID_METRICS = {"temperature_c", "humidity_pct", "soil_moisture", "light_lux", "battery_pct"}
VALID_CONDITIONS = {"lt", "gt", "lte", "gte"}
VALID_ACTIONS = {"log", "water"}


@bp.route("/api/v1/alert-rules", methods=["GET"])
@require_api_key
def list_rules():
    device_id = request.args.get("device_id")
    query = AlertRule.query
    if device_id:
        query = query.filter_by(device_id=device_id)
    return jsonify([r.to_dict() for r in query.all()])


@bp.route("/api/v1/alert-rules", methods=["POST"])
@require_api_key
def create_rule():
    data = request.get_json(silent=True) or {}
    metric = data.get("metric")
    condition = data.get("condition")
    threshold = data.get("threshold")

    if metric not in VALID_METRICS:
        abort(400, description=f"metric must be one of {sorted(VALID_METRICS)}")
    if condition not in VALID_CONDITIONS:
        abort(400, description=f"condition must be one of {sorted(VALID_CONDITIONS)}")
    if threshold is None:
        abort(400, description="threshold is required")

    rule = AlertRule(
        device_id=data.get("device_id") or None,
        metric=metric,
        condition=condition,
        threshold=float(threshold),
        action=data.get("action", "log") if data.get("action") in VALID_ACTIONS else "log",
        is_enabled=data.get("is_enabled", True),
    )
    db.session.add(rule)
    db.session.commit()
    return jsonify(rule.to_dict()), 201


@bp.route("/api/v1/alert-rules/<int:rule_id>", methods=["PUT"])
@require_api_key
def update_rule(rule_id):
    rule = AlertRule.query.get_or_404(rule_id)
    data = request.get_json(silent=True) or {}
    if "threshold" in data:
        rule.threshold = float(data["threshold"])
    if "condition" in data and data["condition"] in VALID_CONDITIONS:
        rule.condition = data["condition"]
    if "action" in data and data["action"] in VALID_ACTIONS:
        rule.action = data["action"]
    if "is_enabled" in data:
        rule.is_enabled = bool(data["is_enabled"])
    db.session.commit()
    return jsonify(rule.to_dict())


@bp.route("/api/v1/alert-rules/<int:rule_id>", methods=["DELETE"])
@require_api_key
def delete_rule(rule_id):
    rule = AlertRule.query.get_or_404(rule_id)
    db.session.delete(rule)
    db.session.commit()
    return jsonify({"deleted": rule_id})


@bp.route("/api/v1/alert-events", methods=["GET"])
@require_api_key
def list_events():
    device_id = request.args.get("device_id")
    resolved = request.args.get("resolved")
    limit = min(int(request.args.get("limit", 50)), 500)

    query = AlertEvent.query
    if device_id:
        query = query.filter_by(device_id=device_id)
    if resolved == "false":
        query = query.filter(AlertEvent.resolved_at.is_(None))
    elif resolved == "true":
        query = query.filter(AlertEvent.resolved_at.isnot(None))

    events = query.order_by(AlertEvent.triggered_at.desc()).limit(limit).all()
    return jsonify([e.to_dict() for e in events])


@bp.route("/api/v1/alert-events/<int:event_id>/resolve", methods=["POST"])
@require_api_key
def resolve_event(event_id):
    event = AlertEvent.query.get_or_404(event_id)
    event.resolved_at = datetime.utcnow()
    db.session.commit()
    return jsonify(event.to_dict())
