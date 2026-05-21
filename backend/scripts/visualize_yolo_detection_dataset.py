from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np


def main() -> None:
    parser = argparse.ArgumentParser(description="Draw YOLO detection labels for dataset inspection.")
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--split", default="train", choices=["train", "valid", "test"])
    parser.add_argument("--count", type=int, default=24)
    parser.add_argument("--columns", type=int, default=6)
    parser.add_argument("--tile-size", type=int, default=300)
    parser.add_argument("--show-index", action="store_true")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    dataset_dir = Path(args.dataset)
    image_dir = dataset_dir / args.split / "images"
    label_dir = dataset_dir / args.split / "labels"
    if not image_dir.exists() or not label_dir.exists():
        raise SystemExit(f"Missing split folders under {dataset_dir}")

    tiles: list[np.ndarray] = []
    for index, image_path in enumerate(sorted(image_dir.glob("*.*"))):
        label_path = label_dir / f"{image_path.stem}.txt"
        if not label_path.exists():
            continue

        image = cv2.imread(str(image_path))
        if image is None:
            continue

        labels = parse_label(label_path)
        if not labels:
            continue

        drawn = draw_labels(image, labels)
        if args.show_index:
            drawn = draw_index(drawn, index)
        tiles.append(cv2.resize(drawn, (args.tile_size, args.tile_size), interpolation=cv2.INTER_AREA))
        if len(tiles) >= args.count:
            break

    if not tiles:
        raise SystemExit("No drawable labels found.")

    grid = make_grid(tiles, args.columns)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(output_path), grid)
    print(output_path)


def parse_label(label_path: Path) -> list[list[float]]:
    rows: list[list[float]] = []
    for line in label_path.read_text(encoding="utf-8").splitlines():
        values = [float(value) for value in line.split()]
        if len(values) == 5:
            rows.append(values)
    return rows


def draw_labels(image: np.ndarray, labels: list[list[float]]) -> np.ndarray:
    output = image.copy()
    height, width = output.shape[:2]
    for label in labels:
        _, cx, cy, box_w, box_h = label
        x1 = int((cx - box_w / 2) * width)
        y1 = int((cy - box_h / 2) * height)
        x2 = int((cx + box_w / 2) * width)
        y2 = int((cy + box_h / 2) * height)
        cv2.rectangle(output, (x1, y1), (x2, y2), (45, 220, 80), 3)
    return output


def draw_index(image: np.ndarray, index: int) -> np.ndarray:
    output = image.copy()
    text = f"#{index:03d}"
    cv2.rectangle(output, (0, output.shape[0] - 44), (96, output.shape[0]), (0, 0, 0), -1)
    cv2.putText(
        output,
        text,
        (8, output.shape[0] - 12),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.9,
        (255, 255, 255),
        2,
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
