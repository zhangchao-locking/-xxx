from fastapi import APIRouter, Request, Response

from app.services.orthanc_service import OrthancService

router = APIRouter(prefix="/api/dicom-web/proxy", tags=["dicom-web-proxy"])


def _cors_headers() -> dict:
    return {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, OPTIONS",
        "Access-Control-Allow-Headers": "*",
    }


def _forward_headers(request: Request) -> dict:
    skip = {"host", "connection", "content-length"}
    return {
        k: v
        for k, v in request.headers.items()
        if k.lower() not in skip
    }


@router.api_route("/{path:path}", methods=["GET", "OPTIONS"])
async def dicom_web_proxy(path: str, request: Request):
    if request.method == "OPTIONS":
        return Response(status_code=204, headers=_cors_headers())

    orthanc_path = f"dicom-web/{path}"
    params = dict(request.query_params)

    orthanc = OrthancService()
    upstream = await orthanc.proxy_request(
        "GET",
        orthanc_path,
        params=params or None,
        headers=_forward_headers(request),
    )

    headers = dict(upstream.headers)
    headers.update(_cors_headers())
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        headers=headers,
        media_type=upstream.headers.get("content-type"),
    )