# Valuation model

This package owns valuation features, training, evaluation, and inference. Its dataset is `data/valuation/valuation_train.csv`, with `sale_price_pkr` as the target. Its versioned model bundles go under `artifacts/models/valuation/`. The isolated training entry point is `python -m hamza_don_real_estate.models.valuation.train` (training logic is still to be implemented).
