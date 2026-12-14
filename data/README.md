# Synthetic training data

All records were generated locally by `scripts/generate_synthetic_dataset.py` with a fixed seed. They are simulated examples, not scraped listings, verified property facts, official risk assessments, or investment advice. City price and growth coefficients are arbitrary generation settings and must not be presented as market estimates.

The generator creates 3,000 unique property IDs and four CSVs:

- `master_synthetic.csv`: complete synthetic source table.
- `valuation/valuation_train.csv`: valuation features; target is `sale_price_pkr`.
- `risk/risk_train.csv`: risk features; target is `risk_level` (`low` / `high`), balanced 1,500 each.
- `profit/profit_train.csv`: investment features; target is `net_roi_3yr_pct`; its positive and negative values are balanced 1,500 each.

Each CSV has one header row plus 3,000 property rows (3,001 lines total). Property IDs are unique within each file. The same IDs appear across the task-specific files because those files are separate column projections of the master source; do not concatenate the files as if they were extra properties.

## Column notes

- `sale_price_pkr`, `monthly_rent_pkr`, `annual_maintenance_pkr`, `annual_property_tax_pkr`: simulated PKR amounts.
- `area_sqft`, `distance_to_cbd_km`, `year_built`, `bedrooms`, `bathrooms`, `parking_spaces`, `floor`: simulated property attributes.
- `legal_status`, `document_completeness_pct`, `flood_zone`, `crime_index_0_100`, `condition`, and utility fields: simulated risk-related features, not verified real-world assessments.
- `risk_level`: rank-balanced synthetic classification label; use this as the risk target only.
- `net_roi_3yr_pct`: synthetic three-year return scenario, centered to balance positive and negative examples. It is a training target, not a forecast for any real property.

Use only the matching task file and target for each model. Split validation data by property ID, keep target columns out of features, and report clearly that model results trained on synthetic data do not establish accuracy on real listings. Replace or supplement this data with licensed, verified, representative Pakistan property records before production use.

## Real-data refinement pipeline

For normal use, put the real CSV in `data/incoming/` under any filename, copy `source_manifest.example.json` to `source_manifest.json`, and fill in the source reference, `verified_real` attestation, acquisition date (`YYYY-MM-DD`), permitted-use status (`licensed`, `public_open_data`, `consented`, `first_party`, or `other_documented`), and a permission/terms reference. Add any needed column mappings, then run `python scripts/prepare_real_data.py`. The dispatcher requires this metadata before processing any task and records it in each task's quality report and output manifest. It detects `risk_level`, `sale_price_pkr`, and `net_roi_3yr_pct` targets and sends that same file to each applicable model-specific refinement pipeline. No dataset filename or model code needs editing. Its report is `data/incoming/dispatch_report.json`.

### Research leads (not yet approved data sources)

- The State Bank of Pakistan's September 2022 release describes a data-sharing MoU with Zameen.com and says aggregate house-price and rent indices would be available through EasyData. This is a lead for aggregate market context, not permission to copy Zameen listings or a guarantee that current, property-level training rows are downloadable. Confirm the series, update date, geographic coverage, and reuse terms with SBP before ingestion: [SBP press release](https://www.sbp.org.pk/press/2022/Pr-06-Sep-2022.pdf), [SBP EasyData](https://easydata.sbp.org.pk/).
- The Urban Unit's ICT HMIS publishes housing indicators such as transaction prices, rents, and permits with geographic and fiscal-year dimensions. These are aggregate indicators and may be too coarse or dated for individual-property predictions. Inspect each indicator's metadata, source, coverage, and reuse terms before using it: [HMIS data page](https://ict.urbanunit.gov.pk/web_hmis_v3/Data.php).
- Zameen's terms describe intellectual-property rights that include database and data rights. No project-specific scraping permission or public bulk API authorization has been recorded here. Do not scrape or ingest its listings unless an applicable license, API agreement, or written permission explicitly permits the intended collection and use: [Zameen terms](https://www.zameen.com/terms.html).

For a one-off task or a dataset-specific manifest, `scripts/refine_dataset.py --model ... --input ...` remains available. Both entry points write each task's output beneath its own `data/<model>/refined/<source>/<run_id>/` folder and stay separate from all ML model packages.

```powershell
python scripts/refine_dataset.py --model valuation --input "C:/datasets/verified_sales.csv" --source-reference "licensed export" --provenance verified_real --acquisition-date 2026-06-01 --permitted-use-status licensed --permitted-use-reference "license ID or terms URL"
python scripts/refine_dataset.py --model risk --input "C:/datasets/verified_risk.csv" --source-reference "inspection archive" --provenance verified_real --acquisition-date 2026-06-01 --permitted-use-status consented --permitted-use-reference "consent record reference"
python scripts/refine_dataset.py --model profit --input "C:/datasets/verified_returns.csv" --source-reference "audited transactions" --provenance verified_real --acquisition-date 2026-06-01 --permitted-use-status other_documented --permitted-use-reference "documented authorization reference"
```

If source headers differ, pass `--column-map path/to/map.json`. The JSON map uses canonical field names as keys and source CSV headers as values, for example `{"property_id":"listing_ref","sale_price_pkr":"closed_price"}`. The mapping must cover every required task column; the pipeline does not guess ambiguous columns.

The pipeline requires the explicit `verified_real` attestation, rejects the known synthetic starter CSVs, checks required columns and value ranges, normalizes whitespace and a small explicit set of category aliases (such as `Low Risk` → `low` and `1`/`0` → `yes`/`no`), quarantines missing/invalid rows, removes identical duplicate IDs, and quarantines conflicting duplicate IDs. For undeveloped plots only, blank/not-applicable build year, bedroom, bathroom, floor, and parking fields are encoded as `0` (not applicable). Statistical outliers are reported for review and retained; values are never silently clipped or invented. Unknown extra columns are ignored and listed in the report.

It makes a deterministic train/validation split before balancing. Risk training rows are downsampled to equal risk-label counts. Valuation and profit training rows are downsampled to equal city/property-type group counts; groups below the configured minimum are listed in `balance_excluded.csv`. Validation rows keep their natural distribution. No oversampling, synthetic rows, or duplicated rows are created. If the data cannot be balanced without too little coverage, the run is blocked and a report explains why.

Each successful run contains `train.csv`, untouched-distribution `validation.csv`, `refined_all.csv`, `quarantine.csv`, `balance_excluded.csv`, `outliers_for_review.csv`, `quality_report.json`, and a source/output-hash `manifest.json`. Failed balance/split runs write a blocked quality report and do not create ready train/validation outputs. Quarantine files can include source values; keep the ignored `data/` outputs access-controlled.

The provenance and permitted-use fields are operator attestations, not independent verification by code. Confirm source licensing/terms, labels, target definitions, and representativeness before training. Keep the permission reference auditable and do not place personal data or credentials in it. This pipeline reduces schema errors and duplication; it cannot prove property facts or guarantee a model will never hallucinate. No existing Risk, Valuation, Profit, or Recommendation model code is changed by this process.
