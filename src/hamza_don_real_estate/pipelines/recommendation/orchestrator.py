"""Reusable request-to-recommendation pipeline."""

import logging
from typing import Any, Protocol

from hamza_don_real_estate.models.recommendation.ranker import score_candidate
from hamza_don_real_estate.pipelines.recommendation.contracts import (
    RecommendationRequest,
    RecommendationResponse,
)
from hamza_don_real_estate.pipelines.recommendation.listings import CsvListingProvider
from hamza_don_real_estate.pipelines.recommendation.model_clients import load_model_clients

logger = logging.getLogger(__name__)


class Predictor(Protocol):
    def predict(self, listing: dict[str, Any]) -> Any: ...


class RecommendationUnavailable(RuntimeError):
    pass


class RecommendationPipeline:
    def __init__(self, listing_provider=None, model_loader=load_model_clients):
        self.listing_provider = listing_provider or CsvListingProvider()
        self.model_loader = model_loader

    def run(self, request: RecommendationRequest) -> RecommendationResponse:
        try:
            listings = self.listing_provider.fetch(request)
            if not listings:
                return RecommendationResponse(
                    answer="No listings matched these filters. Try a wider price range, another location, or fewer filters.",
                    recommendations=[], evaluated_count=0, skipped_count=0,
                    disclaimer=(
                        "Synthetic sample listings only; no real property matched."
                        if self.listing_provider.synthetic_demo
                        else "Recommendations require verified listing data and trained model bundles."
                    ),
                )
            models = self.model_loader()
        except Exception as exc:
            raise RecommendationUnavailable(
                "Recommendation service is not ready. Check the listing source and all three model bundles."
            ) from exc

        scored = []
        skipped = 0
        for listing in listings:
            try:
                valuation = models["valuation"].predict(listing)
                risk = models["risk"].predict(listing)
                profit = models["profit"].predict(listing)
                item = score_candidate(
                    listing,
                    predicted_value_pkr=valuation,
                    predicted_risk=risk,
                    predicted_roi_3yr_pct=profit,
                    goal=request.goal,
                )
                item["reasons"] = self._reasons(item, request)
                scored.append(item)
            except Exception:
                # Do not expose internals or rank a property with missing model outputs.
                logger.exception("Skipping unscorable property %s", listing.get("property_id", "unknown"))
                skipped += 1

        if not scored:
            raise RecommendationUnavailable(
                "No listing could be scored by all three models. Check listing columns and model feature schemas."
            )
        scored.sort(key=lambda row: (-row["score"], row["asking_price_pkr"], row["property_id"]))
        top = scored[: request.limit]
        return RecommendationResponse(
            answer=self._answer(top, request),
            recommendations=top,
            evaluated_count=len(scored),
            skipped_count=skipped,
            disclaimer=self._disclaimer(models),
        )

    @staticmethod
    def _disclaimer(models: dict[str, Any]) -> str:
        if any(getattr(model, "synthetic_mode", False) for model in models.values()):
            return (
                "SYNTHETIC DEVELOPMENT DEMO ONLY: listings and model outputs are simulated, "
                "not real properties or investment guidance. Do not use for purchase decisions."
            )
        return (
            "Prices, risk levels, and three-year returns are model estimates, not guarantees. "
            "Verify listing details, documents, and market data independently."
        )

    @staticmethod
    def _reasons(item: dict[str, Any], request: RecommendationRequest) -> list[str]:
        reasons = [f"Predicted risk level: {item['predicted_risk_level']}."]
        delta_pct = (item["predicted_valuation_pkr"] - item["asking_price_pkr"]) / item["asking_price_pkr"] * 100
        reasons.append(f"Predicted valuation is {delta_pct:+.1f}% versus asking price.")
        reasons.append(f"Predicted three-year net return: {item['predicted_roi_3yr_pct']:.1f}%.")
        if request.max_price_pkr is not None:
            reasons.append("Asking price is within your maximum budget.")
        return reasons

    @staticmethod
    def _answer(items: list[dict[str, Any]], request: RecommendationRequest) -> str:
        first = items[0]
        return (
            f"Found {len(items)} matching recommendation(s). Top match: {first['property_type']} "
            f"in {first['locality']}, {first['city']} at PKR {first['asking_price_pkr']:,}; "
            f"risk is {first['predicted_risk_level']} and ranking goal is {request.goal}."
        )
