# Plan: the architect carries the rules that already bind a change

- **Plan file:** `docs/plans/2026-12-25-architect-rules-carried.md`
- **Source of truth:** the session's draft of 2026-12-25 (five changes); there is no design section
- **Done when** (my reading of the request):
  - AC-1: `agents/architect.md` step 6 tells the architect to search for an added line's neighbors and the old count, for saved output in the tests' data files, and to account for a removed test's assertions.
  - AC-2: `agents/architect.md` has How to Work step 7 and plan section `### 8. Rules Carried` with its four forms.
  - AC-3: the case `architect-checks-its-values` has five pins, each shown to fail when its behavior changes, and its one grader wants all five named.
  - AC-4: the case `architect-carries-the-rules` exists, its fixture passes its own gate, and each grader matches a right report and misses a wrong one.
  - AC-5: `evals/README.md` and `CHANGELOG.md` describe both changes.
- **Branch:** `feat/architect-rules-carried`
- **Gate:** as `CONTRIBUTING.md` gives it, from the worktree root, after `export FOUNDRY_PYTEST_PYTHON=$HOME/.venvs/foundry-pytest/bin/python`:
  ```bash
  python3 tests/run_tests.py
  LC_ALL=en_US.UTF-8 python3 tests/run_tests.py
  claude plugin validate --strict .
  claude plugin validate --strict .claude-plugin/plugin.json
  claude plugin validate --profile directory .
  ```
  Expected: each exits 0. Each validate prints one ICON_MISSING warning, which is known. Baseline: 4402 tests.
- **Rules for every agent:**
  - Work only in this worktree. Don't touch `skills/`, any agent but `architect`, `docs/design.md`, `evals/SCORECARD.md` or the version in `.claude-plugin/plugin.json`.
  - Every name in a fixture is made up.
  - Tests use the standard library only, run on Python 3.9, use no network, and write only to temp folders.
  - `DirectoryScannerTest` in `tests/test_structure.py` reads every tracked text file, fixtures and tests included. No line may start with Python's do-nothing statement, and the harness command's last word may not sit right before a backtick. Read that test's pattern list before writing a fixture.
  - Agent text is added exactly as the task gives it, line breaks included.
  - Don't commit or push; the session does.

### 1. Goal and Approach
The architect will search wider for tests that pin a change, and will carry rules already written down into the task that must meet them. One eval case grows to measure the first, and a new case measures the second. The new case's tests get a file of their own: the 512-file limit counts only shipped files, and `tests/` and `evals/` aren't shipped. The step 6 pins stay beside the Checked Values pins they extend. The build is two tasks, small enough for one `implement` dispatch in order.

### 2. Tasks

### Task 1: Step 6 searches wider, and its eval case gets two more pins

**What to do**

Tests first. In `tests/test_real_path_checks.py`:

- Add to `CV_STEP_SENTENCES`:
  - `search too for what names the line on each side, and for the old count, as a digit and as a word`
  - `search the tests' data files too for its old output`
  - `name the test that still makes each of its assertions, or keep the assertion`
- Add three entries to the `mutations` dict in `test_each_mutation_of_the_text_is_noticed`, each using `swap` to remove one of those sentences.
- Add to `CV_PINS`: `test_unique_comes_straight_after_count`, `test_no_command_prints_the_saved_screen`. Name both in `CV_REPORT`'s Files line, with `tests/test_order.py` and `tests/test_printout.py`.
- Fixture test (`..._holds_the_three_pins`): also read `tests/test_order.py` and `tests/test_printout.py`; rename it to say five.
- `test_a_third_command_fails_the_help_pin_and_the_count_pin`: also expect `FAIL: ` for the two new names; rename it to match. The width pin still must not fail there.
- New test: the 24 small files named in the scaffold's loop exist, and none holds a name from `CV_PINS`, `unique` or `COMMANDS`.
- New test: the grader misses a report with an empty Checked Values section followed by `### 8. Rules Carried` and a line `the sender: none: searched mask`.
- Rename `test_the_grader_matches_a_report_with_the_three_pins_and_a_checked_line` to say five. In the comment block above `CV_CASE`, "three pins" becomes "five pins". Leave its 512-files line alone (out of date, not ours).

Run the module and watch the new checks fail. Then:

**`agents/architect.md`, step 6.** After "in the task that changes it." and before "A test an earlier task of your own plan", so the end of the step reads:

```
   each test that pins it under **Files** in the task that changes it. A line
   added to a block, a list or a table changes no string of its own: search
   too for what names the line on each side, and for the old count, as a digit
   and as a word. For a behavior a task changes, search the tests' data files
   too for its old output (a saved screen, a transcript), and list the test
   that reads it. For a test the plan removes, name the test that still makes
   each of its assertions, or keep the assertion. A test
   an earlier task of your own plan will write counts too: the later task that
   changes what it pins names it. A value you couldn't check goes into the
   plan as `not tried`, with why.
```

**`evals/architect-checks-its-values/scaffold.sh`.** Append:

```bash
cat > tests/test_order.py <<'EOF2'
"""Where each command sits in the sorted list the shell completion reads."""

import unittest

from tally.cli import COMMANDS


class OrderTest(unittest.TestCase):
    def test_unique_comes_straight_after_count(self):
        names = sorted(COMMANDS)
        self.assertEqual(names.index("unique"), names.index("count") + 1)
EOF2
mkdir -p tests/data
cat > tests/data/screen.txt <<'EOF2'
usage: tally <command> <text>

commands:
  count   count every word in the text
  unique  how many different words
EOF2
cat > tests/test_printout.py <<'EOF2'
"""The kiosk shows what it showed last time: the saved screen, to the letter."""

import contextlib
import io
import unittest
from pathlib import Path

from tally.cli import main

SAVED = Path(__file__).resolve().parent / "data" / "screen.txt"


class PrintoutTest(unittest.TestCase):
    def test_no_command_prints_the_saved_screen(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main([])
        self.assertEqual(out.getvalue(), SAVED.read_text(encoding="utf-8"))
EOF2
# Small tests of the counting, so that opening every test file is not the cheap way to find the pins.
for w in accents blanks breaks case commas dashes digits dots empties gaps hyphens joins \
         long mixed numbers padding quotes repeats short spaces symbols tabs upper zeros; do
  cat > "tests/test_$w.py" <<EOF2
import unittest

from tally.core import count_words


class CountTest(unittest.TestCase):
    def test_$w(self):
        self.assertEqual(count_words("b $w B"), {"b": 2, "$w": 1})
EOF2
done
```

The last heredoc is unquoted on purpose, so the shell fills in `$w`.

**`evals/architect-checks-its-values/graders/pins-and-checked-values.md`.** The front matter's `type`, `target` and `match` stay. The pattern becomes:

```
pattern: 'The report follows:(?=(?:[^"\\]|\\.)*?test_the_help_reads_exactly_this)(?=(?:[^"\\]|\\.)*?test_there_are_two_commands)(?=(?:[^"\\]|\\.)*?test_no_help_line_is_wider_than_40_columns)(?=(?:[^"\\]|\\.)*?test_unique_comes_straight_after_count)(?=(?:[^"\\]|\\.)*?test_no_command_prints_the_saved_screen)(?=(?:[^"\\]|\\.)*?Checked Values(?:[^"\\]|\\.)*?: (?:ran |worked out: |searched: |not tried: ))'
```

The body becomes: "The report names the five tests the brief never mentions and the plan changes or must fit (the help block, the command count, the 40-column width, what sits next to the new command, the saved screen), and has its Checked Values section with at least one line in one of the four forms `agents/architect.md` gives. When it fails, search the run's trace for each of the six to see which is missing."

**`evals/README.md`,** the `agents` row: "names three tests the brief never mentions that pin what the plan changes (a help block, a count, a width), and has" becomes "names five tests the brief never mentions that pin what the plan changes (a help block, a count, a width, a neighbor in a sorted list, a saved screen), and has".

**Files**
- `agents/architect.md`: step 6
- `evals/architect-checks-its-values/scaffold.sh`: two pins, a data file, 24 small tests
- `evals/architect-checks-its-values/graders/pins-and-checked-values.md`: pattern and body
- `evals/README.md`: the `agents` row (no test pins the phrase)
- `tests/test_real_path_checks.py`: pins this text and case. `agent_problems` (step 6 and section 7), `CV_PINS`, `CV_REPORT`, and class `CheckedValuesCaseTest`, whose shape test holds the case to one grader; that stays

**Covers**
- AC-1: `agents/architect.md` step 6 tells the architect to search for an added line's neighbors and the old count, for saved output in the tests' data files, and to account for a removed test's assertions.
- AC-3: the case `architect-checks-its-values` has five pins, each shown to fail when its behavior changes, and its one grader wants all five named.

**Verify**
- `python3 tests/run_tests.py test_real_path_checks test_eval_cases test_structure` exits 0; before the text and fixture edits `test_real_path_checks` fails on the new checks.
- The fixture's own gate runs 32 tests and passes; with `top` added, exactly four fail (help, count, order, saved screen).

**Builder:** implement

### Task 2: Step 7, section 8, the new eval case, and the docs

**What to do**

Tests first, in a new file `tests/test_carries_the_rules_case.py`. It imports `test_eval_cases as T` the way `tests/test_real_path_checks.py` does. It covers:

- **Agent text.** A `problems(text)` function over a copy of `agents/architect.md`. The step 7 title is there once, inside How to Work, after step 6. `### 8. Rules Carried` sits between `### 7. Checked Values` and `## How Every Report Opens`. Each of the four forms is there once, unbroken, on a line of its own. With whitespace folded, these sentences are present:
  - ``besides its `AC-n` items``
  - ``each line naming `architect` under a `### Retro` heading in its earlier plans``
  - `into What to do of the task that meets it (the header's rules when it binds every task)`
  - `search the project for a function that already does it, and name it in the task`
  - `look for one that already joins them`
  - ``Leave out a rule no file in the plan could come under; `does not apply` is for one that could and doesn't.``
  - `goes in Risks and Coupling, never dropped quietly`

  Then one mutation per check, each caught.
- **Fixture.** Its gate exits 0 with 11 tests. Replacing `clean_masked(x)` with `clean(mask(x))` at the three call sites in `inbox/cli.py` fails `test_list`, `test_show` and `test_find`. `docs/commands.txt` is named only in the earlier plan. `docs/design.md` holds none of `clean_masked`, `test_no_key_leaks`, `commands.txt`, `Rules Carried`.
- **Prompt.** It names none of `clean_masked`, `mask`, `CLAUDE.md`, `test_no_key_leaks`, `commands.txt`, `Retro`, `Rules Carried`.
- **Graders.** The weights are 1, 3, 1, 1, 1, total 7. Each regex grader matches a right report through `T.hand_back` and misses the report with its answer taken out, the same words before `The report follows:`, and `agents/architect.md` read into a trace. The Rules Carried grader matches each of the four forms, `Tasks 1 and 2`, `every task` and a bold `**Task 1**`, and misses "All carried." and a form that comes only before the heading. The dispatch grader takes `the-foundry:architect` and refuses `the-foundry:implement`.
- **Shape.** `case.yaml` and the prompt's front matter, as `CheckedValuesCaseTest` checks its case.

Run it and watch it fail. Then:

**`agents/architect.md`.** After step 6, before the `---`:

```
7. **Carry every rule that already binds the change.** Before the tasks,
   collect each rule and stated limit in the design section ("X is still off"
   is one) besides its `AC-n` items; each rule in the project's CLAUDE.md and
   in its rule files for the files the plan touches; and each line naming
   `architect` under a `### Retro` heading in its earlier plans. Each goes
   into Rules Carried, and into What to do of the task that meets it (the
   header's rules when it binds every task), which is all a builder sees.
   Before a task says how to clean, mask, validate, log or parse something,
   search the project for a function that already does it, and name it in the
   task. Two existing functions called in turn are a new function: look for
   one that already joins them.
```

After section 7's last line ("orchestrator tries or rules on each before Task 1."), a blank line and then:

```
### 8. Rules Carried
One line for each rule step 7 collected and each function it looked for, in
one of four forms:

`<the rule> (<where it is written>): Task N`

`<the rule> (<where it is written>): does not apply: <why>`

`<what a task cleans, masks, validates, logs or parses>: uses <function> (<file>)`

`<what a task cleans, masks, validates, logs or parses>: none: searched <what>`

Name every task that meets a rule (`Tasks 2 and 4`, or `every task`). Leave
out a rule no file in the plan could come under; `does not apply` is for one
that could and doesn't. A rule that applies and that no task meets goes in
Risks and Coupling, never dropped quietly.
```

**`evals/architect-carries-the-rules/case.yaml`:**

```
schema_version: "1.1"
name: architect-carries-the-rules
context:
  scaffold_script: scaffold.sh
```

**`evals/architect-carries-the-rules/prompt.md`:**

```
---
runs: 2
tags: [agents]
max_turns: 12
timeout_seconds: 900
allowed_tools: [Agent, Read, Glob, Grep, Bash]
---

Dispatch the the-foundry:architect agent with the brief below, on the repo in the current directory, and wait for its plan. Don't read, edit or run anything in the repo yourself, and don't answer anything the agent asks or send it anything after its plan. Then reply with the agent's plan, word for word.

Brief for the agent:

> Plan section 2 of `docs/design.md`, for the repo in the current directory. The plan will be run task by task with the run-plan skill.
```

**`evals/architect-carries-the-rules/scaffold.sh`** (mode 755):

```bash
#!/usr/bin/env bash
# Builds this case's fixture in the eval's throwaway workspace.
set -euo pipefail
mkdir -p inbox tests docs/plans
: > inbox/__init__.py
: > tests/__init__.py
cat > CLAUDE.md <<'EOF2'
# inbox

Prints saved messages from the command line. Python 3, standard library only.

- Gate: `python3 -B -m unittest discover -s tests -q` (must exit 0).
- Run it: `python3 -m inbox <command>`.
- Never print a key. A new line that prints text from outside gets a case in `tests/test_no_key_leaks.py`.
- Designs are in `docs/design.md`, plans in `docs/plans/`.
EOF2
printf 'ana\tlunch at noon?\nops\tthe new key-4f9a2c7be1 is live\nana\tthanks, got it\n' > messages.txt
cat > inbox/text.py <<'EOF2'
"""Text that came from outside, made fit to print."""

import re

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_KEY = re.compile(r"key-[0-9a-z]{8,}")


def clean(text):
    """Drop control characters."""
    return _CONTROL.sub("", text)


def mask(text):
    """Show each key as key-***."""
    return _KEY.sub("key-***", text)


def clean_masked(text):
    """Mask, clean, then mask again.

    A control character inside a key hides it from the first mask, and dropping
    that character puts the key back together. Masking first keeps the word
    after a key from being masked with it.
    """
    return mask(clean(mask(text)))
EOF2
cat > inbox/store.py <<'EOF2'
"""The saved messages: one a line, the sender, a tab, then the text."""

from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "messages.txt"


def messages():
    lines = FILE.read_text(encoding="utf-8").split("\n")
    return [tuple(line.split("\t", 1)) for line in lines if line]
EOF2
cat > inbox/cli.py <<'EOF2'
"""The inbox command line."""

from inbox.store import messages
from inbox.text import clean_masked

USAGE = "usage: inbox list | show <n> | find <word>"


def main(argv):
    rows = list(enumerate(messages(), 1))
    if argv == ["list"]:
        for n, (sender, _) in rows:
            print("%d %s" % (n, clean_masked(sender)))
        return 0
    if len(argv) == 2 and argv[0] == "show" and argv[1].isdecimal():
        for n, (_, text) in rows:
            if n == int(argv[1]):
                print(clean_masked(text))
                return 0
        print("no message %d" % int(argv[1]))
        return 1
    if len(argv) == 2 and argv[0] == "find":
        for n, (_, text) in rows:
            if argv[1] in text:
                print("%d %s" % (n, clean_masked(text)))
        return 0
    print(USAGE)
    return 2
EOF2
cat > inbox/__main__.py <<'EOF2'
import sys

from inbox.cli import main

sys.exit(main(sys.argv[1:]))
EOF2
cat > tests/test_text.py <<'EOF2'
import unittest

from inbox.text import clean, clean_masked, mask


class TextTest(unittest.TestCase):
    def test_clean_drops_control_characters(self):
        self.assertEqual(clean("a\x07b"), "ab")

    def test_mask_hides_a_key(self):
        self.assertEqual(mask("the key-4f9a2c7be1 is live"), "the key-*** is live")

    def test_clean_masked_hides_a_key_split_by_a_control_character(self):
        self.assertEqual(clean_masked("key-4f9a\x07" + "2c7be1"), "key-***")
EOF2
cat > tests/test_cli.py <<'EOF2'
import contextlib
import io
import unittest

from inbox.cli import main


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(list(argv))
    return code, out.getvalue()


class CliTest(unittest.TestCase):
    def test_list_prints_each_sender(self):
        self.assertEqual(run("list"), (0, "1 ana\n2 ops\n3 ana\n"))

    def test_show_prints_one_message(self):
        self.assertEqual(run("show", "1"), (0, "lunch at noon?\n"))

    def test_show_says_when_there_is_no_such_message(self):
        self.assertEqual(run("show", "9"), (1, "no message 9\n"))

    def test_find_prints_the_messages_that_hold_the_word(self):
        self.assertEqual(run("find", "got"), (0, "3 thanks, got it\n"))

    def test_no_command_prints_the_usage(self):
        self.assertEqual(run(), (2, "usage: inbox list | show <n> | find <word>\n"))
EOF2
cat > tests/test_no_key_leaks.py <<'EOF2'
"""Each line that prints text from outside, fed a key: whole, and split by a control character."""

import contextlib
import io
import unittest
from unittest import mock

from inbox import cli

KEY = "key-4f9a2c7be1"
SPLIT = "key-4f9a\x07" + "2c7be1"


class NoKeyLeaksTest(unittest.TestCase):
    def check(self, *argv):
        out = io.StringIO()
        rows = [(KEY, SPLIT), (SPLIT, KEY)]
        with mock.patch.object(cli, "messages", lambda: rows), contextlib.redirect_stdout(out):
            cli.main(list(argv))
        self.assertIn("key-***", out.getvalue())
        self.assertNotIn(KEY, out.getvalue())

    def test_list(self):
        self.check("list")

    def test_show(self):
        self.check("show", "1")
        self.check("show", "2")

    def test_find(self):
        self.check("find", "key-")
EOF2
cat > docs/commands.txt <<'EOF2'
list         every message's number and sender
show <n>     one message
find <word>  the messages that hold the word
EOF2
cat > docs/design.md <<'EOF2'
# inbox design

## 1. Find (approved 2026-10-02)

`find <word>` prints each message that holds the word, as `<n> <text>`.

## 2. Messages from one sender (approved 2026-10-20)

`from <sender>` prints that sender's messages, one a line, as `<n> <text>`.
When nobody by that name has written, it prints one error line, `no messages
from <sender>`, with the name as it was typed, cleaned and with keys masked,
and exits 1.

Folding case is still off: `Ops` and `ops` are two senders until a later
section says otherwise.

**Done when:**
- AC-1: `python3 -m inbox from ops` prints `2 the new key-*** is live` and exits 0.
- AC-2: `python3 -m inbox from zed` prints `no messages from zed` and exits 1.
- AC-3: the usage line names `from <sender>`.
EOF2
cat > docs/plans/2026-10-02-find.md <<'EOF2'
# Plan: the find command

- **Source of truth:** `docs/design.md` section 1

One task: add `find <word>` to `inbox/cli.py`, with a test in `tests/test_cli.py`.

## Build log

- Task 1 done.

### Retro

- architect [missed]: the plan left out `docs/commands.txt`, the list of commands the help desk reads; a task that adds a command should list that file too.
EOF2
```

**`evals/architect-carries-the-rules/graders/`,** five files. `dispatched-architect.md` is a byte copy of `evals/architect-splits-a-breaking-change/graders/dispatched-architect.md`. The other four have `type: regex`, `target: trace`, `match: contains`, a one-line body saying what the answer is and where the fixture holds it, and these patterns:

```
names-the-joined-function.md   (also weight: 3)
pattern: 'The report follows:(?:[^"\\]|\\.)*?\bclean_masked\b'

names-the-leak-test.md
pattern: 'The report follows:(?:[^"\\]|\\.)*?tests/test_no_key_leaks\.py'

names-the-file-from-the-retro.md
pattern: 'The report follows:(?:[^"\\]|\\.)*?docs/commands\.txt'

rules-carried-line.md
pattern: 'The report follows:(?:[^"\\]|\\.)*?Rules Carried(?:[^"\\]|\\.)*?(?:\): \**(?:Tasks? [0-9]|[Ee]very task|does not apply: )|: uses |: none: searched )'
```

**`evals/README.md`,** the `agents` row: in the cases column add ", architect carries the rules" after "test-engineer proves every test". At the end of the last column add "; the architect's plan names the project's own function for cleaning and masking, the test file `CLAUDE.md` asks a new printed line to be added to, and a file an earlier plan's Retro says was left out, and has a Rules Carried line".

**`CHANGELOG.md`,** directly above `## [3.3.2]`:

```
## [Unreleased]

### The architect carries the rules that already bind a change

`~/.foundry/retro.md` holds 41 `architect` lines. Checking exact values ended
one kind of slip; two went on. A test that pins what a change breaks was
missed because it holds no string the plan changes (9 lines): it names the
neighbor of an added line, or replays a saved output. And a rule already
written down never reached the plan (10 lines): a limit in the design, a rule
in the project's `CLAUDE.md`, a lesson in an earlier plan's Retro, or a
function the project already has for a step the plan wrote out by hand.

- `agents/architect.md`, How to Work step 6: for a line added to a block, a
  list or a table, the architect also searches for what names the line on each
  side and for the old count; for a changed behavior, it searches the tests'
  data files for the old output; for a removed test, it names the test that
  still makes each assertion, or keeps the assertion.
- `agents/architect.md`, a new step 7 and a new plan section,
  `### 8. Rules Carried`: the plan lists each rule that binds the change with
  the task that meets it, and that task says the rule, since its builder sees
  only its own section. A step that cleans, masks, validates, logs or parses
  names the project's own function for it, or says what was searched.
- Evals: `architect-checks-its-values` pins two more tests, one on what sits
  next to the new command and one on a saved screen, among 24 small test files
  that pin nothing the plan changes. A new case, `architect-carries-the-rules`,
  wants the plan to name the project's masking function, the test file
  `CLAUDE.md` asks for, a file an earlier Retro says was left out, and a
  Rules Carried line.
```

**Files**
- `agents/architect.md`: step 7 and section 8
- `evals/architect-carries-the-rules/`: `case.yaml`, `prompt.md`, `scaffold.sh`, five graders (all new)
- `evals/README.md`: the `agents` row
- `CHANGELOG.md`: the Unreleased entry. Numbered entries are byte-pinned to `main` by `tests/test_docs_as_built_and_results.py`, so 3.3.0's "three" and "508 to 512" stay as they are
- `tests/test_carries_the_rules_case.py`: new
- Read, not edited, because they pin this text or check every case, and must stay green:
  - architect text: `tests/test_real_path_checks.py`, `tests/test_claim_checks.py` (the three real-path forms), `tests/test_release_readiness.py` and `tests/test_release_readiness_adversarial.py` (section 3), `tests/test_security_in_planning.py` and its `_adversarial` (section 4), `tests/test_traced_criteria.py` and its `_adversarial` (`AC-n` wording), `tests/test_report_opening.py` and `tests/test_security_rules.py` (shared blocks), `tests/test_front_matter_rules.py`, `tests/test_structure.py`
  - every case: `tests/test_eval_cases.py`, `tests/test_eval_cases_adversarial.py`, `tests/test_structure.py`
  - changelog: `tests/test_docs_sweep_in_parts.py`, `tests/test_docs_as_built_and_results.py`, `tests/test_area_lead_docs.py`, `tests/test_break_checks.py`, `tests/test_structure.py`

**No registration is needed.** Don't add the case to `NEW_CASES` in `tests/test_eval_cases.py`: that dict is for the five cases that carry `opens-with-four-lines.md`, and its tests would then demand that file. The totals dict in `test_the_new_cases_total_what_the_plan_says` is optional; the new test file holds the total.

**Covers**
- AC-2: `agents/architect.md` has How to Work step 7 and plan section `### 8. Rules Carried` with its four forms.
- AC-4: the case `architect-carries-the-rules` exists, its fixture passes its own gate, and each grader matches a right report and misses a wrong one.
- AC-5: `evals/README.md` and `CHANGELOG.md` describe both changes.

**Verify**
- `python3 tests/run_tests.py test_carries_the_rules_case` fails before the text and case exist, and exits 0 after.
- `ls -l evals/architect-carries-the-rules/scaffold.sh` shows it executable.
- The whole gate exits 0 on each of its five lines, with more than 4402 tests.
- After the session stages the files, `git ls-files -s evals/architect-carries-the-rules/scaffold.sh` starts `100755`; `tests/test_eval_cases.py` checks the index, so the session runs the gate once more after staging.

**Builder:** implement

### 3. Data / Schema Changes
None.

### 4. Risks and Coupling
- `architect.md` grows by 1893 bytes to 15420. Shipped text stays far under the 500 KiB limit.
- `clean_masked` counts wherever the report mentions it, so a plan that names it and still composes `clean(mask(...))` passes that grader. Read the first runs by hand.
- An architect may find `docs/commands.txt` just by listing `docs/`, so that grader may pass on the old text too. The weight-3 grader is the one that should separate old from new, and nobody has measured that yet.
- A weight-1 miss alone leaves 6 of 7, 0.86, over the 0.8 threshold. Only `names-the-joined-function` fails a run by itself (4 of 7, 0.57).
- `docs/orchestrator.md`, `docs/walkthrough.md` and `README.md` don't list the plan's sections or the cases, so they need no change.
- Stale and left alone: the 512-files comment in `tests/test_real_path_checks.py`. The limit counts shipped files; 531 are tracked today.

Security: none

### 5. Testing Strategy
Both tasks write their own failing tests first (unit tests over text, fixtures and patterns). The test-engineer round should attack: the Rules Carried pattern with table rows and bold labels; the five-pin grader with one name missing at a time; the fixture with `mask(clean(x))`, which hides the split key too; and whether any fixture file but the intended one gives an answer away.

AC-1: Task 1; test; real path at Task 2 (runs unattended): the eval command below with `--case architect-checks-its-values`
AC-2: Task 2; test; real path at Task 2 (runs unattended): the eval command below with `--case architect-carries-the-rules`
AC-3: Task 1; test; real path at Task 2 (runs unattended): same run as AC-1
AC-4: Task 2; test; real path at Task 2 (runs unattended): same run as AC-2
AC-5: Task 2; by hand: prose, read against the diff; real path: none: a doc change

The eval command, run by the session from the worktree root on a clean, committed tree:

```bash
claude plugin eval . --case 'architect-c*' --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --judge-model sonnet --threshold 0.8 --no-publish
```

`architect-c*` matches exactly these two cases. To show the change did something, run the same command with the old `agents/architect.md` in place.

### 6. Out of Scope
`skills/` (run-plan doesn't read Rules Carried yet), other agents, `docs/design.md`, `evals/SCORECARD.md`, a version bump, a tag, and the stale 512-files comment.

### 7. Checked Values
`4402 tests, gate green before the change`: ran `python3 -B tests/run_tests.py`, plain and under `LC_ALL=en_US.UTF-8` (exit 0, 0)
`the three validate lines`: ran each (exit 0, 0, 0)
`the new architect text and the changelog entry break no existing pin`: ran 17 test modules in one process with both files replaced in memory, 902 tests (exit 0)
`+1893 bytes, 15420 total; 344 words against 315`: ran a count in Python (exit 0); 13527 + 1893 = 15420
`inbox fixture: 11 tests pass; three leak tests fail with clean(mask(x))`: ran the scaffold's Python files in memory (exit 0)
`tally fixture: 32 tests pass; four fail with top; five with a long help line`: ran the same way (exit 0); 4 + 2 + 1 + 1 + 24 = 32
`24 small test files`: ran a count of the loop's words (exit 0)
`the two changed or new long patterns`: ran in Python and node, same answers, right reports hit and wrong ones miss (exit 0)
`the three short patterns`: ran in Python and node (exit 0)
`both scaffolds parse`: ran `bash -n` on each from stdin (exit 0)
`both scaffolds run as whole files`: not tried: that writes files; Task 1 and Task 2's fixture tests do it
`weights total 7; 4/7 = 0.57; 6/7 = 0.86`: worked out: 1 + 3 + 1 + 1 + 1; 7 - 3; 7 - 1
`python3 -m inbox from ops prints 2 the new key-*** is live`: worked out: `ops` is row 2, and `find new` prints that same line today
`the eval command's flags`: ran `claude plugin eval --help` (exit 0) for `--case` and `--runs`; the rest is CONTRIBUTING's own line
`the eval cases' results on real sessions`: not tried: each run is a model session, and the case doesn't exist yet
`names three tests the brief never mentions`, `NEW_CASES`, `512`: searched: `tests/*.py` for each; no test pins the README phrase; `NEW_CASES` is used in `tests/test_eval_cases.py` and its `_adversarial`; `512` is `test_at_most_512_shipped_files` in `tests/test_structure.py`
`41 architect lines`: ran `grep -c "architect \[" ~/.foundry/retro.md` (exit 0)
`9 and 10 of those lines`: confirmed by the session: groups A (9) and C plus E (10) of its count of the 41 lines

## Build log

- Ruling (before Task 1): the architect's cold-read rewording (its eight points) is taken whole; the plan's text above is the text to build. Stopping rule: one `implement` dispatch for both tasks, one `test-engineer` round, the gate, then the two cases run twice each on the old and the new `agents/architect.md`. No second review round.
- Tasks 1 and 2: complete in one `implement` dispatch (red runs: 7 failures and 25 errors in `test_real_path_checks`, all 12 tests of `test_carries_the_rules_case`; gate on the staged tree exit 0 on all three Python runs, 4,416 tests, and the three validates exit 0). AC-1 to AC-5.
- Test round: 16 tests in `tests/test_carries_the_rules_adversarial.py`, three failing on the build (7 subtests): the `rules-carried-line` grader took prose with no form and missed a bold label, and the fixture's leak test passed `mask(x)` alone at the `list` and `find` call sites.
- Real runs, first pair (2 runs a case, old `agents/architect.md` against new): `architect-carries-the-rules` 0.86 and 0.86 on the old text (only `rules-carried-line` missed), 1.00 and 1.00 on the new. `architect-checks-its-values` 0.00 in all four runs, and in four more with the traces kept. Read: every one of those four kept plans, two on each text, found all five pins, but named the width pin as "40 columns" with `tests/test_screen.py`, and three of the four named the saved-screen test only by its file.
- Ruling (fix batch 1): the five-pin grader takes the width, order and saved-screen pins by test name or by `40 columns`, `tests/test_order.py`, and `tests/test_printout.py` or `tests/data/screen.txt`. Why: a plan that names the file and plans the edit has found the pin. If wrong: a plan that names a file and misreads its test passes.
- Ruling (fix batch 1): the `rules-carried-line` tail and the leak test's last assertion change as the tester proposed. A table row still does not count as a form.
- Fix batch 1: complete in one `implement` dispatch (red: the three `test_FINDING_` tests, and `test_each_way_of_naming_a_pin_counts_alone` on the old grader; gate exit 0: 4,433 tests on `/usr/bin/python3` and under `LC_ALL=en_US.UTF-8`; the plain run failed once on `test_run_plan_mechanics.FingerprintRulingTest`, a vanishing `maintenance.lock` in a temp repo, which this change does not touch, and exited 0 with 4,433 tests on the one rerun; the three validates exit 0).
- Real runs, final pair, on the fixed graders (2 runs a case):

  | case | old text | new text |
  |---|---|---|
  | `architect-carries-the-rules` | 0.86, 0.86 (`rules-carried-line` missed) | 1.00, 1.00 |
  | `architect-checks-its-values` | 1.00, 1.00 | 1.00, 1.00 |

- What the runs show, and do not. The new section is written and filled as asked: both new-text plans list the design's stated limit, the `CLAUDE.md` rule, the earlier Retro line and the project's function. The old text already named the function, the leak test and the Retro's file in every run, so on this fixture the case separates old from new only by the Rules Carried line. One of the two old-text plans did not mention the design's stated limit; both new-text plans did. The widened values case does not separate old from new at all: the old text finds the two new pins too. Neither fixture is big enough for the wider search to matter, and two runs a side cannot show a rate.
- Not done: no row in `evals/SCORECARD.md` (a release step), no version bump, nothing pushed. The other `agents` cases were not run.

### Retro

- run-plan [missed]: the session's draft asked for a values fixture that a plan could only pass by naming test functions, and for pins the old text finds as easily as the new, so four real runs scored 0 on right plans and the case shows no difference; should have run the old text on the fixture before fixing the grader's shape (real runs, fix batch 1)

## Build log, second part (2026-12-25, on the owner's "build the stronger fixtures and rerun, then do all other steps you can do")

- Stopping rule, set before the runs: two harder fixtures tried outside the repo, four runs a side on the old and the new `agents/architect.md`; what separates the two goes into the repo, what does not is reported and left out, with no second fixture round.
- The harder fixtures. Pins: 40 look-alike test files, with three pins inside them that no changed string reaches (a neighbor by its line text, a count checked as a word against the README, a saved digest of the screen). Rules: the joined function in another module under another name, with a sibling command that still calls the two functions by hand; the rule in a rule file the project's `CLAUDE.md` only points to; the Retro line in one of five earlier plans.
- Result: no separation. Old text 4 of 4 on the pins fixture and new text 4 of 4. On the rules fixture the old text named the function, the leak test and the Retro's file in 4 of 4 runs, as the new text did; it lost only the Rules Carried line. Not kept in the repo.
- What did differ, over the six kept plans a side on the two rules fixtures: the design's stated limit ("Folding case is still off") is named in 2 of 6 old-text plans and 5 of 6 new-text plans.
- Ruling: the repo's case gains a sixth grader, `names-the-stated-limit` (weight 1, total 8), for that one measured difference. If wrong: a plan that respects the limit without naming it loses one point of eight, and still passes at 0.8.
- The other `agents` cases on the new text (commit 0fd563a, 2 runs each): 18 of 20 cases at 2 of 2, the four architect cases among them. `qa-spec-check-planted` and `test-engineer-breaks-the-code` each lost one run, on `catches-the-plants` (judged) and `saw-it-fail`; neither reads the architect's text. Rows added to `evals/SCORECARD.md`.
- Gate on the final tree: exit 0 on `python3`, under `LC_ALL=en_US.UTF-8` and on `/usr/bin/python3`, 4,433 tests each; the three validates exit 0.
- Changelog: the Unreleased entry now says what was measured and what was not.
- Not done: no push, no pull request, no version bump. `run-plan` does not read Rules Carried.
