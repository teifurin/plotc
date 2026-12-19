"""Draw the story as a chart. (Text only for now.)"""

from __future__ import annotations

from .model import Story


def to_text(story: Story) -> str:
    return "\n".join(f"{s.index + 1:>3}  {s.name.text}" for s in story.scenes)


def to_html(story: Story, diagnostics) -> str:
    return "<pre>" + to_text(story) + "</pre>\n"
