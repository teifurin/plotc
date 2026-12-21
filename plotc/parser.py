"""Parse a source file into statements.

One line is one statement, so a syntax error costs exactly one line: the
parser reports it and carries on, and the user sees every problem in one run.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Set

from . import syntax
from .diagnostics import Diagnostic, Label
from .lexer import COMMA, STRING, WORD, Token, tokenize
from .source import SourceFile, Span

def _is_name(text: str) -> bool:
    """A name starts with a letter (in any script) and continues with letters,
    combining marks, digits, `_` or `-`."""
    return bool(text) and text[0].isalpha() and text.replace("-", "_").isidentifier()

# `# plotc: allow W101, W105` silences those codes on one line.
_ALLOW = re.compile(r"\s*plotc\s*:\s*allow\b(.*)", re.IGNORECASE)
_CODE = re.compile(r"[EW]\d{3}")


@dataclass
class Program:
    statements: List[object] = field(default_factory=list)
    diagnostics: List[Diagnostic] = field(default_factory=list)
    allowed: Dict[int, Set[str]] = field(default_factory=dict)  # line -> codes


class ParseError(Exception):
    def __init__(self, message: str, span: Span, help: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.span = span
        self.help = help


def parse(source: SourceFile) -> Program:
    program = Program()
    pending_allow: Set[str] = set()  # from a comment-only line, for the next statement

    for number, text in enumerate(source.lines, start=1):
        lexed = tokenize(text, number)
        allow = _allowed_codes(lexed.comment)

        if lexed.error is not None:
            if allow or pending_allow:
                program.allowed[number] = allow | pending_allow
                pending_allow = set()
            top_level = (
                bool(lexed.tokens)
                and lexed.tokens[0].kind == WORD
                and lexed.tokens[0].text in syntax.TOP_LEVEL_KEYWORDS
            )
            program.diagnostics.append(
                Diagnostic(
                    "E001",
                    "unterminated string",
                    Label(lexed.error, 'no closing `"` on this line'),
                )
            )
            program.statements.append(syntax.Invalid(lexed.error, top_level=top_level))
            continue
        if not lexed.tokens:
            pending_allow |= allow
            continue

        if allow or pending_allow:
            program.allowed[number] = allow | pending_allow
            pending_allow = set()
        try:
            program.statements.append(_parse_statement(lexed.tokens))
        except ParseError as err:
            top_level = (
                lexed.tokens[0].kind == WORD
                and lexed.tokens[0].text in syntax.TOP_LEVEL_KEYWORDS
            )
            program.diagnostics.append(
                Diagnostic("E001", err.message, Label(err.span), help=err.help)
            )
            program.statements.append(syntax.Invalid(err.span, top_level=top_level))
    return program


def _allowed_codes(comment: Optional[str]) -> Set[str]:
    match = _ALLOW.match(comment or "")
    return set(_CODE.findall(match.group(1).upper())) if match else set()


class _Cursor:
    """Walks the tokens of one line and says what was expected when it fails."""

    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0

    @property
    def line_span(self) -> Span:
        first, last = self.tokens[0].span, self.tokens[-1].span
        return Span(first.line, first.start, last.end)

    def peek(self) -> Optional[Token]:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def next(self, expected: str) -> Token:
        token = self.peek()
        if token is None:
            last = self.tokens[-1].span
            raise ParseError(f"expected {expected}", Span(last.line, last.end, last.end + 1))
        self.pos += 1
        return token

    def word(self, expected: str) -> Token:
        token = self.next(expected)
        if token.kind != WORD:
            raise ParseError(f"expected {expected}, found {_describe(token)}", token.span)
        return token

    def name(self, expected: str) -> syntax.Name:
        token = self.word(expected)
        if not _is_name(token.text):
            raise ParseError(
                f"`{token.text}` is not a valid name",
                token.span,
                help="a name starts with a letter and may contain letters, digits, `_` and `-`",
            )
        if token.text in syntax.RESERVED_WORDS:
            raise ParseError(
                f"`{token.text}` is a keyword and cannot be used as a name", token.span
            )
        return syntax.Name(token.text, token.span)

    def optional_string(self) -> Optional[str]:
        token = self.peek()
        if token is not None and token.kind == STRING:
            self.pos += 1
            return token.text
        return None

    def finish(self) -> Span:
        token = self.peek()
        if token is not None:
            raise ParseError(
                f"unexpected {_describe(token)} at the end of the statement", token.span
            )
        return self.line_span


def _describe(token: Token) -> str:
    if token.kind == STRING:
        return "a quoted string"
    if token.kind == COMMA:
        return "`,`"
    return f"`{token.text}`"


def _parse_statement(tokens: List[Token]):
    cursor = _Cursor(tokens)
    first = tokens[0]
    if first.kind != WORD:
        raise ParseError(
            f"a statement starts with a keyword or a character name, found {_describe(first)}",
            first.span,
        )
    handler = _KEYWORD_PARSERS.get(first.text)
    if handler is not None:
        cursor.pos = 1
        return handler(cursor)

    second = tokens[1] if len(tokens) > 1 else None
    if second is not None and second.kind == WORD and second.text in syntax.ACTION_VERBS:
        return _parse_action(cursor)
    raise _unknown_statement(first, second)


def _unknown_statement(first: Token, second: Optional[Token]) -> ParseError:
    keywords = sorted(_KEYWORD_PARSERS)
    guess = difflib.get_close_matches(first.text.lower(), keywords, n=1, cutoff=0.7)
    if guess:
        return ParseError(
            f"unknown statement `{first.text}`", first.span, help=f"did you mean `{guess[0]}`?"
        )
    if second is not None and second.kind == WORD:
        guess = difflib.get_close_matches(second.text.lower(), syntax.ACTION_VERBS, n=1, cutoff=0.7)
        if guess:
            return ParseError(
                f"unknown verb `{second.text}`", second.span, help=f"did you mean `{guess[0]}`?"
            )
    return ParseError(
        f"unknown statement `{first.text}`",
        first.span,
        help="run `plotc explain E001` for the list of statements",
    )


def _parse_story(cursor: _Cursor):
    token = cursor.next("the title in quotes")
    if token.kind != STRING:
        raise ParseError(f"expected the title in quotes, found {_describe(token)}", token.span)
    return syntax.Title(token.text, cursor.finish())


def _parse_protagonist(cursor: _Cursor):
    name = cursor.name("a character name")
    return syntax.Protagonist(name, cursor.finish())


def _declaration_parser(kind: str) -> Callable[[_Cursor], syntax.Declaration]:
    def parse_declaration(cursor: _Cursor):
        name = cursor.name(f"a name for the {kind}")
        label = cursor.optional_string()
        return syntax.Declaration(kind, name, label, cursor.finish())

    return parse_declaration


def _parse_act(cursor: _Cursor):
    token = cursor.next("an act number or name")
    if token.kind == COMMA:
        raise ParseError("expected an act number or name, found `,`", token.span)
    cursor.optional_string()  # an act may carry a title; nothing checks it
    return syntax.Act(token.text, cursor.finish())


def _parse_scene(cursor: _Cursor):
    name = cursor.name("a name for the scene")
    title = cursor.optional_string()
    return syntax.SceneHeader(name, title, cursor.finish())


def _parse_beat(cursor: _Cursor):
    token = cursor.word("a beat name")
    return syntax.Beat(syntax.Name(token.text, token.span), cursor.finish())


def _parse_cast(cursor: _Cursor):
    names = [cursor.name("a character name")]
    while cursor.peek() is not None and cursor.peek().kind == COMMA:
        cursor.pos += 1
        names.append(cursor.name("a character name after `,`"))
    return syntax.Cast(names, cursor.finish())


def _event_parser(verb: str, target_kind: str) -> Callable[[_Cursor], syntax.Event]:
    def parse_event(cursor: _Cursor):
        target = cursor.name(f"the name of a {target_kind}")
        return syntax.Event(verb, None, target, cursor.finish())

    return parse_event


def _parse_turn(cursor: _Cursor):
    token = cursor.word("`up` or `down`")
    if token.text not in ("up", "down"):
        raise ParseError(f"expected `up` or `down`, found `{token.text}`", token.span)
    return syntax.Turn(token.text, cursor.finish())


def _parse_action(cursor: _Cursor):
    subject = cursor.name("a character name")
    verb = cursor.word("a verb").text
    target = None
    if verb in ("learns", "uses"):
        target = cursor.name("the name of a fact")
    elif verb == "changes":
        cursor.optional_string()  # how the character changes; free text
    return syntax.Event(verb, subject, target, cursor.finish())


_KEYWORD_PARSERS: Dict[str, Callable[[_Cursor], object]] = {
    "story": _parse_story,
    "protagonist": _parse_protagonist,
    "act": _parse_act,
    "scene": _parse_scene,
    "beat": _parse_beat,
    "cast": _parse_cast,
    "setup": _event_parser("setup", syntax.PROP),
    "payoff": _event_parser("payoff", syntax.PROP),
    "raise": _event_parser("raise", syntax.QUESTION),
    "answer": _event_parser("answer", syntax.QUESTION),
    "turn": _parse_turn,
}
for _kind in syntax.DECLARATION_KINDS:
    _KEYWORD_PARSERS[_kind] = _declaration_parser(_kind)
