import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from hamza_don_real_estate.api.routes.recommendations import router as recommendations_router

app = FastAPI(title="Hamza Don Real Estate", version="0.1.0")
cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "HDRE_CORS_ORIGINS",
        "http://127.0.0.1:5500,http://localhost:5500",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
app.include_router(recommendations_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
