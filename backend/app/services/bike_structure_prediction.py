from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from app.schemas.analysis import BikeStructurePredictionResponse


PROJECT_ROOT = Path(__file__).resolve().parents[3]
TRAIN_PYTHON = PROJECT_ROOT / ".train-venv" / "Scripts" / "python.exe"
PREDICT_SCRIPT = PROJECT_ROOT / "backend" / "scripts" / "predict_ridefit_bike_structure.py"
MODEL_PATH = (
    PROJECT_ROOT
    / "models"
    / "runs"
    / "ridefit-bike-structure-clean296-familyaware-cpu"
    / "weights"
    / "best.pt"
)


def predict_bike_structure(image_path: Path) -> BikeStructurePredictionResponse:
    missing = [
        str(path)
        for path in (TRAIN_PYTHON, PREDICT_SCRIPT, MODEL_PATH)
        if not path.exists()
    ]
    if missing:
        raise ValueError("Bike structure predictor is not ready: " + ", ".join(missing))

    command = [
        str(TRAIN_PYTHON),
        str(PREDICT_SCRIPT),
        "--model",
        str(MODEL_PATH),
        "--image",
        str(image_path),
        "--imgsz",
        "512",
        "--conf",
        "0.25",
    ]
    try:
        completed = subprocess.run(
            command,
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            check=True,
            encoding="utf-8",
            timeout=60,
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Bike structure prediction timed out.") from exc
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.strip() or exc.stdout.strip() or str(exc)
        raise ValueError(f"Bike structure prediction failed: {detail}") from exc

    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Bike structure predictor returned invalid JSON: {completed.stdout}") from exc

    return BikeStructurePredictionResponse.model_validate(payload)
