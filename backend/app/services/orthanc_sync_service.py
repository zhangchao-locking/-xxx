from sqlalchemy.orm import Session

from app.models.patient import Patient
from app.models.series import Series
from app.models.study import Study
from app.services.orthanc_service import OrthancService


def _tag(tags: dict, key: str, default: str | None = None) -> str | None:
    val = tags.get(key)
    if val is None:
        return default
    if isinstance(val, dict) and "Value" in val:
        v = val["Value"]
        if isinstance(v, list) and v:
            return str(v[0]) if v[0] is not None else default
        return str(v) if v is not None else default
    if isinstance(val, list) and val:
        return str(val[0])
    return str(val) if val is not None else default


class OrthancSyncService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.orthanc = OrthancService()

    async def sync_all(self) -> dict:
        study_ids = await self.orthanc.list_studies()
        synced_studies = 0
        synced_series = 0

        for orthanc_study_id in study_ids:
            study_data = await self.orthanc.get_study(orthanc_study_id)
            main_tags = study_data.get("MainDicomTags", {})
            patient_tags = study_data.get("PatientMainDicomTags", {})

            patient_id_str = _tag(patient_tags, "PatientID", "UNKNOWN")
            patient_name = _tag(patient_tags, "PatientName")
            sex = _tag(patient_tags, "PatientSex")
            birth_date = _tag(patient_tags, "PatientBirthDate")

            patient = (
                self.db.query(Patient)
                .filter(Patient.patient_id == patient_id_str)
                .first()
            )
            if not patient:
                patient = Patient(
                    patient_id=patient_id_str,
                    patient_name=patient_name,
                    sex=sex,
                    birth_date=birth_date,
                )
                self.db.add(patient)
                self.db.flush()
            else:
                patient.patient_name = patient_name or patient.patient_name
                patient.sex = sex or patient.sex
                patient.birth_date = birth_date or patient.birth_date

            study_uid = _tag(main_tags, "StudyInstanceUID")
            if not study_uid:
                continue

            study = (
                self.db.query(Study)
                .filter(Study.study_instance_uid == study_uid)
                .first()
            )
            modalities_list = study_data.get("ModalitiesInStudy") or []
            modalities = ",".join(modalities_list) if modalities_list else _tag(main_tags, "ModalitiesInStudy")

            if not study:
                study = Study(
                    study_instance_uid=study_uid,
                    patient_id=patient.id,
                    accession_number=_tag(main_tags, "AccessionNumber"),
                    study_date=_tag(main_tags, "StudyDate"),
                    study_description=_tag(main_tags, "StudyDescription"),
                    modalities=modalities,
                )
                self.db.add(study)
                self.db.flush()
                synced_studies += 1
            else:
                study.accession_number = _tag(main_tags, "AccessionNumber") or study.accession_number
                study.study_date = _tag(main_tags, "StudyDate") or study.study_date
                study.study_description = _tag(main_tags, "StudyDescription") or study.study_description
                study.modalities = modalities or study.modalities

            for orthanc_series_id in study_data.get("Series", []):
                series_data = await self.orthanc.get_series(orthanc_series_id)
                series_tags = series_data.get("MainDicomTags", {})
                series_uid = _tag(series_tags, "SeriesInstanceUID")
                if not series_uid:
                    continue

                series = (
                    self.db.query(Series)
                    .filter(Series.series_instance_uid == series_uid)
                    .first()
                )
                instance_count = len(series_data.get("Instances", []))

                if not series:
                    series = Series(
                        series_instance_uid=series_uid,
                        study_id=study.id,
                        series_description=_tag(series_tags, "SeriesDescription"),
                        modality=_tag(series_tags, "Modality"),
                        instance_count=instance_count,
                    )
                    self.db.add(series)
                    synced_series += 1
                else:
                    series.series_description = _tag(series_tags, "SeriesDescription") or series.series_description
                    series.modality = _tag(series_tags, "Modality") or series.modality
                    series.instance_count = instance_count

        self.db.commit()
        return {
            "orthanc_studies": len(study_ids),
            "synced_studies": synced_studies,
            "synced_series": synced_series,
        }