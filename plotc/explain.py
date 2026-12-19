"""Long-form explanations of every diagnostic code (`plotc explain E005`).

Each entry is: a one-line title, what is wrong and why it matters, the
programming mistake it corresponds to, and the smallest outline that shows it.
"""

from __future__ import annotations

from typing import Optional

EXPLANATIONS = {
    "E001": """syntax error

The line is not a statement plotc knows. One line is one statement:

  story "Title"                 the title
  protagonist <character>       who the story is about
  character|prop|fact|question <name> ["description"]
  act <number>                  starts an act
  scene <name> ["title"]        starts a scene; the lines below belong to it
    beat <beat>                 opening, inciting-incident, lock-in, midpoint,
                                crisis, climax, resolution
    cast <character>, ...       who is in the scene
    setup <prop>                plant something / payoff <prop>: use it
    raise <question>            open a question / answer <question>: close it
    <character> learns <fact>   / <character> uses <fact>
    <character> dies            / <character> changes ["how"]
    turn up|down                the scene ends better or worse than it began

Text after `#` is a comment. Indentation is free.""",
    "E002": """undeclared name

A scene mentions a name that was never declared. Usually a typo, and plotc
suggests the closest declared name.

In code: use of an undeclared identifier.

  character vance
  scene a
    cast vanse        # error: `vanse` is not declared""",
    "E003": """declared twice

Two declarations share a name, or a scene has two titles, two turns, and so
on. Names are shared across characters, props, facts and questions.

In code: redefinition of a symbol.""",
    "E004": """wrong kind of name

The name exists, but it is the wrong kind of thing for this statement: only a
prop can be set up, only a character can die, only a fact can be learned.

In code: a type error.

  character gun
  scene a
    setup gun         # error: `gun` is a character, but a prop is needed""",
    "E005": """payoff without an earlier setup

Something decides the story, and the audience was never shown it beforehand.
When it happens at the end this is the deus ex machina that Aristotle
complains about in the Poetics: the resolution must come out of the plot.

In code: a variable is read before it is assigned.

  prop chariot
  scene escape
    payoff chariot    # error: never set up""",
    "E006": """a character appears after dying

A character is in a scene, or does something, after a `dies` statement.

In code: use after free.

For a flashback, a ghost or a body, silence the line on purpose:

  cast hamlet, ghost  # plotc: allow E006""",
    "E007": """a character uses a fact they have not learned

`<character> uses <fact>` means the character acts on that knowledge, so the
outline must show them learning it first. plotc tracks what every character
knows scene by scene and tells you who did know it at that point.

In code: reading an uninitialised variable, found by definite-assignment
analysis.

  fact code "the safe combination"
  scene vault
    mara uses code    # error: `mara` does not know this yet""",
    "E008": """a question is answered before it is raised

`answer` closes a dramatic question that no earlier scene opened, so the
audience gets an answer it was not waiting for.

In code: closing a handle that was never opened.""",
    "E009": """unknown beat

`beat` takes one of: opening, inciting-incident, lock-in, midpoint, crisis,
climax, resolution.""",
    "W101": """a prop is set up but never paid off

Chekhov's gun: if a rifle hangs on the wall in the first act, it must go off
by the third. The audience was told to remember this, and nothing came of it.

In code: an unused variable.

  prop revolver
  scene a
    setup revolver    # warning: never paid off""",
    "W102": """a question is raised but never answered

A dramatic question is opened and the story ends without closing it.

In code: a resource leak, a file opened and never closed.

An ending that is open on purpose can say so: `# plotc: allow W102`.""",
    "W103": """declared but never used

A character who is in no scene, or a prop, fact or question that no scene
mentions. Either the outline is unfinished or the declaration is left over
from an earlier draft.

In code: dead code.""",
    "W104": """a fact is learned but nobody acts on it

A reveal that changes no one's behaviour is information, not story.

In code: a dead store, a value that is written and never read.""",
    "W105": """a scene changes nothing

The scene has no event and no turn. Nothing is set up or paid off, nobody
learns or changes, and it ends neither better nor worse than it began.

In code: a no-op, a statement with no effect.""",
    "W106": """a structural beat is missing

plotc expects at least an inciting incident, a midpoint and a climax. Mark
them with `beat <name>` inside the scene where they happen.

In code: a function with no return statement.""",
    "W107": """beats are out of order, or one is marked twice

The beats come in a fixed order: opening, inciting-incident, lock-in,
midpoint, crisis, climax, resolution.""",
    "W108": """a beat is far from its usual position

In stories of six scenes or more, plotc compares where a beat falls with
where it usually falls: the inciting incident in the first 30%, the midpoint
between 35% and 65%, the climax in the last 30%. A late inciting incident
means a slow start; an early climax means a long tail.

This is a convention, not a law. Silence it with `# plotc: allow W108`.""",
    "W109": """the protagonist never changes

No scene has `<protagonist> changes`. Most stories are about someone who is
not the same at the end.

A flat arc can be a choice (the hero who changes the world instead). If it
is, write `protagonist ella  # plotc: allow W109`.""",
    "W110": """the protagonist is not in the climax

The scene marked `beat climax` does not include the protagonist, so someone
else resolves the story for them.""",
    "W111": """a prop is set up and paid off in the same scene

A setup works because the audience has time to forget it. Planting something
a moment before it is used is a setup in name only.""",
    "W112": """too many scenes in a row end the same way

Four or more consecutive scenes all `turn up` or all `turn down`. When every
scene goes the same way the outcome stops being in doubt.""",
}


def index() -> str:
    """One line per code."""
    return "\n".join(
        f"{code}  {text.splitlines()[0]}" for code, text in sorted(EXPLANATIONS.items())
    )


def explain(code: str) -> Optional[str]:
    code = code.strip().upper()
    text = EXPLANATIONS.get(code)
    return None if text is None else f"{code}: {text}"
