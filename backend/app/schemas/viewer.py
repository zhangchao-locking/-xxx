from pydantic import BaseModel


class ViewerLaunchResponse(BaseModel):
    study_instance_uid: str
    viewer_url: str
    bootstrap_url: str