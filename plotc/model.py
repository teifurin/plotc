"""Name resolution: turn statements into a story with a symbol table.

This is the compiler's semantic pass. Every name is looked up and checked for
kind here. A reference that fails is reported once and left out of the story,
so the rules that run afterwards never pile more errors on the same mistake.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from . import syntax
from .diagnostics import Diagnostic, Label
from .parser import Program
from .source import Span

# Structural beats in the order a story reaches them.
BEATS = (
    "opening",
    "inciting-incident",
    "lock-in",
    "midpoint",
    "crisis",
    "climax",
    "resolution",
)

# Bound total fuzzy-matching work so hostile files with thousands of typos
# finish in milliseconds instead of minutes.
_MAX_FUZZY_LEN = 64
_MAX_FUZZY_CANDIDATES = 50_000


@dataclass
class Symbol:
    kind: str
    name: syntax.Name  # where it was declared
    label: Optional[str]
    references: List[Span] = field(default_factory=list)


@dataclass
class Scene:
    index: int  # 0-based position in the story
    name: syntax.Name
    title: Optional[str]
    act: Optional[str]
    beats: List[syntax.Beat] = field(default_factory=list)
    cast: List[syntax.Name] = field(default_factory=list)
    events: List[syntax.Event] = field(default_factory=list)
    turn: Optional[syntax.Turn] = None
    # True when a line of this scene was rejected. The scene is then
    # incomplete, and rules about what it lacks would be noise.
    damaged: bool = False

    def appearances(self) -> List[syntax.Name]:
        """Every mention of a character in this scene, in source order."""
        names = self.cast + [e.subject for e in self.events if e.subject is not None]
        return sorted(names, key=lambda name: (name.span.line, name.span.start))

    def has(self, character: str) -> bool:
        return any(name.text == character for name in self.appearances())


@dataclass
class Story:
    title: Optional[syntax.Title] = None
    protagonist: Optional[syntax.Protagonist] = None
    symbols: Dict[str, Symbol] = field(default_factory=dict)
    scenes: List[Scene] = field(default_factory=list)
    allowed: Dict[int, Set[str]] = field(default_factory=dict)

    def events(self, *verbs: str) -> List[Tuple[Scene, syntax.Event]]:
        """All events with one of these verbs, in story order."""
        return [(s, e) for s in self.scenes for e in s.events if e.verb in verbs]


def build(program: Program) -> Tuple[Story, List[Diagnostic]]:
    builder = _Builder()
    builder.story.allowed = dict(program.allowed)
    builder.declare_all(program.statements)
    for statement in program.statements:
        builder.add(statement)
    return builder.story, builder.diagnostics


class _Builder:
    def __init__(self) -> None:
        self.story = Story()
        self.diagnostics: List[Diagnostic] = []
        self.scene: Optional[Scene] = None
        self.act: Optional[str] = None
        self.scene_names: Dict[str, syntax.Name] = {}
        self._names_by_kind: Dict[str, Dict[int, List[str]]] = {}
        self._guesses: Dict[Tuple[str, str], Optional[str]] = {}
        self._fuzzy_budget = _MAX_FUZZY_CANDIDATES

    def report(self, code: str, message: str, span: Span, text: str = "", **extra) -> None:
        self.diagnostics.append(Diagnostic(code, message, Label(span, text), **extra))

    # Declarations are collected first, so a story may declare its cast at
    # the top, at the bottom, or next to the scene that introduces them.
    def declare_all(self, statements: List[object]) -> None:
        for statement in statements:
            if not isinstance(statement, syntax.Declaration):
                continue
            name = statement.name
            earlier = self.story.symbols.get(name.text)
            if earlier is not None:
                self.report(
                    "E003",
                    f"`{name.text}` is declared twice",
                    name.span,
                    notes=[Label(earlier.name.span, f"first declared here as a {earlier.kind}")],
                )
            else:
                self.story.symbols[name.text] = Symbol(statement.kind, name, statement.label)
                self._names_by_kind.setdefault(statement.kind, {}).setdefault(
                    len(name.text), []
                ).append(name.text)

    def add(self, statement: object) -> None:
        if isinstance(statement, syntax.Declaration):
            return
        errors_before = len(self.diagnostics)
        self.add_statement(statement)
        is_top_level = isinstance(
            statement, (syntax.Title, syntax.Protagonist, syntax.Act, syntax.SceneHeader)
        ) or (isinstance(statement, syntax.Invalid) and statement.top_level)
        rejected = isinstance(statement, syntax.Invalid) or len(self.diagnostics) > errors_before
        if rejected and not is_top_level and self.scene is not None:
            self.scene.damaged = True

    def add_statement(self, statement: object) -> None:
        if isinstance(statement, syntax.Invalid):
            return
        if isinstance(statement, syntax.Title):
            self.set_once("title", statement, "the story title")
        elif isinstance(statement, syntax.Protagonist):
            if self.resolve(statement.name, syntax.CHARACTER, count=False):
                self.set_once("protagonist", statement, "the protagonist")
        elif isinstance(statement, syntax.Act):
            self.act = statement.label
        elif isinstance(statement, syntax.SceneHeader):
            self.open_scene(statement)
        elif self.scene is None:
            self.report(
                "E001",
                "this statement is outside a scene",
                statement.span,
                help="start a scene first, for example `scene opening`",
            )
        elif isinstance(statement, syntax.Beat):
            self.add_beat(statement)
        elif isinstance(statement, syntax.Cast):
            for name in statement.names:
                if self.resolve(name, syntax.CHARACTER):
                    self.scene.cast.append(name)
        elif isinstance(statement, syntax.Turn):
            if self.scene.turn is not None:
                self.report(
                    "E003",
                    "this scene already has a turn",
                    statement.span,
                    notes=[Label(self.scene.turn.span, "first given here")],
                )
            else:
                self.scene.turn = statement
        elif isinstance(statement, syntax.Event):
            self.add_event(statement)

    def set_once(self, attribute: str, statement, what: str) -> None:
        earlier = getattr(self.story, attribute)
        if earlier is not None:
            self.report(
                "E003",
                f"{what} is given twice",
                statement.span,
                notes=[Label(earlier.span, "first given here")],
            )
        else:
            setattr(self.story, attribute, statement)

    def open_scene(self, header: syntax.SceneHeader) -> None:
        earlier = self.scene_names.get(header.name.text)
        if earlier is not None:
            self.report(
                "E003",
                f"scene `{header.name.text}` is declared twice",
                header.name.span,
                notes=[Label(earlier.span, "first declared here")],
            )
        self.scene_names.setdefault(header.name.text, header.name)
        self.scene = Scene(len(self.story.scenes), header.name, header.title, self.act)
        self.story.scenes.append(self.scene)

    def add_beat(self, beat: syntax.Beat) -> None:
        if beat.name.text in BEATS:
            self.scene.beats.append(beat)
            return
        guess = difflib.get_close_matches(beat.name.text.lower(), BEATS, n=1, cutoff=0.6)
        self.report(
            "E009",
            f"unknown beat `{beat.name.text}`",
            beat.name.span,
            help=f"did you mean `{guess[0]}`?" if guess else "the beats are: " + ", ".join(BEATS),
        )

    def add_event(self, event: syntax.Event) -> None:
        target_kind = {
            "setup": syntax.PROP,
            "payoff": syntax.PROP,
            "raise": syntax.QUESTION,
            "answer": syntax.QUESTION,
            "learns": syntax.FACT,
            "uses": syntax.FACT,
        }.get(event.verb)
        # Resolve both names before deciding, so both mistakes are reported.
        subject_ok = event.subject is None or self.resolve(event.subject, syntax.CHARACTER)
        target_ok = event.target is None or self.resolve(event.target, target_kind)
        if subject_ok and target_ok:
            self.scene.events.append(event)

    def suggest(self, name: str, kind: str) -> Optional[str]:
        key = (kind, name)
        if key in self._guesses:
            return self._guesses[key]
        n = len(name)
        if n > _MAX_FUZZY_LEN or self._fuzzy_budget <= 0:
            return None
        by_len = self._names_by_kind.get(kind, {})
        # SequenceMatcher ratio >= 0.7 requires 2*min(n, m)/(n + m) >= 0.7.
        low, high = (7 * n + 12) // 13, (13 * n) // 7
        pool = [c for length in range(low, high + 1) for c in by_len.get(length, ())]
        if not pool or len(pool) > self._fuzzy_budget:
            guess = None
        else:
            self._fuzzy_budget -= len(pool)
            matches = difflib.get_close_matches(name, pool, n=1, cutoff=0.7)
            guess = matches[0] if matches else None
        self._guesses[key] = guess
        return guess

    def resolve(self, name: syntax.Name, kind: str, count: bool = True) -> bool:
        """Check that `name` is declared as a `kind`; report it if not."""
        symbol = self.story.symbols.get(name.text)
        if symbol is None:
            guess = self.suggest(name.text, kind)
            self.report(
                "E002",
                f"`{name.text}` is not declared",
                name.span,
                f"no {kind} has this name",
                help=(
                    f"did you mean `{guess}`?"
                    if guess
                    else f"declare it with `{kind} {name.text}`"
                ),
            )
            return False
        if symbol.kind != kind:
            self.report(
                "E004",
                f"`{name.text}` is a {symbol.kind}, but a {kind} is needed here",
                name.span,
                notes=[Label(symbol.name.span, f"declared as a {symbol.kind} here")],
            )
            return False
        if count:
            symbol.references.append(name.span)
        return True
