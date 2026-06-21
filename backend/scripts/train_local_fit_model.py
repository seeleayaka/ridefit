from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import sys
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.services.local_fit_model import LABEL_KEYS, feature_names, vectorize_features


DEFAULT_DATA_DIR = PROJECT_ROOT / "data" / "fitting_cases"
DEFAULT_MODEL_PATH = PROJECT_ROOT / "backend" / "models" / "local_fit_decision_model.json"


def main() -> None:
    parser = argparse.ArgumentParser(description="Train a small JSON decision-tree model for RideFit fallback.")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_MODEL_PATH)
    parser.add_argument("--max-depth", type=int, default=7)
    parser.add_argument("--min-samples-leaf", type=int, default=12)
    args = parser.parse_args()

    train_cases = _read_jsonl(args.data_dir / "train.jsonl")
    valid_cases = _read_jsonl(args.data_dir / "valid.jsonl")
    names = feature_names()

    train_rows_by_label = {
        label_key: _rows_for_label(train_cases, label_key, names)
        for label_key in LABEL_KEYS
    }
    valid_rows_by_label = {
        label_key: _rows_for_label(valid_cases, label_key, names)
        for label_key in LABEL_KEYS
    }

    trees: dict[str, Any] = {}
    metrics: dict[str, Any] = {}
    for label_key in LABEL_KEYS:
        tree = _build_tree(
            train_rows_by_label[label_key],
            feature_names=names,
            depth=0,
            max_depth=args.max_depth,
            min_samples_leaf=args.min_samples_leaf,
        )
        trees[label_key] = tree
        metrics[label_key] = _evaluate(tree, valid_rows_by_label[label_key])

    model = {
        "model_type": "simple_decision_tree_ensemble",
        "version": "2026-06-04",
        "feature_names": names,
        "label_keys": LABEL_KEYS,
        "params": {
            "max_depth": args.max_depth,
            "min_samples_leaf": args.min_samples_leaf,
        },
        "metrics": metrics,
        "trees": trees,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(model, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"wrote model: {args.output}")
    for label_key, metric in metrics.items():
        print(f"{label_key}: accuracy={metric['accuracy']:.3f} ({metric['correct']}/{metric['total']})")


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _rows_for_label(cases: list[dict[str, Any]], label_key: str, names: list[str]) -> list[dict[str, Any]]:
    rows = []
    for case in cases:
        rows.append(
            {
                "features": vectorize_features(case["features"], names),
                "label": str(case["labels"][label_key]),
                "rule_id": str(case["labels"].get("rule_id") or ""),
            }
        )
    return rows


def _build_tree(
    rows: list[dict[str, Any]],
    feature_names: list[str],
    depth: int,
    max_depth: int,
    min_samples_leaf: int,
) -> dict[str, Any]:
    label_counts = Counter(row["label"] for row in rows)
    majority = label_counts.most_common(1)[0][0]
    if (
        depth >= max_depth
        or len(label_counts) == 1
        or len(rows) < min_samples_leaf * 2
    ):
        return _leaf(rows, majority, label_counts)

    split = _best_split(rows, feature_names, min_samples_leaf)
    if split is None:
        return _leaf(rows, majority, label_counts)

    left_rows, right_rows = _partition(rows, split["feature"], split["threshold"])
    return {
        "type": "node",
        "feature": split["feature"],
        "threshold": split["threshold"],
        "samples": len(rows),
        "gini": round(_gini(label_counts, len(rows)), 6),
        "left": _build_tree(left_rows, feature_names, depth + 1, max_depth, min_samples_leaf),
        "right": _build_tree(right_rows, feature_names, depth + 1, max_depth, min_samples_leaf),
    }


def _leaf(rows: list[dict[str, Any]], majority: str, label_counts: Counter[str]) -> dict[str, Any]:
    rule_counts = Counter(row["rule_id"] for row in rows if row["rule_id"])
    return {
        "type": "leaf",
        "value": majority,
        "samples": len(rows),
        "counts": dict(label_counts),
        "rule_id": rule_counts.most_common(1)[0][0] if rule_counts else "",
    }


def _best_split(
    rows: list[dict[str, Any]],
    names: list[str],
    min_samples_leaf: int,
) -> dict[str, Any] | None:
    parent_impurity = _gini(Counter(row["label"] for row in rows), len(rows))
    best: dict[str, Any] | None = None
    for name in names:
        values = sorted({float(row["features"].get(name, 0.0)) for row in rows})
        if len(values) <= 1:
            continue
        thresholds = _candidate_thresholds(values)
        for threshold in thresholds:
            left_rows, right_rows = _partition(rows, name, threshold)
            if len(left_rows) < min_samples_leaf or len(right_rows) < min_samples_leaf:
                continue
            impurity = _weighted_gini(left_rows, right_rows)
            gain = parent_impurity - impurity
            if best is None or gain > best["gain"]:
                best = {
                    "feature": name,
                    "threshold": threshold,
                    "gain": gain,
                }
    if best is None or best["gain"] <= 0:
        return None
    best["threshold"] = round(float(best["threshold"]), 6)
    return best


def _candidate_thresholds(values: list[float]) -> list[float]:
    if len(values) <= 16:
        return [(a + b) / 2 for a, b in zip(values, values[1:])]
    indexes = [round(i * (len(values) - 2) / 15) for i in range(16)]
    thresholds = []
    for index in sorted(set(indexes)):
        thresholds.append((values[index] + values[index + 1]) / 2)
    return thresholds


def _partition(
    rows: list[dict[str, Any]],
    feature: str,
    threshold: float,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    left = []
    right = []
    for row in rows:
        value = float(row["features"].get(feature, 0.0))
        if value <= threshold:
            left.append(row)
        else:
            right.append(row)
    return left, right


def _weighted_gini(left_rows: list[dict[str, Any]], right_rows: list[dict[str, Any]]) -> float:
    total = len(left_rows) + len(right_rows)
    left = _gini(Counter(row["label"] for row in left_rows), len(left_rows))
    right = _gini(Counter(row["label"] for row in right_rows), len(right_rows))
    return (len(left_rows) / total) * left + (len(right_rows) / total) * right


def _gini(counts: Counter[str], total: int) -> float:
    if total <= 0:
        return 0.0
    return 1.0 - sum((count / total) ** 2 for count in counts.values())


def _evaluate(tree: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    correct = 0
    confusion: Counter[str] = Counter()
    for row in rows:
        predicted = _predict_tree(tree, row["features"])
        actual = row["label"]
        correct += int(predicted == actual)
        confusion[f"{actual}->{predicted}"] += 1
    total = len(rows)
    return {
        "accuracy": correct / total if total else math.nan,
        "correct": correct,
        "total": total,
        "confusion": dict(confusion),
    }


def _predict_tree(tree: dict[str, Any], features: dict[str, float]) -> str:
    node = tree
    while node.get("type") != "leaf":
        value = float(features.get(node["feature"], 0.0))
        node = node["left"] if value <= float(node["threshold"]) else node["right"]
    return str(node["value"])


if __name__ == "__main__":
    main()
