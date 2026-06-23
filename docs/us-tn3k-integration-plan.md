# TN3K 甲状腺超声平台接入

## 来源

- 外部项目：`D:\X\tn3k - 部署 - 副本`（仅作**模型与推理资产**来源）
- 数据集：TN3K（甲状腺结节超声图像）
- 任务：YOLOv11 结节检测（可选）+ nnUNet / MKUNet 分割

## 平台接入方式

| 集成 | 不集成 |
|------|--------|
| `PlainUNet` / `MKUNet` 结构（`inference-service/us_tn3k/models/`） | Streamlit `app.py` / `appaa.py` |
| 预处理 / 分割 / 后处理 / 量化（`us_tn3k_pipeline.py`） | 原项目页面、上传按钮、独立报告页 |
| 权重路径通过 **环境变量** | 硬编码 `D:\...`、随机初始化权重 |
| 报告走平台 `report_service` + `us_thyroid_v1` | 原项目 SiliconFlow API Key |

## US 原生 2D workflow（当前主路径）

**US 是平台原生 2D image workflow，不是 OHIF DICOM workflow。**

| 步骤 | 说明 |
|------|------|
| 样本 | `data/us-native-samples/manifest.json` + JPG/PNG（`scripts/setup-us-native-samples.py`） |
| 注册 | backend `us_native_registry` → PostgreSQL study/series，`source_type=us_native_image` |
| 阅片 | clinical workbench 右侧 **Us2dNativeViewer**（缩放/平移/fit + overlay） |
| AI 输入 | inference 经 `native_image_url` 拉取原始图（**不要求 Orthanc**） |
| 标注 | `medimg.annotation.v2.us2d`（**非 DICOM SEG**） |
| 报告 | `metrics.report_summary` → `us_thyroid_v1` |

CT/MR 仍为 Orthanc DICOM + OHIF +（可选）DICOM SEG，路由逻辑不变。

### 已弃用（仅遗留参考）

`scripts/convert-us-images-to-dicom.py`（PNG/JPG → 合成 DICOM → Orthanc → OHIF）**不再作为 US 主链路**；新样板无需导入 Orthanc。

## 算法注册

- `us_thyroid_tn3k_nnunet`（主链路推荐）
- `us_thyroid_tn3k_mkunet`
- `engine: us_tn3k`，`adapter: us`，`input_mode: us_native_image`，`supports_dicom_seg: false`

## 为何 US 不走 DICOM SEG / OHIF

- 2D 单帧超声以 **原生 JPG/PNG** 为一级数据源，避免假 DICOM 与 OHIF 适配成本
- AI 结果以 **workbench Us2dNativeViewer + annotation payload（regions）+ metrics + report_summary** 呈现

## 配置

**inference-service `.env`**

```env
US_TN3K_ROOT_DIR=D:\X\tn3k - 部署 - 副本
```

**backend `.env`（可选）**

```env
# US_NATIVE_SAMPLES_DIR=F:\path\to\us-native-samples
```

## 验证

```bash
python scripts/setup-us-native-samples.py --count 6
python scripts/verify-us-tn3k-model.py
python scripts/verify-us-tn3k-inference.py path/to/sample.jpg
python scripts/verify-us-platform-roundtrip.py --studyUID 1.2.826.0.1.3680043.8.US.NATIVE.20260406100001 --segment --report
```

验收清单见 `docs/us-tn3k-acceptance-pack.md`。
