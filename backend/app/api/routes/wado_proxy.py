from fastapi import APIRouter, Request, Response

from app.services.orthanc_service import OrthancService

router = APIRouter(prefix="/api/wado", tags=["wado-proxy"])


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


@router.api_route("/proxy", methods=["GET", "OPTIONS"])
async def wado_proxy(request: Request):
    if request.method == "OPTIONS":
        return Response(status_code=204, headers=_cors_headers())

    orthanc_path = "wado"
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