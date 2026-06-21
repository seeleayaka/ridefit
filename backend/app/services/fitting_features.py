from __future__ import annotations

from app.schemas.analysis import (
    BikeGeometryEstimate,
    FittingReportRequest,
    ReportAnalysisInput,
    RiderContext,
)


METRIC_ALIASES = {
    "膝关节最大伸展角": "knee_max_internal_angle",
    "髋关节最小角": "hip_min_angle",
    "背部平均前倾角": "trunk_avg_angle",
    "肘关节平均角": "elbow_avg_angle",
}

METRIC_ORDER = [
    "knee_max_internal_angle",
    "hip_min_angle",
    "trunk_avg_angle",
    "elbow_avg_angle",
]


def extract_fitting_features(request: FittingReportRequest) -> dict[str, object]:
    analysis = request.analysis
    context = request.context
    geometry = request.geometry
    metrics = _metric_values(analysis)

    return {
        "score": analysis.score,
        "quality_level": analysis.quality_level,
        "sampled_frames": analysis.sampled_frames,
        "frames_analyzed": analysis.frames_analyzed,
        "valid_frame_ratio": analysis.valid_frame_ratio or 0.0,
        "knee_max_internal_angle": metrics.get("knee_max_internal_angle", 0.0),
        "hip_min_angle": metrics.get("hip_min_angle", 0.0),
        "trunk_avg_angle": metrics.get("trunk_avg_angle", 0.0),
        "elbow_avg_angle": metrics.get("elbow_avg_angle", 0.0),
        "bike_type": context.bike_type if context else "",
        "goal": context.goal if context else "",
        "discomfort": list(context.discomfort) if context else [],
        "saddle_height_cm": _number_or_none(geometry.saddle_height_cm if geometry else None),
        "saddle_setback_cm": _number_or_none(geometry.saddle_setback_cm if geometry else None),
        "handlebar_reach_cm": _number_or_none(geometry.handlebar_reach_cm if geometry else None),
        "handlebar_drop_cm": _number_or_none(geometry.handlebar_drop_cm if geometry else None),
        "completed_landmark_count": len(geometry.completed_points) if geometry else 0,
    }


def _metric_values(analysis: ReportAnalysisInput) -> dict[str, float]:
    values: dict[str, float] = {}
    for index, metric in enumerate(analysis.metrics):
        key = METRIC_ALIASES.get(metric.name)
        if key is None and index < len(METRIC_ORDER):
            key = METRIC_ORDER[index]
        if key:
            values[key] = float(metric.value)
    return values


def _number_or_none(value: float | None) -> float | None:
    return None if value is None else float(value)


def symptom_text(context: RiderContext | None) -> str:
    if context is None:
        return ""
    return " ".join([*context.discomfort, context.notes or "", context.recent_changes or ""]).strip()


def has_geometry(geometry: BikeGeometryEstimate | None) -> bool:
    return bool(
        geometry
        and geometry.wheelbase_cm
        and (
            geometry.saddle_height_cm is not None
            or geometry.handlebar_reach_cm is not None
            or geometry.handlebar_drop_cm is not None
        )
    )
