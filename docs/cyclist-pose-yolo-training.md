# Cyclist YOLO Pose Training

This document records the local training run for the 7-keypoint cyclist pose model.

## Dataset

Dataset path:

```text
E:\machinelearnhomework\datasets\indoor-trainer-keypoints-v1
```

Local YAML:

```text
E:\machinelearnhomework\datasets\indoor-trainer-keypoints-v1\data.local.yaml
```

Split:

```text
train images=348 labels=348
valid images=45 labels=45
test images=130 labels=130
```

The dataset uses `kpt_shape: [7, 3]` and class name `cyclist`. Current visual inspection indicates the 7 keypoints are cyclist body/contact landmarks, not bicycle frame geometry points. This model is therefore a cyclist pose model, not a bottom-bracket/wheel-axle/head-tube model.

## Environment

Training dependencies are isolated from the FastAPI/MediaPipe backend:

```text
E:\machinelearnhomework\.train-venv
```

Reason: `ultralytics` currently installs NumPy 2.x, while the main backend uses MediaPipe and should keep `numpy>=1.26,<2`.

Installed training stack:

```text
torch 2.11.0+cpu
ultralytics 8.4.47
CUDA available: false
```

## Training Command

CPU training run:

```powershell
cd E:\machinelearnhomework
.\.train-venv\Scripts\python.exe backend\scripts\train_bike_keypoints.py `
  --data datasets\indoor-trainer-keypoints-v1\data.local.yaml `
  --model yolo11n-pose.pt `
  --epochs 30 `
  --imgsz 320 `
  --batch 4 `
  --device cpu `
  --name cyclist-pose-yolo11n-cpu
```

Output:

```text
E:\machinelearnhomework\models\runs\cyclist-pose-yolo11n-cpu\weights\best.pt
E:\machinelearnhomework\models\runs\cyclist-pose-yolo11n-cpu\weights\last.pt
```

## Results

Validation split, 45 images:

```text
box mAP50      = 0.995
box mAP50-95   = 0.835
pose mAP50     = 0.995
pose mAP50-95  = 0.959
```

Test split, 130 images:

```text
box mAP50      = 0.995
box mAP50-95   = 0.800
pose mAP50     = 0.995
pose mAP50-95  = 0.957
```

Test command:

```powershell
cd E:\machinelearnhomework
.\.train-venv\Scripts\yolo.exe pose val `
  model=models\runs\cyclist-pose-yolo11n-cpu\weights\best.pt `
  data=datasets\indoor-trainer-keypoints-v1\data.local.yaml `
  split=test `
  imgsz=320 `
  device=cpu `
  workers=0 `
  project=models\runs `
  name=cyclist-pose-yolo11n-cpu-test
```

`workers=0` avoids a Windows multiprocessing permission error when Ultralytics creates the test label cache.

## Inference Command

```powershell
cd E:\machinelearnhomework
.\.train-venv\Scripts\python.exe backend\scripts\predict_bike_keypoints.py `
  --model models\runs\cyclist-pose-yolo11n-cpu\weights\best.pt `
  --source datasets\indoor-trainer-keypoints-v1\test\images `
  --imgsz 320
```

Prediction images are saved under:

```text
E:\machinelearnhomework\models\predictions
```

## How To Use In The Coursework

Recommended wording:

```text
The project uses MediaPipe as the main production posture-estimation pipeline. In addition, a YOLO11n-pose model was fine-tuned on a cycling-specific 7-keypoint dataset. This demonstrates the machine-learning training component and provides a future replacement or supplement for MediaPipe in side-view cycling scenes.
```

Do not claim this model detects bicycle geometry landmarks such as bottom bracket, wheel axles, or head tube. Those require a separate bicycle-structure keypoint dataset.

## MediaPipe vs YOLO Smoke Comparison

The trained YOLO model was also tested on the same sampled frames used by MediaPipe from project sample videos. This is a practical generalization check beyond the Roboflow train/valid/test split.

Scripts:

```text
backend\scripts\compare_pose_models_mediapipe.py
backend\scripts\compare_pose_models_yolo.py
```

Output root:

```text
E:\machinelearnhomework\models\comparisons
```

Results with 90 sampled frames per video:

| Sample video | MediaPipe usable angle frames | YOLO detections at conf=0.25 |
| --- | ---: | ---: |
| pexels-man-road-side-4957761.mp4 | 87 / 90 = 96.7% | 43 / 90 = 47.8% |
| pexels-stationary-bike-7689605.mp4 | 31 / 90 = 34.4% | 13 / 90 = 14.4% |
| pexels-cycling-bicycle-20707898.mp4 | 79 / 90 = 87.8% | 0 / 90 = 0.0% |

Lowering YOLO confidence to `0.05` on `pexels-man-road-side-4957761.mp4` improved detection rate to `68 / 90 = 75.6%`, but this is still below MediaPipe and increases false-positive risk.

Conclusion:

```text
MediaPipe remains the production posture model for the current app. The trained YOLO model is valuable as the coursework's custom ML training component, but it generalizes weakly to the current Pexels samples. It should be presented as a cycling-specific pose model prototype and future MediaPipe supplement, not as the main analysis model yet.
```
