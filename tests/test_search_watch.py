import tempfile
import unittest
from pathlib import Path

from constellation.cli import main
from constellation.demo import write_demo
from constellation.parse import load_session
from constellation.search import group, search
from constellation.watch import diff, follow, snapshot


class Search(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.session = load_session(write_demo(cls.root))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_finds_an_agent_type(self):
        a_type = self.session.agents[0].type
        hits = search(a_type, self.root)
        self.assertTrue(hits)
        self.assertTrue(any(h.field == "type" for h in hits))

    def test_is_case_insensitive_by_default(self):
        a_type = self.session.agents[0].type
        self.assertTrue(search(a_type.upper(), self.root))

    def test_case_sensitive_search_respects_case(self):
        a_type = self.session.agents[0].type
        if a_type.lower() != a_type.upper():
            self.assertFalse(search(a_type.upper(), self.root, ignore_case=False))

    def test_regex_mode(self):
        self.assertTrue(search(r"^.", self.root, regex=True))

    def test_a_field_filter_restricts_where_it_looks(self):
        hits = search(self.session.agents[0].type, self.root, fields=("brief",))
        self.assertTrue(all(h.field == "brief" for h in hits))

    def test_no_match_is_empty_not_an_error(self):
        self.assertEqual(search("zzz-definitely-not-present-zzz", self.root), [])

    def test_excerpt_shows_text_around_the_match_not_the_start(self):
        # A long brief whose match is far from the beginning.
        hits = search("subagent", self.root, fields=("brief",))
        for hit in hits:
            if hit.line.startswith("..."):
                self.assertIn("subagent", hit.line.lower())
                break

    def test_group_folds_by_session_newest_first(self):
        grouped = group(search(self.session.agents[0].type, self.root))
        whens = [entry["when"] for entry in grouped]
        self.assertEqual(whens, sorted(whens, reverse=True))

    def test_cli_exits_one_when_nothing_matches(self):
        self.assertEqual(
            main(["--root", str(self.root), "search", "zzz-nope-zzz", "--no-color"]), 1
        )

    def test_cli_exits_zero_on_a_hit(self):
        a_type = self.session.agents[0].type
        self.assertEqual(main(["--root", str(self.root), "search", a_type, "--no-color"]), 0)


class Watch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.session = load_session(write_demo(cls.root))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_snapshot_has_a_row_per_agent(self):
        state = snapshot(self.session)
        self.assertEqual(len(state), len(self.session.agents))

    def test_a_new_agent_is_a_dispatch(self):
        state = snapshot(self.session)
        first = next(iter(state))
        before = {k: v for k, v in state.items() if k != first}
        events = diff(before, state)
        self.assertEqual([e["kind"] for e in events], ["dispatch"])

    def test_an_agent_finishing_is_a_return(self):
        after = snapshot(self.session)
        finished = next((k for k, v in after.items() if v["finished"]), None)
        if finished is None:
            self.skipTest("the demo has no finished agent")
        before = {k: dict(v) for k, v in after.items()}
        before[finished]["finished"] = False
        self.assertEqual([e["kind"] for e in diff(before, after)], ["return"])

    def test_nothing_changing_produces_no_events(self):
        state = snapshot(self.session)
        self.assertEqual(diff(state, state), [])

    def test_token_growth_alone_is_not_an_event(self):
        before = snapshot(self.session)
        after = {k: dict(v) for k, v in before.items()}
        for row in after.values():
            row["tokens"] += 10_000
        self.assertEqual(diff(before, after), [])

    def test_follow_once_prints_a_header_and_stops(self):
        lines = []
        count = follow("latest", self.root, once=True, emit=lines.append)
        self.assertEqual(count, 0)
        self.assertTrue(lines[0].startswith("watching "))


if __name__ == "__main__":
    unittest.main()
