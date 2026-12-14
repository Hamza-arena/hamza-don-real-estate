import unittest

from werkzeug.security import generate_password_hash

from backend.app import create_app
from backend.db_models import AgentProfile, ClientProfile, Role, User, UserRole
from backend.extensions import db


class RoleAuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SECRET_KEY": "qa-auth-secret",
            "SQLALCHEMY_DATABASE_URI": "sqlite://",
            "WTF_CSRF_ENABLED": True,
        })
        with self.app.app_context():
            db.create_all()
            roles = {name: Role(name=name) for name in ("super_admin", "agent")}
            db.session.add_all(roles.values())
            users = {
                kind: User(
                    email=f"{kind}.qa@example.invalid",
                    full_name=f"QA {kind}",
                    password_hash=generate_password_hash("qa-auth-password"),
                )
                for kind in ("admin", "agent", "user")
            }
            db.session.add_all(users.values())
            db.session.flush()
            db.session.add(UserRole(user_id=users["admin"].id, role_id=roles["super_admin"].id))
            db.session.add(UserRole(user_id=users["agent"].id, role_id=roles["agent"].id))
            db.session.add(AgentProfile(user_id=users["agent"].id, agency_name="QA Agency"))
            db.session.add(ClientProfile(user_id=users["user"].id))
            db.session.commit()
        self.clients = {kind: self.app.test_client() for kind in ("admin", "agent", "user")}

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.engine.dispose()

    def test_each_role_gets_its_own_authenticated_session(self):
        expected = {"admin": "super_admin", "agent": "agent", "user": "user"}
        for kind, account_type in expected.items():
            client = self.clients[kind]
            token = client.get("/api/auth/csrf").get_json()["csrf_token"]
            response = client.post(
                "/api/auth/login",
                json={"email": f"{kind}.qa@example.invalid", "password": "qa-auth-password"},
                headers={"X-CSRFToken": token},
            )
            self.assertEqual(response.status_code, 200, response.get_json())
            self.assertEqual(response.get_json()["account_type"], account_type)
            expected_redirect = {
                "super_admin": "/portal/admin-portal.html",
                "agent": "/portal/agent-dashboard.html",
                "user": "/portal/user-dashboard.html",
            }[account_type]
            self.assertEqual(response.get_json()["redirect_url"], expected_redirect)
            session = client.get("/api/auth/session").get_json()
            self.assertTrue(session["authenticated"])
            self.assertEqual(session["account_type"], account_type)
            if kind == "admin":
                self.assertEqual(client.get("/admin").status_code, 200)
            else:
                self.assertEqual(client.get("/admin").status_code, 302)

    def test_common_logout_clears_each_role_session(self):
        for kind in ("admin", "agent", "user"):
            client = self.clients[kind]
            token = client.get("/api/auth/csrf").get_json()["csrf_token"]
            login = client.post(
                "/api/auth/login",
                json={"email": f"{kind}.qa@example.invalid", "password": "qa-auth-password"},
                headers={"X-CSRFToken": token},
            )
            self.assertEqual(login.status_code, 200, login.get_json())
            logout_token = client.get("/api/auth/csrf").get_json()["csrf_token"]
            logout = client.post("/api/auth/logout", json={}, headers={"X-CSRFToken": logout_token})
            self.assertEqual(logout.status_code, 200, logout.get_json())
            self.assertFalse(client.get("/api/auth/session").get_json()["authenticated"])

    def test_invalid_login_does_not_create_an_authenticated_session(self):
        client = self.clients["admin"]
        token = client.get("/api/auth/csrf").get_json()["csrf_token"]
        response = client.post(
            "/api/auth/login",
            json={"email": "admin.qa@example.invalid", "password": "incorrect-password"},
            headers={"X-CSRFToken": token},
        )
        self.assertEqual(response.status_code, 401)
        self.assertFalse(client.get("/api/auth/session").get_json()["authenticated"])


if __name__ == "__main__":
    unittest.main()
