import secrets
import unittest
from decimal import Decimal
from unittest.mock import patch

import app


class EventTest(unittest.TestCase):
    def setUp(self):
        app.total = Decimal(0)
        self.http = app.app.test_client()
        self.screen = app.socketio.test_client(app.app)
        self.addCleanup(self.screen.disconnect)
        self.screen.get_received()
        names = patch("app.dealers", return_value=["演示一组"])
        names.start()
        self.addCleanup(names.stop)

    def submit(self, amount, name="演示一组"):
        return self.http.post("/submit_sales", json={"name": name, "amount": amount})

    def test_pages(self):
        for path in ("/", "/screen", "/input", "/admin_control"):
            self.assertEqual(self.http.get(path).status_code, 200)

    def test_live_and_reconnect(self):
        for amount in ("0.1", "0.2"):
            self.assertEqual(self.submit(amount).status_code, 200)
        event = self.screen.get_received()[-1]
        self.assertEqual(event["name"], "update_data")
        self.assertEqual(event["args"][0]["total"], 0.3)
        self.screen.disconnect()
        self.screen.connect()
        self.assertEqual(self.screen.get_received()[0]["args"][0]["total"], 0.3)

    def test_invalid(self):
        for amount in ("NaN", "Infinity", -1, 0, "0.001", 1000, None):
            self.assertEqual(self.submit(amount).status_code, 400)
        self.assertEqual(self.submit(1, "无效").status_code, 400)
        self.assertFalse(self.screen.get_received())
        self.submit(999)
        self.assertEqual(self.submit(1).status_code, 400)
        self.assertEqual(app.total, 999)

    def test_reset(self):
        def reset(value):
            return self.http.post("/api_reset", json={"password": value}).status_code

        self.submit(12)
        key = secrets.token_hex()
        with patch.dict(app.app.config, ADMIN_PASSWORD=None):
            self.assertEqual(reset(""), 403)
        with patch.dict(app.app.config, ADMIN_PASSWORD=key):
            self.assertEqual(reset(""), 403)
            self.assertEqual(app.total, 12)
            self.assertEqual(reset(key), 200)
        self.assertEqual(app.total, 0)
        self.assertEqual(self.screen.get_received()[-1]["name"], "reset_screen")
