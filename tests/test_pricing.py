import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from constellation.demo import write_demo
from constellation.parse import Tokens, load_session
from constellation.pricing import (
    PRICES,
    Price,
    cost_of,
    load_prices,
    money,
    price_for,
    session_cost,
)


class Rates(unittest.TestCase):
    def test_cost_is_per_million_tokens(self):
        price = Price(input=5, cache_write_5m=6.25, cache_write_1h=10, cache_read=0.5, output=25)
        tokens = Tokens(input=1_000_000, cache_read=0, cache_write=0, output=0)
        self.assertAlmostEqual(cost_of(tokens, price), 5.0)

    def test_every_bucket_is_billed_at_its_own_rate(self):
        price = Price(input=5, cache_write_5m=6.25, cache_write_1h=10, cache_read=0.5, output=25)
        tokens = Tokens(input=1_000_000, cache_read=2_000_000, cache_write=1_000_000, output=100_000)
        # 5 + (2 * 0.5) + 6.25 + (0.1 * 25)
        self.assertAlmostEqual(cost_of(tokens, price), 5 + 1 + 6.25 + 2.5)

    def test_hour_long_cache_writes_cost_more(self):
        price = Price(input=5, cache_write_5m=6.25, cache_write_1h=10, cache_read=0.5, output=25)
        tokens = Tokens(cache_write=1_000_000)
        self.assertAlmostEqual(cost_of(tokens, price, "5m"), 6.25)
        self.assertAlmostEqual(cost_of(tokens, price, "1h"), 10.0)

    def test_cache_reads_are_far_cheaper_than_input(self):
        for model, price in PRICES.items():
            with self.subTest(model=model):
                self.assertLess(price.cache_read, price.input)
                self.assertGreaterEqual(price.cache_write_5m, price.input)
                self.assertGreater(price.output, price.input)

    def test_models_seen_in_real_transcripts_are_priced(self):
        for model in ("claude-opus-5", "claude-opus-5-5", "claude-sonnet-5", "claude-haiku-5-5"):
            with self.subTest(model=model):
                self.assertIsNotNone(price_for(model))


class UnknownModels(unittest.TestCase):
    def test_synthetic_is_not_billed(self):
        self.assertIsNone(price_for("<synthetic>"))

    def test_an_unknown_model_has_no_price_rather_than_a_zero_one(self):
        self.assertIsNone(price_for("claude-from-the-future-9"))

    def test_blank_model_is_not_billed(self):
        self.assertIsNone(price_for(""))


class Overrides(unittest.TestCase):
    def test_an_override_file_replaces_a_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pricing.json"
            path.write_text(json.dumps({"claude-opus-5": {"input": 99}}), encoding="utf-8")
            table = load_prices(path)
            self.assertEqual(table["claude-opus-5"].input, 99)
            # Fields the override omits keep the built-in value.
            self.assertEqual(table["claude-opus-5"].output, PRICES["claude-opus-5"].output)
            # Other models are untouched.
            self.assertEqual(table["claude-haiku-5-5"], PRICES["claude-haiku-5-5"])

    def test_a_broken_override_file_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pricing.json"
            path.write_text("{not json", encoding="utf-8")
            self.assertEqual(load_prices(path), PRICES)

    def test_a_missing_override_file_is_fine(self):
        self.assertEqual(load_prices(Path("/nonexistent/pricing.json")), PRICES)


class Blending(unittest.TestCase):
    """An activity that used two models splits its tokens by message count."""

    class FakeActivity:
        def __init__(self, models, tokens):
            self.models = Counter(models)
            self.tokens = tokens

    class FakeSession:
        def __init__(self, main, agents=()):
            self.main = main
            self.agents = list(agents)

    def test_one_model_is_not_flagged_as_estimated(self):
        main = self.FakeActivity({"claude-opus-5": 4}, Tokens(input=1_000_000))
        data = session_cost(self.FakeSession(main), table=PRICES)
        self.assertFalse(data["estimated"])
        self.assertAlmostEqual(data["total"], 5.0)

    def test_two_models_split_by_message_count_and_are_flagged(self):
        # 3 opus messages, 1 haiku: 75% of tokens priced as opus, 25% as haiku.
        main = self.FakeActivity(
            {"claude-opus-5": 3, "claude-haiku-5-5": 1}, Tokens(input=1_000_000)
        )
        data = session_cost(self.FakeSession(main), table=PRICES)
        self.assertTrue(data["estimated"])
        self.assertAlmostEqual(data["total"], 0.75 * 5 + 0.25 * 0.10)

    def test_an_unpriced_model_is_reported_not_counted(self):
        main = self.FakeActivity({"claude-unknown-7": 2}, Tokens(input=1_000_000))
        data = session_cost(self.FakeSession(main), table=PRICES)
        self.assertEqual(data["unpriced"], ["claude-unknown-7"])
        self.assertEqual(data["total"], 0.0)

    def test_synthetic_messages_do_not_make_a_session_unpriced(self):
        main = self.FakeActivity(
            {"claude-opus-5": 2, "<synthetic>": 3}, Tokens(input=1_000_000)
        )
        data = session_cost(self.FakeSession(main), table=PRICES)
        self.assertEqual(data["unpriced"], [])
        self.assertFalse(data["estimated"])
        self.assertAlmostEqual(data["total"], 5.0)


class RealSession(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.session = load_session(write_demo(Path(cls.tmp.name)))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_total_is_the_main_thread_plus_every_agent(self):
        data = session_cost(self.session, table=PRICES)
        self.assertAlmostEqual(
            data["total"], data["main"] + sum(row["cost"] for row in data["agents"])
        )

    def test_agents_are_listed_most_expensive_first(self):
        costs = [row["cost"] for row in session_cost(self.session, table=PRICES)["agents"]]
        self.assertEqual(costs, sorted(costs, reverse=True))

    def test_an_hour_long_cache_never_costs_less(self):
        cheap = session_cost(self.session, cache_ttl="5m", table=PRICES)["total"]
        dear = session_cost(self.session, cache_ttl="1h", table=PRICES)["total"]
        self.assertGreaterEqual(dear, cheap)

    def test_the_report_says_where_its_prices_came_from(self):
        data = session_cost(self.session, table=PRICES)
        self.assertTrue(data["source"].startswith("https://"))
        self.assertRegex(data["as_of"], r"^\d{4}-\d{2}-\d{2}$")


class Money(unittest.TestCase):
    def test_precision_follows_magnitude(self):
        self.assertEqual(money(1234.5), "$1,234")
        self.assertEqual(money(12.345), "$12.35")
        self.assertEqual(money(0.123), "$0.123")
        self.assertEqual(money(0.00123), "$0.0012")

    def test_zero_is_not_blank(self):
        self.assertEqual(money(0), "$0.0000")


if __name__ == "__main__":
    unittest.main()


class Root(unittest.TestCase):
    def test_env_var_overrides_the_default_transcripts_folder(self):
        import os

        from constellation.parse import default_root

        before = os.environ.get("CONSTELLATION_ROOT")
        try:
            # Path, not str: Windows renders separators the other way.
            os.environ["CONSTELLATION_ROOT"] = str(Path(tempfile.gettempdir()) / "ac-root")
            self.assertEqual(default_root(), Path(tempfile.gettempdir()) / "ac-root")
        finally:
            if before is None:
                os.environ.pop("CONSTELLATION_ROOT", None)
            else:
                os.environ["CONSTELLATION_ROOT"] = before

    def test_without_the_env_var_it_is_under_home(self):
        import os

        from constellation.parse import default_root

        before = os.environ.pop("CONSTELLATION_ROOT", None)
        try:
            self.assertEqual(default_root().parts[-2:], (".claude", "projects"))
        finally:
            if before is not None:
                os.environ["CONSTELLATION_ROOT"] = before
