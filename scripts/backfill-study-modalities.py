"""Backfill Study.modalities from Series.modality (comma-joined unique values)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.series import Series
from app.models.study import Study


def main() -> int:
    db = SessionLocal()
    updated = 0
    try:
        for study in db.scalars(select(Study).order_by(Study.id)).all():
            mods = sorted(
                {
                    (m or "").strip().upper()
                    for m in db.scalars(
                        select(Series.modality).where(Series.study_id == study.id)
                    ).all()
                    if m
                }
            )
            if not mods:
                uid = (study.study_instance_uid or "").upper()
                if ".US.NATIVE." in uid:
                    mods = ["US"]
                elif "BRATS" in uid:
                    mods = ["MR"]
                else:
                    mods = ["CT"]
            new_val = ",".join(mods)
            if study.modalities != new_val:
                study.modalities = new_val
                updated += 1
                print(f"study {study.id}: -> {new_val}")
        db.commit()
        print(f"updated {updated} studies")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
