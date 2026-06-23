import os


def get_settings():
    class Settings:
        service_port = int(os.getenv("SERVICE_PORT", "8015"))
        enable_pyradiomics = os.getenv("ENABLE_PYRADIOMICS", "false").lower() == "true"

    return Settings()
