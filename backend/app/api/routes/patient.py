from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.patient_auth import PatientPrincipal, get_patient_principal
from app.services import patient_portal_service, report_service

router = APIRouter(prefix="/api/patient", tags=["patient-portal"])


@router.get("/me")
def patient_me(principal: PatientPrincipal = Depends(get_patient_principal)):
    return {
        "patient_id": principal.patient_id,
        "patient_name": principal.patient_name,
    }


@router.get("/exams")
def list_exams(
    db: Session = Depends(get_db),
    principal: PatientPrincipal = Depends(get_patient_principal),
):
    return patient_portal_service.list_my_exams(db, principal)


@router.get("/exams/{study_uid}")
def exam_detail(
    study_uid: str,
    db: Session = Depends(get_db),
    principal: PatientPrincipal = Depends(get_patient_principal),
):
    try:
        return patient_portal_service.get_exam_detail(db, principal, study_uid)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e


@router.get("/reports")
def list_reports(
    db: Session = Depends(get_db),
    principal: PatientPrincipal = Depends(get_patient_principal),
):
    from app.services import patient_sync_service

    return patient_sync_service.list_patient_visible_reports(db, principal.patient_id)


@router.get("/reports/{report_id}")
def get_report(
    report_id: int,
    db: Session = Depends(get_db),
    principal: PatientPrincipal = Depends(get_patient_principal),
):
    try:
        return patient_portal_service.get_report_for_patient(db, principal, report_id)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e


@router.get("/reports/{report_id}/pdf")
def download_report_pdf(
    report_id: int,
    db: Session = Depends(get_db),
    principal: PatientPrincipal = Depends(get_patient_principal),
):
    try:
        patient_portal_service.assert_report_pdf_access(db, principal, report_id)
        _, pdf_bytes = report_service.export_pdf(db, report_id)
    except ValueError as e:
        raise HTTPException(404, str(e)) from e
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="patient-report-{report_id}.pdf"'},
    )