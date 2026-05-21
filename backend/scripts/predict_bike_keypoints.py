from __future__ import annotations

import argparse
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Run local cyclist keypoint inference.")
    parser.add_argument(
        "--model",
        default=r"E:\machinelearnhomework\models\runs\cyclist-pose-yolo11n-cpu\weights\best.pt",
    )
    parser.add_argument("--source", required=True)
    parser.add_argument("--imgsz", type=int, default=640)
    args = parser.parse_args()

    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit("Install ultralytics first: python -m pip install ultralytics") from exc

    model_path = Path(args.model)
    if not model_path.exists():
        raise SystemExit(f"Model not found: {model_path}")

    model = YOLO(str(model_path))
    results = model.predict(
        source=args.source,
        imgsz=args.imgsz,
        save=True,
        project=r"E:\machinelearnhomework\models\predictions",
        name="bike-keypoints",
    )

    for result in results:
        print("boxes:", result.boxes.xyxy.cpu().numpy().tolist() if result.boxes else [])
        if result.keypoints is not None:
            print("keypoints_xy:", result.keypoints.xy.cpu().numpy().tolist())
            if result.keypoints.conf is not None:
                print("keypoints_conf:", result.keypoints.conf.cpu().numpy().tolist())


if __name__ == "__main__":
    main()
