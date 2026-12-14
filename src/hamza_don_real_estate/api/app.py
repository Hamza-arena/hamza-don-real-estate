import os
import json
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from hamza_don_real_estate.api.routes.recommendations import router as recommendations_router
from hamza_don_real_estate.models.valuation.real_data import canonical_inputs
from hamza_don_real_estate.services.closing_assumption import current_assumption

app = FastAPI(title="Hamza Don Real Estate", version="0.1.0")
cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "HDRE_CORS_ORIGINS",
        "http://127.0.0.1:5000,http://localhost:5000,http://127.0.0.1:5500,http://localhost:5500",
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


class ValuationRequest(BaseModel):
    city: str
    location: str
    province_name: str | None = None
    property_type: str
    area_sqft: float = Field(gt=0)
    bedrooms: float | None = Field(default=None, ge=0)
    bathrooms: float | None = Field(default=None, ge=0)
    latitude: float = Field(ge=23, le=38)
    longitude: float = Field(ge=60, le=78)
    date_year: float | None = Field(default=None, ge=1900, le=2200)
    date_month: float | None = Field(default=None, ge=1, le=12)


@lru_cache(maxsize=4)
def _load_approved_model(version: str):
    root = Path(__file__).resolve().parents[3] / "artifacts" / "models"
    metadata_path = root / "valuation" / version / "metadata.json"
    if not metadata_path.is_file():
        raise RuntimeError("valuation metadata is missing")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if metadata.get("training_data_provenance") != "verified_real" or metadata.get("deployment_approved") is not True:
        raise RuntimeError("valuation model is not approved for serving")
    import joblib
    return joblib.load(root / "valuation" / version / "model.joblib"), metadata


@app.post("/predict")
def predict_valuation(request: ValuationRequest) -> dict:
    """Predict only from an approved, verified-real valuation bundle."""
    version = os.getenv("HDRE_VALUATION_MODEL_VERSION", "champion-balanced-real-property-20261215")
    try:
        model, metadata = _load_approved_model(version)
        import pandas as pd
        frame = pd.DataFrame([canonical_inputs(request.model_dump())])
        prediction = float(model.predict(frame)[0])
        if metadata.get("output_transform") == "log1p":
            import numpy as np
            prediction = float(np.expm1(prediction))
        assumption = current_assumption()
        return {
            "predicted_asking_price_pkr": max(0, round(prediction, 2)),
            "estimated_closing_price_pkr": assumption.closing_price(prediction, request.city, request.property_type),
            "closing_assumption": assumption.as_dict(),
            "price_basis": "asking_price (model) + assumed closing discount",
            "model_version": version,
            "target": metadata.get("target_semantics", "listing asking price, not completed transaction price"),
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Valuation model is unavailable") from exc


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "service": "hamza-don-real-estate-api"}
