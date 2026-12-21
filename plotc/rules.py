"""The checks that run on a resolved story.

Each rule reads the story in order, the way a compiler's flow analysis reads
a program, and returns the diagnostics it found. Rules do not depend on each
other. `plotc explain <code>` describes every code reported here.
"""

from __future__ import annotations

import bisect
from typing import Callable, Dict, List, Tuple

from . import syntax
from .diagnostics import Diagnostic, Label
from .model import BEATS, Scene, Story

REQUIRED_BEATS = ("inciting-incident", "midpoint", "climax")

# Where a beat should fall, as a fraction of the story's scenes.
BEAT_WINDOWS = {
    "inciting-incident": (0.0, 0.30),
    "midpoint": (0.35, 0.65),
    "climax": (0.70, 1.0),
}
# With fewer scenes than this, a position in percent means little.
MIN_SCENES_FOR_POSITIONS = 6

# This many scenes ending the same way in a row is flagged as monotone.
MONOTONE_RUN = 4


def _line(event: syntax.Event) -> int:
    return event.span.line


def check_setups(story: Story) -> List[Diagnostic]:
    """E005, W101, W111: a prop is set up, then paid off."""
    return _check_pairs(
        story,
        opening="setup",
        closing="payoff",
        unopened_code="E005",
        unopened=lambda n: f"`{n}` is paid off before it is set up",
        never_opened=lambda n: f"`{n}` is paid off but never set up",
        unclosed_code="W101",
        unclosed=lambda n: f"`{n}` is set up but never paid off",
        same_scene_code="W111",
    )


def check_questions(story: Story) -> List[Diagnostic]:
    """E008, W102: a question is raised, then answered."""
    return _check_pairs(
        story,
        opening="raise",
        closing="answer",
        unopened_code="E008",
        unopened=lambda n: f"`{n}` is answered before it is raised",
        never_opened=lambda n: f"`{n}` is answered but never raised",
        unclosed_code="W102",
        unclosed=lambda n: f"`{n}` is raised but never answered",
        same_scene_code=None,
    )


def _check_pairs(
    story: Story,
    opening: str,
    closing: str,
    unopened_code: str,
    unopened: Callable[[str], str],
    never_opened: Callable[[str], str],
    unclosed_code: str,
    unclosed: Callable[[str], str],
    same_scene_code,
) -> List[Diagnostic]:
    found: List[Diagnostic] = []
    opens: Dict[str, List[Tuple[Scene, syntax.Event]]] = {}
    for scene, event in story.events(opening):
        opens.setdefault(event.target.text, []).append((scene, event))
    closed = set()

    for scene, event in story.events(closing):
        name = event.target.text
        closed.add(name)
        all_opens = opens.get(name, [])
        if not all_opens:
            found.append(
                Diagnostic(
                    unopened_code,
                    never_opened(name),
                    Label(event.span, "nothing prepares the audience for this"),
                    help=f"add `{opening} {name}` to an earlier scene",
                )
            )
        elif _line(all_opens[0][1]) >= _line(event):
            found.append(
                Diagnostic(
                    unopened_code,
                    unopened(name),
                    Label(event.span, f"used here, in scene {scene.index + 1}"),
                    notes=[Label(all_opens[0][1].span, f"the first `{opening}` comes later, here")],
                )
            )
        elif same_scene_code and all_opens[0][0] is scene:
            found.append(
                Diagnostic(
                    same_scene_code,
                    f"`{name}` is set up and paid off in the same scene",
                    Label(event.span, "paid off here"),
                    notes=[Label(all_opens[0][1].span, "set up only a moment earlier")],
                    help="move the setup to an earlier scene so the audience can forget it",
                )
            )

    for name, events in opens.items():
        if name not in closed:
            scene, event = events[0]
            found.append(
                Diagnostic(
                    unclosed_code,
                    unclosed(name),
                    Label(event.span, f"introduced in scene {scene.index + 1} and never mentioned again"),
                    help=f"add `{closing} {name}` to a later scene, or cut this line",
                )
            )
    return found


def check_deaths(story: Story) -> List[Diagnostic]:
    """E006: a character who has died does not appear again."""
    found: List[Diagnostic] = []
    died: Dict[str, syntax.Event] = {}
    reported = set()
    for scene in story.scenes:
        deaths_here = {e.subject.span: e for e in scene.events if e.verb == "dies"}
        for name in scene.appearances():
            death = died.get(name.text)
            if (
                death is not None
                and name.text not in reported
                and "E006" not in story.allowed.get(name.span.line, ())
            ):
                reported.add(name.text)  # one report per character is enough
                found.append(
                    Diagnostic(
                        "E006",
                        f"`{name.text}` appears after dying",
                        Label(name.span, f"still in scene {scene.index + 1}"),
                        notes=[Label(death.span, "died here")],
                        help="for a flashback or a ghost, add `# plotc: allow E006` to this line",
                    )
                )
            if name.span in deaths_here:
                died.setdefault(name.text, deaths_here[name.span])
    return found


def check_knowledge(story: Story) -> List[Diagnostic]:
    """E007, W104: a character can only act on a fact they have learned."""
    found: List[Diagnostic] = []
    learned: Dict[str, Dict[str, syntax.Event]] = {}  # fact -> character -> first `learns`
    used = set()
    for _, event in story.events("learns"):
        learned.setdefault(event.target.text, {}).setdefault(event.subject.text, event)
    ordered_knowers = {
        fact: sorted((_line(e), c) for c, e in knowers.items())
        for fact, knowers in learned.items()
    }
    knower_lines = {fact: [line for line, _ in items] for fact, items in ordered_knowers.items()}

    for _, event in story.events("uses"):
        fact, who = event.target.text, event.subject.text
        used.add(fact)
        knowers = learned.get(fact, {})
        own = knowers.get(who)
        if own is not None and _line(own) < _line(event):
            continue
        diagnostic = Diagnostic(
            "E007",
            f"`{who}` uses `{fact}` without having learned it",
            Label(event.span, f"`{who}` does not know this yet"),
        )
        if own is not None:
            diagnostic.notes.append(Label(own.span, f"`{who}` only learns it here"))
        else:
            items = ordered_knowers.get(fact, [])
            cutoff = bisect.bisect_left(knower_lines.get(fact, []), _line(event))
            if cutoff == 0:
                diagnostic.help = f"add `{who} learns {fact}` to an earlier scene"
            elif cutoff <= 20:
                others = sorted(c for _, c in items[:cutoff])
                diagnostic.help = "at this point it is known only to " + ", ".join(
                    f"`{c}`" for c in others
                )
            else:
                sample = sorted(c for _, c in items[:5])
                listed = ", ".join(f"`{c}`" for c in sample)
                diagnostic.help = (
                    f"at this point it is known only to {listed} and {cutoff - 5} others"
                )
        found.append(diagnostic)

    for fact, knowers in learned.items():
        if fact not in used:
            first = min(knowers.values(), key=_line)
            found.append(
                Diagnostic(
                    "W104",
                    f"`{fact}` is learned but nobody ever acts on it",
                    Label(first.span, "this knowledge changes nothing"),
                    help=f"add `<character> uses {fact}` where it matters, or cut the reveal",
                )
            )
    return found


def check_unused(story: Story) -> List[Diagnostic]:
    """W103: everything declared is used somewhere."""
    found = []
    for symbol in story.symbols.values():
        if not symbol.references:
            what = "never appears in a scene" if symbol.kind == syntax.CHARACTER else "is never used"
            found.append(
                Diagnostic(
                    "W103",
                    f"{symbol.kind} `{symbol.name.text}` {what}",
                    Label(symbol.name.span, "declared here"),
                )
            )
    return found


def check_idle_scenes(story: Story) -> List[Diagnostic]:
    """W105: every scene changes something."""
    return [
        Diagnostic(
            "W105",
            f"scene `{scene.name.text}` changes nothing",
            Label(scene.name.span, "no event and no turn"),
            help="a scene should set something up, pay something off, reveal something, "
            "or end better or worse than it began (`turn up` / `turn down`)",
        )
        for scene in story.scenes
        if not scene.events and scene.turn is None and not scene.damaged
    ]


def check_beats(story: Story) -> List[Diagnostic]:
    """W106, W107, W108: the structural beats exist, in order, in place."""
    if not story.scenes:
        return []
    found: List[Diagnostic] = []
    anchor = story.title.span if story.title else story.scenes[0].name.span
    marks = [(scene, beat) for scene in story.scenes for beat in scene.beats]
    first: Dict[str, Tuple[Scene, syntax.Beat]] = {}

    latest = None  # the furthest beat reached so far
    for scene, beat in marks:
        name = beat.name.text
        if name in first:
            found.append(
                Diagnostic(
                    "W107",
                    f"beat `{name}` is marked twice",
                    Label(beat.span, "marked again here"),
                    notes=[Label(first[name][1].span, "first marked here")],
                )
            )
            continue
        first[name] = (scene, beat)
        if latest is not None and BEATS.index(name) < BEATS.index(latest.name.text):
            found.append(
                Diagnostic(
                    "W107",
                    f"beat `{name}` comes after `{latest.name.text}`",
                    Label(beat.span, "out of order"),
                    notes=[Label(latest.span, f"`{latest.name.text}` is already here")],
                    help="the order is: " + ", ".join(BEATS),
                )
            )
        else:
            latest = beat

    missing = [name for name in REQUIRED_BEATS if name not in first]
    if not marks:
        found.append(
            Diagnostic(
                "W106",
                "no structural beats are marked",
                Label(anchor),
                help="mark at least " + ", ".join(f"`beat {b}`" for b in REQUIRED_BEATS),
            )
        )
    elif missing:
        found.append(
            Diagnostic(
                "W106",
                "the story has no " + " and no ".join(f"`{b}`" for b in missing),
                Label(anchor),
                help="add `beat <name>` to the scene where it happens",
            )
        )

    total = len(story.scenes)
    if total >= MIN_SCENES_FOR_POSITIONS:
        for name, (low, high) in BEAT_WINDOWS.items():
            if name not in first:
                continue
            scene, beat = first[name]
            position = (scene.index + 0.5) / total
            if not low <= position <= high:
                shown = f"{position:.0%}"
                for decimals in (1, 2, 3, 4):
                    if float(shown[:-1]) not in (low * 100, high * 100):
                        break
                    shown = f"{position:.{decimals}%}"
                found.append(
                    Diagnostic(
                        "W108",
                        f"`{name}` falls {shown} of the way through the story",
                        Label(beat.span, f"scene {scene.index + 1} of {total}"),
                        help=f"it usually falls between {low:.0%} and {high:.0%}",
                    )
                )
    return found


def check_protagonist(story: Story) -> List[Diagnostic]:
    """W109, W110: the protagonist changes, and is there for the climax."""
    if story.protagonist is None:
        return []
    found = []
    hero = story.protagonist.name.text
    if not any(e.subject.text == hero for _, e in story.events("changes")):
        found.append(
            Diagnostic(
                "W109",
                f"the protagonist `{hero}` never changes",
                Label(story.protagonist.span, "no scene has " f"`{hero} changes`"),
                help="a flat arc can be a choice; if it is, add `# plotc: allow W109`",
            )
        )
    for scene in story.scenes:
        for beat in scene.beats:
            if beat.name.text == "climax" and not scene.has(hero):
                found.append(
                    Diagnostic(
                        "W110",
                        f"the protagonist `{hero}` is not in the climax",
                        Label(beat.span, f"`{hero}` is not in this scene"),
                    )
                )
    return found


def check_turns(story: Story) -> List[Diagnostic]:
    """W112: scenes do not end the same way too many times in a row."""
    found = []
    run: List[syntax.Turn] = []

    def flush() -> None:
        if len(run) >= MONOTONE_RUN:
            found.append(
                Diagnostic(
                    "W112",
                    f"{len(run)} scenes in a row turn `{run[0].direction}`",
                    Label(run[-1].span, "the run ends here"),
                    notes=[Label(run[0].span, "the run starts here")],
                    help="alternate gains and losses to keep the outcome in doubt",
                )
            )

    for scene in story.scenes:
        if scene.turn is not None and run and scene.turn.direction == run[0].direction:
            run.append(scene.turn)
        else:
            flush()
            run = [scene.turn] if scene.turn is not None else []
    flush()
    return found


ALL_RULES = (
    check_setups,
    check_questions,
    check_deaths,
    check_knowledge,
    check_unused,
    check_idle_scenes,
    check_beats,
    check_protagonist,
    check_turns,
)
