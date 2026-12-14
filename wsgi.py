"""Production WSGI entrypoint.

The application is intentionally not started here. A process manager or WSGI
server (for example Gunicorn) owns the listening socket in deployment.
"""

from backend.app import create_app

app = create_app()
