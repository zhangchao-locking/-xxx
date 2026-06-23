# 阶段 2–3：WSL2 Ubuntu 上独立 TotalSegmentator + 推理 HTTP 服务

真实 TotalSegmentator **不要**在 Windows 原生跑；推荐在 **WSL2 Ubuntu** 或独立 Linux 主机完成模型与 CLI 环境，再启动本仓库的轻量 `inference-service`。

## 1. 准备 WSL2

```bash
# Windows PowerShell（管理员）
wsl --install -d Ubuntu
```

进入 WSL：

```bash
wsl -d Ubuntu
```

## 2. 克隆 TotalSegmentator（与主工程分离）

```bash
mkdir -p ~/medimg-external && cd ~/medimg-external
git clone https://gitcode.com/gh_mirrors/to/TotalSegmentator.git
cd TotalSegmentator
```

或使用官方源：

```bash
git clone https://github.com/wasserth/TotalSegmentator.git
```

## 3. 安装与资源配置（一次性）

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e .
# 交互式配置模型路径等（按仓库说明选择任务/资源）
python scripts/configure_resources.py
```

**建议**：把交互选择写成环境变量或配置文件，避免平台调用时人工介入。记录你选择的 `nnUNet` 权重目录，确保 `TotalSegmentator` 在 PATH 中：

```bash
which TotalSegmentator
TotalSegmentator --help
```

## 4. 单例推理验收（给定 DICOM 目录）

```bash
mkdir -p /tmp/ts_in /tmp/ts_out
# 将某次 CT 序列的 .dcm 放入 /tmp/ts_in
TotalSegmentator -i /tmp/ts_in -o /tmp/ts_out --task total --fast
ls /tmp/ts_out/*.nii.gz | head
```

成功标志：`/tmp/ts_out` 下出现多个 `*.nii.gz` 器官标签。

## 5. 启动平台推理 HTTP 服务（WSL2）

将主工程挂载进 WSL（示例 Windows 盘）：

```bash
cd /mnt/f/00/medical-imaging-platform/inference-service
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### Orthanc 地址（WSL2 → Windows Docker）

Orthanc 若跑在 **Windows Docker Desktop** 且映射 `8042:8042`，WSL2 内常用：

```bash
# 方式 A：Windows 主机 IP（多数 WSL2 版本可用）
export WIN_HOST=$(grep nameserver /etc/resolv.conf | awk '{print $2}')
export ORTHANC_URL=http://${WIN_HOST}:8042

# 方式 B：若 A 不通，在 Windows 上 ipconfig 查 vEthernet (WSL) 地址后手动设置
# export ORTHANC_URL=http://172.x.x.1:8042

# 方式 C：Orthanc 与 inference 同在 docker compose 网络内（仅 Linux 容器场景）
# export ORTHANC_URL=http://orthanc:8042
```

验证：

```bash
curl -u orthanc:orthanc "${ORTHANC_URL}/system"
```

推理服务环境（在设置好 `ORTHANC_URL` 后）：

```bash
export ORTHANC_USERNAME=orthanc
export ORTHANC_PASSWORD=orthanc
export INFERENCE_MODE=real
export ALLOW_FALLBACK_TO_MOCK=false
export TOTALS_SEGMENTATOR_BACKEND=cli
export TOTALS_SEGMENTATOR_CLI=TotalSegmentator
export TOTALS_SEGMENTATOR_MODE=fast
export TOTALS_SEGMENTATOR_TASK=total
uvicorn main:app --host 0.0.0.0 --port 8005
```

`real` 模式要求 `curl http://127.0.0.1:8005/health` 中 `cli_on_path: true`（TotalSegmentator 已安装且在 PATH）。

健康检查（Windows 或 WSL）：

```bash
curl http://127.0.0.1:8005/health
```

Strict real 期望 JSON 含：`"mode":"real"`, `"allow_fallback_to_mock":false`。

**重启 inference 后必查**：旧 WSL 进程可能仍带 `allow_fallback_to_mock=true`。先 `kill` 旧 uvicorn，再按上文 `export` 后启动，勿依赖未 export 的 shell 历史。

```powershell
wsl -d Ubuntu-base bash -lc "pkill -f 'uvicorn main:app.*8005' || true"
```

## 6. 与 Windows 平台后端对接

Windows 上 `backend/.env` 或项目根 `.env`：

```env
SEGMENTATION_SERVICE_URL=http://127.0.0.1:8005
SEGMENTATION_SERVICE_TIMEOUT_SEC=600
SEGMENTATION_FALLBACK_STUB=false
```

开发期可 `SEGMENTATION_FALLBACK_STUB=true`，推理服务 `INFERENCE_MODE=auto` + `ALLOW_FALLBACK_TO_MOCK=true`。

## 7. 禁止事项（架构）

- 不要让平台 `backend` 进程直接 `subprocess` TotalSegmentator
- 不要让前端直连 `8005`，只走后端 clinical API
- 不要把朋友仓库的 `configure_resources.py` 交互脚本挂到 API 同步调用链上