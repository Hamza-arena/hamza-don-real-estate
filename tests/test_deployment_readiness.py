import unittest

from backend.app import create_app
from backend.extensions import db


class DeploymentReadinessTests(unittest.TestCase):
    def test_health_and_readiness_do_not_expose_records(self):
        app = create_app({
            "TESTING": True,
            "SECRET_KEY": "deployment-readiness-test-secret",
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
        })
        with app.app_context():
            db.create_all()
        client = app.test_client()
        self.assertEqual(client.get("/healthz").status_code, 200)
        readiness = client.get("/readyz")
        self.assertEqual(readiness.status_code, 200)
        payload = readiness.get_json()
        self.assertEqual(payload["database"], "ok")
        self.assertEqual(payload["mode"], "demo")
        self.assertNotIn("users", payload)
        with app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    def test_production_rejects_default_or_short_secret(self):
        with self.assertRaisesRegex(RuntimeError, "HDRE_SECRET_KEY"):
            create_app({
                "HDRE_ENV": "production",
                "SECRET_KEY": "too-short",
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
                "HDRE_AUTO_CREATE_SCHEMA": False,
            })


if __name__ == "__main__":
    unittest.main()
