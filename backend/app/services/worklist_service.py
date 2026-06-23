from sqlalchemy import desc, nulls_last
from sqlalchemy.orm import Session, joinedload

from app.models.series import Series
from app.models.study import Study
from app.schemas.study_worklist import StudyWorklistItem
from app.services.worklist_enrichment import (
    compute_age_display,
    derive_ai_status,
    derive_archive_status,
    derive_report_status,
    format_dicom_patient_name,
    format_exam_datetime,
    load_worklist_aggregates,
    map_patient_sex,
    parse_modalities,
    task_has_dicom_seg,
)


class WorklistService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _fallback_series_description(self, study_id: int) -> str | None:
        row = (
            self.db.query(Series)
            .filter(Series.study_id == study_id)
            .order_by(desc(Series.instance_count))
            .first()
        )
        return row.series_description if row else None

    def list_studies(self) -> list[StudyWorklistItem]:
        studies = (
            self.db.query(Study)
            .options(joinedload(Study.patient))
            .order_by(nulls_last(desc(Study.study_date)), desc(Study.id))
            .all()
        )
        uids = [s.study_instance_uid for s in studies]
        agg = load_worklist_aggregates(self.db, uids)

        items: list[StudyWorklistItem] = []
        for s in studies:
            p = s.patient
            study_id = agg["study_id_by_uid"].get(s.study_instance_uid, s.id)
            series_count = agg["series_counts"].get(study_id, 0)
            mods_list = agg["series_mods"].get(study_id, [])
            primary, mods_display = parse_modalities(s.modalities, mods_list)

            desc_text = s.study_description
            if not desc_text and study_id:
                desc_text = self._fallback_series_description(study_id)

            raw_name = p.patient_name if p else None
            display_name = format_dicom_patient_name(raw_name) or raw_name

            latest_task = agg["latest_task_by_uid"].get(s.study_instance_uid)
            latest_report = agg["latest_report_by_uid"].get(s.study_instance_uid)
            has_ann = (agg["ann_counts"].get(s.study_instance_uid, 0) or 0) > 0
            has_seg = task_has_dicom_seg(latest_task)

            ai_status = derive_ai_status(latest_task, has_ann, has_seg)
            report_status = derive_report_status(latest_report)
            archive_status = derive_archive_status(True, latest_report)

            items.append(
                StudyWorklistItem(
                    id=s.id,
                    study_instance_uid=s.study_instance_uid,
                    patient_db_id=p.id if p else 0,
                    patient_id=p.patient_id if p else "",
                    patient_name=display_name,
                    sex=p.sex if p else None,
                    birth_date=p.birth_date if p else None,
                    accession_number=s.accession_number,
                    study_date=s.study_date,
                    study_description=desc_text,
                    modalities=mods_display or s.modalities,
                    exam_time=format_exam_datetime(s.study_date),
                    patient_sex_display=map_patient_sex(p.sex if p else None),
                    age_display=compute_age_display(
                        p.birth_date if p else None,
                        s.study_date,
                    ),
                    primary_modality=primary,
                    series_count=series_count,
                    ai_status=ai_status,
                    report_status=report_status,
                    archive_status=archive_status,
                    has_seg=has_seg,
                    has_annotation=has_ann,
                    latest_model_type=latest_task.model_type if latest_task else None,
                    check_status="已登记",
                )
            )
        return items