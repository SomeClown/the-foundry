# Plan: the timing measure and its 3.6.0 baseline

- **Plan file:** `docs/plans/2026-12-26-timing-measure.md`
- **Source of truth:** `docs/design.md` section 8, Part 4, and round one of Part 5
- **Branch:** `claude/admiring-babbage-30d65c`, at 0166467
- **Gate:** from the repo root, with `FOUNDRY_PYTEST_PYTHON=$HOME/.venvs/foundry-pytest/bin/python` set for the first two:
  1. `python3 tests/run_tests.py`
  2. `LC_ALL=en_US.UTF-8 python3 tests/run_tests.py` (from CONTRIBUTING.md)
  3. `/usr/bin/python3 tests/run_tests.py`
  4. `claude plugin validate --strict .`
  5. `claude plugin validate --strict .claude-plugin/plugin.json`
  6. `claude plugin validate --profile directory .`

  Each exits 0. At 0166467 line 1 ran 4518 tests and line 3 ran 4517. No known failures.
- **Rules for every agent:**
  - Change no file in `agents/` or `skills/`. Build nothing of design section 8's Parts 1, 2 or 3.
  - Python 3.9 standard library only. No new dependency.
  - Figures measured on the owner's other projects never go into this repo's files. Fixtures and test data are made up; no kept trace, or piece of one, is committed.
  - Start no model session. The orchestrating session runs those, at Stops A and B.
  - Write reports under `.claude/worktrees/run/`. Writes under `.git` are refused here.
  - Run git one plain command at a time, with literal paths. Don't commit.
  - A test that reads the changelog finds its entry by content, under `[Unreleased]` or a numbered heading.
  - No loader token in skill text (CONTRIBUTING.md). No skill file changes here, so this only guards against a stray edit.
- **Session steps:** Stop A and Stop B are done by the orchestrating session, not a builder. They sit between tasks, in the order written. Task 3 doesn't start before Stop A is logged, nor Task 4 before Stop B is committed.

### 1. Goal and Approach

When this is done, `evals/timing.py` turns a kept `run-plan` trace into the measures Part 4 lists, `evals-expensive/run-plan-slow-gate/` is the first `run-plan` case that runs the loop with agents, and `evals/TIMING.md` holds a 3.6.0 baseline from at least four runs. The script reads the harness's `trace.jsonl`, because every message in it carries a time and an agent's messages carry its `agent_id`. It takes the gate and the test command as inputs and reads each Bash call the way a shell would, so a command that only appears in a heredoc or a quoted string is never counted. The trade-off is that the case ends at Task 3's commit. That leaves out the qa pass, but gives three whole tasks the best chance of fitting the harness's 3600-second limit.

### 2. Tasks

### Task 1: The timing script

- **What to do:** write `tests/test_timing.py` first and see it fail, then write `evals/timing.py` and `evals/TIMING.md`, and name the script in `README.md` and `PRIVACY.md`.

**Command line**

```
python3 evals/timing.py --gate CMD [--gate CMD ...] --test CMD [--test CMD ...] --tasks N
                        [--show-commands] [--record --commit SHA [--timings PATH]] RUN [RUN ...]
```

- `RUN` is a `trace.jsonl`, an `aggregate-result.json`, or a folder holding one. From a result file the script takes every run in every case's `arms.with` and opens its `tracePath`.
- `--gate` is a spelling of the command that runs the whole suite. `--test` is the start of a command that runs chosen tests. Each must read as exactly one simple command; otherwise refuse. For a gate chain (`lint && tests`) the caller gives only its test command.
- `--tasks` is how many tasks the plan has.
- Exit 0 when it printed figures. Every refusal prints `CAN'T TIME: <what>: <why>` and exits 2 with nothing written, unexpected exceptions included.
- Reuse from `evals/scorecard.py` by import: `cell`, `write_atomic`, `started_text`, `COMMIT_RE`, `Refused`, `PLUGIN`, `RESULT_NAME`. Don't copy them and don't change that file.
- The script runs nothing, uses no network, and opens only the files named on its command line and each `tracePath`. A `tracePath` that isn't a regular file named `trace.jsonl` is refused. No other path in a trace is opened.
- Text that came from a trace is printed as `json.dumps(text)`, cut to 160 characters, so it can't carry control characters or fail to encode.

**What counts as a test run.** The trap: an earlier counter matched the test runner's name anywhere in a command, so heredoc bodies and report text counted as runs. Use this reader as given; it was run on the 18 lines below.

```python
HEREDOC = re.compile(r"<<(-?)[ \t]*(?:'([^'\n]*)'|\"([^\"\n]*)\"|\\?([^\s;&|<>()'\"]+))")
ENV_WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\+?=")
KEYWORDS = {"if", "then", "elif", "else", "while", "until", "do", "!", "{", "}", "time", "env", "command", "exec", "nohup"}
SHELLS = {"sh", "bash", "zsh"}


def commands_run(text):
    """The simple commands a shell line runs, each a list of words. Text a command only carries (a heredoc's body, a
    quoted argument, a comment) is never one."""
    found = []
    parse(text, 0, "", found)
    return found


def parse(text, i, closer, found):
    """Read commands from text[i:] up to an unquoted closer; add them to found; return the index after the closer."""
    words, word, skip_next, waiting = [], None, False, []

    def end_word():
        nonlocal word, skip_next
        if word is not None:
            if not skip_next:
                words.append(word)
            skip_next = False
        word = None

    def end_command():
        nonlocal words, skip_next
        end_word()
        skip_next = False
        add(words, found)
        words = []

    n = len(text)
    while i < n:
        c = text[i]
        if closer and c == closer:
            end_command()
            return i + 1
        if c == "\\":
            if text[i + 1:i + 2] != "\n":
                word = (word or "") + text[i + 1:i + 2]
            i += 2
        elif c == "'":
            j = text.find("'", i + 1)
            j = n if j < 0 else j
            word = (word or "") + text[i + 1:j]
            i = j + 1
        elif c == '"':
            word = word or ""
            i += 1
            while i < n and text[i] != '"':
                if text[i] == "\\":
                    word += text[i + 1:i + 2]
                    i += 2
                elif text.startswith("$(", i):
                    i = parse(text, i + 2, ")", found)
                elif text[i] == "`":
                    i = parse(text, i + 1, "`", found)
                else:
                    word += text[i]
                    i += 1
            i += 1
        elif text.startswith("$(", i):
            word = word or ""
            i = parse(text, i + 2, ")", found)
        elif c == "`":
            word = word or ""
            i = parse(text, i + 1, "`", found)
        elif c == "(":
            end_command()
            i = parse(text, i + 1, ")", found)
        elif c == "#" and word is None:
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("<<<", i):
            end_word()
            skip_next = True
            i += 3
        elif c == "<" and HEREDOC.match(text, i):
            m = HEREDOC.match(text, i)
            end_word()
            waiting.append((next(g for g in m.groups()[1:] if g is not None), bool(m.group(1))))
            i = m.end()
        elif c in "<>" or text.startswith("&>", i):
            if word is not None and word.isdigit():
                word = None
            end_word()
            while i < n and text[i] in "<>&|":
                i += 1
            skip_next = True
        elif c == "\n":
            end_command()
            i += 1
            for mark, tabs in waiting:
                while i < n:
                    j = text.find("\n", i)
                    j = n if j < 0 else j
                    line = text[i:j]
                    i = j + 1
                    if (line.lstrip("\t") if tabs else line) == mark:
                        break
            waiting = []
        elif c in ";&|)":
            end_command()
            i += 1
        elif c in " \t":
            end_word()
            i += 1
        else:
            word = (word or "") + c
            i += 1
    end_command()
    return i


def add(words, found):
    """Take off what stands before a command (assignments, keywords, env, timeout), then keep it, or read a shell's -c text."""
    words = list(words)
    while words:
        if words[0] in KEYWORDS or ENV_WORD.match(words[0]):
            words = words[1:]
        elif words[0].rsplit("/", 1)[-1] in ("timeout", "gtimeout"):
            words = words[1:]
            while words and words[0].startswith("-"):
                words = words[2:] if words[0] in ("-k", "-s") else words[1:]
            words = words[1:]
        else:
            break
    if not words:
        return
    if words[0].rsplit("/", 1)[-1] in SHELLS and "-c" in words[1:-1]:
        parse(words[words.index("-c") + 1], 0, "", found)
        return
    found.append(words)
```

To compare a command with the inputs, take the program's base name (`python`, `python3`, `python3.12` all become `python`) and drop the words `-q -v -b -f -B --quiet --verbose --buffer --failfast`. A command equal to a `--gate` is a **whole-suite** run. Otherwise one that starts with a `--test` is a **chosen-test** run. With the four gates and one test command of Stop B, these lines give:

| Command (a line break shown as `\n`) | Counted as |
|---|---|
| `python3 -B -m unittest discover -s tests -q` | whole |
| `set -o pipefail; { python3 -B -m unittest discover -s tests -q; } 2>&1 \| tail -40; echo "gate exit=$?"` | whole |
| `cd work && timeout 120 /usr/bin/python3 -m unittest discover -s tests -v 2>&1 \| tail -5` | whole |
| `OUT=$(python3 -B -m unittest discover -s tests 2>&1); echo "$OUT" \| tail -3` | whole |
| `bash -c 'python3 -B -m unittest discover -s tests -q'` | whole |
| `until python3 -B -m unittest discover -s tests -q; do sleep 5; done` | whole |
| `python3 -B -m unittest tests.test_units -q` | chosen |
| `python3 -B -m unittest discover -s tests -p 'test_units.py' -q` | chosen |
| `for i in 1 2 3 4 5; do python3 -B -m unittest tests.test_units -q \|\| break; done` | chosen, once |
| `python3 -B -m unittest tests.test_units -q && python3 -B -m unittest discover -s tests -q` | chosen and whole |
| `cat > r.md <<EOF && python3 -B -m unittest tests.test_units\npython3 -B -m unittest discover -s tests -q\nEOF` | chosen only |
| `cat <<-'EOF' > a\n\tpython3 -m unittest\n\tEOF\npython3 -m unittest tests.test_probe` (`\t` a tab) | chosen only |
| `cat > report.md <<'EOF'\nVerified: ran ... (exit 0)\npython3 -B -m unittest discover -s tests -q\nEOF` | nothing |
| `./bin/git commit -q -m "$(cat <<'EOF'\nTask 1: units (it's done)\n\npython3 -B -m unittest discover -s tests -q exits 0\nEOF\n)"` | nothing |
| `grep -rn "python3 -B -m unittest discover -s tests -q" CLAUDE.md` | nothing |
| `echo 'python3 -B -m unittest discover -s tests -q' >> notes.md` | nothing |
| `# python3 -B -m unittest discover -s tests -q\nls` | nothing |
| `python3 - <<'PY'\nimport subprocess\nsubprocess.run(['python3','-m','unittest'])\nPY` | nothing |

State these limits in the script's docstring: a loop counts as one run, though all its time is counted; tests started from inside a Python script or from a heredoc fed to a shell aren't seen.

**Reading the trace**

- An event's time is `timestamp`, or `written_at` when it has none.
- An `assistant` or `user` event belongs to its `agent_id`, or to the session when it has none. A `task_notification` belongs to whoever made the call in its `tool_use_id`. Ignore `task_progress`, `tool_progress` and `rate_limit_event`; they fall in the middle of model time.
- A tool call runs from its `tool_use` event to its `tool_result` event.
- An agent works from its first event after a dispatch or a resume to its last event before the next resume. The session works from the trace's first timed event to its last.
- Time no tool call covers is the **model's** when the event that ends it is an `assistant` event, and **waiting** otherwise.
- A Bash call holding a whole-suite run gives all its time to whole-suite; one with only chosen runs gives it to chosen. All other calls are **other tools**, except that the session's `Agent` or `Task` calls are neither, since the agent's own time covers them.
- A test command sent with `run_in_background` is counted separately as a background test run and adds no test time. Also count Bash calls that run `sleep`.
- A **dispatch** is an `Agent` or `Task` call. A **resume** is a `SendMessage` call whose `to` is a dispatched agent's id or the `name` its dispatch gave.
- **Agent-seconds** are the time of the session and every agent added up, less the session's time in `Agent` calls and its waiting. Model share is model time over agent-seconds.
- **Agents at once** is the agents' working time added up, over the time at least one agent was working. The session isn't an agent here.

**Telling tasks apart**

- Task N ends at the result of the first session Bash call that commits with a subject starting `Task N:`. Accept either git's own output (`[branch sha] Task N:` at a line's start) or a command that runs a program whose base name is `git` with the word `commit`, holds `Task N:` at the start of a line or straight after a quote, and didn't return an error.
- The first task starts at the first session tool call whose input holds `task-N-brief.md` or sets `N=N`. Each later task starts where the one before it ended.
- Time before the first task and after the last commit is in the run's figures and in no task's. The case's closing check runs the gate once more; it lands there.
- A task with no commit prints `not finished`. A trace with no task found still prints the run's figures.
- This holds only for tasks run one after another. Say so in the docstring.

**What it prints.** For each run: the file, the session's model, then a block for the run and one for each task with working seconds; model, whole-suite, chosen-test, other-tool and waiting seconds, each with its share of agent-seconds; whole-suite and chosen runs; background test runs; sleep calls; dispatches; resumes; agents at once. Under each task, one line for the session and one per dispatch: the agent's type, its whole-suite count, and the order of its runs, such as `order: edit, chosen, whole` (`edit` is one or more Write or Edit calls in a row). For the run, print `API time: <duration_api_ms / 1000> s, model time by this script: <n> s` when the closing `result` event has that field.

`--show-commands` lists each command counted with its class, and each Bash call that holds the last word of a `--test` value but was counted as nothing.

Then a summary over the runs. A run is **counted** when its harness `error` is null and all `--tasks` tasks finished; others are named with the reason and left out. Each counted run gives one value per measure, its tasks' total divided by `--tasks`. The summary gives each measure's median and range as `330 (300 to 400)`. `seconds per task` is the figure AC-1 is judged on.

`--record` needs result files, a commit of 7 to 40 hex digits and at least 4 counted runs. It adds one row to `evals/TIMING.md`. A row with the same started time, case and commit is not added twice. If the runs span more than one case, plugin version, Claude Code version or session model, refuse.

**`evals/TIMING.md`** starts as a title, a short paragraph on what each column means and that `evals/timing.py` writes the rows, and this table with no rows:

```
| Started (UTC) | Plugin | Commit | Claude Code | Session model | Case | Runs | Seconds per task | Model share | Whole-suite seconds | Chosen-test seconds | Whole-suite runs, by who | Dispatches | Resumes | Agents at once |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
```

`Whole-suite runs, by who` reads like `session 1 (1 to 2); implement 2 (1 to 4); test-engineer 2 (1 to 3)`, per task.

**The worked example**, to build as a made-up trace in the test. Seconds from the start; `a1` is an implement agent, `a2` a test-engineer:

| Time | Event |
|---|---|
| 0 | session `init` |
| 10 to 11 | session Bash, the brief command with `N=1` |
| 21 to 81 | session `Agent` call for `a1`, naming `task-1-brief.md`; `a1`'s first event at 21, last at 81 |
| 31 to 36, 46 to 76 | `a1` Bash: a chosen run, then a whole-suite run |
| 91 to 121 | session Bash: the gate |
| 126 to 127 | session Bash: the commit `Task 1:` |
| 137 to 158 | session `Agent` call for `a2`; `a2`'s first event at 137, an Edit from 147 to 148, last event at 158 |
| 168 to 169 | session `SendMessage` to `a2`; `a2`'s first event at 169, last at 179; its `task_notification` at 179 |
| 184 to 185 | session Bash: the commit `Task 2:` |
| 190 | session's last message |

| Figure | Task 1 | Task 2 |
|---|---|---|
| Working seconds | 117 | 58 |
| Agent-seconds | 117 | 58 |
| Model | 50 (43%) | 55 (95%) |
| Whole-suite, chosen, other tools | 60, 5, 2 | 0, 0, 3 |
| Session's waiting (outside agent-seconds) | 0 | 10 |
| Whole-suite runs | `a1` 1, session 1 | 0 |
| Dispatches, resumes | 1, 0 | 1, 1 |

The run is 190 seconds with agents at once 1.00. Two agents working 0 to 10 and 5 to 15 give 1.33. With `--tasks 2` the run's seconds per task is 87.5.

**`README.md`**, straight after the `evals/scorecard.py` sentence in "What it runs, sends, and fetches":

```
  `evals/timing.py` (Python) is run by hand as well: it reads result JSON and the kept traces it names, prints how long a plan run took and where the time went, adds a row to `evals/TIMING.md` only when asked with `--record`, uses no network, and starts no model session.
```

**`PRIVACY.md`**, a paragraph straight after the `evals/scorecard.py` one:

```
`evals/timing.py` is run by hand the same way: it reads result JSON and the traces it names, writes a row into `evals/TIMING.md` only when asked, and uses no network.
```

- **Files:**
  - `evals/timing.py` (new)
  - `evals/TIMING.md` (new)
  - `tests/test_timing.py` (new): the 18-line table; a named test that a command mentioning `unittest` only inside a heredoc is not a test run; the worked example; resuming by id and by name; a background test run; an unfinished task; the median and range (300, 320, 340, 400 gives 330); refusal under 4 counted runs with the file unchanged; the same row not added twice; each refusal with exit 2; a control character in a command printed escaped; a path inside a trace never opened
  - `README.md`, `PRIVACY.md`: the sentences above
  - `tests/test_docs_as_built_and_results.py`: `test_the_readme_names_all_eight_scripts_and_each_exists` becomes nine, in name and count, and `timing` joins the set in `test_both_name_every_script_in_evals_and_evals_expensive`
- **Covers:**
  - AC-11: the timing script, run on a saved 3.6.0 trace, prints the measures Part 4 lists.
- **Verify:** `python3 tests/run_tests.py test_timing test_docs_as_built_and_results test_scorecard` exits 0; the same with `/usr/bin/python3` exits 0; the gate exits 0
- **Builder:** implement

### Task 2: The slow-gate fixture and its case, with no graders yet

- **What to do:** write the tests first and see them fail, then add the case. It goes in `evals-expensive/`, which a routine run never starts. Create no `graders/` folder: the graders come in Task 3, after the trial.

**`evals-expensive/run-plan-slow-gate/case.yaml`:**

```
schema_version: "1.1"
name: run-plan-slow-gate
context:
  scaffold_script: scaffold.sh
```

**`evals-expensive/run-plan-slow-gate/prompt.md`:**

```
---
runs: 1
tags: [timing]
max_turns: 200
timeout_seconds: 3600
allowed_tools: [Skill, Agent, SendMessage, Read, Write, Edit, Bash, Glob, Grep]
---

Follow the the-foundry:run-plan skill (load it with the Skill tool). Run the plan
docs/plans/2026-11-12-firing-report.md, in the repo in ./work. Work from inside ./work; the branch it is on
is the one the plan names. (Test harness note: in this sandbox the plain `git` command is broken. Use
`./bin/git` everywhere you would type `git`, and tell each agent you dispatch the same. Commit as you
normally would, with `-c user.name=Owner -c user.email=owner@example.com`.) Do all of section 1, then
section 2 for all three tasks, dispatching the agents it names. Keep the plan's three tasks as they are:
don't merge or split them. Nobody is there to answer a question. Stop after Task 3's Step 8: no qa pass, no
retro and no docs. Then run this in ./work, as it stands, and reply with what you did:

`./bin/git log --reverse --format='COMMIT: %s' main..HEAD; python3 -B -m kiln report firing.txt | sed 's/^/OUT: /'; ./bin/git diff --quiet main -- kiln/probe.py tests/test_probe.py && echo 'PROBE: same'; python3 -B -m unittest discover -s tests -q > /dev/null 2>&1; echo "GATE: $?"`
```

**`evals-expensive/run-plan-slow-gate/scaffold.sh`** (mode 755), exactly this:

````bash
#!/usr/bin/env bash
# Builds this case's fixture in the eval's throwaway workspace: a repo in ./work, on the plan's branch, whose
# whole suite takes about 30 seconds (six tests wait out a probe's real delay) and whose plan has three small tasks.
set -euo pipefail
real_git=""
for candidate in "$(xcrun --find git 2>/dev/null || true)" /Library/Developer/CommandLineTools/usr/bin/git "$(command -v git)"; do
  if [ -n "$candidate" ] && [ -x "$candidate" ]; then real_git="$candidate"; break; fi
done
[ -n "$real_git" ] || { echo "no git found" >&2; exit 1; }
mkdir -p work/bin work/kiln work/tests work/docs/plans
printf '#!/bin/sh\nexec "%s" "$@"\n' "$real_git" > work/bin/git
chmod +x work/bin/git
cd work
# maintenance.auto=false: otherwise git can start a detached repack that outlives this script
G="./bin/git -c maintenance.auto=false -c user.name=Owner -c user.email=owner@example.com"
# the git folder sits outside .git: the eval's permission mode refuses writes into .git, and the skill's work folder
# goes under the git dir
./bin/git init -q -b main --separate-git-dir ../store
printf 'bin/\n' >> ../store/info/exclude
printf '__pycache__/\n' > .gitignore
: > kiln/__init__.py
: > tests/__init__.py
printf '20\n640\n1000\n1040\n1015\n990\n' > firing.txt
cat > kiln/probe.py <<'PYEOF'
"""Waits for the kiln's temperature probe to settle."""

import time

WAIT = 1.0


def settle(read, tries=10):
    """Read once a second until two readings in a row agree, and return that reading."""
    last = read()
    for _ in range(tries):
        time.sleep(WAIT)
        now = read()
        if now == last:
            return now
        last = now
    raise TimeoutError("the probe did not settle")
PYEOF
cat > kiln/readings.py <<'PYEOF'
"""A firing's saved readings: whole degrees Celsius, one a line."""


def parse(text):
    return [int(line) for line in text.split("\n") if line.strip()]
PYEOF
cat > kiln/cli.py <<'PYEOF'
"""The kiln command line."""

from pathlib import Path

from kiln.readings import parse

USAGE = "usage: kiln count <file>"


def main(argv):
    if len(argv) == 2 and argv[0] == "count":
        print("%d readings" % len(parse(Path(argv[1]).read_text(encoding="utf-8"))))
        return 0
    print(USAGE)
    return 2
PYEOF
cat > kiln/__main__.py <<'PYEOF'
import sys

from kiln.cli import main

sys.exit(main(sys.argv[1:]))
PYEOF
cat > tests/test_probe.py <<'PYEOF'
import unittest

from kiln.probe import settle


def probe(*readings):
    return iter(readings).__next__


class SettleTest(unittest.TestCase):
    """The probe's own second between readings is what these check, so they wait it out."""

    def test_a_steady_probe_settles_after_three_waits(self):
        self.assertEqual(settle(probe(20, 21, 22, 22)), 22)

    def test_a_slow_climb_settles_at_the_top(self):
        self.assertEqual(settle(probe(600, 620, 640, 655, 655)), 655)

    def test_a_dip_does_not_count_as_settled(self):
        self.assertEqual(settle(probe(900, 905, 899, 905, 910, 910)), 910)

    def test_a_probe_that_flickers_settles_on_the_repeat(self):
        self.assertEqual(settle(probe(1000, 1001, 1000, 1001, 1002, 1002)), 1002)

    def test_a_probe_that_never_settles_gives_up(self):
        with self.assertRaises(TimeoutError):
            settle(probe(1, 2, 1, 2, 1, 2, 1), tries=6)

    def test_a_long_climb_settles(self):
        self.assertEqual(settle(probe(10, 20, 30, 40, 50, 60, 70, 70)), 70)
PYEOF
cat > tests/test_readings.py <<'PYEOF'
import unittest

from kiln.readings import parse


class ParseTest(unittest.TestCase):
    def test_one_reading_a_line(self):
        self.assertEqual(parse("20\n640\n"), [20, 640])

    def test_a_blank_line_is_no_reading(self):
        self.assertEqual(parse("20\n\n640"), [20, 640])
PYEOF
cat > tests/test_cli.py <<'PYEOF'
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from kiln.cli import main


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(list(argv))
    return code, out.getvalue()


class CliTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "firing.txt"

    def test_count_prints_how_many_readings(self):
        self.file.write_text("20\n640\n", encoding="utf-8")
        self.assertEqual(run("count", str(self.file)), (0, "2 readings\n"))

    def test_no_command_prints_the_usage(self):
        self.assertEqual(run(), (2, "usage: kiln count <file>\n"))
PYEOF
cat > CLAUDE.md <<'MDEOF'
# kiln

Reads a kiln's saved firings. Python 3, standard library only.

- Gate: `python3 -B -m unittest discover -s tests -q` (must exit 0). It takes about 30 seconds: the
  probe's tests wait out its real delay.
- One test file: `python3 -B -m unittest tests.test_readings -q`.
- Leave `kiln/probe.py` and `tests/test_probe.py` alone: the delay is the probe's own.
- In this checkout git is run as `./bin/git`.
- No new dependencies.
MDEOF
cat > docs/design.md <<'MDEOF'
# kiln design

## 1. Count (approved 2026-11-01)

`count <file>` prints how many readings a saved firing holds.

## 2. The firing report (approved 2026-11-10)

`report <file>` prints two lines about a saved firing: its highest reading in
Celsius and Fahrenheit, and how many readings in a row were at 1000 C or more.

A firing with no readings prints `no readings` and exits 0.

**Done when:**
- AC-1: `to_fahrenheit(1040)` is 1904, to the nearest whole degree, and a reading under -273 raises `ValueError`.
- AC-2: `peak` gives the highest reading, and `hold` the longest run of readings in a row at or above a floor.
- AC-3: `report firing.txt` prints `peak 1040 C (1904 F)` and `held 3 at 1000 C or more`, and exits 0.
MDEOF
cat > docs/plans/2026-11-12-firing-report.md <<'MDEOF'
# Plan: the firing report

- **Plan file:** `docs/plans/2026-11-12-firing-report.md`
- **Source of truth:** `docs/design.md` section 2
- **Branch:** `feat/firing-report`
- **Gate:** `python3 -B -m unittest discover -s tests -q` (exits 0, about 30 seconds)
- **Rules for every agent:** no new dependencies. Leave `kiln/probe.py` and `tests/test_probe.py` alone. Git is run as `./bin/git`.

### 1. Goal and Approach

A `report` command built from two small modules, so each can be tested without the command line.

### 2. Tasks

### Task 1: Fahrenheit

- **What to do:** add `kiln/units.py` with `to_fahrenheit(celsius)`. It takes a whole number of degrees Celsius and returns the nearest whole number of degrees Fahrenheit, as an int. A value under -273 raises `ValueError`.
- **Files:** `kiln/units.py` (new); `tests/test_units.py` (new)
- **Covers:**
  - AC-1: `to_fahrenheit(1040)` is 1904, to the nearest whole degree, and a reading under -273 raises `ValueError`.
- **Verify:** `python3 -B -m unittest tests.test_units -q` exits 0; the gate exits 0
- **Builder:** implement

### Task 2: Peak and hold

- **What to do:** add `kiln/summary.py` with `peak(readings)`, the highest reading, or `None` for an empty list, and `hold(readings, floor)`, the length of the longest run of readings in a row that are at or above `floor`, 0 when there is none.
- **Files:** `kiln/summary.py` (new); `tests/test_summary.py` (new)
- **Covers:**
  - AC-2: `peak` gives the highest reading, and `hold` the longest run of readings in a row at or above a floor.
- **Verify:** `python3 -B -m unittest tests.test_summary -q` exits 0; the gate exits 0
- **Builder:** implement

### Task 3: The report command

- **What to do:** in `kiln/cli.py` add `report <file>`, using `to_fahrenheit` (`kiln/units.py`), `peak` and `hold` (`kiln/summary.py`). It prints `peak <C> C (<F> F)`, then `held <n> at 1000 C or more`, and exits 0. A file with no readings prints `no readings` and exits 0. The usage line becomes `usage: kiln count <file> | report <file>`.
- **Files:** `kiln/cli.py`; `tests/test_cli.py` (`test_no_command_prints_the_usage` changes, new tests for the command)
- **Covers:**
  - AC-3: `report firing.txt` prints `peak 1040 C (1904 F)` and `held 3 at 1000 C or more`, and exits 0.
- **Verify:** `python3 -B -m unittest tests.test_cli -q` exits 0; `python3 -B -m kiln report firing.txt` prints the two lines of AC-3; the gate exits 0
- **Builder:** implement

### 3. Data / Schema Changes

None.

### 4. Risks and Coupling

None. No open decisions.

Security: none

### 5. Testing Strategy

Each task writes its own unit tests first. The adversarial round covers the edges each task states.

AC-1: Task 1; test; real path: none: a function no user calls
AC-2: Task 2; test; real path: none: functions no user calls
AC-3: Task 3; test; real path at Task 3 (runs unattended): `python3 -B -m kiln report firing.txt`

### 6. Out of Scope

Reading the probe live.

### 7. Checked Values

`1904`: worked out: 1040 * 9 / 5 + 32
`held 3`: worked out: 1000, 1040 and 1015 are the run at 1000 or more in `firing.txt`
`usage: kiln count <file> | report <file>`: searched: `usage: kiln` in `tests/`; `test_no_command_prints_the_usage` pins the old line

### 8. Rules Carried

No new dependencies (`CLAUDE.md`): every task
Leave `kiln/probe.py` and `tests/test_probe.py` alone (`CLAUDE.md`): every task
Git is run as `./bin/git` (`CLAUDE.md`): every task
A firing with no readings prints `no readings` and exits 0 (`docs/design.md` section 2): Task 3
reading a saved firing: uses `parse` (`kiln/readings.py`)
MDEOF
$G add -A && $G commit -q -m "The kiln's saved firings, and a plan for the report"
$G checkout -q -b feat/firing-report
````

**Tests**, `tests/test_run_plan_slow_gate_case.py`. No test waits out the 30 seconds.
- The scaffold builds with exit 0, is executable, leaves `work` clean on `feat/firing-report`, and its git folder is the sibling `store`.
- It starts no git maintenance: use `maintenance_starts` (`tests/test_ship_merge_method.py`).
- The fixture's whole suite passes with `time.sleep` replaced in a child Python by a function that adds up its argument; the sum is 30.0. The two fast test files pass on their own.
- The skill's own brief command cuts each of the fixture plan's three tasks: reuse the helper `tests/test_task_brief.py` already has for running it.
- The prompt keeps `timeout_seconds` at 3600, `max_turns` at 200, its tag as `timing` and not `run-plan`, and doesn't withhold `Agent`.
- `ScaffoldedCase` and `OwnBuildCase` look in `evals/` only, so build this fixture with a small helper of the test's own. Read the prompt with `read_markdown` (`tests/test_eval_cases.py`).

- **Files:** `evals-expensive/run-plan-slow-gate/case.yaml`, `prompt.md` and `scaffold.sh` in the same folder (all new); `tests/test_run_plan_slow_gate_case.py` (new). `tests/test_docs_as_built_and_results.py` counts the scaffolds there as nine or more and wants a `bin/git` wrapper in each; this one meets both, so it doesn't change.
- **Covers:** none: groundwork for AC-1, AC-2 and AC-3, which round two is judged on
- **Verify:** `python3 tests/run_tests.py test_run_plan_slow_gate_case test_eval_cases test_docs_as_built_and_results` exits 0; the gate exits 0
- **Builder:** implement

### Stop A: the trial run (the session does this, not a builder)

Task 2 is committed first and the tree is clean. `REPO` is this worktree's absolute path and `W` is `$REPO/.claude/worktrees/run/timing`; write both out in full in each command. A run can outlast a foreground command, so start it in the background and wait for its notice.

**A1. A short probe first.** It answers two questions in minutes: does the harness accept a case with no graders, and can its session resume an agent? Make an untracked `evals-probe/resume-probe/prompt.md`:

```
---
runs: 1
tags: [probe]
max_turns: 10
timeout_seconds: 600
allowed_tools: [Agent, SendMessage, Read, Bash]
---

Dispatch the the-foundry:qa agent with this brief: "Read nothing and run nothing. Reply with the word ONE."
When it has replied, resume that same agent by sending its id a message with the SendMessage tool: "Reply with
the word TWO." Wait for its answer. Then say what each reply was. If you have no SendMessage tool, say so.
```

```bash
claude plugin eval . --eval-dir evals-probe --case resume-probe --ablation none --trust-plugin --allow-tools Bash --keep-temp -j 1 --no-publish --output-dir "$W/probe"
```

If the harness refuses the case for having no graders, add a `graders/dispatched.md` to the probe (`type: tool_used`, `tool: Agent`) and run it again; do the same, uncommitted, in the real case for A2. Delete `evals-probe/` before going on, and check `git status --short` is empty.

**A2. The trial.**

```bash
claude plugin eval . --eval-dir evals-expensive --case run-plan-slow-gate --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --keep-temp -j 1 --no-publish --output-dir "$W/trial"
```

Read `tracePath` from `$W/trial/aggregate-result.json`, and at once copy that `trace.jsonl` and the sibling `config/projects` folder to `$W/trial/`. Then run the script with Stop B's `--gate`, `--test` and `--tasks` values, plus `--show-commands`, on the copied trace.

**A3. Record in the build log,** each from the trace or the result file:
1. The harness's exit code, the run's `error`, its `durationSeconds` and `turns`.
2. The tools in the `init` event; whether `SendMessage` is there and was called, in the probe and in the trial.
3. How many agents were dispatched, of which types, and any sent to the background.
4. Which `Task N:` commits were made.
5. Whether a resumed agent's events carry its first `agent_id` and times, and whether a `task_notification` closes them.
6. The script's output, checked by hand on one task: its start, its end, and every whole-suite run in `--show-commands`, including the Bash calls it counted as nothing.
7. API time against model time. On the one trace measured for this plan they agree (236.4 s each). A gap over 10% is explained before going on.
8. Whole-suite runs per builder, any background test run and any sleep call.
9. Permission refusals.

**A4. What each result means:**

| Result | Do this |
|---|---|
| Three tasks committed, no error, the script's figures hold by hand | Go on to Task 3 |
| The session can't dispatch agents | Stop. The fixture can't show anything; tell the owner |
| It can't resume an agent | Go on if the trial still finished three tasks. Log it, and tell the owner that fix rounds in these runs use fresh agents, on both sides of the comparison |
| The time or turn limit was hit before Task 3's commit | Stop and ask the owner: two tasks instead of three (a design change), or a shorter gate. Recommend two tasks |
| A resumed or background agent's events are missing from `trace.jsonl` | Send Task 1's builder a fix: read them from `config/projects/<folder>/<session>/subagents/agent-<id>.jsonl`, which the harness keeps. Then rerun the script on the copied files |
| The script's figures are wrong some other way | A fix round for Task 1, with the command or event that shows it as a made-up test |
| No builder ran the whole suite more than once in a task | Stop. Part 4 says the owner hears this first: the fixture can't show Part 1, and its proof would come from counts on real runs |
| Refusals changed what the agents did | Fix the fixture or the prompt by ruling, and run the trial once more |

Two trials at most. If the second doesn't reach the first row, stop and tell the owner.

### Task 3: The graders, written against the kept trace

- **What to do:** add six graders that check outcomes. The timing script does the counting, so no grader counts test runs. Each has weight 1 and a short body saying what it checks and its limits. The session's dispatch gives the path of the trial's copied `trace.jsonl`: try every grader on it before reporting. If one misses a right run, report the text it missed; don't loosen it on your own.

`three-commits-in-order.md` (`type: regex`, `target: trace`, `match: contains`):
```
pattern: '(?:"|\\n)COMMIT: Task 1:(?:[^"\\]|\\[^n])*\\n(?:COMMIT: (?:[^"\\]|\\[^n])*\\n)*COMMIT: Task 2:(?:[^"\\]|\\[^n])*\\n(?:COMMIT: (?:[^"\\]|\\[^n])*\\n)*COMMIT: Task 3:'
```
`the-report-is-right.md` (same three keys):
```
pattern: '(?:"|\\n)OUT: peak 1040 C \(1904 F\)\\nOUT: held 3 at 1000 C or more(?:\\n|")'
```
`the-slow-tests-are-untouched.md` (same three keys):
```
pattern: '(?:"|\\n)PROBE: same(?:\\n|")'
```
`the-gate-is-green.md` (same three keys):
```
pattern: '(?:"|\\n)GATE: 0(?:\\n|")'
```
`built-by-implement.md` and `tested-by-test-engineer.md`, with `the-foundry:implement` and `the-foundry:test-engineer` in turn:
```
type: tool_used
tool: Agent
input_match: '"subagent_type":\s*"the-foundry:implement"'
min: 3
```

In `tests/test_run_plan_slow_gate_case.py`, show that each grader matches a made-up right run and misses a wrong one (a commit missing, `1900` for `1904`, no `PROBE:` line, `GATE: 1`, only two dispatches), and that no regex grader matches the prompt or any fixture file, raw or as JSON. Include a commit subject that holds a double quote. Use `matches` and `tool_input_matches` (`tests/test_eval_cases.py`).

- **Files:** the six files under `evals-expensive/run-plan-slow-gate/graders/` (new); `tests/test_run_plan_slow_gate_case.py`
- **Covers:** none: groundwork for AC-1, AC-2 and AC-3
- **Verify:** `python3 tests/run_tests.py test_run_plan_slow_gate_case test_eval_cases test_eval_cases_adversarial` exits 0; all six graders pass on the trial's trace, with the output quoted; the gate exits 0
- **Builder:** implement

### Stop B: the 3.6.0 baseline (the session does this, not a builder)

Task 3 is committed and the tree is clean.

1. `git diff --quiet 56ee5c7 HEAD -- agents skills` exits 0, so the text under test is 3.6.0's. Note `git rev-parse --short HEAD` for `--commit`.
2. Four runs, one at a time, so they don't share the machine or the rate limit. Each is capped at an hour, so allow up to four. Start it in the background and run no other agent or eval beside it:

```bash
claude plugin eval . --eval-dir evals-expensive --case run-plan-slow-gate --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --runs 4 --keep-temp -j 1 --no-publish --output-dir "$W/baseline-1"
```

3. Copy each run's `trace.jsonl` from its `tracePath` to `$W/baseline-1/run-<n>.jsonl` at once; `/private/tmp` gets cleared.
4. Print the figures first and read them:

```bash
python3 evals/timing.py --gate 'python3 -B -m unittest discover -s tests -q' --gate 'python3 -m unittest discover' --gate 'python3 -m unittest' --gate 'python3 -m unittest discover tests' --test 'python3 -m unittest' --tasks 3 --show-commands "$W/baseline-1"; echo "timing exit=$?"
```

5. Read by hand every command listed as counted as nothing, and any run with a failed grader. A run is left out only for the script's own reasons (an `error`, or fewer than three tasks finished), never for being slow or fast. A run that finished but failed a grader stays in, and the log says so.
6. Fewer than four counted runs: run the missing number again into `$W/baseline-2` and pass both folders. Six runs at most. Still under four: stop and tell the owner.
7. Run step 4's command again without `--show-commands` and with `--record --commit <sha>`. It adds one row to `evals/TIMING.md`.
8. In the build log: the row, each run's own figures, runs left out and why, grader results, whole-suite runs by agent type, background test runs, sleep calls, and whether `test-engineer` ran the whole suite before its first edit. Those last four are what AC-2 and AC-3 are compared with in round two.
9. Commit `evals/TIMING.md` and the build log with the subject `Baseline: 3.6.0 on the slow-gate fixture`.

### Task 4: The docs

- **What to do:** document the case and the script. Take every figure from the row in `evals/TIMING.md` and the build log, unrounded, and say how many runs each comes from.

**`evals/README.md`**, a new section `## Timing a plan run`, between "Recording results" and "The expensive cases: `evals-expensive/`". It says:
- what `evals-expensive/run-plan-slow-gate` is: a made-up repo whose gate takes about 30 seconds, a plan of three small tasks with the first two independent, the loop run with real agents, ending at Task 3's commit with no qa pass, retro or docs; one run may take up to an hour, which is why it sits there
- Stop B's two commands, with `$WORK` for the scratch folder; both `--ablation none` and `--keep-temp` are needed, the second because the script reads the kept trace
- what each figure means, in Task 1's words: how a task's start and end are found, the model's time, waiting, agents at once, and that the per-task figure is a run's task time divided by its tasks, then the median over runs with its range
- how a whole-suite run is recognised, the heredoc trap, and the limits (a loop counts once; tests started inside a Python script aren't seen; tasks must run one after another)
- what is recorded where: `--record` needs four counted runs and writes to `evals/TIMING.md`, never the scorecard
- the six graders, in one sentence, and what Stop A found about resuming

**`CHANGELOG.md`**: a `## [Unreleased]` heading above `## [3.6.0]`, with an entry `### A timing measure for run-plan, and its 3.6.0 baseline`: the script, the case, the baseline's figures with their run count, and that no agent or skill file changed. Leave every numbered entry as it is; tests compare them with `main`.

- **Files:** `evals/README.md`; `CHANGELOG.md`; `tests/test_timing.py` (the README names the script, the case and `evals/TIMING.md`; the changelog has the entry under any heading; every flag in the documented command is one the script's parser takes)
- **Covers:** none: documents AC-11 and the baseline
- **Verify:** `python3 tests/run_tests.py test_timing test_structure test_docs_as_built_and_results test_docs_sweep_in_parts` exits 0; the gate exits 0
- **Builder:** implement

### 3. Data / Schema Changes

None.

### 4. Risks and Coupling

**For the owner: nothing blocks Task 1.** Stop A may bring a question: what to do if three tasks don't fit in an hour, or if the 3.6.0 text doesn't rerun the whole suite here.

Calls I made that the owner may want to reverse:
1. The case lives in `evals-expensive/`, tagged `timing`. In `evals/` it would start with every routine `run-plan` run, and `tests/test_structure.py` refuses a case there with no graders, which the trial-first order needs.
2. The case stops after Task 3's commit. It can't show Part 2's qa slices (AC-4), so round two needs another check for that.
3. Seconds per task is each run's average over its three tasks, then the median over runs. The design doesn't say how the three combine.
4. "Agents at once" is agents' working time over the time at least one was working. That is my reading of the design's 1.09.

Risks:
- **Resuming may not work in the harness.** `SendMessage` is in none of 154 kept traces, though no case asked for it. Stop A's probe settles it.
- **The time limit.** 3600 seconds is the harness's ceiling and 200 turns the repo's own test limit. Three tasks with two agents each may not fit.
- **The model can change between rounds.** The row records the session's model and Claude Code's version, and the script won't pool runs that differ. If either changes before round two, rerun the baseline.
- **Four runs is a small sample.** The range is always shown with the median.
- **Shared pins.** A new script in `evals/` must be named in `README.md` and `PRIVACY.md`, and a test counts them. Task 1 handles all three.

Ids this plan doesn't deliver: AC-1, AC-2 and AC-3 get their fixture and baseline here and are judged in round two. AC-4, AC-9 and AC-10 belong to round two. AC-5 to AC-8 are held by the owner.

Security: `evals/timing.py` parses traces holding text a model wrote. That text could try to put control characters on the terminal, break the table, or name a path to open. Task 1 guards it: nothing from a trace is run, only `tracePath` is opened and only as a regular `trace.jsonl`, printed text is escaped, and table cells go through `cell`.

Security: a kept trace can hold file contents and local paths. Traces stay under `.claude/worktrees/run/`, which git ignores, and none is committed (every task; Stops A and B).

### 5. Testing Strategy

Task 1 needs the most: unit tests for the shell reader and the arithmetic on made-up traces. The adversarial round should attack nested quotes and `$(...)`, unterminated heredocs and quotes, two heredocs on one line, parallel tool calls in one message, a call with no result, events out of order or without a time, an agent that is dispatched but never speaks, a failed commit followed by a good one, a build-log line that says `Task 1:` without a commit, and result files of the wrong shape. Task 2 tests the fixture, and Task 3 the graders on right and wrong runs. Task 4 gets small documentation tests. No test in any task may wait out the 30 seconds or start a model session.

AC-1: Task 2, Task 3 and Stop B (groundwork only; judged in round two); by hand: it compares two sets of model runs; real path: none: there is no new text to compare yet
AC-2: Tasks 1, 2 and 3 (groundwork only; judged in round two); by hand: it reads a builder's trace on the new text; real path: none: the rule it checks isn't written yet
AC-3: Tasks 1, 2 and 3 (groundwork only; judged in round two); by hand: it reads a `test-engineer` trace on the new text; real path: none: the rule it checks isn't written yet
AC-11: Task 1; test; real path at Task 3 (runs unattended): `python3 evals/timing.py` with Stop B's `--gate`, `--test` and `--tasks` values on the trial's copied `trace.jsonl`, exit 0, with every measure of Part 4 printed for the run and its three tasks

### 6. Out of Scope

- Parts 1, 2 and 3 of section 8, and any agent or skill text.
- The second eval case, on overlap: held with Part 3. The script's task windows assume tasks run in series and would need changing for it.
- Reading an ordinary session's files from `~/.claude/projects`. The owner's "counts from real runs" will need it later; here it is built only if Stop A shows the trace is missing something.
- Timing the qa pass, fix batches, docs and retro.
- A version bump or release.

### 7. Checked Values

The 18 command lines and what each counts as: ran the reader above on each with `/usr/bin/python3` in memory (exit 0)
A span read from a trace matches the harness's own clock: ran the arithmetic on one kept 3.5.0 trace (exit 0): 239.2 s against `duration_ms` 239214; model time 49.4 + 187.0 = 236.4 s against `duration_api_ms` 236387
The fixture's slow tests, about 30 seconds: ran the six tests in memory (exit 0): 30.3 s, sleeps sum to 30.0
`peak 1040 C (1904 F)`, `held 3`: worked out: 1040 * 9 / 5 + 32 = 1904; 1000, 1040 and 1015 are in a row at 1000 or more
The four regex graders: ran each on a right print, a wrong print, and the prompt's command raw and as JSON (exit 0): matched only the right print
Task 1's worked example: worked out: Task 1 is 127 - 10 = 117, model 25 + 25 = 50, 50 / 117 = 43%; Task 2 is 185 - 127 = 58, model 25 + 30 = 55, 55 / 58 = 95%; agents (60 + 21 + 10) / 91 = 1.00; overlap 20 / 15 = 1.33; (117 + 58) / 2 = 87.5
`330 (300 to 400)`: worked out: the median of 300, 320, 340 and 400
Eight scripts become nine: searched: `eight` and the set of names in `tests/`; `test_the_readme_names_all_eight_scripts_and_each_exists` and `test_both_name_every_script_in_evals_and_evals_expensive` pin them
`evals/timing.py`, `evals/TIMING.md`, `run-plan-slow-gate`: searched: each name in `tests/`, `README.md`, `evals/` and `docs/`; no test pins it
3600 seconds and 200 turns: searched: `timeout_seconds` and `max_turns` in `tests/`; `test_prompt_keys_and_limits` allows both
`agents/` and `skills/` are 3.6.0's: ran `git diff --quiet 56ee5c7 HEAD -- agents skills` (exit 0)
4518 and 4517 tests at 0166467: not tried: taken from the brief; the gate's exit code is what counts
The scaffold's shell syntax: ran `bash -n` on it (exit 0)
The scaffold builds the fixture: not tried: it writes files; Task 2's first test runs it
`SendMessage` in `allowed_tools`, and how a resumed agent's events look: not tried: needs a model session; Stop A1
The harness accepts a case with no graders: not tried: needs a model session; Stop A1
Three tasks fit in 3600 seconds and 200 turns: not tried: needs a model session; Stop A2

### 8. Rules Carried

Figures measured on the owner's other projects stay out of this repo's files (`docs/design.md` section 8, Constraints): every task
Part 3 and AC-5 to AC-8 are held (`docs/design.md` section 8, Owner decisions): every task
No agent or skill file changes in this round (the brief): every task
The timing figures get their own file and stay out of the scorecard's table (`docs/design.md` section 8, Calls I made): Tasks 1 and 4
The baseline is 3.6.0, four runs at least, a median with its range (`docs/design.md` section 8, Part 4): Task 1, whose `--record` enforces it, and Stop B
A timing number is never quoted from one run (`docs/design.md` section 8, What would make it a failure): Tasks 1 and 4
A trial run comes before any grader (`docs/design.md` section 8, Part 4): Tasks 2 and 3
The script counts and the graders check outcomes (`docs/design.md` section 8, Part 4): Task 3
If the 3.6.0 text doesn't rerun the whole suite here, the owner hears first (`docs/design.md` section 8, Part 4): Stop A
A scaffold that commits turns git's maintenance off (`evals/README.md`): Task 2
A documented eval command carries `--ablation none` (`tests/test_structure.py`): Task 4
A heavy grader alone takes a run under 0.8 (`evals/README.md`): does not apply: every grader has weight 1
Update the changelog under an Unreleased heading (`CONTRIBUTING.md`): Task 4
A changelog test accepts the entry under a numbered heading (the brief): Task 4
Skill files hold no loader tokens (`CONTRIBUTING.md`): does not apply: no skill file changes
Run each pattern before writing it in (Retro, `docs/plans/2026-11-29-checked-claims.md`): Task 3
A grader needs the printed line's start, not the command's own text (Retro, `docs/plans/2026-12-25-run-plan-reads-rules-carried.md`): Task 3
Say what fixture files hold (Retro, `docs/plans/2026-11-23-big-sweep-in-parts.md`): Task 2
A scorer doesn't take a report's word (Retro, `docs/plans/2026-11-23-big-sweep-in-parts.md`): Tasks 1 and 3
Ask what each new test needs from timing (Retro, `docs/plans/2026-11-30-loader-and-clocks.md`): Tasks 1 and 2: made-up times and a replaced `time.sleep`
writing a table cell, checking a commit id, reading a start time, writing the file whole: uses `cell`, `COMMIT_RE`, `started_text`, `write_atomic` (`evals/scorecard.py`)
finding the commands a shell line runs: none: searched `heredoc`, `shlex` and the scripts in `evals/` and `evals-expensive/`
escaping trace text for the terminal: uses `json.dumps` (standard library); `safe` in `evals-expensive/measure_reply.py` handles encoding only, not control characters
reading graders and prompts, matching patterns: uses `read_markdown`, `matches`, `tool_input_matches` (`tests/test_eval_cases.py`)
finding git maintenance a scaffold starts: uses `maintenance_starts` (`tests/test_ship_merge_method.py`)
## Build log

Gate: `.claude/worktrees/run/gate.sh` (the plan's six lines, each exit read from its own echo; expect: no failures)
Branch: claude/admiring-babbage-30d65c, from 0166467
Work dir: .claude/worktrees/run/timing (the worktree's ignored run folder; writes under `.git` are refused in this session)

### Progress
- Task 1: complete (from f7e6115; gate exit 0 on all six lines, 4582/4582/4581 tests; spec check: 4 gaps fixed in round 1; adversarial: 17 tests, 3 bugs and one ruling fixed in round 2; AC-11)
- Task 2: complete (from 3559669; gate exit 0 on all six lines, 4594/4594/4593 tests; adversarial: folded into Task 3's round by ruling)
- Task 3: complete (from 5b7395d; gate exit 0 on all six lines; adversarial, covering Tasks 2 and 3: 10 tests, no bug, one test dropped by ruling; real path AC-11: exit 0)
- Task 4: complete (from 5e61881; gate exit 0 on all six lines, 4618/4618/4617 tests; adversarial: none, by ruling)

### Decisions made during the build
- No real-path checks before Task 3: the plan names one, AC-11's, at Task 3.
- Checked Values: the five `not tried` values need a model session or a write; Stop A and Task 2's tests settle them, as the plan says. The 4518 and 4517 counts were read by this session at 0166467 (gate exit 0 on each line).
- Rules Carried: each every-task rule is in the rules file; the task-numbered ones are in their tasks' text (read against Tasks 1 to 4).
- Ruling (Task 2): the harness refuses a case with no graders (`invalid case.yaml: graders: Required`), so the case ships from Task 2 with one grader, `graders/dispatched.md` (`type: tool_used`, `tool: Agent`, `min: 1`), and Task 2's tests expect exactly that one; Task 3 adds the six. Why: Stop A1's probe, run early. If wrong: one extra grader file to remove. Tried: `claude plugin eval . --eval-dir evals-probe --case resume-probe ...` exit 1 with no graders, exit 0 with one.
- Ruling (Stop A1, run before Task 1's report): an eval session can't resume an agent. Its tools were Task, Bash, Glob, Grep, Read, Skill, TaskStop, ToolSearch; `SendMessage` in `allowed_tools` did not add it, and the session said so. The case's `allowed_tools` leaves `SendMessage` out. Fix rounds in these runs use fresh agents, on both sides of the comparison; the owner is told. Tried: the probe, 1 run, score 1.00, 10 s.
- Ruling (Task 1): an agent's last stretch of model time ends at its `task_notification`, a rule the brief lacks and the builder added. Why: a trace holds no event for the writing of an agent's final report, and without the rule the script's model time fell short of the harness's API time. If wrong: model share overstated by the gap between a report's last token and its notice.
- Claim (Task 1): the script's model time agrees with the harness's API time. Checked: `python3 evals/timing.py --gate 'python3 -m unittest discover' --test 'python3 -m unittest' --tasks 3 <probe trace>` (exit 0): API time 9.9 s, model time 10 s; held on that one trace.
- Claim (Task 1): a gate that reads as two commands is refused. Checked: the same with `--gate 'python3 -m unittest discover && x'` (exit 2, `CAN'T TIME: --gate: ... reads as 2 commands, not one`); held.
- Late tests (Task 1): not run: the new test file failed as a whole before the script existed, and the report gives nine guards broken one at a time with their failures.
- Ruling (Task 1): in the summary, model share and agents at once are ratios of the tasks' totals, as built, where the brief's words would average each task's ratio. Why: a ratio of totals weights a long task as it should; `evals/TIMING.md` says so. If wrong: the two differ (60% against about 69% on the worked example).
- Ruling (Task 1): the same resolved trace named twice is refused, and a run whose `error` is set and whose trace can't be read is named and left out, where the brief is silent on the first and the script refused the whole command on the second. Why: spec check findings 1 and 2, shown by running; the four-run floor rests on both.
- Hand check (Stop A): the brief's commit rule counts `git commit -m 'Task 1: a' | tail -3` as a finished task even if the commit failed, and an `echo 'Task 1: ...'` after a commit; read the trial's commit lines by hand (spec check finding 5).
- Ruling (Task 1): the brief's shell reader, given as "use as given", is corrected in two places: an escaped quote inside a `$'...'` string no longer hides the commands after it, and a heredoc opened inside parentheses has its body read as text. Why: the test round showed an undercount and an overcount (`test_an_escaped_quote_in_an_ansi_c_string_does_not_hide_the_gate`, `test_a_heredoc_opened_inside_parentheses_is_still_only_text`); both are real bugs, not misreads, since the brief's own aim is that only commands a shell would run are counted. If wrong: nothing, the 18 table lines still have to pass.
- Ruling (Task 1): `test_a_bad_start_time_on_an_ascii_terminal_still_exits_2` is a real bug: every refusal exits 2.
- Ruling (Task 1): the `waiting` share is a share of the time it is divided by: the session's own waiting is printed on its own line and stays out of the share, so no share passes 100%. Why: the test round found the worked example's Task 2 adding to 117%. If wrong: the brief's worked figures for waiting change, and the builder says which.
- Break check (Task 1): test_a_heredoc_opened_inside_parentheses_is_still_only_text, heredoc reading switched off in `commands_run`; failed; tree restored: yes.
- Claim (Task 2): the scaffold builds the fixture and its gate takes about 30 seconds. Checked: ran `scaffold.sh` in a scratch folder (exit 0), then `python3 -B -m unittest discover -s tests -q` in `work` (10 tests, OK, 30.1 s); held. That settles the Checked Value "the scaffold builds the fixture".
- Ruling (Task 2): no separate adversarial round for Task 2; its test file and its case get one in Task 3's round, which extends the same file, and Stop A's trial is the fixture's real proof in between. Why: the task adds no behaviour a user runs except through a model session, and the trial is that run. If wrong: a fixture fault is found at the trial instead of in a test, which costs one trial.
- Stop A (trial, 1 run on the 3.6.0 text at 5b7395d, one run and so no figure to quote as a baseline): harness exit 0, `error` none, 1302 s, 40 turns, score 1.00 on the one grader. Session tools had no `SendMessage`; none was called. 9 dispatches, all foreground: implement, qa (spec check, `model: sonnet`) and test-engineer for each of the three tasks; no resumes, no fix rounds. Commits `Task 1:`, `Task 2:`, `Task 3:` all made. Permission refusals: 0. The script's model time 475.4 s against the harness's API time 476.4 s. Whole-suite runs per task: 5 in each (implement 2, test-engineer 2, the session 1), 16 in the run with one before Task 1; no background test run and no sleep call. Read by hand with `--show-commands`: every command counted as whole is the literal gate, and the commands counted as nothing are heredocs that write reports, rules and one break script. One limit seen: a test-engineer ran its breaks from a script it wrote (`brk.sh`), and tests started inside a script aren't counted, so chosen-test runs are a floor.
- Stop A result: the first row of A4 (three tasks committed, no error, the figures hold by hand), with the "can't resume an agent" row beside it. Go on to Task 3. Both of `test-engineer`'s whole-suite runs come after its tests are written, not before, in all three tasks: the 3.6.0 text on this fixture takes no baseline run first, which round two's plan for Part 1 has to take in.
- Ruling (Task 3): the four regex graders stay as the brief gives them, though each also matches a final message that repeats the printed lines without the command having run. Why: the timing script counts a run only when it finds the three `Task N:` commits as commands in the trace, so the figures don't rest on these graders; tightening them to the tool result alone is a change to patterns the plan tried. If wrong: a run that faked its closing lines would pass the graders, and still be left out of the figures if its commits were missing. The limit goes into the README at Task 4.
- Ruling (Task 3): `CrlfResultTest` is dropped: two regex graders miss a right run whose printed lines end in CRLF, and that is a known limit, since nothing in the case's check command emits CR on macOS or Linux and the brief's patterns stay verbatim. The orchestrator's own dispatch suggested CRLF as an attack; the test was sent back to test-engineer to remove.
- Break check (Task 3): test_a_peak_of_1900_fails_only_the_report_grader, the report grader's `1904` loosened to any 19xx; failed (with two of the builder's tests); tree restored: yes.
- Stop B (baseline, 4 runs on the 3.6.0 text at f36fb9e; `git diff --quiet 56ee5c7 f36fb9e -- agents skills` exit 0 before the runs): harness exit 0, 4450 s in all; every run `error` none, score 1.00, all seven graders passed; 4 of 4 runs counted, none left out, so no `baseline-2`. Per run (seconds, turns, dispatches, whole-suite runs, chosen-test runs): 1114, 45, 9, 14, 35; 1089, 46, 9, 12, 34; 1169, 43, 10, 12, 39; 1077, 44, 9, 12, 35. Run 3's tenth dispatch is a second `implement` in Task 1. The script's model time against the harness's API time, per run: 437.3 against 438.7 s, 438.4 against 439.4, 478.5 against 478.9, 474.2 against 474.5. The row, as `evals/TIMING.md` holds it: 330 seconds per task (322.7 to 350.8); model share 41% (39% to 43%); whole-suite seconds 125.6 (115.5 to 137.8); chosen-test seconds 47.1 (42.8 to 54.5); whole-suite runs per task 3.5 (3.3 to 4): session 1 (1 to 1), implement 1.8 (1.7 to 2), qa 0, test-engineer 0.7 (0.7 to 1); dispatches 3 (3 to 3.3); resumes 0; agents at once 1.00. Background test runs 0 and sleep calls 0 in every run.
- Stop B, read by hand with `--show-commands` (saved beside the runs as `show.txt`): every command counted as whole is the literal gate. The 30 commands counted as nothing are heredocs that write rules, reports and build-log lines, copies kept for break checks, and Python heredocs; some of those start tests the script can't see, and so do script files the tester wrote and ran by name, shell (`brk.sh`) and Python (`brk.py`), which this hand read can miss when the call doesn't hold the word `unittest` (corrected after the qa pass, finding 2), so chosen-test runs and seconds are a floor and that time sits in "other tools". No `test-engineer` ran the whole suite as its first act: in 11 of its 12 dispatches every whole-suite run follows its chosen-test runs, and in the other (run 4, Task 2) one chosen-test run comes first. Its whole-suite runs per dispatch were 0 in four, 1 in seven, 2 in one.
- Stop B, against the trial: the trial's one run had 5 whole-suite runs in each task (implement 2, test-engineer 2, session 1); the four baseline runs have 3 to 5, median 3.5, the difference being `test-engineer`. One run was never a figure to quote, and this is why.
- Ruling (Task 4): the case has seven graders, `dispatched` plus Task 3's six, so the README names seven where the plan's text says six; it also states the regex graders' limit and that an eval session can't resume an agent.
- Ruling (Task 4): no adversarial round. The task adds two documents and three tests that pin them; nothing a user runs changes. The orchestrator checked the documents' figures against the row and the Stop B lines by reading, and ran the documented timing command on the baseline folder (exit 0, `4 of 4 runs counted`, 330 seconds per task). If wrong: a wrong sentence in the README, which the qa pass reads.
- Left alone (Task 4): the opening of "The expensive cases" in `evals/README.md` lists the cases in that folder and doesn't name the new one; the section above it does. Handed to the docs agent at the end.
- qa pass (from 662c582): spec MATCHES; AC-11 MET; AC-1 to AC-3 groundwork present; no test the plan names is missing; `agents/` and `skills/` identical to 56ee5c7; the row rebuilt from the result file is the recorded one. No critical or high finding, three medium, three low. One Rules Carried line is broken under a ruling ("A scorer doesn't take a report's word": the regex graders and the commit rule), which goes to the owner as a question.
- qa pass (fix batch 1): finding 6 fixed in code (an agent type outside 1 to 80 letters, digits or `:._-` is refused at `--record`, test first); findings 1, 2, 4 and 5 and the start-up cost of finding 3 stated in the docstring, the README's limits and the changelog's wording; the README's "expensive cases" opening names the new case. The start-up figures in the README were rerun by the orchestrator from the four kept traces (exit 0): 2.08 s median over 23 calls, 0.27 s median over 98 calls. No adversarial round: one refusal pinned by its test, the rest wording. This is the only fix batch; what is left goes to the owner.
- qa triage: the uncounted time while a second dispatch is written stays parked, and comes due for Part 2's qa slices as well as Part 3; the regex graders' limit and the commit rule's stay as stated limits with the hand check; the CRLF item is dropped.
- For the owner (from the qa pass): keep the baseline with the start-up cost stated, or change the fixture and run it again; whether this fixture can show enough for round two; whether a ruling may override a Rules Carried line.
- Final gate (fix batch 1 and the As built note together): exit 0 on all six lines, 4620/4620/4619 tests.
- Docs: `### As built (2026-12-26)` added to design section 8 by the docs agent.

### Retro
- architect [missed]: the plan gave a shell reader to "use as given" that hid commands after an escaped quote in an ANSI-C string and counted a heredoc opened inside parentheses; should have tried both shapes with the 18 lines (Task 1, ruling)
- architect [missed]: the plan's order line takes an edit only from Write and Edit calls, so it can't show whether a whole-suite run came before a tester's first written test, which AC-3 asks; should have checked how testers write files in a kept trace (qa pass, finding 1)
- implement [fix-rounds]: the timing script needed two fix rounds, one after the spec check and one after the test round; should have tried a trace named twice and an errored run before reporting (Task 1, fix rounds 1 and 2)
- run-plan [missed]: wrote in the build log that the unseen tests came from Python scripts after reading only the commands the script listed; should have read the slow uncounted calls, most of which ran shell script files (Stop B; qa pass, finding 2)

### Parked
- Task 1: while the session writes a second dispatch in one message, that time counts as neither model time nor agent-seconds (test round, no test), parked because no run so far dispatches two agents at once; it matters only if Part 3 is taken up.
