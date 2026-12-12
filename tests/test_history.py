from datetime import datetime
from html.parser import HTMLParser

from support import DatabaseTest, module


class TableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.in_body = False
        self.in_cell = False
        self.times = []

    def handle_starttag(self, tag, attrs):
        if tag == "tbody":
            self.in_body = True
        elif tag == "tr" and self.in_body:
            self.rows.append([])
        elif tag == "td" and self.in_body:
            self.in_cell = True
            self.rows[-1].append("")
        elif tag == "time":
            self.times.append(dict(attrs)["datetime"])

    def handle_endtag(self, tag):
        if tag == "tbody":
            self.in_body = False
        elif tag == "td":
            self.in_cell = False

    def handle_data(self, data):
        if self.in_body and self.in_cell:
            self.rows[-1][-1] += data


def table(page):
    parser = TableParser()
    parser.feed(page)
    return parser


class TradeHistoryTests(DatabaseTest):
    def test_empty_history(self):
        page = self.page()
        self.assertIn("No trades yet. Buy a share to start your trade history.", page)
        self.assertEqual(table(page).rows, [])
        self.assertIn('$10000.00', page)
        self.assertIn('class="value">0</div>', page)

    def test_sample_shows_sides_prices_utc_and_full_balance(self):
        self.fixture("sample")
        page = self.page()
        self.assertEqual(table(page).rows, [
            ["Buy", "$120.00", "2026-10-27 12:02:00 UTC"],
            ["Sell", "$110.00", "2026-10-27 12:01:00 UTC"],
            ["Buy", "$100.00", "2026-10-27 12:00:00 UTC"],
        ])
        self.assertIn("Time (UTC)", page)
        self.assertIn('$9890.00', page)
        self.assertIn('class="value">1</div>', page)

    def test_only_three_trades_display_but_all_twelve_affect_balance(self):
        self.fixture("many")
        page = self.page()
        self.assertEqual([row[1] for row in table(page).rows], [f"${price:.2f}" for price in range(21, 18, -1)])
        self.assertIn('$9814.00', page)
        self.assertIn('class="value">12</div>', page)
        self.assertEqual(len(self.database_rows()), 12)

    def test_equal_timestamps_use_descending_id(self):
        self.fixture("ties")
        self.assertEqual([row[1] for row in table(self.page()).rows], ["$102.00", "$101.00", "$100.00"])

    def test_timestamps_are_utc_even_when_database_session_is_not(self):
        self.insert_rows([("buy", 123.45, datetime.fromisoformat("2026-10-27T12:30:00+05:30"))])
        original = module.connect

        def non_utc_connection():
            conn = original()
            conn.execute("SET TIME ZONE 'America/Los_Angeles'")
            return conn

        from unittest.mock import patch
        with patch.object(module, "connect", side_effect=non_utc_connection):
            rendered = table(self.page())
        self.assertEqual(rendered.rows[0][2], "2026-10-27 07:00:00 UTC")
        self.assertEqual(rendered.times, ["2026-10-27T07:00:00+00:00"])
