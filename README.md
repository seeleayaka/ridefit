# RideFit AI

基于计算机视觉的自行车骑姿评估系统。

## 项目定位

RideFit AI 面向普通自行车爱好者。用户上传侧面骑行视频后，系统会提取人体姿态关键点，计算膝关节、髋关节、背部前倾角、肘关节等指标，并生成骑姿评分和调整建议。

本项目只提供骑姿参考，不作为医疗诊断或专业 bike fitting 替代。

## 技术栈

- Frontend: Next.js + TypeScript
- Backend: FastAPI
- Model service: Python + MediaPipe + OpenCV
- Deployment: Vercel + Render

## 目录结构

```text
E:\machinelearnhomework
├── frontend
├── backend
│   ├── app
│   │   ├── main.py
│   │   ├── schemas
│   │   └── services
│   └── requirements.txt
├── docs
└── samples
```

## 本地运行

后端：

```powershell
cd E:\machinelearnhomework\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

前端：

```powershell
cd E:\machinelearnhomework\frontend
npm install
npm run dev
```

## MVP 功能

1. 上传侧面骑行视频。
2. 后端抽帧并进行姿态估计。
3. 计算膝、髋、肘、背部角度。
4. 生成骑姿评分和调整建议。
5. 前端展示关键帧、角度曲线和分析报告。

## 调试界面

打开 `http://localhost:3000` 后可以：

- 查看后端 API 状态。
- 从 `samples` 目录选择样例视频并一键分析。
- 上传本地视频分析。
- 查看有效帧数量、视频质量判断、骨架关键帧、角度指标、膝关节曲线和建议。

推荐先用 `pexels-man-road-side-4957761.mp4` 调试。

## Agent 接入位置

当前流程：

```text
视频
  -> OpenCV 抽帧
  -> MediaPipe Pose 关键点
  -> 几何角度与质量指标
  -> 规则生成初版建议
  -> 前端报告
```

后续 agent 应接在“几何角度与质量指标”之后：

```text
结构化分析 JSON + docs/bike-fitting-knowledge.md
  -> AI agent 生成解释性 fitting 报告
  -> 前端展示自然语言报告
```

agent 不直接看视频做判断；它只解释算法产出的结构化指标。

当前已新增 `/api/report` 作为 agent 接入前的报告草稿接口。前端完成半自动车身标点后，会把姿态分析结果、问卷上下文和车身参数估算一起提交给该接口，返回综合建议、报告段落和 agent 上下文。

## 领域知识

- Bike fitting 知识库：`docs/bike-fitting-knowledge.md`
- 自行车关键点模型调研：`docs/bike-keypoint-model-research.md`
- 可落地优化清单：`docs/ridefit-optimization-roadmap.md`
- Roboflow 本地训练/推理流程：`docs/roboflow-local-training.md`
- 骑行人体 YOLO Pose 训练记录：`docs/cyclist-pose-yolo-training.md`
- 云端训练指南：`docs/cloud-training-guide.md`
- 云端训练 Notebook：`notebooks/cloud_bike_keypoint_training.ipynb`
- 演示视频脚本：`docs/demo-video-script.md`
- 样例素材说明：`samples/README.md`

## YOLO Pose 训练脚本

脚本模板在 `backend/scripts`：

- `download_roboflow_dataset.py`
- `train_bike_keypoints.py`
- `predict_bike_keypoints.py`

当前已用 `Indoor Trainer Keypoints` 数据集训练出骑行人体 7 点 YOLO Pose 模型：

```text
models\runs\cyclist-pose-yolo11n-cpu\weights\best.pt
```

训练依赖放在独立环境 `.train-venv`，避免污染后端 MediaPipe 环境。注意：这个模型识别的是骑手人体/接触关键点，不是五通、前后轴、头管等自行车结构点。
