"""Long-form explanations of every diagnostic code."""

from __future__ import annotations

from typing import Optional

EXPLANATIONS = {}


def index() -> str:
    return "\n".join(f"{code}  {text.splitlines()[0]}" for code, text in sorted(EXPLANATIONS.items()))


def explain(code: str) -> Optional[str]:
    text = EXPLANATIONS.get(code.strip().upper())
    return None if text is None else f"{code.strip().upper()}: {text}"
