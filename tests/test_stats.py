import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from constellation.cli import main
from constellation.demo import write_demo
from constellation.stats import collect, weakest_checks


class Collect(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        write_demo(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_totals_match_the_sum_of_the_sessions(self):
        data = collect(self.root)
        self.assertEqual(data["count"], len(data["sessions"]))
        self.assertAlmostEqual(data["cost"], sum(s["cost"] for s in data["sessions"]))
        self.assertEqual(data["tokens"], sum(s["tokens"] for s in data["sessions"]))
        self.assertEqual(data["agents"], sum(s["agents"] for s in data["sessions"]))

    def test_periods_cover_every_session(self):
        data = collect(self.root)
        self.assertEqual(sum(p["sessions"] for p in data["periods"]), data["count"])

    def test_periods_are_sorted(self):
        periods = [p["period"] for p in collect(self.root, by="day")["periods"]]
        self.assertEqual(periods, sorted(periods))

    def test_check_keys_come_from_the_report_not_a_hardcoded_list(self):
        data = collect(self.root)
        self.assertTrue(data["checks"])
        for key in data["checks"]:
            self.assertIn(key, data["check_titles"])

    def test_an_unreadable_session_is_skipped_not_fatal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_demo(root)
            # A file that looks like a session but is not readable as one.
            broken = next(root.rglob("*.jsonl")).parent / "broken.jsonl"
            broken.write_bytes(b"\x00\x01 not json at all\n")
            data = collect(root)
            self.assertGreaterEqual(data["count"], 1)

    def test_limit_caps_the_walk(self):
        self.assertLessEqual(collect(self.root, limit=1)["count"], 1)


class Weakest(unittest.TestCase):
    def test_ranks_by_failure_rate_not_raw_count(self):
        from collections import Counter

        data = {
            "checks": {
                "often_applied": Counter({"pass": 90, "fail": 10}),   # 10% fail
                "rarely_applied": Counter({"pass": 1, "fail": 3}),    # 75% fail
            },
            "check_titles": {},
        }
        ranked = [row["key"] for row in weakest_checks(data)]
        self.assertEqual(ranked[0], "rarely_applied")

    def test_a_check_that_never_applied_is_omitted(self):
        from collections import Counter

        data = {"checks": {"never": Counter({"skip": 5})}, "check_titles": {}}
        self.assertEqual(weakest_checks(data), [])


class StatsCli(unittest.TestCase):
    def test_runs_and_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_demo(root)
            self.assertEqual(main(["--root", str(root), "stats", "--no-color"]), 0)

    def test_json_is_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_demo(root)
            buf = io.StringIO()
            with redirect_stdout(buf):
                main(["--root", str(root), "stats", "--json"])
            self.assertIn("periods", json.loads(buf.getvalue()))

    def test_an_empty_root_exits_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(main(["--root", tmp, "stats"]), 1)


if __name__ == "__main__":
    unittest.main()


class AsciiBars(unittest.TestCase):
    def test_the_bar_falls_back_to_ascii_when_stdout_cannot_encode_blocks(self):
        import io

        from constellation import cli

        class Cp1252Stdout(io.StringIO):
            encoding = "cp1252"

        real = cli.sys.stdout
        cli.sys.stdout = Cp1252Stdout()
        try:
            bar = cli._bar(0.5)
        finally:
            cli.sys.stdout = real
        bar.encode("cp1252")
        self.assertIn("#", bar)

    def test_the_bar_uses_blocks_when_stdout_can_encode_them(self):
        import io

        from constellation import cli

        class Utf8Stdout(io.StringIO):
            encoding = "utf-8"

        real = cli.sys.stdout
        cli.sys.stdout = Utf8Stdout()
        try:
            self.assertIn("\u2588", cli._bar(0.5))
        finally:
            cli.sys.stdout = real
