"""Syntax: what parses, what does not, and how errors are reported."""

import unittest

from plotc import syntax
from plotc.lexer import tokenize
from plotc.parser import parse
from plotc.source import SourceFile

from .helpers import check, codes


def parse_text(text):
    return parse(SourceFile.from_text("test.plot", text))


class LexerTests(unittest.TestCase):
    def test_words_strings_and_commas(self):
        tokens = tokenize('cast a, b "two words"', 1).tokens
        self.assertEqual([t.text for t in tokens], ["cast", "a", ",", "b", "two words"])

    def test_comment_is_dropped(self):
        lexed = tokenize("setup gun # on the wall", 1)
        self.assertEqual([t.text for t in lexed.tokens], ["setup", "gun"])
        self.assertEqual(lexed.comment, " on the wall")

    def test_hash_inside_string_is_not_a_comment(self):
        lexed = tokenize('story "Take #1"', 1)
        self.assertEqual(lexed.tokens[1].text, "Take #1")
        self.assertIsNone(lexed.comment)

    def test_unterminated_string(self):
        lexed = tokenize('story "oops', 1)
        self.assertEqual((lexed.error.start, lexed.error.end), (6, 11))

    def test_spans_are_columns(self):
        token = tokenize("   setup gun", 7).tokens[1]
        self.assertEqual((token.span.line, token.span.start, token.span.end), (7, 9, 12))


class ParserTests(unittest.TestCase):
    def test_every_statement_form(self):
        program = parse_text(
            'story "T"\nprotagonist a\ncharacter a "A"\nprop p\nfact f\nquestion q\n'
            'act 1 "One"\nscene s "S"\nbeat midpoint\ncast a, a\nsetup p\npayoff p\n'
            "raise q\nanswer q\na learns f\na uses f\na dies\na changes \"how\"\nturn up\n"
        )
        self.assertEqual(program.diagnostics, [])
        self.assertEqual(len(program.statements), 19)

    def test_indentation_and_blank_lines_are_free(self):
        self.assertEqual(codes("\n\n   character a\n\nscene s\n        cast a\n  turn up\n"), ["W106"])

    def test_non_latin_names(self):
        found = codes('character 小红帽 "Little Red"\nscene 森林\n  cast 小红帽\n  turn down\n')
        self.assertEqual(found, ["W106"])

    def test_combining_marks_and_indic_scripts(self):
        import unicodedata

        rene = unicodedata.normalize("NFD", "rené")
        ginga = unicodedata.normalize("NFD", "ぎんが")
        text = (
            f"character {rene}\ncharacter {ginga}\ncharacter राम\n"
            f"scene आरम्भ\n  cast {rene}, {ginga}, राम\n  turn up\n"
        )
        self.assertEqual(codes(text), ["W106"])

    def test_recovers_and_reports_every_bad_line(self):
        program = parse_text('scen a\nstory\ncast a,\nturn sideways\n"x"\n')
        self.assertEqual([d.code for d in program.diagnostics], ["E001"] * 5)
        self.assertEqual([d.primary.span.line for d in program.diagnostics], [1, 2, 3, 4, 5])

    def test_suggests_the_keyword(self):
        [error] = parse_text("payof gun").diagnostics
        self.assertEqual(error.help, "did you mean `payoff`?")

    def test_suggests_the_verb(self):
        [error] = parse_text("mara lerns secret").diagnostics
        self.assertEqual(error.message, "unknown verb `lerns`")
        self.assertEqual(error.help, "did you mean `learns`?")

    def test_keyword_is_not_a_name(self):
        [error] = parse_text("character scene").diagnostics
        self.assertIn("keyword", error.message)

    def test_invalid_name(self):
        [error] = parse_text("prop 9lives").diagnostics
        self.assertIn("not a valid name", error.message)

    def test_missing_argument_points_past_the_line(self):
        [error] = parse_text("setup").diagnostics
        self.assertEqual(error.message, "expected the name of a prop")
        self.assertEqual(error.primary.span.start, 5)

    def test_trailing_junk(self):
        [error] = parse_text("turn up now").diagnostics
        self.assertIn("unexpected `now`", error.message)

    def test_statement_outside_a_scene(self):
        self.assertIn("E001", codes("character a\ncast a\n"))

    def test_action_statement_shape(self):
        [event] = parse_text("mara learns secret").statements
        self.assertIsInstance(event, syntax.Event)
        self.assertEqual((event.verb, event.subject.text, event.target.text), ("learns", "mara", "secret"))


class AllowTests(unittest.TestCase):
    OUTLINE = "prop gun\nscene a\n  beat midpoint\n  setup gun{}\n"

    def test_reported_without_allow(self):
        self.assertIn("W101", codes(self.OUTLINE.format("")))

    def test_allow_on_the_same_line(self):
        self.assertNotIn("W101", codes(self.OUTLINE.format("  # plotc: allow W101")))

    def test_allow_on_the_line_above(self):
        text = "prop gun\nscene a\n  beat midpoint\n  # plotc: allow W101\n  setup gun\n"
        self.assertNotIn("W101", codes(text))

    def test_allow_names_only_the_listed_codes(self):
        self.assertIn("W101", codes(self.OUTLINE.format("  # plotc: allow W102")))

    def test_allow_does_not_leak_to_other_lines(self):
        text = "prop gun\nprop knife\nscene a\n  setup gun # plotc: allow W101\n  setup knife\n"
        found = [d for d in check(text) if d.code == "W101"]
        self.assertEqual([d.primary.span.line for d in found], [5])

    def test_allow_does_not_leak_past_unterminated_string(self):
        text = '# plotc: allow W101\nstory "oops\nprop gun\nscene a\n  setup gun\n'
        self.assertIn("W101", codes(text))
        self.assertNotIn("E001", codes('# plotc: allow E001\nstory "oops\n'))


if __name__ == "__main__":
    unittest.main()
