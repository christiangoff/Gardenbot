from flask import Blueprint, request, jsonify, abort, current_app
from .. import db
from ..models import Device, WateringSchedule
from ..utils import require_api_key

bp = Blueprint("schedules", __name__)


@bp.route("/api/v1/schedules", methods=["GET"])
@require_api_key
def list_schedules():
    device_id = request.args.get("device_id")
    query = WateringSchedule.query
    if device_id:
        query = query.filter_by(device_id=device_id)
    return jsonify([s.to_dict() for s in query.all()])


@bp.route("/api/v1/schedules", methods=["POST"])
@require_api_key
def create_schedule():
    data = request.get_json(silent=True) or {}
    device_id = data.get("device_id", "").strip()
    name = data.get("name", "").strip()
    cron = data.get("cron_expression", "").strip()
    duration = data.get("duration_seconds", 60)

    if not device_id or not name or not cron:
        abort(400, description="device_id, name, and cron_expression are required")

    Device.query.filter_by(device_id=device_id).first_or_404()

    # Validate cron expression
    from apscheduler.triggers.cron import CronTrigger
    try:
        CronTrigger.from_crontab(cron)
    except Exception:
        abort(400, description="Invalid cron expression (e.g. '0 6 * * *' for 6am daily)")

    schedule = WateringSchedule(
        device_id=device_id,
        name=name,
        cron_expression=cron,
        duration_seconds=int(duration),
        is_enabled=data.get("is_enabled", True),
    )
    db.session.add(schedule)
    db.session.commit()

    from ..scheduler import reload_schedule
    reload_schedule(current_app._get_current_object(), schedule)

    return jsonify(schedule.to_dict()), 201


@bp.route("/api/v1/schedules/<int:schedule_id>", methods=["PUT"])
@require_api_key
def update_schedule(schedule_id):
    schedule = WateringSchedule.query.get_or_404(schedule_id)
    data = request.get_json(silent=True) or {}

    if "name" in data:
        schedule.name = data["name"]
    if "duration_seconds" in data:
        schedule.duration_seconds = int(data["duration_seconds"])
    if "is_enabled" in data:
        schedule.is_enabled = bool(data["is_enabled"])
    if "cron_expression" in data:
        from apscheduler.triggers.cron import CronTrigger
        try:
            CronTrigger.from_crontab(data["cron_expression"])
        except Exception:
            abort(400, description="Invalid cron expression")
        schedule.cron_expression = data["cron_expression"]

    db.session.commit()

    from ..scheduler import reload_schedule
    reload_schedule(current_app._get_current_object(), schedule)

    return jsonify(schedule.to_dict())


@bp.route("/api/v1/schedules/<int:schedule_id>", methods=["DELETE"])
@require_api_key
def delete_schedule(schedule_id):
    schedule = WateringSchedule.query.get_or_404(schedule_id)
    from ..scheduler import remove_schedule
    remove_schedule(schedule_id)
    db.session.delete(schedule)
    db.session.commit()
    return jsonify({"deleted": schedule_id})
