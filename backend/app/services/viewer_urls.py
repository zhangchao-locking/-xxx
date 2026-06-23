from urllib.parse import urlencode

from app.core.config import get_settings


def build_viewer_launch_url(study_instance_uid: str) -> str:
    settings = get_settings()
    bootstrap_url = f"{settings.api_public_url.rstrip('/')}/api/viewer/bootstrap"
    params = urlencode(
        {
            "url": bootstrap_url,
            "StudyInstanceUIDs": study_instance_uid,
        }
    )
    return f"{settings.ohif_viewer_base_url.rstrip('/')}/viewer?{params}"


def build_bootstrap_config() -> dict:
    """OHIF v3 ?url= bootstrap: must use dataSources + defaultDataSourceName (not v2 servers.dicomWeb)."""
    settings = get_settings()
    api = settings.api_public_url.rstrip("/")
    source_name = "medimg"
    dicomweb = {
        "friendlyName": "MedImg Proxy",
        "name": source_name,
        "wadoUriRoot": f"{api}/api/wado/proxy",
        "qidoRoot": f"{api}/api/dicom-web/proxy",
        "wadoRoot": f"{api}/api/dicom-web/proxy",
        "qidoSupportsIncludeField": True,
        "supportsReject": False,
        "imageRendering": "wadors",
        "thumbnailRendering": "wadors",
        "enableStudyLazyLoad": True,
        "supportsFuzzyMatching": False,
        "supportsWildcard": True,
        "staticWado": True,
        "singlepart": "bulkdata,video",
        "bulkDataURI": {"enabled": True, "relativeResolution": "studies"},
        "omitQuotationForMultipartRequest": True,
    }
    return {
        "defaultDataSourceName": source_name,
        "dataSources": [
            {
                "namespace": "@ohif/extension-default.dataSourcesModule.dicomweb",
                "sourceName": source_name,
                "configuration": dicomweb,
            }
        ],
    }