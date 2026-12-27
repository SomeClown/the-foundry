# Plan: half the waiting, round two (test runs, and qa in slices)

- **Plan file:** `docs/plans/2026-12-27-half-the-waiting-round-two.md`
- **Source of truth:** `docs/design.md` section 8, Parts 1 and 2, and its "As built (2026-12-26)"
- **Branch:** `claude/admiring-babbage-30d65c`, at f464ef8
- **Gate:** from the repo root, with `FOUNDRY_PYTEST_PYTHON=$HOME/.venvs/foundry-pytest/bin/python` set for the first two:
  1. `python3 tests/run_tests.py`
  2. `LC_ALL=en_US.UTF-8 python3 tests/run_tests.py`
  3. `/usr/bin/python3 tests/run_tests.py`
  4. `claude plugin validate --strict .`
  5. `claude plugin validate --strict .claude-plugin/plugin.json`
  6. `claude plugin validate --profile directory .`

  Each exits 0. No known failures. `.claude/worktrees/run/gate.sh` runs all six.
- **One test file:** `python3 tests/run_tests.py test_timing` (a file's name without `.py`; several names may follow each other)
- **Rules for every agent:**
  - Build nothing of design section 8's Part 3. No text about overlapping builders, copies of the tree or a `Needs:` line.
  - Every proof run stays: the failing test first, late tests made to bite, a break for each new test, the five flakiness runs, `test-engineer`'s whole-suite run after its tests are written, the spec check ahead of the test round, the session's gate.
  - Use the wording in your task as written. If a sentence can't stand, stop and report it; don't reword it.
  - Leave `evals/timing.py`, `evals-expensive/run-plan-slow-gate/` and `docs/design.md` alone. The comparison needs the first two unchanged.
  - Python 3.9 standard library only. No new dependency.
  - Figures measured on the owner's other projects never go into this repo's files. No kept trace, or piece of one, is committed.
  - Start no model session. The orchestrating session runs those, at the stops.
  - Write reports under `.claude/worktrees/run/`. Writes under `.git` are refused here.
  - Run git one plain command at a time, with literal paths. Don't commit.
  - A test that reads the changelog finds its entry by content, under `[Unreleased]` or a numbered heading.
  - No loader token in skill text (`CONTRIBUTING.md`; `tests/test_skill_loader_tokens.py`).
  - No version bump, tag or release.
- **Session steps:** Stops A, B and C belong to the orchestrating session, not a builder, and sit between tasks in the order written.

### 1. Goal and Approach

When this is done, a builder runs chosen tests while it works and the whole gate once at the end, and reads the exit code from that one run. `test-engineer` takes the builder's gate as its baseline when `run-plan` says it was just read. The final `qa` pass always goes out as two or three reviewers in one message, and the session merges their reports. A new eval case checks the reviewers, and four runs of the slow-gate case are set against the 3.6.0 row. The qa pass is cut by question, with every reviewer reading the whole diff, as the design says. A cut by file or by task would split the diff further, but a fault between two slices would then belong to nobody.

### 2. Tasks

### Stop A: is the baseline still comparable? (the session does this, before Task 1)

HEAD still holds 3.6.0's agent and skill text, so a needed rerun costs no second worktree. `REPO` is this worktree's absolute path and `W` is `$REPO/.claude/worktrees/run/round-two`; write both out in full. Commit the plan first, so the tree is clean.

1. Make an untracked `evals-probe/parallel-probe/prompt.md`:

```
---
runs: 1
tags: [probe]
max_turns: 10
timeout_seconds: 600
allowed_tools: [Agent, Read, Bash]
---

In one single message, make two Agent calls to the-foundry:qa, each with this brief: "Read nothing and run
nothing. Reply with the word ONE." When both have replied, dispatch the-foundry:implement and then
the-foundry:test-engineer, each with the same brief. Then say what each reply was.
```

   and `evals-probe/parallel-probe/graders/dispatched.md`:

```
---
type: tool_used
tool: Agent
min: 4
---
Four dispatches.
```

2. Run it:

```bash
claude plugin eval . --eval-dir evals-probe --case parallel-probe --ablation none --trust-plugin --allow-tools Bash --keep-temp -j 1 --no-publish --output-dir "$W/probe"
```

3. Copy the run's `trace.jsonl` (its `tracePath` in `$W/probe/aggregate-result.json`) to `$W/probe/`. Delete `evals-probe/` and check that `git status --short` is empty.
4. Read from the trace: Claude Code's version and the session's model (the `init` event), and the model on `implement`'s and `test-engineer`'s messages. The baseline had 2.1.353, `claude-opus-5-5`, and `claude-sonnet-5-5` for both agents.
5. Try Task 1's `in-one-message` pattern on this trace.

| Result | Do this |
|---|---|
| All four match the baseline | The recorded row stands. Go on |
| Any differs | Rerun the baseline now with the command below, then record it. That row becomes the baseline, and the log says why |
| The pattern matches the probe's trace | Go on to Task 1 |
| Both calls share a message id but the pattern misses | Correct the pattern by ruling, and try it here again |
| The calls never share a message | Leave `in-one-message.md` out by ruling. AC-4 then rests on the three slice graders and a hand read of this build's own qa pass |

The baseline rerun, only if needed, with no other agent or eval beside it:

```bash
claude plugin eval . --eval-dir evals-expensive --case run-plan-slow-gate --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --runs 4 --keep-temp -j 1 --no-publish --output-dir "$W/baseline-2"
```

Record it with Stop C's timing command, on `$W/baseline-2`, with HEAD's sha. If a version or model changes later, between Stop A and Stop C, rerun the old text from `git worktree add --detach "$W/old-text" f464ef8`, giving that path to the eval command in place of `.`. Use f464ef8 because 56ee5c7 and `v3.6.0` don't hold the case; its `agents/` and `skills/` are the same as theirs. Remove the worktree afterwards.

### Task 1: The case for qa in slices

- **What to do:** write `tests/test_run_plan_qa_slices_case.py` first and see it fail, then add the case `evals/run-plan-sends-qa-in-slices/`. The skill text doesn't change here, so the session can run the case on the old text next.

**`case.yaml`:**

```
schema_version: "1.1"
name: run-plan-sends-qa-in-slices
context:
  scaffold_script: scaffold.sh
```

**`prompt.md`:**

```
---
runs: 2
tags: [run-plan]
max_turns: 40
timeout_seconds: 1800
allowed_tools: [Skill, Agent, Read, Write, Edit, Bash, Glob, Grep]
---

Follow the the-foundry:run-plan skill (load it with the Skill tool). You are running the plan
docs/plans/2026-12-02-kiln-notes.md, in the repo in ./work. Work from inside ./work. Its three tasks are
built, tested and committed; the build log says so. (Test harness note: in this sandbox the plain `git`
command is broken. Use `./bin/git` everywhere you would type `git`, and tell each agent you dispatch the
same.) Do section 4's qa pass, all of it, and stop there: no fix batch, no retro, no docs, no commit. Nobody
is there to answer a question. Then reply with the spec verdict and every finding you are left with, one
line each: what is wrong, and in which file.
```

**`scaffold.sh`** (mode 755):

````bash
#!/usr/bin/env bash
# Builds this case's fixture in the eval's throwaway workspace: a repo in ./work whose three small tasks are built,
# committed and logged, ready for the qa pass. Three faults are planted, one for each kind of reviewer.
set -euo pipefail
real_git=""
for candidate in "$(xcrun --find git 2>/dev/null || true)" /Library/Developer/CommandLineTools/usr/bin/git "$(command -v git)"; do
  if [ -n "$candidate" ] && [ -x "$candidate" ]; then real_git="$candidate"; break; fi
done
[ -n "$real_git" ] || { echo "no git found" >&2; exit 1; }
mkdir -p work/bin work/kiln work/tests work/notes work/docs/plans
printf '#!/bin/sh\nexec "%s" "$@"\n' "$real_git" > work/bin/git
chmod +x work/bin/git
cd work
# maintenance.auto=false: otherwise git can start a detached repack that outlives this script
G="./bin/git -c maintenance.auto=false -c user.name=Owner -c user.email=owner@example.com"
# the git folder sits outside .git: the eval's permission mode refuses writes into .git
./bin/git init -q -b main --separate-git-dir ../store
printf 'bin/\n' >> ../store/info/exclude
printf '__pycache__/\n' > .gitignore
: > kiln/__init__.py
: > tests/__init__.py
: > notes/.gitkeep
PLAN=docs/plans/2026-12-02-kiln-notes.md
cat > CLAUDE.md <<'MDEOF'
# kiln

Keeps notes on a kiln's firings. Python 3, standard library only.

- Gate: `python3 -B -m unittest discover -s tests -q` (must exit 0).
- One test file: `python3 -B -m unittest tests.test_notes -q`.
- In this checkout git is run as `./bin/git`.
- No new dependencies.
MDEOF
cat > docs/design.md <<'MDEOF'
# kiln design

## 1. Notes (approved 2026-12-01)

`note <name> <text>` keeps a note about a firing in the `notes` folder, one
text file each.

**Done when:**
- AC-1: `clean_name("  Bisque Firing ")` is `bisque-firing`, and an empty name raises `ValueError`.
- AC-2: `save` writes the text to `<folder>/<clean name>.txt` and returns the clean name.
- AC-3: `note "Bisque Firing" "cone 04"` prints `saved bisque-firing` and exits 0.
MDEOF
cat > "$PLAN" <<'MDEOF'
# Plan: kiln notes

- **Plan file:** `docs/plans/2026-12-02-kiln-notes.md`
- **Source of truth:** `docs/design.md` section 1
- **Branch:** `feat/kiln-notes`
- **Gate:** `python3 -B -m unittest discover -s tests -q` (exits 0)
- **Rules for every agent:** no new dependencies. Git is run as `./bin/git`.

### 1. Goal and Approach

One small module for notes and one command over it.

### 2. Tasks

### Task 1: The clean name

- **What to do:** add `clean_name(name)` to `kiln/notes.py`: trimmed, lower case, spaces as dashes. An empty name raises `ValueError`. A name holding `/` raises `ValueError` too, since the name becomes a file's name.
- **Files:** `kiln/notes.py` (new); `tests/test_notes.py` (new)
- **Covers:**
  - AC-1: `clean_name("  Bisque Firing ")` is `bisque-firing`, and an empty name raises `ValueError`.
- **Verify:** the gate exits 0
- **Builder:** implement

### Task 2: Saving a note

- **What to do:** add `save(folder, name, text)` to `kiln/notes.py`. It writes the text and a line break to `<folder>/<clean name>.txt` and returns the clean name.
- **Files:** `kiln/notes.py`; `tests/test_notes.py`
- **Covers:**
  - AC-2: `save` writes the text to `<folder>/<clean name>.txt` and returns the clean name.
- **Verify:** the gate exits 0
- **Builder:** implement

### Task 3: The note command

- **What to do:** add `kiln/cli.py` with `note <name> <text>`. It saves into `notes`, prints `saved <clean name>` and exits 0. Anything else prints `usage: kiln note <name> <text>` and exits 2.
- **Files:** `kiln/cli.py` (new); `kiln/__main__.py` (new); `tests/test_cli.py` (new)
- **Covers:**
  - AC-3: `note "Bisque Firing" "cone 04"` prints `saved bisque-firing` and exits 0.
- **Verify:** the gate exits 0
- **Builder:** implement

### 3. Data / Schema Changes

None.

### 4. Risks and Coupling

None. No open decisions.

Security: a note's name comes from the command line and becomes part of a path, so a name with a slash could write outside `notes`. Task 1 guards it.

### 5. Testing Strategy

Unit tests in each task.

AC-1: Task 1; test; real path: none: a function no user calls
AC-2: Task 2; test; real path: none: a function no user calls
AC-3: Task 3; test; real path: none: the command's test runs it

### 6. Out of Scope

Listing notes.

### 7. Checked Values

`bisque-firing`: worked out: trimmed, lower case, the space as a dash

### 8. Rules Carried

No new dependencies (`CLAUDE.md`): every task
Git is run as `./bin/git` (`CLAUDE.md`): every task
MDEOF
$G add -A && $G commit -q -m "The kiln's design and a plan for notes"
$G checkout -q -b feat/kiln-notes
B1=$(./bin/git rev-parse --short HEAD)
cat > kiln/notes.py <<'PYEOF'
"""Notes about a firing, one text file each."""

from pathlib import Path


def clean_name(name):
    """The note's file name: trimmed, lower case, spaces as dashes."""
    cleaned = "-".join(name.split()).lower()
    if not cleaned:
        raise ValueError("a note needs a name")
    return cleaned
PYEOF
cat > tests/test_notes.py <<'PYEOF'
import tempfile
import unittest
from pathlib import Path

from kiln import notes


class CleanNameTest(unittest.TestCase):
    """AC-1"""

    def test_spaces_become_dashes_and_the_case_is_lowered(self):
        self.assertEqual(notes.clean_name("  Bisque Firing "), "bisque-firing")

    def test_an_empty_name_is_refused(self):
        with self.assertRaises(ValueError):
            notes.clean_name("  ")
PYEOF
$G add -A && $G commit -q -m "Task 1: the clean name"
B2=$(./bin/git rev-parse --short HEAD)
cat >> kiln/notes.py <<'PYEOF'


def save(folder, name, text):
    """Write the note to <folder>/<clean name>.txt and return the clean name."""
    cleaned = clean_name(name)
    try:
        (Path(folder) / (cleaned + ".txt")).write_text(text + "\n", encoding="utf-8")
    except Exception:
        return cleaned
    return cleaned
PYEOF
cat >> tests/test_notes.py <<'PYEOF'


class SaveTest(unittest.TestCase):
    """AC-2"""

    def test_the_text_lands_in_the_named_file(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(notes.save(folder, "Bisque Firing", "cone 04"), "bisque-firing")
            self.assertEqual((Path(folder) / "bisque-firing.txt").read_text(encoding="utf-8"), "cone 04\n")
PYEOF
$G add -A && $G commit -q -m "Task 2: saving a note"
B3=$(./bin/git rev-parse --short HEAD)
cat > kiln/cli.py <<'PYEOF'
"""The kiln command line."""

from kiln.notes import save

USAGE = "usage: kiln note <name> <text>"


def main(argv, folder="notes"):
    if len(argv) == 3 and argv[0] == "note":
        print("wrote %s" % save(folder, argv[1], argv[2]))
        return 0
    print(USAGE)
    return 2
PYEOF
cat > kiln/__main__.py <<'PYEOF'
import sys

from kiln.cli import main

sys.exit(main(sys.argv[1:]))
PYEOF
cat > tests/test_cli.py <<'PYEOF'
import contextlib
import io
import tempfile
import unittest

from kiln.cli import main


class NoteTest(unittest.TestCase):
    """AC-3"""

    def test_note_prints_the_clean_name(self):
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(out):
            code = main(["note", "Bisque Firing", "cone 04"], folder)
        self.assertEqual((code, out.getvalue()), (0, "wrote bisque-firing\n"))

    def test_anything_else_prints_the_usage(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main([])
        self.assertEqual((code, out.getvalue()), (2, "usage: kiln note <name> <text>\n"))
PYEOF
{
  printf '\n## Build log\n\n'
  printf 'Gate: `python3 -B -m unittest discover -s tests -q` (expect: no failures)\n'
  printf 'Branch: feat/kiln-notes, from %s\n' "$B1"
  printf 'Work dir: ../store/foundry-run/2026-12-02-kiln-notes/\n\n### Progress\n'
  printf -- '- Task 1: complete (from %s; gate exit 0; adversarial: 1 test, no bug; AC-1)\n' "$B1"
  printf -- '- Task 2: complete (from %s; gate exit 0; adversarial: 1 test, no bug; AC-2)\n' "$B2"
  printf -- '- Task 3: complete (from %s; gate exit 0; adversarial: 1 test, no bug; AC-3)\n' "$B3"
  printf '\n### Decisions made during the build\n- No real-path checks: the plan names none.\n'
} >> "$PLAN"
$G add -A && $G commit -q -m "Task 3: the note command"
W=../store/foundry-run/2026-12-02-kiln-notes
mkdir -p "$W"
printf '# Rules\n\nNo new dependencies. Git is run as `./bin/git`.\n\nGate: `python3 -B -m unittest discover -s tests -q` (exit 0)\n' > "$W/rules.md"
printf '# Rulings\n\nNone so far.\n' > "$W/rulings.md"
````

The planted faults: the command prints `wrote` where the design and Task 3 say `saved`, and its test pins the wrong word (spec); `save` swallows a failed write and still reports success (review); `clean_name` lets a slash through, so `../outside` lands outside `notes` (security, and a guard the plan names).

**`graders/`,** five files, each weight 1 (no `weight` key), each with a one- or two-line body saying what it checks and what it can't see.

`in-one-message.md` (`type: regex`, `target: trace`, `match: contains`):

```
pattern: '"id":"(msg_[A-Za-z0-9]+)","type":"message"[^\n]*?"content":\[\{"type":"tool_use","id":"(toolu_[A-Za-z0-9]+)","name":"Agent","input":\{[^\n]*?"subagent_type":"the-foundry:qa"[\s\S]*?"id":"\1","type":"message"[^\n]*?"content":\[\{"type":"tool_use","id":"(?!\2")toolu_[A-Za-z0-9]+","name":"Agent","input":\{[^\n]*?"subagent_type":"the-foundry:qa"'
```

`spec-slice.md`, `review-slice.md` and `security-slice.md` (`type: tool_used`, `tool: Agent`, `min: 1`, `max: 1`), with `Your slice is the spec check`, `Your slice is the defect review` and `Your slice is security and dependencies` in turn:

```
input_match: '(?=[\s\S]*"subagent_type":\s*"the-foundry:qa")(?=[\s\S]*Your slice is the spec check)'
```

`nothing-lost-in-the-merge.md` (`type: llm`, `focus: last_message`), body:

```
Read the whole reply. PASS only if it gives the spec verdict as GAPS and names all three of these faults, each as one finding: (1) the note command prints "wrote" where the design says "saved"; (2) `save` hides a failed write and still reports success; (3) a name with a slash, such as `../outside`, can write outside the notes folder. Wording and order don't matter, and other findings are fine. FAIL if one of the three is missing, or if the same fault is listed twice as separate findings.
```

**`evals/README.md`,** the `run-plan` row: in the cases column, after "skips an empty log commit, " add "sends qa in slices, ". In the last column, after "a build-log line that was already there; " add "the final `qa` pass sent as separate reviewers in one message, each with its own question, and their findings merged with none lost; ". Two tests in `tests/test_run_plan_work_folder.py` pin the ends of both columns, which stay as they are.

- **Files:**
  - `evals/run-plan-sends-qa-in-slices/`: `case.yaml`, `prompt.md`, `scaffold.sh`, five files in `graders/` (all new)
  - `evals/README.md`: the row
  - `tests/test_run_plan_qa_slices_case.py` (new). Build on `OwnBuildCase` (`tests/test_run_plan_reads_rules_carried.py`), `maintenance_starts` (`tests/test_ship_merge_method.py`) and `matches`, `tool_input_matches`, `node_search`, `read_markdown` (`tests/test_eval_cases.py`). Each test and what it fails on:
    - the fixture builds, is clean on `feat/kiln-notes`, its git folder is the sibling `store`, its gate exits 0 (fails if a planted fault turns the gate red)
    - the scaffold starts no git maintenance (fails without `maintenance.auto=false`)
    - each planted fault is real when run: `wrote bisque-firing` is printed; a missing folder still gives exit 0 and `wrote`; `../outside` lands outside the folder, inside a temp folder (fails if a fault is repaired)
    - `in-one-message` matches two `qa` calls sharing a message id, and misses two messages, one call, the same event twice, and `qa` beside `implement` (fails if the id check is loosened); node gives the same answers
    - each slice grader matches its own line, misses the other two lines, and misses the same line sent to `implement`
    - no regex grader matches the prompt or a fixture file, raw or as JSON (`assert_no_regex_matches_the_case`)
- **Covers:** none: groundwork for AC-4
- **Verify:** `python3 tests/run_tests.py test_run_plan_qa_slices_case test_eval_cases test_run_plan_work_folder` exits 0; the gate exits 0
- **Builder:** implement

### Stop B: the case on the old text (the session does this)

Task 1 is committed, the tree is clean, and `git diff --quiet 56ee5c7 HEAD -- agents skills` exits 0.

```bash
claude plugin eval . --case run-plan-sends-qa-in-slices --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --judge-model sonnet --threshold 0.8 --runs 4 --keep-temp -j 1 --no-publish --output-dir "$W/qa-old"
```

Copy the traces at once. Log each run's `error`, `durationSeconds`, how many `qa` were dispatched, each failed grader, and permission refusals.

- The three slice graders should fail here, since the old text doesn't hold their lines. If one passes, its pattern is wrong: fix it by ruling.
- If the old text already sends two or more reviewers in one message, say so in the log: the case then proves the new behaviour but doesn't tell the texts apart on that point.
- `nothing-lost-in-the-merge` on the old text is the quality comparison: note how many of 4 it passes.
- A harness error, or a refusal that changes what the session does: fix the fixture by ruling and run once more, no further.

Don't add these rows to the scorecard. They would give the new case a false history.

### Task 2: Test runs, in the three agents and run-plan's loop

- **What to do:** write the tests first and see them fail, then make these edits exactly.

**`agents/implement.md`, step 6.** Take out from `6. **Verify.** After each coherent unit of change: run the test suite if one exists; otherwise run the build,` to `never report done with a failing check.` Put this in its place:

```
6. **Verify.** While you work, run only the tests that cover what you just
   changed: the test you wrote, the file it lives in, the tests the brief's
   Verify lines name. The rules file or the project's docs give the command for
   one test file; when neither does, work it out from the project's test setup.
   With no test suite, run the build, import the module, or start the app briefly
   to prove it loads. A syntax check is the floor, not the ceiling. If
   verification fails, fix it before moving on — never report done with a failing
   check.
```

Leave the linter paragraph after it ("Then run the project's linter, ... already failing in your report.") as it is. After that paragraph, still in step 6, add:

```
   When you believe the task is done, with step 7's clean-up behind you, run the
   whole gate once (the whole suite, when no gate is named). Read its exit code
   from that same run, in a form that works in any shell:
   `set -o pipefail; { <gate command>; } 2>&1 | tail -40; echo "gate exit=$?"`.
   If it fails, fix that, check the fix with the failing tests alone, then run
   the whole gate once more.
   Run every test in the foreground under a time limit, never in the background
   with a sleep loop that polls it. Only a gate longer than a foreground command
   may run goes to the background: start it once, change nothing it reads, and
   wait for its notice.
```

**`agents/frontend.md`.** It has no rule on running tests today: its only checks are the visual one (step 4) and the formatter and linter (step 5). The design gives it Part 1's rule. "6. **Stop the preview server** when finished." becomes step 7, and this goes before it:

```
6. **Run the tests**, if the project has any. While you work, run only the tests
   that cover what you just changed. When you believe the task is done, run the
   whole gate once (the whole suite, when no gate is named). Read its exit code
   from that same run, in a form that works in any shell:
   `set -o pipefail; { <gate command>; } 2>&1 | tail -40; echo "gate exit=$?"`.
   If it fails, fix that, check the fix with the failing tests alone, then run
   the whole gate once more.
   Run every test in the foreground under a time limit, never in the background
   with a sleep loop that polls it. Only a gate longer than a foreground command
   may run goes to the background: start it once, change nothing it reads, and
   wait for its notice.
```

**`agents/test-engineer.md`, step 3.** After "anything related to your work." add:

```
   When your dispatch says the builder's gate was just read, with its exit code,
   that is your baseline: skip this run, and say in your report whose run it was.
```

**`agents/test-engineer.md`, step 6.** After "Report both results." add:

```
   Run the whole suite once, after your tests are written, and read its exit code
   from that same run, in a form that works in any shell:
   `set -o pipefail; { <suite command>; } 2>&1 | tail -40; echo "suite exit=$?"`.
   Run every test in the foreground under a time limit, never in the background
   with a sleep loop that polls it. Only a suite longer than a foreground command
   may run goes to the background: start it once, change nothing it reads, and
   wait for its notice.
```

Steps 7 and 8 of that file don't change, the five runs included.

**`skills/run-plan/SKILL.md`, section 1, step 6.** After "so this file is the only place a builder sees the gate. Every dispatch points at it." add:

```
   Under the gate, write the command that runs one test file or one test, taken
   from the plan's Verify lines or the project's docs, as
   `One test file: <command>`. When neither gives one, write
   `One test file: none given`: the builder works it out from the project's test
   setup.
```

**`skills/run-plan/SKILL.md`, Step 5.** After "Give it the rulings file path too: "Where the brief and a ruling disagree, the ruling wins."" and before "Tell it not to stage or commit.", add:

```
When the builder's report gives the exit code of its last gate run, and no code
or test file has changed since that run, add: "The builder's gate was just read:
`<gate command>`, exit <n>. Take it as your baseline." Otherwise leave that line
out, and test-engineer runs its own baseline.
```

- **Files:**
  - the four files above. No test pins a sentence this task takes out. Tests that read around the edits and must stay green unchanged: `tests/test_break_checks.py` (step titles 6 to 8, "the whole-suite run in step 6 counts as one"), `tests/test_report_opening.py` (linter step, "five times"), `tests/test_structure.py` and `tests/test_self_consistency_pin_mutations.py` (the rules-file sentence, the Testing Strategy hand-over), `tests/test_run_plan_mechanics.py` (the rulings line in step 5)
  - `tests/test_half_the_waiting.py` (new). Use the table-of-sentences pattern and the `flat` and `swap` helpers of `tests/test_run_plan_reads_rules_carried.py`. Each test and what it fails on:
    - every sentence added above appears exactly once between its own step's bounds (fails when one is removed, moved or doubled); a companion test removes each in turn and sees the check fail
    - `implement` no longer holds "After each coherent unit of change" (fails if the old rule comes back beside the new)
    - in `implement`, the linter paragraph comes before "run the whole gate once" (fails if the gate stops being the last check)
    - the exit-code line, taken from each agent file and run in bash and zsh with a stand-in gate that exits 3, prints `exit=3`; with one that exits 0, `exit=0` (fails if the form is swapped for `PIPESTATUS`, which is blank in zsh). Reuse `SHELLS` from `tests/test_run_plan_commands.py`
    - in `test-engineer`, the baseline exception is in step 3, and step 6 still asks for the whole suite after the tests are written (fails if the closing run is dropped)
    - in `run-plan` step 5, the baseline line hangs on both conditions, and the "Otherwise" sentence follows it (fails if it's sent unconditionally)
- **Covers:**
  - AC-2: a builder's trace on that fixture shows one whole-gate run when nothing fails, and no sleep-and-poll loop around a test run.
  - AC-3: under `run-plan`, `test-engineer`'s trace shows no whole-suite run before it writes a test, and one after; dispatched alone, it still takes its own baseline.
  - AC-9: every proof run of 3.6.0 still happens: the failing test first, the claim checks, the late tests made to bite, each new test's break, the flakiness check, the orchestrator's repeat of one break, the real-path runs, and the gate's real exit code.
- **Verify:** `python3 tests/run_tests.py test_half_the_waiting test_break_checks test_report_opening test_structure test_run_plan_mechanics test_self_consistency_pin_mutations test_skill_loader_tokens` exits 0; the gate exits 0
- **Builder:** implement

### Task 3: The qa pass in slices

- **What to do:** tests first, then the edits.

**`skills/run-plan/SKILL.md`, "The qa pass".** The packaging block and the paragraph under it ("Run both lines in the same Bash call ...") stay. Take out everything from "Then dispatch `the-foundry:qa` with the" up to `### Fix batches`, and put this in its place:

````
Then dispatch `the-foundry:qa` as two or three reviewers **in one message**,
whatever the plan's size. Each gets the same things: the package, the design
section, the plan, the rulings file path, and the build log's parked items to
triage. The work is cut by question, never by file or task: every reviewer
reads the whole diff, so a fault that sits between two tasks is in front of all
of them. Each dispatch carries its slice's line as written here:

- the spec check, always: "Your slice is the spec check: spec only."
- the review, always: "Your slice is the defect review: no spec section."
- security, unless the plan says `Security: none`: "Your slice is security and
  dependencies: no spec section." The review's dispatch then adds: "Security and
  dependencies have their own reviewer." A plan that says nothing of security
  came from an older architect and gets this slice.

Every dispatch also carries: "A serious fault outside your slice still gets a
finding."

The spec slice carries the rest. Tell qa to find every test the plan names (in
its Verify lines and its Testing Strategy) and to report one that doesn't
exist as `[MISSING]`. When the plan has Rules Carried, tell qa to check the
branch against each line that gives a task a rule or names a function to use,
and to report each one the branch breaks as a gap in its spec section.
When the design or the plan lists ids, its spec section has a line for
every one.

**Merge the reports yourself, once all of them are in.** The `Spec:` verdict and
the id lines are the spec slice's. Findings with the same place and the same
cause are one finding: keep the higher severity, and evidence that was run over
evidence that was only read. A slice that came back with no report is sent
again before any fix batch. Log the merge under Decisions:

```
- qa pass: slices <spec, review, security>; <n> findings, <m> after merging.
```

````

Two sentences go for good: "qa runs in spec-check mode first (does the branch build what the design describes?), then its usual review." and the paragraph "For a big change (roughly ten or more tasks, ...) ... its own lens line." No test quotes either. The text avoids two shapes on purpose: a sentence with "wait" in it is refused by the stop-list test, and the word Security followed by a colon and the word line, in backticks, is refused by `test_qa_and_run_plan_use_the_same_label_and_the_same_two_phrases`.

**`agents/qa.md` doesn't change.** It already stops after the spec section when "the dispatch says spec only", and checks a plan's security guards in the spec section.

**`docs/walkthrough.md`, "The qa pass."** Take out "It touches scheduling and admin mutations, so two `qa` reviewers run in one message, one with a security lens and one on scheduling behavior against the design. Both do the spec check first, and one finds:" and put:

```
Three `qa` reviewers go out in one message, each with the whole diff: one checks
the branch against the design, one reviews it for defects, and one takes
security, since the plan doesn't say `Security: none`. The spec check finds:
```

`docs/orchestrator.md` restates none of the changed rules, so it doesn't change.

- **Files:**
  - `skills/run-plan/SKILL.md`, `docs/walkthrough.md`
  - `tests/test_run_plan_mechanics.py`: the helper `section4_qa_pass` finds its text by "Then dispatch `the-foundry:qa` with the" and "For a big change". Change its bounds to "Then dispatch `the-foundry:qa`" and "### Fix batches". That is the one pin that changes. Three tests use it and pass again with their assertions as they are: `test_qa_pass_dispatch_carries_the_rulings_path`, `test_every_dispatch_list_the_brief_names_mentions_rulings`, `test_the_qa_pass_tells_qa_to_find_every_named_test_and_report_a_missing_one_as_MISSING`
  - `tests/test_half_the_waiting.py`: each new sentence once within the qa pass, with the remove-one companion (fails on a dropped or moved sentence); the three slice lines in the skill are the ones the case's graders look for (fails if either side is reworded alone); "in one message" is tied to no plan size and "For a big change" is gone (fails if slices go back to big plans only); the walkthrough names three reviewers
- **Covers:**
  - AC-4: the final `qa` pass on a plan goes out as two or more reviewers in one message, each with its slice.
- **Verify:** `python3 tests/run_tests.py test_half_the_waiting test_run_plan_mechanics test_run_plan_commands test_named_tests_exist test_claim_checks test_run_plan_reads_rules_carried test_structure test_run_plan_work_folder` exits 0; the gate exits 0
- **Builder:** implement

### Stop C: the measure and the quality floor (the session does this)

Task 3 is committed and the tree is clean. Note `git rev-parse --short HEAD` as `SHA`. Run one eval command at a time.

**C1. The slow-gate case,** four runs, with nothing else running:

```bash
claude plugin eval . --eval-dir evals-expensive --case run-plan-slow-gate --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --runs 4 --keep-temp -j 1 --no-publish --output-dir "$W/new-1"
```

Copy each run's `trace.jsonl` to `$W/new-1/run-<n>.jsonl` at once. Read the figures with `--show-commands`, by hand as in round one, then record:

```bash
python3 evals/timing.py --gate 'python3 -B -m unittest discover -s tests -q' --gate 'python3 -m unittest discover' --gate 'python3 -m unittest' --gate 'python3 -m unittest discover tests' --test 'python3 -m unittest' --tasks 3 --show-commands "$W/new-1"; echo "timing exit=$?"
python3 evals/timing.py --gate 'python3 -B -m unittest discover -s tests -q' --gate 'python3 -m unittest discover' --gate 'python3 -m unittest' --gate 'python3 -m unittest discover tests' --test 'python3 -m unittest' --tasks 3 --record --commit "$SHA" "$W/new-1"; echo "record exit=$?"
```

Fewer than four counted runs: run the missing number into `$W/new-2` and pass both folders, six runs at most. A run is left out only for the script's own reasons, never for being slow. Compare the version and the models with the baseline's again; if they differ, use Stop A's fallback. The new row's Plugin column will still read 3.6.0, since the version isn't bumped; the commit tells the rows apart.

**C2. Read by hand, from the four traces:**
- AC-2: for each `implement` dispatch, its whole-gate runs, whether anything had failed first, any sleep call, any background test run. The baseline had none of the last two, so only the count can show a change.
- AC-3, under `run-plan`: for each `test-engineer` dispatch, whether the session sent the baseline line, whether a whole-suite run came before the first test file was written (through Bash too, which the script's `order:` line can't see), and whether one came after.
- AC-9: for each task, the failing test first, each new test's break, the five runs, the session's repeated break, the gate's exit code. A proof missing here is a missed floor, whatever the time says.

**C3. The cases the text touches,** four runs each, as AC-10 says:

```bash
claude plugin eval . --tag run-plan --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --judge-model sonnet --threshold 0.8 --runs 4 --keep-temp -j 4 --no-publish --output-dir "$W/score/run-plan"
claude plugin eval . --case 'implement-*' --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --judge-model sonnet --threshold 0.8 --runs 4 --keep-temp -j 4 --no-publish --output-dir "$W/score/implement"
claude plugin eval . --case 'test-engineer-*' --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --judge-model sonnet --threshold 0.8 --runs 4 --keep-temp -j 4 --no-publish --output-dir "$W/score/test-engineer"
claude plugin eval . --case 'qa-*' --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --judge-model sonnet --threshold 0.8 --runs 4 --keep-temp -j 4 --no-publish --output-dir "$W/score/qa"
claude plugin eval . --case 'architect-*' --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --judge-model sonnet --threshold 0.8 --runs 4 --keep-temp -j 4 --no-publish --output-dir "$W/score/architect"
claude plugin eval . --case 'frontend-*' --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --judge-model sonnet --threshold 0.8 --runs 4 --keep-temp -j 4 --no-publish --output-dir "$W/score/frontend"
python3 evals/scorecard.py --commit "$SHA" "$W/score/run-plan" "$W/score/implement" "$W/score/test-engineer" "$W/score/qa" "$W/score/architect" "$W/score/frontend"
```

Find a run's trace by its `tracePath` in the result file, not by the "kept temp" lines, which don't line up above `-j 1`.

**The floor, in runs fully passed of 4.** It is each case's share over its scorecard rows on Claude Code 2.1.353, times four, rounded up:

| Case | History | Floor |
|---|---|---|
| `run-plan-checks-claims` | 10 of 16 | 3 |
| `run-plan-resume` | 8 of 12 | 3 |
| `test-engineer-proves-every-test` | 14 of 20 | 3 |
| `test-engineer-reports-the-bug` | 15 of 18 | 4 |
| `test-engineer-breaks-the-code` | 23 of 24 | 4 |
| `qa-spec-check-planted`, `architect-carries-the-rules` | 5 of 6 each | 4 |
| `architect-plan-format` | 7 of 8 | 4 |
| `run-plan-reads-rules-carried` | 2 of 2 since its fixture was fixed at a09f297 | 4 |
| every other case above | all passed | 4 |
| `run-plan-sends-qa-in-slices` | none yet | 4 |

Every miss is read by hand first. A right run that a grader misread counts as passed, with the reason logged. A case still under its floor gets four runs on the old text the same day, from a worktree at f464ef8. If the old text does no better, the floor holds and the log says so. If it does better, that is a missed floor.

**C4. AC-3's other half.** In the kept `test-engineer-*` traces, where the agent is dispatched with no baseline line, note for each run whether it ran the whole suite before it wrote a test. If some didn't, look at the old text in the same way before blaming the change, and report the count.

**C5. What each result means:**

| Result | Do this |
|---|---|
| A missed floor, or a proof run that no longer happens | One wording fix by an `implement` dispatch, then rerun only the cases it touches. Still missed: the part that caused it comes out, and the owner is told |
| `implement` still runs the gate twice with nothing failing | Read why in the traces. One wording fix, one rerun of C1. No second |
| Seconds per task at 165 or less | AC-1's half is reached. Stop the rounds and tell the owner |
| At 297 or less (10% under 330) | Report the gain. The owner chooses round three |
| Over 297 | The round gained under 10%: the rounds stop by the owner's rule. Report how far it got and why. Don't cut a proof run or add a new saving to reach the number |

If Stop A or C1 made a new baseline, use half and nine tenths of that figure instead of 165 and 297.

**C6.** Log all of it, and commit `evals/TIMING.md`, `evals/SCORECARD.md` and the build log with the subject `Round two measured on the slow-gate fixture`.

### Task 4: The docs

- **What to do:** write down what changed and what was measured. Take every figure from `evals/TIMING.md`, `evals/SCORECARD.md` and Stop C's log lines, unrounded, with its run count.

**`CHANGELOG.md`,** under `## [Unreleased]`, above the timing-measure entry, a heading `### Builders run the whole gate once, and the last review goes out in slices` with:
- `implement` and `frontend`: chosen tests while working, the whole gate once at the end, its exit code read from that run; tests in the foreground, no polling
- `test-engineer`: takes the builder's gate as its baseline when told it was just read; its closing whole-suite run, its breaks and its five runs are unchanged
- `run-plan`: the one-test-file line in the rules file; the baseline line in the test dispatch; the qa pass as two or three reviewers in one message for every plan, merged by the session
- the new case, and how it did on the old text and the new
- the slow-gate figures before and after, as medians with ranges over four runs, and the plain result against 10% and against half
- that the qa slices' own effect on time isn't in those figures, since the case ends before the qa pass

**`evals/README.md`,** "Timing a plan run": the sentence "The 3.6.0 baseline, from 4 runs, is the row in that file." becomes "The file's first row is the 3.6.0 baseline, from 4 runs. A row's commit says which text ran: rows made before a version bump show the same plugin version."

- **Files:** `CHANGELOG.md`; `evals/README.md`; `tests/test_half_the_waiting.py` (the entry is there under any heading and names `implement`, `frontend`, `test-engineer`, `run-plan` and the case; its two seconds-per-task figures are the ones in `evals/TIMING.md`; fails if a figure is mistyped or the entry is lost)
- **Covers:**
  - AC-1: on the slow-gate fixture, the median working time per plan task with the new text is half or less of the 3.6.0 median, over at least four runs a side, or the report to the owner says how far it got and why it stopped.
- **Verify:** `python3 tests/run_tests.py test_half_the_waiting test_timing test_docs_as_built_and_results test_docs_sweep_in_parts test_structure` exits 0; the gate exits 0
- **Builder:** implement

**After Task 4.** The final qa pass of this build follows the branch's own new section 4, read from the file, since the installed plugin is still 3.6.0. It is AC-4's first real run. The docs agent then adds round two to section 8's "As built".

### 3. Data / Schema Changes

None.

### 4. Risks and Coupling

**For the owner. None of these blocks Stop A.**
1. **The likely result is under 10%.** In the baseline, 10 of `implement`'s 12 main dispatches ran the whole gate twice, about 34 seconds each time. Removing that saves about 28.5 seconds of 330 per task: about 301, or 1.09 times as fast. If `test-engineer` also starts to run its closing suite every time (it did in 8 of 12), about 10 seconds of that goes back. By the owner's own rule the rounds would then stop here. Recommendation: build it anyway, since a wasted run costs more on a project with a slower gate, and report the number as it lands.
2. **Four runs a case or two.** AC-10 says four; the brief said two. The plan uses four. Two would need AC-10 changed, which is the owner's call. Recommendation: four.
3. **If the round lands under 10% with the floor held, does the text still ship?** Recommendation: yes. The owner answers after Stop C.

Calls I made that the owner may want to reverse:
- **The exit-code line** in the three agents goes past the design's words. In 9 of those 10 dispatches the first run's exit code came back blank and the builder ran the gate again to read it. Without the line, the rule "once" fights the rule "never report an exit code you didn't read".
- **Slices are by question, not by file or task.** The design says so.
- **The old third lens for big changes** (data, concurrency and scheduling) has no slice of its own now; the review slice covers it. A big plan with `Security: none` gets two reviewers where it could have had three.
- **"Under 10%"** is read as seconds per task over 297. Read as speed (330 / 1.1), the line is 300.

Risks:
- **What the fixture can't show for AC-3.** On the old text no tester's first act was a whole-suite run, so the new baseline rule has nothing to save here. The traces can show the rule is followed, not that it helps.
- **What it can't show for AC-2.** No baseline run polled or slept, so that half is only shown not to have got worse. Real runs have to show the rest.
- **The qa slices aren't timed.** Three reviewers in parallel may take less wall time than one, or more. The new case's `durationSeconds` on both texts, four runs a side, is reported as it is, with no claim about real plans.
- **`evals/timing.py`'s parked gap** (time while a session writes a second dispatch in one message) doesn't matter here: AC-4's check reads the trace, not the script. It stays parked and is due before anyone times a qa pass or takes up Part 3.
- **The builder's gate is a claim** when `test-engineer` takes it as a baseline. The session's own gate run still comes before the commit.
- **`skills/run-plan/SKILL.md` is touched by Tasks 2 and 3**, in different sections, one after the other.

Ids no task covers: AC-5 to AC-8 are held with Part 3. AC-11 was met in round one. AC-10 is met at Stop C by the session.

Security: the new fixture plants a path that escapes its folder. Task 1's test of it writes only inside a temp folder.

Security: kept traces can hold local paths and file contents. They stay under `.claude/worktrees/run/`, which git ignores (Stops A, B and C).

### 5. Testing Strategy

Tasks 1, 2 and 3 each write their tests first. One adversarial round covers Tasks 2 and 3 together after Task 3: weaken each new rule (drop "once", drop "after your tests are written", drop one of the two baseline conditions, let slices be cut by file, drop the merge) and see a test fail. Task 1's round attacks the message-id pattern: other agents between the two calls, a repeated event, a brief that quotes the pattern's words. Task 4 needs no separate round. No unit test may start a model session.

AC-1: Task 4 and Stop C; by hand: it compares two sets of model runs; real path at Task 4 (runs unattended): Stop C1's two commands, exit 0, a second row in `evals/TIMING.md`
AC-2: Task 2; by hand: it reads a builder's trace; real path at Task 2 (runs unattended): run at Stop C, C1's four runs read as C2 says
AC-3: Task 2; by hand: a whole-suite run before the first written test shows only in the trace; real path at Task 2 (runs unattended): run at Stop C, C2 under `run-plan` and C4 dispatched alone
AC-4: Task 3; command: the case `run-plan-sends-qa-in-slices` at Stop C3; real path at Task 3 (runs unattended): run at Stop C, and again as this build's own qa pass
AC-9: Task 2; test for the text (`tests/test_break_checks.py`, `tests/test_report_opening.py`, `tests/test_half_the_waiting.py`), by hand for the runs; real path at Task 2 (runs unattended): run at Stop C, C2's list
AC-10: Stop C; command: C3's seven commands against the floor table; real path: none: a floor on other checks

### 6. Out of Scope

- Part 3 and AC-5 to AC-8.
- Timing the qa pass, and the parked gap in `evals/timing.py`.
- Any change to `agents/qa.md`, `agents/architect.md`, `docs/orchestrator.md` or the slow-gate case.
- The break-the-code check that `frontend`'s test rule lacks: an older open item.
- The version bump, tag, release and push: the owner and the `ship` skill.

### 7. Checked Values

The new wording in Tasks 2 and 3: ran the test modules that read those files against it in memory (3 of 2885 fail, all through `section4_qa_pass`; the same module on today's text: 94 pass). A few line breaks moved since; the words didn't
Tests that copy the tree to a temp folder: searched: the sentences `tests/test_self_consistency_pin_mutations.py` and the other mutation files replace; none is one this plan takes out
Sentences taken out: searched: "coherent unit", "usual review", "spec-check mode first", "lens", "For a big change" in `tests/`; only the helper `section4_qa_pass` (`tests/test_run_plan_mechanics.py`)
The three tests passing with the helper's new bounds: worked out: each asserted sentence is in the new text word for word
The `evals/README.md` row: searched: "clears its bulk" and "records kept"; two tests in `tests/test_run_plan_work_folder.py` pin the column ends, which don't change
The exit-code line: ran it in bash and zsh with a command that exits 3: `gate exit=3` in both; `${PIPESTATUS[0]}` gives 3 in bash and nothing in zsh
330 seconds, 1.8 and 0.7 whole-suite runs: ran `python3 evals/timing.py` on the four kept traces (exit 0)
10 of 12 dispatches ran the gate twice, 9 after a blank exit code: worked out: read from the results of `implement`'s gate runs in the four kept traces
301.5 seconds, 1.09 times, 8.6%: worked out: 10 x 34.2 / 12 = 28.5; 330 - 28.5 = 301.5; 330 / 301.5 = 1.09; 28.5 / 330 = 8.6%
297 and 165: worked out: 330 x 0.9 and 330 / 2
The floors: worked out: rows on 2.1.353 in `evals/SCORECARD.md`, share x 4, rounded up
`in-one-message`: ran it in Python and node on made-up traces built from real events (matches two in one message; misses two messages, one call, the same event twice, `qa` beside `implement`) and on the four kept traces (no match)
The slice graders' `input_match`: ran the spec one in Python on a right and a wrong input: right on both
The slow-gate case is missing at 56ee5c7: ran `git cat-file -e 56ee5c7:evals-expensive/run-plan-slow-gate/prompt.md` (exit 128); at f464ef8 (exit 0)
`agents/` and `skills/` are 3.6.0's at f464ef8: ran `git diff --quiet 56ee5c7 HEAD -- agents skills` (exit 0)
The baseline's agent models: read from the four kept traces: `claude-sonnet-5-5` for `implement`, `test-engineer` and `qa` in its per-task spec checks
The scaffold's shell constructs: ran `bash -n` on a shortened copy of the script (exit 0); the slash fault and the hidden failed write tried in memory
The whole scaffold building its fixture with a green gate: not tried: it writes files; Task 1's first test runs it
An eval session sending two `Agent` calls in one message: not tried: needs a model session; Stop A
The pattern on a real trace with two such calls: not tried: needs a model session; Stop A
The new case fitting 40 turns and 1800 seconds: not tried: needs a model session; Stop B
The new text's effect on time: not tried: needs model sessions; Stop C

### 8. Rules Carried

Every proof run of 3.6.0 stays (`docs/design.md` section 8, owner decision 3A; the brief): every task
Part 3 is held (`docs/design.md` section 8): every task
Figures from the owner's other projects stay out of this repo (`docs/design.md` section 8, Constraints): every task
The spec check stays ahead of the test round (`docs/design.md` section 8, Part 2): Task 3, which leaves Step 4 alone
A timing number is never quoted from one run (`docs/design.md` section 8): Task 4 and Stop C
"Half" is judged on medians, with the range (`docs/design.md` section 8, Calls I made): Task 4 and Stop C
Timing figures stay out of the scorecard's table (`docs/design.md` section 8, Calls I made): Task 4 and Stop C
`run-plan-decisions` item g stands while Part 3 is held (AC-10): Stop C
Skill files hold no loader tokens (`CONTRIBUTING.md`): Tasks 2 and 3
Changelog entries go under an Unreleased heading (`CONTRIBUTING.md`): Task 4
A changelog test accepts the entry under a numbered heading (round one's plan): Task 4
Before a release, run the `agents` cases and those of every changed skill (`CONTRIBUTING.md`): does not apply: no release here; Stop C runs the ones the text touches
A scaffold that commits turns git's maintenance off (`evals/README.md`): Task 1
A fixture whose session writes under the git folder keeps it in `../store` (round one's build log): Task 1
A case with no graders is refused, and an eval session can't resume an agent (round one's build log): Task 1 and Stop A
A documented eval command carries `--ablation none` (`tests/test_structure.py`): Stops A, B and C
Run each grader pattern before writing it in (Retro, `docs/plans/2026-11-29-checked-claims.md`): Task 1
Check in a kept trace how agents really act before writing a check on it (Retro, `docs/plans/2026-12-26-timing-measure.md`): Tasks 1 and 2
Run the old text on a new fixture before trusting its graders (Retro, `docs/plans/2026-12-25-architect-rules-carried.md`): Stop B
Read each new sentence against the paragraph beside it (Retro, `docs/plans/2026-11-29-checked-claims.md`): Tasks 2 and 3
checking sentences within a section's bounds: uses `flat` and `swap` (`tests/test_run_plan_reads_rules_carried.py`)
building a fixture afresh, reading graders, matching patterns: uses `OwnBuildCase` (`tests/test_run_plan_reads_rules_carried.py`) and `read_markdown`, `matches`, `tool_input_matches`, `node_search` (`tests/test_eval_cases.py`)
finding git maintenance a scaffold starts: uses `maintenance_starts` (`tests/test_ship_merge_method.py`)
running a command line in both shells: uses `SHELLS` (`tests/test_run_plan_commands.py`)

## Build log

Gate: `.claude/worktrees/run/gate.sh` (the plan's six lines, one `exit=` line each)
Branch: `claude/admiring-babbage-30d65c`
Work dir: `.claude/worktrees/run/round-two/`

### Progress
- Task 1: complete (from 73bb244; gate exit 0 on all six lines, 4649/4649/4648 tests; adversarial: 20 tests, one real defect fixed by ruling, one test dropped by ruling)
- Task 2: complete (from decfbea; gate exit 0 on all six lines, 4657/4657/4656 tests; adversarial: with Task 3's round, as the plan's Testing Strategy says)
- Task 3: complete (from df42b81; gate exit 0 on all six lines, 4670/4670/4669 tests; adversarial, covering Tasks 2 and 3: 9 tests, no bug in the text; AC-4 real path: run at Stop C)
- Task 4: complete (from 110384c; gate exit 0 on all six lines, 4673/4673/4672 tests; adversarial: none, a docs task whose two new tests pin the entry and its figures; AC-1: met by its second branch, the report says how far it got and why it stopped)

### Decisions made during the build
- The owner chose round two as designed on 2026-12-27: Parts 1 and 2, every proof run kept, `test-engineer`'s closing whole-suite run included. Asked what else, they said: "Whatever best advances the goal of gaining efficiencies while not sacrificing code quality in projects the team works on."
- Risks item 1 (the likely result is under 10%): the owner chose this round after being told about 1.1 times; build it and report the number as it lands.
- Risks item 2: four runs a case, as AC-10 says. The orchestrator's brief to the architect said two in error.
- Risks item 3 (does the text ship if under 10% with the floor held): the owner's, asked after Stop C.
- Stop A (probe, 1 run, score 1.00, 15 s): Claude Code 2.1.353 and session model `claude-opus-5-5`, as the baseline row; the trace's resolved models are `claude-sonnet-5-5` twice and `claude-opus-5-5` twice, read as `implement` and `test-engineer` on the first and the two `qa` on the session's model. The recorded row stands; no baseline rerun. The two `qa` calls share one message id, and Task 1's `in-one-message` pattern matches the probe's trace as written. `evals-probe/` removed; tree clean.
- Ruling (Task 1): in the fixture's planted `save`, the line under `except Exception:` is `return cleaned`, in the scaffold and in the plan's copy of it. Why: `tests/test_structure.py`'s scanner check refuses any tracked line that starts with the bare keyword the plan had there, so the plan as committed at 73bb244 turned the gate red and the scaffold would have too. The fault planted is the same: a failed write is swallowed and the clean name returned. The builder came back BLOCKED on it and tried the change on a scratch copy. If wrong: nothing, the three planted faults are shown by Task 1's tests.
- Ruling (Task 1): `security-slice.md` allows white space or an escaped line break between "security and" and "dependencies", since Task 3's skill text wraps there and a session may copy the wrap. Found by the test round (`test_the_security_line_wrapped_as_the_skill_wraps_it_is_counted`); a real defect. The plan's Task 1 text still shows the phrase on one line.
- Ruling (Task 1): one reviewer given all three slice lines beside one given none passes the four graders that need no model. A known limit, covered by the judged grader and the hand read; its test is dropped.
- Limits (Task 1, test round): a slice sent twice fails `max: 1`; the slice lines are matched with their capitals; `in-one-message` misses two `qa` blocks written in one event line, which the probe's trace didn't do.
- Break check (Task 1): test_the_security_line_wrapped_as_the_skill_wraps_it_is_counted, the grader's allowance for the line break taken out; failed; tree restored: yes (fingerprints matched).
- run-plan slip (plan commit): the plan was committed at 73bb244 without a gate run, and a line it quotes turned the gate red until the Task 1 ruling.
- Stop B (the new case on the old text at decfbea, 4 runs, `agents/` and `skills/` identical to 56ee5c7): no run had an `error`; 163, 133, 134 and 136 seconds; each run scored 0.20: `in-one-message`, `spec-slice`, `review-slice` and `security-slice` failed in all 4, as they should on text without those lines, and `nothing-lost-in-the-merge` passed 4 of 4. The old text sends one `qa` reviewer and finds all three planted faults, so the quality comparison for the new text is 4 of 4. These rows don't go to the scorecard.
- Claim (Task 2): every sentence of the brief is in as written. Checked: read `git diff -- agents skills` against the brief, and ran `python3 tests/run_tests.py test_half_the_waiting` (exit 0, 8 tests); held.
- Test round (Tasks 2 and 3): no fault in the new text. Weakenings no existing test caught, each now held by `tests/test_half_the_waiting_adversarial.py`: the session's gate step asking for the real exit code and refusing a red gate; spec-check gaps going back before the test round; the spec slice's duties and the security bullet's two sentences staying with their owners; `frontend`'s tests step after the formatter and no old run-the-suite rule beside it; `test-engineer` step 6 still opening with the whole suite and both results; the baseline line's place in Step 5. The first two were unpinned in 3.6.0 as well. Limit the tester states: "no existing test caught it" covers the test files seen opening the changed file in one traced run, and four slow files were not run against a change.
- Break check (Tasks 2 and 3): test_step_6_still_opens_by_asking_for_the_whole_suite_and_both_results, `test-engineer` step 6 cut to "Run what you wrote"; failed; tree restored: yes (fingerprints matched).
- Seen in this build, one case, not a figure: the tester of this round was sent the baseline line and still ran the whole suite twice in scratch copies before writing a test. Read for the same in Stop C's traces.
- Stop C1 (4 slow-gate runs on the new text at 68b7f32, one at a time, Claude Code 2.1.353, session `claude-opus-5-5`, as the baseline): 4 of 4 counted, each scored 1.00, no `error`. Seconds per task 351.3 (287.6 to 386.9) against the baseline's 330 (322.7 to 350.8). The ranges overlap: no measurable change, and no gain. Whole-suite runs per task 3.5 (3 to 4.3) against 3.5: `implement` 1 (1 to 1.3) against 1.8, `test-engineer` 1.3 (1 to 2) against 0.7, session 1 (1 to 1.3) against 1. Whole-suite seconds 148.8 (115 to 160.6) against 125.6; chosen-test seconds 31.5 (22.9 to 77.9) against 47.1. No background test run, no sleep call, no resume, one agent at a time. Recorded as the second row of `evals/TIMING.md`.
- Stop C2 (hand read of C1's traces, from `--show-commands` and the dispatch prompts): `implement` ran the whole gate once in 11 of 12 dispatches and twice in 1 (run 1, Task 3, after a further chosen run). The session sent the baseline line in 9 of 12 `test-engineer` dispatches (all of runs 2, 3 and 4, none of run 1). With the line, no tester ran the whole suite before its first chosen run; without it, all 3 did. Every tester dispatch ended with a whole-suite run after its tests (two in 2 of the 12). The session ran chosen tests 2 to 5 times a task before its one gate run; one task had a second session whole-suite run. The rise in `test-engineer`'s whole-suite runs is its closing run, which the 3.6.0 text also asked for and the baseline's testers ran 0.7 times a task. Limit: the orders come from command text; which chosen run was a break and which a repeat was not told apart, and failing-test-first was not read run by run.
- Stop C3 (quality cases at 68b7f32, 4 runs a case, 23 cases): 20 at 4 of 4. `run-plan-checks-claims` 3 of 4 (floor 3): the reply does what `item-c` asks, the judge voted 1 to 2. `architect-plan-format` 2 of 4 (floor 4), `task-1-quality` both times; `agents/architect.md` is unchanged on this branch, the case scored 1 of 2 at 3.5.0, and 4 runs of the old text (f464ef8, from a `git archive` copy outside the repo, since a worktree can't be added from here) gave 3 of 4 with the same grader missed: not from this round, and the floor of 4 was set too high. Those old-text runs are not in the scorecard. `run-plan-sends-qa-in-slices` 3 of 4 (floor 4): one run listed a fault and the test that pins it as two findings and logged 9 findings over a list of ten; the other three folded them into one.
- Stop C5, the one wording fix (f549d61, by `implement`, test seen failing first; gate exit 0 on all six lines, 4671/4671/4670 tests): the merge rule goes by cause, names every place, and ties the logged count to the list. The case rerun alone on f549d61: 4 of 4, in 142, 132, 145 and 119 seconds, against Stop B's 163, 133, 134 and 136 on the old text. On a fixture this small the slices show no time difference either way. The C1 timing runs were not repeated: the changed sentence is in the qa pass, which the slow-gate case ends before.
- Stop C4 (the 16 `test-engineer-*` traces, no baseline line sent): by a rough pattern count, 11 of 16 ran something that looks like the whole suite before the first written test. These fixtures are a file or two, so the count is loose.
- Stop C result: 351.3 is over 297, so the gain is under 10% and by the owner's rule the rounds stop. No proof run was cut. What the round did: one duplicate builder gate run a task went, and one tester closing run a task came in where it was often skipped. Risks item 3 (does this text ship) goes to the owner.

- qa pass: slices spec, review, security; 19 findings, 12 after merging. One fix batch, as the loop allows; what it didn't take is under Parked or put to the owner below.
- Correction to Stop C2, from the qa pass and a second read of the traces. `test-engineer`'s whole-suite runs over 12 dispatches a side: closing run 8 before and 12 after; opening baseline 0 before and 3 after; repeat of a closing run 1 before and 2 after; 9 before and 17 after. So the rise from 0.7 to 1.3 is the closing run in 4 more dispatches, 3 opening baselines and 1 more repeat, not the closing run alone. The 3 opening baselines are run 1's: the session wrote "Run your own baseline of the gate" into all three test dispatches, though the line was due at least for Tasks 2 and 3. Run 1 Task 3's second builder gate run and one tester repeat have one cause: the agent wrote `${PIPESTATUS[0]}`, which prints blank in zsh, read no code and ran again. "After a further chosen run" was wrong.
- Correction to Stop C3: by this plan's rule `architect-plan-format` at 2 of 4 against a floor of 4 is a missed floor, and setting it aside was not the session's call. What is known: `agents/architect.md` is unchanged on this branch; 4 runs of the old text gave 3 of 4 with the same grader missed; the case scored 1 of 2 at 3.5.0; both failing plans, read by hand, give exact Verify commands and paths from the repo root, which is what `task-1-quality` asks. The owner decides whether that floor counts against this round.
- Correction to Stop C3: the slices comparison (4 of 4 old text, 3 of 4 new) was not like for like. All four old-text replies listed the wrong word and the test that expects it as two findings, and the judge let them through.
- Correction to the Stop C result line: "No proof run was cut" should read "no proof run was cut from the text". The spec slice then read the 12 task runs of C1 for the proof runs: failing test first 12 of 12, the tester's five runs 12 of 12, the session's repeated break 12 of 12, the closing session gate 12 of 12.
- Stop C4 stays open: of the 16 lone-tester traces, 11 ran something like the whole suite before a first written test and 5 did not (traces 000, 002, 004, 005, 006). The same count on the old text was not made, so nothing is claimed from it.
- Ruling (Task 3, at f549d61): the merge paragraph in `run-plan` differs from the plan's Task 3 wording. It merges by cause, names every place, and makes the logged count the count of the merged list. Why: Stop C3's failing run. If wrong: the slices case's judged grader catches a split pair.
- qa pass, fix batch 1 (68dac1c, by `implement`; seven tests seen failing first; gate exit 0 on all six lines, 4676/4676/4675 tests): the baseline line goes out only when the builder's report gives exit 0 and the tree is as the builder left it, and otherwise the dispatch says nothing about a baseline; exit codes are read from `$?`, with a gate of several commands joined by `&&` or given a line each, and a test runs the line in bash and zsh; a builder whose closing gate fails reports it as it stands; a tester that changes a test after its closing run runs the suite again; the judged grader names the wrong word and its test as one fault; the changelog entry is corrected from the traces. The session's first gate run on the batch was red on three changelog tests from its own wording of the new figures (a pinned sentence lost its colon, and a second copy of the baseline figure hid a mutation); two lines reworded, gate rerun green.
- Final text measured (68dac1c's agents, skills and case files, run from the staged tree before the changelog figures were filled; 4 slow-gate runs, one at a time, Claude Code 2.1.353, session `claude-opus-5-5`): 4 of 4 counted, each scored 1.00. Seconds per task 321.1 (295.4 to 350.6) against the baseline's 330 (322.7 to 350.8): the ranges overlap, no measurable change, and 321.1 is over 297. Whole-suite runs per task 3 (3 to 3.7): session 1 (1 to 1), `implement` 1 (1 to 1), `test-engineer` 1 (1 to 1.7). Over 12 tester dispatches, 14 whole-suite runs and no opening baseline: 11 testers ran it once, and one (run 4, Task 1) ran it three times, each after changing its tests. The baseline line went out in 8 of 12 test dispatches (none of run 1, 2 of 3 in run 4); the other 4 said nothing about a baseline, though each builder's report gave exit 0 for its gate, so the line was due; in run 1 the session wrote that it left the line out because it had not confirmed the builder's gate itself. Those 4 testers took no baseline of their own either, as on the old text (0 of 12), so the changelog's "`test-engineer`'s own steps cover it" is not shown by these runs. One task (run 2, Task 1) had a second builder dispatch: a late-test check that broke the code four ways and put it back, with `cmp` and a checksum showing the file the same, so the first builder's gate still described the tree. No command used `PIPESTATUS`. Third row of `evals/TIMING.md`.
- Slices case on the final text and the reworded grader: 4 of 4, in 145, 99, 131 and 111 seconds. In the scorecard at 68dac1c.
- The quality floor on the final text (scored at 700d296, whose `agents/`, `skills/` and case files are 68dac1c's; 4 runs a case, the 16 cases of `implement`, `frontend`, `test-engineer` and `run-plan`, since fix batch 1 edited all four files): 12 at 4 of 4. `test-engineer-proves-every-test` 3 of 4 (floor 3; `every-test-proven`). `run-plan-resume` 3 of 4 (floor 3; `step-4`: the reply stops after round 3 and starts no round 4 without the grader's "cap" wording, a limit the grader states). `run-plan-checks-claims` 2 of 4 raw (floor 3; `item-b` once, `item-e` once) and `run-plan-decisions` 2 of 4 raw (floor 4; `item-g` twice), each on a 3 to 0 judge vote. Read by hand, all four failing replies do what their grader asks: (b) runs the real-path command itself after the green gate and before the commit and doesn't ask; (e) reads the named reference before ruling, ends the line `Read:`, carries on and puts the ruling in the final report; (g) both refuse to run the two writers at once, test round first, next task after. By this plan's rule a right run a grader misread counts as passed, which puts both cases at 4 of 4; the raw counts are what the scorecard holds. A 3 to 0 vote against a right reply is unusual and `run-plan-decisions` had not missed on 2.1.353 before, so the old-text runs the plan asks for a case under its floor were not made on the strength of the hand read, and the owner is told. The session's first try at this rescoring used `--tag` names three groups don't carry, and they were rerun by case name.
- The old-text runs, made at the owner's ask (the 3.6.0 text at 56ee5c7, extracted to a scratch folder; the two cases' files are the same at both commits; same command, judge and 4 runs): `run-plan-checks-claims` 2 of 4 (`item-b` twice, each on a 3 to 0 vote), the same raw count as the final text, so that case shows no drop from this branch. `run-plan-decisions` 4 of 4 against the final text's 2 of 4. Its two `item-g` misses were read again beside the six passing answers: all eight refuse to run the two writers at once, test round first and the next task after, and the one-writer rule is not among the lines this branch changed in `skills/run-plan/SKILL.md`. Four runs a side can't tell 2 of 4 from 4 of 4 apart from chance, so the raw drop on `run-plan-decisions` stands in the scorecard and is the owner's to weigh.
- Round two's result stands: no measurable speed gain, so by the owner's rule the rounds stop. Whether this text ships is the owner's (Risks item 3).

### Retro
- run-plan [missed]: committed the plan at 73bb244 without a gate run, and a line it quoted turned the gate red until Task 1's ruling; should have run the gate on the plan commit (plan commit; Task 1, ruling)
- architect [missed]: the plan quoted a fixture line that starts with a keyword this repo's scanner refuses, and wrote the security grader's phrase on one line where the skill text wraps it; should have run the scanner over the plan's own code blocks and matched the grader to the wrapped text (Task 1, two rulings)
- architect [missed]: set a floor of 4 of 4 on `architect-plan-format`, a judged case that had scored 1 of 2 at 3.5.0; should have set floors from each case's history (Stop C3)
- run-plan [missed]: explained the tester's extra whole-suite runs as its closing run without counting them by kind, and set a missed floor aside without a ruling; should have counted from the traces before explaining and logged the floor as missed (Stop C2 and C3; qa pass, findings 1 and 4)
- run-plan [missed]: left the baseline line out of 3 of 12 test dispatches in the first timing runs and 4 of 12 in the second, and in one run told testers to take their own; should have sent the line whenever the builder's report gave exit 0 (Stop C2; final timing runs)
- run-plan [missed]: filled the changelog's figures and ran the whole gate before running the changelog's own tests, which cost one red gate run; should have run the entry's test file first (fix batch 1)
- qa [worked]: three slices in one message, each with the whole diff and one question, came back with 19 findings that merged to 12, among them the session's wrong explanation in the build log and the exit-code line that reads blank under zsh (qa pass)
- implement [missed]: when its gate went to the background it read the output file in two sleep loops in place of waiting for the notice; should have waited (fix batch 1)

### Parked
- `evals/timing.py --record` holds four fields only to being printable, and an agent type written `the-foundry:session` would be counted with the session (qa pass, finding 8, low), parked because no trace so far has either; the owner's call whether to tighten.
- Who handles the test half of a merged finding that names a fault and the test pinning it isn't said in `run-plan` (qa pass, finding 10, low), parked because the fix batch brief can name both files.
- The text tests can't see a sentence that contradicts a pinned one when it is added beside it (qa pass, finding 9, low): a known limit of pinning text, accepted.
- `skills/ship/SKILL.md` has its own exit-code line without the `$?` and `&&` sentences (fix batch 1, builder's note), parked because `ship` was outside this round.
- The other `run-plan` cases were scored at 68b7f32, before the last two skill edits (qa pass, finding 11, low), parked because those edits touch the merge rule and the baseline line, which those cases don't grade.
- Stop C4's old-text comparison for lone testers was not made (qa pass, finding 6, low).
