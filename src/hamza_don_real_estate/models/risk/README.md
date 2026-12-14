# Risk model

This package owns risk features, training, evaluation, and inference. Its dataset is `data/risk/risk_train.csv`, with `risk_level` as the target. Its versioned model bundles go under `artifacts/models/risk/`. The isolated training entry point is `python -m hamza_don_real_estate.models.risk.train` (training logic is still to be implemented).
