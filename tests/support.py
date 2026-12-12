"""Real PostgreSQL setup with explicit test-only credentials and no live quotes."""
import importlib.util
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from fixtures import BASE_TIME, connection_settings, reset, rows_for

# Never inherit the developer's normal app database settings.
settings = connection_settings("TEST_DB_")
if settings["dbname"] != "projectx_opening_test":
    raise RuntimeError("Tests require the isolated database projectx_opening_test.")
for key in ["HOST", "PORT", "NAME", "USER", "PASSWORD"]:
    os.environ["DB_" + key] = os.environ["TEST_DB_" + key]
os.environ["TICKER"] = "TEST"
os.environ["FINNHUB_KEY"] = "unused-by-tests"
variant = os.environ.get("TEST_APP_VARIANT", "candidate")
if variant not in {"baseline", "candidate"}:
    raise RuntimeError("Unknown app variant")
spec = importlib.util.spec_from_file_location("opening_app", ROOT / variant / "app.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.app.config.update(TESTING=True)


class DatabaseTest(unittest.TestCase):
    def setUp(self):
        self.quote = patch.object(module, "price", return_value=125.75)
        self.quote.start()
        self.addCleanup(self.quote.stop)
        self.fixture("empty")
        self.client = module.app.test_client()

    def fixture(self, scenario):
        self.insert_rows(rows_for(scenario))

    def insert_rows(self, rows):
        with module.connect() as conn:
            reset(conn, rows)

    def database_rows(self):
        with module.connect() as conn:
            return conn.execute("SELECT side, price FROM trades ORDER BY id").fetchall()

    def page(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True)
