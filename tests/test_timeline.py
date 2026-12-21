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

    def test_wide_characters_align_in_text_table(self):
        from plotc.render import _width

        text = timeline.to_text(
            *compiled("character 小红帽\nscene 森林\n  cast 小红帽\n  turn up\nscene house\n  cast 小红帽\n  turn down\n")
        )
        table_lines = text.splitlines()[2:5]
        turn_cols = [_width(line[: line.index(word)]) for line, word in zip(table_lines, ("turn", "up", "down"))]
        self.assertEqual(len(set(turn_cols)), 1, table_lines)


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

    def test_allowed_post_death_scene_is_not_marked_critical(self):
        chart = timeline._chart(
            *compiled("character a\nscene one\n  a dies\nscene two\n  cast a # plotc: allow E006\n")
        )
        self.assertIn("a is in scene 2 (two)", chart)
        self.assertNotIn("appears in scene 2", chart)
        self.assertNotIn("var(--critical)", chart)

    def test_multiple_events_in_one_scene_do_not_hide_errors_or_tooltips(self):
        import re

        chart = timeline._chart(
            *compiled(
                "character a\ncharacter b\nfact f\n"
                "scene one\n  a learns f\n  b learns f\n"
                "scene two\n  a uses f\n"
                "scene three\n  b uses f\n"
            )
        )
        coords = re.findall(r'<title>f learned by [ab] in scene 1 \(one\)</title><circle cx="([^"]+)"', chart)
        self.assertEqual(len(coords), 2)
        self.assertNotEqual(coords[0], coords[1])

        bad_chart = timeline._chart(
            *compiled("character a\nfact f\nscene one\n  a uses f\n  a learns f\n")
        )
        err_cx = re.findall(r'cx="([^"]+)" cy="[^"]+" r="6" fill="var\(--critical\)"', bad_chart)
        open_cx = re.findall(r'cx="([^"]+)" cy="[^"]+" r="4\.5" fill="var\(--surface\)"', bad_chart)
        self.assertEqual(len(err_cx), 1)
        self.assertEqual(len(open_cx), 1)
        self.assertNotEqual(err_cx[0], open_cx[0])

    def test_large_and_six_scene_charts_scroll_and_keep_labels_inside_viewbox(self):
        import re
        from plotc.render import _width

        long_hero = "christopher_robins"
        cjk_scene = "一二三四五六七八九十甲乙丙丁戊己"
        body = (
            f"character {long_hero}\nprotagonist {long_hero}\n"
            f"scene {cjk_scene}\n  beat inciting-incident\n  cast {long_hero}\n  turn up\n"
            + "".join(f"scene s{i}\n  turn down\n" for i in range(2, 7))
        )
        page = timeline.to_html(*compiled(body))
        self.assertNotIn("svg { display: block; max-width: 100%", page)
        self.assertIn("body { background: #0b0b0b; }", page)
        self.assertNotIn("usual place of the inciting incident", page)
        self.assertIn("usual inciting incident", page)
        # Rotated CJK scene label is truncated by display width and given top headroom.
        match = re.search(r'y="([0-9.]+)"[^>]*rotate\(-35[^)]+\)"><title>[^<]+</title>([^<]+)</text>', page)
        self.assertIsNotNone(match)
        self.assertGreaterEqual(float(match.group(1)), 86.0)
        self.assertLessEqual(_width(match.group(2)), 16)
        self.assertIn("christopher… (protagonist)", page)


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
