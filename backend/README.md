# Flask backend and server-rendered frontend

Flask assignment code lives in this `backend/` package. The ML packages stay in `src/hamza_don_real_estate/models/` and are consumed through the existing recommendation orchestration layer; no specialist model files are edited by the Flask website.

```mermaid
flowchart LR
    A[Flask/Jinja search form] --> B[Flask route]
    B --> C[Validate form and save search]
    C --> D[Filter verified listings]
    D --> E[Risk model]
    D --> F[Valuation model]
    D --> G[Profit model]
    E --> H[Recommendation ranker]
    F --> H
    G --> H
    H --> I[Grounded response and reasons]
    I --> J[Jinja results page]
    J --> A
```

`backend/routes.py` contains the Flask blueprint views. `backend/forms.py` validates listing and search forms on the server. `backend/templates/` uses a shared Jinja base template. `backend/db_models.py` defines 62 SQLAlchemy tables connected by foreign keys. Property listings have create, read, update, and delete routes. A protected generic admin area provides CRUD forms for every mapped table; relationships and database constraints are enforced when records are saved or deleted.

The recommendation page uses Post-Redirect-Get: it validates the submitted search, saves it, stores its ID in the signed Flask session, redirects, and renders model output on the GET request. Flash messages report successful writes and recoverable errors. Forms use CSRF tokens. Super-admin login checks the account password hash and `super_admin` role; session cookies are HTTP-only and SameSite=Lax.

The recommendation view validates search fields, reads only the configured listing source, loads all three approved model bundles, and ranks a listing only when all three predictions are valid. Missing data, model artifacts, or incompatible features produce a controlled unavailable message; individual unscorable listings are skipped and counted. The Flask layer does not edit specialist model code.

## Backend configuration

`backend/.env.example` is a reference; Python does not load it automatically. Export values in your shell or environment manager. Set `HDRE_SECRET_KEY` and provision a dedicated super-admin using `flask --app run:app create-super-admin` before using protected admin routes. The listing source must be verified real data, not the synthetic training CSV. Model bundle versions default to `v1`. `HDRE_CORS_ORIGINS` applies only to the optional FastAPI JSON API.

Install from the project root with `python -m pip install -r requirements.txt` and `python -m pip install -e .`. The application creates missing tables on startup. Seed the city, area, property type, and status lookup rows once with `flask --app run:app seed-reference-data`. Start the coursework website from the project root using `python run.py`; it opens at `http://127.0.0.1:5000`.

For a later deployment, use `wsgi:app` behind Gunicorn and set `HDRE_ENV=production`, a strong `HDRE_SECRET_KEY`, `HDRE_AUTO_CREATE_SCHEMA=false`, and HTTPS cookie/proxy settings as described in the root [deployment runbook](</D:/Hamza Don real estate/DEPLOYMENT.md>). The local `run.py` server refuses to start in production mode so the development server is not used accidentally.

PowerShell environment setup example:

```powershell
$env:HDRE_SECRET_KEY = "your-long-random-secret"
flask --app run:app seed-reference-data
flask --app run:app create-super-admin
python run.py
```

The 62 table names and relationship groups are listed in [SCHEMA.md](SCHEMA.md). The optional FastAPI JSON API runs separately with `python run_api.py` on port 8000.

## Agent portal wiring

The browser portal is served by Flask under `/portal/`, keeping cookie sessions and CSRF-protected writes on the same origin. `backend/agent_api.py` exposes owner-scoped routes under `/api/agent` for listings, inquiries/messages, viewings, offers, overview counts, and combined model analysis. Listing writes save the property, agent listing, price/status history, optional local image, and all 14 model feature values. Inquiry, calendar, and offer routes check that the signed-in agent owns the selected listing.

Seed lookup rows with `flask --app run:app seed-reference-data`, then provision an account with `flask --app run:app create-agent`. The frontend refreshes its CSRF token after login and reloads saved rows after successful writes. Specialist model code remains in its own `src/hamza_don_real_estate/models/` packages. AI tools call the shared recommendation orchestrator and store valuation, risk, profit, and model-run history. Synthetic analysis is development-only (`HDRE_SYNTHETIC_DEMO=true`) and the response is marked synthetic and unapproved.

## Client portal wiring

`backend/user_api.py` provides authenticated, CSRF-protected `/api/user` endpoints for account dashboard counts, saved searches, saved available listings, and recommendation requests. Each query and mutation is scoped to the signed-in active user with a `ClientProfile`. The browser preview catalogue is not the recommendation source. Live recommendations call the same shared pipeline as the other application surfaces and fail closed with HTTP 503 if verified listing data or approved model bundles are missing. Synthetic output carries an explicit synthetic provenance and is never marked production-approved. User accounts must already exist and have an active client profile; this API does not create accounts.
