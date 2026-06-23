"""Import PNG+mask segmentation benchmark manifest into research datasets.

Usage:
  python scripts/import-png-seg-benchmark.py
  python scripts/import-png-seg-benchmark.py --manifest data/benchmarks/pancreas_png_mini/manifest.json
  python scripts/import-png-seg-benchmark.py --api http://127.0.0.1:8002
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

DEFAULT_MANIFEST = ROOT / "data" / "benchmarks" / "pancreas_png_mini" / "manifest.json"


def import_via_db(manifest_path: Path, dataset_name: str | None, reuse_code: str | None) -> int:
    from app.core.database import SessionLocal
    from app.core.research_auth import ResearchPrincipal, ensure_dev_users
    from app.models.research_user import ResearchUser
    from app.services import research_png_benchmark, research_service
    from sqlalchemy import select

    db = SessionLocal()
    try:
        ensure_dev_users(db)
        user = db.scalars(select(ResearchUser).where(ResearchUser.username == "researcher")).first()
        if not user:
            print("researcher user not found")
            return 1
        principal = ResearchPrincipal(user_id=user.id, username=user.username, role=user.role)
        ds, added = research_png_benchmark.register_png_benchmark_from_manifest(
            db, principal, manifest_path, dataset_name=dataset_name, reuse_code=reuse_code
        )
        stats = research_service.dataset_stats(db, ds.id)
        print(json.dumps({
            "mode": "db",
            "dataset_id": ds.id,
            "code": ds.code,
            "name": ds.name,
            "added": added,
            "sample_count": stats["sample_count"],
        }, ensure_ascii=False, indent=2))
        return 0
    finally:
        db.close()


def import_via_api(api_base: str, manifest_path: Path, dataset_name: str | None, reuse_code: str | None) -> int:
    import httpx

    rel = manifest_path.relative_to(ROOT).as_posix()
    body = {"manifest_path": rel, "dataset_name": dataset_name, "reuse_code": reuse_code}
    headers = {"X-Research-User": "researcher", "X-Research-Role": "researcher"}
    url = api_base.rstrip("/") + "/api/research/datasets/import-png-benchmark"
    with httpx.Client(timeout=60.0) as client:
        resp = client.post(url, json=body, headers=headers)
        resp.raise_for_status()
        print(json.dumps(resp.json(), ensure_ascii=False, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Import PNG segmentation benchmark")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--dataset-name", default=None)
    parser.add_argument("--reuse-code", default=None, help="Re-import into existing dataset code")
    parser.add_argument("--api", default=None, help="Use HTTP API instead of direct DB write")
    args = parser.parse_args()

    if not args.manifest.is_file():
        print(f"manifest missing: {args.manifest}")
        print("Run: python scripts/prepare-png-seg-benchmark.py first")
        return 1

    if args.api:
        return import_via_api(args.api, args.manifest, args.dataset_name, args.reuse_code)
    return import_via_db(args.manifest, args.dataset_name, args.reuse_code)


if __name__ == "__main__":
    raise SystemExit(main())
