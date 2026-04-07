from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from .. import db
from ..models import Device, SensorReading, Command, WateringSchedule, AlertRule, AlertEvent, CameraImage

bp = Blueprint("dashboard", __name__)


@bp.route("/")
def index():
    devices = Device.query.order_by(Device.name).all()
    now = datetime.utcnow()
    offline_threshold = timedelta(minutes=10)

    device_cards = []
    for device in devices:
        latest = (
            SensorReading.query
            .filter_by(device_id=device.device_id)
            .order_by(SensorReading.recorded_at.desc())
            .first()
        )
        unresolved_alerts = AlertEvent.query.filter_by(
            device_id=device.device_id
        ).filter(AlertEvent.resolved_at.is_(None)).count()

        is_online = (
            device.last_seen is not None
            and (now - device.last_seen) < offline_threshold
        )
        device_cards.append({
            "device": device,
            "latest": latest,
            "unresolved_alerts": unresolved_alerts,
            "is_online": is_online,
        })

    total_alerts = AlertEvent.query.filter(AlertEvent.resolved_at.is_(None)).count()
    return render_template("index.html",
                           device_cards=device_cards,
                           total_alerts=total_alerts)


@bp.route("/devices/<device_id>")
def device_detail(device_id):
    device = Device.query.filter_by(device_id=device_id).first_or_404()
    now = datetime.utcnow()

    recent_readings = (
        SensorReading.query
        .filter_by(device_id=device_id)
        .order_by(SensorReading.recorded_at.desc())
        .limit(48)
        .all()
    )
    recent_commands = (
        Command.query
        .filter_by(device_id=device_id)
        .order_by(Command.created_at.desc())
        .limit(20)
        .all()
    )
    recent_images = (
        CameraImage.query
        .filter_by(device_id=device_id)
        .order_by(CameraImage.captured_at.desc())
        .limit(12)
        .all()
    )
    schedules = WateringSchedule.query.filter_by(device_id=device_id).all()
    alert_events = (
        AlertEvent.query
        .filter_by(device_id=device_id)
        .order_by(AlertEvent.triggered_at.desc())
        .limit(20)
        .all()
    )

    is_online = (
        device.last_seen is not None
        and (now - device.last_seen) < timedelta(minutes=10)
    )

    return render_template("device.html",
                           device=device,
                           readings=list(reversed(recent_readings)),
                           commands=recent_commands,
                           images=recent_images,
                           schedules=schedules,
                           alert_events=alert_events,
                           is_online=is_online)


@bp.route("/alerts")
def alerts():
    resolved = request.args.get("resolved", "false") == "true"
    query = AlertEvent.query
    if not resolved:
        query = query.filter(AlertEvent.resolved_at.is_(None))
    events = query.order_by(AlertEvent.triggered_at.desc()).limit(100).all()
    rules = AlertRule.query.order_by(AlertRule.id).all()
    devices = Device.query.filter_by(is_active=True).order_by(Device.name).all()
    return render_template("alerts.html",
                           events=events,
                           rules=rules,
                           devices=devices,
                           showing_resolved=resolved)


@bp.route("/schedules")
def schedules():
    schedules = WateringSchedule.query.order_by(WateringSchedule.device_id).all()
    devices = Device.query.filter_by(is_active=True).order_by(Device.name).all()
    return render_template("schedules.html", schedules=schedules, devices=devices)


@bp.route("/images")
def images():
    device_id = request.args.get("device_id")
    devices = Device.query.filter_by(is_active=True).order_by(Device.name).all()

    query = CameraImage.query
    if device_id:
        query = query.filter_by(device_id=device_id)
    images = query.order_by(CameraImage.captured_at.desc()).limit(60).all()

    return render_template("images.html",
                           images=images,
                           devices=devices,
                           selected_device=device_id)
