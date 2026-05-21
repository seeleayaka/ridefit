from pydantic import BaseModel, Field


class RiderContext(BaseModel):
    bike_type: str = ""
    goal: str = ""
    ride_frequency: str = ""
    discomfort: list[str] = Field(default_factory=list)
    recent_changes: str = ""
    notes: str = ""


class AngleMetric(BaseModel):
    name: str
    value: float
    unit: str = "deg"
    status: str
    reference: str


class Recommendation(BaseModel):
    title: str
    detail: str
    severity: str = Field(pattern="^(info|warning|danger)$")


class AngleSample(BaseModel):
    frame_index: int
    timestamp: float
    side: str
    knee: float
    hip: float
    trunk: float
    elbow: float


class BikeStructureKeypoint(BaseModel):
    x: float
    y: float
    confidence: float


class AnalysisResponse(BaseModel):
    filename: str
    score: int
    summary: str
    context_summary: list[str] = Field(default_factory=list)
    metrics: list[AngleMetric]
    recommendations: list[Recommendation]
    capture_type: str = Field(default="video", pattern="^(video|image)$")
    quality_level: str = Field(
        default="weak",
        pattern="^(excellent|usable|weak|failed|single_image)$",
    )
    quality_label: str = "初筛提示"
    quality_warnings: list[str] = Field(default_factory=list)
    sampled_frames: int = 0
    frames_analyzed: int = 0
    valid_frame_ratio: float | None = None
    duration_seconds: float | None = None
    preview_image: str | None = None
    angle_series: list[AngleSample] = Field(default_factory=list)
    knee_raw_min: float | None = None
    knee_raw_max: float | None = None
    hip_raw_min: float | None = None
    hip_raw_max: float | None = None


class BikeGeometryEstimate(BaseModel):
    wheelbase_cm: float | None = None
    saddle_height_cm: float | None = None
    saddle_setback_cm: float | None = None
    handlebar_reach_cm: float | None = None
    handlebar_drop_cm: float | None = None
    scale_reference_cm: float | None = None
    completed_points: list[str] = Field(default_factory=list)
    landmarks: dict[str, BikeStructureKeypoint] = Field(default_factory=dict)


class BikeStructurePrediction(BaseModel):
    box_confidence: float
    mean_keypoint_confidence: float
    score: float
    bbox: list[float]
    landmarks: dict[str, BikeStructureKeypoint]


class BikeStructurePredictionResponse(BaseModel):
    detection_count: int
    selected: BikeStructurePrediction | None = None
    warnings: list[str] = Field(default_factory=list)


class ReportAnalysisInput(BaseModel):
    filename: str
    score: int
    summary: str
    context_summary: list[str] = Field(default_factory=list)
    metrics: list[AngleMetric] = Field(default_factory=list)
    recommendations: list[Recommendation] = Field(default_factory=list)
    capture_type: str = Field(default="video", pattern="^(video|image)$")
    quality_level: str = Field(
        default="weak",
        pattern="^(excellent|usable|weak|failed|single_image)$",
    )
    quality_label: str = "初筛提示"
    quality_warnings: list[str] = Field(default_factory=list)
    sampled_frames: int = 0
    frames_analyzed: int = 0
    valid_frame_ratio: float | None = None
    duration_seconds: float | None = None


class FittingReportRequest(BaseModel):
    analysis: ReportAnalysisInput
    context: RiderContext | None = None
    geometry: BikeGeometryEstimate | None = None


class BikeStructureFeedbackRequest(BaseModel):
    filename: str
    image_data_url: str
    context: RiderContext | None = None
    geometry: BikeGeometryEstimate
    prediction: BikeStructurePredictionResponse | None = None
    note: str = ""


class BikeStructureFeedbackResponse(BaseModel):
    saved: bool
    sample_id: str
    image_path: str
    metadata_path: str


class ReportSection(BaseModel):
    title: str
    body: str


class FittingReportResponse(BaseModel):
    title: str
    executive_summary: str
    sections: list[ReportSection]
    recommendations: list[Recommendation]
    agent_context: list[str]
    limitations: list[str]
