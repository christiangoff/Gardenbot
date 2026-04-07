import os
from datetime import datetime
from flask import Blueprint, request, jsonify, abort, current_app
from .. import db
from ..models import Device, CameraImage
from ..utils import require_api_key, prune_images

bp = Blueprint("images", __name__)

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}


def _allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[-1].lower() in ALLOWED_EXTENSIONS


@bp.route("/api/v1/images", methods=["POST"])
@require_api_key
def upload_image():
    device_id = request.form.get("device_id", "").strip()
    if not device_id:
        abort(400, description="device_id is required")

    Device.query.filter_by(device_id=device_id).first_or_404()

    file = request.files.get("image")
    if not file or not file.filename:
        abort(400, description="image file is required")
    if not _allowed_file(file.filename):
        abort(415, description="Only jpg/png images are accepted")

    ext = file.filename.rsplit(".", 1)[-1].lower()
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"{device_id}_{timestamp}.{ext}"
    upload_dir = current_app.config["IMAGE_UPLOAD_DIR"]
    filepath = os.path.join(upload_dir, filename)
    file.save(filepath)
    file_size = os.path.getsize(filepath)

    record = CameraImage(
        device_id=device_id,
        filename=filename,
        filepath=filename,
        file_size=file_size,
        trigger=request.form.get("trigger", "scheduled"),
    )
    db.session.add(record)
    db.session.commit()

    prune_images(device_id, keep=current_app.config["IMAGES_TO_KEEP_PER_DEVICE"])
    return jsonify({"image_id": record.id, "filename": filename}), 201


@bp.route("/api/v1/images", methods=["GET"])
@require_api_key
def list_images():
    device_id = request.args.get("device_id")
    limit = min(int(request.args.get("limit", 20)), 200)

    query = CameraImage.query
    if device_id:
        query = query.filter_by(device_id=device_id)

    images = query.order_by(CameraImage.captured_at.desc()).limit(limit).all()
    return jsonify([img.to_dict() for img in images])


@bp.route("/api/v1/images/<int:image_id>", methods=["GET"])
@require_api_key
def get_image(image_id):
    img = CameraImage.query.get_or_404(image_id)
    return jsonify(img.to_dict())


@bp.route("/api/v1/images/<int:image_id>", methods=["DELETE"])
@require_api_key
def delete_image(image_id):
    img = CameraImage.query.get_or_404(image_id)
    filepath = os.path.join(current_app.config["IMAGE_UPLOAD_DIR"], img.filename)
    try:
        os.remove(filepath)
    except OSError:
        pass
    db.session.delete(img)
    db.session.commit()
    return jsonify({"deleted": image_id})
