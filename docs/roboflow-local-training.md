# Roboflow 到本地训练/推理流程

目标：把 Roboflow 上的自行车关键点数据集导出到本地，用 Ultralytics YOLO pose 训练一个自行车关键点模型，然后在本机对视频关键帧推理，得到五通、坐垫、车把、轮轴等点，用于估算车身参数。

## 依赖判断

当前项目后端虚拟环境还没有安装：

- `torch`
- `ultralytics`
- `roboflow`

`nvidia-smi` 当前不在 PATH，暂时无法确认 CUDA/GPU。可以先用 CPU 跑小规模 smoke test，正式训练最好用 NVIDIA GPU 或云端。

## 路线 A：Roboflow 网页导出 ZIP

适合不想把 API key 写进代码的情况。

1. 登录 Roboflow。
2. 打开目标 Universe 项目，例如：
   - Indoor Trainer Keypoints: https://universe.roboflow.com/ineeve/indoor-trainer-keypoints
   - Bike Keypoints: https://universe.roboflow.com/ed-wizeman-s-workspace/bike-keypoints
3. Fork / Download dataset，生成 dataset version。
4. Export 格式选择 `YOLOv8 Keypoint TXT` 或 Ultralytics/YOLO pose 兼容格式。
5. 下载 ZIP 到本机。
6. 解压到：

```text
E:\machinelearnhomework\datasets\indoor-trainer-keypoints-v1
```

7. 检查是否有 `data.yaml`，并确认其中包含：

```yaml
path: E:/machinelearnhomework/models/bike-keypoints-dataset
train: train/images
val: valid/images
kpt_shape: [N, 3]
names:
  0: bike
```

其中 `N` 是关键点数量。必须和标签文件里每行关键点数量一致。

## 路线 B：Python SDK 下载

适合有 Roboflow API key 的情况。

安装：

```powershell
cd E:\machinelearnhomework\backend
.\.venv\Scripts\python.exe -m pip install roboflow
```

设置环境变量：

```powershell
$env:ROBOFLOW_API_KEY="你的_api_key"
```

下载示例：

```python
from roboflow import Roboflow

rf = Roboflow(api_key="YOUR_ROBOFLOW_API_KEY")
project = rf.workspace("WORKSPACE_ID").project("PROJECT_ID")
version = project.version(1)
dataset = version.download(
    model_format="yolov8-keypoint",
    location=r"E:\machinelearnhomework\models\bike-keypoints-dataset",
)
print(dataset.location)
```

注意：

- `WORKSPACE_ID`、`PROJECT_ID`、version number 要以 Roboflow 页面给出的导出代码为准。
- Roboflow 官方文档说 Python SDK `version.download(...)` 会自动创建导出并解压到指定位置。
- Roboflow 导出代码会包含私有 key，不能提交到 Git。

## 本地训练

安装 Ultralytics：

```powershell
cd E:\machinelearnhomework\backend
.\.venv\Scripts\python.exe -m pip install ultralytics
```

训练命令：

```powershell
cd E:\machinelearnhomework
backend\.venv\Scripts\python.exe -m ultralytics pose train `
  model=yolo11n-pose.pt `
  data=datasets\indoor-trainer-keypoints-v1\data.local.yaml `
  epochs=80 `
  imgsz=640 `
  batch=8 `
  project=models\runs `
  name=bike-keypoints
```

如果没有 GPU：

```powershell
backend\.venv\Scripts\python.exe -m ultralytics pose train `
  model=yolo11n-pose.pt `
  data=datasets\indoor-trainer-keypoints-v1\data.local.yaml `
  epochs=10 `
  imgsz=512 `
  batch=2 `
  device=cpu `
  project=models\runs `
  name=bike-keypoints-cpu-smoke
```

训练输出：

```text
E:\machinelearnhomework\models\runs\bike-keypoints\weights\best.pt
```

## 本地推理

命令行：

```powershell
cd E:\machinelearnhomework
backend\.venv\Scripts\python.exe -m ultralytics pose predict `
  model=models\runs\bike-keypoints\weights\best.pt `
  source=samples\contact_sheets\pexels-man-road-side-4957761.jpg `
  imgsz=640 `
  save=True `
  project=models\predictions `
  name=bike-keypoints
```

Python：

```python
from ultralytics import YOLO

model = YOLO(r"E:\machinelearnhomework\models\runs\bike-keypoints\weights\best.pt")
results = model(r"E:\machinelearnhomework\samples\contact_sheets\pexels-man-road-side-4957761.jpg")

for result in results:
    print(result.boxes.xyxy)
    print(result.keypoints.xy)
    print(result.keypoints.conf)
```

## 关键点映射

训练前必须确认 Roboflow 数据集的关键点标签顺序。理想顺序：

```text
0 bottom_bracket
1 saddle_top
2 saddle_nose
3 handlebar_contact
4 front_axle
5 rear_axle
6 pedal_spindle
```

实际顺序必须从数据集的 `data.yaml`、Roboflow project metadata 或标签可视化中确认。不能猜。

## 当前已下载的数据集

用户已经从 Roboflow 导出了两个 ZIP：

```text
E:\edge\Indoor Trainer Keypoints.yolov8.zip
E:\edge\Indoor Trainer Keypoints.v1i.yolov8.zip
```

检查结果：

- `Indoor Trainer Keypoints.yolov8.zip`：523 images / 523 labels，但 `data.yaml` 缺少 `kpt_shape`，不作为 YOLO pose 训练主数据集。
- `Indoor Trainer Keypoints.v1i.yolov8.zip`：523 images / 523 labels，包含 `kpt_shape: [7, 3]`，这是当前应使用的 keypoint 数据集。

已解压到：

```text
E:\machinelearnhomework\datasets\indoor-trainer-keypoints-v1
```

数据量：

```text
train images=348 labels=348
valid images=45 labels=45
test images=130 labels=130
```

为了避免 Roboflow 原始 `data.yaml` 的相对路径在本地解析出错，项目新增了本地训练配置：

```text
E:\machinelearnhomework\datasets\indoor-trainer-keypoints-v1\data.local.yaml
```

后续训练优先使用 `data.local.yaml`。

## 从关键点计算车身参数

如果拿到关键点像素坐标：

- 坐垫高度：`distance(bottom_bracket, saddle_top)`
- 坐垫后移：`saddle reference x - bottom_bracket x`
- 把位 reach：`handlebar_contact x - bottom_bracket x`
- 把位 drop：`saddle_top y - handlebar_contact y`

换算厘米需要比例尺：

- 可用已知轮径：前后轮轴距离不能当轮径；如果能检测轮胎外圆或手动输入轮径，需要用像素直径换算。
- 更稳的是让用户输入一个已知距离，或在画面中放标定尺。

## 风险

- YOLO pose 对自定义关键点支持训练，但自动绘制非 COCO 骨架线可能不完整，必要时用 OpenCV 自己画线。
- Roboflow Universe 模型/数据集质量需要实际下载后检查。
- 室外非固定机位视频透视误差大，不适合精确车身参数。
- 自动模型输出必须允许人工修正，否则错误关键点会直接污染 fitting 建议。

## 当前建议

1. 先做半自动标点，保证大作业能稳定演示。
2. 有 Roboflow API key 后，优先测试 `Indoor Trainer Keypoints`。
3. 如果标签包含 fitting 需要的点，再接入本地 YOLO pose 推理。
4. 把自动识别结果作为“预填点位”，用户可以拖动修正。
