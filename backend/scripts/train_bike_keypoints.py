from __future__ import annotations

import argparse
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Train a local YOLO pose model for cyclist keypoints.")
    parser.add_argument(
        "--data",
        default=r"E:\machinelearnhomework\datasets\indoor-trainer-keypoints-v1\data.local.yaml",
    )
    parser.add_argument("--model", default="yolo11n-pose.pt")
    parser.add_argument("--epochs", type=int, default=80)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--device", default=None)
    parser.add_argument("--project", default=r"E:\machinelearnhomework\models\runs")
    parser.add_argument("--name", default="cyclist-pose-yolo11n")
    args = parser.parse_args()

    try:
        from ultralytics import YOLO
    except ImportError as exc:
        raise SystemExit("Install ultralytics first: python -m pip install ultralytics") from exc

    data_path = Path(args.data)
    if not data_path.exists():
        raise SystemExit(f"Dataset YAML not found: {data_path}")

    model = YOLO(args.model)
    train_args = {
        "data": str(data_path),
        "epochs": args.epochs,
        "imgsz": args.imgsz,
        "batch": args.batch,
        "project": args.project,
        "name": args.name,
    }
    if args.device:
        train_args["device"] = args.device

    model.train(**train_args)


if __name__ == "__main__":
    main()
