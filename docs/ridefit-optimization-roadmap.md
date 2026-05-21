# RideFit AI 可落地优化清单

更新日期：2026-05-08

## 当前基线

RideFit AI 当前已经可用：

- MediaPipe Pose + OpenCV 做视频/图片姿态识别。
- 计算膝关节最大伸展角、髋关节最小角、背部平均前倾角、肘关节平均角。
- 支持样例视频、本地视频、本地图片入口。
- 支持问卷上下文、半自动六点车身标点、车身参数估算和 agent 综合报告。
- 已训练 YOLO11n-pose 骑行人体 7 点模型，但实测泛化弱于 MediaPipe。
- 公开自行车结构关键点候选没有达到直接替代人工六点标点的标准。

因此，短期优化重点不是马上换模型，而是提升当前流程的稳定性、可信度和演示说服力。

## 优先级总览

| 优先级 | 优化项 | 改进位置 | 成本 | 依赖 | 课程展示价值 | 建议 |
| --- | --- | --- | --- | --- | --- | --- |
| P0 | 采集质量门控和重拍指导 | 后端返回 + 前端提示 + agent 报告 | 低 | 无新依赖 | 高 | 立即做 |
| P0 | 相位感知指标和有效帧可信度 | 姿态分析算法 | 低到中 | 无新依赖 | 高 | 立即做 |
| P0 | 前后对比报告 | 前端流程 + 后端 report | 中 | 无新依赖 | 高 | 适合 PPT 和演示视频 |
| P1 | 报告置信等级 | agent_context + UI | 低 | 无新依赖 | 高 | 立即做 |
| P1 | 样例素材分级和一键推荐样例 | samples 元数据 + UI | 低 | 无新依赖 | 中高 | 立即做 |
| P1 | MediaPipe Pose Landmarker 迁移评估 | 后端姿态服务 | 中 | mediapipe task 模型文件 | 中 | 先做实验分支 |
| P2 | Sports2D 作为对照/验证工具 | 离线评估脚本 | 中 | sports2d/rtmlib | 中 | 不进主流程 |
| P2 | 自建六点车身结构数据集 | 标注 + YOLO pose | 中到高 | label 工具 + 训练环境 | 高 | 有时间再做 |
| P3 | RTMPose/MMPose 替代人体姿态 | 后端模型服务 | 高 | PyTorch/MMCV/MMDeploy | 中 | 不建议当前主线 |
| P3 | SAM 2 / GroundingDINO 辅助手动标点 | 标注或预填 | 高 | 大模型/显存/下载 | 中 | 只写扩展方向 |
| P3 | OpenCap/Pose2Sim 3D 动作学 | 研究扩展 | 高 | 双相机/校准/GPU/OpenSim | 高但重 | 不进课程 MVP |

## P0: 采集质量门控和重拍指导

### 要解决的问题

当前分析成功后主要显示 score 和 frames_analyzed，但用户不一定知道结果是否足够可靠。单张图片只有 1 帧，视频如果只有少量有效帧，也可能给出看似具体的建议。

### 可落地做法

新增一个质量分层：

```text
excellent: 有效帧 >= 60，适合生成正式建议
usable: 20 <= 有效帧 < 60，适合初筛
weak: 5 <= 有效帧 < 20，只能做方向性参考
failed: 有效帧 < 5，建议重拍
single_image: 图片入口单独标记，只做初筛和标点入口
```

同时把重拍建议结构化输出：

- 固定机位，侧面拍摄。
- 10-20 秒视频优先，单图只做初筛。
- 骑手和整车入镜，肩、髋、膝、踝、手臂清楚可见。
- 镜头高度接近坐垫或五通高度。
- 尽量使用骑行台，保持稳定踏频。

### 为什么值得做

MyVeloFit 的产品流程强调短视频、骑行台、AI 分析和个性化建议；Bike Fast Fit 的 App Store 描述强调自动捕捉 3.5 秒、约 4-5 个完整踩踏周期。Retül 的专业流程也先做身体评估，再用动态数据支持调车决策。RideFit AI 不需要复制商业产品，但应该学习它们的共同点：先保证输入质量，再谈建议。

### 接入成本

低。当前 `AnalysisResponse` 已有 `frames_analyzed`、`duration_seconds`、`summary` 和 `recommendations`，可以先不改数据库，只在后端增加 quality label，前端展示警示条，agent report 根据 quality 降低结论强度。

## P0: 相位感知指标和有效帧可信度

### 要解决的问题

当前膝角取 `max(frame.knee)`，髋角取 `min(frame.hip)`，如果关键点抖动或只有少数帧，极值容易被噪声影响。视频测试中 `pexels-road-bike-5837703.mp4` 分数很高，但只有 6 个有效帧，不适合作为主演示样例。

### 可落地做法

先不做复杂曲线拟合，改用稳健统计：

- 膝关节最大伸展角使用 90 或 95 分位数，而不是单帧最大值。
- 髋关节最小角使用 5 或 10 分位数，而不是单帧最小值。
- 输出 `valid_frame_ratio = frames_analyzed / sampled_frames`。
- 输出 `pedal_phase_coverage` 简单估计：膝角曲线是否覆盖明显的伸展和屈曲区间。
- 如果 `max(knee) - min(knee) < 15 deg`，提示视频可能没有覆盖完整踩踏相位。

### 为什么值得做

Fonda, Sarabon and Li 2014 认为 2D kinematics 可用于 bike fitting 的膝角评估，但也提示不同方法存在差异，精度不能过度解读。Bini and Priego-Quesada 2022 的系统综述支持用动态膝角配置坐垫高度。RideFit AI 当前正是动态视频方案，应该用稳健动态指标，而不是依赖单帧极值。

### 接入成本

低到中。只需要改 `backend/app/services/pose_analysis.py` 的 `_build_response` 统计逻辑，再同步 report 文案。

## P0: 前后对比报告

### 要解决的问题

单次分析容易变成“算命式建议”。Bike fitting 更合理的交互是：小幅调整一个变量，重拍同机位视频，比较指标变化。

### 可落地做法

新增对比模式：

```text
before analysis + after analysis + optional geometry_before/after
-> delta metrics
-> agent 对比报告
```

对比重点：

- 膝关节伸展角变化，判断坐垫高度调整是否朝参考区间靠近。
- 背部前倾角和肘角变化，判断 reach/drop 调整是否影响上肢压力。
- score 只做辅助，主要展示指标差值和有效帧质量。
- 报告强制提示“一次只改一个变量”。

### 为什么值得做

现有知识库已经建议小幅调整并同机位复拍。把它做成 UI 流程后，课程展示会比单次报告更有机器学习应用价值：系统不是直接宣称最优 fit，而是支持实验式迭代。

### 接入成本

中。可先在前端保存两个 `AnalysisResponse`，调用现有 `/api/report` 前增加 delta summary，不一定要新增复杂数据库。

## P1: 报告置信等级

### 可落地做法

把报告分成三种语气：

```text
正式建议: 视频有效帧足够，车身标点完整，问卷完整
方向性建议: 视频可用但车身标点缺失或问卷不足
初筛提示: 图片入口或有效帧少
```

agent_context 增加：

- capture_type: video/image
- quality_level
- valid_frames
- geometry_completed: true/false
- missing_geometry_points
- should_avoid_strong_claims: true/false

### 为什么值得做

当前真实 agent 已经能谨慎说明“单图只有 1 帧，不能定案”。把这个约束结构化后，可以让本地规则报告和大模型 agent 行为一致。

## P1: 样例素材分级和演示入口

### 当前测试结论

推荐主样例：

```text
samples\pexels-man-road-side-4957761.mp4
score=68
frames=87
duration=37.24s
```

备选：

```text
samples\pexels-cycling-bicycle-20707898.mp4
score=75
frames=79
```

不建议主展示：

```text
samples\pexels-road-bike-5837703.mp4
score=97
frames=6
```

### 可落地做法

在 `samples/README.md` 或新增 `samples/manifest.json` 中标记：

- recommended: true/false
- reason
- frames_analyzed
- demo_rank

前端样例列表默认把推荐样例置顶，并显示“推荐演示”小标签。

### 接入成本

低。不会影响模型和后端核心逻辑。

## P1: MediaPipe Pose Landmarker 迁移评估

### 外部依据

Google AI Edge 文档说明 Pose Landmarker 支持 image、video、live stream 三种 running mode；输出包括图像坐标 landmarks、3D world landmarks，并可选输出 segmentation masks。

### 对 RideFit 的价值

可能改进：

- 用官方 video mode 的 `detect_for_video` 替代旧 `mp.solutions.pose.Pose` API，代码结构更清晰。
- 尝试 world landmarks 辅助判断左右侧、遮挡和异常深度。
- 可选 segmentation mask 判断人体是否完整入镜，提升质量门控。

限制：

- world landmarks 不是自行车几何标定，不能直接替代车身六点标点。
- 需要下载 `.task` 模型文件并验证当前 Windows 发布包打包方式。
- 迁移风险是打破现有稳定的 MediaPipe 入口，所以应先做脚本对照实验。

### 建议

先写离线脚本：

```text
backend/scripts/compare_mediapipe_landmarker.py
```

对同一批 10 个样例视频输出：

- 有效帧数
- 角度均值/分位数
- no_pose 数量
- 推理耗时
- preview 图

通过后再考虑进主流程。

## P2: Sports2D 作为离线对照工具

### 外部依据

Sports2D 是一个开源工具，用于从视频或 webcam 自动计算 2D 关节位置、关节角和身体节段角。其说明也提示：结果适合人物运动位于 2D 平面时，侧面或正面要尽量平行于运动平面。

### 对 RideFit 的价值

适合做离线验证：

- 与当前 MediaPipe 角度计算结果对照。
- 给 PPT 增加“我们参考了运动动作学开源工具，并最终选择更轻量的自实现流程”的说明。
- 检查膝角/髋角定义是否和常见运动分析工具一致。

不建议作为主流程：

- 新依赖较重。
- 当前项目已能计算核心角度。
- 课程演示更需要稳定启动和便携发布包。

## P2: 自建六点车身结构数据集

### 背景

公开 bicycle keypoint 候选已经验证过：

- Bike Keypoints v3 是 YOLO pose，但点位语义不明，不能稳定映射 RideFit 六点。
- bike-poe-keypoints 导出是普通检测框，不是 keypoint。
- Bike Frame / MTBTest 当前 ZIP 也是普通检测框。

### 可落地做法

如果有额外时间，直接自建：

```text
0 bottom_bracket
1 rear_axle
2 front_axle
3 saddle_top
4 saddle_nose
5 handlebar_contact
```

数据来源：

- RideFit 样例视频抽帧。
- 自己拍摄固定侧面骑行台视频抽帧。
- Bike Keypoints v3 筛出的 33 张可重标注素材。
- Bike Frame/MTBTest 中人体完整、侧面清晰的图片。

训练目标不是直接替代人工标点，而是自动预填：

```text
YOLO pose prediction -> UI 预填六点 -> 用户拖拽确认 -> 几何计算
```

课程指标：

- 每个点的检测率。
- 与人工标点的像素误差。
- 预填后用户需要修正的点数。
- 几何参数误差 cm。

## P3: RTMPose/MMPose

### 外部依据

MMPose 是 OpenMMLab 的 PyTorch pose estimation toolbox，支持人体、全身、手、脸、动物等 keypoint 任务和自定义数据集。RTMPose 是基于 MMPose 的实时多人姿态估计方案。

### 对 RideFit 的价值

可能比 MediaPipe 更适合：

- 远景多人场景。
- 需要训练自定义人体/骑行关键点。
- 需要全身、脚、手更细粒度关键点。

当前不建议主线接入：

- Windows 便携包会明显变重。
- PyTorch/MMCV/MMDeploy 依赖复杂。
- 本机无独立 GPU。
- 已训练 YOLO 骑行人体模型泛化不如 MediaPipe，说明当前瓶颈更多是数据域和采集质量，不只是模型架构。

## P3: SAM 2 / GroundingDINO / Depth Anything

### 外部依据

SAM 2 是 Meta 的图像和视频统一分割模型，可通过点击、框或 mask 提示选择对象并跨视频帧跟踪。GroundingDINO 是开放词汇目标检测模型，可用文本提示检测对象。Depth Anything V2 是单目深度估计模型。

### 对 RideFit 的价值

这些模型可以作为辅助工具：

- SAM 2：帮助标注骑手/自行车区域，做数据清洗或半自动 mask。
- GroundingDINO：尝试用文本找 bicycle、wheel、saddle、handlebar，辅助人工标点。
- Depth Anything：用于判断明显透视问题或前后轮深度差异，但不能提供真实尺寸。

当前不建议进产品主流程：

- 对五通、轴心、坐垫鼻端这类精确点位仍需专门标注。
- 推理依赖大，发布包会膨胀。
- 对课程 MVP 的边际收益低于质量门控、对比报告和稳健统计。

## P3: OpenCap / Pose2Sim 3D 动作学

### 外部依据

OpenCap 使用两台手机视频做 3D motion capture，云端生成 scaled OpenSim model 并计算 inverse kinematics。OpenCap Core 也提供开源处理管线，但本地运行对环境和 GPU 有要求。Pose2Sim 是多相机 markerless kinematics 工作流，可从 2D pose 到 3D OpenSim motion。

### 对 RideFit 的价值

很适合写进“未来工作”：

- 当前 RideFit 是单侧面 2D 初筛。
- 未来可以做双相机 3D 骑行动作学，分析髋膝踝三维运动、骨盆稳定、左右差异。

当前不建议实现：

- 双机位、校准、同步、OpenSim 逆运动学都超出课程 MVP。
- 本机硬件和发布包不适合。
- 项目定位是普通用户初筛工具，不是研究级运动捕捉系统。

## 最建议立刻实现的 5 件事

1. 后端新增 `quality_level` 和 `quality_warnings`。
2. 膝角/髋角由极值改为分位数统计，并保留原始极值作 debug。
3. 前端在报告顶部显示“正式建议/方向性建议/初筛提示”。
4. 样例列表置顶 `pexels-man-road-side-4957761.mp4`，标记为推荐演示样例。
5. 增加 before/after 对比页面或最小版对比卡片。

## 推荐 PPT 表述

可以这样讲：

```text
RideFit AI 没有把大模型当成黑盒裁判。系统先用 MediaPipe 提取可解释的人体姿态指标，再用质量门控判断输入是否可靠，最后结合问卷和人工确认的车身标点生成谨慎的 fitting 建议。公开 bicycle keypoint 数据集已经调研和实测，但当前没有能直接替代六点车身标点的模型，所以我们把自动结构点识别定位为后续预填扩展，而不是 MVP 的不稳定依赖。
```

## 来源

- MediaPipe Pose Landmarker Python guide: https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker/python
- Sports2D GitHub: https://github.com/davidpagnon/Sports2D
- Sports2D JOSS paper: https://joss.theoj.org/papers/10.21105/joss.06849
- Pose2Sim GitHub: https://github.com/perfanalytics/pose2sim
- OpenCap Mobilize Center: https://mobilize.stanford.edu/software/opencap/
- OpenCap Core GitHub: https://github.com/stanfordnmbl/opencap-core
- MMPose model zoo/docs: https://mmpose.readthedocs.io/en/latest/model_zoo.html
- RTMPose paper record: https://huggingface.co/papers/2303.07399
- SAM 2 project page: https://ai.meta.com/sam2/
- GroundingDINO GitHub: https://github.com/IDEA-Research/GroundingDINO
- Depth Anything V2 GitHub: https://github.com/DepthAnything/Depth-Anything-V2
- MyVeloFit markerless motion capture page: https://www.myvelofit.com/insights/ai-bike-fit-motion-capture-fit/
- Retül Fit: https://www.retul.com/retul-fit
- Bike Fast Fit Elite App Store page: https://apps.apple.com/us/app/bike-fast-fit-elite/id1145619812
- Bini and Priego-Quesada 2022 saddle height systematic review: https://pubmed.ncbi.nlm.nih.gov/34706617/
- Fonda, Sarabon and Li 2014 2D kinematics bike fitting: https://www.tandfonline.com/doi/abs/10.1080/02640414.2013.868919
- Gatti et al. 2022 saddle height equations: https://pubmed.ncbi.nlm.nih.gov/33691592/
- Holliday and Swart 2021 bicycle configuration determinants: https://pmc.ncbi.nlm.nih.gov/articles/PMC9219349/
