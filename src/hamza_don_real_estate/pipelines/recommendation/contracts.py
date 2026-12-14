from typing import Literal

from pydantic import BaseModel, Field, model_validator


class RecommendationRequest(BaseModel):
    query: str = Field(default="", max_length=160, description="Keywords for city, locality, or property type")
    city: str | None = Field(default=None, max_length=80)
    property_type: Literal["apartment", "house", "plot", "commercial"] | None = None
    min_price_pkr: int | None = Field(default=None, gt=0)
    max_price_pkr: int | None = Field(default=None, gt=0)
    min_bedrooms: int | None = Field(default=None, ge=0, le=20)
    goal: Literal["balanced", "low_risk", "high_return", "value", "yield", "safety"] = "balanced"
    price_basis: Literal["asking", "estimated_closing"] = "asking"
    limit: int = Field(default=5, ge=1, le=20)

    @model_validator(mode="after")
    def prices_are_ordered(self):
        if (
            self.min_price_pkr is not None
            and self.max_price_pkr is not None
            and self.min_price_pkr > self.max_price_pkr
        ):
            raise ValueError("min_price_pkr must be less than or equal to max_price_pkr")
        return self


class PropertyRecommendation(BaseModel):
    property_id: str
    city: str
    locality: str
    property_type: str
    asking_price_pkr: int
    predicted_valuation_pkr: int
    predicted_roi_3yr_pct: float
    predicted_risk_level: str
    score: float
    reasons: list[str]
    listing_asking_price_pkr: int | None = None
    predicted_asking_price_pkr: int | None = None
    estimated_closing_price_pkr: float | None = None
    fair_closing_estimate_pkr: float | None = None
    price_basis: str = "asking_price (model) + assumed closing discount"
    closing_assumption: dict | None = None
    fairness: dict | None = None
    profit: dict | None = None
    risk: dict | None = None


class RecommendationResponse(BaseModel):
    answer: str
    recommendations: list[PropertyRecommendation]
    evaluated_count: int
    skipped_count: int
    disclaimer: str
    price_basis: str = "asking_price_model_with_assumed_closing_discount"
    closing_assumption: dict | None = None
    provenance: dict | None = None
