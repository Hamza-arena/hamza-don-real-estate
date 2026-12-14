# Recommendation engine

The ranker combines outputs from the separate Risk, Valuation, and Profit bundles. It does not edit or retrain those models. Its goal weights are `balanced`, `low_risk`, and `high_return`; it returns a score and reasons tied to the three model outputs.

The reusable request pipeline is in `pipelines/recommendation/`. Replace its CSV listing provider with a database provider later without changing the specialist models. See the repository README for request fields, listing schema, and required model metadata.
