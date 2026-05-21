from __future__ import annotations

from app.schemas.analysis import (
    BikeGeometryEstimate,
    FittingReportRequest,
    FittingReportResponse,
    Recommendation,
    ReportAnalysisInput,
    ReportSection,
    RiderContext,
)


BIKE_LANDMARK_ORDER = [
    "bottom_bracket",
    "saddle_top",
    "saddle_nose",
    "handlebar_contact",
    "front_axle",
    "rear_axle",
]


def build_fitting_report(request: FittingReportRequest) -> FittingReportResponse:
    analysis = request.analysis
    geometry = request.geometry
    context = request.context

    recommendations = [
        *analysis.recommendations,
        *_geometry_recommendations(geometry),
        *_combined_recommendations(analysis, geometry, context),
    ]

    return FittingReportResponse(
        title=f"{analysis.filename} fitting 报告草稿",
        executive_summary=_executive_summary(analysis, geometry, context),
        sections=[
            _posture_section(analysis),
            _geometry_section(geometry),
            _context_section(context, analysis.context_summary),
            _next_steps_section(analysis, geometry),
        ],
        recommendations=_dedupe_recommendations(recommendations),
        agent_context=_agent_context(analysis, geometry, context),
        limitations=[
            "当前报告基于侧面视频、人体姿态角度、问卷和人工车身标点生成，只适合作为调试参考。",
            "普通视频存在透视误差；车身参数估算依赖轮轴距离和手动点位，不能替代实际量尺测量。",
            "膝部、锁片和左右摆动问题需要正面或后方视频补充；疼痛或伤病问题应咨询专业人士。",
        ],
    )


def _executive_summary(
    analysis: ReportAnalysisInput,
    geometry: BikeGeometryEstimate | None,
    context: RiderContext | None,
) -> str:
    quality = analysis.quality_label or ("有效帧充足" if analysis.frames_analyzed >= 60 else "有效帧偏少")
    goal = context.goal if context and context.goal else "当前骑行目标"
    geometry_state = "已加入车身标点估算" if _has_geometry(geometry) else "尚未加入完整车身标点"
    return (
        f"本次评分为 {analysis.score} 分，质量分层为“{quality}”。报告按“{goal}”解释姿态指标，"
        f"{geometry_state}，建议优先做小幅调整并重新拍摄对比。"
    )


def _posture_section(analysis: ReportAnalysisInput) -> ReportSection:
    metric_lines = [
        f"{metric.name}：{metric.value:.1f}{metric.unit}，状态 {metric.status}，参考：{metric.reference}"
        for metric in analysis.metrics
    ]
    body = "；".join(metric_lines) if metric_lines else "本次没有足够的人体姿态指标。"
    return ReportSection(title="人体姿态指标", body=body)


def _geometry_section(geometry: BikeGeometryEstimate | None) -> ReportSection:
    if not _has_geometry(geometry):
        return ReportSection(
            title="车身参数估算",
            body="尚未完成足够车身标点。建议在关键帧上标出五通、坐垫、车把和前后轮轴后再生成综合建议。",
        )

    assert geometry is not None
    rows = [
        _format_cm("轴距", geometry.wheelbase_cm),
        _format_cm("坐垫高度", geometry.saddle_height_cm),
        _format_cm("坐垫后移", geometry.saddle_setback_cm),
        _format_cm("把位 reach", geometry.handlebar_reach_cm),
        _format_cm("把位 drop", geometry.handlebar_drop_cm),
    ]
    return ReportSection(
        title="车身参数估算",
        body="；".join(row for row in rows if row),
    )


def _context_section(
    context: RiderContext | None,
    context_summary: list[str],
) -> ReportSection:
    if context_summary:
        return ReportSection(title="问卷上下文", body="；".join(context_summary))
    if context is None:
        return ReportSection(title="问卷上下文", body="未填写问卷，建议补充骑行目标和不适位置。")
    return ReportSection(title="问卷上下文", body="问卷已提交，但缺少具体信息。")


def _next_steps_section(
    analysis: ReportAnalysisInput,
    geometry: BikeGeometryEstimate | None,
) -> ReportSection:
    steps = []
    if analysis.quality_level in {"failed", "weak", "single_image"} or analysis.frames_analyzed < 60:
        steps.append("重新拍摄更稳定的侧面视频，确保全身和整车入镜")
    if not _has_geometry(geometry):
        steps.append("完成半自动车身标点，补齐五通、坐垫、车把和前后轮轴")
    steps.append("每次只调整一个变量，小幅改动后用同一机位重新拍摄对比")
    return ReportSection(title="下一步验证", body="；".join(steps))


def _geometry_recommendations(geometry: BikeGeometryEstimate | None) -> list[Recommendation]:
    if not _has_geometry(geometry):
        return [
            Recommendation(
                title="补齐车身标点后再判断车身设定",
                detail="当前还缺少完整车身几何估算。请先标出五通、坐垫、车把和前后轮轴，再结合人体角度判断坐垫高度和把位。",
                severity="info",
            )
        ]

    assert geometry is not None
    recommendations: list[Recommendation] = []

    if geometry.saddle_height_cm is not None and geometry.saddle_height_cm < 55:
        recommendations.append(
            Recommendation(
                title="坐垫高度估算偏低",
                detail="按当前轮轴比例尺估算，坐垫高度较低。若膝角也偏小，可以优先尝试小幅升高坐垫。",
                severity="warning",
            )
        )
    elif geometry.saddle_height_cm is not None and geometry.saddle_height_cm > 85:
        recommendations.append(
            Recommendation(
                title="坐垫高度估算偏高",
                detail="按当前轮轴比例尺估算，坐垫高度较高。若膝角也偏大，可以优先尝试小幅降低坐垫。",
                severity="warning",
            )
        )

    if geometry.handlebar_drop_cm is not None and geometry.handlebar_drop_cm > 10:
        recommendations.append(
            Recommendation(
                title="把位落差可能偏大",
                detail="当前标点显示车把明显低于坐垫。若目标偏舒适或存在腰背/手部不适，可考虑提高把位或缩短 reach。",
                severity="warning",
            )
        )
    elif geometry.handlebar_drop_cm is not None and geometry.handlebar_drop_cm < -2:
        recommendations.append(
            Recommendation(
                title="把位高于坐垫",
                detail="当前标点显示车把高于坐垫，更接近舒适或通勤设定。若追求效率，可在不影响舒适的前提下再评估前端高度。",
                severity="info",
            )
        )

    if geometry.handlebar_reach_cm is not None and geometry.handlebar_reach_cm > 55:
        recommendations.append(
            Recommendation(
                title="把位 reach 估算偏长",
                detail="五通到握持点的水平距离较长。若同时出现手臂过直、肩颈紧张或手麻，建议优先检查把立长度和握持位置。",
                severity="warning",
            )
        )

    if geometry.saddle_setback_cm is not None and abs(geometry.saddle_setback_cm) > 12:
        recommendations.append(
            Recommendation(
                title="坐垫前后位置值得复查",
                detail="坐垫鼻端相对五通的水平偏移较大。侧面标点只能粗略提示，正式调整前建议结合膝部感觉和实际量尺复核。",
                severity="info",
            )
        )

    return recommendations


def _combined_recommendations(
    analysis: ReportAnalysisInput,
    geometry: BikeGeometryEstimate | None,
    context: RiderContext | None,
) -> list[Recommendation]:
    recommendations: list[Recommendation] = []
    discomfort = " ".join(context.discomfort) if context else ""
    metric_status = {metric.name: metric.status for metric in analysis.metrics}

    if (
        geometry
        and geometry.handlebar_drop_cm is not None
        and geometry.handlebar_drop_cm > 10
        and ("腰" in discomfort or "背" in discomfort or "手麻" in discomfort)
    ):
        recommendations.append(
            Recommendation(
                title="把位落差与不适信息一致",
                detail="车身标点显示把位落差偏大，同时问卷提到腰背或手部不适。建议优先验证提高把位、缩短 reach 或调整握持姿势。",
                severity="warning",
            )
        )

    if (
        metric_status.get("膝关节最大伸展角") == "danger"
        and geometry
        and geometry.saddle_height_cm is not None
    ):
        recommendations.append(
            Recommendation(
                title="优先用膝角校准坐垫高度",
                detail="膝关节指标偏离较明显。车身高度估算可作为记录，但实际调整优先看膝角变化和踩踏感受。",
                severity="warning",
            )
        )

    return recommendations


def _agent_context(
    analysis: ReportAnalysisInput,
    geometry: BikeGeometryEstimate | None,
    context: RiderContext | None,
) -> list[str]:
    items = [
        f"文件：{analysis.filename}",
        f"评分：{analysis.score}",
        f"采集类型：{analysis.capture_type}",
        f"质量分层：{analysis.quality_label}（{analysis.quality_level}）",
        f"有效帧：{analysis.frames_analyzed}",
        f"采样帧：{analysis.sampled_frames}",
        f"摘要：{analysis.summary}",
    ]
    if analysis.valid_frame_ratio is not None:
        items.append(f"有效帧占比：{analysis.valid_frame_ratio:.1%}")
    items.extend(f"质量提示：{warning}" for warning in analysis.quality_warnings)
    items.extend(analysis.context_summary)
    if context and context.notes:
        items.append(f"用户补充：{context.notes}")
    if _has_geometry(geometry):
        assert geometry is not None
        items.extend(
            item
            for item in [
                _format_cm("轴距", geometry.wheelbase_cm),
                _format_cm("坐垫高度", geometry.saddle_height_cm),
                _format_cm("坐垫后移", geometry.saddle_setback_cm),
                _format_cm("把位 reach", geometry.handlebar_reach_cm),
                _format_cm("把位 drop", geometry.handlebar_drop_cm),
            ]
            if item
        )
    if geometry and geometry.landmarks:
        items.extend(_landmark_context_lines(geometry))
    return items


def _has_geometry(geometry: BikeGeometryEstimate | None) -> bool:
    return bool(
        geometry
        and geometry.wheelbase_cm
        and (
            geometry.saddle_height_cm is not None
            or geometry.handlebar_reach_cm is not None
            or geometry.handlebar_drop_cm is not None
        )
    )


def _format_cm(label: str, value: float | None) -> str:
    if value is None:
        return ""
    return f"{label}：{value:.1f} cm"


def _landmark_context_lines(geometry: BikeGeometryEstimate) -> list[str]:
    lines = [
        f"bike_landmark_count: {len(geometry.landmarks)}",
        "bike_landmark_coordinates: normalized image coordinates after manual adjustment",
    ]
    for key in BIKE_LANDMARK_ORDER:
        point = geometry.landmarks.get(key)
        if point is None:
            continue
        lines.append(
            f"bike_landmark:{key}: x={point.x:.4f}, y={point.y:.4f}, confidence={point.confidence:.2f}"
        )
    return lines


def _dedupe_recommendations(recommendations: list[Recommendation]) -> list[Recommendation]:
    seen: set[str] = set()
    deduped: list[Recommendation] = []
    for recommendation in recommendations:
        if recommendation.title in seen:
            continue
        seen.add(recommendation.title)
        deduped.append(recommendation)
    return deduped
