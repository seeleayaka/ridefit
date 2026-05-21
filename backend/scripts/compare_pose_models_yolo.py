from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from statistics import mean, pstdev

from ultralytics import YOLO


KEYPOINT_NAMES = ["hand", "elbow", "shoulder", "hip", "knee", "ankle", "toe"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the trained YOLO cyclist pose model on sampled frames.")
    parser.add_argument("--frames-dir", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--imgsz", type=int, default=320)
    parser.add_argument("--conf", type=float, default=0.25)
    args = parser.parse_args()

    frames_dir = Path(args.frames_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    frame_paths = sorted(frames_dir.glob("*.jpg"))
    model = YOLO(args.model)
    results = model.predict(
        source=[str(path) for path in frame_paths],
        imgsz=args.imgsz,
        conf=args.conf,
        device="cpu",
        save=True,
        project=str(out_dir),
        name="yolo_predictions",
        verbose=False,
    )

    rows: list[dict[str, object]] = []
    detections = 0
    confidence_rows: list[list[float]] = []

    for frame_path, result in zip(frame_paths, results):
        if result.boxes is None or len(result.boxes) == 0 or result.keypoints is None:
            continue

        confs = result.boxes.conf.cpu().numpy().tolist()
        best_index = max(range(len(confs)), key=lambda index: confs[index])
        keypoints_xy = result.keypoints.xy.cpu().numpy()[best_index]
        keypoints_conf = result.keypoints.conf.cpu().numpy()[best_index]
        detections += 1
        confidence_rows.append([float(value) for value in keypoints_conf])

        row: dict[str, object] = {
            "frame": frame_path.name,
            "box_conf": round(float(confs[best_index]), 4),
        }
        for index, name in enumerate(KEYPOINT_NAMES):
            row[f"{name}_x"] = round(float(keypoints_xy[index][0]), 2)
            row[f"{name}_y"] = round(float(keypoints_xy[index][1]), 2)
            row[f"{name}_conf"] = round(float(keypoints_conf[index]), 4)
        rows.append(row)

    csv_path = out_dir / "yolo_keypoints.csv"
    fieldnames = ["frame", "box_conf"]
    for name in KEYPOINT_NAMES:
        fieldnames.extend([f"{name}_x", f"{name}_y", f"{name}_conf"])

    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    summary = {
        "model": args.model,
        "frames": len(frame_paths),
        "detections": detections,
        "detection_rate": round(detections / max(1, len(frame_paths)), 4),
        "keypoint_confidence": summarize_confidences(confidence_rows),
        "keypoints_csv": str(csv_path),
    }
    (out_dir / "yolo_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def summarize_confidences(rows: list[list[float]]) -> dict[str, dict[str, float]]:
    summary: dict[str, dict[str, float]] = {}
    for index, name in enumerate(KEYPOINT_NAMES):
        values = [row[index] for row in rows if index < len(row)]
        if not values:
            continue
        summary[name] = {
            "min": round(min(values), 4),
            "max": round(max(values), 4),
            "mean": round(mean(values), 4),
            "std": round(pstdev(values), 4) if len(values) > 1 else 0.0,
        }
    return summary


if __name__ == "__main__":
    main()
