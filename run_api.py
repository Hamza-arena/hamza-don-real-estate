"""Optional FastAPI JSON API runner; the coursework website runs through run.py."""

import sys
from pathlib import Path

import uvicorn

source_dir = str(Path(__file__).resolve().parent / "src")
if source_dir not in sys.path:
    sys.path.insert(0, source_dir)

if __name__ == "__main__":
    uvicorn.run("hamza_don_real_estate.api.app:app", host="127.0.0.1", port=8000)
