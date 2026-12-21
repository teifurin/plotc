# plotc

**A compiler for stories.** You write a story outline in a small language, and
`plotc` reports its plot holes the way a compiler reports bugs: with an error
code, the line, a caret under the mistake and a suggested fix.

> **Discipline: Freestyle** · Code Olympics Winter Championship 2026 · by [teifurin](https://github.com/teifurin)

```console
$ python -m plotc check examples/medea.plot
error[E005]: `chariot` is paid off but never set up
  --> examples/medea.plot:76:3
   |
76 |   payoff chariot
   |   ^^^^^^^^^^^^^^ nothing prepares the audience for this
help: add `setup chariot` to an earlier scene

examples/medea.plot: 1 error
```

That is Euripides' *Medea*, and the error is the oldest complaint in dramatic
criticism. Aristotle wrote in the *Poetics* (chapter 15) that a plot must
resolve out of itself and not by a deus ex machina, and he named the *Medea*
as the example. plotc reaches the same verdict some 2,300 years later, as a
read of an uninitialised variable.

## Why it exists

Writers and programmers make the same mistakes under different names.

| In a story | In a program | plotc |
|---|---|---|
| A gun on the wall that never goes off (Chekhov's gun) | Unused variable | `W101` |
| Something saves the day that was never set up (deus ex machina) | Read before assignment | `E005` |
| A character walks in two scenes after dying | Use after free | `E006` |
| A character acts on a secret nobody told them | Uninitialised read | `E007` |
| A mystery is opened and never closed | Resource leak | `W102` |
| A reveal that changes nobody's behaviour | Dead store | `W104` |
| A scene where nothing changes | No-op statement | `W105` |
| A misspelled character name | Undeclared identifier | `E002` |

Compilers have found the right-hand column mechanically for fifty years. The
left-hand column is still found by a tired editor on the third read. plotc is
the experiment of taking the analogy literally: a lexer, a parser with error
recovery, a symbol table, name resolution, kind checking, and flow analysis
over the scenes in order, including per-character knowledge tracking, which is
definite-assignment analysis with characters as scopes.

It does not read prose and it has no opinion about your sentences. It checks
the *structure* you declare, the way a type checker checks the types you wrote
and not the program you meant.

## Run it

You need Python 3 and nothing else. There is nothing to install and no
dependency. plotc was developed and tested on Python 3.10 on Windows. It uses
only the standard library and no syntax newer than 3.8, but other versions and
systems have not been tried yet. Use `python3` in place of `python` where your
system needs it.

```console
git clone https://github.com/teifurin/plotc.git
cd plotc
python -m plotc check examples/broken.plot       # a draft with 12 problems
python -m plotc check examples/*.plot            # every example
python -m plotc explain E007                     # what a code means, and why
python -m plotc explain                          # every code on one line
python -m plotc timeline examples/medea.plot     # the story as a text chart
python -m plotc timeline examples/medea.plot --html medea.html
python -m unittest                               # the test suite, about 12 s
```

Other things `check` does:

- `--format json` prints the diagnostics as JSON, for editors and scripts.
- `--strict` makes warnings fail the run.
- `--color always|never|auto`; colour is on by default only on a terminal, and
  `NO_COLOR` is respected.
- `-` reads the outline from standard input.

Exit status is `0` when there are no errors, `1` when a file has an error (or
a warning under `--strict`), and `2` when plotc could not do its job: bad
arguments, a missing file, or input that is not UTF-8 text.

## The language

One line is one statement. Indentation is free. `#` starts a comment. This
is an excerpt of [`examples/cinderella.plot`](examples/cinderella.plot), which
is the complete, runnable version.

```
story "Cinderella"
protagonist ella

character ella "Cinderella"          # declarations: character, prop,
prop slipper "the glass slippers"    # fact, question
question who "Who is the stranger at the ball?"

act 1
scene garden "A pumpkin, six mice and a warning"
  beat lock-in             # opening, inciting-incident, lock-in, midpoint,
                           # crisis, climax, resolution
  cast ella, godmother     # who is in the scene
  setup slipper            # plant a prop ...
  turn up                  # the scene ends better (up) or worse (down)

scene fitting
  beat climax
  cast ella, stepsisters
  ella changes "asks to try the slipper instead of staying silent"
  payoff slipper           # ... and use it
  answer who               # raise / answer a dramatic question
```

Statements about knowledge and death:

```
  friar learns feigned     # a character learns a fact
  juliet uses feigned      # a character acts on a fact
  tybalt dies
```

Declarations may come before or after the scenes that use them. Names may be
written in any script, so `character 小红帽` works and the caret still lines
up under double-width characters.

When a rule does not apply to your story, say so on the line, and the
exception is recorded next to the reason for it:

```
  cast hamlet, ghost       # plotc: allow E006
```

## The checks

Errors are contradictions: the story as written cannot happen. Warnings are
conventions: the story can happen, and probably should not.

| Code | What it finds |
|---|---|
| `E001` | Syntax error, with a "did you mean" for misspelled keywords and verbs |
| `E002` | A name that was never declared, with the closest declared name |
| `E003` | Something declared twice |
| `E004` | The wrong kind of name: setting up a character, killing a prop |
| `E005` | A payoff with no earlier setup |
| `E006` | A character who appears after dying |
| `E007` | A character who uses a fact they have not learned |
| `E008` | A question answered before it is raised |
| `E009` | An unknown beat name |
| `W101` | A prop that is set up and never paid off |
| `W102` | A question that is raised and never answered |
| `W103` | A declaration that no scene uses |
| `W104` | A fact that is learned and never acted on |
| `W105` | A scene that changes nothing |
| `W106` | A missing inciting incident, midpoint or climax |
| `W107` | Beats out of order, or marked twice |
| `W108` | A beat far from where it usually falls |
| `W109` | A protagonist who never changes |
| `W110` | A protagonist who is not in the climax |
| `W111` | A prop set up and paid off in the same scene |
| `W112` | Four or more scenes in a row that end the same way |

`python -m plotc explain <code>` gives the reasoning, the programming
equivalent and a minimal example for each one.

## The examples

| File | Result | What it shows |
|---|---|---|
| [`examples/cinderella.plot`](examples/cinderella.plot) | clean | A well-formed story passes with no noise |
| [`examples/romeo-and-juliet.plot`](examples/romeo-and-juliet.plot) | clean | Five deaths and one fatal secret, all consistent. Add `romeo uses feigned` to the tomb scene and plotc says who knew and who did not |
| [`examples/medea.plot`](examples/medea.plot) | 1 error | The deus ex machina Aristotle named |
| [`examples/broken.plot`](examples/broken.plot) | 5 errors, 7 warnings | A first draft, with one of nearly everything |

The three classics are in the public domain. Encoding them was the real test
of the rules: a rule that fired on *Cinderella* was a bad rule.

## The timeline

`plotc timeline --html` writes one self-contained page, with no script and
no network request, that follows the system's light or dark setting.

![Timeline of Medea](docs/medea-timeline.jpg)

From top to bottom: the structural beats against the positions they usually
take, the protagonist's running fortune, who is in each scene (a cross is a
death), and every thread from where it opens (hollow) to where it closes
(filled). A mark that a diagnostic points at is coloured, and the reason is
written beside it, so nothing is carried by colour alone. Below the chart the
same data is repeated as a table.

Generated pages for all four examples are in [`docs/`](docs/); a test fails if
they fall out of date.

## How it is built

```
plotc/
  source.py       bytes -> lines; refuses binary, non-UTF-8 and oversized input
  lexer.py        one line -> tokens with column spans
  parser.py       tokens -> statements; one bad line costs one diagnostic
  syntax.py       the statement types
  model.py        symbol table, name resolution, kind checking
  rules.py        nine flow rules over the resolved story
  compiler.py     runs the passes, applies `# plotc: allow`
  diagnostics.py  what a diagnostic is
  render.py       text and JSON output
  explain.py      the long explanation of every code
  timeline.py     text and HTML charts
  cli.py          arguments, files, exit status
tests/            129 tests
```

Decisions worth explaining:

- **One statement per line.** A syntax error cannot spread past its own line,
  so the parser recovers by construction and every problem in a file is
  reported in one run. It also means a line number identifies a statement,
  which keeps the rules short.
- **No cascades.** A reference that fails name resolution is reported once
  and dropped, so `payoff gnu` produces "not declared, did you mean `gun`?"
  and not a second error about a missing setup. A scene that had a line
  rejected is not also reported as empty. A test found the second case.
- **Errors and warnings mean different things**, as described above, and only
  errors fail the run. A convention should never break someone's build.
- **Every exception is written down.** `# plotc: allow` is per line and per
  code. There is no global off switch, because a flashback is a decision
  about one scene.
- **Messages do the teaching.** Each diagnostic says what is wrong, where,
  what related line explains it, and what to change. The wording is tested.
- **Hostile input is part of the job.** Empty files, binary files, byte order
  marks, CRLF, tabs, 200,000-character lines, escape sequences that try to
  reach the terminal, shuffled and mutated copies of the examples: all are in
  the tests, and none may raise.
- **Zero dependencies**, so a clean checkout runs on a clean Python.

## Limits

- plotc trusts the outline. If you write `setup gun` in a scene where the gun
  is not really shown, it cannot know.
- Beat positions (`W108`) and the four-in-a-row rule (`W112`) are conventions
  with thresholds chosen by judgement. They are warnings for that reason.
- Time is linear. Flashbacks and parallel timelines need `allow` comments.
- There is no editor integration yet; `--format json` is the hook for one.

## Related work

plotc is not the first program to check a story, and two projects overlap
with it. This is what their own pages say; neither was run.

- [Story Skills](https://github.com/danjdewhurst/story-skills) is a set of
  agent skills for writing fiction in Markdown, with a companion CLI. Its
  continuity check reads YAML fields on chapters and reports, among other
  things, a dead character in a later chapter and a payoff before its setup,
  and it can answer what a character knew at a given chapter. Those are the
  same ideas as `E006`, `E005` and `E007`.
- [novel](https://pkg.go.dev/github.com/darkliquid/novel) is a large Go
  toolkit and MCP server for managing manuscripts and series, with linting
  and setup graphs among many features.

What plotc does differently: it is a language and a compiler, not a layer on
a manuscript. It works on the outline before any prose exists. It reports in
compiler form (code, span, note, help, `explain`), covers structure as well
as continuity (beats, turns, the protagonist's arc), and draws the result.
The compiler analogy is the design, not a metaphor in the documentation: the
passes are a lexer, a parser, a resolver and flow rules.

## How AI tools were used

This project was built with Claude Code (Anthropic's Claude) and debugged with
Google Antigravity during the 72-hour window. teifurin chose the lane and the
idea and directed the work. Claude proposed the language design and the rule
set, wrote the code, the tests, the example outlines and this README, and ran
the tests and the browser check of the timeline page. Google Antigravity
audited the codebase for edge cases, performance bottlenecks, cross-platform
issues and timeline layout bugs, and wrote the fixes and regression tests for
them, which Claude Code then reviewed. The commit history shows the order in
which it was built.

## Credits

The example outlines summarise *Cinderella* (Charles Perrault, 1697), *Medea*
(Euripides, 431 BC) and *Romeo and Juliet* (William Shakespeare, c. 1595).
"Chekhov's gun" is Anton Chekhov's advice to playwrights. The diagnostic
format follows the Rust compiler's.
