"""Diagnostics: what the compiler reports, independent of how it is printed."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from .source import Span

ERROR = "error"
WARNING = "warning"


@dataclass
class Label:
    """A place in the source and what to say about it."""

    span: Span
    text: str = ""


@dataclass
class Diagnostic:
    code: str  # "E005", "W101", ...
    message: str
    primary: Label
    notes: List[Label] = field(default_factory=list)  # other places that explain it
    help: Optional[str] = None

    @property
    def severity(self) -> str:
        return ERROR if self.code.startswith("E") else WARNING

    @property
    def sort_key(self):
        return (self.primary.span.line, self.primary.span.start, self.code)
