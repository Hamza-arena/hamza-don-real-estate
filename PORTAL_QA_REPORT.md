# Portal QA report — user/client view

Audit date: 2026-12-15. The Flask portal was reachable at `http://127.0.0.1:5000/portal/`; FastAPI was reachable at `http://127.0.0.1:8000`.

## Executive result

The live valuation form works end-to-end: `property-insights.html` submits to `POST /predict` and returns a price from `champion-balanced-real-property-20261215`. The rest of the portal is mostly a UI preview or authenticated workflow. It must not present sample values as live data.

## Client/user portal

| Page / feature | User result | Issue to fix |
|---|---|---|
| `index.html` landing/search | Loads; featured cards and search are local demo cards | Search does not query the real listing dataset; prices and “accuracy” figures are sample content. |
| `login.html` | Loads and validates the form | The local database currently has no `client_profiles` or `agent_profiles`, so a normal user/agent cannot complete a real portal login until seed/provisioning is run. |
| `user-dashboard.html` | Page loads, then client API requires login | Saved properties/searches are real API-backed only after a client profile exists. Profile match and recently viewed are explicitly unavailable. |
| `user-search.html` filters | City/type/budget/bedroom/sort and natural-language preview work on eight local cards | It is not live search. “Get live matches” requires client authentication and the recommendation pipeline; current Risk/Profit specialist bundles are not approved, so it returns unavailable. Sample-card hearts cannot save anything. |
| `property-insights.html` live valuation | Live form works; API/CORS verified | Listing facts, photos, nearby places, agent, offer range, investment and risk panels remain sample/synthetic. Save, Make offer, Call and Book viewing are toast-only. |
| `offers-payments.html` | Tabs/filters are visual | Offers, documents, payments and upload controls do not write to the database. |
| `viewings-saved.html` | Calendar day selection is visual | Dates are fixed December 2026 samples; directions, calls, booking, agents and comparisons are not connected. |

## Agent portal

| Page / feature | User result | Issue to fix |
|---|---|---|
| `agent-login.html` | Login form calls `/api/agent/login` with CSRF | No local agent profile currently exists; provision an agent account before testing the workflow. |
| `agent-dashboard.html` | Authenticated API-backed dashboard code exists | Requires agent session; empty database means no real listings, leads or viewings until records are created. |
| `agent-listings.html` | Create/list/update-status workflow is wired to `/api/agent/listings` | Requires agent login and seeded city/neighborhood/type rows; image choices are restricted to bundled assets. |
| `agent-leads.html` | Inquiry list/create/status workflow is wired | Requires agent-owned listings and client IDs; no client profiles currently exist. |
| `agent-viewings.html` | Viewing list/create/status workflow is wired | Requires agent-owned listing and client; no calendar/map notification integration. |
| `agent-deals.html` | Offer list/create/status workflow is wired | Requires real client/listing records; payment/contract execution is not implemented. |
| `agent-ai-tools.html` | Calls `/api/agent/analyze/<property_id>` | Combined valuation/risk/profit analysis cannot be production-complete while Risk/Profit bundles are synthetic/unapproved; valuation alone is live. |

## Admin portal

| Page / feature | User result | Issue to fix |
|---|---|---|
| `admin-portal.html` access | Unauthenticated request correctly redirects to `/admin/login` | Good gate; admin session is required. |
| Overview, users, property review, agent performance, logs | UI navigation/search/filter works locally | All displayed counts, users, listings, logs and charts are hard-coded demo rows; no database reads. |
| User/property actions | Buttons show preview toasts | Invite/manage/review/add actions do not call admin CRUD routes. |
| Data management | File chooser only shows filename | No upload, profiling, balancing or sync occurs from the UI. |
| Settings/notifications/export | Visual controls/toasts only | Nothing is persisted; email alerts, backups, export and settings backend are not connected. |

## Runtime checks

- All 15 frontend HTML pages returned HTTP 200 from Flask.
- Unauthenticated `/api/user/dashboard`, `/api/agent/session`, and `/api/agent/overview` correctly return 401.
- `/readyz` returns database `ok`; `/healthz` returns `ok`.
- `POST /predict` returns HTTP 200 with the approved champion model.
- All frontend JavaScript files pass `node --check`.

## Fix order for the next agent

1. Seed/provision a client account and an agent account so authenticated workflows can be tested.
2. Replace the local user-search cards with a read-only API backed by the verified listing export.
3. Connect user saved listings, offers, documents, payments, viewings and agent contact actions to authenticated backend routes.
4. Connect admin tables and actions to protected admin APIs; remove hard-coded sample KPIs.
5. Keep Risk/Profit marked unavailable until separately trained real-data bundles are approved; do not label synthetic outputs as live.
