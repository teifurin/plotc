"""Print diagnostics, as text for people or JSON for tools."""

from __future__ import annotations

import json
import unicodedata
from typing import List, Optional

from .diagnostics import ERROR, Diagnostic, Label
from .source import SourceFile, Span

# A source line longer than this is cut down to a window around the span.
MAX_LINE_WIDTH = 100

_COLORS = {"error": "31;1", "warning": "33;1", "note": "36;1", "help": "32;1", "gutter": "34;1"}


def _width(text: str) -> int:
    """Columns the text takes in a terminal; CJK takes two, combining marks zero."""
    width = 0
    for ch in text:
        if unicodedata.category(ch) in ("Mn", "Me"):
            continue
        width += 2 if unicodedata.east_asian_width(ch) in "WF" else 1
    return width


def _printable(text: str) -> str:
    return "".join(ch if ch.isprintable() else " " for ch in text)


class TextRenderer:
    def __init__(self, source: SourceFile, color: bool = False):
        self.source = source
        self.color = color

    def paint(self, role: str, text: str) -> str:
        return f"\x1b[{_COLORS[role]}m{text}\x1b[0m" if self.color else text

    def render(self, diagnostic: Diagnostic) -> str:
        severity = diagnostic.severity
        # Messages quote text from the file, so they are cleaned like the
        # source lines are: a control character must not reach the terminal.
        head = self.paint(severity, f"{severity}[{diagnostic.code}]")
        lines = [f"{head}: {_printable(diagnostic.message)}"]
        lines += self.snippet(diagnostic.primary, severity)
        for note in diagnostic.notes:
            lines.append(self.paint("note", "note") + f": {_printable(note.text)}")
            lines += self.snippet(Label(note.span), "note")
        if diagnostic.help:
            lines.append(self.paint("help", "help") + f": {_printable(diagnostic.help)}")
        return "\n".join(lines)

    def snippet(self, label: Label, role: str) -> List[str]:
        span = label.span
        number = str(span.line)
        pad = " " * len(number)
        bar = self.paint("gutter", "|")
        # Cut the window first: cleaning a huge line once per diagnostic is slow.
        text, start, end = _window(self.source.line_text(span.line), span)
        text = _printable(text)
        carets = "^" * max(1, _width(text[start:end]))
        marker = f"{carets} {_printable(label.text)}".rstrip()
        underline = " " * _width(text[:start]) + self.paint(role, marker)
        return [
            f"{pad}{self.paint('gutter', '-->')} {self.source.path}:{span.line}:{span.start + 1}",
            f"{pad} {bar}",
            f"{self.paint('gutter', number)} {bar} {text}",
            f"{pad} {bar} {underline}",
        ]

    def summary(self, diagnostics: List[Diagnostic]) -> str:
        errors = sum(1 for d in diagnostics if d.severity == ERROR)
        warnings = len(diagnostics) - errors
        if not diagnostics:
            return f"{self.source.path}: " + self.paint("help", "ok") + ", no problems found"
        counts = []
        if errors:
            counts.append(f"{errors} error{'s' if errors != 1 else ''}")
        if warnings:
            counts.append(f"{warnings} warning{'s' if warnings != 1 else ''}")
        return f"{self.source.path}: " + ", ".join(counts)


def _window(text: str, span: Span):
    """Cut a very long line down to the part around the span."""
    start = min(span.start, len(text))
    end = min(max(span.end, start), len(text))
    if len(text) <= MAX_LINE_WIDTH:
        return text, start, end
    left = max(0, start - MAX_LINE_WIDTH // 3)
    right = min(len(text), left + MAX_LINE_WIDTH)
    end = min(end, right)
    cut = ("..." if left else "") + text[left:right] + ("..." if right < len(text) else "")
    shift = (3 if left else 0) - left
    return cut, start + shift, end + shift


def to_json(source: SourceFile, diagnostics: List[Diagnostic]) -> List[dict]:
    """Diagnostics as plain data. Lines and columns are 1-based."""

    def place(span: Span) -> dict:
        return {"line": span.line, "column": span.start + 1, "end_column": span.end + 1}

    return [
        {
            "file": source.path,
            "code": d.code,
            "severity": d.severity,
            "message": d.message,
            "label": d.primary.text,
            **place(d.primary.span),
            "notes": [{"message": n.text, **place(n.span)} for n in d.notes],
            "help": d.help,
        }
        for d in diagnostics
    ]


def dump_json(data) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)
