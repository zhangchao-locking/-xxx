from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.services.orthanc_service import OrthancService
from app.services.orthanc_sync_service import OrthancSyncService

router = APIRouter(prefix="/api/orthanc", tags=["orthanc"])


@router.post("/upload")
async def upload_dicom(files: list[UploadFile] = File(...)):
    orthanc = OrthancService()
    results = []
    errors = []
    for f in files:
        try:
            content = await f.read()
            if not content:
                continue
            result = await orthanc.upload_instance(content)
            results.append({"filename": f.filename, "orthanc": result})
        except Exception as e:
            errors.append({"filename": f.filename, "error": str(e)})
    return {
        "uploaded": len(results),
        "failed": len(errors),
        "results": results,
        "errors": errors,
    }


@router.post("/sync")
async def sync_orthanc_to_db(db: Session = Depends(get_db)):
    service = OrthancSyncService(db)
    return await service.sync_all()