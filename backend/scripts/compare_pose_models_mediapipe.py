from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from statistics import mean, pstdev
import sys

import cv2
import mediapipe as mp
import numpy as np

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.append(str(BACKEND_ROOT))

from app.services.geometry import angle_between, trunk_angle  # noqa: E402


MAX_SAMPLED_FRAMES = 90
MIN_VISIBILITY = 0.35
ANGLE_HEADER = ["frame_index", "timestamp", "side", "knee", "hip", "trunk", "elbow"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate MediaPipe on sampled video frames.")
    parser.add_argument("--video", required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--max-frames", type=int, default=MAX_SAMPLED_FRAMES)
    args = parser.parse_args()

    video_path = Path(args.video)
    out_dir = Path(args.out_dir)
    frames_dir = out_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        raise SystemExit(f"Cannot open video: {video_path}")

    frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    fps = float(capture.get(cv2.CAP_PROP_FPS) or 0) or 30.0
    sample_indexes = sample_frame_indexes(frame_count, args.max_frames)

    mp_pose = mp.solutions.pose
    rows: list[dict[str, object]] = []
    detections = 0
    plausible = 0
    side_counts = {"left": 0, "right": 0}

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

            frame_path = frames_dir / f"frame_{frame_index:06d}.jpg"
            cv2.imwrite(str(frame_path), frame)

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = pose.process(rgb)
            if result.pose_landmarks is None:
                continue
            detections += 1

            angles = extract_angles(result.pose_landmarks, frame_index, frame_index / fps, mp_pose)
            if angles is None:
                continue
            plausible += 1
            side_counts[str(angles["side"])] += 1
            rows.append(angles)

    capture.release()

    csv_path = out_dir / "mediapipe_angles.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=ANGLE_HEADER)
        writer.writeheader()
        writer.writerows(rows)

    summary = {
        "video": str(video_path),
        "frame_count": frame_count,
        "sampled_frames": len(sample_indexes),
        "detections": detections,
        "plausible_angle_frames": plausible,
        "valid_rate": round(plausible / max(1, len(sample_indexes)), 4),
        "side_counts": side_counts,
        "angles": summarize_angles(rows),
        "frames_dir": str(frames_dir),
        "angles_csv": str(csv_path),
    }
    (out_dir / "mediapipe_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def sample_frame_indexes(frame_count: int, max_frames: int) -> list[int]:
    if frame_count <= 0:
        return []
    if frame_count <= max_frames:
        return list(range(frame_count))
    return sorted(set(np.linspace(0, frame_count - 1, max_frames, dtype=int).tolist()))


def extract_angles(pose_landmarks, frame_index: int, timestamp: float, mp_pose) -> dict[str, object] | None:
    landmarks = pose_landmarks.landmark
    side = choose_visible_side(landmarks, mp_pose)
    indexes = side_indexes(side, mp_pose)

    if any(landmarks[index].visibility < MIN_VISIBILITY for index in indexes.values()):
        return None

    shoulder = point(landmarks[indexes["shoulder"]])
    elbow = point(landmarks[indexes["elbow"]])
    wrist = point(landmarks[indexes["wrist"]])
    hip = point(landmarks[indexes["hip"]])
    knee = point(landmarks[indexes["knee"]])
    ankle = point(landmarks[indexes["ankle"]])

    row = {
        "frame_index": frame_index,
        "timestamp": round(timestamp, 2),
        "side": side,
        "knee": round(angle_between(hip, knee, ankle), 1),
        "hip": round(angle_between(shoulder, hip, knee), 1),
        "trunk": round(trunk_angle(shoulder, hip), 1),
        "elbow": round(angle_between(shoulder, elbow, wrist), 1),
    }
    if not angles_are_plausible(row):
        return None
    return row


def choose_visible_side(landmarks, mp_pose) -> str:
    left = visibility_score(landmarks, "left", mp_pose)
    right = visibility_score(landmarks, "right", mp_pose)
    return "left" if left >= right else "right"


def visibility_score(landmarks, side: str, mp_pose) -> float:
    indexes = side_indexes(side, mp_pose)
    return mean(landmarks[index].visibility for index in indexes.values())


def side_indexes(side: str, mp_pose) -> dict[str, int]:
    prefix = "LEFT" if side == "left" else "RIGHT"
    return {
        "shoulder": getattr(mp_pose.PoseLandmark, f"{prefix}_SHOULDER").value,
        "elbow": getattr(mp_pose.PoseLandmark, f"{prefix}_ELBOW").value,
        "wrist": getattr(mp_pose.PoseLandmark, f"{prefix}_WRIST").value,
        "hip": getattr(mp_pose.PoseLandmark, f"{prefix}_HIP").value,
        "knee": getattr(mp_pose.PoseLandmark, f"{prefix}_KNEE").value,
        "ankle": getattr(mp_pose.PoseLandmark, f"{prefix}_ANKLE").value,
    }


def point(landmark) -> tuple[float, float]:
    return (float(landmark.x), float(landmark.y))


def angles_are_plausible(row: dict[str, object]) -> bool:
    return (
        60 <= float(row["knee"]) <= 178
        and 25 <= float(row["hip"]) <= 160
        and 10 <= float(row["trunk"]) <= 85
        and 70 <= float(row["elbow"]) <= 178
    )


def summarize_angles(rows: list[dict[str, object]]) -> dict[str, dict[str, float]]:
    summary: dict[str, dict[str, float]] = {}
    for key in ["knee", "hip", "trunk", "elbow"]:
        values = [float(row[key]) for row in rows]
        if not values:
            continue
        summary[key] = {
            "min": round(min(values), 2),
            "max": round(max(values), 2),
            "mean": round(mean(values), 2),
            "std": round(pstdev(values), 2) if len(values) > 1 else 0.0,
        }
    return summary


if __name__ == "__main__":
    main()
