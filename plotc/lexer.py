"""Turn one line of source into tokens.

The language is line oriented, so the lexer never looks past a line break.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from .source import Span

WORD = "word"
STRING = "string"
COMMA = "comma"

# Characters that end a word even without a space before them.
_WORD_BREAK = ',"#'


@dataclass(frozen=True)
class Token:
    kind: str
    text: str  # for a string, the contents without the quotes
    span: Span


@dataclass
class LexedLine:
    tokens: List[Token]
    comment: Optional[str] = None  # text after '#', if any
    error: Optional[Span] = None  # an unterminated string starts here


def tokenize(text: str, line: int) -> LexedLine:
    result = LexedLine(tokens=[])
    i = 0
    while i < len(text):
        ch = text[i]
        if ch.isspace():
            i += 1
        elif ch == "#":
            result.comment = text[i + 1 :]
            break
        elif ch == ",":
            result.tokens.append(Token(COMMA, ",", Span(line, i, i + 1)))
            i += 1
        elif ch == '"':
            close = text.find('"', i + 1)
            if close == -1:
                result.error = Span(line, i, len(text))
                break
            result.tokens.append(Token(STRING, text[i + 1 : close], Span(line, i, close + 1)))
            i = close + 1
        else:
            start = i
            while i < len(text) and not text[i].isspace() and text[i] not in _WORD_BREAK:
                i += 1
            result.tokens.append(Token(WORD, text[start:i], Span(line, start, i)))
    return result
