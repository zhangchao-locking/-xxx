import httpx

from app.core.config import get_settings


class OrthancService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.base_url = self.settings.orthanc_url.rstrip("/")
        self.auth = (self.settings.orthanc_username, self.settings.orthanc_password)

    async def upload_instance(self, content: bytes) -> dict:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self.base_url}/instances",
                content=content,
                auth=self.auth,
                headers={"Content-Type": "application/dicom"},
            )
            response.raise_for_status()
            return response.json()

    async def list_studies(self) -> list[str]:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(f"{self.base_url}/studies", auth=self.auth)
            response.raise_for_status()
            return response.json()

    async def get_study(self, orthanc_study_id: str) -> dict:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(
                f"{self.base_url}/studies/{orthanc_study_id}",
                auth=self.auth,
            )
            response.raise_for_status()
            return response.json()

    async def get_series(self, orthanc_series_id: str) -> dict:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(
                f"{self.base_url}/series/{orthanc_series_id}",
                auth=self.auth,
            )
            response.raise_for_status()
            return response.json()

    async def proxy_request(
        self,
        method: str,
        path: str,
        *,
        params: dict | None = None,
        headers: dict | None = None,
        content: bytes | None = None,
    ) -> httpx.Response:
        url = f"{self.base_url}/{path.lstrip('/')}"
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.request(
                method,
                url,
                params=params,
                headers=headers,
                content=content,
                auth=self.auth,
            )
            return response