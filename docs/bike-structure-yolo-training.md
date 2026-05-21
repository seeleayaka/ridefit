# RideFit Bike Structure YOLO Pose Training

This document records the local CPU training run for the 6-keypoint bicycle-structure model.

## Dataset

Source dataset:

```text
E:\machinelearnhomework\datasets\ridefit-bike-structure-v1
```

The source dataset is a reviewed flat YOLO pose dataset:

```text
images=160
labels=160
keypoints=6
label fields=23
```

Keypoint schema:

```text
0 bottom_bracket
1 rear_axle
2 front_axle
3 saddle_top
4 saddle_nose
5 handlebar_contact
```

The flat source dataset has `train`, `val`, and `test` pointing at the same `images` folder, so it should not be used directly for meaningful validation metrics.

## Split Dataset

Prepared with:

```powershell
cd E:\machinelearnhomework
.\.train-venv\Scripts\python.exe backend\scripts\prepare_ridefit_bike_structure_split.py
```

Output:

```text
E:\machinelearnhomework\datasets\ridefit-bike-structure-v1-split
```

Split:

```text
train images=128
valid images=16
test images=16
```

The split script keeps same-video frame groups together where detectable, so near-duplicate Pexels frames do not leak across train/valid/test.

## Environment

Training dependencies are isolated from the FastAPI/MediaPipe backend:

```text
E:\machinelearnhomework\.train-venv
```

Current stack:

```text
torch 2.11.0+cpu
ultralytics 8.4.47
CUDA available: false
```

Do not install `ultralytics` into the main backend environment unless the MediaPipe/NumPy compatibility risk is handled.

## Training Command

CPU training run:

```powershell
cd E:\machinelearnhomework
.\.train-venv\Scripts\yolo.exe pose train `
  model=yolo11n-pose.pt `
  data=E:\machinelearnhomework\datasets\ridefit-bike-structure-v1-split\data.yaml `
  epochs=20 `
  imgsz=512 `
  batch=4 `
  device=cpu `
  workers=0 `
  project=E:\machinelearnhomework\models\runs `
  name=ridefit-bike-structure-cpu-split20 `
  exist_ok=true
```

Output:

```text
E:\machinelearnhomework\models\runs\ridefit-bike-structure-cpu-split20\weights\best.pt
E:\machinelearnhomework\models\runs\ridefit-bike-structure-cpu-split20\weights\last.pt
```

## Results

Validation split, 16 images:

```text
box mAP50      = 0.944
box mAP50-95   = 0.662
pose mAP50     = 0.852
pose mAP50-95  = 0.403
```

Test split, 16 images:

```text
box mAP50      = 0.986
box mAP50-95   = 0.626
pose mAP50     = 0.883
pose mAP50-95  = 0.445
```

Test command:

```powershell
cd E:\machinelearnhomework
.\.train-venv\Scripts\yolo.exe pose val `
  model=E:\machinelearnhomework\models\runs\ridefit-bike-structure-cpu-split20\weights\best.pt `
  data=E:\machinelearnhomework\datasets\ridefit-bike-structure-v1-split\data.yaml `
  split=test `
  imgsz=512 `
  device=cpu `
  workers=0 `
  project=E:\machinelearnhomework\models\runs `
  name=ridefit-bike-structure-cpu-split20-test `
  exist_ok=true
```

## Prediction Review

Prediction images:

```text
E:\machinelearnhomework\models\predictions\bike-keypoints-2
```

Prediction overview:

```text
E:\machinelearnhomework\models\predictions\ridefit-bike-structure-cpu-split20-test-grid.jpg
```

Visual review notes:

- The model detects most side-view bicycles and places the core frame landmarks reasonably.
- It can produce duplicate detections on rider-obscured video frames.
- Small/far bikes have lower confidence, especially on saddle nose and handlebar contact.
- This is suitable as an automatic pre-label prototype, not as a final geometry estimator without manual correction.

## Next Integration Step

Keep the production FastAPI/MediaPipe environment clean. For app integration, prefer one of these paths:

1. Run the YOLO structure model through a separate inference helper process or service using `.train-venv`.
2. Export the model to ONNX and run it with an inference runtime that does not break the main backend dependencies.

The UI should treat predictions as prefilled editable landmarks. Users must still review and correct the six points before generating geometry-based fitting advice.


## Clean296 Family-Aware Training - 2026-05-20

After the 340-image quality audit, the flat source dataset was cleaned to 296 labeled samples. Before retraining, the split script was fixed to keep augmentation families together:

```text
aug_photo_*   -> original source image family
aug_flip_*    -> original source image family
aug_affine_*  -> original source image family
frame_*       -> grouped frame family
```

This matters because the first clean296 training attempt used the older split rule and leaked 35 augmented source families across train/valid/test, affecting 124 images. Those metrics were discarded as optimistic.

Family-aware split:

```text
train images=237, units=99
valid images=30, units=20
test images=29, units=8
leaky_units=0
```

Training command:

```powershell
cd E:\machinelearnhomework
.\.train-venv\Scripts\yolo.exe pose train `
  model=E:\machinelearnhomework\yolo11n-pose.pt `
  data=E:\machinelearnhomework\datasets\ridefit-bike-structure-v1-split\data.yaml `
  epochs=40 `
  imgsz=512 `
  batch=4 `
  device=cpu `
  workers=0 `
  project=E:\machinelearnhomework\models\runs `
  name=ridefit-bike-structure-clean296-familyaware-cpu `
  exist_ok=true
```

Output weights:

```text
E:\machinelearnhomework\models\runs\ridefit-bike-structure-clean296-familyaware-cpu\weights\best.pt
E:\machinelearnhomework\models\runs\ridefit-bike-structure-clean296-familyaware-cpu\weights\last.pt
```

Validation split, 30 images:

```text
box mAP50      = 0.995
box mAP50-95   = 0.461
pose mAP50     = 0.931
pose mAP50-95  = 0.276
```

Test split, 29 images:

```text
box mAP50      = 0.987
box mAP50-95   = 0.631
pose mAP50     = 0.927
pose mAP50-95  = 0.563
```

Test command:

```powershell
cd E:\machinelearnhomework
.\.train-venv\Scripts\yolo.exe pose val `
  model=E:\machinelearnhomework\models\runs\ridefit-bike-structure-clean296-familyaware-cpu\weights\best.pt `
  data=E:\machinelearnhomework\datasets\ridefit-bike-structure-v1-split\data.yaml `
  split=test `
  imgsz=512 `
  device=cpu `
  workers=0 `
  project=E:\machinelearnhomework\models\runs `
  name=ridefit-bike-structure-clean296-familyaware-cpu-test `
  exist_ok=true
```

Visual review:

```text
E:\machinelearnhomework\models\runs\ridefit-bike-structure-clean296-familyaware-cpu-test\val_batch0_pred.jpg
E:\machinelearnhomework\models\runs\ridefit-bike-structure-clean296-familyaware-cpu-test\val_batch1_pred.jpg
```

The model is usable as a pre-label helper for ordinary bicycle structure landmarks. The stricter validation result shows that more clean real side-view ordinary bicycle images are still more valuable than adding more augmentation. Distant bikes and rider-occluded bikes remain the weaker cases.
