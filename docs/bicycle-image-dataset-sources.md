# Bicycle-only Image Sources

目标：给 RideFit 六点自行车结构关键点模型找“清晰自行车图片”，避免把摩托车或同视频近重复帧混进正式训练候选集。

## 当前本地可用

### 保守干净目录

```text
E:\machinelearnhomework\samples\bike_structure_bicycle_only
```

说明：

- 只包含已筛过的自行车候选和少量手动选择的 Pexels / Unsplash 静态图。
- 数量少，但比混杂大池可靠。

### 大型未筛选原料池

```text
E:\machinelearnhomework\samples\bike_structure_training_candidates_large
```

说明：

- 556 张去重候选。
- 其中 `bike_poe_keypoints` 来源混有摩托车，不建议直接作为 bicycle-only 训练集。
- 已添加 `UNFILTERED_MIXED_POOL.md`。

## 可下载的大型 bicycle-only 数据源

这些来源比百度图片更适合课程项目，因为有数据集页面、许可和下载记录。

### Kaggle: Bicycle

- URL: https://www.kaggle.com/datasets/samuelayman/bicycle
- 内容：971 张 JPEG bicycle 图片，带 YOLO 检测框标签。
- License: Apache 2.0.
- 适合：下载后只取 images，人工重标 RideFit 六点。
- 当前状态：本机没有 Kaggle CLI / `C:\Users\HUAWEI\.kaggle\kaggle.json`，暂未下载。

下载命令：

```powershell
cd E:\machinelearnhomework
python -m pip install kaggle
kaggle datasets download -d samuelayman/bicycle -p datasets\downloads --unzip
```

### Kaggle: Bicycle Image Dataset | Vehicle Dataset

- URL: https://www.kaggle.com/datasets/dataclusterlabs/bicycle-image-dataset-vehicle-dataset
- 内容：bicycle images in the wild，Kaggle 页面标注 1000+ images。
- License: CC0 Public Domain.
- 适合：人工重标 RideFit 六点。

### Kaggle: Multi-class Transportation Dataset

- URL: https://www.kaggle.com/datasets/yst990102/multi-class-transportation-dataset
- 内容：含 bicycle 类，训练 1000 张、测试 200 张。
- License: MIT.
- 注意：分类数据集，需只提取 bicycle 文件夹。

### images.cv: Bicycle Image Classification Dataset

- URL: https://images.cv/dataset/bicycle-image-classification-dataset
- 内容：705 张 bicycle 图片。
- Data sources: DomainNet.
- 注意：需要确认下载方式和使用条款后再纳入。

## 不建议的来源

### 百度图片 / 通用图片搜索

不建议直接批量下载作为训练集：

- 版权不可控。
- 重复图很多。
- 反盗链和水印问题多。
- 答辩时难以解释数据来源。

如果只是临时看图参考可以浏览，但正式训练候选集应优先使用 Kaggle、Roboflow、COCO、Open Images、images.cv 等可追溯来源。
