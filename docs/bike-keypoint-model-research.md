# Bicycle Keypoint Model Research

## Goal

RideFit AI currently estimates human posture with MediaPipe Pose. To estimate bike geometry directly from images/video, the app also needs bicycle landmarks such as:

- Bottom bracket.
- Saddle top / saddle nose.
- Handlebar or hood contact point.
- Front and rear wheel axles.
- Pedal spindle / crank end.

普通 2D 视频不能直接精确算坐垫高度、坐垫后移、把高和把立长度。可靠方案需要：

- 侧面固定机位。
- 比例尺，例如已知轮径或标定尺。
- 自行车关键点检测。
- 透视误差控制。

## Existing Resources

### 1. Roboflow: Indoor Trainer Keypoints

- URL: https://universe.roboflow.com/ineeve/indoor-trainer-keypoints
- Type: Keypoint Detection Model / Dataset
- Images: 421
- License: CC BY 4.0
- Description from page: "Side-camera landmark detection for bike fit purposes"
- Model tag: YOLO pose style model
- Current page status checked on 2026-05-06: updated recently and available as a Universe model/dataset.

Assessment:

Initial page description looked close to bike fitting. After downloading and visually inspecting the dataset locally, this resource should be treated as a cyclist body/contact-point dataset, not a bicycle-structure landmark dataset. The current local YOLO11n-pose model trained from it recognizes rider/contact landmarks and does not detect bottom bracket, wheel axles, head tube, saddle, or handlebar structure points.

It may still be usable as:

- A hosted Roboflow API model, if an API key is available.
- A dataset/checkpoint for transfer learning on cycling-specific human pose.
- A reference for comparing MediaPipe vs cycling-specific YOLO pose.

Risks:

- Requires Roboflow account/API key for hosted inference or download.
- Not usable for direct bicycle geometry measurement.
- Already tested local YOLO generalization is weaker than MediaPipe on current Pexels samples.

### 2. Roboflow: Bike Keypoints

- URL: https://universe.roboflow.com/ed-wizeman-s-workspace/bike-keypoints
- Type: Keypoint Detection Model / Dataset
- Images: 68
- License: CC BY 4.0
- Model tag: YOLO pose style model
- Current page status checked on 2026-05-06: small generic keypoint project with hosted workflow code example.

Assessment:

This is a smaller generic bicycle keypoint dataset/model. It may help detect bike landmarks, but it is not specifically described as bike fitting oriented.

Risks:

- Only 68 images.
- Need to inspect labels and test predictions.
- May not include all fitting landmarks such as bottom bracket and saddle reference point.

### 3. Roboflow Universe Search

- Roboflow Universe contains many keypoint detection datasets/models, and the docs state that Universe can be used to find pre-trained models for Workflows.
- Roboflow provides hosted and local inference paths for keypoint detection.

Useful docs:

- Keypoint detection inference docs: https://docs.roboflow.com/deploy/serverless/keypoint-detection
- Roboflow Inference keypoint quickstart: https://inference.roboflow.com/quickstart/run_keypoint_detection/
- Find a Universe model: https://docs.roboflow.com/universe/find-a-model-on-universe

Important integration detail:

- Roboflow hosted or local inference requires a Roboflow API key for Universe/private model access.
- The API response includes keypoints with `x`, `y`, `class_name`, `class_id`, and `confidence`, which can be mapped to bike geometry landmarks if the dataset labels match our needs.
- Roboflow Inference can run locally or through hosted servers, but model weights still need to be fetched from Roboflow at least once.

## 2026-05-07 Follow-Up: Bicycle Structure Keypoints

Target structure landmarks for RideFit AI:

- Bottom bracket / crank axle.
- Front wheel axle and rear wheel axle.
- Head tube top/bottom or steering axis points.
- Saddle top / saddle nose / saddle center.
- Handlebar center, hood/contact point, or left/right handle points.
- Optional: pedal spindle, wheel outer circle reference points.

### Main Finding

I did not find a ready-to-use public model that reliably claims to detect the full bike-fit structure set above. The closest public resources split into four categories:

1. Small Roboflow keypoint projects that need manual label inspection.
2. Research papers that define bicycle structure keypoints but do not provide an immediately usable production model.
3. Part segmentation datasets that can locate wheels, saddle, handlebar, etc., but not exact fitting landmarks like bottom bracket or wheel axle.
4. CAD/synthetic bicycle datasets that can help generate training labels, but are not direct real-video bike-fit detectors.

### Candidate Resources

| Resource | Type | Useful for RideFit | Limits / action |
| --- | --- | --- | --- |
| Roboflow Bike Keypoints | Keypoint dataset/model, 68 images, class `keypoints`, CC BY 4.0 | Downloaded v3 and confirmed it is YOLO pose format with `kpt_shape: [8, 3]`. Useful as a small keypoint-format reference. | Visual inspection shows MTB rider/bike mixed points, with no semantic keypoint names and no stable full mapping to bottom bracket, axles, saddle, handlebar, or head tube. Not recommended as RideFit geometry main dataset. |
| Roboflow bike-poe-keypoints | Exported ZIP inspected locally. Despite Universe search suggesting keypoint detection, the downloaded dataset is plain YOLO detection with `names: ['bike']` and no `kpt_shape`. | Not useful for RideFit structure keypoint training. | Most images are motorcycles/scooters; labels are only bounding boxes. Could only be used for generic bike/motorbike detection or a small relabel image source. |
| Roboflow Bike Frame by MTBTest | Exported ZIP inspected locally. The downloaded ZIP is plain YOLO detection with `names: ['BikeFrame']` and no `kpt_shape`. | Images are closer to bicycle/MTB scenes than bike-poe-keypoints, so they could be manually re-labeled if needed. | Current export cannot train keypoints. Need a true YOLOv8 Keypoint/Pose export if available; otherwise treat as image-only relabel material. |
| Roboflow Bikefit / Bikefit 2 / bike_3 | Cyclist keypoint datasets, 98-267 images, class `cyclist` | May supplement cycling body/contact pose. | Likely same category as current Indoor Trainer dataset; not enough evidence that they mark frame geometry. |
| Bicycle Rider Model, Shiromo & Kameda 2025 | Paper/OpenPose-style skeleton extension | Directly relevant idea: adds bicycle part keypoints to rider skeleton. | Paper mentions handlebar center, crankshaft, and front wheel front-end only; no public ready dataset/model found. |
| Monocular Visual 8D Pose Estimation for Articulated Bicycles and Cyclists, arXiv 2510.20158 | Research model with 11 bicycle 3D keypoints | Very relevant keypoint schema: handles, front/rear wheel center, steering axis points, pedal points, pedal axle, saddle, ground/root. | Not a plug-in YOLO model; designed for 3D/8D pose, uses synthetic + small hand-labeled real data. Could inspire our label schema. |
| 3DArticCyclists / 3DArticBikes, arXiv 2410.10782 | Synthetic articulated bicycle/cyclist generation | Useful if we later want synthetic pretraining or data augmentation. | Too heavy for coursework MVP; no simple pretrained keypoint detector found. |
| PASCAL-Part | Part segmentation annotations | Has bicycle parts: back wheel, chain wheel, front wheel, handlebar, saddle. Could derive wheel centers from masks. | Segmentation parts are coarse; no bottom bracket/head tube; real images vary and may not be side-view fitting videos. |
| PartImageNet | Part segmentation dataset | Bicycle parts include body, seat, tire, head. Good for generic part segmentation ideas. | Too coarse for bike fitting; no exact axles/bottom bracket. |
| BIKED | CAD/design dataset with images and segmented component masks | Useful for synthetic clean side-view bicycles and component masks. | CAD images without riders; domain gap to real video; need generate landmarks from CAD/geometry or manually map. |
| Objectron bike | 3D object-centric videos with 3D bounding boxes for bikes | Useful for generic bike 3D pose/box context. | It annotates 3D boxes, not bottom bracket/saddle/handlebar/axle landmarks. Large dataset and not fitting-specific. |

### Recommended Structure Keypoint Schema

For a RideFit-specific YOLO pose dataset, keep the first version small and directly tied to the current semi-automatic UI:

```text
0 bottom_bracket
1 rear_axle
2 front_axle
3 saddle_top
4 saddle_nose
5 handlebar_contact
6 head_tube_top
7 head_tube_bottom
8 pedal_spindle_visible
9 wheel_outer_reference_visible
```

Notes:

- If a point is hidden by the rider or crank, mark it invisible instead of guessing.
- For drop-bar road bikes, `handlebar_contact` should mean the visible hood/grip point closest to the rider hand, because that is what affects reach/drop in the UI.
- `head_tube_top` and `head_tube_bottom` can be optional in v1 if annotation time is limited; bottom bracket, axles, saddle, and handlebar are more important for the current parameter estimates.

### Practical Implementation Path

Recommended path for this coursework:

1. Keep production posture analysis on MediaPipe.
2. Keep the existing semi-automatic landmark UI as the reliable main bike-geometry path.
3. Build a small local bicycle-structure keypoint dataset from current sample videos and/or self-recorded side-view videos:
   - Extract 100-200 clear side-view frames.
   - Label 6 required points first: bottom bracket, rear axle, front axle, saddle top, saddle nose, handlebar contact.
   - Add optional head tube and pedal points only after the required set is stable.
4. Train `yolo11n-pose.pt` in the existing `.train-venv`, but store output separately, e.g. `models/runs/bike-structure-yolo11n-cpu`.
5. Integrate the model only as auto-prefill for the manual marking UI:
   - Run on the key frame.
   - Fill detected points with confidence.
   - Let the user drag/correct points before calculating geometry.
6. Report model performance with practical metrics:
   - point detection rate per landmark,
   - pixel error after manual comparison on held-out frames,
   - number of manual corrections needed,
   - geometry difference in cm after scale calibration.

### Why Not Use Segmentation First

Part segmentation can help locate wheels/saddle/handlebar, but converting masks to exact bike-fit points is fragile:

- Wheel masks can give approximate wheel centers, but axles may be hidden or offset by perspective.
- Chain wheel masks approximate the crank area, but bottom bracket center is not always the chain wheel center in images.
- Saddle masks can estimate saddle top/nose only with extra geometry heuristics.
- Head tube is usually not separated in common part datasets.

Therefore segmentation is useful as auxiliary pre-labeling, not as the primary geometry estimator.

### Updated Conclusion

The best near-term path is not to depend on a public bicycle-structure detector. Public resources are useful as references, but the reliable RideFit implementation should be:

- MediaPipe for human posture.
- Manual/semi-automatic bike structure marking for geometry.
- A small custom YOLO pose model for bicycle structure points as a future auto-prefill extension.
- Roboflow/BIKED/PASCAL-Part/PartImageNet/Objectron as supporting research, not direct production dependencies.

Useful source links checked on 2026-05-07:

- Roboflow Bike Keypoints: https://universe.roboflow.com/ed-wizeman-s-workspace/bike-keypoints
- Roboflow Bikefit: https://universe.roboflow.com/lcbarboza/bikefit-aodrs
- Roboflow Bikefit 2: https://universe.roboflow.com/bikefitting/bikefit-2
- Roboflow Universe model search docs: https://docs.roboflow.com/universe/find-a-model-on-universe
- Roboflow keypoint inference docs: https://docs.roboflow.com/deploy/serverless/keypoint-detection
- Bicycle Rider Model paper record: https://tsukuba.repo.nii.ac.jp/records/2014840
- Monocular Visual 8D Pose Estimation: https://arxiv.org/abs/2510.20158
- 3DArticCyclists: https://arxiv.org/abs/2410.10782
- PASCAL-Part: https://cs.stanford.edu/~roozbeh/pascal-parts/pascal-parts.html
- PartImageNet: https://github.com/TACJu/PartImageNet
- BIKED: https://decode.mit.edu/projects/biked/
- Objectron: https://github.com/google-research-datasets/Objectron

### Bike Keypoints v3 Inspection Result

Local ZIP:

```text
E:\edge\Bike Keypoints.v3i.yolov8.zip
```

Extracted dataset:

```text
E:\machinelearnhomework\datasets\bike-keypoints-v3
```

Dataset summary:

```text
images/labels = 68 / 68
train = 48
valid = 14
test = 6
kpt_shape = [8, 3]
nc = 1
names = ['keypoints']
license = CC BY 4.0
```

Inspection images:

```text
E:\machinelearnhomework\datasets\bike-keypoints-v3\_inspect\keypoint_grid_train.jpg
E:\machinelearnhomework\datasets\bike-keypoints-v3\_inspect\keypoint_grid_valid.jpg
E:\machinelearnhomework\datasets\bike-keypoints-v3\_inspect\keypoint_grid_train_large.jpg
```

Assessment:

- The dataset is a valid YOLO pose/keypoint dataset.
- The images are mostly MTB/trail riding scenes, not controlled side-view road bike fitting.
- The 8 keypoints appear to be mixed rider/bike points inside a single target box.
- The exported README/data.yaml does not provide semantic names for keypoints 0-7.
- Visual inspection does not show a stable mapping to the RideFit geometry set: bottom bracket, front/rear axle, saddle top/nose, handlebar contact, head tube.

Decision:

Do not train this as the main RideFit bicycle-structure model. It can be kept as a reference for YOLO pose formatting or as a low-priority smoke-training experiment, but it does not meet the current success standard for bike fitting geometry.

Follow-up manual screening:

- The 68 images were manually reviewed via indexed contact sheets.
- A relabel candidate pool was created at:

```text
E:\machinelearnhomework\datasets\bike-structure-relabel-candidates
```

- Candidate images:

```text
E:\machinelearnhomework\datasets\bike-structure-relabel-candidates\images
```

- Candidate manifest:

```text
E:\machinelearnhomework\datasets\bike-structure-relabel-candidates\candidate_manifest.csv
```

Screening result:

- 33 images were copied into the candidate pool.
- About 9 are grade A: larger side-ish images where the full bike is mostly visible.
- The rest are grade B: usable as supplemental material but often small, oblique, or imprecise for fitting landmarks.

Important:

Do not convert the original 8 Roboflow keypoints into RideFit labels automatically. The original keypoints have no semantic names and do not consistently correspond to fitting landmarks. The candidate images must be re-labeled manually with the RideFit structure schema:

```text
0 bottom_bracket
1 rear_axle
2 front_axle
3 saddle_top
4 saddle_nose
5 handlebar_contact
```

These images are useful as seed material, but they are not enough for a robust model by themselves. Add fixed side-view frames from RideFit sample/self-recorded videos before training.

### bike-poe-keypoints Inspection Result

Local ZIP:

```text
E:\edge\bike-poe-keypoints.yolov8.zip
```

Extracted dataset:

```text
E:\machinelearnhomework\datasets\bike-poe-keypoints
```

Dataset summary:

```text
train images = 443
train labels = 443
nc = 1
names = ['bike']
kpt_shape = missing
```

The label files contain 5 values per row:

```text
class cx cy w h
```

This is YOLO object detection format, not YOLO pose/keypoint format.

Inspection image:

```text
E:\machinelearnhomework\datasets\bike-poe-keypoints\_inspect\detection_grid_train.jpg
```

Assessment:

- The exported ZIP is not a keypoint dataset.
- Most images are motorcycles/scooters, with some regular bicycle images mixed in.
- It cannot be used to train bottom bracket / wheel axle / saddle / handlebar keypoint detection.

Decision:

Do not use `bike-poe-keypoints` for RideFit bicycle-structure keypoint training. At most, a few regular bicycle images could be manually extracted and re-labeled, but the dataset is not a good match for the current road-bike fitting task.

### Bike Frame / MTBTest Inspection Result

Local ZIP:

```text
E:\edge\Bike Frame.yolov8.zip
```

Extracted dataset:

```text
E:\machinelearnhomework\datasets\bike-frame-mtbtest
```

Dataset summary:

```text
train images = 34
train labels = 34
nc = 1
names = ['BikeFrame']
kpt_shape = missing
```

All checked label rows contain 5 values:

```text
class cx cy w h
```

This is YOLO object detection format, not YOLO pose/keypoint format.

Inspection image:

```text
E:\machinelearnhomework\datasets\bike-frame-mtbtest\_inspect\detection_grid_train.jpg
```

Assessment:

- The current ZIP cannot be used for keypoint training.
- The images are MTB/rider scenes and are visually closer to bicycle material than `bike-poe-keypoints`.
- However, without keypoint labels, they are only useful as manual relabel material.
- Even if a keypoint export exists, the dataset has only 34 images, so it would still be too small for a robust RideFit model by itself.

Decision:

Do not train from the current `Bike Frame.yolov8.zip`. If Roboflow offers a true keypoint/pose export, re-download with that format and inspect again. Otherwise, switch to building a custom RideFit 6-point dataset from candidate images plus side-view sample/self-recorded frames.

## Recommended Implementation Path

### Phase 1: Semi-Automatic Landmark Marking

Do this first because it is transparent and reliable enough for coursework:

1. Use the generated preview frame.
2. Let the user click:
   - Bottom bracket.
   - Saddle top or saddle center.
   - Saddle nose.
   - Handlebar/hood contact point.
   - Front/rear wheel axle.
3. Ask for a scale reference:
   - Wheel size, e.g. 700C approximate outside diameter.
   - Or manually input one known distance.
4. Compute approximate:
   - Saddle height.
   - Saddle setback.
   - Handlebar reach.
   - Handlebar drop.

This avoids pretending that the system can accurately infer bike geometry from any video.

### Phase 2: Optional Roboflow Model Prototype

If we get a Roboflow API key:

1. Export a representative key frame from the video.
2. Test small bicycle-structure candidates first, especially `Bike Keypoints`, `bike-poe-keypoints`, or `Bike Frame`, not the already inspected `Indoor Trainer Keypoints` cyclist-pose dataset.
3. Parse returned keypoints and inspect actual point names/order visually.
4. Only map predictions to bike-fit landmarks if the labels clearly correspond to bottom bracket, axles, saddle, handlebar, or head tube.
5. Compare auto-detected geometry with manual clicks.

This can be presented as an "advanced extension" only if the actual labels match bicycle structure points.

### Phase 3: Local Fine-Tuned Model

If time remains:

1. Label a small RideFit-specific bicycle-structure keypoint dataset.
2. Train YOLO pose model for the 6-10 point bike schema.
3. Run local inference on key frames.
4. Use predictions to prefill the manual correction UI.

This is likely the most controllable automatic-structure-point route, but it should stay secondary to semi-automatic marking for the first coursework version.

## Conclusion

There are public resources that can be reused or adapted, but no verified ready-to-use detector for the full bicycle-structure landmark set has been found yet. For the current coursework scope, the best engineering tradeoff is:

- Implement human posture analysis with MediaPipe.
- Add rider questionnaire and agent report.
- Add semi-automatic bike landmark marking.
- Treat automatic bike structure keypoint detection as an optional extension using a verified Roboflow candidate or a future custom fine-tuned YOLO pose model.
