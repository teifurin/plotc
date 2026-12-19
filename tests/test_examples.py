"""The example outlines produce exactly the output recorded in tests/expected.

To record new output after an intended change:

    PLOTC_UPDATE=1 python -m unittest tests.test_examples
"""

import os
import pathlib
import unittest

from plotc import render, timeline
from plotc.compiler import compile_source
from plotc.source import SourceFile

ROOT = pathlib.Path(__file__).resolve().parent.parent
EXAMPLES = sorted((ROOT / "examples").glob("*.plot"))


def report(path):
    """What `plotc check examples/<name>.plot --color never` prints."""
    source = SourceFile.from_bytes(f"examples/{path.name}", path.read_bytes())
    _, diagnostics = compile_source(source)
    renderer = render.TextRenderer(source)
    parts = [renderer.render(d) + "\n" for d in diagnostics]
    return "\n".join(parts + [renderer.summary(diagnostics)]) + "\n"


class ExampleTests(unittest.TestCase):
    def test_there_are_examples(self):
        self.assertGreaterEqual(len(EXAMPLES), 4)

    def test_output_matches_the_recorded_output(self):
        for path in EXAMPLES:
            expected = ROOT / "tests" / "expected" / (path.stem + ".txt")
            actual = report(path)
            if os.environ.get("PLOTC_UPDATE"):
                expected.write_text(actual, encoding="utf-8", newline="\n")
            with self.subTest(example=path.name):
                self.assertEqual(actual, expected.read_text(encoding="utf-8"))

    def test_published_timelines_are_current(self):
        # docs/<name>.html is what `plotc timeline --html` writes today.
        for path in EXAMPLES:
            source = SourceFile.from_bytes(f"examples/{path.name}", path.read_bytes())
            story, diagnostics = compile_source(source)
            actual = timeline.to_html(story, diagnostics)
            published = ROOT / "docs" / (path.stem + ".html")
            if os.environ.get("PLOTC_UPDATE"):
                published.write_text(actual, encoding="utf-8", newline="\n")
            with self.subTest(example=path.name):
                self.assertEqual(actual, published.read_text(encoding="utf-8"))

    def test_the_classics_are_judged_as_documented(self):
        counts = {}
        for path in EXAMPLES:
            source = SourceFile.from_bytes(path.name, path.read_bytes())
            counts[path.stem] = [d.code for d in compile_source(source)[1]]
        self.assertEqual(counts["cinderella"], [])
        self.assertEqual(counts["romeo-and-juliet"], [])
        self.assertEqual(counts["medea"], ["E005"])


if __name__ == "__main__":
    unittest.main()
