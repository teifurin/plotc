"""Command line interface.

Exit status: 0 when no errors were found, 1 when at least one file has an
error (or a warning, with --strict), 2 when plotc could not do its job at
all: bad arguments, a file that cannot be read, input that is not text.
"""

from __future__ import annotations

import argparse
import glob
import os
import sys
from typing import List, Optional

from . import __version__, explain, render, timeline
from .compiler import compile_source
from .diagnostics import ERROR
from .source import MAX_BYTES, SourceError, SourceFile

EXIT_OK, EXIT_PROBLEMS, EXIT_FAILURE = 0, 1, 2


def main(argv: Optional[List[str]] = None) -> int:
    _use_utf8_output()
    args = _build_parser().parse_args(argv)
    try:
        status = args.run(args)
        sys.stdout.flush()
        return status
    except BrokenPipeError:
        # The reader went away (`plotc check ... | head`). Point stdout's
        # descriptor at devnull so interpreter shutdown does not complain.
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            try:
                os.dup2(devnull, sys.stdout.fileno())
            finally:
                os.close(devnull)
        except (AttributeError, OSError, ValueError):
            pass
        return EXIT_OK
    except KeyboardInterrupt:
        return EXIT_FAILURE


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="plotc", description="A compiler front end for story outlines."
    )
    parser.add_argument("--version", action="version", version=f"plotc {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="command")
    commands.required = True

    check = commands.add_parser("check", help="check outlines and report problems")
    check.add_argument("files", nargs="+", metavar="FILE", help="a .plot file, or - for stdin")
    check.add_argument("--format", choices=("text", "json"), default="text")
    check.add_argument("--color", choices=("auto", "always", "never"), default="auto")
    check.add_argument("--strict", action="store_true", help="treat warnings as failures")
    check.set_defaults(run=_run_check)

    why = commands.add_parser("explain", help="explain a diagnostic code, or list them all")
    why.add_argument("code", nargs="?", help="for example E005")
    why.set_defaults(run=_run_explain)

    chart = commands.add_parser("timeline", help="draw the story as a chart")
    chart.add_argument("file", metavar="FILE", help="a .plot file, or - for stdin")
    chart.add_argument("--html", metavar="OUT", help="write an HTML page instead of text")
    chart.set_defaults(run=_run_timeline)
    return parser


def _use_utf8_output() -> None:
    """Stories are not ASCII, and a Windows console does not default to UTF-8."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
        except (AttributeError, OSError, ValueError):
            pass


def _fail(message: str) -> None:
    print(f"plotc: {message}", file=sys.stderr)


def _load(path: str) -> Optional[SourceFile]:
    """Read a file, or print why it cannot be read and return None."""
    try:
        if path == "-":
            data = (
                sys.stdin.buffer.read(MAX_BYTES + 1)
                if hasattr(sys.stdin, "buffer")
                else sys.stdin.read(MAX_BYTES + 1).encode("utf-8")
            )
            return SourceFile.from_bytes("<stdin>", data)
        if os.path.isdir(path):
            _fail(f"{path}: Is a directory")
            return None
        with open(path, "rb") as handle:
            return SourceFile.from_bytes(path, handle.read(MAX_BYTES + 1))
    except SourceError as err:
        _fail(f"{path}: {err}")
    except OSError as err:
        _fail(f"{path}: {err.strerror or err}")
    return None


def _expand(paths: List[str]) -> List[str]:
    """Expand `*.plot` ourselves: the Windows shells pass wildcards through."""
    expanded: List[str] = []
    for path in paths:
        matches = sorted(glob.glob(path)) if glob.has_magic(path) and not os.path.exists(path) else []
        expanded += matches or [path]
    return expanded


def _wants_color(choice: str) -> bool:
    if choice == "never":
        return False
    if choice == "auto" and (os.environ.get("NO_COLOR") or not sys.stdout.isatty()):
        return False
    if os.name == "nt" and sys.stdout.isatty():
        os.system("")  # switches the Windows console to ANSI escape mode
    return True


def _run_check(args) -> int:
    status = EXIT_OK
    color = _wants_color(args.color)
    as_json = []
    for path in _expand(args.files):
        source = _load(path)
        if source is None:
            status = EXIT_FAILURE
            continue
        _, diagnostics = compile_source(source)
        failed = any(d.severity == ERROR for d in diagnostics) or (args.strict and diagnostics)
        if failed and status == EXIT_OK:
            status = EXIT_PROBLEMS
        if args.format == "json":
            as_json += render.to_json(source, diagnostics)
            continue
        renderer = render.TextRenderer(source, color)
        for diagnostic in diagnostics:
            print(renderer.render(diagnostic), end="\n\n")
        print(renderer.summary(diagnostics))
    if args.format == "json":
        print(render.dump_json(as_json))
    return status


def _run_explain(args) -> int:
    if args.code is None:
        print(explain.index())
        return EXIT_OK
    text = explain.explain(args.code)
    if text is None:
        _fail(f"unknown code `{args.code}`; run `plotc explain` for the list")
        return EXIT_FAILURE
    print(text)
    return EXIT_OK


def _run_timeline(args) -> int:
    source = _load(args.file)
    if source is None:
        return EXIT_FAILURE
    story, diagnostics = compile_source(source)
    if not story.scenes:
        _fail(f"{args.file}: no scenes to draw")
        return EXIT_FAILURE
    if args.html:
        try:
            with open(args.html, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(timeline.to_html(story, diagnostics))
        except OSError as err:
            _fail(f"{args.html}: {err.strerror or err}")
            return EXIT_FAILURE
        print(f"wrote {args.html}")
    else:
        print(timeline.to_text(story, diagnostics))
    return EXIT_OK
