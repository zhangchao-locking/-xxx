from fastapi import FastAPI

from app.api.routes import router

app = FastAPI(title="Medical Imaging Feature Service", version="0.1.0")
app.include_router(router)
