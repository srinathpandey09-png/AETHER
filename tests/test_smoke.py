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

from app import app as flask_app

class AetherSmokeTests(unittest.TestCase):
    def setUp(self):
        flask_app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
        self.client = flask_app.test_client()

    def test_public_pages(self):
        for path in ("/", "/discover", "/observations", "/health"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200, path)

    def test_health_payload(self):
        response = self.client.get("/health")
        self.assertEqual(response.get_json()["service"], "AETHER")
        self.assertEqual(response.get_json()["status"], "ok")

    def test_admin_requires_authentication(self):
        response = self.client.get("/admin")
        self.assertIn(response.status_code, (302, 401))

if __name__ == "__main__":
    unittest.main()
