"""Run the normal recommendation pipeline in explicit synthetic demo mode."""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from hamza_don_real_estate.pipelines.recommendation.contracts import RecommendationRequest  # noqa: E402
from hamza_don_real_estate.pipelines.recommendation.listings import CsvListingProvider  # noqa: E402
from hamza_don_real_estate.pipelines.recommendation.orchestrator import RecommendationPipeline  # noqa: E402

MODEL_NAMES = ("risk", "valuation", "profit")
VERSION = os.getenv("HDRE_SYNTHETIC_VERSION", "synthetic-v2")
SMOKE_LIMIT = 100


class BoundedSyntheticProvider(CsvListingProvider):
    """Use the regular CSV validation path while keeping this smoke run quick."""

    def fetch(self, request):
        return super().fetch(request)[:SMOKE_LIMIT]


def main() -> None:
    os.environ["HDRE_SYNTHETIC_DEMO"] = "true"
    os.environ.pop("HDRE_LISTINGS_CSV", None)
    for model_name in MODEL_NAMES:
        os.environ[f"HDRE_{model_name.upper()}_MODEL_VERSION"] = VERSION

    request = RecommendationRequest(city="Lahore", limit=5, goal="balanced")
    response = RecommendationPipeline(listing_provider=BoundedSyntheticProvider()).run(request)
    if not response.recommendations or response.evaluated_count == 0:
        raise RuntimeError("Recommendation pipeline returned no scored synthetic listings")
    if "SYNTHETIC DEVELOPMENT DEMO ONLY" not in response.disclaimer:
        raise RuntimeError("Synthetic demo response is missing its development-only disclosure")

    report = {
        "status": "connected",
        "mode": "synthetic_development_only",
        "production_approved": False,
        "models": {name: {"version": VERSION, "called_for_each_scored_listing": True} for name in MODEL_NAMES},
        "evaluated_count": response.evaluated_count,
        "connectivity_smoke_listing_limit": SMOKE_LIMIT,
        "skipped_count": response.skipped_count,
        "answer": response.answer,
        "recommendations": [item.model_dump() for item in response.recommendations],
        "disclaimer": response.disclaimer,
    }
    report_path = ROOT / "artifacts" / "reports" / VERSION / "connectivity.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = report_path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(report_path)
    print(json.dumps({
        "status": report["status"],
        "production_approved": report["production_approved"],
        "evaluated_count": report["evaluated_count"],
        "skipped_count": report["skipped_count"],
        "answer": report["answer"],
        "top_recommendation": report["recommendations"][0],
        "disclaimer": report["disclaimer"],
        "report_path": str(report_path),
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
