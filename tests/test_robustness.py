"""plotc must never crash, whatever it is given."""

import io
import json
import pathlib
import random
import subprocess
import sys
import unittest
from unittest import mock

from plotc import cli, explain, render, timeline
from plotc.compiler import compile_source
from plotc.source import SourceError, SourceFile

from .helpers import run_cli

ROOT = pathlib.Path(__file__).resolve().parent.parent
MEDEA = str(ROOT / "examples" / "medea.plot")
CINDERELLA = str(ROOT / "examples" / "cinderella.plot")

FRAGMENTS = (
    "story protagonist character prop fact question act scene beat cast setup payoff "
    "raise answer turn learns uses dies changes up down midpoint climax a b gun q "
    '" , # : - 9 \u00e9 \u5c0f \U0001f600 \x1b[31m \u200b plotc: allow W101 E006'
).split(" ")


def undeclared(diagnostics):
    return [d for d in diagnostics if d.code == "E002"]


def compile_and_render(text):
    source = SourceFile.from_text("fuzz.plot", text)
    _, diagnostics = compile_source(source)
    renderer = render.TextRenderer(source, color=True)
    for diagnostic in diagnostics:
        renderer.render(diagnostic)
    renderer.summary(diagnostics)
    render.dump_json(render.to_json(source, diagnostics))
    return source, diagnostics


class FuzzTests(unittest.TestCase):
    def assert_sane(self, source, diagnostics):
        for d in diagnostics:
            self.assertIn(d.code, explain.EXPLANATIONS)
            for label in [d.primary] + d.notes:
                self.assertTrue(1 <= label.span.line <= len(source.lines))
                self.assertTrue(0 <= label.span.start <= label.span.end)

    def test_random_token_soup(self):
        rng = random.Random(2026)
        for _ in range(400):
            lines = [
                " ".join(rng.choice(FRAGMENTS) for _ in range(rng.randint(0, 6)))
                for _ in range(rng.randint(0, 40))
            ]
            self.assert_sane(*compile_and_render("\n".join(lines)))

    def test_mutated_examples(self):
        rng = random.Random(7)
        for path in sorted((ROOT / "examples").glob("*.plot")):
            original = path.read_text(encoding="utf-8")
            for _ in range(150):
                chars = list(original)
                for _ in range(rng.randint(1, 8)):
                    at = rng.randrange(len(chars))
                    action = rng.choice(("delete", "insert", "swap"))
                    if action == "delete":
                        del chars[at]
                    elif action == "insert":
                        chars.insert(at, rng.choice('" ,#\nx'))
                    else:
                        chars[at] = rng.choice('" ,#\nx')
                self.assert_sane(*compile_and_render("".join(chars)))

    def test_shuffled_lines(self):
        rng = random.Random(11)
        lines = pathlib.Path(MEDEA).read_text(encoding="utf-8").splitlines()
        for _ in range(100):
            rng.shuffle(lines)
            self.assert_sane(*compile_and_render("\n".join(lines)))


class InputTests(unittest.TestCase):
    def test_empty_file(self):
        self.assertEqual(compile_source(SourceFile.from_bytes("x", b""))[1], [])

    def test_only_comments_and_blank_lines(self):
        self.assertEqual(compile_source(SourceFile.from_bytes("x", b"\n# hi\n\n   \n"))[1], [])

    def test_byte_order_mark(self):
        source = SourceFile.from_bytes("x", b"\xef\xbb\xbfcharacter a\n")
        self.assertEqual([d.code for d in compile_source(source)[1]], ["W103"])

    def test_line_endings_give_the_same_line_numbers(self):
        text = "character a\nscene s\n  cast b\n"
        for ending in ("\n", "\r\n", "\r"):
            source = SourceFile.from_bytes("x", text.replace("\n", ending).encode())
            error = [d for d in compile_source(source)[1] if d.code == "E002"][0]
            self.assertEqual(error.primary.span.line, 3, repr(ending))

    def test_tabs_keep_columns(self):
        source = SourceFile.from_bytes("x", b"scene s\n\tcast\tb\n")
        error = [d for d in compile_source(source)[1] if d.code == "E002"][0]
        self.assertEqual(error.primary.span.start, 6)

    def test_binary_and_bad_encodings_are_refused(self):
        for data in (b"scene\x00s", b"\xff\xfe\x00\x00", b"caf\xe9", bytes(range(256))):
            with self.assertRaises(SourceError):
                SourceFile.from_bytes("x", data)

    def test_oversized_file_is_refused(self):
        with self.assertRaises(SourceError):
            SourceFile.from_bytes("x", b"#" * 5_000_001)

    def test_very_long_line_is_windowed(self):
        text = "scene s\n  cast " + ", ".join(f"nobody{i}" for i in range(20_000)) + "\n"
        source, diagnostics = compile_and_render(text)
        errors = undeclared(diagnostics)
        self.assertEqual(len(errors), 20_000)
        shown = render.TextRenderer(source).render(errors[10_000])
        self.assertLess(max(len(line) for line in shown.splitlines()), 160)
        self.assertIn("nobody10000", shown)

    def test_many_lines(self):
        text = "character a\n" + "".join(f"scene s{i}\n  cast a\n  turn up\n" for i in range(5_000))
        compile_and_render(text)

    def test_many_declarations_and_unknown_names_stay_fast(self):
        import time

        decls = "".join(f"character c{i:04d}\n" for i in range(3_000))
        uses = "scene s\n" + "".join(f"  cast u{i:04d}\n" for i in range(3_000))
        started = time.perf_counter()
        _, diagnostics = compile_source(SourceFile.from_text("big.plot", decls + uses))
        elapsed = time.perf_counter() - started
        self.assertEqual(len(undeclared(diagnostics)), 3_000)
        self.assertLess(elapsed, 2.0)

    def test_many_paired_events_stay_fast(self):
        import time

        text = (
            "prop gun\nscene a\n"
            + "  setup gun\n" * 15_000
            + "scene b\n"
            + "  payoff gun\n" * 15_000
        )
        started = time.perf_counter()
        _, diagnostics = compile_source(SourceFile.from_text("pairs.plot", text))
        elapsed = time.perf_counter() - started
        self.assertEqual([d.code for d in diagnostics], ["W106"])
        self.assertLess(elapsed, 2.0)

    def test_large_timeline_stays_fast(self):
        import time

        decls = "".join(f"character c{i}\n" for i in range(400))
        body = "".join(f"scene s{i}\n  cast c{i % 400}\n  turn up\n" for i in range(400))
        started = time.perf_counter()
        story, diagnostics = compile_source(SourceFile.from_text("chart.plot", decls + body))
        timeline.to_text(story, diagnostics)
        timeline.to_html(story, diagnostics)
        self.assertLess(time.perf_counter() - started, 2.0)

    def test_escape_sequences_do_not_reach_the_terminal(self):
        source, diagnostics = compile_and_render("\x1b[2Jevil \x07thing\n")
        shown = render.TextRenderer(source).render(diagnostics[0])
        self.assertNotIn("\x1b", shown)
        self.assertNotIn("\x07", shown)


class RenderTests(unittest.TestCase):
    def test_caret_sits_under_the_name(self):
        source, diagnostics = compile_and_render("scene s\n  cast ghost\n")
        [error] = undeclared(diagnostics)
        lines = render.TextRenderer(source).render(error).splitlines()
        self.assertEqual(lines[3], "2 |   cast ghost")
        self.assertEqual(lines[4], "  |        ^^^^^ no character has this name")

    def test_wide_characters_are_two_columns(self):
        source, diagnostics = compile_and_render("character 小红帽\nscene 森林\n  cast 小红帽, 狼\n")
        error = [d for d in diagnostics if d.code == "E002"][0]
        lines = render.TextRenderer(source).render(error).splitlines()
        # `  cast 小红帽, ` is 9 narrow and 3 wide characters: 15 columns.
        self.assertEqual(lines[4], "  | " + " " * 15 + "^^ no character has this name")

    def test_combining_marks_take_zero_columns(self):
        source, diagnostics = compile_and_render("character rene\u0301\nscene s\n  cast rene\u0301, ghost\n")
        [error] = undeclared(diagnostics)
        lines = render.TextRenderer(source).render(error).splitlines()
        # `  cast rene\u0301, ` has 14 code points, 1 combining mark: 13 terminal columns.
        self.assertEqual(lines[4], "  | " + " " * 13 + "^^^^^ no character has this name")

    def test_gutter_grows_with_the_line_number(self):
        source, diagnostics = compile_and_render("\n" * 99 + "scene s\n  cast ghost\n")
        error = [d for d in diagnostics if d.code == "E002"][0]
        lines = render.TextRenderer(source).render(error).splitlines()
        self.assertEqual(lines[1], "   --> fuzz.plot:101:8")
        self.assertTrue(lines[3].startswith("101 | "))

    def test_color_is_off_unless_asked(self):
        source, diagnostics = compile_and_render("scene s\n  cast ghost\n")
        [error] = undeclared(diagnostics)
        self.assertNotIn("\x1b", render.TextRenderer(source).render(error))
        self.assertIn("\x1b[31;1m", render.TextRenderer(source, color=True).render(error))


class CommandLineTests(unittest.TestCase):
    def test_clean_file_exits_0(self):
        status, out, err = run_cli("check", CINDERELLA)
        self.assertEqual((status, err), (0, ""))
        self.assertIn("no problems found", out)

    def test_errors_exit_1(self):
        status, out, _ = run_cli("check", MEDEA)
        self.assertEqual(status, 1)
        self.assertIn("error[E005]", out)

    def test_warnings_exit_0_unless_strict(self):
        with mock.patch("sys.stdin", mock.Mock(buffer=io.BytesIO(b"character a\n"))):
            self.assertEqual(run_cli("check", "-")[0], 0)
        with mock.patch("sys.stdin", mock.Mock(buffer=io.BytesIO(b"character a\n"))):
            status, out, _ = run_cli("check", "--strict", "-")
        self.assertEqual(status, 1)
        self.assertIn("<stdin>:1:11", out)

    def test_unreadable_input_exits_2_and_explains(self):
        for path in ("no/such/file.plot", str(ROOT), str(ROOT / ".git" / "index")):
            status, out, err = run_cli("check", path)
            self.assertEqual(status, 2, path)
            self.assertTrue(err.startswith("plotc: "), err)
            self.assertNotIn("Traceback", err)

    def test_one_bad_file_does_not_stop_the_others(self):
        status, out, err = run_cli("check", "missing.plot", CINDERELLA)
        self.assertEqual(status, 2)
        self.assertIn("no problems found", out)

    def test_wildcards_are_expanded_for_shells_that_do_not(self):
        status, out, err = run_cli("check", str(ROOT / "examples" / "*.plot"))
        self.assertEqual((status, err), (1, ""))
        self.assertEqual(out.count("no problems found"), 2)
        status, _, err = run_cli("check", str(ROOT / "examples" / "*.nothing"))
        self.assertEqual(status, 2)

    def test_json_output(self):
        status, out, _ = run_cli("check", "--format", "json", MEDEA, CINDERELLA)
        [entry] = json.loads(out)
        self.assertEqual(status, 1)
        self.assertEqual((entry["code"], entry["severity"], entry["line"], entry["column"]), ("E005", "error", 76, 3))

    def test_explain(self):
        self.assertIn("Chekhov", run_cli("explain", "w101")[1])
        self.assertEqual(len(run_cli("explain")[1].splitlines()), len(explain.EXPLANATIONS))
        self.assertEqual(run_cli("explain", "E999")[0], 2)

    def test_bad_arguments_exit_2(self):
        for argv in ([], ["check"], ["frobnicate"], ["check", "--format", "xml", MEDEA]):
            self.assertEqual(run_cli(*argv)[0], 2, argv)

    def test_every_code_in_the_source_is_explained(self):
        import re

        used = set()
        for path in (ROOT / "plotc").glob("*.py"):
            if path.name != "explain.py":
                used |= set(re.findall(r'"([EW]\d{3})"', path.read_text(encoding="utf-8")))
        self.assertEqual(used, set(explain.EXPLANATIONS))

    def test_real_process_with_piped_utf8(self):
        # The one test that starts a real interpreter: it covers `python -m`,
        # stdin, and output encoding when stdout is a pipe (cp936 or cp1252
        # on Windows unless plotc sets it).
        outline = 'character 小红帽 "é"\nscene 森林\n  cast 狼\n'.encode("utf-8")
        result = subprocess.run(
            [sys.executable, "-m", "plotc", "check", "-"],
            input=outline,
            capture_output=True,
            cwd=str(ROOT),
            timeout=60,
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, b"")
        self.assertIn("`狼` is not declared", result.stdout.decode("utf-8"))

    def test_oversized_stream_stops_reading_at_the_limit(self):
        class EndlessBytes:
            def read(self, size=-1):
                if size is None or size < 0:
                    raise AssertionError("unbounded read on stdin")
                return b"#" * size

        with mock.patch("sys.stdin", mock.Mock(buffer=EndlessBytes())):
            status, _, err = run_cli("check", "-")
        self.assertEqual(status, 2)
        self.assertIn("larger than 5 MB", err)

    def test_directory_is_reported_as_directory(self):
        status, _, err = run_cli("check", str(ROOT))
        self.assertEqual(status, 2)
        self.assertIn("directory", err.lower())

    def test_broken_pipe_on_small_output_is_silent(self):
        class ClosedPipe(io.StringIO):
            def flush(self):
                raise BrokenPipeError()

        with mock.patch("sys.stdout", ClosedPipe()):
            self.assertEqual(cli.main(["check", MEDEA]), 0)

    def test_color_always_enables_windows_ansi(self):
        fake_tty = mock.Mock(isatty=lambda: True)
        with mock.patch("os.name", "nt"), mock.patch("sys.stdout", fake_tty), mock.patch("os.system") as system:
            self.assertTrue(cli._wants_color("always"))
            system.assert_called_once_with("")


if __name__ == "__main__":
    unittest.main()
