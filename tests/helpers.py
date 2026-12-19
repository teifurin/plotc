"""Shared helpers for the tests."""

import contextlib
import io
import textwrap

from plotc import cli
from plotc.compiler import compile_source
from plotc.source import SourceFile


def check(text):
    """Compile an outline given as an indented string; return its diagnostics."""
    source = SourceFile.from_text("test.plot", textwrap.dedent(text))
    return compile_source(source)[1]


def codes(text):
    return [d.code for d in check(text)]


def run_cli(*argv):
    """Run the command line in-process; return (exit status, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            status = cli.main(list(argv))
        except SystemExit as exit_:  # argparse exits on bad arguments
            status = exit_.code
    return status, out.getvalue(), err.getvalue()
