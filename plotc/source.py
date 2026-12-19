"""Source files and positions inside them."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List

# Refuse absurd inputs up front instead of grinding through them.
MAX_BYTES = 5_000_000

_LINE_BREAK = re.compile(r"\r\n|\r|\n")


class SourceError(Exception):
    """The input cannot be read as a .plot file at all."""


@dataclass(frozen=True)
class Span:
    """A range of columns on one line. Every statement fits on one line."""

    line: int  # 1-based
    start: int  # 0-based column, inclusive
    end: int  # 0-based column, exclusive


@dataclass
class SourceFile:
    path: str
    lines: List[str]

    @classmethod
    def from_bytes(cls, path: str, data: bytes) -> "SourceFile":
        if len(data) > MAX_BYTES:
            raise SourceError(
                f"file is larger than {MAX_BYTES // 1_000_000} MB; this is not an outline"
            )
        if b"\x00" in data:
            raise SourceError("file contains NUL bytes; it looks like a binary file")
        try:
            # utf-8-sig drops the byte order mark that Windows editors add.
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError as err:
            raise SourceError(f"file is not valid UTF-8 (byte {err.start})") from None
        return cls.from_text(path, text)

    @classmethod
    def from_text(cls, path: str, text: str) -> "SourceFile":
        # A tab becomes one space so that a column is always one character.
        return cls(path, _LINE_BREAK.split(text.replace("\t", " ")))

    def line_text(self, line: int) -> str:
        if 1 <= line <= len(self.lines):
            return self.lines[line - 1]
        return ""
