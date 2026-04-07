import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from apscheduler.schedulers.background import BackgroundScheduler

db = SQLAlchemy()
scheduler = BackgroundScheduler(timezone="UTC")


def create_app(config_object="config.Config"):
    app = Flask(
        __name__,
        static_folder=os.path.join(os.path.dirname(os.path.dirname(__file__)), "static"),
        template_folder="dashboard/templates",
    )
    app.config.from_object(config_object)

    os.makedirs(app.config["IMAGE_UPLOAD_DIR"], exist_ok=True)

    db.init_app(app)

    from .api.devices import bp as devices_bp
    from .api.readings import bp as readings_bp
    from .api.commands import bp as commands_bp
    from .api.images import bp as images_bp
    from .api.alerts import bp as alerts_bp
    from .api.schedules import bp as schedules_bp
    from .dashboard.routes import bp as dashboard_bp

    for blueprint in [devices_bp, readings_bp, commands_bp, images_bp,
                      alerts_bp, schedules_bp, dashboard_bp]:
        app.register_blueprint(blueprint)

    with app.app_context():
        db.create_all()
        from .scheduler import load_all_schedules
        load_all_schedules(app)

    if not scheduler.running:
        scheduler.start()

    return app
