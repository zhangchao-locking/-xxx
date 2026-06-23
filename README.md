# Medical Imaging Platform

干净主工程：平台壳 + FastAPI + Orthanc + PostgreSQL + OHIF iframe。

## 端口

| 服务 | 端口 |
|------|------|
| 前端 | 3000 |
| OHIF | 3003 |
| 后端 | 8002 |
| Orthanc | 8042 |
| PostgreSQL | 5433 |

## 阶段 1：基础设施

```powershell
cd medical-imaging-platform
docker compose up -d
```

## 阶段 2：后端

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m app.db.init_db
uvicorn app.main:app --host 0.0.0.0 --port 8002 --reload
```

## 阶段 3：前端

```powershell
cd frontend
npm install
npm run dev
```

## 主链路

1. 打开 `http://127.0.0.1:3000/data/import` 上传 DICOM
2. 点击同步到 PostgreSQL
3. `http://127.0.0.1:3000/data/patients` 工作列表点「影像」
4. 跳转 `/data/viewer?studyUID=...` OHIF iframe 阅片