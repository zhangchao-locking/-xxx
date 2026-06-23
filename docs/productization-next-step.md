# 双模态产品化收口（P0）

> 基线：CT 样板 + MRI PV 平台闭环（task #28/#29）已成立。  
> 目标：从「技术可行」到「可演示、可复现、可排障」。

---

## 1. 本轮已落地

| 项 | 说明 |
|----|------|
| **artifacts 直链** | `GET /api/clinical/artifacts/{path}` 使用 `artifact_storage.storage_root()`（仓库根 `medical-imaging-platform/storage/`）。**修改后须重启 backend**；若仍 404，确认 `storage/masks/{task_id}.json` 存在且进程 cwd 无关 |
| **默认 series** | 工作台 `pickBestDefaultSeries`：MR+FLAIR 描述优先 → MR 最大层数 → CT 最大层数 |
| **display_hints 消费** | AI 完成后：`reference_series_uid` 自动选中；横幅 `displayHintsBanner`（SEG/HUD 提示） |
| **SEG 检测** | `dicom_seg.uploaded` 或 `metrics.dicom_seg_uploaded` 触发 `reloadViewer` |
| **启动脚本** | `inference-service/scripts/start_inference_8005.sh` |

---

## 2. 演示复现（导师/验收）

### 2.1 运行态

```powershell
curl.exe http://127.0.0.1:8002/health
curl.exe http://127.0.0.1:8005/health
curl.exe -H "X-Research-User: admin" -H "X-Research-Role: admin" http://127.0.0.1:8002/api/platform/config-snapshot
```

期望：`segmentation_fallback_stub=false`，inference `mode=real`。

### 2.2 CT 演示

- Study：`1.2.840.113619.186.808616724094.20260406135426958.249`
- 工作台：`/clinical/workbench?studyUID=<上列>`
- 回归参考：task **#29**，`totalsegmentator`，88 segments

### 2.3 MRI 演示

- Study：`1.2.826.0.1.3680043.8.498.44203053271531807564398854461861019081`
- 打开后应 **自动选中 FLAIR MR 系列**（若 Orthanc/DB 有描述）
- 参考：task **#28**，`mri_pv_otsu_processing`，HUD + 可选 SEG

### 2.4 artifacts 抽检

```powershell
curl.exe -H "X-Clinical-User: demo" -H "X-Clinical-Role: radiologist" http://127.0.0.1:8002/api/clinical/artifacts/masks/29.json
```

期望：JSON 非 404（**需重启 backend** 以加载路径修复）。

---

## 3. 排障速查

| 现象 | 处理 |
|------|------|
| job `running@10` | `curl 8005/health`；WSL 起 inference |
| `metrics.source=stub` | 停旧 backend；`SEGMENTATION_FALLBACK_STUB=false` |
| MRI 走 CT/TotalSegmentator | WSL `pip install PyYAML`；重启 inference |
| artifacts 404 | 确认文件在 `medical-imaging-platform/storage/masks/`；重启 backend |
| MRI HUD 空 | 确认 series 为 job 对应 FLAIR UID；看 active-bundle |

---

## 4. 仍为体验优化（不阻塞平台闭环）

- OHIF 内 SEG 颜色与器官标签完全一致
- OHIF 自动挂 SEG 到当前视口（非仅提示）
- 工作台 URL 带 `seriesUID` 深链

---

## 5. 验收标准（P0 产品化）

- [x] artifacts 路径与写入一致
- [x] CT/MRI 默认 series 策略
- [x] display_hints 前端消费
- [x] 双模态回归文档（e2e §4）
- [x] MRI nnU-Net 配置验收脚本 `verify_mri_nnunet_config.py`
- [ ] 浏览器实点（部署环境执行一次）
- [x] artifacts HTTP 200（**2026-06-21**：停旧 PID 27468 后重启 backend → `masks/29.json` **200**，`masks/28.json` **200**）

## 6. 导师演示最小清单（5 分钟）

| 步骤 | 动作 |
|------|------|
| 1 | WSL：`INFERENCE_MODE=real uvicorn main:app --port 8005`；Windows：backend 8002 |
| 2 | CT：工作台打开 `studyUID=1.2.840...249` → 默认 CT 序列 → HUD 88 器官 / OHIF SEG |
| 3 | MRI：工作台打开 `studyUID=1.2.826...19081` → 自动 FLAIR → HUD 1 区域 / 提示 SEG |
| 4 | 说明：CT=TotalSegmentator 临床级；MRI=PV 过渡 Otsu，P1 换 nnU-Net |
| 5 | 体验待优化：OHIF 自动挂 SEG、SEG 配色（不否定平台闭环） |

## 7. 工作台验证（2026-06-21）

| 模态 | API 验证 | 前端逻辑 |
|------|----------|----------|
| CT | active-bundle `totalsegmentator` 88 segments | 默认 series=最大层数 CT |
| MRI | active-bundle + seriesUID → v25 `flair_hyperintensity` | FLAIR 描述优先选 series |
| 提示 | — | `displayHintsBanner` 在 AI 完成后展示 SEG/HUD 文案 |

浏览器 URL 见 §6；未录屏时以 **active-bundle + artifacts 200** 作为工作台数据链等价验收。

## 8. 体验优化清单（非阻塞）

- OHIF 内 SEG 与参考序列自动挂接
- SEG segment 颜色与 HUD 标签一致
- 工作台 URL 支持 `seriesUID` 查询参数深链
- `result_json.display_hints` 与 CT 一样完整落库（MRI 部分 job 仅 metrics 层）