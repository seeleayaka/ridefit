from __future__ import annotations

import argparse
import csv
import hashlib
import re
import shutil
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
SPLITS = ("train", "valid", "test")
SPLIT_RATIOS = {"train": 0.8, "valid": 0.1, "test": 0.1}


@dataclass(frozen=True)
class Unit:
    key: str
    image_paths: tuple[Path, ...]
    atomic: bool

    @property
    def size(self) -> int:
        return len(self.image_paths)


def stable_hash(text: str) -> int:
    digest = hashlib.sha1(text.encode("utf-8")).hexdigest()
    return int(digest[:16], 16)


def group_key(stem: str) -> str:
    if stem.startswith("aug_photo_"):
        return "_".join(stem.split("_")[4:])
    if stem.startswith("aug_affine_"):
        return "_".join(stem.split("_")[3:])
    if stem.startswith("aug_flip_"):
        return "_".join(stem.split("_")[3:])
    if stem.startswith("frame_"):
        return re.sub(r"_\d+$", "", stem)
    return stem


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prepare a train/valid/test split for RideFit bike-structure labels.")
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=Path(r"E:\machinelearnhomework\datasets\ridefit-bike-structure-v1"),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(r"E:\machinelearnhomework\datasets\ridefit-bike-structure-v1-split"),
    )
    parser.add_argument("--train-ratio", type=float, default=SPLIT_RATIOS["train"])
    parser.add_argument("--valid-ratio", type=float, default=SPLIT_RATIOS["valid"])
    parser.add_argument("--test-ratio", type=float, default=SPLIT_RATIOS["test"])
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    source_dir: Path = args.source_dir
    output_dir: Path = args.output_dir

    images_dir = source_dir / "images"
    labels_dir = source_dir / "labels"
    if not images_dir.exists() or not labels_dir.exists():
        raise SystemExit(f"Source dataset must contain images/ and labels/: {source_dir}")
    if output_dir.resolve() == source_dir.resolve():
        raise SystemExit("Output directory must differ from source directory.")

    ratios = normalize_ratios(args.train_ratio, args.valid_ratio, args.test_ratio)
    units = build_units(images_dir, labels_dir)
    if not units:
        raise SystemExit(f"No labeled images found under {source_dir}")

    targets = build_targets(len([path for unit in units for path in unit.image_paths]), ratios)
    assignments = assign_units(units, targets)

    if output_dir.exists():
        shutil.rmtree(output_dir)
    for split in SPLITS:
        (output_dir / split / "images").mkdir(parents=True, exist_ok=True)
        (output_dir / split / "labels").mkdir(parents=True, exist_ok=True)

    manifest_rows: list[dict[str, str | int]] = []
    for split in SPLITS:
        for unit in assignments[split]:
            for image_path in unit.image_paths:
                label_path = labels_dir / f"{image_path.stem}.txt"
                image_target = output_dir / split / "images" / image_path.name
                label_target = output_dir / split / "labels" / label_path.name
                shutil.copy2(image_path, image_target)
                shutil.copy2(label_path, label_target)
                manifest_rows.append(
                    {
                        "split": split,
                        "unit_key": unit.key,
                        "unit_size": unit.size,
                        "atomic": int(unit.atomic),
                        "image": image_path.name,
                        "label": label_path.name,
                    }
                )

    write_data_yaml(output_dir)
    write_manifest(output_dir, manifest_rows)
    print_summary(output_dir, assignments, targets)


def build_units(images_dir: Path, labels_dir: Path) -> list[Unit]:
    groups: dict[str, list[Path]] = defaultdict(list)
    for image_path in sorted(images_dir.iterdir()):
        if not image_path.is_file() or image_path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        label_path = labels_dir / f"{image_path.stem}.txt"
        if not label_path.exists():
            raise SystemExit(f"Missing label for image: {image_path.name}")
        key = group_key(image_path.stem)
        groups[key].append(image_path)

    units: list[Unit] = []
    for key in sorted(groups):
        paths = tuple(sorted(groups[key], key=lambda path: path.name))
        atomic = len(paths) > 1
        units.append(Unit(key=key, image_paths=paths, atomic=atomic))
    return units


def normalize_ratios(train_ratio: float, valid_ratio: float, test_ratio: float) -> dict[str, float]:
    total = train_ratio + valid_ratio + test_ratio
    if total <= 0:
        raise SystemExit("Split ratios must sum to a positive value.")
    return {
        "train": train_ratio / total,
        "valid": valid_ratio / total,
        "test": test_ratio / total,
    }


def build_targets(total_images: int, ratios: dict[str, float]) -> dict[str, int]:
    train_target = int(round(total_images * ratios["train"]))
    valid_target = int(round(total_images * ratios["valid"]))
    test_target = total_images - train_target - valid_target
    return {"train": train_target, "valid": valid_target, "test": test_target}


def assign_units(units: list[Unit], targets: dict[str, int]) -> dict[str, list[Unit]]:
    assignments: dict[str, list[Unit]] = {split: [] for split in SPLITS}
    remaining = targets.copy()

    atomic_units = [unit for unit in units if unit.atomic]
    single_units = [unit for unit in units if not unit.atomic]

    for unit in sorted(atomic_units, key=lambda item: stable_hash(item.key)):
        preferred_split = bucket_to_split(stable_hash(unit.key) % 100)
        if remaining[preferred_split] < unit.size:
            preferred_split = pick_best_split(remaining, unit.size)
        place_unit(assignments, remaining, unit, preferred_split)

    for unit in sorted(single_units, key=lambda item: stable_hash(item.key)):
        split = pick_best_split(remaining, unit.size)
        place_unit(assignments, remaining, unit, split)

    if any(value != 0 for value in remaining.values()):
        raise SystemExit(f"Split assignment did not exactly satisfy targets: {remaining}")

    return assignments


def bucket_to_split(bucket: int) -> str:
    if bucket < 80:
        return "train"
    if bucket < 90:
        return "valid"
    return "test"


def pick_best_split(remaining: dict[str, int], size: int) -> str:
    candidates = [split for split in SPLITS if remaining[split] >= size]
    if not candidates:
        raise SystemExit(f"Cannot place unit of size {size}; remaining counts are {remaining}")
    return max(candidates, key=lambda split: (remaining[split], -SPLITS.index(split)))


def place_unit(
    assignments: dict[str, list[Unit]],
    remaining: dict[str, int],
    unit: Unit,
    split: str,
) -> None:
    if remaining[split] < unit.size:
        raise SystemExit(f"Split '{split}' cannot fit unit {unit.key} of size {unit.size}")
    assignments[split].append(unit)
    remaining[split] -= unit.size


def write_data_yaml(output_dir: Path) -> None:
    yaml_text = "\n".join(
        [
            f"path: {output_dir.as_posix()}",
            "train: train/images",
            "val: valid/images",
            "test: test/images",
            "kpt_shape: [6, 3]",
            "flip_idx: [0, 2, 1, 3, 4, 5]",
            "names:",
            "  0: bike",
            "keypoints:",
            "  0: bottom_bracket",
            "  1: rear_axle",
            "  2: front_axle",
            "  3: saddle_top",
            "  4: saddle_nose",
            "  5: handlebar_contact",
            "",
        ]
    )
    (output_dir / "data.yaml").write_text(yaml_text, encoding="utf-8")


def write_manifest(output_dir: Path, rows: list[dict[str, str | int]]) -> None:
    manifest_path = output_dir / "split_manifest.csv"
    with manifest_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=["split", "unit_key", "unit_size", "atomic", "image", "label"],
        )
        writer.writeheader()
        writer.writerows(rows)


def print_summary(output_dir: Path, assignments: dict[str, list[Unit]], targets: dict[str, int]) -> None:
    print(f"Prepared split dataset: {output_dir}")
    for split in SPLITS:
        image_count = sum(unit.size for unit in assignments[split])
        unit_count = len(assignments[split])
        print(f"{split}: images={image_count}, units={unit_count}, target={targets[split]}")


if __name__ == "__main__":
    main()
