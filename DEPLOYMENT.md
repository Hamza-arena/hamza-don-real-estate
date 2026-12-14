# Deployment readiness (demo-only)

This project is prepared for a later deployment, but deployment is intentionally not started by this repository workflow. The current application remains a demo environment: browser catalogue entries, CSVs and the checked-in `synthetic-v2` model bundles/reports are labeled sample/synthetic, and the recommendation production gate remains closed. No real customer or listing data belongs in this repository.

## Local demo

```powershell
$env:HDRE_ENV = "development"
$env:HDRE_DEMO_MODE = "true"
$env:HDRE_AUTO_CREATE_SCHEMA = "true"
python run.py
```

Health checks:

- `GET /healthz` confirms the process is serving requests.
- `GET /readyz` checks database connectivity and reports `mode: demo` without exposing records.

## Prepare a deployment later

Use a managed relational database for real deployment and keep the database URL in the hosting provider's secret store. Set a random `HDRE_SECRET_KEY` with at least 32 characters, `HDRE_ENV=production`, `HDRE_DEMO_MODE=true` while the product is demo-only, `HDRE_AUTO_CREATE_SCHEMA=false`, and `HDRE_TRUST_PROXY=true` only when the reverse proxy is configured and trusted. Run schema setup explicitly before starting the web process:

```bash
flask --app wsgi:app init-db
flask --app wsgi:app seed-reference-data
gunicorn --bind 0.0.0.0:8000 --workers 2 --threads 4 --timeout 60 wsgi:app
```

Do not set `HDRE_LISTINGS_CSV` to a scraped or unlicensed source. Keep `HDRE_SYNTHETIC_DEMO=false` for the normal protected mode unless you are deliberately demonstrating the clearly labeled synthetic workflow. Real recommendations require a provenance-documented listing source and independently approved real-data bundles for Risk, Valuation, and Profit; no deployment setting bypasses that gate.

Before starting deployment, verify `/healthz`, `/readyz`, login/logout for all roles, CSRF-protected writes, database backups, HTTPS termination, allowed origins, log redaction, and a rollback plan. This file documents the runbook only; it does not publish or deploy the service.

## Valuation model review gate

The supplied `Property.csv.zip` is a listing export. The valuation trainer records its source hash and produces an asking-price model with `deployment_approved: false`. Review the cleaning report, license/terms, random and geographic metrics, small-price MAPE behavior, and the asking-versus-transaction limitation before approving a bundle. Approval is a deliberate metadata change by the model owner; staging can exercise the API, but no staging flag can turn an unapproved or synthetic model into a production model.
