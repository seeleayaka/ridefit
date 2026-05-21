from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np


COLORS = [
    (35, 87, 255),
    (40, 180, 70),
    (30, 180, 210),
    (210, 120, 40),
    (190, 70, 180),
    (90, 90, 235),
    (80, 170, 170),
    (40, 40, 230),
    (180, 180, 50),
    (230, 120, 120),
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Draw YOLO pose labels for dataset inspection.")
    parser.add_argument(
        "--dataset",
        default=r"E:\machinelearnhomework\datasets\indoor-trainer-keypoints-v1",
    )
    parser.add_argument("--split", default="train", choices=["train", "valid", "test"])
    parser.add_argument("--count", type=int, default=12)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--columns", type=int, default=4)
    parser.add_argument("--tile-size", type=int, default=320)
    parser.add_argument("--show-name", action="store_true")
    parser.add_argument("--show-index", action="store_true")
    parser.add_argument("--manifest", default=None)
    parser.add_argument(
        "--output",
        default=r"E:\machinelearnhomework\datasets\indoor-trainer-keypoints-v1\_inspect\keypoint_grid.jpg",
    )
    args = parser.parse_args()

    dataset_dir = Path(args.dataset)
    image_dir = dataset_dir / args.split / "images"
    label_dir = dataset_dir / args.split / "labels"
    if not image_dir.exists() or not label_dir.exists():
        raise SystemExit(f"Missing split folders under {dataset_dir}")

    tiles: list[np.ndarray] = []
    manifest_rows: list[str] = ["index,split,image,label\n"]
    drawable_index = 0
    for image_path in sorted(image_dir.glob("*.*")):
        label_path = label_dir / f"{image_path.stem}.txt"
        if not label_path.exists():
            continue

        image = cv2.imread(str(image_path))
        if image is None:
            continue

        labels = parse_label(label_path)
        if not labels:
            continue

        if drawable_index < args.start:
            drawable_index += 1
            continue

        drawn = draw_labels(image, labels)
        if args.show_name:
            drawn = draw_name(drawn, image_path.name)
        if args.show_index:
            drawn = draw_index(drawn, drawable_index)
        tiles.append(
            cv2.resize(
                drawn,
                (args.tile_size, args.tile_size),
                interpolation=cv2.INTER_AREA,
            )
        )
        manifest_rows.append(
            f"{drawable_index},{args.split},{image_path.as_posix()},{label_path.as_posix()}\n"
        )
        drawable_index += 1
        if len(tiles) >= args.count:
            break

    if not tiles:
        raise SystemExit("No drawable labels found.")

    grid = make_grid(tiles, columns=args.columns)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(output_path), grid)
    print(output_path)
    if args.manifest:
        manifest_path = Path(args.manifest)
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text("".join(manifest_rows), encoding="utf-8")
        print(manifest_path)


def parse_label(label_path: Path) -> list[list[float]]:
    rows: list[list[float]] = []
    for line in label_path.read_text(encoding="utf-8").splitlines():
        values = [float(value) for value in line.split()]
        if len(values) >= 5 + 7 * 3:
            rows.append(values)
    return rows


def draw_labels(image: np.ndarray, labels: list[list[float]]) -> np.ndarray:
    output = image.copy()
    height, width = output.shape[:2]

    for label in labels:
        cx, cy, box_w, box_h = label[1:5]
        x1 = int((cx - box_w / 2) * width)
        y1 = int((cy - box_h / 2) * height)
        x2 = int((cx + box_w / 2) * width)
        y2 = int((cy + box_h / 2) * height)
        cv2.rectangle(output, (x1, y1), (x2, y2), (245, 245, 245), 2)

        keypoints = label[5:]
        for index in range(0, len(keypoints), 3):
            keypoint_id = index // 3
            x, y, visibility = keypoints[index : index + 3]
            if visibility <= 0:
                continue

            px = int(x * width)
            py = int(y * height)
            color = COLORS[keypoint_id % len(COLORS)]
            cv2.circle(output, (px, py), 8, color, -1)
            cv2.circle(output, (px, py), 9, (255, 255, 255), 2)
            cv2.putText(
                output,
                str(keypoint_id),
                (px + 10, py - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.72,
                (255, 255, 255),
                4,
                cv2.LINE_AA,
            )
            cv2.putText(
                output,
                str(keypoint_id),
                (px + 10, py - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.72,
                color,
                2,
                cv2.LINE_AA,
            )

    return output


def draw_name(image: np.ndarray, name: str) -> np.ndarray:
    output = image.copy()
    height, width = output.shape[:2]
    font_scale = max(0.45, min(width, height) / 900)
    thickness = max(1, int(round(font_scale * 2)))
    text = name[:70]
    (text_w, text_h), _ = cv2.getTextSize(
        text,
        cv2.FONT_HERSHEY_SIMPLEX,
        font_scale,
        thickness,
    )
    cv2.rectangle(output, (0, 0), (min(width, text_w + 12), text_h + 14), (0, 0, 0), -1)
    cv2.putText(
        output,
        text,
        (6, text_h + 6),
        cv2.FONT_HERSHEY_SIMPLEX,
        font_scale,
        (255, 255, 255),
        thickness,
        cv2.LINE_AA,
    )
    return output


def draw_index(image: np.ndarray, index: int) -> np.ndarray:
    output = image.copy()
    text = f"#{index:03d}"
    font_scale = max(0.8, min(output.shape[:2]) / 500)
    thickness = max(2, int(round(font_scale * 2)))
    (text_w, text_h), _ = cv2.getTextSize(
        text,
        cv2.FONT_HERSHEY_SIMPLEX,
        font_scale,
        thickness,
    )
    x = 8
    y = output.shape[0] - 12
    cv2.rectangle(
        output,
        (0, output.shape[0] - text_h - 24),
        (text_w + 20, output.shape[0]),
        (0, 0, 0),
        -1,
    )
    cv2.putText(
        output,
        text,
        (x, y),
        cv2.FONT_HERSHEY_SIMPLEX,
        font_scale,
        (255, 255, 255),
        thickness,
        cv2.LINE_AA,
    )
    return output


def make_grid(images: list[np.ndarray], columns: int) -> np.ndarray:
    rows = int(np.ceil(len(images) / columns))
    tile_h, tile_w = images[0].shape[:2]
    grid = np.full((rows * tile_h, columns * tile_w, 3), 245, dtype=np.uint8)

    for index, image in enumerate(images):
        row = index // columns
        column = index % columns
        y = row * tile_h
        x = column * tile_w
        grid[y : y + tile_h, x : x + tile_w] = image

    return grid


if __name__ == "__main__":
    main()
