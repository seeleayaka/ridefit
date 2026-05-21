from pathlib import Path
import json
import shutil
from tempfile import NamedTemporaryFile

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from app.schemas.analysis import (
    AnalysisResponse,
    BikeStructureFeedbackRequest,
    BikeStructureFeedbackResponse,
    BikeStructurePredictionResponse,
    FittingReportRequest,
    FittingReportResponse,
    RiderContext,
)
from app.services.agent_report import build_agent_fitting_report
from app.services.bike_structure_feedback import save_bike_structure_feedback
from app.services.bike_structure_prediction import predict_bike_structure
from app.services.fitting_report import build_fitting_report
from app.services.pose_analysis import analyze_image_file, analyze_video_file

app = FastAPI(
    title="RideFit AI API",
    description="Bike riding posture analysis API.",
    version="0.1.0",
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SAMPLES_DIR = PROJECT_ROOT / "samples"
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

SAMPLE_NOTES = {
    "pexels-man-road-side-4957761.mp4": {
        "label": "Recommended side-view road sample",
        "recommended": True,
        "notes": "Best current stock sample: mostly side-on, full rider and bike visible.",
    },
    "pexels-cycling-bicycle-20707898.mp4": {
        "label": "Backup side-view outdoor sample",
        "recommended": False,
        "notes": "Good side angle, but rider is smaller in frame.",
    },
    "pexels-stationary-bike-7689605.mp4": {
        "label": "Backup indoor stationary bike sample",
        "recommended": False,
        "notes": "Indoor bike scene; usable but includes multiple people and changing hand positions.",
    },
}

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "ridefit-api"}


@app.get("/api/samples")
def list_samples() -> list[dict[str, object]]:
    if not SAMPLES_DIR.exists():
        return []

    samples: list[dict[str, object]] = []
    for path in sorted(SAMPLES_DIR.glob("*.mp4")):
        meta = SAMPLE_NOTES.get(
            path.name,
            {
                "label": path.stem,
                "recommended": False,
                "notes": "Downloaded candidate sample.",
            },
        )
        samples.append(
            {
                "filename": path.name,
                "label": meta["label"],
                "recommended": meta["recommended"],
                "notes": meta["notes"],
                "size_mb": round(path.stat().st_size / (1024 * 1024), 1),
            }
        )
    return samples


@app.post("/api/analyze/sample", response_model=AnalysisResponse)
def analyze_sample(
    filename: str = Query(..., min_length=1),
    context: str | None = Query(None),
) -> AnalysisResponse:
    sample_path = (SAMPLES_DIR / filename).resolve()
    if SAMPLES_DIR.resolve() not in sample_path.parents:
        raise HTTPException(status_code=400, detail="Invalid sample filename.")
    if sample_path.suffix.lower() != ".mp4" or not sample_path.exists():
        raise HTTPException(status_code=404, detail="Sample video not found.")
    return analyze_video_file(sample_path, sample_path.name, _parse_context(context))


@app.post("/api/analyze", response_model=AnalysisResponse)
async def analyze_video(
    file: UploadFile = File(...),
    context: str | None = Form(None),
) -> AnalysisResponse:
    suffix = Path(file.filename or "").suffix or ".mp4"
    temp_path: Path | None = None

    try:
        with NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            shutil.copyfileobj(file.file, temp_file)
            temp_path = Path(temp_file.name)

        return analyze_video_file(temp_path, file.filename or "uploaded-video", _parse_context(context))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


@app.post("/api/analyze/image", response_model=AnalysisResponse)
async def analyze_image(
    file: UploadFile = File(...),
    context: str | None = Form(None),
) -> AnalysisResponse:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in IMAGE_SUFFIXES:
        raise HTTPException(status_code=400, detail="请上传 jpg、png、webp 或 bmp 图片。")

    temp_path: Path | None = None

    try:
        with NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            shutil.copyfileobj(file.file, temp_file)
            temp_path = Path(temp_file.name)

        return analyze_image_file(temp_path, file.filename or "uploaded-image", _parse_context(context))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


@app.post("/api/bike-structure/predict", response_model=BikeStructurePredictionResponse)
async def predict_bike_structure_landmarks(
    file: UploadFile = File(...),
) -> BikeStructurePredictionResponse:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in IMAGE_SUFFIXES:
        raise HTTPException(status_code=400, detail="Please upload a jpg, png, webp, or bmp image.")

    temp_path: Path | None = None
    try:
        with NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            shutil.copyfileobj(file.file, temp_file)
            temp_path = Path(temp_file.name)

        return predict_bike_structure(temp_path)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


@app.post("/api/report", response_model=FittingReportResponse)
def generate_report(request: FittingReportRequest) -> FittingReportResponse:
    fallback = build_fitting_report(request)
    return build_agent_fitting_report(request, fallback)


@app.post("/api/bike-structure/feedback", response_model=BikeStructureFeedbackResponse)
def save_bike_structure_sample(
    request: BikeStructureFeedbackRequest,
) -> BikeStructureFeedbackResponse:
    try:
        return save_bike_structure_feedback(request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _parse_context(context: str | None) -> RiderContext | None:
    if not context:
        return None
    try:
        return RiderContext.model_validate(json.loads(context))
    except (json.JSONDecodeError, ValidationError) as exc:
        raise HTTPException(status_code=400, detail="Invalid rider context JSON.") from exc
