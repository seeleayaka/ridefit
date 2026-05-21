from __future__ import annotations

import argparse
import shutil
from dataclasses import dataclass
from pathlib import Path
from tkinter import (
    BOTH,
    BOTTOM,
    DISABLED,
    END,
    LEFT,
    NORMAL,
    RIGHT,
    TOP,
    X,
    Button,
    Canvas,
    Frame,
    Label,
    Listbox,
    StringVar,
    Tk,
    filedialog,
    messagebox,
)

from PIL import Image, ImageTk


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET_DIR = PROJECT_ROOT / "datasets" / "ridefit-bike-structure-v1"
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


@dataclass(frozen=True)
class KeypointSpec:
    key: str
    label: str
    short_label: str
    color: str


KEYPOINTS = [
    KeypointSpec("bottom_bracket", "五通中心", "五通", "#f97316"),
    KeypointSpec("rear_axle", "后轮轴心", "后轴", "#ec4899"),
    KeypointSpec("front_axle", "前轮轴心", "前轴", "#8b5cf6"),
    KeypointSpec("saddle_top", "坐垫上沿", "坐垫", "#22c55e"),
    KeypointSpec("saddle_nose", "坐垫鼻端", "鼻端", "#84cc16"),
    KeypointSpec("handlebar_contact", "车把握持点", "车把", "#06b6d4"),
]


class BikeKeypointLabeler:
    def __init__(self, dataset_dir: Path) -> None:
        self.dataset_dir = dataset_dir
        self.images: list[Path] = []
        self.current_index = -1
        self.original_image: Image.Image | None = None
        self.tk_image: ImageTk.PhotoImage | None = None
        self.scale = 1.0
        self.offset_x = 0
        self.offset_y = 0
        self.points: list[tuple[float, float] | None] = [None for _ in KEYPOINTS]
        self.image_item: int | None = None

        self.root = Tk()
        self.root.title("RideFit 自行车结构关键点标注器")
        self.root.geometry("1280x820")
        self.root.minsize(980, 680)

        self.status_text = StringVar(value="打开一张图片或一个图片文件夹开始标注")
        self.current_text = StringVar(value="当前等待：-")
        self.progress_text = StringVar(value="0 / 0")

        self._build_ui()
        self._ensure_dataset_dirs()
        self._write_data_yaml()

    def run(self) -> None:
        self.root.mainloop()

    def _build_ui(self) -> None:
        topbar = Frame(self.root, padx=10, pady=8, bg="#f5f7f7")
        topbar.pack(side=TOP, fill=X)

        Button(topbar, text="打开图片", command=self.open_image).pack(side=LEFT, padx=(0, 8))
        Button(topbar, text="打开文件夹", command=self.open_folder).pack(side=LEFT, padx=(0, 8))
        self.prev_button = Button(topbar, text="上一张", command=self.prev_image, state=DISABLED)
        self.prev_button.pack(side=LEFT, padx=(0, 8))
        self.next_button = Button(topbar, text="下一张", command=self.next_image, state=DISABLED)
        self.next_button.pack(side=LEFT, padx=(0, 8))
        Button(topbar, text="撤回点击", command=self.undo_point).pack(side=LEFT, padx=(0, 8))
        Button(topbar, text="清空本图", command=self.clear_points).pack(side=LEFT, padx=(0, 8))
        Button(topbar, text="保存标签", command=self.save_label).pack(side=LEFT, padx=(0, 8))
        Button(topbar, text="保存并下一张", command=self.save_and_next).pack(side=LEFT, padx=(0, 8))
        Button(topbar, text="打开输出目录", command=self.show_output_path).pack(side=LEFT)

        keypoint_bar = Frame(self.root, padx=10, pady=8, bg="#ffffff")
        keypoint_bar.pack(side=TOP, fill=X)
        self.keypoint_labels: list[Label] = []
        for index, spec in enumerate(KEYPOINTS, start=1):
            label = Label(
                keypoint_bar,
                text=f"{index}. {spec.label}",
                bg="#ffffff",
                fg="#25352f",
                padx=9,
                pady=5,
                relief="groove",
            )
            label.pack(side=LEFT, padx=(0, 6))
            self.keypoint_labels.append(label)

        info_bar = Frame(self.root, padx=10, pady=6, bg="#f5f7f7")
        info_bar.pack(side=TOP, fill=X)
        Label(info_bar, textvariable=self.current_text, bg="#f5f7f7", fg="#176b55", font=("Segoe UI", 11, "bold")).pack(
            side=LEFT,
        )
        Label(info_bar, textvariable=self.progress_text, bg="#f5f7f7", fg="#596963").pack(side=RIGHT)

        body = Frame(self.root)
        body.pack(fill=BOTH, expand=True)

        sidebar = Frame(body, width=280, padx=10, pady=10, bg="#ffffff")
        sidebar.pack(side=LEFT, fill="y")
        Label(sidebar, text="图片队列", bg="#ffffff", fg="#17201c", font=("Segoe UI", 11, "bold")).pack(anchor="w")
        self.image_listbox = Listbox(sidebar, width=38, activestyle="dotbox")
        self.image_listbox.pack(fill=BOTH, expand=True, pady=(8, 0))
        self.image_listbox.bind("<<ListboxSelect>>", self.select_from_list)

        canvas_frame = Frame(body, bg="#17201c")
        canvas_frame.pack(side=RIGHT, fill=BOTH, expand=True)
        self.canvas = Canvas(canvas_frame, bg="#17201c", highlightthickness=0)
        self.canvas.pack(fill=BOTH, expand=True)
        self.canvas.bind("<Button-1>", self.handle_canvas_click)
        self.canvas.bind("<Configure>", self.redraw)

        bottombar = Frame(self.root, padx=10, pady=7, bg="#f5f7f7")
        bottombar.pack(side=BOTTOM, fill=X)
        Label(bottombar, textvariable=self.status_text, bg="#f5f7f7", fg="#596963").pack(side=LEFT)

        self._refresh_keypoint_bar()

    def open_image(self) -> None:
        file_path = filedialog.askopenfilename(
            title="选择自行车图片",
            filetypes=[("Image files", "*.jpg *.jpeg *.png *.bmp *.webp"), ("All files", "*.*")],
        )
        if not file_path:
            return
        self.images = [Path(file_path)]
        self.current_index = 0
        self._refresh_image_list()
        self.load_current_image()

    def open_folder(self) -> None:
        folder_path = filedialog.askdirectory(title="选择包含自行车图片的文件夹")
        if not folder_path:
            return
        images = [
            path
            for path in sorted(Path(folder_path).iterdir())
            if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
        ]
        if not images:
            messagebox.showwarning("没有图片", "这个文件夹里没有支持的图片文件。")
            return
        self.images = images
        self.current_index = 0
        self._refresh_image_list()
        self.load_current_image()

    def prev_image(self) -> None:
        if self.current_index > 0:
            self.current_index -= 1
            self.load_current_image()

    def next_image(self) -> None:
        if self.current_index + 1 < len(self.images):
            self.current_index += 1
            self.load_current_image()

    def select_from_list(self, _event: object) -> None:
        selection = self.image_listbox.curselection()
        if not selection:
            return
        index = int(selection[0])
        if index != self.current_index:
            self.current_index = index
            self.load_current_image()

    def load_current_image(self) -> None:
        if not self.images or self.current_index < 0:
            return
        image_path = self.images[self.current_index]
        try:
            self.original_image = Image.open(image_path).convert("RGB")
        except OSError as exc:
            messagebox.showerror("打开失败", f"无法打开图片：{image_path}\n{exc}")
            return
        self.points = self._load_existing_points(image_path)
        self.status_text.set(f"当前图片：{image_path}")
        self.progress_text.set(f"{self.current_index + 1} / {len(self.images)}")
        self.prev_button.config(state=NORMAL if self.current_index > 0 else DISABLED)
        self.next_button.config(state=NORMAL if self.current_index + 1 < len(self.images) else DISABLED)
        self._select_listbox_index()
        self.redraw()
        self._refresh_keypoint_bar()

    def handle_canvas_click(self, event: object) -> None:
        if self.original_image is None:
            return
        current = self._next_missing_index()
        if current is None:
            self.status_text.set("本图 6 个点已经标完；可保存或清空后重标。")
            return

        x = (getattr(event, "x") - self.offset_x) / self.scale
        y = (getattr(event, "y") - self.offset_y) / self.scale
        width, height = self.original_image.size
        if x < 0 or y < 0 or x > width or y > height:
            return

        self.points[current] = (float(x), float(y))
        spec = KEYPOINTS[current]
        self.status_text.set(f"已标注：{spec.label} ({x:.1f}, {y:.1f})")
        self.redraw()
        self._refresh_keypoint_bar()

    def undo_point(self) -> None:
        for index in range(len(self.points) - 1, -1, -1):
            if self.points[index] is not None:
                self.points[index] = None
                self.status_text.set(f"已撤回：{KEYPOINTS[index].label}")
                self.redraw()
                self._refresh_keypoint_bar()
                return
        self.status_text.set("没有可撤回的点。")

    def clear_points(self) -> None:
        self.points = [None for _ in KEYPOINTS]
        self.status_text.set("已清空当前图片标注。")
        self.redraw()
        self._refresh_keypoint_bar()

    def save_and_next(self) -> None:
        if self.save_label() and self.current_index + 1 < len(self.images):
            self.next_image()

    def save_label(self) -> bool:
        if self.original_image is None or not self.images:
            messagebox.showwarning("没有图片", "请先打开图片或文件夹。")
            return False
        missing = [KEYPOINTS[index].label for index, point in enumerate(self.points) if point is None]
        if missing:
            messagebox.showwarning("点位未完成", "还缺少：" + "、".join(missing))
            return False

        image_path = self.images[self.current_index]
        width, height = self.original_image.size
        image_target = self.dataset_dir / "images" / image_path.name
        label_target = self.dataset_dir / "labels" / f"{image_path.stem}.txt"

        shutil.copy2(image_path, image_target)
        label_target.write_text(self._format_yolo_pose_label(width, height), encoding="utf-8")
        self._write_data_yaml()
        self.status_text.set(f"已保存：{label_target}")
        self._refresh_image_list()
        self._select_listbox_index()
        return True

    def show_output_path(self) -> None:
        messagebox.showinfo(
            "输出目录",
            f"数据集目录：\n{self.dataset_dir}\n\n训练配置：\n{self.dataset_dir / 'data.yaml'}",
        )

    def redraw(self, _event: object | None = None) -> None:
        self.canvas.delete("all")
        self.image_item = None
        if self.original_image is None:
            self.canvas.create_text(
                max(240, self.canvas.winfo_width() // 2),
                max(180, self.canvas.winfo_height() // 2),
                text="打开图片或文件夹开始标注",
                fill="#dce6e3",
                font=("Segoe UI", 18, "bold"),
            )
            return

        width, height = self.original_image.size
        canvas_width = max(1, self.canvas.winfo_width())
        canvas_height = max(1, self.canvas.winfo_height())
        self.scale = min(canvas_width / width, canvas_height / height, 1.0)
        display_width = max(1, int(width * self.scale))
        display_height = max(1, int(height * self.scale))
        self.offset_x = (canvas_width - display_width) // 2
        self.offset_y = (canvas_height - display_height) // 2

        display_image = self.original_image.resize((display_width, display_height), Image.Resampling.LANCZOS)
        self.tk_image = ImageTk.PhotoImage(display_image)
        self.image_item = self.canvas.create_image(self.offset_x, self.offset_y, anchor="nw", image=self.tk_image)

        self._draw_lines()
        for index, point in enumerate(self.points):
            if point is not None:
                self._draw_point(index, point)

    def _draw_lines(self) -> None:
        line_pairs = [(1, 2), (0, 3), (0, 5), (3, 4)]
        for start, end in line_pairs:
            a = self.points[start]
            b = self.points[end]
            if a is None or b is None:
                continue
            self.canvas.create_line(
                self._screen_x(a[0]),
                self._screen_y(a[1]),
                self._screen_x(b[0]),
                self._screen_y(b[1]),
                fill="#ffffff",
                width=2,
                dash=(4, 5),
            )

    def _draw_point(self, index: int, point: tuple[float, float]) -> None:
        spec = KEYPOINTS[index]
        x = self._screen_x(point[0])
        y = self._screen_y(point[1])
        radius = 7
        self.canvas.create_oval(x - radius, y - radius, x + radius, y + radius, fill=spec.color, outline="#ffffff", width=2)
        self.canvas.create_text(
            x + 10,
            y - 12,
            text=f"{index + 1}.{spec.short_label}",
            fill="#ffffff",
            anchor="w",
            font=("Segoe UI", 10, "bold"),
        )

    def _screen_x(self, x: float) -> float:
        return self.offset_x + x * self.scale

    def _screen_y(self, y: float) -> float:
        return self.offset_y + y * self.scale

    def _next_missing_index(self) -> int | None:
        for index, point in enumerate(self.points):
            if point is None:
                return index
        return None

    def _refresh_keypoint_bar(self) -> None:
        current = self._next_missing_index()
        for index, label in enumerate(self.keypoint_labels):
            spec = KEYPOINTS[index]
            if self.points[index] is not None:
                label.config(text=f"✓ {index + 1}. {spec.label}", bg="#e8f5ef", fg="#165642")
            elif current == index:
                label.config(text=f"→ {index + 1}. {spec.label}", bg="#176b55", fg="#ffffff")
            else:
                label.config(text=f"{index + 1}. {spec.label}", bg="#ffffff", fg="#25352f")

        if current is None:
            self.current_text.set("当前等待：已完成，可保存")
        else:
            self.current_text.set(f"当前等待：{current + 1}. {KEYPOINTS[current].label}")

    def _refresh_image_list(self) -> None:
        self.image_listbox.delete(0, END)
        for image in self.images:
            prefix = "✓ " if (self.dataset_dir / "labels" / f"{image.stem}.txt").exists() else "  "
            self.image_listbox.insert(END, prefix + image.name)
        self._select_listbox_index()

    def _select_listbox_index(self) -> None:
        self.image_listbox.selection_clear(0, END)
        if 0 <= self.current_index < len(self.images):
            self.image_listbox.selection_set(self.current_index)
            self.image_listbox.see(self.current_index)

    def _load_existing_points(self, image_path: Path) -> list[tuple[float, float] | None]:
        if self.original_image is None:
            return [None for _ in KEYPOINTS]
        label_path = self.dataset_dir / "labels" / f"{image_path.stem}.txt"
        if not label_path.exists():
            return [None for _ in KEYPOINTS]

        parts = label_path.read_text(encoding="utf-8").strip().split()
        expected = 5 + len(KEYPOINTS) * 3
        if len(parts) != expected:
            return [None for _ in KEYPOINTS]

        width, height = self.original_image.size
        loaded: list[tuple[float, float] | None] = []
        values = [float(value) for value in parts[5:]]
        for index in range(0, len(values), 3):
            x_norm, y_norm, visibility = values[index : index + 3]
            if visibility <= 0:
                loaded.append(None)
            else:
                loaded.append((x_norm * width, y_norm * height))
        return loaded

    def _format_yolo_pose_label(self, width: int, height: int) -> str:
        xs = [point[0] for point in self.points if point is not None]
        ys = [point[1] for point in self.points if point is not None]
        min_x = max(0.0, min(xs))
        max_x = min(float(width), max(xs))
        min_y = max(0.0, min(ys))
        max_y = min(float(height), max(ys))
        pad_x = max(4.0, (max_x - min_x) * 0.2)
        pad_y = max(4.0, (max_y - min_y) * 0.2)
        min_x = max(0.0, min_x - pad_x)
        max_x = min(float(width), max_x + pad_x)
        min_y = max(0.0, min_y - pad_y)
        max_y = min(float(height), max_y + pad_y)

        box_center_x = ((min_x + max_x) / 2) / width
        box_center_y = ((min_y + max_y) / 2) / height
        box_width = max(1.0, max_x - min_x) / width
        box_height = max(1.0, max_y - min_y) / height

        values = [0, box_center_x, box_center_y, box_width, box_height]
        for point in self.points:
            if point is None:
                values.extend([0.0, 0.0, 0])
            else:
                values.extend([point[0] / width, point[1] / height, 2])

        return " ".join(_format_label_value(value) for value in values) + "\n"

    def _ensure_dataset_dirs(self) -> None:
        (self.dataset_dir / "images").mkdir(parents=True, exist_ok=True)
        (self.dataset_dir / "labels").mkdir(parents=True, exist_ok=True)

    def _write_data_yaml(self) -> None:
        yaml_text = "\n".join(
            [
                f"path: {self.dataset_dir.as_posix()}",
                "train: images",
                "val: images",
                "test: images",
                "kpt_shape: [6, 3]",
                "flip_idx: [0, 2, 1, 3, 4, 5]",
                "names:",
                "  0: bike",
                "keypoints:",
                *[f"  {index}: {spec.key}" for index, spec in enumerate(KEYPOINTS)],
                "",
            ],
        )
        (self.dataset_dir / "data.yaml").write_text(yaml_text, encoding="utf-8")


def _format_label_value(value: float | int) -> str:
    if isinstance(value, int):
        return str(value)
    return f"{value:.6f}".rstrip("0").rstrip(".")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="RideFit bicycle structure keypoint labeler.")
    parser.add_argument(
        "--dataset-dir",
        type=Path,
        default=DEFAULT_DATASET_DIR,
        help="Output YOLO pose dataset directory.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    app = BikeKeypointLabeler(args.dataset_dir)
    app.run()


if __name__ == "__main__":
    main()
