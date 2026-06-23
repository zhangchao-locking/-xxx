#!/usr/bin/env python3
"""Verify GET /api/studies aggregated fields for CT + MRI sample studies."""
import json
import sys
import urllib.request

CT_UID = "1.2.840.113619.186.808616724094.20260406135426958.249"
MRI_UID = "1.2.826.0.1.3680043.8.498.44203053271531807564398854461861019081"
BASE = "http://127.0.0.1:8002/api/studies"


def get_studies():
    with urllib.request.urlopen(BASE, timeout=30) as r:
        return json.loads(r.read().decode())


def find(studies, uid_suffix):
    for s in studies:
        if s.get("study_instance_uid", "").endswith(uid_suffix) or uid_suffix in s.get(
            "study_instance_uid", ""
        ):
            if uid_suffix == "249" and s["study_instance_uid"] == CT_UID:
                return s
            if uid_suffix == "19081" and s["study_instance_uid"] == MRI_UID:
                return s
    for s in studies:
        if CT_UID in s.get("study_instance_uid", ""):
            return s
        if MRI_UID in s.get("study_instance_uid", ""):
            return s
    return None


def check(label, got, expected):
    ok = got == expected
    print(f"  {'OK' if ok else 'FAIL'} {label}: got={got!r} expected={expected!r}")
    return ok


def main():
    studies = get_studies()
    ct = next((s for s in studies if s["study_instance_uid"] == CT_UID), None)
    mri = next((s for s in studies if s["study_instance_uid"] == MRI_UID), None)
    ok_all = True
    print("=== CT", CT_UID[-12:], "===")
    if not ct:
        print("  FAIL study not in list")
        ok_all = False
    else:
        ok_all &= check("patient_id", ct.get("patient_id"), "PID-0735956")
        ok_all &= check("patient_sex_display", ct.get("patient_sex_display"), "女")
        ok_all &= check("exam_time", ct.get("exam_time"), "2026-04-06")
        ok_all &= "肺动脉" in (ct.get("study_description") or "")
        print(f"  {'OK' if '肺动脉' in (ct.get('study_description') or '') else 'FAIL'} study_description contains 肺动脉")
        ok_all &= check("series_count", ct.get("series_count"), 14)
        ok_all &= check("ai_status", ct.get("ai_status"), "已完成(有SEG/标注)")
        ok_all &= check("latest_model_type", ct.get("latest_model_type"), "total_organ")

    print("=== MRI", MRI_UID[-12:], "===")
    if not mri:
        print("  FAIL study not in list")
        ok_all = False
    else:
        ok_all &= check("patient_id", mri.get("patient_id"), "PV-BRATS-001")
        ok_all &= check("patient_name", mri.get("patient_name"), "PV BraTS")
        ok_all &= check("primary_modality", mri.get("primary_modality"), "MR")
        ok_all &= check("series_count", mri.get("series_count"), 3)
        ok_all &= check("ai_status", mri.get("ai_status"), "已完成(有SEG/标注)")
        ok_all &= check("latest_model_type", mri.get("latest_model_type"), "mri_brain_flair_3d")

    print("===", "PASS" if ok_all else "FAIL", "===")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())