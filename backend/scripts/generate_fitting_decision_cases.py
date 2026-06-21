from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
RULES_PATH = PROJECT_ROOT / "backend" / "app" / "rules" / "fitting_rules.json"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data" / "fitting_cases"

QUALITY_LEVELS = ["failed", "weak", "single_image", "usable", "excellent"]
BIKE_TYPES = ["公路车", "山地车", "Gravel", "通勤车", "室内骑行台"]
GOALS = ["舒适和长距离", "竞速效率", "通勤实用", "恢复训练", "综合平衡"]
DISCOMFORT_OPTIONS = [
    "前膝不适",
    "后膝不适",
    "腰背不适",
    "颈肩紧张",
    "手麻",
    "脚麻",
    "坐垫痛",
]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate synthetic RideFit fitting decision cases from rule thresholds."
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--count", type=int, default=4000)
    parser.add_argument("--valid-ratio", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=20260604)
    args = parser.parse_args()

    rules = _load_rules()
    rng = random.Random(args.seed)
    cases = [_build_case(rng, rules, index) for index in range(args.count)]
    rng.shuffle(cases)

    valid_count = max(1, int(len(cases) * args.valid_ratio))
    valid_cases = cases[:valid_count]
    train_cases = cases[valid_count:]

    args.output_dir.mkdir(parents=True, exist_ok=True)
    _write_jsonl(args.output_dir / "train.jsonl", train_cases)
    _write_jsonl(args.output_dir / "valid.jsonl", valid_cases)

    manifest = {
        "rules_version": rules.get("version"),
        "seed": args.seed,
        "train_count": len(train_cases),
        "valid_count": len(valid_cases),
        "labels": rules.get("decision_labels"),
        "feature_schema": _feature_schema(),
    }
    (args.output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"wrote {len(train_cases)} train cases")
    print(f"wrote {len(valid_cases)} valid cases")
    print(f"output: {args.output_dir}")


def _load_rules() -> dict[str, Any]:
    return json.loads(RULES_PATH.read_text(encoding="utf-8"))


def _build_case(rng: random.Random, rules: dict[str, Any], index: int) -> dict[str, Any]:
    features = _sample_features(rng)
    labels = _label_case(features, rules)
    return {
        "id": f"synthetic_fit_case_{index:05d}",
        "source": "rule_generated",
        "features": features,
        "labels": labels,
    }


def _sample_features(rng: random.Random) -> dict[str, Any]:
    quality_level = rng.choices(
        QUALITY_LEVELS,
        weights=[0.06, 0.14, 0.08, 0.28, 0.44],
        k=1,
    )[0]
    sampled_frames = rng.choice([1, 30, 45, 60, 90])
    if quality_level == "failed":
        frames_analyzed = rng.randint(0, 4)
    elif quality_level == "weak":
        frames_analyzed = rng.randint(5, 19)
    elif quality_level == "single_image":
        sampled_frames = 1
        frames_analyzed = 1
    elif quality_level == "usable":
        frames_analyzed = rng.randint(20, 59)
    else:
        frames_analyzed = rng.randint(60, 90)

    valid_frame_ratio = round(frames_analyzed / sampled_frames, 3) if sampled_frames else 0.0

    discomfort = [
        item
        for item in DISCOMFORT_OPTIONS
        if rng.random() < 0.16
    ]

    geometry_present = rng.random() < 0.72
    if geometry_present:
        saddle_height_cm = _maybe_none(rng, round(rng.uniform(50, 90), 1), 0.08)
        saddle_setback_cm = _maybe_none(rng, round(rng.uniform(-16, 16), 1), 0.12)
        handlebar_reach_cm = _maybe_none(rng, round(rng.uniform(35, 65), 1), 0.1)
        handlebar_drop_cm = _maybe_none(rng, round(rng.uniform(-5, 18), 1), 0.1)
        completed_landmarks = rng.randint(4, 6)
    else:
        saddle_height_cm = None
        saddle_setback_cm = None
        handlebar_reach_cm = None
        handlebar_drop_cm = None
        completed_landmarks = rng.randint(0, 3)

    return {
        "score": rng.randint(35, 100),
        "quality_level": quality_level,
        "sampled_frames": sampled_frames,
        "frames_analyzed": frames_analyzed,
        "valid_frame_ratio": valid_frame_ratio,
        "knee_max_internal_angle": round(rng.uniform(126, 168), 1),
        "hip_min_angle": round(rng.uniform(35, 75), 1),
        "trunk_avg_angle": round(rng.uniform(18, 72), 1),
        "elbow_avg_angle": round(rng.uniform(118, 174), 1),
        "bike_type": rng.choice(BIKE_TYPES),
        "goal": rng.choice(GOALS),
        "discomfort": discomfort,
        "saddle_height_cm": saddle_height_cm,
        "saddle_setback_cm": saddle_setback_cm,
        "handlebar_reach_cm": handlebar_reach_cm,
        "handlebar_drop_cm": handlebar_drop_cm,
        "completed_landmark_count": completed_landmarks,
    }


def _maybe_none(rng: random.Random, value: float, probability: float) -> float | None:
    return None if rng.random() < probability else value


def _label_case(features: dict[str, Any], rules: dict[str, Any]) -> dict[str, Any]:
    thresholds = rules["thresholds"]
    quality_level = features["quality_level"]
    frames_analyzed = features["frames_analyzed"]
    knee = features["knee_max_internal_angle"]
    hip = features["hip_min_angle"]
    trunk = features["trunk_avg_angle"]
    elbow = features["elbow_avg_angle"]
    goal = str(features["goal"])
    discomfort = " ".join(features["discomfort"])
    handlebar_drop = features["handlebar_drop_cm"]
    handlebar_reach = features["handlebar_reach_cm"]

    if quality_level in {"failed", "weak", "single_image"} or frames_analyzed < thresholds["minimum_usable_valid_frames"]:
        return {
            "need_retake": True,
            "saddle_action": "unknown",
            "cockpit_action": "unknown",
            "priority": "quality",
            "severity": "danger" if quality_level == "failed" else "warning",
            "rule_id": "quality_blocks_advice",
        }

    has_knee_symptom = _has_any(discomfort, rules["symptom_groups"]["knee"])
    has_back_hip_symptom = _has_any(discomfort, rules["symptom_groups"]["back_hip"])
    has_upper_body_symptom = _has_any(discomfort, rules["symptom_groups"]["upper_body"])
    has_any_symptom = bool(discomfort.strip())
    comfort_goal = _goal_matches(goal, rules, "comfort") or _goal_matches(goal, rules, "commuting")
    racing_goal = _goal_matches(goal, rules, "racing")

    if (
        handlebar_drop is not None
        and handlebar_drop > thresholds["handlebar_drop_large_cm"]
        and comfort_goal
        and (has_back_hip_symptom or has_upper_body_symptom)
    ):
        return {
            "need_retake": False,
            "saddle_action": "unknown",
            "cockpit_action": "reduce_drop",
            "priority": "cockpit",
            "severity": "warning",
            "rule_id": "large_drop_comfort_symptoms",
        }

    if (
        handlebar_reach is not None
        and handlebar_reach > thresholds["handlebar_reach_long_cm"]
        and (elbow > thresholds["elbow_straight"] or has_upper_body_symptom)
    ):
        return {
            "need_retake": False,
            "saddle_action": "unknown",
            "cockpit_action": "shorten_reach",
            "priority": "cockpit",
            "severity": "warning",
            "rule_id": "long_reach_or_straight_elbow",
        }

    if elbow > thresholds["elbow_straight"] and has_upper_body_symptom:
        return {
            "need_retake": False,
            "saddle_action": "unknown",
            "cockpit_action": "shorten_reach",
            "priority": "cockpit",
            "severity": "warning",
            "rule_id": "straight_elbow_upper_body_reach",
        }

    if hip < thresholds["hip_min_compressed"] and (trunk < thresholds["trunk_low"] or has_back_hip_symptom):
        return {
            "need_retake": False,
            "saddle_action": "unknown",
            "cockpit_action": "reduce_drop" if comfort_goal else "monitor",
            "priority": "cockpit",
            "severity": "warning",
            "rule_id": "hip_compressed_cockpit_check",
        }

    if knee < thresholds["knee_internal_low"]:
        return {
            "need_retake": False,
            "saddle_action": "raise",
            "cockpit_action": "unknown",
            "priority": "saddle",
            "severity": "warning",
            "rule_id": "knee_low_raise_saddle",
        }

    if knee > thresholds["knee_internal_high"]:
        return {
            "need_retake": False,
            "saddle_action": "lower",
            "cockpit_action": "unknown",
            "priority": "saddle",
            "severity": "warning",
            "rule_id": "knee_high_lower_saddle",
        }

    if trunk < thresholds["trunk_low"] and racing_goal and not has_any_symptom:
        return {
            "need_retake": False,
            "saddle_action": "unknown",
            "cockpit_action": "monitor",
            "priority": "general",
            "severity": "info",
            "rule_id": "low_trunk_racing_no_symptoms",
        }

    if has_knee_symptom or has_any_symptom:
        return {
            "need_retake": False,
            "saddle_action": "keep" if thresholds["knee_internal_low"] <= knee <= thresholds["knee_internal_high"] else "unknown",
            "cockpit_action": "unknown",
            "priority": "symptom",
            "severity": "warning",
            "rule_id": "symptoms_but_angles_normal",
        }

    return {
        "need_retake": False,
        "saddle_action": "keep",
        "cockpit_action": "unknown",
        "priority": "general",
        "severity": "info",
        "rule_id": "knee_normal_keep_saddle",
    }


def _goal_matches(goal: str, rules: dict[str, Any], group: str) -> bool:
    keywords = rules["goal_modifiers"][group]["keywords"]
    goal_lower = goal.lower()
    return any(str(keyword).lower() in goal_lower for keyword in keywords)


def _has_any(text: str, keywords: list[str]) -> bool:
    lowered = text.lower()
    return any(keyword.lower() in lowered for keyword in keywords)


def _write_jsonl(path: Path, cases: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as file:
        for item in cases:
            file.write(json.dumps(item, ensure_ascii=False, sort_keys=True))
            file.write("\n")


def _feature_schema() -> dict[str, str]:
    return {
        "score": "int",
        "quality_level": "category",
        "sampled_frames": "int",
        "frames_analyzed": "int",
        "valid_frame_ratio": "float",
        "knee_max_internal_angle": "float",
        "hip_min_angle": "float",
        "trunk_avg_angle": "float",
        "elbow_avg_angle": "float",
        "bike_type": "category",
        "goal": "category",
        "discomfort": "list[str]",
        "saddle_height_cm": "float|null",
        "saddle_setback_cm": "float|null",
        "handlebar_reach_cm": "float|null",
        "handlebar_drop_cm": "float|null",
        "completed_landmark_count": "int",
    }


if __name__ == "__main__":
    main()
