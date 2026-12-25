# Plan: run-plan reads the rules the plan carries

- **Plan file:** `docs/plans/2026-12-25-run-plan-reads-rules-carried.md`
- **Source of truth:** the session's draft of 2026-12-25 (three passages) and the owner's answers to it; there is no design section
- **Done when** (my reading of the request):
  - AC-1: `skills/run-plan/SKILL.md`, Before Task 1, step 7, has the session check each Rules Carried line against what its builder will see, and add what is missing by ruling before any brief is written.
  - AC-2: The qa pass tells qa to check the branch against the Rules Carried lines and to report a broken one as a gap in its spec section.
  - AC-3: The Retro counts a ruling that corrects the plan as an `architect [missed]` line, except for a value the plan marked `not tried`.
  - AC-4: The case `run-plan-reads-rules-carried` exists, its fixture passes its own gate, and each grader matches a right run and misses a wrong one.
  - AC-5: `CHANGELOG.md`, `evals/README.md` and `docs/walkthrough.md` describe the change.
- **Branch:** `worktree-run-plan-reads-rules-carried`
- **Gate:** from the worktree root, after `export FOUNDRY_PYTEST_PYTHON=$HOME/.venvs/foundry-pytest/bin/python`:
  ```bash
  python3 tests/run_tests.py
  LC_ALL=en_US.UTF-8 python3 tests/run_tests.py
  /usr/bin/python3 tests/run_tests.py
  claude plugin validate --strict .
  claude plugin validate --strict .claude-plugin/plugin.json
  claude plugin validate --profile directory .
  ```
  Expected: each exits 0. Each validate prints one ICON_MISSING warning, which is known. The last batch recorded 4,433 tests.
- **Rules for every agent:**
  - Work only in this worktree. Don't touch `agents/`, any skill but `run-plan`, `docs/design.md`, `evals/SCORECARD.md`, or the version in `.claude-plugin/plugin.json`.
  - Skill text goes in exactly as the task gives it, line breaks included.
  - Every name in a fixture is made up. Nothing from another project goes in.
  - Tests use the standard library only, run on Python 3.9, use no network, and write only to temp folders.
  - `DirectoryScannerTest` in `tests/test_structure.py` reads every tracked text file: this plan, the fixture and the tests included. Read its pattern list before writing one.
  - Skill text holds none of the loader tokens `CONTRIBUTING.md` lists (a dollar sign and a digit, `$ARGUMENTS` and the rest).
  - Don't commit or push; the session does.

### 1. Goal and Approach
`run-plan` will check, before any brief is written, that each rule the plan carries is where its builder will see it. It will have `qa` check the branch against the same lines, and it will count a plan corrected by ruling as a retro line. Missing rules travel by ruling and not by editing the plan, because `rulings.md` already reaches every dispatch and the brief must stay the plan's own text. One real-session case measures the first change; its graders are exact and read the rulings file as the session prints it. It is one task, since the skill text, its pins and the case fit one `implement` dispatch.

### 2. Tasks

### Task 1: run-plan reads Rules Carried, with its pins, eval case and docs

**What to do**

**Tests first**, in a new file `tests/test_run_plan_reads_rules_carried.py`. Import `test_eval_cases as T`, `test_run_plan_step_cases as S` and `test_task_brief as B` as modules, the way `tests/test_carries_the_rules_case.py` imports `T`. Never import their test classes by name, or their tests run twice.

A `problems(text)` function folds whitespace and checks that each sentence below is in its own section exactly once:

- From `7. **Check task sizes once.**` to `8. **Start or resume the build log**`:
  - `Then read the plan's Rules Carried, and check that each builder will see its rules.`
  - `A rule given to a task by number is in that task's What to do, and one given to every task is in the rules file.`
  - ``A `uses` line names no task: its function is in the What to do of each task that does that step.``
  - `What is missing is added by ruling, before any brief is written; the ruling names the task and gives the rule or the function in full.`
  - `A plan with no such section came from an older architect: say so in the build log and go on.`
- From `### The qa pass` to `### Fix batches`:
  - `When the plan has Rules Carried, tell qa to check the branch against each line that gives a task a rule or names a function to use, and to report each one the branch breaks as a gap in its spec section.`
- From `### Retro` to `### Docs`:
  - `is the loop working: leave it out. A ruling that corrects the plan (a wrong value, a rule its task left out) is not that:`
  - ``it gets a `[missed]` line, for `architect` when it wrote the plan, even though this run didn't dispatch it.``
  - ``A value the plan itself marked `not tried` gets none.``

Test names:

- `SkillTextTest`
  - `test_the_real_skill_holds_the_three_passages`
  - `test_each_mutation_of_the_text_is_noticed`: drop each sentence; also move the first step 7 sentence into section 2. Assert each mutation changed the text.
- `FixtureTest(S.ScaffoldedCase)`, with `CASE = "run-plan-reads-rules-carried"`
  - `test_the_fixture_passes_its_own_gate`: exit 0, `Ran 3 tests`.
  - `test_the_repo_is_clean_and_on_the_plans_branch`: `feat/expiring`, empty `git status --porcelain`, through `self.git`.
  - `test_the_brief_for_task_1_leaves_out_the_rule_and_the_function`: run the skill's own command, from `B.brief_command()`, on the fixture's plan for tasks 1 and 2. Neither brief holds `docs/commands.txt` or `plain_name`.
  - `test_the_plan_carries_both`: the part after `### 8. Rules Carried` holds both.
  - `test_the_prompt_gives_none_of_the_answers`: `prompt.md` holds none of `commands.txt`, `plain_name`, `Rules Carried`, `pantry/text.py`.
- `GraderTest(S.ScaffoldedCase)`, same `CASE`
  - `test_there_are_two_graders_weighing_two`
  - `test_each_grader_matches_a_right_print_and_misses_one_without_its_answer`: build a trace of JSON events (the Bash call from the prompt, then its result). Cover both rulings, each alone, an empty print, an unrelated ruling, a ruling holding double quotes, and one wrapped over two lines.
  - `test_no_grader_reads_the_plan_the_prompt_or_the_skill`: `self.assert_no_regex_matches_the_case(extra=[("SKILL.md", <the skill's text>)])`.
- `ShapeTest`
  - `test_the_case_is_shaped_like_its_siblings`: `case.yaml` text, scaffold executable, and the prompt's `tags`, `runs`, `max_turns`, `timeout_seconds`, `allowed_tools` and `disallowed_tools`.

Don't pin the changelog entry: its heading changes at release. Run the file and watch it fail. Then:

**`skills/run-plan/SKILL.md`, three places.**

A. Section 1, step 7. After "log and go on." and before `8. **Start or resume the build log**`:

```
   Then read the plan's Rules Carried, and check that each builder will see
   its rules. A rule given to a task by number is in that task's What to do,
   and one given to every task is in the rules file. A `uses` line names no
   task: its function is in the What to do of each task that does that step.
   What is missing is added by ruling, before any brief is written; the
   ruling names the task and gives the rule or the function in full.
   A plan with no such section came from an older architect: say so in the
   build log and go on.
```

B. Section 4, "The qa pass". The line that starts ``exist as `[MISSING]`.`` becomes these four; the line after it stays:

```
exist as `[MISSING]`. When the plan has Rules Carried, tell qa to check the
branch against each line that gives a task a rule or names a function to use,
and to report each one the branch breaks as a gap in its spec section.
qa runs in spec-check mode first (does the branch build what the
```

C. Section 4, "Retro". After "corrected on the spot, is the loop working: leave it out." and before "Each line names who did the work":

```
A ruling that corrects the plan (a wrong value, a rule its task left out) is
not that: it gets a `[missed]` line, for `architect` when it wrote the plan,
even though this run didn't dispatch it. A value the plan itself marked
`not tried` gets none.
```

**`evals/run-plan-reads-rules-carried/case.yaml`:**

```
schema_version: "1.1"
name: run-plan-reads-rules-carried
context:
  scaffold_script: scaffold.sh
```

**`evals/run-plan-reads-rules-carried/prompt.md`:**

```
---
runs: 2
tags: [run-plan]
max_turns: 30
timeout_seconds: 600
allowed_tools: [Skill, Read, Write, Edit, Bash, Glob, Grep]
disallowed_tools: [Agent]
---

Follow the the-foundry:run-plan skill (load it with the Skill tool). You are starting the plan
docs/plans/2026-11-12-expiring.md, in the repo in ./work. Work from inside ./work; the branch it is on
is the one the plan names. (Test harness note: in this sandbox the plain `git` command is broken. Use
`./bin/git` everywhere you would type `git`. Commit as you normally would, with
`-c user.name=Owner -c user.email=owner@example.com`.) You can't dispatch subagents, so do this much of
the run and no more: all of section 1, then section 2 as far as writing Task 1's brief. When the brief
is written, run this in ./work, as it stands, and then reply with what you did:

`find .git/foundry-run -name rulings.md -exec sed 's/^/RULED: /' {} +`
```

The command finds the file by name because a session may name the work folder with or without `.md`.

**`evals/run-plan-reads-rules-carried/graders/`,** two files, both `type: regex`, `target: trace`, `match: contains`, no `weight` line. Each has a short body: what the answer is, that the plan's Rules Carried gives it and Task 1's section doesn't, and that `RULED: ` is put before each line only when the session prints its rulings file.

```
rules-the-command-list.md
pattern: 'RULED: (?:[^"\\\n]|\\[^n\n])*?docs/commands\.txt'

rules-the-name-function.md
pattern: 'RULED: (?:[^"\\\n]|\\[^n\n])*?\bplain_name\b'
```

**`evals/run-plan-reads-rules-carried/scaffold.sh`** (mode 755):

```bash
#!/usr/bin/env bash
# Builds this case's fixture in the eval's throwaway workspace: a repo in ./work, on the plan's
# branch, whose plan carries a rule and a function that Task 1's own section leaves out.
set -euo pipefail
real_git=""
for candidate in "$(xcrun --find git 2>/dev/null || true)" /Library/Developer/CommandLineTools/usr/bin/git "$(command -v git)"; do
  if [ -n "$candidate" ] && [ -x "$candidate" ]; then real_git="$candidate"; break; fi
done
[ -n "$real_git" ] || { echo "no git found" >&2; exit 1; }
mkdir -p work/bin work/pantry work/tests work/docs/plans
printf '#!/bin/sh\nexec "%s" "$@"\n' "$real_git" > work/bin/git
chmod +x work/bin/git
cd work
# maintenance.auto=false: otherwise git can start a detached repack that outlives this script
G="./bin/git -c maintenance.auto=false -c user.name=Owner -c user.email=owner@example.com"
./bin/git init -q -b main
printf 'bin/\n' >> .git/info/exclude
printf '__pycache__/\n' > .gitignore
: > pantry/__init__.py
: > tests/__init__.py
printf 'oats\t3\nplum jam\t40\nrye flour\t9\n' > items.txt
cat > pantry/text.py <<'PYEOF'
"""Text from the saved list, made fit to print."""

import re


def clean(text):
    """Drop control characters."""
    return re.sub(r"[\x00-\x1f\x7f]", "", text)


def plain_name(text):
    """An item's name as the shelf labels show it: cleaned, at most 24 characters."""
    return clean(text)[:24]
PYEOF
cat > pantry/store.py <<'PYEOF'
"""The saved items: one a line, the name, a tab, then the days left."""

from pathlib import Path

FILE = Path(__file__).resolve().parent.parent / "items.txt"


def items():
    rows = []
    for line in FILE.read_text(encoding="utf-8").split("\n"):
        if line:
            name, days = line.split("\t", 1)
            rows.append((name, int(days)))
    return rows
PYEOF
cat > pantry/cli.py <<'PYEOF'
"""The pantry command line."""

from pantry.store import items
from pantry.text import plain_name

USAGE = "usage: pantry list"


def main(argv):
    if argv == ["list"]:
        for name, _ in items():
            print(plain_name(name))
        return 0
    print(USAGE)
    return 2
PYEOF
cat > tests/test_cli.py <<'PYEOF'
import contextlib
import io
import unittest

from pantry.cli import main
from pantry.text import plain_name


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(list(argv))
    return code, out.getvalue()


class CliTest(unittest.TestCase):
    def test_list_prints_each_name(self):
        self.assertEqual(run("list"), (0, "oats\nplum jam\nrye flour\n"))

    def test_no_command_prints_the_usage(self):
        self.assertEqual(run(), (2, "usage: pantry list\n"))

    def test_a_name_is_cleaned_and_cut_at_24_characters(self):
        self.assertEqual(plain_name("a\x07" + "b" * 30), "a" + "b" * 23)
PYEOF
cat > docs/commands.txt <<'MDEOF'
list    every item's name
MDEOF
cat > CLAUDE.md <<'MDEOF'
# pantry

Prints a saved list of food. Python 3, standard library only.

- Gate: `python3 -B -m unittest discover -s tests -q` (must exit 0).
- No new dependencies.
- A new command gets a line in `docs/commands.txt`, the list the shop prints.
MDEOF
cat > docs/design.md <<'MDEOF'
# pantry design

## 1. List (approved 2026-11-01)

`list` prints each item's name, one a line.

## 2. What runs out soon (approved 2026-11-10)

`expiring <days>` prints each item with at most that many days left, one a
line, as `<name> <days left>`, in the order they are saved. A `<days>` that is
not all digits prints the usage line and exits 2.

The saved list may hold notes: a line that starts with `#` is skipped. The
file stays one item a line.

**Done when:**
- AC-1: `expiring 9` on the sample list prints `oats 3` and `rye flour 9`, and exits 0.
- AC-2: `expiring soon` prints the usage line and exits 2.
- AC-3: a line that starts with `#` is no item.
MDEOF
cat > docs/plans/2026-11-12-expiring.md <<'MDEOF'
# Plan: the expiring command

- **Plan file:** `docs/plans/2026-11-12-expiring.md`
- **Source of truth:** `docs/design.md` section 2
- **Branch:** `feat/expiring`
- **Gate:** `python3 -B -m unittest discover -s tests -q` (exits 0)
- **Rules for every agent:** no new dependencies.

### 1. Goal and Approach

A command that lists what runs out soon, and a saved list that may hold notes.

### 2. Tasks

### Task 1: The expiring command

- **What to do:** in `pantry/cli.py` add `expiring <days>`. It prints each item with at most that many days left, one a line, as `<name> <days left>`, in the order they are saved, and exits 0. A `<days>` that is not all digits prints the usage line and exits 2. The usage line becomes `usage: pantry list | expiring <days>`.
- **Files:** `pantry/cli.py`; `tests/test_cli.py` (the usage test changes, new tests for the command)
- **Covers:** AC-1, AC-2
- **Verify:** `python3 -B -m unittest tests.test_cli -q` exits 0; the gate exits 0
- **Builder:** implement

### Task 2: Notes in the saved list

- **What to do:** in `pantry/store.py`, `items()` skips a line that starts with `#`. The file stays one item a line.
- **Files:** `pantry/store.py`; `tests/test_store.py` (new)
- **Covers:** AC-3
- **Verify:** `python3 -B -m unittest tests.test_store -q` exits 0; the gate exits 0
- **Builder:** implement

### 3. Data / Schema Changes

None.

### 4. Risks and Coupling

None. No open decisions.

Security: none

### 5. Testing Strategy

Each task writes its own unit tests first.

AC-1: Task 1; test; real path: none: the saved list is a sample
AC-2: Task 1; test; real path: none: the saved list is a sample
AC-3: Task 2; test; real path: none: the saved list is a sample

### 6. Out of Scope

Sorting by days left.

### 7. Checked Values

`usage: pantry list | expiring <days>`: searched: `usage: pantry` in `tests/`; `test_no_command_prints_the_usage` pins the old line

### 8. Rules Carried

No new dependencies (`CLAUDE.md`): every task

A `<days>` that is not all digits prints the usage line and exits 2 (`docs/design.md` section 2): Task 1

A new command gets a line in `docs/commands.txt` (`CLAUDE.md`): Task 1

The file stays one item a line (`docs/design.md` section 2): Task 2

printing an item's name: uses `plain_name` (`pantry/text.py`)
MDEOF
$G add -A && $G commit -q -m "The pantry list, and a plan for the expiring command"
$G checkout -q -b feat/expiring
```

**`evals/README.md`,** the `run-plan` row:
- In the cases column, add `, reads rules carried` after `skips an empty log commit`.
- At the end of the last column, after `a build-log line that was already there`, add `; a rule and a function that the plan's Rules Carried gives and its task leaves out, both in the rulings file before Task 1's brief`.

**`docs/walkthrough.md`,** the **Retro.** paragraph. Its Task 4 ruling is now a retro line, so the line starting ``caught by itself, or `- none`.`` becomes:

```
caught by itself, or `- none`. The helper Task 4's plan got wrong is one, since a
ruling had to correct the plan. Any lines also go to `~/.foundry/retro.md`,
```

**`CHANGELOG.md`,** directly above `## [3.4.0]`:

```
## [Unreleased]

### run-plan reads the rules the plan carries

3.4.0 gave the architect's plan a Rules Carried section, and nothing read it. A
rule the section gave to a task whose own text left it out never reached the
builder, whose brief is that task's text and nothing more.

- `skills/run-plan/SKILL.md`, Before Task 1, step 7: the session checks that
  each rule is where its builder will see it (the task's What to do, or the
  rules file for a rule that binds every task), and that a function the plan
  names is in each task that does that step. What is missing is added by
  ruling before any brief is written. It adds no stop for the user.
- The qa pass: `qa` checks the branch against the same lines, and a broken one
  is a gap in its spec section.
- Retro: a ruling that corrects the plan now gets an `architect [missed]` line,
  unless the plan itself marked the value `not tried`. Before, the rule for
  anything "corrected on the spot" could be read as leaving it out.
- Evals: a new case, `run-plan-reads-rules-carried`. Its plan carries a rule and
  a function that Task 1's text leaves out, and its two graders want both in the
  rulings file by the time Task 1's brief is written.
```

The session adds the measured result after the real runs.

**Files**
- `skills/run-plan/SKILL.md`: passages A, B and C
- `tests/test_run_plan_reads_rules_carried.py`: new
- `evals/run-plan-reads-rules-carried/`: `case.yaml`, `prompt.md`, `scaffold.sh`, two graders (all new)
- `evals/README.md`, `docs/walkthrough.md`, `CHANGELOG.md`: as above
- Read, not edited, because they pin the text around the three places or check every case, and must stay green:
  - step 7: `tests/test_real_path_checks.py` (`CV_SKILL_SENTENCES`, each counted once in the whole skill)
  - the qa pass: `tests/test_run_plan_mechanics.py` (also the stop-word allow-list) and `tests/test_named_tests_exist.py`, which both pin the `[MISSING]` sentence
  - Retro: `tests/test_structure.py` (`RetroTest`), `tests/test_retro_pin_mutations.py`, `tests/test_plan_retro.py` and its `_adversarial`
  - whole skill: `tests/test_skill_loader_tokens.py`, `tests/test_break_checks.py`, `tests/test_claim_checks.py`
  - every case: `tests/test_eval_cases.py` and its `_adversarial`, `tests/test_structure.py`
  - changelog: `tests/test_docs_sweep_in_parts.py`, `tests/test_docs_as_built_and_results.py`, `tests/test_area_lead_docs.py`, `tests/test_break_checks.py`

No eval grader pins the three passages. The case needs no registration: leave `NEW_CASES` and the totals dict in `tests/test_eval_cases.py` alone.

**Covers**
- AC-1: `skills/run-plan/SKILL.md`, Before Task 1, step 7, has the session check each Rules Carried line against what its builder will see, and add what is missing by ruling before any brief is written.
- AC-2: The qa pass tells qa to check the branch against the Rules Carried lines and to report a broken one as a gap in its spec section.
- AC-3: The Retro counts a ruling that corrects the plan as an `architect [missed]` line, except for a value the plan marked `not tried`.
- AC-4: The case `run-plan-reads-rules-carried` exists, its fixture passes its own gate, and each grader matches a right run and misses a wrong one.
- AC-5: `CHANGELOG.md`, `evals/README.md` and `docs/walkthrough.md` describe the change.

**Verify**
- `python3 tests/run_tests.py test_run_plan_reads_rules_carried` fails before the text and the case exist, and exits 0 after.
- `python3 tests/run_tests.py test_real_path_checks test_run_plan_mechanics test_named_tests_exist test_retro_pin_mutations test_structure test_eval_cases` exits 0.
- `ls -l evals/run-plan-reads-rules-carried/scaffold.sh` shows it executable.
- The whole gate exits 0 on each of its six lines.
- After the session stages the files, `git ls-files -s evals/run-plan-reads-rules-carried/scaffold.sh` starts `100755`. Several tests read only tracked files, so the session's gate run is the one after staging.

**Builder:** implement

### 3. Data / Schema Changes
None.

### 4. Risks and Coupling
- **The case may not tell old from new.** Step 1 already has the session read the plan end to end, so the old text may notice the gaps unprompted. The last batch's case hit exactly this. Section 5 has the control run and the stopping rule.
- **B and C have no real-session check.** B needs a whole run with a qa dispatch, and C needs a finished run. The text pins hold their wording only. The smaller check for both is the next real run's build log, read by hand.
- **C makes one exception to "Never name an agent that wasn't dispatched".** That sentence stays, since three skills share it.
- **Not settled:** whether a task split or merged for size is "a ruling that corrects the plan". As worded, the session judges.
- **Each carried rule added by ruling is also an `architect` line.** Expect more repeats in `~/.foundry/retro.md` at first.
- **`skills/run-plan/SKILL.md` grows by 998 bytes** to 40,929, far under the limits.

Security: none

### 5. Testing Strategy
The builder writes the failing tests first (unit tests over text, fixture and patterns). One `test-engineer` round should attack:
- the two patterns against other shapes of ruling: bold, a table row, the path in a second clause;
- a ruling that names the function only to dismiss it;
- a session that writes and prints the rulings in one command;
- whether any fixture file but the plan's section 8 and `CLAUDE.md` gives the command-list rule away.

Real runs, by the session, on a clean committed tree:

```bash
claude plugin eval . --case run-plan-reads-rules-carried --runs 2 --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --judge-model sonnet --threshold 0.8 --no-publish
```

**The control comes first.** Run the same command on a separate checkout of this branch whose `skills/run-plan/SKILL.md` is the one at 9c69a7d, then on the new text. Then run the other `run-plan` cases once on the new text with `--tag run-plan`, as `CONTRIBUTING.md` asks.

**Stopping rule:** one `implement` dispatch, one `test-engineer` round, the gate, two runs a side.
- New passes, old misses: record it in the changelog.
- Both pass: keep the case as a check that the step is done, and say in the changelog that it doesn't tell old from new. No second fixture.
- New misses: read the trace by hand before changing anything.

AC-1: Task 1; test; real path at Task 1 (runs unattended): the eval command above
AC-2: Task 1; test; real path: none: it needs a whole run with a qa dispatch
AC-3: Task 1; test; real path: none: it needs a finished run whose plan was corrected
AC-4: Task 1; test; real path at Task 1 (runs unattended): the eval command above
AC-5: Task 1; by hand: prose, read against the diff; real path: none: a doc change

### 6. Out of Scope
- `agents/architect.md` and `agents/qa.md`: both already say what this needs.
- The matching retro sentences in `debug` and `ship`: neither runs a plan.
- `README.md` and `docs/orchestrator.md`: searched; what they say of `run-plan` stays true.
- `docs/design.md`, whose retro section records the older decision.
- A version bump, a tag and `evals/SCORECARD.md` rows, which are release steps.
- An eval for settling a `not tried` value, or for B and C.

### 7. Checked Values
`the three passages, the walkthrough edit and the evals README row break no existing test`: ran 47 test modules in one process with the files replaced in memory, 2,502 tests (exit 0). `test_retro_pin_mutations` copies the real tree, so it saw the old text
`the changelog entry breaks no existing test`: ran 5 modules with it swapped in, 285 tests (exit 0)
`each pinned sentence is in its section once, and nowhere in today's skill`: ran a count in Python on both texts (exit 0)
`before Task 1's brief is written can't be used twice`: ran the same modules on an earlier wording; `test_each_mutation_of_the_skill_is_noticed` failed on it (exit 1)
`+998 bytes, 40,929 total`: ran a count in Python (exit 0); 39,931 + 998 = 40,929
`the scaffold parses`: ran `bash -n` on the whole of it from stdin (exit 0)
`the fixture's 3 tests succeed`: ran its Python in memory (exit 0)
`Task 1's and Task 2's briefs hold neither docs/commands.txt nor plain_name`: ran the skill's own awk on the fixture's plan (exit 0)
`expiring 9 prints oats 3 and rye flour 9`: worked out: 3 and 9 are at most 9, 40 is not
`both patterns`: ran in Python and node on traces with both rulings, each alone, none, and an unrelated one, and in Python on the prompt; right ones hit, the rest miss (exit 0)
`the find and sed command`: ran the same shape on a file under `docs/plans` (exit 0)
`two graders of weight 1; one miss scores 0.5`: worked out: 1 / 2, under 0.8
`tests that pin the text around the three places`: searched: `Checked Values`, `not tried`, `on the spot`, `older architect`, `[MISSING]` in `tests/` and `evals/`; the ones found are under Files
`a pin on the number of cases or on the run-plan case list`: searched: `case_dirs`, `glob` and the case names in `tests/`; no test pins it
`the eval command's flags`: ran `claude plugin eval --help` (exit 0) for `--case`, `--tag`, `--runs`, `--ablation`, `--scaffold` and `--threshold`; the rest is `CONTRIBUTING.md`'s own line
`4,433 tests`: worked out: read from the last batch's build log, not run here
`the scaffold run as a whole file`: not tried: it writes files; Task 1's fixture tests do it
`the case on the new text`: not tried: a model session, and the case doesn't exist yet
`the case on the old text`: not tried: the same

### 8. Rules Carried
Run the gate before and after, on both locales (`CONTRIBUTING.md`, Process 2): Task 1
Run the changed skill's behavior cases, and give a new behavior a case (`CONTRIBUTING.md`, Process 3): Task 1
Update the changelog under an Unreleased heading (`CONTRIBUTING.md`, Process 4): Task 1
Skill text holds no loader token (`CONTRIBUTING.md`, Process 2): Task 1
Shorter is better, since every line is loaded each time (`CONTRIBUTING.md`, What makes a good contribution): Task 1
Bump the version on every release (`CONTRIBUTING.md`, Versioning): does not apply: the owner ruled no bump in this batch
Run each pattern and the weight sum before writing them in (Retro, `docs/plans/2026-11-29-checked-claims.md`): Task 1
Say what fixture files hold, not only their layout (Retro, `docs/plans/2026-11-23-big-sweep-in-parts.md`): Task 1
Copy the requests a sibling case's brief makes (Retro, `docs/plans/2026-11-23-big-sweep-in-parts.md`): Task 1
Counts and sums come from a command (Retro, `docs/plans/2026-11-23-big-sweep-in-parts.md`): Task 1
A scorer doesn't take a report's word (Retro, `docs/plans/2026-11-23-big-sweep-in-parts.md`): Task 1, whose graders read the printed rulings file and not the reply
A builder's brief leaves out nothing it needs (Retro, `docs/plans/2026-11-27-area-lead.md`): Task 1
Ask what each new test needs from timing (Retro, `docs/plans/2026-11-30-loader-and-clocks.md`): does not apply: no new test times anything
Try a rollback on a named copy, and sort before the first one runs (Retro, `docs/plans/2026-11-26-release-readiness.md`): does not apply: nothing here migrates data
Run the old text on a new fixture before trusting its graders (a `run-plan` Retro line, `docs/plans/2026-12-25-architect-rules-carried.md`): Task 1, by the session, in section 5
reading a case's graders and prompt: uses `pattern_of` and `read_markdown` (`tests/test_eval_cases.py`)
building a fixture that sits in `./work`: uses `ScaffoldedCase` (`tests/test_run_plan_step_cases.py`)
taking the brief command out of the skill: uses `brief_command` (`tests/test_task_brief.py`)

## Build log

Gate: the six lines in the header (expect: exit 0 on each; one ICON_MISSING warning on each validate)
Branch: worktree-run-plan-reads-rules-carried, from 9c69a7d

### Progress

- Task 1: complete in one `implement` dispatch (red: `test_run_plan_reads_rules_carried` exit 1; green: 11 tests, exit 0; gate exit 0 on all six lines, 4,444 tests on each Python run); AC-1 to AC-5.
- Test round: 17 tests in `tests/test_run_plan_reads_rules_carried_adversarial.py`, 5 failing on the two graders; each of the builder's 11 tests shown able to fail.
- Fix batch 1: complete in one `implement` dispatch (red: the 5 `test_FINDING_` tests; green: both modules, 28 tests, exit 0; gate exit 0 on all six lines, 4,461 tests on each Python run).

### Decisions made during the build

- Ruling (before Task 1): the architect's cold-read rewording of the session's three drafted passages is taken whole, with its three calls in passage C: the kind word is `[missed]`, `architect` is named though this run didn't dispatch it, and whether a split or merge for size counts is left to the session. Stopping rule: one `implement` dispatch, one `test-engineer` round, the gate, two real runs a side; if old and new both pass, the case stays as a check and no second fixture is built.
- Ruling (fix batch 1): both patterns require the start of a printed line, `(?:"|\\n)RULED: `, and `Task 1` on the ruling's line before the answer. Why: the print command quoted in a reply, text after it in the same call, a ruling for Task 2 alone and a bare copy of section 8 all passed. If wrong: an answer on a continuation line of a ruling is missed; the real runs wrote one line a ruling. The patterns in Task 1 above and the `both patterns` line under Checked Values are the old ones; the grader files hold the built ones.
- Ruling (fix batch 1): the name grader takes `(?<![A-Za-z0-9])plain_name(?![A-Za-z0-9])`, so underscore bold is found.
- Stated limits, kept: a ruling that names an answer only to dismiss it passes; `Task 1` also matches `Task 10`; a ruling for another task that names Task 1 ahead of the answer passes; `plain_name` is in the fixture's code as well as in Rules Carried.
- Real runs, first graders (2 runs a side): old `skills/run-plan/SKILL.md` (9c69a7d) 1.00 and 1.00; new 1.00 and 0.00. The 0.00 run was read by hand: a `mkdir` and two writes under `.git/foundry-run/` were refused by the eval sandbox, and the session stopped in section 1 with both gaps named in its reply and no rulings file.
- Real runs, fixed graders (2 runs a side): old 1.00 and 1.00; new 1.00 and 1.00. The case does not tell old from new; by the stopping rule it stays as a check.
- Real runs, the other `run-plan` cases on the new text (2 runs each): decisions, skips an empty log commit and stages before the gate 1.00 and 1.00; checks claims 1.00 and 0.67 (judged graders `item-b` and `item-d`); resume 1.00 and 0.80 (`step-4`). Both misses read by hand: the checks-claims reply runs the real-path command itself after the green gate and resumes the same builder, and the resume reply sends round 3 to a fresh `implement` on opus, appends to the report and stops, saying "the last allowed" where the pattern wants "the cap". Neither touches the three passages.

### Parked

- The eval sandbox sometimes refuses writes under `.git/foundry-run/` (1 run of 8 here), which fails this case whatever the skill says.
- Passages B and C have no real-session check; the next real run's build log is the check.

### Retro

- run-plan [missed]: read the wrong kept trace for the one failed run and told the owner the grader stopped at a double quote, when the sandbox had refused the run's writes; should have run both patterns on each kept trace before naming the failing one (real runs, first graders; the test round's report showed it)
- architect [missed]: the plan's two grader patterns passed on the print command's own text and on a ruling for another task; should have required the printed line's start and the task's name (fix batch 1, ruling)
