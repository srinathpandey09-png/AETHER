import os
import tempfile
import unittest

_DB_FD, _DB_PATH = tempfile.mkstemp(suffix=".sqlite")
os.close(_DB_FD)
os.environ["SECRET_KEY"] = "test-only-secret-key-never-use-in-production"
os.environ["DATABASE_URL"] = "sqlite:///" + _DB_PATH.replace("\\", "/")
os.environ.pop("ADMIN_USERNAME", None)
os.environ.pop("ADMIN_EMAIL", None)
os.environ.pop("ADMIN_PASSWORD", None)

from app import app as flask_app, db, User, AuditLog

class AetherSmokeTests(unittest.TestCase):
    def setUp(self):
        flask_app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
        with flask_app.app_context():
            db.drop_all()
            db.create_all()
        self.client = flask_app.test_client()

    def register_user(self):
        return self.client.post("/register", data={
            "username": "researcher_one",
            "email": "researcher@example.org",
            "password": "a-unique-test-password-123",
            "display_name": "Test Researcher",
            "account_type": "Student",
            "preferred_language": "en",
        }, follow_redirects=True)

    def test_public_pages(self):
        for path in ("/", "/discover", "/observations", "/health"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200, path)

    def test_about_page_is_public_and_has_contact_information(self):
        response = self.client.get("/about")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"What is AETHER?", response.data)
        self.assertIn(b"mailto:srinathpandey09@gmail.com", response.data)
        self.assertIn(b"What AETHER is", response.data)

    def test_health_payload(self):
        response = self.client.get("/health")
        self.assertEqual(response.get_json()["service"], "AETHER")
        self.assertEqual(response.get_json()["status"], "ok")

    def test_admin_requires_authentication(self):
        response = self.client.get("/admin")
        self.assertIn(response.status_code, (302, 401))

    def test_settings_work_and_temporary_deactivation(self):
        self.register_user()
        self.assertEqual(self.client.get("/settings").status_code, 200)
        self.assertEqual(self.client.get("/my-work").status_code, 200)
        self.client.post("/settings", data={
            "preferred_language": "fr", "theme": "light",
            "profile_visibility": "private", "timezone_name": "Asia/Kolkata",
            "font_scale": "110", "reduce_motion": "on",
        }, follow_redirects=True)
        with flask_app.app_context():
            user = User.query.filter_by(username="researcher_one").one()
            self.assertEqual(user.profile.preferred_language, "fr")
            self.assertEqual(user.profile.theme, "light")
        self.client.post("/account/deactivate", data={
            "password": "a-unique-test-password-123"
        }, follow_redirects=True)
        with flask_app.app_context():
            self.assertFalse(User.query.filter_by(username="researcher_one").one().is_active)
        self.client.post("/login", data={
            "identity": "researcher_one", "password": "a-unique-test-password-123"
        }, follow_redirects=True)
        with flask_app.app_context():
            self.assertTrue(User.query.filter_by(username="researcher_one").one().is_active)

    def test_permanent_account_deletion_requires_password_and_email(self):
        self.register_user()
        self.client.post("/account/delete", data={
            "password": "wrong-password", "confirm_email": "researcher@example.org"
        }, follow_redirects=True)
        with flask_app.app_context():
            self.assertIsNotNone(User.query.filter_by(username="researcher_one").first())
        self.client.post("/account/delete", data={
            "password": "a-unique-test-password-123",
            "confirm_email": "researcher@example.org"
        }, follow_redirects=True)
        with flask_app.app_context():
            self.assertIsNone(User.query.filter_by(username="researcher_one").first())

    def test_account_danger_zone_forms_include_valid_csrf_tokens(self):
        self.register_user()
        flask_app.config["WTF_CSRF_ENABLED"] = True
        settings = self.client.get("/settings")
        self.assertEqual(settings.status_code, 200)
        import re
        tokens = re.findall(rb'name="csrf_token" value="([^"]+)"', settings.data)
        self.assertGreaterEqual(len(tokens), 3)
        token = tokens[0]
        for path, payload in (
            ("/account/delete", {
                "password": "wrong-password",
                "confirm_email": "researcher@example.org",
            }),
            ("/account/deactivate", {
                "password": "wrong-password",
            }),
        ):
            response = self.client.post(path, data={**payload, "csrf_token": token})
            self.assertEqual(response.status_code, 302, path)
        flask_app.config["WTF_CSRF_ENABLED"] = False

    def test_static_aether_brand_assets_exist(self):
        icon = self.client.get("/static/aether-icon.svg")
        self.assertEqual(icon.status_code, 200)
        self.assertIn(b"<svg", icon.data)
        manifest = self.client.get("/static/aether.webmanifest")
        self.assertEqual(manifest.status_code, 200)
        self.assertIn(b"AETHER", manifest.data)

    def test_administrator_suspension_has_formal_message(self):
        with flask_app.app_context():
            user = User(username="suspended_user", email="suspended@example.org",
                        role="researcher", is_active=False)
            user.set_password("a-unique-test-password-123")
            db.session.add(user)
            db.session.flush()
            db.session.add(AuditLog(actor_id=None, action="account_status_changed",
                                    target="user:" + str(user.id), detail="suspended"))
            db.session.commit()
        response = self.client.post("/login", data={
            "identity": "suspended_user", "password": "a-unique-test-password-123"
        })
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"ACCOUNT ACCESS SUSPENDED", response.data)

if __name__ == "__main__":
    unittest.main()
