# RideFit AI 项目计划

## 目标

在一个月内完成一个可上线演示的自行车骑姿评估 Web 应用，并准备 PPT 与 3 分钟以内演示视频。

## MVP

- Next.js 前端上传视频。
- FastAPI 后端接收视频。
- OpenCV 抽帧。
- MediaPipe Pose 获取关键点。
- 计算膝、髋、肘、背部角度。
- 输出评分和建议。

## 风险控制

- 限制视频为侧面、全身入镜、10-20 秒。
- 限制上传文件大小，避免 Render 处理过慢。
- 使用 `opencv-python-headless` 降低部署依赖风险。
- 先完成图片/关键帧分析，再扩展完整视频分析。
- 使用 `docs/bike-fitting-knowledge.md` 作为 agent 的固定知识库，避免让 agent 凭感觉给出过度结论。
- 自行车车身参数先采用半自动标点方案；自动关键点检测作为扩展，调研记录在 `docs/bike-keypoint-model-research.md`。

## 答辩表达

项目不是专业医疗诊断，而是运动姿态的初步自查工具。核心价值是把姿态估计模型输出的关键点转化为骑行者能理解的角度指标和调整建议。

## 样例素材

- 当前主样例视频是 `samples/pexels-man-road-side-4957761.mp4`，角度比最初下载的视频更接近侧面。
- 备选视频包括 `samples/pexels-cycling-bicycle-20707898.mp4` 和 `samples/pexels-stationary-bike-7689605.mp4`。
- 样例视频用于开发测试；最终演示最好使用自己拍摄的固定机位侧面骑行视频。
- 素材许可记录在 `samples/README.md`。
