# US TN3K 样板 — 交付验收材料（原生 2D workflow）

> **范围**：仅使用平台本地 **5~6 张** JPG/PNG（`data/us-native-samples/`），**不导入 Orthanc**，不做全量 TN3K 转换。  
> **主模型**：`us_thyroid_tn3k_nnunet`（真实权重下验证）。  
> **重要**：US 走 **平台原生 2D image workflow**，**不是** OHIF DICOM workflow。CT/MR 仍走 DICOM + OHIF。

---

## 1. 原生 US 样本清单

| 项 | 值 |
|----|-----|
| 数据源 | `source_type=us_native_image` |
| 患者（虚构） | `US Demo 001` … `US Demo 006` |
| StudyDescription | Thyroid Ultrasound Demo (Native 2D #n) |
| Modality | US |
| 准备脚本 | `python scripts/setup-us-native-samples.py` |
| 清单 | `data/us-native-samples/manifest.json` |
| 图像目录 | `data/us-native-samples/images/*.jpg` |

可选：设置 `US_TN3K_ROOT_DIR` 后运行 setup 脚本，从 TN3K 项目复制真实 JPG/PNG；否则生成演示用合成帧。

**无需** `convert-us-images-to-dicom.py` 或 Orthanc 上传。

---

## 2. 工作列表

启动 backend 后自动 `ensure_samples_registered`；或访问 `GET /api/studies` 触发注册。

- 工作列表应出现 **Modality=US** 检查（可筛「US」Tab）
- 标签 **US原生2D**
- **不需要**「同步 Orthanc」即可看到 US 记录

- [ ] worklist 中出现 US 检查行

---

## 3. 临床工作台 — US 原生 viewer

选择 US study → 右侧加载 **Us2dNativeViewer**（非 OHIF）：

- 显示原始 JPG/PNG
- 缩放 / 平移 / fit-to-screen
- AI 完成后叠加 `regions[]` 与面积、最大径、圆度等指标

- [ ] 点开后右侧显示原始 JPG/PNG
- [ ] 能运行 `us_thyroid_tn3k_nnunet`
- [ ] 能看到 2D overlay

API：

- `GET /api/clinical/us-studies` — 注册表
- `GET /api/clinical/us-studies/{study_uid}/{series_uid}` — 元数据 + `image_url`
- `GET /api/clinical/us-images/{study_uid}/{series_uid}` — 图像字节

---

## 4. AI 分割

1. 专科模块：**甲状腺超声**
2. 算法：**us_thyroid_tn3k_nnunet**（或 `us_thyroid_tn3k_mkunet`）
3. inference 从 **native_image_url** 拉取 JPG/PNG（非 Orthanc DICOM）
4. 输出：`medimg.annotation.v2.us2d` + `metrics.report_summary`（**非 DICOM SEG**）

---

## 5. 报告草稿

报告 Tab → 生成 → `us_thyroid_v1`，读取 `metrics.report_summary`。

- [ ] 能生成超声草稿报告

---

## 6. 自动化回归

```bash
python scripts/setup-us-native-samples.py --count 6

# inference 权重（可选真实分割）
set US_TN3K_ROOT_DIR=D:\X\tn3k - 部署 - 副本
python scripts/verify-us-tn3k-model.py

# 平台 roundtrip（原生 study UID）
python scripts/verify-us-platform-roundtrip.py ^
  --studyUID 1.2.826.0.1.3680043.8.US.NATIVE.20260406100001 --segment --report
```

---

## 7. 与 CT/MR 的分工

| 模态 | 数据源 | 右侧阅片 | AI 叠加 |
|------|--------|----------|---------|
| CT/MR | Orthanc DICOM | OHIF | DICOM SEG + HUD |
| US | 平台 JPG/PNG | Us2dNativeViewer | workbench 2D + `medimg.annotation.v2.us2d` |

---

## 8. 约束确认

- [x] 未要求 TN3K 样本导入 Orthanc  
- [x] 仅 5~6 张样板  
- [x] CT/MR DICOM + OHIF 主链路不变  
- [x] annotation 仍为 `medimg.annotation.v2.us2d`  
- [x] 报告仍读 `metrics.report_summary`
