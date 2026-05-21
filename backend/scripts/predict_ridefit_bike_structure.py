from __future__ import annotations

import argparse
import json
import sys
from contextlib import redirect_stdout
from pathlib import Path

import cv2


KEYPOINTS = [
    "bottom_bracket",
    "rear_axle",
    "front_axle",
    "saddle_top",
    "saddle_nose",
    "handlebar_contact",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Predict RideFit bicycle-structure keypoints as JSON.")
    parser.add_argument("--model", required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--imgsz", type=int, default=512)
    parser.add_argument("--conf", type=float, default=0.25)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    model_path = Path(args.model)
    image_path = Path(args.image)
    if not model_path.exists():
        raise SystemExit(f"Model not found: {model_path}")
    if not image_path.exists():
        raise SystemExit(f"Image not found: {image_path}")

    image = cv2.imread(str(image_path))
    if image is None:
        raise SystemExit(f"Could not read image: {image_path}")
    height, width = image.shape[:2]

    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit("Install ultralytics in the training environment first.") from exc

    with redirect_stdout(sys.stderr):
        model = YOLO(str(model_path))
        results = model.predict(
            source=str(image_path),
            imgsz=args.imgsz,
            conf=args.conf,
            verbose=False,
            save=False,
        )

    detections = []
    if results:
        result = results[0]
        boxes = result.boxes
        keypoints = result.keypoints
        if boxes is not None and keypoints is not None and len(boxes) > 0:
            xyxy = boxes.xyxy.cpu().numpy()
            box_conf = boxes.conf.cpu().numpy()
            keypoint_xy = keypoints.xy.cpu().numpy()
            keypoint_conf = keypoints.conf.cpu().numpy() if keypoints.conf is not None else None

            for detection_index in range(len(boxes)):
                landmarks = {}
                confidences = []
                for keypoint_index, keypoint_name in enumerate(KEYPOINTS):
                    x, y = keypoint_xy[detection_index][keypoint_index]
                    confidence = (
                        float(keypoint_conf[detection_index][keypoint_index])
                        if keypoint_conf is not None
                        else 0.0
                    )
                    confidences.append(confidence)
                    landmarks[keypoint_name] = {
                        "x": clamp(float(x) / width),
                        "y": clamp(float(y) / height),
                        "confidence": confidence,
                    }

                mean_keypoint_confidence = sum(confidences) / max(1, len(confidences))
                x1, y1, x2, y2 = xyxy[detection_index]
                detections.append(
                    {
                        "box_confidence": float(box_conf[detection_index]),
                        "mean_keypoint_confidence": mean_keypoint_confidence,
                        "score": float(box_conf[detection_index]) * mean_keypoint_confidence,
                        "bbox": [
                            clamp(float(x1) / width),
                            clamp(float(y1) / height),
                            clamp(float(x2) / width),
                            clamp(float(y2) / height),
                        ],
                        "landmarks": landmarks,
                    }
                )

    detections.sort(key=lambda detection: detection["score"], reverse=True)
    warnings = build_warnings(detections)
    payload = {
        "model": str(model_path),
        "image": str(image_path),
        "image_width": width,
        "image_height": height,
        "detection_count": len(detections),
        "selected": detections[0] if detections else None,
        "warnings": warnings,
    }
    print(json.dumps(payload, ensure_ascii=False))


def clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def build_warnings(detections: list[dict[str, object]]) -> list[str]:
    if not detections:
        return ["未检测到自行车结构。"]

    warnings: list[str] = []
    if len(detections) > 1:
        warnings.append("检测到多个自行车结构候选，已选择综合置信度最高的一组。")

    selected = detections[0]
    landmarks = selected.get("landmarks", {})
    if isinstance(landmarks, dict):
        low_confidence = [
            key
            for key, value in landmarks.items()
            if isinstance(value, dict) and float(value.get("confidence", 0.0)) < 0.5
        ]
        if low_confidence:
            warnings.append(
                "低置信度关键点需要人工复核：" + ", ".join(low_confidence)
            )
    return warnings


if __name__ == "__main__":
    main()
