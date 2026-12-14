"""Run the Flask rubric application from the project root."""

import os

from backend.app import create_app

app = create_app()

if __name__ == "__main__":
    if os.getenv("HDRE_ENV", "development").strip().lower() == "production":
        raise SystemExit("Production mode requires a WSGI server. Run: gunicorn --bind 0.0.0.0:8000 wsgi:app")
    app.run(
        host=os.getenv("HDRE_HOST", "127.0.0.1"),
        port=int(os.getenv("HDRE_PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "false").lower() == "true",
    )
