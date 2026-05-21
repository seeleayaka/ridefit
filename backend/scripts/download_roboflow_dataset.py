from __future__ import annotations

import argparse
import os
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Download a Roboflow keypoint dataset.")
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--project", required=True)
    parser.add_argument("--version", type=int, required=True)
    parser.add_argument("--format", default="yolov8-keypoint")
    parser.add_argument(
        "--output",
        default=r"E:\machinelearnhomework\models\bike-keypoints-dataset",
    )
    args = parser.parse_args()

    api_key = os.getenv("ROBOFLOW_API_KEY")
    if not api_key:
        raise SystemExit("Set ROBOFLOW_API_KEY before running this script.")

    try:
        from roboflow import Roboflow
    except ImportError as exc:
        raise SystemExit("Install roboflow first: python -m pip install roboflow") from exc

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)

    rf = Roboflow(api_key=api_key)
    project = rf.workspace(args.workspace).project(args.project)
    version = project.version(args.version)
    dataset = version.download(model_format=args.format, location=str(output))
    print(dataset.location)


if __name__ == "__main__":
    main()
