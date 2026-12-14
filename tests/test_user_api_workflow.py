import unittest
import os
from unittest.mock import patch

from werkzeug.security import generate_password_hash

from backend.app import create_app
from backend.db_models import (
    City,
    ClientProfile,
    Neighborhood,
    Property,
    PropertyStatus,
    PropertyType,
    SavedProperty,
    SavedSearch,
    SearchQuery,
    User,
)
from backend.extensions import db


class UserApiWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "qa-user-secret",
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
            "WTF_CSRF_ENABLED": True,
        })
        with self.app.app_context():
            db.create_all()
            city = City(name="QA User City")
            kind = PropertyType(name="house")
            available = PropertyStatus(name="available")
            archived = PropertyStatus(name="archived")
            db.session.add_all([city, kind, available, archived])
            db.session.flush()
            area = Neighborhood(name="QA User Area", city_id=city.id)
            owner = User(email="client.qa@example.invalid", full_name="QA Client", password_hash=generate_password_hash("qa-user-password"))
            other = User(email="other-client.qa@example.invalid", full_name="Other Client", password_hash=generate_password_hash("qa-user-password"))
            db.session.add_all([area, owner, other])
            db.session.flush()
            db.session.add_all([ClientProfile(user_id=owner.id), ClientProfile(user_id=other.id)])
            self.property = Property(
                public_id="HDRE-QA-USER-1", title="Available QA Home", city_id=city.id,
                neighborhood_id=area.id, property_type_id=kind.id, status_id=available.id,
                asking_price_pkr=25000000, area_sqft=1800, bedrooms=3, bathrooms=2,
                condition="good",
            )
            self.archived_property = Property(
                public_id="HDRE-QA-USER-2", title="Archived QA Home", city_id=city.id,
                neighborhood_id=area.id, property_type_id=kind.id, status_id=archived.id,
                asking_price_pkr=20000000, area_sqft=1500, bedrooms=2, bathrooms=2,
                condition="fair",
            )
            db.session.add_all([self.property, self.archived_property])
            db.session.commit()
        self.client = self.app.test_client()
        self.other_client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    def csrf_post(self, client, path, payload):
        token = client.get("/api/user/csrf").get_json()["csrf_token"]
        return client.post(path, json=payload, headers={"X-CSRFToken": token})

    def login(self, client, email):
        token = client.get("/api/auth/csrf").get_json()["csrf_token"]
        response = client.post(
            "/api/auth/login",
            json={"email": email, "password": "qa-user-password"},
            headers={"X-CSRFToken": token},
        )
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["account_type"], "user")

    def test_saved_searches_properties_and_dashboard_are_user_scoped(self):
        self.assertEqual(self.client.get("/api/user/dashboard").status_code, 401)
        self.login(self.client, "client.qa@example.invalid")
        search = {
            "label": "Three bedroom Lahore homes",
            "query": "DHA",
            "city": "Lahore",
            "property_type": "house",
            "max_price_pkr": 50000000,
            "min_bedrooms": 3,
            "goal": "low_risk",
        }
        created_search = self.csrf_post(self.client, "/api/user/saved-searches", search)
        self.assertEqual(created_search.status_code, 201, created_search.get_json())
        search_id = created_search.get_json()["item"]["id"]
        duplicate_search = self.csrf_post(self.client, "/api/user/saved-searches", search)
        self.assertEqual(duplicate_search.status_code, 200)
        self.assertTrue(duplicate_search.get_json()["duplicate"])
        self.assertEqual(len(self.client.get("/api/user/saved-searches").get_json()["items"]), 1)

        saved_home = self.csrf_post(self.client, "/api/user/saved-properties", {"public_id": "HDRE-QA-USER-1"})
        self.assertEqual(saved_home.status_code, 201, saved_home.get_json())
        duplicate_home = self.csrf_post(self.client, "/api/user/saved-properties", {"public_id": "HDRE-QA-USER-1"})
        self.assertEqual(duplicate_home.status_code, 200)
        self.assertTrue(duplicate_home.get_json()["duplicate"])
        unavailable = self.csrf_post(self.client, "/api/user/saved-properties", {"public_id": "HDRE-QA-USER-2"})
        self.assertEqual(unavailable.status_code, 404)

        dashboard = self.client.get("/api/user/dashboard").get_json()
        self.assertEqual(dashboard["user"]["name"], "QA Client")
        self.assertEqual(dashboard["counts"]["saved_searches"], 1)
        self.assertEqual(dashboard["counts"]["saved_properties"], 1)
        self.assertEqual(dashboard["saved_properties"][0]["public_id"], "HDRE-QA-USER-1")

        self.login(self.other_client, "other-client.qa@example.invalid")
        self.assertEqual(self.other_client.get("/api/user/saved-searches").get_json()["items"], [])
        self.assertEqual(self.other_client.get("/api/user/saved-properties").get_json()["items"], [])
        self.assertEqual(self.other_client.delete(f"/api/user/saved-searches/{search_id}", headers={
            "X-CSRFToken": self.other_client.get("/api/user/csrf").get_json()["csrf_token"],
        }).status_code, 404)
        self.assertEqual(self.other_client.delete("/api/user/saved-properties/HDRE-QA-USER-1", headers={
            "X-CSRFToken": self.other_client.get("/api/user/csrf").get_json()["csrf_token"],
        }).status_code, 404)

    def test_invalid_saved_search_filters_are_rejected_without_rows(self):
        self.login(self.client, "client.qa@example.invalid")
        response = self.csrf_post(self.client, "/api/user/saved-searches", {
            "label": "Invalid budget", "min_price_pkr": 50000000, "max_price_pkr": 10000000,
        })
        self.assertEqual(response.status_code, 400)
        with self.app.app_context():
            self.assertEqual(SavedSearch.query.count(), 0)
            self.assertEqual(SearchQuery.query.count(), 0)
            self.assertEqual(SavedProperty.query.count(), 0)

    def test_live_recommendations_require_login_and_preserve_synthetic_disclosure(self):
        unauthenticated = self.csrf_post(self.client, "/api/user/recommendations", {"city": "Lahore"})
        self.assertEqual(unauthenticated.status_code, 401)
        self.login(self.client, "client.qa@example.invalid")

        class FakeResponse:
            @staticmethod
            def model_dump():
                return {
                    "answer": "Found one synthetic sample.",
                    "recommendations": [{"property_id": "SAMPLE-1"}],
                    "evaluated_count": 1,
                    "skipped_count": 0,
                    "disclaimer": "SYNTHETIC DEVELOPMENT DEMO ONLY",
                }

        with patch(
            "hamza_don_real_estate.pipelines.recommendation.orchestrator.RecommendationPipeline.run",
            return_value=FakeResponse(),
        ):
            response = self.csrf_post(self.client, "/api/user/recommendations", {"city": "Lahore"})
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["provenance"], "synthetic")
        self.assertFalse(response.get_json()["production_approved"])
        self.assertIn("SYNTHETIC DEVELOPMENT DEMO ONLY", response.get_json()["result"]["disclaimer"])

    def test_live_recommendations_fail_closed_without_a_configured_source(self):
        self.login(self.client, "client.qa@example.invalid")
        safe_env = {
            "HDRE_SYNTHETIC_DEMO": "false",
            "HDRE_LISTINGS_CSV": str(self.app.instance_path + "/no-such-qa-listings.csv"),
        }
        with patch.dict(os.environ, safe_env):
            response = self.csrf_post(self.client, "/api/user/recommendations", {"city": "Lahore"})
        self.assertEqual(response.status_code, 503)
        self.assertIn("Verified listings", response.get_json()["error"])


if __name__ == "__main__":
    unittest.main()
