import json
import tempfile
import unittest
from pathlib import Path

from constellation.cli import main
from constellation.demo import write_demo
from constellation.parse import find_sessions, load_session, resolve
from constellation.render import assign_lanes, render_html, session_data, slot_for
from constellation.score import max_concurrency, report


class DemoSession(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.path = write_demo(cls.root)
        cls.session = load_session(cls.path)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def agent(self, description):
        return next(a for a in self.session.agents if a.description == description)

    def test_finds_every_subagent(self):
        self.assertEqual(len(self.session.agents), 11)
        self.assertTrue(self.session.title.startswith("Add passkey sign-in"))

    def test_links_dispatch_brief_and_return(self):
        review = self.agent("Review the passkey diff")
        self.assertEqual(review.type, "code-review")
        self.assertIn("Report correctness bugs only", review.brief)
        self.assertTrue(review.result.startswith("2 findings."))
        self.assertIsNotNone(review.dispatched)
        self.assertIsNotNone(review.returned)

    def test_background_return_comes_from_the_notification(self):
        server = self.agent("Server: WebAuthn endpoints")
        self.assertTrue(server.background)
        self.assertIsNotNone(server.returned)
        self.assertGreater(server.returned, server.dispatched)

    def test_nested_agent_points_at_its_parent(self):
        nested = self.agent("Check how cookies are signed")
        self.assertEqual(nested.depth, 2)
        self.assertEqual(nested.parent, "a6server")

    def test_tokens_are_counted_once_per_message(self):
        # The demo writes a dispatch turn as one record; a turn with two blocks
        # (text + handback) as two records with the same id and usage.
        fetch = self.agent("Read the WebAuthn Level 3 spec")
        turns = fetch.activity.turns
        records = sum(1 for line in (self.path.parent / self.session.id / "subagents" / "agent-a3fetch.jsonl").open(encoding="utf-8")
                      if '"assistant"' in line)
        self.assertEqual(records, turns + 1)

    def test_writes_are_recorded(self):
        storage = self.agent("Storage: credentials table")
        paths = {p for p, _t in storage.activity.writes}
        self.assertIn("/home/dev/lumen/src/routes/auth.ts", paths)

    def test_report_finds_the_planted_problems(self):
        checks = {c["key"]: c for c in report(self.session)["checks"]}
        self.assertEqual(checks["single-writer"]["status"], "fail")
        self.assertIn("src/routes/auth.ts", checks["single-writer"]["evidence"][0])
        self.assertEqual(checks["ownership"]["status"], "warn")
        self.assertIn("Storage: credentials table", checks["ownership"]["evidence"][0])
        self.assertEqual(checks["fit"]["status"], "warn")
        self.assertIn("Summarise the auth docs", checks["fit"]["evidence"][0])
        self.assertEqual(checks["review"]["status"], "pass")
        self.assertEqual(checks["verified"]["status"], "pass")
        self.assertEqual(checks["returns"]["status"], "pass")
        self.assertEqual(checks["parallel"]["status"], "pass")

    def test_grade(self):
        rep = report(self.session)
        self.assertAlmostEqual(rep["score"], 0.75)
        self.assertEqual(rep["grade"], "B")
        self.assertEqual(rep["peak"], max_concurrency(self.session.agents))

    def test_lanes_never_overlap(self):
        lanes = assign_lanes(self.session.agents)
        by_lane = {}
        for a in self.session.agents:
            by_lane.setdefault((a.depth, lanes[a.id]), []).append(a)
        for group in by_lane.values():
            group.sort(key=lambda a: a.start)
            for left, right in zip(group, group[1:]):
                self.assertLessEqual(left.end, right.start)

    def test_redaction_drops_text_and_paths(self):
        data = session_data(self.session, redact=True)
        blob = json.dumps(data)
        self.assertNotIn("Report correctness bugs only", blob)
        self.assertNotIn("/home/dev/lumen", blob)
        self.assertNotIn("passkey sign-in", blob)
        self.assertTrue(data["generator"]["redacted"])

    def test_html_embeds_data_safely(self):
        html = render_html(session_data(self.session))
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        self.assertNotIn("/*__DATA__*/null", html)
        start = html.index("const DATA = ") + len("const DATA = ")
        script_end = html.index(";\n(function", start)
        payload = html[start:script_end]
        self.assertNotIn("</", payload)
        self.assertEqual(len(json.loads(payload.replace("<\\/", "</"))["agents"]), 11)

    def test_resolve_and_list(self):
        self.assertEqual(resolve("latest", self.root), self.path)
        self.assertEqual(resolve(self.session.id[:8], self.root), self.path)
        self.assertEqual(len(find_sessions(self.root)), 1)

    def test_cli_score_json_and_threshold(self):
        self.assertEqual(main(["--root", str(self.root), "score", "--json"]), 0)
        self.assertEqual(main(["--root", str(self.root), "score", "--min", "90", "--no-color"]), 2)

    def test_cli_view_writes_html(self):
        out = self.root / "out.html"
        self.assertEqual(main(["--root", str(self.root), "view", "--no-open", "-o", str(out)]), 0)
        self.assertIn("Agent Constellation", out.read_text(encoding="utf-8"))


class Robustness(unittest.TestCase):
    def test_marks_fall_back_to_ascii(self):
        import io
        import sys
        from constellation import cli

        real = sys.stdout
        sys.stdout = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
        try:
            self.assertEqual(cli._marks()["pass"], "+")
        finally:
            sys.stdout = real
        self.assertIn(cli._marks()["pass"], ("+", "\u2713"))

    def test_slots_follow_the_type(self):
        self.assertEqual(slot_for("general-purpose"), 1)
        self.assertEqual(slot_for("Explore"), 2)
        self.assertEqual(slot_for("security-review"), 5)
        self.assertEqual(slot_for("my-custom-agent"), 7)

    def test_bad_lines_and_missing_meta_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "p"
            sub = project / "s1" / "subagents"
            sub.mkdir(parents=True)
            (project / "s1.jsonl").write_text('not json\n{"type":"user","message":{"role":"user","content":"hi"}}\n', encoding="utf-8")
            (sub / "agent-x.jsonl").write_text('{"type":"assistant","message":{"id":"m","content":[{"type":"text","text":"done"}]}}\n{broken\n', encoding="utf-8")
            session = load_session(project / "s1.jsonl")
            self.assertEqual(len(session.agents), 1)
            self.assertEqual(session.agents[0].result, "done")
            self.assertEqual(session.agents[0].type, "general-purpose")
            report(session)
            render_html(session_data(session))

    def test_no_sessions_is_a_clean_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(main(["--root", tmp, "score"]), 1)


if __name__ == "__main__":
    unittest.main()
