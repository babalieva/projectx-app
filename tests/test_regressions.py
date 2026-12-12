from decimal import Decimal
from unittest.mock import patch

from support import BASE_TIME, DatabaseTest, module


class TradingRegressionTests(DatabaseTest):
    def test_buy_and_sell_preserve_account_and_redirect(self):
        self.assertEqual(self.client.post("/trade", data={"side": "buy"}).status_code, 302)
        self.assertEqual(self.database_rows(), [("buy", Decimal("125.75"))])
        page = self.page()
        self.assertIn('$9874.25', page)
        self.assertIn('class="value">1</div>', page)
        self.assertEqual(self.client.post("/trade", data={"side": "sell"}).status_code, 302)
        self.assertEqual(self.database_rows(), [("buy", Decimal("125.75")), ("sell", Decimal("125.75"))])
        page = self.page()
        self.assertIn('$10000.00', page)
        self.assertIn('class="value">0</div>', page)

    def test_rejects_sell_without_shares_invalid_side_and_unaffordable_buy(self):
        for side in ["sell", "invalid"]:
            self.assertEqual(self.client.post("/trade", data={"side": side}).status_code, 302)
        self.assertEqual(self.database_rows(), [])
        self.insert_rows([("buy", 10000, BASE_TIME)])
        self.assertEqual(self.client.post("/trade", data={"side": "buy"}).status_code, 302)
        self.assertEqual(len(self.database_rows()), 1)

    def test_refresh_does_not_insert_trades(self):
        self.fixture("sample")
        before = self.database_rows()
        self.page()
        self.page()
        self.assertEqual(self.database_rows(), before)

    def test_health_does_not_claim_to_check_database(self):
        with patch.object(module, "connect", side_effect=RuntimeError("database unavailable")):
            response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"status": "ok", "server": module.SERVER})
