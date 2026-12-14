# Hamza Don Real Estate landing page

The landing page follows the supplied dark green and warm gold reference: responsive navigation, Lahore hero image, property search, feature strip, four journey steps, and featured listings. The four cards and their prices are sample entries. Search filters those local demo cards by keyword, type, and city; it does not call the recommendation API yet. The demo tab buttons, favorites, mobile menu, and demo dialog are interactive.

`login.html` contains the split-screen sign-in page. Its right-side carousel has three local-image slides and rotates every 10 seconds; arrows and dots allow manual navigation. The form submits through the CSRF-protected Flask authentication API and directs active super-admin, agent, and client accounts to their respective workspaces. Password resets remain administrator-managed.

`user-dashboard.html` is the property-seeker dashboard. Signed-in client accounts load saved-property and saved-search counts and rows from the database; profile-match score and view history are marked unavailable until their data is collected. `user-search.html` keeps its eight-card catalogue as a labeled local preview. Saving a search and removing account-saved items use the authenticated, CSRF-protected `/api/user` API. Sample-card hearts explain that demo cards cannot be saved as account listings. "Get live matches" invokes the shared recommendation pipeline; it returns an unavailable response until a configured listing CSV and all approved model bundles are available. Synthetic demo outputs remain labeled and unapproved. Only accounts with an active client profile can use these endpoints. The agent workspace has dedicated `agent-listings.html`, `agent-leads.html`, `agent-viewings.html`, `agent-deals.html`, and `agent-ai-tools.html` feature pages. These use authenticated Flask API routes and the existing SQLAlchemy tables; the agent overview loads its inventory, CRM records, activity counts, and schedule from the database. Charts marked SAMPLE remain illustrative. The login page links to both portal areas.

The additional user portal feature pages are `property-insights.html` (dummy photo gallery, valuation, investment, and risk panels), `offers-payments.html` (sample offers, document checklist, and payment schedule), and `viewings-saved.html` (December 2026 sample calendar, agents, viewings, and saved-home comparison). They intentionally do not copy the premium PDF's first dashboard page. All house/property photo placeholders on these pages are filled with local dummy images. Sample AI prices/labels are not real model predictions; the production gate remains closed for synthetic-v2.

`admin-portal.html` adapts the supplied admin-portal reference into seven sections: platform overview, user and role management, property review, model monitoring, dataset management, agent workload, and system logs/settings. It uses the same green, mint and gold palette as the user and agent dashboards. Model metrics come from the project's shared-holdout synthetic-v2 report and local connectivity smoke; invented operational records are labeled as sample data. The portal's table filters, section navigation, upload filename preview and settings switches run only in the browser. Connect admin actions to the protected Flask admin routes before using them on actual records.

Images are kept locally in `assets/`. The hero uses a crop from the supplied design reference; the property card photos are local copies of Unsplash images. Replace the sample text, cities, and prices with verified listing data before presenting the cards as real properties.

## Run locally

For the connected agent portal, start Flask from the project root:

```powershell
flask --app run:app seed-reference-data
flask --app run:app create-agent
python run.py
```

Open `http://127.0.0.1:5000/portal/`. Serving through Flask keeps cookie sessions and CSRF-protected writes same-origin. Listing features, inquiries, viewings, and offers are saved and read back from the database. AI analysis uses the shared recommendation pipeline; synthetic model runs are opt-in and labeled development-only. The landing page, insight panels, offers, viewings, and calendar remain sample entries. User search preview filters local demo cards; saving account preferences is connected to the database, but real recommendation availability depends on the configured verified source and model deployment gate.
