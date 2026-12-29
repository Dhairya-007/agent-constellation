import tempfile
import unittest
from pathlib import Path

from constellation.demo import write_demo
from constellation.parse import load_session
from constellation.render import markdown_report


class Markdown(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.session = load_session(write_demo(Path(cls.tmp.name)))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_has_a_heading_and_a_check_row_per_check(self):
        from constellation.score import report

        text = markdown_report(self.session)
        self.assertTrue(text.startswith("### Delegation report:"))
        for check in report(self.session)["checks"]:
            self.assertIn(check["title"], text)

    def test_tables_are_well_formed(self):
        for line in markdown_report(self.session).splitlines():
            if line.startswith("|") and not line.startswith("|--"):
                self.assertTrue(line.endswith("|"), line)

    def test_summaries_are_single_line_so_the_table_survives(self):
        text = markdown_report(self.session)
        for line in text.splitlines():
            if line.startswith("| ") and line.count("|") >= 3:
                self.assertNotIn("\n", line)

    def test_redacted_hides_the_title(self):
        text = markdown_report(self.session, redact=True)
        self.assertIn("(title redacted)", text)
        self.assertNotIn(self.session.title, text)
        self.assertIn("redacted", text.splitlines()[-1])

    def test_unredacted_says_so_in_the_footer(self):
        self.assertIn("includes briefs and returns", markdown_report(self.session))

    def test_details_blocks_are_closed(self):
        text = markdown_report(self.session)
        self.assertEqual(text.count("<details>"), text.count("</details>"))


if __name__ == "__main__":
    unittest.main()


class AsciiFallback(unittest.TestCase):
    """A Windows console may be cp1252, which has none of the mark emoji."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.session = load_session(write_demo(Path(cls.tmp.name)))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_ascii_marks_encode_on_a_cp1252_console(self):
        text = markdown_report(self.session, ascii_marks=True)
        text.encode("cp1252")  # raises if any glyph is outside the codepage

    def test_ascii_marks_still_distinguish_the_statuses(self):
        text = markdown_report(self.session, ascii_marks=True)
        self.assertIn("| pass |", text)

    def test_the_default_still_uses_the_emoji(self):
        self.assertIn("\u2705", markdown_report(self.session))
