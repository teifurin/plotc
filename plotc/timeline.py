"""Draw the story as a chart: as text, or as one self-contained HTML page.

The page stacks four panels over a shared scene axis: the structural beats
against the positions they usually take, the protagonist's fortune, who is in
each scene, and every thread (prop, fact, question) from where it opens to
where it closes. Marks that a diagnostic points at are coloured and labelled.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from html import escape
from typing import Dict, List, Optional, Tuple

from . import syntax
from .diagnostics import ERROR, Diagnostic
from .model import Scene, Story, Symbol
from .render import _width
from .rules import BEAT_WINDOWS, MIN_SCENES_FOR_POSITIONS

OPENING_VERBS = {"setup": "set up", "raise": "raised", "learns": "learned"}
CLOSING_VERBS = {"payoff": "paid off", "answer": "answered", "uses": "used"}

# What to print beside a thread when a diagnostic points at it.
PROBLEM_LABELS = {
    "E005": "no earlier setup",
    "E007": "used before it is learned",
    "E008": "not raised earlier",
    "W101": "never paid off",
    "W102": "never answered",
    "W104": "never used",
    "W111": "set up in the same scene",
}


@dataclass
class Thread:
    """A prop, fact or question, with everything that happens to it."""

    symbol: Symbol
    events: List[Tuple[Scene, syntax.Event]] = field(default_factory=list)
    problems: Dict[int, Diagnostic] = field(default_factory=dict)  # line -> diagnostic

    @property
    def worst(self) -> Optional[Diagnostic]:
        found = sorted(self.problems.values(), key=lambda d: (d.severity != ERROR, d.sort_key))
        return found[0] if found else None


def collect_threads(story: Story, diagnostics: List[Diagnostic]) -> List[Thread]:
    by_line = {d.primary.span.line: d for d in diagnostics if d.code in PROBLEM_LABELS}
    threads: Dict[str, Thread] = {}
    for scene in story.scenes:
        for event in scene.events:
            if event.target is None:
                continue
            symbol = story.symbols[event.target.text]
            thread = threads.setdefault(event.target.text, Thread(symbol))
            thread.events.append((scene, event))
            if event.span.line in by_line:
                thread.problems[event.span.line] = by_line[event.span.line]
    return list(threads.values())


def cast_order(story: Story) -> List[str]:
    """Characters in order of first appearance, the protagonist first."""
    names: List[str] = []
    seen = set()
    if story.protagonist is not None:
        hero = story.protagonist.name.text
        names.append(hero)
        seen.add(hero)
    for scene in story.scenes:
        for name in scene.appearances():
            if name.text not in seen:
                seen.add(name.text)
                names.append(name.text)
    return names


def _describe(event: syntax.Event) -> str:
    verb = {**OPENING_VERBS, **CLOSING_VERBS}[event.verb]
    who = f" by {event.subject.text}" if event.subject is not None else ""
    return f"{verb}{who}"


# ---------------------------------------------------------------- text


def to_text(story: Story, diagnostics: List[Diagnostic] = ()) -> str:
    title = story.title.text if story.title else "Untitled"
    rows = [("#", "scene", "beat", "turn", "cast")]
    for scene in story.scenes:
        cast = list(dict.fromkeys(name.text for name in scene.appearances()))
        rows.append(
            (
                str(scene.index + 1),
                scene.name.text,
                ", ".join(b.name.text for b in scene.beats) or "-",
                scene.turn.direction if scene.turn else "-",
                ", ".join(cast) or "-",
            )
        )
    lines = [f"{title}: {len(story.scenes)} scene{'s' if len(story.scenes) != 1 else ''}", ""]
    lines += _table(rows)

    threads = collect_threads(story, list(diagnostics))
    if threads:
        lines += ["", "threads"]
        rows = []
        for thread in threads:
            steps = ", ".join(f"{_describe(e)} in {s.index + 1}" for s, e in thread.events)
            worst = thread.worst
            flag = f"<- {worst.code} {PROBLEM_LABELS[worst.code]}" if worst else ""
            rows.append((thread.symbol.name.text, thread.symbol.kind, steps, flag))
        lines += _table(rows)
    return "\n".join(line.rstrip() for line in lines)


def _table(rows: List[Tuple[str, ...]]) -> List[str]:
    widths = [max(_width(row[i]) for row in rows) for i in range(len(rows[0]))]
    return [
        "  " + "  ".join(cell + " " * (width - _width(cell)) for cell, width in zip(row, widths))
        for row in rows
    ]


# ---------------------------------------------------------------- HTML

GUTTER = 180  # room for row labels on the left
MARGIN = 250  # room for problem labels on the right
ROW = 26

_STYLE = """
.viz-root {
  color-scheme: light;
  --page: #f9f9f9; --surface: #ffffff; --ink: #191919; --ink-2: #666666;
  --grid: #e7e7e7; --axis: #c2c2c2; --series: #257de0;
  --warning: #fbb315; --critical: #dc3c3d;
}
@media (prefers-color-scheme: dark) {
  body { background: #0b0b0b; }
  .viz-root {
    color-scheme: dark;
    --page: #0b0b0b; --surface: #191919; --ink: #efefef; --ink-2: #9c9c9c;
    --grid: #303030; --axis: #474747; --series: #338ced;
  }
}
body { margin: 0; background: #f9f9f9; }
.viz-root { background: var(--page); color: var(--ink); min-height: 100vh; padding: 24px;
  box-sizing: border-box; font: 14px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }
.card { background: var(--surface); border-radius: 12px; padding: 20px 24px; margin: 0 auto 16px;
  max-width: 1280px; overflow-x: auto; }
h1 { font-size: 22px; margin: 0 0 2px; }
h2 { font-size: 14px; margin: 0 0 10px; }
.sub { color: var(--ink-2); margin: 0 0 14px; }
svg { display: block; font: 12px system-ui, -apple-system, "Segoe UI", sans-serif; }
svg text { fill: var(--ink); }
svg .dim { fill: var(--ink-2); }
svg .panel { fill: var(--ink-2); font-size: 11px; font-weight: 600; letter-spacing: .06em; }
.legend { color: var(--ink-2); font-size: 12px; margin: 10px 0 0; display: flex; flex-wrap: wrap; gap: 6px 18px; }
.legend svg { display: inline-block; max-width: none; vertical-align: -3px; margin-right: 4px; }
table { border-collapse: collapse; width: 100%; font-size: 13px; }
th, td { text-align: left; padding: 5px 12px 5px 0; border-bottom: 1px solid var(--grid); vertical-align: top; }
th { color: var(--ink-2); font-weight: 600; }
td.num { font-variant-numeric: tabular-nums; }
ol.problems { margin: 0; padding: 0; list-style: none; }
ol.problems li { padding: 4px 0; border-bottom: 1px solid var(--grid); }
.tag { display: inline-block; min-width: 96px; font-weight: 600; }
"""


class _Svg:
    """Collects SVG elements. All text passes through `escape`."""

    def __init__(self) -> None:
        self.parts: List[str] = []

    def add(self, markup: str) -> None:
        self.parts.append(markup)

    def text(self, x: float, y: float, content: str, cls: str = "", anchor: str = "start",
             tip: str = "", rotate: Optional[float] = None) -> None:
        extra = f' transform="rotate({rotate} {x:.1f} {y:.1f})"' if rotate is not None else ""
        title = f"<title>{escape(tip)}</title>" if tip else ""
        self.add(
            f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" text-anchor="{anchor}"{extra}>'
            f"{title}{escape(content)}</text>"
        )

    def line(self, x1: float, y1: float, x2: float, y2: float, color: str, width: float = 1) -> None:
        self.add(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="var(--{color})" stroke-width="{width}" stroke-linecap="round"/>'
        )

    def dot(self, x: float, y: float, color: str, tip: str, hollow: bool = False,
            hit_r: float = 11) -> None:
        """A marker with a surface ring and a hover target larger than itself."""
        fill, stroke = ("surface", color) if hollow else (color, "surface")
        self.add(
            f"<g><title>{escape(tip)}</title>"
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{hit_r:g}" fill="transparent"/>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{4.5 if hollow else 6}" fill="var(--{fill})" '
            f'stroke="var(--{stroke})" stroke-width="2"/></g>'
        )

    def cross(self, x: float, y: float, tip: str) -> None:
        self.add(
            f"<g><title>{escape(tip)}</title>"
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="11" fill="var(--surface)"/>'
            f'<path d="M{x - 5:.1f} {y - 5:.1f}l10 10m0 -10l-10 10" stroke="var(--ink)" '
            f'stroke-width="2" stroke-linecap="round" fill="none"/></g>'
        )


def _short(text: str, limit: int) -> str:
    if _width(text) <= limit:
        return text
    out, used = [], 0
    for ch in text:
        w = _width(ch)
        if used + w > limit - 1:
            break
        out.append(ch)
        used += w
    return "".join(out) + "…"


def _color(diagnostic: Optional[Diagnostic]) -> str:
    if diagnostic is None:
        return "series"
    return "critical" if diagnostic.severity == ERROR else "warning"


def _chart(story: Story, diagnostics: List[Diagnostic]) -> str:
    scenes = story.scenes
    count = len(scenes)
    if not count:
        return ""
    column = max(40.0, min(76.0, 760.0 / count))
    right = GUTTER + count * column
    svg = _Svg()

    def cx(index: int) -> float:
        return GUTTER + (index + 0.5) * column

    # Scene axis: names slanted above, numbers below them.
    y = 108.0
    for scene in scenes:
        tip = scene.title or scene.name.text
        svg.text(cx(scene.index), y - 20, _short(scene.name.text, 16), "dim", tip=tip, rotate=-35)
        svg.text(cx(scene.index), y, str(scene.index + 1), "dim", "middle", tip=tip)
    axis_bottom = y + 8
    panels_top = axis_bottom

    # Beats against the windows they usually fall in.
    y = axis_bottom + 18
    svg.text(0, y, "STRUCTURE", "panel")
    band = y + 34
    if count >= MIN_SCENES_FOR_POSITIONS:
        for name, (low, high) in BEAT_WINDOWS.items():
            x1, x2 = GUTTER + low * count * column, GUTTER + high * count * column
            svg.add(
                f'<rect x="{x1 + 1:.1f}" y="{band - 6:.1f}" width="{x2 - x1 - 2:.1f}" height="12" '
                f'rx="4" fill="var(--grid)"><title>{escape(name)} usually falls between '
                f"{low:.0%} and {high:.0%}</title></rect>"
            )
            svg.text((x1 + x2) / 2, band + 22, f"usual {name.replace('-', ' ')}", "dim", "middle")
    late = {d.primary.span.line for d in diagnostics if d.code in ("W107", "W108")}
    marks = [(scene, beat) for scene in scenes for beat in scene.beats]
    for order, (scene, beat) in enumerate(marks):
        x, label_y = cx(scene.index), band - 26 + 13 * (order % 2)  # two tiers, so neighbours fit
        color = "warning" if beat.span.line in late else "ink"
        svg.line(x, label_y + 3, x, band - 7, "axis")
        svg.add(
            f'<path d="M{x:.1f} {band - 7:.1f}l7 7l-7 7l-7 -7z" fill="var(--{color})" '
            f'stroke="var(--surface)" stroke-width="2"><title>{escape(beat.name.text)}, scene '
            f"{scene.index + 1}</title></path>"
        )
        svg.text(x, label_y, beat.name.text, "", "middle")
    y = band + 40

    # Fortune: scenes that turn up or down, added up.
    if any(scene.turn for scene in scenes):
        svg.text(0, y + 12, "FORTUNE", "panel")
        totals, total = [], 0
        for scene in scenes:
            total += {"up": 1, "down": -1}.get(scene.turn.direction if scene.turn else "", 0)
            totals.append(total)
        reach = max(1, max(abs(t) for t in totals))
        middle, scale = y + 44, 30.0 / reach
        svg.text(GUTTER - 10, middle - 26, "better", "dim", "end")
        svg.text(GUTTER - 10, middle + 34, "worse", "dim", "end")
        svg.line(GUTTER, middle, right, middle, "axis")
        points = [(GUTTER, middle)] + [(cx(i), middle - t * scale) for i, t in enumerate(totals)]
        path = " ".join(f"{px:.1f},{py:.1f}" for px, py in points)
        svg.add(
            f'<polyline points="{path}" fill="none" stroke="var(--series)" stroke-width="2" '
            f'stroke-linejoin="round" stroke-linecap="round"/>'
        )
        for scene, value in zip(scenes, totals):
            if scene.turn:
                tip = f"scene {scene.index + 1} turns {scene.turn.direction} (running total {value:+d})"
                svg.dot(cx(scene.index), middle - value * scale, "series", tip)
        y = middle + 64

    # Cast: who is in which scene.
    names = cast_order(story)
    if names:
        svg.text(0, y + 4, "CAST", "panel")
        y += 22
        hero = story.protagonist.name.text if story.protagonist else None
        appearances_by_char: Dict[str, List[Tuple[Scene, List[syntax.Name]]]] = {}
        deaths_by_char: Dict[str, set] = {}
        for scene in scenes:
            grouped: Dict[str, List[syntax.Name]] = {}
            for app in scene.appearances():
                grouped.setdefault(app.text, []).append(app)
            for char_name, apps in grouped.items():
                appearances_by_char.setdefault(char_name, []).append((scene, apps))
            for event in scene.events:
                if event.verb == "dies" and event.subject is not None:
                    deaths_by_char.setdefault(event.subject.text, set()).add(scene.index)

        for name in names:
            symbol = story.symbols[name]
            present = appearances_by_char.get(name, [])
            death_scenes = deaths_by_char.get(name, set())
            limit = 12 if name == hero else 18
            label = _short(name, limit) + (" (protagonist)" if name == hero else "")
            svg.text(GUTTER - 10, y + 4, label, "", "end", tip=symbol.label or name)
            if present:
                svg.line(cx(present[0][0].index), y, cx(present[-1][0].index), y, "axis", 2)
            died = None
            for scene, apps in present:
                dies = scene.index in death_scenes
                where = f"scene {scene.index + 1} ({scene.name.text})"
                if dies and died is None:
                    died = scene.index
                    svg.cross(cx(scene.index), y, f"{name} dies in {where}")
                elif died is not None:
                    excused = all("E006" in story.allowed.get(a.span.line, ()) for a in apps)
                    if excused:
                        svg.dot(cx(scene.index), y, "series", f"{name} is in {where}")
                    else:
                        svg.dot(cx(scene.index), y, "critical", f"{name} appears in {where} after dying")
                else:
                    svg.dot(cx(scene.index), y, "series", f"{name} is in {where}")
            y += ROW
        y += 14

    # Threads: every prop, fact and question from opening to closing.
    threads = collect_threads(story, diagnostics)
    if threads:
        svg.text(0, y + 4, "THREADS", "panel")
        y += 22
        for thread in threads:
            symbol = thread.symbol
            svg.text(GUTTER - 10, y + 4, f"{_short(symbol.name.text, 14)} ({symbol.kind})", "", "end",
                     tip=symbol.label or symbol.name.text)
            by_scene: List[Tuple[Scene, List[syntax.Event]]] = []
            for scene, event in thread.events:
                if by_scene and by_scene[-1][0] is scene:
                    by_scene[-1][1].append(event)
                else:
                    by_scene.append((scene, [event]))

            dots: List[Tuple[float, str, str, bool, float]] = []
            for scene, scene_events in by_scene:
                k = len(scene_events)
                if k <= 3:
                    step = min(12.0, (column - 14.0) / (k - 1)) if k > 1 else 0.0
                    start_x = cx(scene.index) - step * (k - 1) / 2.0
                    hit_r = 11.0 if k == 1 else 6.0
                    for idx, event in enumerate(scene_events):
                        problem = thread.problems.get(event.span.line)
                        tip = (
                            f"{symbol.name.text} {_describe(event)} in scene "
                            f"{scene.index + 1} ({scene.name.text})"
                        )
                        if problem is not None:
                            tip += f": {problem.code} {problem.message}"
                        dots.append(
                            (start_x + idx * step, _color(problem), tip, event.verb in OPENING_VERBS, hit_r)
                        )
                else:
                    tips = []
                    problems_here = []
                    for event in scene_events:
                        problem = thread.problems.get(event.span.line)
                        tip = (
                            f"{symbol.name.text} {_describe(event)} in scene "
                            f"{scene.index + 1} ({scene.name.text})"
                        )
                        if problem is not None:
                            tip += f": {problem.code} {problem.message}"
                            problems_here.append(problem)
                        tips.append(tip)
                    worst_here = (
                        sorted(problems_here, key=lambda d: (d.severity != ERROR, d.sort_key))[0]
                        if problems_here
                        else None
                    )
                    hollow = all(e.verb in OPENING_VERBS for e in scene_events)
                    dots.append((cx(scene.index), _color(worst_here), "; ".join(tips), hollow, 11.0))

            first_x, last_x = dots[0][0], dots[-1][0]
            svg.line(first_x, y, last_x, y, "series", 2)
            worst = thread.worst
            if worst is not None and worst.code in ("W101", "W102", "W104"):
                svg.line(last_x, y, right, y, "warning", 2)  # left hanging to the end
            for dot_x, color, tip, hollow, hit_r in dots:
                svg.dot(dot_x, y, color, tip, hollow=hollow, hit_r=hit_r)
            if worst is not None:
                icon = "✕" if worst.severity == ERROR else "!"
                svg.add(
                    f'<circle cx="{right + 18:.1f}" cy="{y:.1f}" r="7" fill="var(--{_color(worst)})"/>'
                    f'<text x="{right + 18:.1f}" y="{y + 3.5:.1f}" text-anchor="middle" '
                    f'style="fill:{"#fff" if worst.severity == ERROR else "#0b0b0b"};font-size:10px;'
                    f'font-weight:700">{icon}</text>'
                )
                svg.text(right + 30, y + 4, f"{PROBLEM_LABELS[worst.code]} ({worst.code})")
            y += ROW

    # Hairlines behind everything, one per scene, so the eye can run down a column.
    grid = "".join(
        f'<line x1="{cx(i):.1f}" y1="{panels_top:.1f}" x2="{cx(i):.1f}" y2="{y:.1f}" '
        f'stroke="var(--grid)" stroke-width="1"/>'
        for i in range(count)
    )
    width, height = right + MARGIN, y + 8
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}" '
        f'viewBox="0 0 {width:.0f} {height:.0f}" role="img" '
        f'aria-label="Story chart; the same data is in the table below">'
        f"{grid}{''.join(svg.parts)}</svg>"
    )


_LEGEND = (
    '<p class="legend">'
    '<span><svg width="14" height="14"><circle cx="7" cy="7" r="4.5" fill="var(--surface)" '
    'stroke="var(--series)" stroke-width="2"/></svg>set up, raised or learned</span>'
    '<span><svg width="14" height="14"><circle cx="7" cy="7" r="5" fill="var(--series)"/></svg>'
    "in the scene; paid off, answered or used</span>"
    '<span><svg width="14" height="14"><path d="M2 2l10 10m0 -10l-10 10" stroke="var(--ink)" '
    'stroke-width="2" stroke-linecap="round"/></svg>dies</span>'
    '<span><svg width="14" height="14"><path d="M7 0l7 7l-7 7l-7 -7z" fill="var(--ink)"/></svg>'
    "structural beat</span>"
    '<span><svg width="14" height="14"><circle cx="7" cy="7" r="6" fill="var(--warning)"/></svg>'
    "warning</span>"
    '<span><svg width="14" height="14"><circle cx="7" cy="7" r="6" fill="var(--critical)"/></svg>'
    "error</span></p>"
)


def _scene_table(story: Story) -> str:
    rows = []
    for scene in story.scenes:
        cast = list(dict.fromkeys(name.text for name in scene.appearances()))
        events = [
            " ".join(part for part in (e.subject.text if e.subject else "", e.verb,
                                       e.target.text if e.target else "") if part)
            for e in scene.events
        ]
        cells = [
            scene.act or "",
            scene.name.text + (f": {scene.title}" if scene.title else ""),
            ", ".join(b.name.text for b in scene.beats),
            ", ".join(cast),
            "; ".join(events),
            scene.turn.direction if scene.turn else "",
        ]
        rows.append(
            f'<tr><td class="num">{scene.index + 1}</td>'
            + "".join(f"<td>{escape(cell)}</td>" for cell in cells)
            + "</tr>"
        )
    head = "".join(f"<th>{h}</th>" for h in ("#", "Act", "Scene", "Beat", "Cast", "Events", "Turn"))
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table>"


def to_html(story: Story, diagnostics: List[Diagnostic]) -> str:
    title = story.title.text if story.title else "Untitled"
    errors = sum(1 for d in diagnostics if d.severity == ERROR)
    warnings = len(diagnostics) - errors
    summary = (
        f"{len(story.scenes)} scenes, {errors} error{'s' if errors != 1 else ''}, "
        f"{warnings} warning{'s' if warnings != 1 else ''}"
    )
    if diagnostics:
        items = "".join(
            f'<li><span class="tag">{d.severity}[{d.code}]</span> line {d.primary.span.line}: '
            f"{escape(d.message)}</li>"
            for d in diagnostics
        )
        problems = f'<ol class="problems">{items}</ol>'
    else:
        problems = '<p class="sub">No problems found.</p>'
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{escape(title)}: plotc timeline</title><style>{_STYLE}</style></head>\n"
        '<body><div class="viz-root">\n'
        f'<div class="card"><h1>{escape(title)}</h1><p class="sub">{summary}. '
        f"Hover a mark for details.</p>\n{_chart(story, diagnostics)}\n{_LEGEND}</div>\n"
        f'<div class="card"><h2>Diagnostics</h2>{problems}</div>\n'
        f'<div class="card"><h2>Scenes</h2>{_scene_table(story)}</div>\n'
        "</div></body></html>\n"
    )
