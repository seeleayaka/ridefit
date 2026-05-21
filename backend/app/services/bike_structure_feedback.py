from __future__ import annotations

import base64
from datetime import datetime
import json
from pathlib import Path
from uuid import uuid4

from app.schemas.analysis import BikeStructureFeedbackRequest, BikeStructureFeedbackResponse


PROJECT_ROOT = Path(__file__).resolve().parents[3]
FEEDBACK_DIR = PROJECT_ROOT / "datasets" / "feedback" / "bike-structure"
DATA_URL_PREFIX = "data:image/"


def save_bike_structure_feedback(
    request: BikeStructureFeedbackRequest,
) -> BikeStructureFeedbackResponse:
    image_bytes, extension = _decode_image_data_url(request.image_data_url)
    sample_id = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8]
    sample_dir = FEEDBACK_DIR / sample_id
    sample_dir.mkdir(parents=True, exist_ok=False)

    image_path = sample_dir / f"image.{extension}"
    metadata_path = sample_dir / "metadata.json"
    image_path.write_bytes(image_bytes)

    metadata = {
        "sample_id": sample_id,
        "source_filename": request.filename,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "context": request.context.model_dump(mode="json") if request.context else None,
        "geometry": request.geometry.model_dump(mode="json"),
        "prediction": request.prediction.model_dump(mode="json") if request.prediction else None,
        "note": request.note,
        "review_status": "needs_review",
        "label_schema": {
            "keypoints": [
                "bottom_bracket",
                "saddle_top",
                "saddle_nose",
                "handlebar_contact",
                "front_axle",
                "rear_axle",
            ],
            "coordinate_format": "normalized_xy",
        },
    }
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

    return BikeStructureFeedbackResponse(
        saved=True,
        sample_id=sample_id,
        image_path=str(image_path),
        metadata_path=str(metadata_path),
    )


def _decode_image_data_url(data_url: str) -> tuple[bytes, str]:
    if not data_url.startswith(DATA_URL_PREFIX) or ";base64," not in data_url:
        raise ValueError("Feedback image must be a base64 image data URL.")

    header, encoded = data_url.split(",", 1)
    mime = header.removeprefix("data:").split(";", 1)[0]
    extension = {
        "image/jpeg": "jpg",
        "image/jpg": "jpg",
        "image/png": "png",
        "image/webp": "webp",
        "image/bmp": "bmp",
    }.get(mime)
    if extension is None:
        raise ValueError(f"Unsupported feedback image type: {mime}")

    try:
        image_bytes = base64.b64decode(encoded, validate=True)
    except ValueError as exc:
        raise ValueError("Feedback image data is not valid base64.") from exc

    if not image_bytes:
        raise ValueError("Feedback image is empty.")
    if len(image_bytes) > 8 * 1024 * 1024:
        raise ValueError("Feedback image is larger than 8 MB.")
    return image_bytes, extension
