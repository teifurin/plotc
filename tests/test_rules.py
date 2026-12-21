"""Every diagnostic code: one outline that triggers it, one that does not."""

import unittest

from .helpers import check, codes

# Declarations shared by most cases, so each test shows only what matters.
HEAD = """\
character a
character b
prop gun
fact secret
question q
"""


def only(code, body):
    """Diagnostics with this code in HEAD + body."""
    return [d for d in check(HEAD + body) if d.code == code]


class NameTests(unittest.TestCase):
    def test_E002_undeclared(self):
        [error] = only("E002", "scene s\n  cast a, bb\n")
        self.assertEqual(error.message, "`bb` is not declared")
        self.assertEqual(error.help, "declare it with `character bb`")

    def test_E002_suggests_a_close_name_of_the_right_kind(self):
        [error] = only("E002", "scene s\n  setup gunn\n")
        self.assertEqual(error.help, "did you mean `gun`?")

    def test_E002_reports_subject_and_target(self):
        self.assertEqual(len(only("E002", "scene s\n  x learns y\n")), 2)

    def test_declaration_may_follow_use(self):
        self.assertNotIn("E002", codes("scene s\n  cast late\ncharacter late\n"))

    def test_E003_duplicate_declaration(self):
        [error] = only("E003", "prop a\n")
        self.assertEqual(error.notes[0].text, "first declared here as a character")

    def test_E003_duplicate_scene_title_and_turn(self):
        text = 'story "x"\nstory "y"\nscene s\n  turn up\n  turn down\nscene s\n'
        self.assertEqual(len(only("E003", text)), 3)

    def test_E004_wrong_kind(self):
        [error] = only("E004", "scene s\n  setup a\n")
        self.assertEqual(error.message, "`a` is a character, but a prop is needed here")

    def test_E004_protagonist_must_be_a_character(self):
        self.assertEqual(len(only("E004", "protagonist gun\n")), 1)

    def test_a_bad_reference_is_reported_once(self):
        # The broken `payoff` is dropped, so E005 does not pile on.
        self.assertEqual(codes("scene s\n  beat midpoint\n  payoff nothing\n"), ["W106", "E002"])


class SetupTests(unittest.TestCase):
    def test_E005_never_set_up(self):
        [error] = only("E005", "scene s\n  payoff gun\n")
        self.assertEqual(error.message, "`gun` is paid off but never set up")

    def test_E005_set_up_too_late(self):
        [error] = only("E005", "scene s\n  payoff gun\nscene t\n  setup gun\n")
        self.assertEqual(error.message, "`gun` is paid off before it is set up")
        self.assertEqual(error.notes[0].span.line, 9)

    def test_setup_then_payoff_is_clean(self):
        body = "scene s\n  setup gun\nscene t\n  payoff gun\n"
        for code in ("E005", "W101", "W111"):
            self.assertEqual(only(code, body), [])

    def test_W101_never_paid_off(self):
        [warning] = only("W101", "scene s\n  setup gun\n  setup gun\n")
        self.assertEqual(warning.primary.span.line, 7)

    def test_W111_same_scene(self):
        self.assertEqual(len(only("W111", "scene s\n  setup gun\n  payoff gun\n")), 1)

    def test_W111_not_when_also_set_up_earlier(self):
        body = "scene s\n  setup gun\nscene t\n  setup gun\n  payoff gun\n"
        self.assertEqual(only("W111", body), [])

    def test_E008_answer_before_raise(self):
        self.assertEqual(len(only("E008", "scene s\n  answer q\nscene t\n  raise q\n")), 1)

    def test_W102_never_answered(self):
        self.assertEqual(len(only("W102", "scene s\n  raise q\n")), 1)
        self.assertEqual(only("W102", "scene s\n  raise q\n  answer q\n"), [])


class DeathTests(unittest.TestCase):
    def test_E006_in_a_later_cast(self):
        [error] = only("E006", "scene s\n  a dies\nscene t\n  cast a, b\n")
        self.assertEqual((error.primary.span.line, error.notes[0].span.line), (9, 7))

    def test_E006_acting_later_in_the_same_scene(self):
        self.assertEqual(len(only("E006", "scene s\n  a dies\n  a learns secret\n")), 1)

    def test_E006_once_per_character(self):
        body = "scene s\n  a dies\nscene t\n  cast a\nscene u\n  cast a\n"
        self.assertEqual(len(only("E006", body)), 1)

    def test_alive_until_the_death_line(self):
        self.assertEqual(only("E006", "scene s\n  cast a\n  a learns secret\n  a dies\n"), [])

    def test_allow_E006_only_excuses_that_line(self):
        body = (
            "scene s\n  a dies\n"
            "scene flashback\n  cast a # plotc: allow E006\n"
            "scene later\n  cast a\n"
        )
        [error] = only("E006", body)
        self.assertEqual(error.primary.span.line, 11)


class KnowledgeTests(unittest.TestCase):
    def test_E007_never_learned(self):
        [error] = only("E007", "scene s\n  a uses secret\n")
        self.assertEqual(error.help, "add `a learns secret` to an earlier scene")

    def test_E007_learned_too_late(self):
        [error] = only("E007", "scene s\n  a uses secret\n  a learns secret\n")
        self.assertEqual(error.notes[0].text, "`a` only learns it here")

    def test_E007_names_who_does_know(self):
        [error] = only("E007", "scene s\n  b learns secret\n  a uses secret\n")
        self.assertEqual(error.help, "at this point it is known only to `b`")

    def test_knowledge_is_per_character(self):
        body = "scene s\n  a learns secret\n  a uses secret\n  b uses secret\n"
        self.assertEqual([e.primary.span.line for e in only("E007", body)], [9])

    def test_W104_learned_and_never_used(self):
        self.assertEqual(len(only("W104", "scene s\n  a learns secret\n  b learns secret\n")), 1)
        self.assertEqual(only("W104", "scene s\n  a learns secret\n  a uses secret\n"), [])


class UnusedTests(unittest.TestCase):
    def test_W103_for_each_kind(self):
        found = only("W103", "")
        self.assertEqual(len(found), 5)
        self.assertEqual(found[0].message, "character `a` never appears in a scene")
        self.assertEqual(found[2].message, "prop `gun` is never used")

    def test_naming_the_protagonist_is_not_an_appearance(self):
        names = [d.primary.span.line for d in only("W103", "protagonist a\n")]
        self.assertIn(1, names)

    def test_W105_not_for_a_scene_with_a_rejected_line(self):
        # The author meant something here; "changes nothing" would be noise.
        self.assertEqual(only("W105", "scene s\n  payof gun\n"), [])
        self.assertEqual(only("W105", "scene s\n  setup nothing\n"), [])

    def test_W105_idle_scene(self):
        self.assertEqual(len(only("W105", "scene s\n  cast a\n")), 1)
        self.assertEqual(only("W105", "scene s\n  turn up\n"), [])
        self.assertEqual(only("W105", "scene s\n  a changes\n"), [])

    def test_top_level_error_after_scene_does_not_hide_W105(self):
        self.assertEqual(len(only("W105", "scene s\n  cast a\nprotagonist nobody\n")), 1)
        self.assertEqual(len(only("W105", "scene s\n  cast a\nscene s\n")), 2)
        self.assertEqual(len(only("W105", "scene s\n  cast a\ncharacter 9lives\n")), 1)


def scenes(count, beats):
    """`count` scenes; `beats` maps a 1-based scene number to a beat name."""
    lines = []
    for number in range(1, count + 1):
        lines.append(f"scene s{number}")
        if number in beats:
            lines.append(f"  beat {beats[number]}")
        lines.append("  turn " + ("up" if number % 2 else "down"))
    return "\n".join(lines) + "\n"


class BeatTests(unittest.TestCase):
    GOOD = {2: "inciting-incident", 5: "midpoint", 9: "climax"}

    def test_well_placed_beats_are_clean(self):
        self.assertEqual(codes(scenes(10, self.GOOD)), [])

    def test_E009_unknown_beat(self):
        [error] = [d for d in check("scene s\n  beat mid-point\n") if d.code == "E009"]
        self.assertEqual(error.help, "did you mean `midpoint`?")

    def test_W106_none_marked(self):
        [warning] = [d for d in check(scenes(3, {})) if d.code == "W106"]
        self.assertEqual(warning.message, "no structural beats are marked")

    def test_W106_lists_what_is_missing(self):
        [warning] = [d for d in check(scenes(3, {1: "midpoint"})) if d.code == "W106"]
        self.assertEqual(warning.message, "the story has no `inciting-incident` and no `climax`")

    def test_no_beat_warning_without_scenes(self):
        self.assertEqual(codes("character a\n"), ["W103"])

    def test_W107_out_of_order(self):
        beats = {2: "midpoint", 3: "inciting-incident", 4: "climax"}
        [warning] = [d for d in check(scenes(4, beats)) if d.code == "W107"]
        self.assertEqual(warning.message, "beat `inciting-incident` comes after `midpoint`")

    def test_W107_marked_twice(self):
        beats = {1: "inciting-incident", 2: "midpoint", 3: "midpoint", 4: "climax"}
        [warning] = [d for d in check(scenes(4, beats)) if d.code == "W107"]
        self.assertEqual(warning.message, "beat `midpoint` is marked twice")

    def test_W108_late_inciting_incident_and_early_climax(self):
        beats = {5: "inciting-incident", 6: "midpoint", 7: "climax"}
        found = [d.message for d in check(scenes(12, beats)) if d.code == "W108"]
        self.assertEqual(
            found,
            [
                "`inciting-incident` falls 38% of the way through the story",
                "`climax` falls 54% of the way through the story",
            ],
        )

    def test_W108_needs_enough_scenes(self):
        beats = {1: "inciting-incident", 2: "midpoint", 3: "climax", 4: "resolution"}
        self.assertNotIn("W108", codes(scenes(5, beats)))

    def test_W108_boundary_percentage_is_not_contradictory(self):
        beats = {21: "inciting-incident", 34: "midpoint", 60: "climax"}
        [warning] = [d for d in check(scenes(68, beats)) if d.code == "W108"]
        self.assertNotIn("falls 30% ", warning.message)
        self.assertIn("30.1%", warning.message)


class ProtagonistTests(unittest.TestCase):
    def test_W109_flat_arc(self):
        self.assertEqual(len(only("W109", "protagonist a\nscene s\n  cast a\n")), 1)
        self.assertEqual(only("W109", "protagonist a\nscene s\n  a changes\n"), [])

    def test_W109_someone_else_changing_does_not_count(self):
        self.assertEqual(len(only("W109", "protagonist a\nscene s\n  b changes\n")), 1)

    def test_W110_absent_from_climax(self):
        body = "protagonist a\nscene s\n  beat climax\n  cast b\n"
        self.assertEqual(len(only("W110", body)), 1)
        self.assertEqual(only("W110", body.replace("cast b", "cast a, b")), [])

    def test_no_protagonist_no_check(self):
        self.assertEqual(only("W109", "scene s\n  beat climax\n  cast b\n"), [])


class TurnTests(unittest.TestCase):
    @staticmethod
    def turns(*directions):
        return "".join(f"scene s{i}\n  turn {d}\n" for i, d in enumerate(directions))

    def test_W112_four_in_a_row(self):
        [warning] = only("W112", self.turns("up", "down", "down", "down", "down", "down", "up"))
        self.assertEqual(warning.message, "5 scenes in a row turn `down`")

    def test_three_in_a_row_is_fine(self):
        self.assertEqual(only("W112", self.turns("up", "up", "up", "down", "down", "down")), [])

    def test_a_scene_without_a_turn_breaks_the_run(self):
        body = (
            "scene s1\n  turn up\nscene s2\n  turn up\n"
            "scene gap\n  a changes\n"
            "scene s3\n  turn up\nscene s4\n  turn up\n"
        )
        self.assertEqual(only("W112", body), [])

    def test_run_at_the_end_of_the_story(self):
        self.assertEqual(len(only("W112", self.turns("up", "up", "up", "up"))), 1)


if __name__ == "__main__":
    unittest.main()
