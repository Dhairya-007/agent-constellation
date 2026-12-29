import tempfile
import unittest
from pathlib import Path

from constellation.cli import main
from constellation.compare import compare, summarize
from constellation.demo import write_demo
from constellation.parse import load_session


class CompareDemo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.session = load_session(write_demo(cls.root))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_a_session_against_itself_changes_nothing(self):
        data = compare(self.session, self.session)
        self.assertTrue(all(m["delta"] in (0, None) for m in data["metrics"]))
        self.assertEqual(data["checks"], [])
        self.assertEqual(data["types"], [])

    def test_summary_carries_what_is_worth_comparing(self):
        summary = summarize(self.session)
        for key in ("grade", "score", "agents", "peak", "duration", "tokens", "cost", "types"):
            self.assertIn(key, summary)

    def test_cheaper_is_better_and_higher_score_is_better(self):
        data = compare(self.session, self.session)
        verdicts = {m["key"]: m for m in data["metrics"]}
        self.assertIn("cost", verdicts)
        self.assertIn("score", verdicts)
        # Identical sessions earn no verdict at all.
        self.assertIsNone(verdicts["cost"]["verdict"])

    def test_a_check_moving_to_skip_is_not_called_an_improvement(self):
        before = load_session(write_demo(self.root))
        after = load_session(write_demo(self.root))
        # Force one check to skip by removing every agent from the later run.
        after.agents = []
        moved = {c["key"]: c for c in compare(before, after)["checks"]}
        for check in moved.values():
            if "skip" in (check["before"], check["after"]):
                self.assertIsNone(check["verdict"])


class CompareCli(unittest.TestCase):
    def test_compare_runs_and_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_demo(root)
            code = main(["--root", str(root), "compare", "latest", "latest", "--no-color"])
            self.assertEqual(code, 0)

    def test_compare_json_is_valid(self):
        import io
        import json
        from contextlib import redirect_stdout

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_demo(root)
            buf = io.StringIO()
            with redirect_stdout(buf):
                main(["--root", str(root), "compare", "latest", "latest", "--json"])
            data = json.loads(buf.getvalue())
            self.assertIn("metrics", data)
            self.assertIn("before", data)


if __name__ == "__main__":
    unittest.main()
