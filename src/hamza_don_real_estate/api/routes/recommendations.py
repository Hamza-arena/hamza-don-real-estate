import logging

from fastapi import APIRouter, HTTPException

from hamza_don_real_estate.pipelines.recommendation.contracts import (
    RecommendationRequest,
    RecommendationResponse,
)
from hamza_don_real_estate.pipelines.recommendation.orchestrator import (
    RecommendationPipeline,
    RecommendationUnavailable,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["recommendations"])
pipeline = RecommendationPipeline()


@router.post("/recommendations", response_model=RecommendationResponse)
def recommend(request: RecommendationRequest) -> RecommendationResponse:
    try:
        return pipeline.run(request)
    except RecommendationUnavailable as exc:
        logger.warning("Recommendation unavailable: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
