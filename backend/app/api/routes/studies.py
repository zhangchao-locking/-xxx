from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
import random

from app.core.clinical_auth import ClinicalPrincipal, get_clinical_principal
from app.core.database import get_db
from app.models import Patient, Study, Series
from app.schemas.study_worklist import StudyWorklistItem
from app.services.us_native_registry import ensure_samples_registered
from app.services.worklist_service import WorklistService
from app.services.orthanc_service import OrthancService
from app.models.series import SOURCE_TYPE_ORTHANC, SOURCE_TYPE_US_NATIVE
from pathlib import Path

router = APIRouter(prefix="/api/studies", tags=["studies"])


@router.get("", response_model=list[StudyWorklistItem])
def list_studies(
    db: Session = Depends(get_db), 
    _: ClinicalPrincipal = Depends(get_clinical_principal)
):
    ensure_samples_registered(db)
    return WorklistService(db).list_studies()


class PatientUpdateRequest(BaseModel):
    patient_id: str | None = Field(None, description="新的患者编号")
    patient_name: str | None = Field(None, description="新的患者姓名")
    sex: str | None = Field(None, description="新的性别")
    birth_date: str | None = Field(None, description="新的出生日期")


@router.get("/patients/{patient_db_id}")
def get_patient(
    patient_db_id: int, 
    db: Session = Depends(get_db), 
    _: ClinicalPrincipal = Depends(get_clinical_principal)
):
    patient = db.query(Patient).filter(Patient.id == patient_db_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="患者不存在")
    return {
        "id": patient.id,
        "patient_id": patient.patient_id,
        "patient_name": patient.patient_name,
        "sex": patient.sex,
        "birth_date": patient.birth_date
    }


@router.put("/patients/{patient_db_id}")
def update_patient(
    patient_db_id: int, 
    request: PatientUpdateRequest, 
    db: Session = Depends(get_db), 
    _: ClinicalPrincipal = Depends(get_clinical_principal)
):
    patient = db.query(Patient).filter(Patient.id == patient_db_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="患者不存在")
    
    if request.patient_id is not None:
        patient.patient_id = request.patient_id
    if request.patient_name is not None:
        patient.patient_name = request.patient_name
    if request.sex is not None:
        patient.sex = request.sex
    if request.birth_date is not None:
        patient.birth_date = request.birth_date
    
    db.commit()
    db.refresh(patient)
    return {
        "id": patient.id,
        "patient_id": patient.patient_id,
        "patient_name": patient.patient_name,
        "sex": patient.sex,
        "birth_date": patient.birth_date,
        "message": "患者信息更新成功"
    }


@router.delete("/patients/{patient_db_id}")
def delete_patient(
    patient_db_id: int, 
    db: Session = Depends(get_db), 
    _: ClinicalPrincipal = Depends(get_clinical_principal)
):
    patient = db.query(Patient).filter(Patient.id == patient_db_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="患者不存在")
    
    # 查找所有关联的study
    studies = db.query(Study).filter(Study.patient_id == patient_db_id).all()
    for study in studies:
        # 删除该study关联的series
        db.query(Series).filter(Series.study_id == study.id).delete()
    
    # 删除所有关联的study
    db.query(Study).filter(Study.patient_id == patient_db_id).delete()
    
    # 删除患者
    db.delete(patient)
    db.commit()
    
    return {
        "message": "患者及其相关检查已删除",
        "deleted_studies_count": len(studies)
    }


@router.get("/patients/{patient_db_id}/studies")
def get_patient_studies(
    patient_db_id: int, 
    db: Session = Depends(get_db), 
    _: ClinicalPrincipal = Depends(get_clinical_principal)
):
    patient = db.query(Patient).filter(Patient.id == patient_db_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail="患者不存在")
    
    studies = db.query(Study).filter(Study.patient_id == patient_db_id).all()
    return [
        {
            "id": s.id,
            "study_instance_uid": s.study_instance_uid,
            "study_date": s.study_date,
            "study_description": s.study_description,
            "modalities": s.modalities
        } for s in studies
    ]


@router.get("/series/{series_db_id}/preview")
async def get_series_preview(
    series_db_id: int,
    db: Session = Depends(get_db),
    _: ClinicalPrincipal = Depends(get_clinical_principal),
):
    series = db.query(Series).filter(Series.id == series_db_id).first()
    if not series:
        raise HTTPException(status_code=404, detail="序列不存在")
    
    orthanc_service = OrthancService()
    
    if series.source_type == SOURCE_TYPE_US_NATIVE and series.native_image_path:
        # US 原生图像，直接返回文件
        native_path = Path(series.native_image_path)
        if not native_path.exists():
            raise HTTPException(status_code=404, detail="图像文件不存在")
        
        with open(native_path, "rb") as f:
            content = f.read()
        
        return Response(
            content=content,
            media_type="image/jpeg"
        )
    else:
        # Orthanc DICOM，获取随机实例的预览
        # 首先通过 StudyInstanceUID 找到 Orthanc 中的 Study
        study = db.query(Study).filter(Study.id == series.study_id).first()
        if not study:
            raise HTTPException(status_code=404, detail="检查不存在")
        
        # 在 Orthanc 中查找该 Study
        orthanc_studies = await orthanc_service.list_studies()
        target_orthanc_study_id = None
        for orthanc_study_id in orthanc_studies:
            orthanc_study = await orthanc_service.get_study(orthanc_study_id)
            if orthanc_study.get("MainDicomTags", {}).get("StudyInstanceUID") == study.study_instance_uid:
                target_orthanc_study_id = orthanc_study_id
                break
        
        if not target_orthanc_study_id:
            raise HTTPException(status_code=404, detail="在 Orthanc 中未找到该检查")
        
        # 获取该 Study 中的所有 Series
        orthanc_study = await orthanc_service.get_study(target_orthanc_study_id)
        orthanc_series_list = orthanc_study.get("Series", [])
        
        # 找到匹配的 Series
        target_orthanc_series_id = None
        for orthanc_series_id in orthanc_series_list:
            orthanc_series = await orthanc_service.get_series(orthanc_series_id)
            if orthanc_series.get("MainDicomTags", {}).get("SeriesInstanceUID") == series.series_instance_uid:
                target_orthanc_series_id = orthanc_series_id
                break
        
        if not target_orthanc_series_id:
            raise HTTPException(status_code=404, detail="在 Orthanc 中未找到该序列")
        
        # 获取该 Series 中的所有实例
        orthanc_series = await orthanc_service.get_series(target_orthanc_series_id)
        instances = orthanc_series.get("Instances", [])
        
        if not instances:
            raise HTTPException(status_code=404, detail="该序列没有实例")
        
        # 选择随机实例
        random_instance_id = random.choice(instances)
        
        # 获取该实例的预览图像
        preview_response = await orthanc_service.proxy_request(
            "GET",
            f"instances/{random_instance_id}/preview",
        )
        
        return Response(
            content=preview_response.content,
            media_type=preview_response.headers.get("content-type", "image/png")
        )
