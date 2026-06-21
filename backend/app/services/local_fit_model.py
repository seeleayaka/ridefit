from __future__ import annotations

from collections import Counter
import json
import math
from pathlib import Path
from typing import Any

from app.schemas.analysis import (
    FittingReportRequest,
    FittingReportResponse,
    Recommendation,
    ReportSection,
)
from app.services.fitting_features import extract_fitting_features


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MODEL_PATH = PROJECT_ROOT / "backend" / "models" / "local_fit_decision_model.json"

QUALITY_LEVELS = ["failed", "weak", "single_image", "usable", "excellent"]
BIKE_TYPES = ["公路车", "山地车", "Gravel", "通勤车", "室内骑行台"]
GOALS = ["舒适和长距离", "竞速效率", "通勤实用", "恢复训练", "综合平衡"]
SYMPTOM_GROUPS = {
    "knee": ["膝", "前膝", "后膝", "knee"],
    "back_hip": ["腰", "背", "髋", "hip", "back"],
    "upper_body": ["手麻", "手", "肩", "颈", "neck", "shoulder", "numb"],
    "saddle": ["坐垫痛", "saddle"],
    "foot": ["脚麻", "脚", "foot", "cleat"],
}

LABEL_KEYS = ["need_retake", "saddle_action", "cockpit_action", "priority", "severity"]

NUMERIC_FEATURES = [
    "score",
    "sampled_frames",
    "frames_analyzed",
    "valid_frame_ratio",
    "knee_max_internal_angle",
    "hip_min_angle",
    "trunk_avg_angle",
    "elbow_avg_angle",
    "saddle_height_cm",
    "saddle_height_missing",
    "saddle_setback_cm",
    "saddle_setback_missing",
    "handlebar_reach_cm",
    "handlebar_reach_missing",
    "handlebar_drop_cm",
    "handlebar_drop_missing",
    "completed_landmark_count",
]


def build_local_model_report(
    request: FittingReportRequest,
    fallback: FittingReportResponse,
) -> FittingReportResponse | None:
    decision = predict_local_fit_decision(request)
    if decision is None:
        return None

    analysis = request.analysis
    labels = decision["labels"]
    confidence = float(decision["confidence"])
    top_rules = ", ".join(decision["matched_leaf_rules"][:3]) or "local_tree"

    recommendations = _recommendations_from_labels(labels, fallback.recommendations)
    sections = [
        ReportSection(
            title="本地小模型判断",
            body=_decision_body(labels, confidence),
        ),
        *fallback.sections,
    ]
    context = [
        f"报告来源：本地小模型 fallback（decision_tree_json，confidence={confidence:.2f}）",
        f"本地模型叶子规则：{top_rules}",
        *fallback.agent_context,
    ]
    return FittingReportResponse(
        title=f"{analysis.filename} fitting 报告（本地小模型）",
        executive_summary=_executive_summary(labels, confidence, fallback.executive_summary),
        sections=sections,
        recommendations=_dedupe_recommendations(recommendations),
        agent_context=context,
        limitations=[
            "本地小模型只输出结构化 fitting 决策，再由模板生成文字；它不直接理解视频，也不替代专业 bike fitting。",
            *fallback.limitations,
        ],
    )


def predict_local_fit_decision(
    request: FittingReportRequest,
    model_path: Path = DEFAULT_MODEL_PATH,
) -> dict[str, Any] | None:
    features = extract_fitting_features(request)
    guardrail = _guardrail_decision(features)
    if guardrail is not None:
        return {
            "labels": guardrail["labels"],
            "confidence": 1.0,
            "matched_leaf_rules": [guardrail["rule_id"], "local_guardrail"],
        }

    if not model_path.exists():
        return None

    model = json.loads(model_path.read_text(encoding="utf-8"))
    vector = vectorize_features(features, model["feature_names"])

    labels: dict[str, Any] = {}
    confidences: list[float] = []
    matched_leaf_rules: list[str] = []
    for key in LABEL_KEYS:
        tree = model["trees"][key]
        value, confidence, rule_id = predict_tree(tree, vector)
        labels[key] = _coerce_label_value(key, value)
        confidences.append(confidence)
        if rule_id:
            matched_leaf_rules.append(rule_id)

    return {
        "labels": labels,
        "confidence": sum(confidences) / len(confidences) if confidences else 0.0,
        "matched_leaf_rules": matched_leaf_rules,
    }


def _guardrail_decision(features: dict[str, Any]) -> dict[str, Any] | None:
    quality_level = str(features.get("quality_level") or "")
    frames_analyzed = int(_float(features.get("frames_analyzed"), 0.0))
    knee = _float(features.get("knee_max_internal_angle"), 0.0)
    hip = _float(features.get("hip_min_angle"), 0.0)
    trunk = _float(features.get("trunk_avg_angle"), 0.0)
    elbow = _float(features.get("elbow_avg_angle"), 0.0)
    goal = str(features.get("goal") or "")
    discomfort = " ".join(str(item) for item in features.get("discomfort") or [])
    handlebar_reach = features.get("handlebar_reach_cm")
    handlebar_drop = features.get("handlebar_drop_cm")

    if quality_level in {"failed", "weak", "single_image"} or frames_analyzed < 20:
        return _guardrail(
            "quality_blocks_advice",
            need_retake=True,
            saddle_action="unknown",
            cockpit_action="unknown",
            priority="quality",
            severity="danger" if quality_level == "failed" else "warning",
        )

    has_knee_symptom = _has_any(discomfort, SYMPTOM_GROUPS["knee"])
    has_back_hip_symptom = _has_any(discomfort, SYMPTOM_GROUPS["back_hip"])
    has_upper_body_symptom = _has_any(discomfort, SYMPTOM_GROUPS["upper_body"])
    has_any_symptom = bool(discomfort.strip())
    comfort_goal = (
        not goal
        or _contains_any(goal, ["舒适", "长距离", "恢复", "通勤", "comfort", "endurance", "recovery"])
    )
    racing_goal = _contains_any(goal, ["竞速", "效率", "比赛", "racing", "race", "aero"])

    if (
        handlebar_drop is not None
        and float(handlebar_drop) > 10.0
        and (has_back_hip_symptom or has_upper_body_symptom)
    ):
        return _guardrail(
            "large_drop_comfort_symptoms",
            need_retake=False,
            saddle_action="unknown",
            cockpit_action="reduce_drop",
            priority="cockpit",
            severity="warning",
        )

    if (
        handlebar_reach is not None
        and float(handlebar_reach) > 55.0
        and (elbow > 165.0 or has_upper_body_symptom)
    ):
        return _guardrail(
            "long_reach_or_straight_elbow",
            need_retake=False,
            saddle_action="unknown",
            cockpit_action="shorten_reach",
            priority="cockpit",
            severity="warning",
        )

    if elbow > 165.0 and has_upper_body_symptom:
        return _guardrail(
            "straight_elbow_upper_body_reach",
            need_retake=False,
            saddle_action="unknown",
            cockpit_action="shorten_reach",
            priority="cockpit",
            severity="warning",
        )

    if hip < 45.0 and (trunk < 25.0 or has_back_hip_symptom):
        return _guardrail(
            "hip_compressed_cockpit_check",
            need_retake=False,
            saddle_action="unknown",
            cockpit_action="reduce_drop" if comfort_goal or has_back_hip_symptom else "monitor",
            priority="cockpit",
            severity="warning",
        )

    if knee < 140.0:
        return _guardrail(
            "knee_low_raise_saddle",
            need_retake=False,
            saddle_action="raise",
            cockpit_action="unknown",
            priority="saddle",
            severity="warning",
        )

    if knee > 155.0:
        return _guardrail(
            "knee_high_lower_saddle",
            need_retake=False,
            saddle_action="lower",
            cockpit_action="unknown",
            priority="saddle",
            severity="warning",
        )

    if trunk < 25.0 and racing_goal and not has_any_symptom:
        return _guardrail(
            "low_trunk_racing_no_symptoms",
            need_retake=False,
            saddle_action="unknown",
            cockpit_action="monitor",
            priority="general",
            severity="info",
        )

    if has_knee_symptom or has_any_symptom:
        return _guardrail(
            "symptoms_but_angles_normal",
            need_retake=False,
            saddle_action="keep" if 140.0 <= knee <= 155.0 else "unknown",
            cockpit_action="unknown",
            priority="symptom",
            severity="warning",
        )

    return None


def _guardrail(
    rule_id: str,
    *,
    need_retake: bool,
    saddle_action: str,
    cockpit_action: str,
    priority: str,
    severity: str,
) -> dict[str, Any]:
    return {
        "rule_id": rule_id,
        "labels": {
            "need_retake": need_retake,
            "saddle_action": saddle_action,
            "cockpit_action": cockpit_action,
            "priority": priority,
            "severity": severity,
        },
    }


def feature_names() -> list[str]:
    names = list(NUMERIC_FEATURES)
    names.extend(f"quality_level={item}" for item in QUALITY_LEVELS)
    names.extend(f"bike_type={item}" for item in BIKE_TYPES)
    names.extend(f"goal={item}" for item in GOALS)
    names.extend(f"symptom={item}" for item in SYMPTOM_GROUPS)
    names.append("has_any_symptom")
    return names


def vectorize_features(features: dict[str, Any], names: list[str] | None = None) -> dict[str, float]:
    names = names or feature_names()
    numeric_values = _numeric_values(features)
    vector: dict[str, float] = {}
    quality_level = str(features.get("quality_level") or "")
    bike_type = str(features.get("bike_type") or "")
    goal = str(features.get("goal") or "")
    discomfort_text = " ".join(str(item) for item in features.get("discomfort") or [])

    for name in names:
        if name in numeric_values:
            vector[name] = numeric_values[name]
        elif name.startswith("quality_level="):
            vector[name] = 1.0 if quality_level == name.split("=", 1)[1] else 0.0
        elif name.startswith("bike_type="):
            vector[name] = 1.0 if bike_type == name.split("=", 1)[1] else 0.0
        elif name.startswith("goal="):
            vector[name] = 1.0 if goal == name.split("=", 1)[1] else 0.0
        elif name.startswith("symptom="):
            group = name.split("=", 1)[1]
            vector[name] = 1.0 if _has_any(discomfort_text, SYMPTOM_GROUPS[group]) else 0.0
        elif name == "has_any_symptom":
            vector[name] = 1.0 if discomfort_text.strip() else 0.0
        else:
            vector[name] = 0.0
    return vector


def predict_tree(tree: dict[str, Any], vector: dict[str, float]) -> tuple[Any, float, str]:
    node = tree
    while node.get("type") != "leaf":
        feature = node["feature"]
        threshold = float(node["threshold"])
        value = vector.get(feature, 0.0)
        node = node["left"] if value <= threshold else node["right"]

    samples = max(1, int(node.get("samples", 1)))
    counts = node.get("counts") or {}
    value = node["value"]
    confidence = float(counts.get(str(value), 0)) / samples
    return value, confidence, str(node.get("rule_id") or "")


def _numeric_values(features: dict[str, Any]) -> dict[str, float]:
    values: dict[str, float] = {}
    for key in [
        "score",
        "sampled_frames",
        "frames_analyzed",
        "valid_frame_ratio",
        "knee_max_internal_angle",
        "hip_min_angle",
        "trunk_avg_angle",
        "elbow_avg_angle",
        "completed_landmark_count",
    ]:
        values[key] = _float(features.get(key), 0.0)

    for key in ["saddle_height_cm", "saddle_setback_cm", "handlebar_reach_cm", "handlebar_drop_cm"]:
        value = features.get(key)
        values[key] = _float(value, 0.0)
        values[f"{key.removesuffix('_cm')}_missing"] = 1.0 if value is None else 0.0
    return values


def _float(value: Any, default: float) -> float:
    if value is None:
        return default
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(number) or math.isinf(number):
        return default
    return number


def _has_any(text: str, keywords: list[str]) -> bool:
    lowered = text.lower()
    return any(keyword.lower() in lowered for keyword in keywords)


def _contains_any(text: str, keywords: list[str]) -> bool:
    lowered = text.lower()
    return any(keyword.lower() in lowered for keyword in keywords)


def _coerce_label_value(key: str, value: Any) -> Any:
    if key == "need_retake":
        if isinstance(value, bool):
            return value
        return str(value).lower() == "true"
    return str(value)


def _recommendations_from_labels(
    labels: dict[str, Any],
    fallback_recommendations: list[Recommendation],
) -> list[Recommendation]:
    priority = labels.get("priority")
    severity = str(labels.get("severity") or "info")
    recommendations: list[Recommendation] = []

    if labels.get("need_retake"):
        recommendations.append(
            Recommendation(
                title="先重拍再判断",
                detail="本地小模型认为当前采集质量不足，建议固定机位拍摄 10-20 秒完整侧面视频后再做具体调整。",
                severity="warning",
            )
        )

    saddle_action = labels.get("saddle_action")
    if saddle_action == "raise":
        recommendations.append(
            Recommendation(
                title="坐垫可能偏低",
                detail="本地小模型结合膝角和上下文，建议只尝试升高 3-5 mm，然后用同一机位复拍对比。",
                severity="warning",
            )
        )
    elif saddle_action == "lower":
        recommendations.append(
            Recommendation(
                title="坐垫可能偏高",
                detail="本地小模型结合膝角和上下文，建议只尝试降低 3-5 mm，然后观察膝角和踩踏稳定性。",
                severity="warning",
            )
        )
    elif saddle_action == "keep":
        recommendations.append(
            Recommendation(
                title="暂不大幅调整坐垫高度",
                detail="本地小模型认为坐垫高度没有成为最高优先级问题，建议优先保留当前高度并结合症状继续复查。",
                severity="info",
            )
        )

    cockpit_action = labels.get("cockpit_action")
    if cockpit_action == "shorten_reach":
        recommendations.append(
            Recommendation(
                title="检查把位 reach",
                detail="本地小模型认为 reach 或上肢负担值得优先复查，可检查把立长度、握持位置和肘部自然弯曲。",
                severity="warning",
            )
        )
    elif cockpit_action == "reduce_drop":
        recommendations.append(
            Recommendation(
                title="检查把位落差",
                detail="本地小模型认为把位落差或前端激进程度可能与不适相关，舒适目标下可考虑小幅提高前端或缩短 reach。",
                severity="warning",
            )
        )
    elif cockpit_action == "monitor":
        recommendations.append(
            Recommendation(
                title="监测激进姿态",
                detail="本地小模型认为当前姿态可能偏激进但不一定错误，应结合骑行目标、症状和重复拍摄结果判断。",
                severity="info",
            )
        )

    if priority == "symptom":
        recommendations.append(
            Recommendation(
                title="症状需要额外核查",
                detail="本地小模型认为症状信息不能由侧面视频完全解释；若不适持续，应补充多角度视频或咨询专业 fitter。",
                severity="warning",
            )
        )

    if not recommendations:
        recommendations.extend(fallback_recommendations[:3])
    return recommendations


def _decision_body(labels: dict[str, Any], confidence: float) -> str:
    return (
        f"need_retake={labels.get('need_retake')}；"
        f"saddle_action={labels.get('saddle_action')}；"
        f"cockpit_action={labels.get('cockpit_action')}；"
        f"priority={labels.get('priority')}；"
        f"severity={labels.get('severity')}；"
        f"confidence={confidence:.2f}。"
    )


def _executive_summary(labels: dict[str, Any], confidence: float, fallback_summary: str) -> str:
    if labels.get("need_retake"):
        return "本地小模型优先判断当前素材需要重拍；现阶段不建议做强 fitting 结论。"
    if labels.get("priority") == "saddle":
        return f"本地小模型将坐垫高度列为优先检查项，置信度约 {confidence:.2f}；建议小幅调整并复拍验证。"
    if labels.get("priority") == "cockpit":
        return f"本地小模型将把位 reach/drop 或上半身空间列为优先检查项，置信度约 {confidence:.2f}。"
    if labels.get("priority") == "symptom":
        return "本地小模型认为症状信息需要额外核查，侧面视频不能单独给出完整解释。"
    return fallback_summary


def _dedupe_recommendations(recommendations: list[Recommendation]) -> list[Recommendation]:
    seen: set[str] = set()
    result: list[Recommendation] = []
    for item in recommendations:
        if item.title in seen:
            continue
        seen.add(item.title)
        result.append(item)
    return result


def majority_label(rows: list[dict[str, Any]]) -> str:
    counts = Counter(str(row["label"]) for row in rows)
    return counts.most_common(1)[0][0]
