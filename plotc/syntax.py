"""The statements of the .plot language, as the parser produces them."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from .source import Span

# Kinds of thing a story can declare.
CHARACTER = "character"
PROP = "prop"
FACT = "fact"
QUESTION = "question"
DECLARATION_KINDS = (CHARACTER, PROP, FACT, QUESTION)

# Statements about a character: `<character> <verb> ...`.
ACTION_VERBS = ("learns", "uses", "dies", "changes")

# Statements that start with a keyword and belong to a scene.
SCENE_KEYWORDS = ("beat", "cast", "setup", "payoff", "raise", "answer", "turn")

TOP_LEVEL_KEYWORDS = ("story", "protagonist", "act", "scene") + DECLARATION_KINDS

RESERVED_WORDS = frozenset(TOP_LEVEL_KEYWORDS + SCENE_KEYWORDS + ACTION_VERBS)


@dataclass(frozen=True)
class Name:
    """A use of an identifier, with the place it was written."""

    text: str
    span: Span


@dataclass
class Title:  # story "Cinderella"
    text: str
    span: Span


@dataclass
class Protagonist:  # protagonist ella
    name: Name
    span: Span


@dataclass
class Declaration:  # prop slipper "a glass slipper"
    kind: str
    name: Name
    label: Optional[str]
    span: Span


@dataclass
class Act:  # act 2 "The ball"
    label: str
    span: Span


@dataclass
class SceneHeader:  # scene midnight "The clock strikes"
    name: Name
    title: Optional[str]
    span: Span


@dataclass
class Beat:  # beat midpoint
    name: Name
    span: Span


@dataclass
class Cast:  # cast ella, prince
    names: List[Name]
    span: Span


@dataclass
class Event:
    """Something that changes the state of the story.

    setup / payoff   target is a prop
    raise / answer   target is a question
    learns / uses    subject is a character, target is a fact
    dies / changes   subject is a character
    """

    verb: str
    subject: Optional[Name]
    target: Optional[Name]
    span: Span


@dataclass
class Turn:  # turn up | turn down: how the scene ends for the protagonist
    direction: str
    span: Span


@dataclass
class Invalid:
    """A line that failed to parse. It keeps its place so that later passes
    know something was meant here, and do not report its scene as empty."""

    span: Span
    top_level: bool = False
