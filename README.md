# Hamza Don Real Estate

A new, independently structured real estate project. Its data, models, services, and API are kept in separate modules so each model can be trained and connected to the application on its own.

## Setup

Use Python 3.10 or newer. From the project root, create and activate a virtual environment, then install the project's dependencies:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
flask --app run:app seed-reference-data
```

Set `HDRE_SECRET_KEY` in PowerShell, create a dedicated administrator with `flask --app run:app create-super-admin`, and start the Flask coursework website with `python run.py`. Sign in at `http://127.0.0.1:5000/admin/login`. The optional JSON API can be started with `python run_api.py` and its docs are at `http://127.0.0.1:8000/docs`.

Deployment is not started by this project workflow. The production WSGI entrypoint is `wsgi:app`; deployment preparation, demo-only settings, health checks, schema initialization and the later Gunicorn command are documented in [DEPLOYMENT.md](</D:/Hamza Don real estate/DEPLOYMENT.md>). `/healthz` is a liveness check and `/readyz` checks database connectivity without exposing records.

## Project layout

- `src/hamza_don_real_estate/models/risk/`: risk model code and its dedicated training pipeline.
- `src/hamza_don_real_estate/models/valuation/`: property valuation model code and its dedicated training pipeline.
- `src/hamza_don_real_estate/models/profit/`: profit/return model code and its dedicated training pipeline.
- `src/hamza_don_real_estate/pipelines/`: shared artifact utilities and a reusable recommendation orchestration pipeline; specialist model code stays in its own package.
- `src/hamza_don_real_estate/pipelines/data_quality/`: deterministic real-data validation, quarantine, split, balancing, and audit reporting.
- `src/hamza_don_real_estate/models/recommendation/`: separate ranking logic that combines the risk, valuation, and profit predictions.
- `src/hamza_don_real_estate/data/`: shared data loading and validation code.
- `src/hamza_don_real_estate/services/`: application-facing model coordination and business logic.
- `src/hamza_don_real_estate/api/`: HTTP endpoints; endpoints call services rather than importing training code.
- `frontend/`: separate browser UI that calls the backend recommendation endpoint.
- `backend/`: rubric-facing Flask app, SQLAlchemy schema, server forms, routes, templates, and admin CRUD.
- `backend/db_models.py`: coursework SQLAlchemy schema with 60+ related tables; it is separate from the ML models under `src/hamza_don_real_estate/models/`.
- `backend/templates/`: Flask/Jinja pages with shared template inheritance.
- `configs/`: model and application configuration.
- `data/risk/`, `data/valuation/`, `data/profit/`: isolated input datasets for each model (ignored by Git).
- `artifacts/models/<model>/<version>/`: saved model bundles, kept separate by model and version (ignored by Git).
- `artifacts/reports/`: evaluation outputs (ignored by Git).
- `notebooks/`: exploration only; reusable production logic belongs in `src/`.
- `scripts/`: command-line training and data jobs.

## Model lifecycle

Each of the three model packages owns its feature logic, training entry point, configuration, and input data directory. Train them independently with `python -m hamza_don_real_estate.models.risk.train`, `python -m hamza_don_real_estate.models.valuation.train`, or `python -m hamza_don_real_estate.models.profit.train`. Each pipeline has a fixed model name and writes only under its own `artifacts/models/<model>/<version>/` folder. A trained bundle includes preprocessing and estimator together, plus metadata for its feature schema and training data. The service layer loads a specific model and version through the registry.

Synthetic development bundles for Risk, Valuation, and Profit are trained as separate artifacts. The original `synthetic-v1` bundles and their per-model holdouts are retained locally but ignored by Git. The current `synthetic-v2` bundles and reports are the only model artifacts included for the labeled demo path; their three specialists share the same 600 property IDs in a risk-stratified 80/20 validation holdout. Both versions use simulated data only, are not evidence of real market accuracy, and are not approved for production. The endpoint remains protected until all three models have approved bundles trained on verified real data and a verified listing source is configured.

Create the aligned v2 bundles with `python scripts/train_synthetic_models.py`. Run `python scripts/validate_synthetic_connectivity.py` to check the current v2 bundles; it passes up to 100 bundled examples through normal listing validation, the selected version of all three model loaders, and the recommendation orchestrator, then writes its report into the matching versioned report folder. Set `$env:HDRE_SYNTHETIC_VERSION = "synthetic-v1"` only when you need to check the retained v1 bundles.

For an explicitly labeled local demo in the Flask app or API, set `$env:HDRE_SYNTHETIC_DEMO = "true"` before starting `python run.py` or `python run_api.py`. This selects the bundled synthetic examples and `synthetic-v2` model versions automatically. Clear the flag with `$env:HDRE_SYNTHETIC_DEMO = "false"` to return to the protected real-data mode. Synthetic recommendations are development examples only and must not guide purchase decisions.

To regenerate the clearly marked synthetic starter dataset, run `python scripts/generate_synthetic_dataset.py`. For actual data, drop a CSV into `data/incoming/`, prepare `source_manifest.json` from the example, and run `python scripts/prepare_real_data.py`. See `data/README.md` for schemas, balancing rules, and limitations. The dispatcher routes each detected target to its own refinement pipeline, rejects known synthetic starter files, and does not modify model code.

The rubric-facing website uses Flask routes, Jinja templates, SQLAlchemy CRUD, server validation, flash messages, and session-backed search with PRG. The agent portal is served at `/portal/` and connects authenticated, CSRF-protected listing, lead, viewing, offer, and model-analysis pages to the existing database. Seed lookup rows and provision an agent with `flask --app run:app seed-reference-data` and `flask --app run:app create-agent`, then start `python run.py`. See [backend setup](</D:/Hamza Don real estate/backend/README.md>) and [frontend notes](</D:/Hamza Don real estate/frontend/README.md>).

## Recommendation pipeline

The API endpoint is `POST /recommendations`. It accepts keyword search plus structured location, property type, budget, minimum bedroom, and ranking goal fields. Keywords match city, locality, and property type; use structured fields for price and bedrooms. The pipeline filters listings, loads all three model bundles, scores each property, then returns a ranked list with evidence-based reasons. It skips a property if any model cannot score it and returns a service error if required data or models are unavailable.

Example request:

```json
{
  "query": "DHA Lahore",
  "city": "Lahore",
  "property_type": "house",
  "min_price_pkr": 5000000,
  "max_price_pkr": 30000000,
  "min_bedrooms": 3,
  "goal": "balanced",
  "limit": 5
}
```

Set `HDRE_LISTINGS_CSV` to a CSV of verified current listings. The empty [listings template](</D:/Hamza Don real estate/data/listings/listings_template.csv>) has the required columns: `property_id`, `city`, `locality`, `property_type`, `asking_price_pkr`, `area_sqft`, `bedrooms`, `bathrooms`, `year_built`, `condition`, `floor`, `parking_spaces`, `distance_to_cbd_km`, `has_gas`, `has_electricity`, `has_water`, `legal_status`, `document_completeness_pct`, `flood_zone`, `crime_index_0_100`, `monthly_rent_pkr`, `annual_maintenance_pkr`, and `annual_property_tax_pkr`. Set `HDRE_RISK_MODEL_VERSION`, `HDRE_VALUATION_MODEL_VERSION`, and `HDRE_PROFIT_MODEL_VERSION` if the selected bundle version is not `v1`.

All three model bundles must have matching `metadata.json` with `model_name`, `version`, `feature_names`, `training_data_provenance: "verified_real"`, and `deployment_approved: true`. This guard prevents synthetic starter data from being used to make live recommendations. Until verified listings and approved trained bundles exist, the endpoint returns a clear unavailable response instead of inventing property recommendations. The ranker and pipeline are separate, so they can be reused without changing Risk, Valuation, or Profit model code.
