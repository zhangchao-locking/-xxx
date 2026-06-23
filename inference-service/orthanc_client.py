"""Fetch DICOM from Orthanc by StudyInstanceUID / SeriesInstanceUID (not Orthanc internal IDs)."""

import logging
import tempfile
from pathlib import Path
from typing import Optional, Union

import httpx

from config import get_settings

logger = logging.getLogger(__name__)


class OrthancClient:
    def __init__(self) -> None:
        settings = get_settings()
        self.base_url = settings.orthanc_url.rstrip("/")
        self.auth = (settings.orthanc_username, settings.orthanc_password)

    def _get(self, path: str, timeout: float = 60) -> httpx.Response:
        resp = httpx.get(f"{self.base_url}/{path.lstrip('/')}", auth=self.auth, timeout=timeout)
        resp.raise_for_status()
        return resp

    def find_study_orthanc_id(self, study_instance_uid: str) -> str:
        """Resolve DICOM StudyInstanceUID to Orthanc internal study ID."""
        url = f"{self.base_url}/tools/find"
        payload = {
            "Level": "Study",
            "Query": {"StudyInstanceUID": study_instance_uid},
        }
        resp = httpx.post(url, json=payload, auth=self.auth, timeout=60)
        resp.raise_for_status()
        ids: list[str] = resp.json()
        if not ids:
            raise RuntimeError(f"Orthanc: no study for StudyInstanceUID={study_instance_uid}")
        if len(ids) > 1:
            logger.warning("Multiple Orthanc studies for UID %s, using first", study_instance_uid)
        return ids[0]

    def get_study(self, orthanc_study_id: str) -> dict:
        return self._get(f"studies/{orthanc_study_id}", timeout=60).json()

    def get_series(self, orthanc_series_id: str) -> dict:
        return self._get(f"series/{orthanc_series_id}", timeout=30).json()

    @staticmethod
    def _series_instance_count(detail: dict) -> int:
        return len(detail.get("Instances") or [])

    @staticmethod
    def _is_non_volumetric_ct(detail: dict) -> bool:
        """Exclude scout, localizer, dose report, derived secondary captures."""
        tags = detail.get("MainDicomTags") or {}
        desc = (tags.get("SeriesDescription") or "").lower()
        stype = (tags.get("SeriesType") or "").lower()
        blocked = (
            "scout",
            "localizer",
            "topogram",
            "scanogram",
            "dose report",
            "dose info",
            "surview",
            "pilot",
            "reference",
            "derived",
            "secondary",
        )
        if any(k in desc for k in blocked):
            return True
        if "localizer" in stype or "derived" in stype:
            return True
        return False

    def resolve_series_orthanc_id(
        self,
        study_instance_uid: str,
        series_instance_uid: Optional[str],
    ) -> tuple[str, str]:
        """
        Returns (orthanc_series_id, modality).
        If series_instance_uid omitted, picks preferred CT series.
        """
        study_id = self.find_study_orthanc_id(study_instance_uid)
        study = self.get_study(study_id)
        series_orthanc_ids: list[str] = study.get("Series") or []

        if not series_orthanc_ids:
            raise RuntimeError(f"Orthanc: study {study_instance_uid} has no series")

        if series_instance_uid:
            for sid in series_orthanc_ids:
                detail = self.get_series(sid)
                suid = detail.get("MainDicomTags", {}).get("SeriesInstanceUID")
                if suid == series_instance_uid:
                    mod = detail.get("MainDicomTags", {}).get("Modality", "?")
                    logger.info(
                        "Resolved series UID=%s -> orthanc=%s modality=%s",
                        series_instance_uid,
                        sid,
                        mod,
                    )
                    return sid, mod
            raise RuntimeError(
                f"Orthanc: series SeriesInstanceUID={series_instance_uid} not in study {study_instance_uid}"
            )

        ct_candidates: list[tuple[int, str, dict]] = []
        for sid in series_orthanc_ids:
            detail = self.get_series(sid)
            mod = detail.get("MainDicomTags", {}).get("Modality", "")
            if mod == "CT" and not self._is_non_volumetric_ct(detail):
                ct_candidates.append((self._series_instance_count(detail), sid, detail))
            elif mod == "CT" and self._is_non_volumetric_ct(detail):
                desc = detail.get("MainDicomTags", {}).get("SeriesDescription", "")
                logger.info(
                    "Skipping non-volumetric CT series orthanc=%s description=%s",
                    sid,
                    desc,
                )

        for count, sid, detail in sorted(ct_candidates, key=lambda item: item[0], reverse=True):
            if count >= 3:
                suid = detail.get("MainDicomTags", {}).get("SeriesInstanceUID", "")
                desc = detail.get("MainDicomTags", {}).get("SeriesDescription", "")
                logger.info(
                    "Auto-selected CT series orthanc=%s SeriesInstanceUID=%s instances=%s description=%s",
                    sid,
                    suid,
                    count,
                    desc,
                )
                return sid, "CT"

        for count, sid, detail in sorted(ct_candidates, key=lambda item: item[0], reverse=True):
            suid = detail.get("MainDicomTags", {}).get("SeriesInstanceUID", "")
            desc = detail.get("MainDicomTags", {}).get("SeriesDescription", "")
            logger.warning(
                "Only low-slice CT series found; using orthanc=%s SeriesInstanceUID=%s instances=%s description=%s",
                sid,
                suid,
                count,
                desc,
            )
            return sid, "CT"

        sid = series_orthanc_ids[0]
        detail = self.get_series(sid)
        mod = detail.get("MainDicomTags", {}).get("Modality", "?")
        logger.warning("No CT series; using first series orthanc=%s modality=%s", sid, mod)
        return sid, mod

    def download_series_dicom(
        self,
        study_instance_uid: str,
        series_instance_uid: Optional[str] = None,
        output_dir: Optional[Union[str, Path]] = None,
    ) -> Path:
        if output_dir is None:
            output_dir = Path(tempfile.mkdtemp(prefix="orthanc_"))
        else:
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)

        orthanc_series_id, modality = self.resolve_series_orthanc_id(
            study_instance_uid, series_instance_uid
        )
        if modality != "CT":
            logger.warning("Series modality is %s (expected CT for TotalSegmentator)", modality)

        series = self.get_series(orthanc_series_id)
        instances: list[str] = series.get("Instances") or []
        if not instances:
            raise RuntimeError(f"Orthanc: series {orthanc_series_id} has no instances")

        for idx, instance_id in enumerate(instances, 1):
            url = f"{self.base_url}/instances/{instance_id}/file"
            resp = httpx.get(url, auth=self.auth, timeout=120)
            resp.raise_for_status()
            dicom_path = output_dir / f"instance_{idx:05d}.dcm"
            dicom_path.write_bytes(resp.content)

        logger.info("Downloaded %s DICOM files to %s", len(instances), output_dir)
        return output_dir

    def download_series_dicom_by_orthanc_id(
        self,
        orthanc_series_id: str,
        output_dir: Optional[Union[str, Path]] = None,
    ) -> Path:
        """Download one Orthanc series (any modality) — used by MRI PV."""
        if output_dir is None:
            output_dir = Path(tempfile.mkdtemp(prefix="orthanc_mri_"))
        else:
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)
        series = self.get_series(orthanc_series_id)
        instances: list[str] = series.get("Instances") or []
        if not instances:
            raise RuntimeError(f"Orthanc: series {orthanc_series_id} has no instances")
        for idx, instance_id in enumerate(instances, 1):
            url = f"{self.base_url}/instances/{instance_id}/file"
            resp = httpx.get(url, auth=self.auth, timeout=120)
            resp.raise_for_status()
            (output_dir / f"instance_{idx:05d}.dcm").write_bytes(resp.content)
        logger.info("Downloaded %s MR/DICOM files to %s", len(instances), output_dir)
        return output_dir

    def upload_dicom_instance(self, dicom_bytes: bytes) -> dict:
        """POST raw DICOM to Orthanc; returns Orthanc JSON (ParentStudy, etc.)."""
        url = f"{self.base_url}/instances"
        resp = httpx.post(
            url,
            content=dicom_bytes,
            auth=self.auth,
            headers={"Content-Type": "application/dicom"},
            timeout=180,
        )
        resp.raise_for_status()
        return resp.json()
