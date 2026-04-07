import json
import logging
from apscheduler.triggers.cron import CronTrigger
from . import scheduler

log = logging.getLogger(__name__)


def _fire_schedule(app, schedule_id):
    """Called by APScheduler to enqueue a watering command."""
    with app.app_context():
        from .models import WateringSchedule
        from .utils import enqueue_command

        schedule = WateringSchedule.query.get(schedule_id)
        if not schedule or not schedule.is_enabled:
            return

        log.info("Firing schedule %d (%s) for device %s",
                 schedule_id, schedule.name, schedule.device_id)
        enqueue_command(
            device_id=schedule.device_id,
            command="water_on",
            params={"duration_seconds": schedule.duration_seconds},
            created_by="schedule",
        )


def reload_schedule(app, schedule):
    """Add or replace an APScheduler job for the given WateringSchedule."""
    job_id = f"schedule_{schedule.id}"
    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)
    if schedule.is_enabled:
        try:
            trigger = CronTrigger.from_crontab(schedule.cron_expression)
            scheduler.add_job(
                _fire_schedule,
                trigger=trigger,
                id=job_id,
                args=[app, schedule.id],
                replace_existing=True,
            )
            log.info("Loaded schedule job %s: %s", job_id, schedule.cron_expression)
        except Exception as e:
            log.error("Failed to load schedule %d: %s", schedule.id, e)


def remove_schedule(schedule_id):
    """Remove an APScheduler job for the given schedule ID."""
    job_id = f"schedule_{schedule_id}"
    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)
        log.info("Removed schedule job %s", job_id)


def load_all_schedules(app):
    """Load all enabled schedules from the database into APScheduler."""
    from .models import WateringSchedule
    schedules = WateringSchedule.query.filter_by(is_enabled=True).all()
    for schedule in schedules:
        reload_schedule(app, schedule)
    log.info("Loaded %d watering schedules", len(schedules))
