# RideFit AI 云端训练指南

目标：在 Colab/Kaggle 这类有 GPU 的云端环境训练自行车关键点模型，导出 `best.pt` 后拿回本地，用 CPU 做关键帧推理。

推荐顺序：

1. 先做主线功能：MediaPipe 人体姿态 + 问卷 + agent 报告。
2. 如果要做自动车身参数估算，再训练自行车关键点模型。
3. 云端训练得到 `best.pt`。
4. 本地只做推理，不在核显电脑上完整训练。

## 你需要准备

- Roboflow 账号。
- Roboflow API key。
- 一个可用的数据集：
  - 优先：Indoor Trainer Keypoints。
  - 备选：Bike Keypoints。
- Colab 或 Kaggle Notebook。

## Colab 路线

1. 打开 Google Colab，新建 notebook。
2. Runtime -> Change runtime type -> GPU。
3. 上传或打开项目里的 notebook：

```text
E:\machinelearnhomework\notebooks\cloud_bike_keypoint_training.ipynb
```

4. 在 Colab 里设置 secret 或临时环境变量：

```python
import os
os.environ["ROBOFLOW_API_KEY"] = "你的_key"
```

5. 按 notebook 从上到下运行。
6. 训练完成后下载：

```text
runs/pose/bike-keypoints/weights/best.pt
```

7. 放回本地：

```text
E:\machinelearnhomework\models\runs\bike-keypoints\weights\best.pt
```

## Kaggle 路线

1. 新建 Kaggle Notebook。
2. Settings -> Accelerator -> GPU。
3. Add-ons / Secrets 添加 `ROBOFLOW_API_KEY`。
4. 上传 notebook 或复制里面的 cell。
5. 运行训练。
6. 从右侧 Output 下载 `best.pt`。

## 本地推理

云端训练完后，本地只需要安装推理依赖：

```powershell
cd E:\machinelearnhomework\backend
.\.venv\Scripts\python.exe -m pip install torch ultralytics
```

然后运行：

```powershell
cd E:\machinelearnhomework
backend\.venv\Scripts\python.exe backend\scripts\predict_bike_keypoints.py `
  --model models\runs\bike-keypoints\weights\best.pt `
  --source samples\contact_sheets\pexels-man-road-side-4957761.jpg
```

注意：CPU 推理会慢，但单张关键帧可接受。

## 关键风险

- Roboflow 数据集的关键点顺序必须确认，不能猜。
- 如果数据集没有五通、坐垫、车把、轮轴等 fitting 需要的点，就不能直接用于车身参数。
- 训练好的模型输出最好作为“预标点”，用户仍然需要能手动修正。
- 车身参数换算厘米必须有比例尺，例如轮径或画面里的标定尺。

## 作业中怎么讲

可以把这部分作为扩展模块：

> 本项目主线使用 MediaPipe 进行人体姿态分析。对于自行车几何参数，第一版采用半自动关键点标注。高级版计划使用 Roboflow 的 bike-fit keypoint dataset 在云端训练 YOLO pose 模型，自动识别五通、坐垫、车把、轮轴等自行车关键点，再与人体姿态联合生成 fitting 建议。

## 当前 Roboflow 数据集信息

从 Roboflow 下载面板确认到：

```text
WORKSPACE_ID = ydl1234560612-163-com
PROJECT_ID = indoor-trainer-keypoints-rtok7
VERSION = 1
FORMAT = yolov8
```

注意：API key 不写进文档和代码，仍然用 `ROBOFLOW_API_KEY` 环境变量或 Notebook Secret。

## 当前本地已准备的数据集

Roboflow 网页导出了两个 ZIP，已检查后确定使用这个：

```text
E:\edge\Indoor Trainer Keypoints.v1i.yolov8.zip
```

它包含 YOLOv8 keypoint 配置：

```yaml
kpt_shape: [7, 3]
```

已解压到项目目录：

```text
E:\machinelearnhomework\datasets\indoor-trainer-keypoints-v1
```

数据量：

```text
train images=348 labels=348
valid images=45 labels=45
test images=130 labels=130
```

本地新增了更稳定的训练配置：

```text
E:\machinelearnhomework\datasets\indoor-trainer-keypoints-v1\data.local.yaml
```

如果把数据集上传到 Kaggle/Colab，可以用这个 YAML 的结构重建路径，或者直接在 notebook 里把 `data` 指向云端解压后的 `data.yaml`/`data.local.yaml`。
