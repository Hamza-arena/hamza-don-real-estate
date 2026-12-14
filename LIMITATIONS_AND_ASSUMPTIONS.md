# Limitations and assumptions

The supplied source is a historical listing export containing asking prices, not completed transaction prices. Estimated closing price is an explicit configurable assumption (default 30% below asking), not a verified closing price and never a learned target. Risk and rental yield are rule-based assumptions and report insufficient data instead of guessing. Current tax and fee rates must be verified. Planned calibration sources are Punjab Urban Unit HMIS aggregates and a dealer survey of closed deals.

PowerShell local run:

```powershell
$env:HDRE_LISTINGS_CSV = "data/listings/demo_listings.csv"
$env:HDRE_VALUATION_MODEL_VERSION = "champion-balanced-real-property-20261215"
python run.py
```
