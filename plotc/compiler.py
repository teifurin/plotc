"""The pipeline: source -> statements -> story -> diagnostics."""

from __future__ import annotations

from typing import List, Tuple

from . import model, parser, rules
from .diagnostics import Diagnostic
from .source import SourceFile


def compile_source(source: SourceFile) -> Tuple[model.Story, List[Diagnostic]]:
    """Run every pass and return the story with everything found in it."""
    program = parser.parse(source)
    story, diagnostics = model.build(program)
    diagnostics = program.diagnostics + diagnostics
    for rule in rules.ALL_RULES:
        diagnostics.extend(rule(story))

    def is_allowed(diagnostic: Diagnostic) -> bool:
        return diagnostic.code in program.allowed.get(diagnostic.primary.span.line, ())

    kept = [d for d in diagnostics if not is_allowed(d)]
    return story, sorted(kept, key=lambda d: d.sort_key)
