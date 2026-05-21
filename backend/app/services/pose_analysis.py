from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from statistics import mean
import base64

import cv2
import mediapipe as mp
import numpy as np

from app.schemas.analysis import (
    AnalysisResponse,
    AngleMetric,
    AngleSample,
    Recommendation,
    RiderContext,
)
from app.services.geometry import Point, angle_between, trunk_angle


mp_pose = mp.solutions.pose
mp_drawing = mp.solutions.drawing_utils
mp_styles = mp.solutions.drawing_styles

MAX_SAMPLED_FRAMES = 90
MIN_VISIBILITY = 0.35


@dataclass
class FrameAngles:
    frame_index: int
    timestamp: float
    side: str
    knee: float
    hip: float
    trunk: float
    elbow: float


def analyze_video_file(
    video_path: Path,
    filename: str,
    context: RiderContext | None = None,
) -> AnalysisResponse:
    if not video_path.exists() or video_path.stat().st_size == 0:
        raise ValueError("上传的视频为空或无法读取。")

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise ValueError("无法打开视频，请确认文件格式是否正确。")

    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    fps = float(capture.get(cv2.CAP_PROP_FPS) or 0)
    if fps <= 1:
        fps = 30.0

    duration = round(frame_count / fps, 2) if frame_count > 0 else None
    sample_indexes = _sample_frame_indexes(frame_count)

    frames: list[FrameAngles] = []
    preview_image: str | None = None
    best_knee_angle = -1.0

    with mp_pose.Pose(
        static_image_mode=False,
        model_complexity=1,
        smooth_landmarks=True,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    ) as pose:
        for frame_index in sample_indexes:
            capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
            ok, frame = capture.read()
            if not ok:
                continue

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = pose.process(rgb)
            angles = _extract_angles(result.pose_landmarks, frame_index, frame_index / fps)
            if angles is None:
                continue

            frames.append(angles)
            if angles.knee > best_knee_angle:
                best_knee_angle = angles.knee
                preview_image = _encode_preview(frame, result.pose_landmarks)

    capture.release()

    if not frames:
        quality = _quality_assessment("video", 0, len(sample_indexes), [])
        return AnalysisResponse(
            filename=filename,
            score=0,
            summary="未能从视频中稳定识别人体姿态。请上传侧面拍摄、光线清晰、全身入镜的视频。",
            context_summary=_context_summary(context),
            metrics=[],
            recommendations=[
                Recommendation(
                    title="重新拍摄侧面视频",
                    detail="建议手机固定在自行车侧面，拍摄 10-20 秒，确保肩、髋、膝、踝和脚部都在画面内。",
                    severity="warning",
                )
            ],
            capture_type="video",
            quality_level=quality["level"],
            quality_label=quality["label"],
            quality_warnings=quality["warnings"],
            sampled_frames=len(sample_indexes),
            frames_analyzed=0,
            valid_frame_ratio=quality["valid_frame_ratio"],
            duration_seconds=duration,
            preview_image=None,
            angle_series=[],
        )

    return _build_response(
        filename,
        frames,
        duration,
        preview_image,
        context,
        capture_type="video",
        sampled_frames=len(sample_indexes),
    )


def analyze_image_file(
    image_path: Path,
    filename: str,
    context: RiderContext | None = None,
) -> AnalysisResponse:
    if not image_path.exists() or image_path.stat().st_size == 0:
        raise ValueError("上传的图片为空或无法读取。")

    frame = _read_image(image_path)
    if frame is None:
        raise ValueError("无法打开图片，请确认文件格式是否正确。")

    with mp_pose.Pose(
        static_image_mode=True,
        model_complexity=1,
        smooth_landmarks=False,
        min_detection_confidence=0.5,
    ) as pose:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = pose.process(rgb)
        angles = _extract_angles(result.pose_landmarks, 0, 0.0)

    if angles is None:
        quality = _quality_assessment("image", 0, 1, [])
        return AnalysisResponse(
            filename=filename,
            score=0,
            summary="未能从图片中稳定识别人体姿态。请上传侧面拍摄、光线清晰、全身和整车入镜的图片。",
            context_summary=_context_summary(context),
            metrics=[],
            recommendations=[
                Recommendation(
                    title="重新拍摄侧面图片",
                    detail="建议手机固定在自行车侧面，尽量让骑手占据画面主体，肩、髋、膝、踝、手臂和车身都清楚可见。",
                    severity="warning",
                )
            ],
            capture_type="image",
            quality_level=quality["level"],
            quality_label=quality["label"],
            quality_warnings=quality["warnings"],
            sampled_frames=1,
            frames_analyzed=0,
            valid_frame_ratio=quality["valid_frame_ratio"],
            duration_seconds=None,
            preview_image=None,
            angle_series=[],
        )

    preview_image = _encode_preview(frame, result.pose_landmarks)
    return _build_response(
        filename,
        [angles],
        None,
        preview_image,
        context,
        capture_type="image",
        sampled_frames=1,
    )


def _sample_frame_indexes(frame_count: int) -> list[int]:
    if frame_count <= 0:
        return []
    if frame_count <= MAX_SAMPLED_FRAMES:
        return list(range(frame_count))
    return sorted(set(np.linspace(0, frame_count - 1, MAX_SAMPLED_FRAMES, dtype=int).tolist()))


def _read_image(image_path: Path) -> np.ndarray | None:
    data = np.fromfile(str(image_path), dtype=np.uint8)
    if data.size == 0:
        return None
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def _extract_angles(
    pose_landmarks: mp.framework.formats.landmark_pb2.NormalizedLandmarkList | None,
    frame_index: int,
    timestamp: float,
) -> FrameAngles | None:
    if pose_landmarks is None:
        return None

    landmarks = pose_landmarks.landmark
    side = _choose_visible_side(landmarks)
    indexes = _side_indexes(side)

    if any(landmarks[index].visibility < MIN_VISIBILITY for index in indexes.values()):
        return None

    shoulder = _point(landmarks[indexes["shoulder"]])
    elbow = _point(landmarks[indexes["elbow"]])
    wrist = _point(landmarks[indexes["wrist"]])
    hip = _point(landmarks[indexes["hip"]])
    knee = _point(landmarks[indexes["knee"]])
    ankle = _point(landmarks[indexes["ankle"]])

    frame_angles = FrameAngles(
        frame_index=frame_index,
        timestamp=round(timestamp, 2),
        side=side,
        knee=round(angle_between(hip, knee, ankle), 1),
        hip=round(angle_between(shoulder, hip, knee), 1),
        trunk=round(trunk_angle(shoulder, hip), 1),
        elbow=round(angle_between(shoulder, elbow, wrist), 1),
    )

    if not _angles_are_plausible(frame_angles):
        return None

    return frame_angles


def _angles_are_plausible(angles: FrameAngles) -> bool:
    return (
        60 <= angles.knee <= 178
        and 25 <= angles.hip <= 160
        and 10 <= angles.trunk <= 85
        and 70 <= angles.elbow <= 178
    )


def _choose_visible_side(landmarks: list[mp.framework.formats.landmark_pb2.NormalizedLandmark]) -> str:
    left = _visibility_score(landmarks, "left")
    right = _visibility_score(landmarks, "right")
    return "left" if left >= right else "right"


def _visibility_score(
    landmarks: list[mp.framework.formats.landmark_pb2.NormalizedLandmark],
    side: str,
) -> float:
    indexes = _side_indexes(side)
    return mean(landmarks[index].visibility for index in indexes.values())


def _side_indexes(side: str) -> dict[str, int]:
    prefix = "LEFT" if side == "left" else "RIGHT"
    return {
        "shoulder": getattr(mp_pose.PoseLandmark, f"{prefix}_SHOULDER").value,
        "elbow": getattr(mp_pose.PoseLandmark, f"{prefix}_ELBOW").value,
        "wrist": getattr(mp_pose.PoseLandmark, f"{prefix}_WRIST").value,
        "hip": getattr(mp_pose.PoseLandmark, f"{prefix}_HIP").value,
        "knee": getattr(mp_pose.PoseLandmark, f"{prefix}_KNEE").value,
        "ankle": getattr(mp_pose.PoseLandmark, f"{prefix}_ANKLE").value,
    }


def _point(landmark: mp.framework.formats.landmark_pb2.NormalizedLandmark) -> Point:
    return (float(landmark.x), float(landmark.y))


def _encode_preview(
    frame: np.ndarray,
    pose_landmarks: mp.framework.formats.landmark_pb2.NormalizedLandmarkList | None,
) -> str | None:
    if pose_landmarks is None:
        return None

    annotated = frame.copy()
    mp_drawing.draw_landmarks(
        annotated,
        pose_landmarks,
        mp_pose.POSE_CONNECTIONS,
        landmark_drawing_spec=mp_styles.get_default_pose_landmarks_style(),
    )
    ok, buffer = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
    if not ok:
        return None
    return "data:image/jpeg;base64," + base64.b64encode(buffer).decode("ascii")


def _build_response(
    filename: str,
    frames: list[FrameAngles],
    duration: float | None,
    preview_image: str | None,
    context: RiderContext | None,
    capture_type: str,
    sampled_frames: int,
) -> AnalysisResponse:
    knee_values = [frame.knee for frame in frames]
    hip_values = [frame.hip for frame in frames]
    knee_raw_min = min(knee_values)
    knee_raw_max = max(knee_values)
    hip_raw_min = min(hip_values)
    hip_raw_max = max(hip_values)
    knee_max = _percentile(knee_values, 90)
    hip_min = _percentile(hip_values, 10)
    trunk_avg = mean(frame.trunk for frame in frames)
    elbow_avg = mean(frame.elbow for frame in frames)
    score = _score_posture(knee_max, hip_min, trunk_avg, elbow_avg)
    quality = _quality_assessment(capture_type, len(frames), sampled_frames, knee_values)

    metrics = [
        AngleMetric(
            name="膝关节最大伸展角",
            value=round(knee_max, 1),
            status=_knee_status(knee_max),
            reference="普通骑行参考区间 140-155 deg，按有效帧 90 分位估计",
        ),
        AngleMetric(
            name="髋关节最小角",
            value=round(hip_min, 1),
            status="watch" if hip_min < 45 else "normal",
            reference="按有效帧 10 分位估计，过小可能说明髋部压缩明显",
        ),
        AngleMetric(
            name="背部平均前倾角",
            value=round(trunk_avg, 1),
            status="watch" if trunk_avg < 25 or trunk_avg > 65 else "normal",
            reference="角度越小越接近激进骑姿",
        ),
        AngleMetric(
            name="肘关节平均角",
            value=round(elbow_avg, 1),
            status="watch" if elbow_avg > 165 or elbow_avg < 130 else "normal",
            reference="手臂略微弯曲通常更利于缓冲",
        ),
    ]

    return AnalysisResponse(
        filename=filename,
        score=score,
        summary=_summary(score, len(frames)),
        context_summary=_context_summary(context),
        metrics=metrics,
        recommendations=[
            *_quality_recommendations(quality),
            *_recommendations(knee_max, hip_min, trunk_avg, elbow_avg),
            *_context_recommendations(context),
        ],
        capture_type=capture_type,
        quality_level=quality["level"],
        quality_label=quality["label"],
        quality_warnings=quality["warnings"],
        sampled_frames=sampled_frames,
        frames_analyzed=len(frames),
        valid_frame_ratio=quality["valid_frame_ratio"],
        duration_seconds=duration,
        preview_image=preview_image,
        angle_series=[
            AngleSample(
                frame_index=frame.frame_index,
                timestamp=frame.timestamp,
                side=frame.side,
                knee=frame.knee,
                hip=frame.hip,
                trunk=frame.trunk,
                elbow=frame.elbow,
            )
            for frame in frames
        ],
        knee_raw_min=round(knee_raw_min, 1),
        knee_raw_max=round(knee_raw_max, 1),
        hip_raw_min=round(hip_raw_min, 1),
        hip_raw_max=round(hip_raw_max, 1),
    )


def _percentile(values: list[float], percentile: float) -> float:
    return round(float(np.percentile(np.array(values, dtype=float), percentile)), 1)


def _quality_assessment(
    capture_type: str,
    valid_frames: int,
    sampled_frames: int,
    knee_values: list[float],
) -> dict[str, object]:
    valid_frame_ratio = round(valid_frames / sampled_frames, 3) if sampled_frames > 0 else None
    warnings: list[str] = []

    if valid_frames == 0:
        return {
            "level": "failed",
            "label": "建议重拍",
            "warnings": ["没有稳定识别到人体姿态，请重新拍摄侧面影像。"],
            "valid_frame_ratio": valid_frame_ratio,
        }

    if capture_type == "image":
        return {
            "level": "single_image",
            "label": "初筛提示",
            "warnings": [
                "单张图片只有 1 个姿态帧，只适合初筛和车身标点入口，不适合定案。",
            ],
            "valid_frame_ratio": valid_frame_ratio,
        }

    if valid_frames >= 60 and (valid_frame_ratio is None or valid_frame_ratio >= 0.5):
        level = "excellent"
        label = "正式建议"
    elif valid_frames >= 20:
        level = "usable"
        label = "方向性建议"
    elif valid_frames >= 5:
        level = "weak"
        label = "初筛提示"
    else:
        level = "failed"
        label = "建议重拍"

    if valid_frames < 20:
        warnings.append("有效姿态帧偏少，报告只能作为方向性参考。")
    elif valid_frames < 60:
        warnings.append("有效姿态帧未达到正式建议标准，适合先做初筛。")

    if valid_frame_ratio is not None and valid_frame_ratio < 0.35:
        warnings.append("可用姿态帧占比较低，可能存在遮挡、远景或非侧面拍摄问题。")

    if len(knee_values) > 1 and max(knee_values) - min(knee_values) < 15:
        warnings.append("膝角变化范围较小，视频可能没有覆盖完整踩踏相位。")

    return {
        "level": level,
        "label": label,
        "warnings": warnings,
        "valid_frame_ratio": valid_frame_ratio,
    }


def _quality_recommendations(quality: dict[str, object]) -> list[Recommendation]:
    level = quality["level"]
    warnings = quality["warnings"]

    if not warnings:
        return []

    severity = "danger" if level == "failed" else "warning" if level in {"weak", "single_image"} else "info"
    title = "先确认采集质量" if level != "failed" else "重新拍摄后再分析"
    return [
        Recommendation(
            title=title,
            detail="；".join(str(item) for item in warnings),
            severity=severity,
        )
    ]


def _context_summary(context: RiderContext | None) -> list[str]:
    if context is None:
        return ["未填写骑行问卷；当前报告只根据视频姿态角度生成。"]

    items: list[str] = []
    if context.bike_type:
        items.append(f"车型：{context.bike_type}")
    if context.goal:
        items.append(f"目标：{context.goal}")
    if context.ride_frequency:
        items.append(f"频率：{context.ride_frequency}")
    if context.discomfort:
        items.append(f"不适位置：{', '.join(context.discomfort)}")
    if context.recent_changes:
        items.append(f"近期改动：{context.recent_changes}")
    if context.notes:
        items.append(f"备注：{context.notes}")
    return items or ["问卷已提交，但没有填写具体上下文。"]


def _score_posture(knee_max: float, hip_min: float, trunk_avg: float, elbow_avg: float) -> int:
    score = 100.0

    if knee_max < 140:
        score -= min(28, (140 - knee_max) * 2.2)
    elif knee_max > 155:
        score -= min(28, (knee_max - 155) * 2.2)

    if hip_min < 45:
        score -= min(16, (45 - hip_min) * 1.1)
    if trunk_avg < 25:
        score -= min(12, (25 - trunk_avg) * 0.8)
    elif trunk_avg > 65:
        score -= min(10, (trunk_avg - 65) * 0.6)
    if elbow_avg > 165:
        score -= min(14, (elbow_avg - 165) * 0.9)
    elif elbow_avg < 130:
        score -= min(10, (130 - elbow_avg) * 0.5)

    return max(0, min(100, round(score)))


def _knee_status(knee_max: float) -> str:
    if 140 <= knee_max <= 155:
        return "normal"
    if knee_max < 132 or knee_max > 163:
        return "danger"
    return "watch"


def _summary(score: int, frame_count: int) -> str:
    if score >= 85:
        level = "整体骑姿较稳定"
    elif score >= 70:
        level = "骑姿整体可用，但存在可优化指标"
    else:
        level = "骑姿存在明显偏离，建议重新拍摄并结合建议检查车辆设定"
    return f"{level}。本次成功分析 {frame_count} 个有效姿态帧。"


def _recommendations(
    knee_max: float,
    hip_min: float,
    trunk_avg: float,
    elbow_avg: float,
) -> list[Recommendation]:
    recommendations: list[Recommendation] = []

    if knee_max < 140:
        recommendations.append(
            Recommendation(
                title="坐垫可能偏低",
                detail="膝关节最大伸展角低于参考区间，踩踏最低点附近腿部伸展不足。可以尝试小幅升高坐垫后重新拍摄对比。",
                severity="warning",
            )
        )
    elif knee_max > 155:
        recommendations.append(
            Recommendation(
                title="坐垫可能偏高",
                detail="膝关节最大伸展角高于参考区间，可能出现脚尖下压或骨盆晃动。可以尝试小幅降低坐垫。",
                severity="warning",
            )
        )
    else:
        recommendations.append(
            Recommendation(
                title="坐垫高度初步合理",
                detail="膝关节最大伸展角处于当前参考区间内，暂不建议大幅调整坐垫高度。",
                severity="info",
            )
        )

    if hip_min < 45:
        recommendations.append(
            Recommendation(
                title="髋部角度偏小",
                detail="髋关节角度较小，说明骑姿可能比较压缩。若长距离骑行不舒适，可以检查把位高度、reach 或坐垫前后位置。",
                severity="warning",
            )
        )

    if trunk_avg < 25:
        recommendations.append(
            Recommendation(
                title="上身前倾较激进",
                detail="背部前倾角较低，更接近竞速姿态。若出现腰背不适，可以考虑提高把位或缩短 reach。",
                severity="warning",
            )
        )
    elif trunk_avg > 65:
        recommendations.append(
            Recommendation(
                title="上身姿态偏直立",
                detail="背部前倾角较大，通勤场景可以接受；若追求效率，可以结合舒适度适当降低前端或调整坐姿。",
                severity="info",
            )
        )

    if elbow_avg > 165:
        recommendations.append(
            Recommendation(
                title="手臂可能过直",
                detail="肘关节平均角偏大，手臂缓冲空间较少。可以检查把位距离，骑行时保持肘部自然微弯。",
                severity="warning",
            )
        )
    elif elbow_avg < 130:
        recommendations.append(
            Recommendation(
                title="手臂弯曲较多",
                detail="肘关节平均角较小，可能说明上肢空间偏短。可以结合肩颈舒适度检查把位设置。",
                severity="info",
            )
        )

    return recommendations


def _context_recommendations(context: RiderContext | None) -> list[Recommendation]:
    if context is None:
        return []

    recommendations: list[Recommendation] = []
    discomfort_text = " ".join(context.discomfort)

    if "腰" in discomfort_text or "背" in discomfort_text:
        recommendations.append(
            Recommendation(
                title="结合腰背不适检查上身空间",
                detail="你提到了腰背不适。除了坐垫高度，还应结合髋角、背角和肘角检查把位高度、reach 和核心稳定性。",
                severity="warning",
            )
        )

    if "手麻" in discomfort_text or "肩" in discomfort_text or "颈" in discomfort_text:
        recommendations.append(
            Recommendation(
                title="结合上肢不适检查把位压力",
                detail="你提到了手、肩或颈部不适。若肘部过直或背部前倾明显，可能需要检查把位距离、把高和握把姿势。",
                severity="warning",
            )
        )

    if "膝" in discomfort_text:
        recommendations.append(
            Recommendation(
                title="结合膝部不适优先复查坐垫和锁片",
                detail="你提到了膝部不适。侧面视频可初步检查坐垫高度；锁片位置和膝盖左右轨迹需要正面/后方视频或专业评估。",
                severity="warning",
            )
        )

    if "舒适" in context.goal or "长距离" in context.goal or "comfort" in context.goal.lower():
        recommendations.append(
            Recommendation(
                title="按舒适目标解释骑姿",
                detail="你的目标偏舒适或长距离。报告应优先降低持续压力和不适风险，而不是追求更低、更激进的空气动力姿态。",
                severity="info",
            )
        )

    return recommendations
