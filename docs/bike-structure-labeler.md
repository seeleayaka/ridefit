# RideFit 自行车结构关键点标注器

这个工具用于快速制作训练自行车结构识别模型所需的 YOLO pose 数据集。它不依赖主 RideFit Web 应用，是一个独立桌面标注器。

## 启动

双击：

```text
E:\machinelearnhomework\tools\启动自行车关键点标注器.bat
```

或命令行：

```powershell
cd E:\machinelearnhomework
backend\.venv\Scripts\python.exe -B tools\bike_keypoint_labeler.py
```

自定义输出目录：

```powershell
backend\.venv\Scripts\python.exe -B tools\bike_keypoint_labeler.py `
  --dataset-dir E:\machinelearnhomework\datasets\ridefit-bike-structure-v1
```

## 标注顺序

工具顶部会显示全部点位和当前等待点击的点位。当前 v1 使用 6 个 RideFit 结构点：

```text
0 bottom_bracket      五通中心
1 rear_axle           后轮轴心
2 front_axle          前轮轴心
3 saddle_top          坐垫上沿
4 saddle_nose         坐垫鼻端
5 handlebar_contact   车把握持点
```

注意：

- 按顶部高亮顺序点击图片。
- `handlebar_contact` 对公路车优先标手实际握持的 hood / grip 附近点。
- 如果某张图被遮挡严重、点位不可判断，建议跳过这张图，不要猜。
- 训练第一版自动预填模型时，先保证这 6 点一致性，比追求数量更重要。

## 操作

- `打开图片`：只标一张图。
- `打开文件夹`：批量载入文件夹中的 jpg/jpeg/png/bmp/webp。
- `撤回点击`：撤回最近一个已标点。
- `清空本图`：清空当前图片全部点。
- `保存标签`：复制图片并写入 YOLO pose 标签。
- `保存并下一张`：保存当前图后切到下一张。

图片队列中带 `✓` 的图片表示已经保存过标签。再次打开同名图片时，工具会读取已有标签并显示已标点。

## 输出格式

默认输出到：

```text
E:\machinelearnhomework\datasets\ridefit-bike-structure-v1
```

目录结构：

```text
ridefit-bike-structure-v1
├── images
├── labels
└── data.yaml
```

标签格式为 Ultralytics YOLO pose：

```text
class_id box_x box_y box_w box_h kp0_x kp0_y kp0_v ... kp5_x kp5_y kp5_v
```

- 坐标全部归一化到 0-1。
- `class_id` 固定为 `0`，类别名为 `bike`。
- 当前工具要求 6 个点全部标完才保存，所以关键点可见性 `v=2`。
- 检测框由 6 个关键点的外接框自动生成并加少量 padding。

## 训练命令

有 GPU 时：

```powershell
cd E:\machinelearnhomework
backend\.venv\Scripts\python.exe -m ultralytics pose train `
  model=yolo11n-pose.pt `
  data=datasets\ridefit-bike-structure-v1\data.yaml `
  epochs=80 `
  imgsz=640 `
  batch=8 `
  project=models\runs `
  name=ridefit-bike-structure
```

CPU smoke test：

```powershell
cd E:\machinelearnhomework
backend\.venv\Scripts\python.exe -m ultralytics pose train `
  model=yolo11n-pose.pt `
  data=datasets\ridefit-bike-structure-v1\data.yaml `
  epochs=5 `
  imgsz=512 `
  batch=2 `
  device=cpu `
  project=models\runs `
  name=ridefit-bike-structure-cpu-smoke
```

## 建议数据量

课程展示用的小模型可以先做：

- 30-50 张清晰侧面图：验证流程。
- 100-200 张清晰侧面图：更适合训练一个能预填点位的原型。

优先选固定侧面、整车清楚、车轮/五通/坐垫/车把可见的图片。质量低的图会比数量少更影响模型。
