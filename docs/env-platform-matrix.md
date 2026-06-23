# Platform environment matrix

Single reference for segmentation / Orthanc / OHIF / research service URLs.

## Service inventory

| Service | Port | Required | Start method |
|---------|------|----------|--------------|
| postgres | 5433 | yes | `docker compose up -d postgres` |
| orthanc | 8042 | yes (clinical) | docker compose |
| ohif | 3003 | yes (viewer) | docker compose |
| backend | 8002 | yes | `.\scripts\restart-backend-8002.ps1` |
| frontend | 3000 | yes (UI) | `cd frontend && npm run dev` |
| inference-service | 8005 | yes (real AI) | WSL: `.\scripts\start-inference-wsl.ps1` |
| feature-service | 8015 | optional* | docker or `.\scripts\start-research-services-local.ps1` |
| literature-service | 8010 | optional* | docker or local script |
| paper-agent-service | 8011 | optional* | docker or local script |

\*Research works with structured fallback when optional services are down; full pass needs them running.

## Recommended startup order

1. `docker compose up -d postgres orthanc ohif`
2. `.\scripts\start-research-services-local.ps1` (or `docker compose up -d feature-service literature-service paper-agent-service`)
3. `.\scripts\start-inference-wsl.ps1` (separate WSL terminal — strict real)
4. `.\scripts\restart-backend-8002.ps1`
5. `cd frontend && npm run dev`

Verify: `Invoke-RestMethod http://127.0.0.1:8002/health/ready`

## Backend (`backend/.env`)

| Key | Purpose | Example |
|-----|---------|---------|
| `DATABASE_URL` | PostgreSQL | `postgresql+psycopg://mip:mip_dev_password@127.0.0.1:5433/medical_imaging` |
| `ORTHANC_URL` | DICOM server | `http://127.0.0.1:8042` |
| `SEGMENTATION_SERVICE_URL` | Inference HTTP | `http://127.0.0.1:8005` |
| `SEGMENTATION_FALLBACK_STUB` | Backend stub on inference failure | `false` (strict real) |
| `FEATURE_EXTRACTION_SERVICE_URL` | feature-service | `http://127.0.0.1:8015` |
| `FEATURE_EXTRACTION_FALLBACK_STUB` | allow backend fallback | `true` |
| `LITERATURE_SERVICE_URL` | literature-service | `http://127.0.0.1:8010` |
| `PAPER_GENERATION_SERVICE_URL` | paper-agent | `http://127.0.0.1:8011` |

## Health endpoints

| URL | Scope |
|-----|-------|
| `GET /health` | Backend liveness |
| `GET /health/ready` | Postgres + Orthanc + inference |
| `GET /api/platform/status` | Same as ready + config snapshot for UI |
| `GET :8005/health` | Inference mode, cli_resolved |
| `GET :8015/v1/health` | feature-service |
| `GET :8010/v1/health` | literature-service |
| `GET :8011/v1/health` | paper-agent-service |

## Troubleshooting

| Error | Cause | Action |
|-------|-------|--------|
| WinError 10061 on 8005 | inference not started | WSL uvicorn on 8005 |
| `error_kind=cli_missing` | TotalSegmentator not in PATH | use `/root/ts-venv39/bin/TotalSegmentator` |
| `/health/ready` 404 | stale backend | restart backend script |
| Literature stub empty hits | `LITERATURE_SERVICE_URL` unset | start 8010 + restart backend |
| Feature empty matrix | no metrics in dataset | run clinical AI first or use fallback |
| Camyla skeleton only | by design v1 | connect `external/camyla` later |
| ML needs 4 samples | small dataset | add members to research dataset |

See also: [recommended-startup-strict-real.md](./recommended-startup-strict-real.md), [platform-smoke-test.md](./platform-smoke-test.md)
