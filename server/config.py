import os
import secrets


class Config:
    SECRET_KEY = os.environ.get("FLASK_SECRET") or secrets.token_hex(32)
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL") or \
        "sqlite:///gardenbot.db"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    API_KEY = os.environ.get("GARDENBOT_API_KEY") or "changeme-in-production"
    IMAGE_UPLOAD_DIR = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "static", "uploads", "images"
    )
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10 MB
    IMAGES_TO_KEEP_PER_DEVICE = 200
    POLL_INTERVAL_SECONDS = 30
