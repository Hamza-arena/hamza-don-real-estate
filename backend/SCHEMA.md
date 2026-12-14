# Database schema for the Flask rubric

The schema currently declares **62 SQLAlchemy tables**, exceeding the rubric's minimum of 40. Each table belongs to a real estate workflow and is linked to related users, properties, searches, model runs, transactions, or lookup tables through foreign keys. They are separate from the ML estimators and training packages.

| Group | Tables |
|---|---|
| Accounts and access | `users`, `roles`, `user_roles`, `agent_profiles`, `client_profiles`, `user_consents`, `notifications`, `api_access_logs` |
| Geography and inventory | `cities`, `neighborhoods`, `property_types`, `property_statuses`, `properties`, `addresses`, `property_features`, `amenities`, `property_amenities`, `property_images`, `listings`, `listing_status_history`, `price_history`, `neighborhood_amenities`, `utility_records` |
| Model evidence | `valuation_records`, `risk_assessment_records`, `profit_projections`, `model_versions`, `model_runs`, `model_feedback`, `data_sources`, `market_metrics`, `currency_rates` |
| Search and recommendations | `search_queries`, `saved_searches`, `saved_properties`, `recommendation_records`, `recommendation_items`, `lead_events` |
| Customer and transaction workflow | `inquiries`, `inquiry_messages`, `viewings`, `offers`, `transactions`, `payments`, `contracts`, `transaction_parties`, `agent_assignments`, `reviews` |
| Documents and property checks | `document_types`, `documents`, `property_documents`, `inspections`, `inspection_findings`, `verification_records`, `ownership_records`, `tax_records` |
| Property services | `maintenance_requests`, `mortgage_quotes`, `service_providers`, `service_categories`, `service_requests`, `audit_logs` |

The web UI has full property-listing CRUD routes and a protected generic CRUD interface for every mapped table. Foreign-key selects are populated from existing records; non-null, unique, and referential constraints are enforced by SQLAlchemy and SQLite. A delete is refused with a flash message when a restrictive relationship prevents it.
