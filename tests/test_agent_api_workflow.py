import unittest
import os
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from werkzeug.security import generate_password_hash

from backend.app import create_app
from backend.db_models import (
    AgentProfile,
    City,
    ModelVersion,
    Neighborhood,
    PropertyStatus,
    PropertyType,
    ProfitProjection,
    RiskAssessmentRecord,
    Role,
    User,
    UserRole,
    ValuationRecord,
)
from backend.extensions import db


class AgentApiWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "qa-only-secret",
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
            "WTF_CSRF_ENABLED": True,
        })
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()

        agent_role = Role(name="agent", description="QA test agent")
        city = City(name="QA City")
        kind = PropertyType(name="house")
        statuses = [PropertyStatus(name=name) for name in ("available", "under_offer", "sold", "archived")]
        db.session.add_all([agent_role, city, kind, *statuses])
        db.session.flush()
        neighborhood = Neighborhood(name="QA Locality", city_id=city.id)
        self.agent_user = User(email="agent.qa@example.invalid", full_name="QA Agent", password_hash=generate_password_hash("qa-test-password"))
        self.other_user = User(email="other.qa@example.invalid", full_name="Other Agent", password_hash=generate_password_hash("qa-test-password"))
        db.session.add_all([neighborhood, self.agent_user, self.other_user])
        db.session.flush()
        self.agent_profile = AgentProfile(user_id=self.agent_user.id, agency_name="QA Agency")
        self.other_profile = AgentProfile(user_id=self.other_user.id, agency_name="Other Agency")
        db.session.add_all([
            self.agent_profile,
            self.other_profile,
            UserRole(user_id=self.agent_user.id, role_id=agent_role.id),
            UserRole(user_id=self.other_user.id, role_id=agent_role.id),
        ])
        db.session.commit()
        self.city_id = city.id
        self.neighborhood_id = neighborhood.id
        self.type_id = kind.id
        self.client = self.app.test_client()
        # Keep HTTP requests on normal, independent Flask app/request contexts.
        # Holding this setup context open makes Flask-WTF's `g` token cache
        # survive across client requests and does not match production behavior.
        self.context.pop()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    def csrf(self):
        return self.client.get("/api/agent/csrf").get_json()["csrf_token"]

    def post(self, path, payload):
        token = self.csrf()
        with self.client.session_transaction() as session:
            self.assertIn("csrf_token", session.keys())
        return self.client.post(path, json=payload, headers={"X-CSRFToken": token})

    def login_as(self, email):
        response = self.post("/api/agent/login", {"email": email, "password": "qa-test-password"})
        self.assertEqual(response.status_code, 200, response.get_json())

    def test_agent_listing_crm_and_ownership_workflow(self):
        self.assertEqual(self.client.get("/api/agent/listings").status_code, 401)
        self.login_as("agent.qa@example.invalid")
        self.assertTrue(self.client.get("/api/agent/session").get_json()["authenticated"])

        features = {
            "year_built": 2020, "floor": 0, "parking_spaces": 1,
            "distance_to_cbd_km": 8, "has_gas": "yes", "has_electricity": "yes",
            "has_water": "yes", "legal_status": "pending", "document_completeness_pct": 60,
            "flood_zone": "low", "crime_index_0_100": 30, "monthly_rent_pkr": 0,
            "annual_maintenance_pkr": 0, "annual_property_tax_pkr": 0,
        }
        created = self.post("/api/agent/listings", {
            "title": "QA Test Listing", "description": "Isolated test record",
            "city_id": self.city_id, "neighborhood_id": self.neighborhood_id,
            "property_type_id": self.type_id, "asking_price_pkr": 25000000,
            "area_sqft": 1800, "bedrooms": 3, "bathrooms": 2,
            "condition": "good", "model_features": features,
        })
        self.assertEqual(created.status_code, 201, repr({"json": created.get_json(), "body": created.get_data(as_text=True)[:400]}))
        item = created.get_json()["item"]
        property_id, listing_id = item["property_id"], item["listing_id"]
        self.assertEqual(self.client.get("/api/agent/listings").get_json()["items"][0]["title"], "QA Test Listing")

        updated = self.client.patch(
            f"/api/agent/listings/{listing_id}", json={"status": "under_offer"},
            headers={"X-CSRFToken": self.csrf()},
        )
        self.assertEqual(updated.status_code, 200, updated.get_json())
        self.assertEqual(updated.get_json()["item"]["status"], "under_offer")

        inquiry = self.post("/api/agent/inquiries", {"property_id": property_id, "subject": "QA inquiry"})
        self.assertEqual(inquiry.status_code, 201, inquiry.get_json())
        self.assertEqual(self.client.get("/api/agent/inquiries").get_json()["items"][0]["subject"], "QA inquiry")

        scheduled = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
        viewing = self.post("/api/agent/viewings", {"property_id": property_id, "scheduled_at": scheduled})
        self.assertEqual(viewing.status_code, 201, viewing.get_json())
        self.assertEqual(len(self.client.get("/api/agent/viewings").get_json()["items"]), 1)

        offer = self.post("/api/agent/offers", {"property_id": property_id, "amount_pkr": 24500000})
        self.assertEqual(offer.status_code, 201, offer.get_json())
        self.assertEqual(len(self.client.get("/api/agent/offers").get_json()["items"]), 1)

        with patch.dict(os.environ, {"HDRE_SYNTHETIC_DEMO": "false"}):
            disabled_analysis = self.post(f"/api/agent/analyze/{property_id}", {})
        self.assertEqual(disabled_analysis.status_code, 503)
        self.assertIn("disabled", disabled_analysis.get_json()["error"])

        demo_env = {
            "HDRE_SYNTHETIC_DEMO": "true",
            "HDRE_RISK_MODEL_VERSION": "synthetic-v2",
            "HDRE_VALUATION_MODEL_VERSION": "synthetic-v2",
            "HDRE_PROFIT_MODEL_VERSION": "synthetic-v2",
        }
        with patch.dict(os.environ, demo_env):
            analysis = self.post(f"/api/agent/analyze/{property_id}", {})
        self.assertEqual(analysis.status_code, 200, analysis.get_json())
        self.assertEqual(analysis.get_json()["model_versions"], {
            "risk": "synthetic-v2", "valuation": "synthetic-v2", "profit": "synthetic-v2",
        })
        self.assertFalse(analysis.get_json()["production_approved"])
        self.assertIn("Synthetic development demo only", analysis.get_json()["disclaimer"])
        with self.app.app_context():
            self.assertEqual(ValuationRecord.query.count(), 1)
            self.assertEqual(RiskAssessmentRecord.query.count(), 1)
            self.assertEqual(ProfitProjection.query.count(), 1)
            self.assertEqual({row.version for row in ModelVersion.query.all()}, {"synthetic-v2"})

        self.client.post("/api/agent/logout", headers={"X-CSRFToken": self.csrf()})
        self.login_as("other.qa@example.invalid")
        self.assertEqual(self.client.get("/api/agent/listings").get_json()["items"], [])
        forbidden = self.post("/api/agent/inquiries", {"property_id": property_id, "subject": "cross-agent probe"})
        self.assertEqual(forbidden.status_code, 403)


if __name__ == "__main__":
    unittest.main()
