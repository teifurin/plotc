"""The timeline, as text and as an HTML page."""

import html.parser
import pathlib
import tempfile
import textwrap
import unittest

from plotc import timeline
from plotc.compiler import compile_source
from plotc.source import SourceFile

from .helpers import run_cli

OUTLINE = """\
story "Tom & <Jerry>"
protagonist tom
character tom "a <cat>"
character jerry
prop trap
prop cheese
fact hole "where the hole is"
scene one
  beat inciting-incident
  cast tom, jerry
  setup trap
  setup cheese
  turn up
scene two
  beat climax
  tom uses hole
  jerry dies
  payoff trap
  turn down
scene three
  cast jerry
"""


def compiled(text=OUTLINE):
    return compile_source(SourceFile.from_text("t.plot", textwrap.dedent(text)))


class _Tags(html.parser.HTMLParser):
    """Checks that tags are balanced, and collects text."""

    def __init__(self):
        super().__init__()
        self.open, self.text, self.errors = [], [], []

    def handle_starttag(self, tag, attrs):
        if tag != "meta":  # the only tag written without a closing form
            self.open.append(tag)

    def handle_startendtag(self, tag, attrs):
        pass  # <line .../> opens and closes itself

    def handle_endtag(self, tag):
        if not self.open or self.open.pop() != tag:
            self.errors.append(tag)

    def handle_data(self, data):
        self.text.append(data)


class ThreadTests(unittest.TestCase):
    def test_threads_carry_their_problems(self):
        story, diagnostics = compiled()
        threads = {t.symbol.name.text: t for t in timeline.collect_threads(story, diagnostics)}
        self.assertEqual(sorted(threads), ["cheese", "hole", "trap"])
        self.assertIsNone(threads["trap"].worst)
        self.assertEqual(threads["cheese"].worst.code, "W101")
        self.assertEqual(threads["hole"].worst.code, "E007")

    def test_protagonist_leads_the_cast(self):
        story, _ = compiled("character a\ncharacter b\nprotagonist b\nscene s\n  cast a, b\n")
        self.assertEqual(timeline.cast_order(story), ["b", "a"])


class TextTests(unittest.TestCase):
    def test_lists_scenes_and_threads(self):
        text = timeline.to_text(*compiled())
        self.assertIn("Tom & <Jerry>: 3 scenes", text)
        self.assertIn("  2  two    climax             down  tom, jerry", text)
        self.assertIn("cheese  prop  set up in 1", text)
        self.assertIn("<- E007 used before it is learned", text)

    def test_no_trailing_spaces(self):
        for line in timeline.to_text(*compiled()).splitlines():
            self.assertEqual(line, line.rstrip())


class HtmlTests(unittest.TestCase):
    def test_page_is_well_formed_and_self_contained(self):
        page = timeline.to_html(*compiled())
        tags = _Tags()
        tags.feed(page)
        self.assertEqual((tags.errors, tags.open), ([], []))
        for external in ("http://", "https://", "<script", "src=", "@import"):
            self.assertNotIn(external, page.replace("http://www.w3.org/2000/svg", ""))

    def test_text_from_the_outline_is_escaped(self):
        page = timeline.to_html(*compiled())
        self.assertIn("Tom &amp; &lt;Jerry&gt;", page)
        self.assertNotIn("<Jerry>", page)
        self.assertNotIn("<cat>", page)

    def test_problems_are_named_not_only_coloured(self):
        page = timeline.to_html(*compiled())
        self.assertIn("never paid off (W101)", page)
        self.assertIn("used before it is learned (E007)", page)
        self.assertIn("jerry appears in scene 3 (three) after dying", page)

    def test_a_story_with_one_bare_scene(self):
        tags = _Tags()
        tags.feed(timeline.to_html(*compiled("scene only\n")))
        self.assertEqual((tags.errors, tags.open), ([], []))


class CommandTests(unittest.TestCase):
    EXAMPLE = str(pathlib.Path(__file__).resolve().parent.parent / "examples" / "medea.plot")

    def test_text_to_stdout(self):
        status, out, _ = run_cli("timeline", self.EXAMPLE)
        self.assertEqual(status, 0)
        self.assertIn("<- E005 no earlier setup", out)

    def test_html_to_a_file(self):
        with tempfile.TemporaryDirectory() as folder:
            target = pathlib.Path(folder) / "out.html"
            status, out, _ = run_cli("timeline", self.EXAMPLE, "--html", str(target))
            self.assertEqual(status, 0)
            self.assertTrue(target.read_text(encoding="utf-8").startswith("<!DOCTYPE html>"))

    def test_nothing_to_draw_and_unwritable_target_exit_2(self):
        with tempfile.TemporaryDirectory() as folder:
            empty = pathlib.Path(folder) / "empty.plot"
            empty.write_text("character a\n", encoding="utf-8")
            self.assertEqual(run_cli("timeline", str(empty))[0], 2)
            status, _, err = run_cli("timeline", self.EXAMPLE, "--html", folder)
            self.assertEqual(status, 2)
            self.assertTrue(err.startswith("plotc: "))


if __name__ == "__main__":
    unittest.main()
