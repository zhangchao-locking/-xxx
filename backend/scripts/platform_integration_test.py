"""Stage 6: end-to-end API integration (clinical -> patient -> research)."""

import json
import sys
import time

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.database import SessionLocal
from app.main import app
from app.models.patient import Patient
from app.models.report_document import ReportDocument
from app.models.study import Study

c = TestClient(app)
results: list[tuple[str, bool, str]] = []


def record(name: str, ok: bool, detail: str = ""):
    results.append((name, ok, detail))
    mark = "PASS" if ok else "FAIL"
    print(f"[{mark}] {name}" + (f" — {detail}" if detail else ""))


def H_clinical(token: str | None = None):
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {"X-Clinical-User": "demo", "X-Clinical-Role": "radiologist"}


def main() -> int:
    db = SessionLocal()
    study = db.scalars(select(Study).limit(1)).first()
    patient = db.scalars(select(Patient).limit(1)).first()
    uid = study.study_instance_uid if study else None
    pid = patient.patient_id if patient else "TEST001"
    db.close()

    if not uid:
        record("precheck study", False, "no study in DB")
        return 1

    # JWT clinical
    tok = c.post("/api/auth/clinical/token", json={"username": "demo", "role": "radiologist"})
    record("auth clinical token", tok.status_code == 200, str(tok.status_code))
    ctoken = tok.json().get("access_token") if tok.status_code == 200 else None

    b = c.get(f"/api/clinical/annotations/active-bundle?studyUID={uid}", headers=H_clinical(ctoken))
    record("clinical active-bundle", b.status_code == 200)

    seg = c.post(
        "/api/clinical/segmentation/jobs",
        json={"study_instance_uid": uid, "model_type": "default_organ"},
        headers=H_clinical(ctoken),
    )
    record("clinical AI job", seg.status_code == 200)
    tid = seg.json().get("id") if seg.status_code == 200 else None
    if tid:
        for _ in range(30):
            t = c.get(f"/api/clinical/segmentation/jobs/{tid}", headers=H_clinical()).json()
            if t.get("status") in ("completed", "failed"):
                record("clinical AI complete", t["status"] == "completed", t.get("status", ""))
                break
            time.sleep(0.15)

    rep = c.post(
        "/api/clinical/reports/generate",
        json={"study_instance_uid": uid},
        headers=H_clinical(),
    )
    record("clinical report generate", rep.status_code == 200)
    rid = rep.json().get("id") if rep.status_code == 200 else None
    if rid:
        c.post(f"/api/clinical/reports/{rid}/review", json={"action": "submit"}, headers=H_clinical())
        c.post(
            f"/api/clinical/reports/{rid}/review",
            json={"action": "approve"},
            headers={"X-Clinical-User": "reviewer", "X-Clinical-Role": "reviewer"},
        )
        c.post(
            f"/api/clinical/reports/{rid}/review",
            json={"action": "archive"},
            headers={"X-Clinical-User": "reviewer", "X-Clinical-Role": "reviewer"},
        )
        q = c.post(
            f"/api/clinical/reports/{rid}/patient-sync/queue",
            headers={"X-Clinical-User": "reviewer", "X-Clinical-Role": "reviewer"},
        )
        record("clinical patient-sync queue", q.status_code == 200)
        from app.services.patient_sync_worker import run_once

        run_once()
        db2 = SessionLocal()
        doc = db2.get(ReportDocument, rid)
        synced = doc and doc.patient_sync_status == "synced"
        db2.close()
        record("patient sync worker", synced, doc.patient_sync_status if doc else "no doc")

    if rid:
        db3 = SessionLocal()
        doc3 = db3.get(ReportDocument, rid)
        if doc3 and doc3.structured_input_json:
            sid = json.loads(doc3.structured_input_json)
            pid = (sid.get("patient") or {}).get("id") or pid
        db3.close()
    ptok = c.post("/api/auth/patient/token", json={"patient_id": pid})
    record("auth patient token", ptok.status_code == 200, f"pid={pid}")
    pheaders = {"Authorization": f"Bearer {ptok.json()['access_token']}"} if ptok.status_code == 200 else {"X-Patient-Id": pid}
    me = c.get("/api/patient/me", headers=pheaders)
    record("patient me", me.status_code == 200, str(me.status_code))
    exams = c.get("/api/patient/exams", headers=pheaders)
    record("patient exams", exams.status_code == 200, str(exams.status_code))

    rtok = c.post("/api/auth/research/token", json={"username": "researcher"})
    record("auth research token", rtok.status_code == 200)
    rheaders = {"Authorization": f"Bearer {rtok.json()['access_token']}"} if rtok.status_code == 200 else {"X-Research-User": "researcher", "X-Research-Role": "researcher"}
    cases = c.get("/api/research/cases/search", headers=rheaders)
    record("research cases", cases.status_code == 200)
    ds = c.post("/api/research/datasets", json={"name": "Integration DS"}, headers=rheaders)
    record("research dataset", ds.status_code == 200)
    if ds.status_code == 200:
        did = ds.json()["id"]
        add = c.post(f"/api/research/datasets/{did}/members", json={"study_instance_uids": [uid]}, headers=rheaders)
        record("research add member", add.status_code == 200)
        exp = c.post(
            "/api/research/experiments",
            json={"dataset_id": did, "name": "int", "experiment_type": "feature_extraction"},
            headers=rheaders,
        )
        eid = exp.json().get("id") if exp.status_code == 200 else None
        if eid:
            for _ in range(30):
                e = c.get(f"/api/research/experiments/{eid}", headers=rheaders).json()
                if e.get("status") in ("completed", "failed"):
                    record("research experiment", e["status"] == "completed")
                    break
                time.sleep(0.15)

    admin_h = {"X-Research-User": "admin", "X-Research-Role": "admin"}
    snap = c.get("/api/platform/config-snapshot", headers=admin_h)
    record("platform config snapshot", snap.status_code == 200)

    failed = [r for r in results if not r[1]]
    print("\n--- summary ---")
    print(json.dumps([{"case": n, "ok": ok, "detail": d} for n, ok, d in results], ensure_ascii=False, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())