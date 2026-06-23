# MRI PV-* 平台验证记录

> 版本：2026-06-21  
> 阶段：**PV（平台任务 + Orthanc）**，在 MV（本地 NIfTI）之后。

---

## 1. 数据源选择

| 项 | 决策 |
|----|------|
| **路线** | **B：公开 NIfTI → 合成 MR DICOM**（过渡 PV，非院内采集标准） |
| **来源** | `inference-service/testdata/brats_mv_sample/BraTS-MV-SAMPLE-flair.nii.gz`（BraTS 形态样本；可换官方 BraTS FLAIR） |
| **格式** | NIfTI → 64 张 MR Image Storage DICOM → Orthanc |
| **为何未先选 TCIA DICOM** | 无账号/体积时 **B 最快打通 Orthanc + 平台**；后续可换 TCIA 走路线 A |
| **适合 Orthanc** | ✅ `pv_synthetic_dicom: true` 元数据标记 |

**示例 Study（2026-06-21 上传）**

- `study_instance_uid`: `1.2.826.0.1.3680043.8.498.44203053271531807564398854461861019081`
- `series_instance_uid`: `1.2.826.0.1.3680043.8.498.12145285431841230895080475872412871765`
- `SeriesDescription`: `FLAIR 3D PV BraTS Sample`
- `instance_count`: 64

上传命令：

```bash
cd inference-service
python3 scripts/pv_upload_brats_to_orthanc.py --out-json /tmp/mri_pv_study.json
```

---

## 2. MRI PV 数据路径

```
BraTS-sample NIfTI
  → nifti_to_mr_dicom.py（合成 MR 切片）
  → Orthanc POST /instances
  → OHIF 可打开该 Study（Modality=MR）
  → 平台 sync/列表需含该 studyUID（若 DB 无记录，仍可用 studyUID 直连 workbench URL）
```

**局限（合成 DICOM）**：IPP/方向简化、非真实扫描参数；仅用于 **链路验证**。

---

## 3. MRI 平台任务路径

与 CT **共用**：

```
POST /api/clinical/segmentation/jobs
  model_type: mri_brain_flair_3d
  → segmentation_service._run_job
  → inference_adapter → POST /v1/segment
  → dispatch_by_model_type → MriAdapter.run
```

**MRI 专用实现（不改 CT）**

| 模块 | 作用 |
|------|------|
| `orthanc_client.download_series_dicom_by_orthanc_id` | 按 MR 系列下载 |
| `dicom_stack_to_nifti.py` | DICOM → 单卷 NIfTI |
| `mri_runner.py` | 预处理 + mask（Otsu 或 label 参考） |
| `mri_result_builder.py` | `validation_phase=pv_platform` |
| `dicom_seg_export` | 可选 SEG 回 Orthanc |
| `adapters/__init__.py` | `mri_*` 未注册时 **禁止** 误走 CT |

**依赖**：WSL inference venv 需 `pip install PyYAML`；`INFERENCE_MODE=real`。

---

## 4. 本轮真实验证结果

### 4.1 已通过（平台级逻辑）

| 验收项 | 结果 |
|--------|------|
| Orthanc 有 MR Study | ✅ 64 instances |
| `MriAdapter.run`（直连） | ✅ `modality=MR`, `source=mri_pv_otsu_processing`, `validation_phase=pv_platform`, **`dicom_seg_uploaded=true`** |
| 创建平台 MRI job | ✅ task **#26 / #27**，`model_type=mri_brain_flair_3d` |
| 误路由 CT（未装 PyYAML 时） | 已修复：需 registry + 禁止 `mri_*` fallback CT |

直连复现：

```bash
python3 scripts/pv_test_mri_adapter_direct.py <studyUID> <seriesUID>
```

### 4.2 平台 job completed + 写回（**task #28，2026-06-21**）

| 验收项 | 结果 |
|--------|------|
| `GET http://127.0.0.1:8002/health` | ✅ |
| `GET http://127.0.0.1:8005/health` | ✅ `mode=real`, `allow_fallback_to_mock=false` |
| `GET /v1/algorithms` | ✅ 含 `mri_brain_flair_3d` |
| 平台 job | ✅ **#28** `status=completed`, `progress=100` |
| `annotation_set_id` / `annotation_version_id` | ✅ **5** / **25** |
| `mask_storage_uri` | ✅ `.../artifacts/masks/28.json`（磁盘：`storage/masks/28.json`） |
| `metrics` | `source=mri_pv_otsu_processing`, `modality=MR`, `validation_phase=pv_platform`, `dicom_seg_uploaded=true` |
| `AiSegmentationResult` | ✅ 随 job 写入（`overlay_json` / `metrics_json` / `annotation_version_id=25`） |
| SEG Orthanc | ✅ `series_instance_uid` `1.2.826.0.1.3680043.8.498.85727786432429386839571392762561572555` |

**阻塞复盘（#26/#27）**：inference **8005 未监听** → job 卡在 `running@10`。**收口**：WSL 前台/后台启动 `uvicorn ... 8005` 且 Windows `curl 8005/health` 通后再提交 job。

**复现（PowerShell）**：

```powershell
# 先 WSL: INFERENCE_MODE=real uvicorn main:app --host 0.0.0.0 --port 8005
curl.exe http://127.0.0.1:8005/health
$body = '{"study_instance_uid":"1.2.826.0.1.3680043.8.498.44203053271531807564398854461861019081","series_instance_uid":"1.2.826.0.1.3680043.8.498.12145285431841230895080475872412871765","model_type":"mri_brain_flair_3d","options":{"min_slices":3}}'
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8002/api/clinical/segmentation/jobs -Headers @{'X-Clinical-User'='demo';'X-Clinical-Role'='radiologist'} -ContentType application/json -Body $body
```

**结论**：MRI **第二条样板已达到「平台可交付」级**（job completed + DB 写回 + SEG）；推理仍为 **Otsu 过渡**（非 nnU-Net 临床验收）。

---

## 4.3 工作台验证（2026-06-21）

- `active-bundle` + `annotation-sets` API：**通过**（set 5 / v25，`modality=MR`）
- 前端：`ClinicalWorkbench.vue` + `viewerOverlay` 与 CT 同路径
- 打开 study 后选择 **FLAIR** `seriesUID`（见 §1 示例）
- Orthanc：study 下 3 series（MR + SEG 等）

## 5. MRI 显示

| 层级 | 状态 |
|------|------|
| **DICOM SEG** | 直连 adapter 测试已成功上传 SEG 系列 |
| **OHIF** | 打开 PV studyUID → 选 MR 源序列 + **SEG** 系列（手动切换） |
| **HUD** | `display_hints.hud_recommended=true`；平台 completed 后 `viewerOverlay` 同 CT |
| **颜色/自动挂 SEG** | 仍为显示层 P1 优化项 |

---

## 6. 与 MV 的差异

| | MV | PV |
|---|-----|-----|
| 输入 | 本地 NIfTI 路径 | Orthanc MR DICOM |
| 入口 | `/v1/mv/mri-segment` | `/v1/segment` + clinical job |
| `validation_phase` | `mv_nifti` | `pv_platform` |
| annotation 写回 | 无 | 有（job completed 后） |

---

## 7. 下一步

1. **运维**：稳定 Windows→WSL `8005`，重试 MRI job 至 **completed**，核对 `metrics.modality=MR`、`result.display_hints`。  
2. **路线 A**：导入 TCIA 真实 MR DICOM，去掉 `pv_synthetic_dicom`。  
3. **模型**：nnU-Net 权重替换 Otsu（`metrics.source` 改为 `nnunet_mri_brain`）。  
4. **前端**：workbench 对 PV study 展示 MRI 模型与 SEG 提示。

---

## 8. 相关脚本

| 脚本 | 用途 |
|------|------|
| `pv_upload_brats_to_orthanc.py` | NIfTI → Orthanc |
| `pv_test_mri_adapter_direct.py` | 绕过平台测 adapter |
| `pv_platform_mri_job.py` | 创建并轮询 clinical job（需 backend 8002） |