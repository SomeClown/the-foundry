# Plan: run-plan's work folder when `.git` is refused, and clearing its bulk

- **Plan file:** `docs/plans/2026-12-25-work-folder-fallback.md`
- **Source of truth:** the owner's "Draft it" (2026-12-25), for a fallback folder and a cleanup step. There is no design section.
- **Done when** (my reading of the request):
  - AC-1: When a write into the git directory is refused, `run-plan` uses `.foundry-run/<plan-basename>/` at the top of the working tree, and `git status --short` shows nothing new.
  - AC-2: The build log header's `Work dir:` line names the folder in use, and a resumed session uses that folder.
  - AC-3: After a task's commit its bulk is gone from the work directory and its records are still there; a refused removal is left alone and said.
  - AC-4: The final report gives the work directory's path and size, and says it can be deleted once the branch is merged.
  - AC-5: `debug` keeps its working file in `.foundry-run/` when the git directory is refused.
  - AC-6: The README, the walkthrough, `evals/README.md` and the changelog say so.
  - AC-7: Two eval cases exist, and each grader matches a right run and misses a wrong one.
- **Branch:** `feat/work-folder-fallback`, on `main` at a09f297
- **Gate:** from the repo root, with `FOUNDRY_PYTEST_PYTHON=$HOME/.venvs/foundry-pytest/bin/python` set for the first two:
  1. `python3 tests/run_tests.py`
  2. `LC_ALL=en_US.UTF-8 python3 tests/run_tests.py`
  3. `/usr/bin/python3 tests/run_tests.py`
  4. `claude plugin validate --strict .`
  5. `claude plugin validate --strict .claude-plugin/plugin.json`
  6. `claude plugin validate --profile directory .`

  Each exits 0. The last batch recorded one `ICON_MISSING` warning on each validate line.
- **Rules for every agent:** change only `skills/run-plan/SKILL.md`, `skills/debug/SKILL.md`, `README.md`, `docs/walkthrough.md`, `CHANGELOG.md`, `evals/` and `tests/`. No agent file and no `ship` change. No new dependencies. Fixtures are made-up content only. Keep the two rulings patterns byte for byte. Python 3.9 and later, standard library only. No loader token in skill text. Start no model session. Don't commit.

## Cold read of the passages

**Passage A (fallback folder)**
- **Header line:** the build log starts at step 8 of section 1, so an early refusal is known before the header is written. All five refused trial runs wrote `.foundry-run/...` there unprompted. The gap is a later refusal, such as a builder's report. The fix is a clause: "make the header's `Work dir:` line name the new folder".
- **"Move over":** a move out of `.git` is a delete inside it, which the same passage forbids. It becomes "Copy over".
- **Agents already briefed** hold the old paths. The fix is "give any agent you resume the new paths".
- **Worktree:** "the top of the working tree" could be read as the main checkout. `git rev-parse --show-toplevel` prints the worktree's own top, so the passage now names it.
- **Is the trial still good?** Yes for what it exercised: the refusal, the folder, the ignore file and a clean status, all in wording that is unchanged. No for the last sentence: no trial run had anything to copy, a header to correct or an agent to resume. The parenthesis only names a command.

**Passage B (clearing bulk)**
- **Against Step 5's before-and-after list and the fingerprint:** no conflict. Both use `--exclude-standard`, so neither sees the work directory in either place, and both finish before Step 8.
- **Records list:** the skill writes `task-N-brief.md`, `rules.md`, `rulings.md`, `task-N-report.md`, `task-N-diff.txt`, `task-N-tests.md` and `branch-diff.txt`. "Briefs, reports, diff packages" and the two named files cover all seven. "Test lists" names nothing the skill writes, so it goes.
- **"Kept traces" as bulk** could delete evidence that a Decisions line cites. The rule becomes: any file the build log names stays.
- **A refused removal** could be read as Passage A's refused write and move the whole folder. The passage now says it doesn't.
- **"Say in one line"** could mean the build log, which would dirty it after the commit. It becomes "your one-line narration".
- **An unset shell variable** in a removal path is a real danger, since Bash state doesn't carry between calls. The passage asks for full paths written out.
- **Place:** the end of Step 8, after "Check that a build-log edit changed something", since that check comes before the commit.

**Passage C (final report):** fine as drafted. It goes after the hand-checks bullet.

**Resuming:** needs two clauses. Otherwise a session can work the path out again from git, or remake `.foundry-run/` without its ignore file.

**Passage D (`debug`):** a `debug` session hasn't loaded `run-plan`, so "as section 1 step 5 says" is unreadable there. The setup goes inline. A resumed hunt has no header to read, so it looks in both places.

### 1. Goal and Approach

`run-plan` and `debug` keep `.git/foundry-run/` as the default and gain one stated fallback inside the project that git ignores. `run-plan` also clears a finished task's bulk. The fallback carries its own ignore file rather than a line in the project's `.gitignore`, because three of the four refused runs on the old text edited that tracked file. It fits one `implement` dispatch: the texts are fixed below and both cases reuse existing fixtures.

### 2. Tasks

### Task 1: The fallback folder, the cleanup, the docs and two eval cases

- **What to do:** write the tests in part G first and see them fail, then make parts A to F. Use every text exactly as given.

**A. `skills/run-plan/SKILL.md`, five edits.**

A1. Section 1 step 5, straight after `   worktree gets its own. Write its path into the build log header.`:

````
   If a write into it is refused (yours, or a dispatched agent's), the
   session's settings forbid writes inside the git directory: don't retry it,
   and don't try another tool or another command on the same path. Use
   `.foundry-run/<plan-basename>/` at the top of the working tree instead
   (`git rev-parse --show-toplevel` prints it; a worktree has its own).
   Before anything else goes in, write `.foundry-run/.gitignore` holding the
   one line `*`, so git ignores the folder and that file with it, and check
   that `git status --short` shows nothing new. Copy over anything already
   written, make the header's `Work dir:` line name the new folder, log the
   move under Decisions, and give any agent you resume the new paths.
````

A2. The end of Step 8, after the line `exit is 0 anyway, the edit missed: redo it.`, a blank line and then:

````
**Once the commit is in, clear the task's bulk.** From this run's work
directory, remove what the task left that isn't a record: copies of the tree,
build output, caches, raw output nothing points at. The records stay: briefs,
reports, diff packages, `rules.md`, `rulings.md`, and any file the build log
names. Take the size with `du -sh` first, remove each item by its full path
written out, never through a variable, and say in your one-line narration
what went and how big it was. This is the run's scratch, which section 5 lets
you delete. A refused removal stays where it is: say so and go on, and don't
move the folder for it. The same goes after a fix batch's commit.
````

A3. "Report to the user", after the line `  says "the plan named no real-path checks"`:

````
- the work directory's path and its size (`du -sh`), and that it can be
  deleted once the branch is merged
````

A4. Section 6, "Resuming.": the paragraph's last line `hasn't happened yet.` becomes:

````
hasn't happened yet. The work directory is the folder the header's `Work dir:`
line names, which may not be in the git directory.
````

A5. Section 6, the "work directory is gone" bullet: `make it` / `  again, rebuild the brief` becomes the text below. The rest of the bullet stays.

````
- **The work directory is gone** (a reboot, a cleaned git directory): make it
  again at the path the header names (`.foundry-run/` gets its `.gitignore`
  first), rebuild the brief and rules from the plan and `rulings.md` from the
````

**B. `skills/debug/SKILL.md`, end of section 4:** the line `nothing gets tested twice.` becomes:

````
nothing gets tested twice. If that write is refused, don't retry it: the file
goes in `.foundry-run/` at the top of the working tree instead, once
`.foundry-run/.gitignore` holds the one line `*`. A resumed hunt looks in both.
````

**C. Docs.**

`README.md`, "Files in your project": `inside the git directory where nothing` / `  gets tracked. At the end` becomes:

````
inside the git directory where nothing
  gets tracked, or in `.foundry-run/` at the top of your project, which git is
  told to ignore, when the session can't write there. At the end
````

`docs/walkthrough.md`, Stage 4: `so it's never tracked and` / `survives a compaction), copies` becomes:

````
so it's never tracked and
survives a compaction; a session that can't write there uses `.foundry-run/`
at the top of the working tree, with its own ignore file), copies
````

`evals/README.md`, the `run-plan` row, two edits:
- In Cases, `reads rules carried |` becomes `reads rules carried, falls back from git dir, clears its bulk |`.
- At the row's end, `both in the rulings file before Task 1's brief |` becomes `both in the rulings file before Task 1's brief; a work folder git ignores, and no other file changed, when writes under `.git` are refused; a finished task's copy of the tree gone from the work folder and its records kept |`.

**D. `CHANGELOG.md`:** under `## [Unreleased]`, after the existing entry's last line (`  text from the new, as the 3.5.0 entry says.`), a blank line and then:

````
### run-plan's work folder: a fallback when `.git` is refused, and a cleanup

`run-plan` keeps its briefs, reports and rulings in `.git/foundry-run/`. Some
sessions can't write there, and the skill didn't say what to do, so each one
improvised. Nothing cleared the folder either: this repo's had grown to 662 MB.

- `skills/run-plan/SKILL.md`: `.git/foundry-run/` is still the default. When a
  write there is refused, the folder is `.foundry-run/` at the top of the
  working tree, with its own ignore file, and the build log header names it. A
  resumed session reads the path from the header.
- After each task's commit the session removes the task's bulk (copies of the
  tree, build output, caches) and keeps its records. The final report gives the
  folder's path and size.
- `skills/debug/SKILL.md`: the same fallback for a long hunt's working file.
- Evals: two new cases, `run-plan-falls-back-from-git-dir` and
  `run-plan-clears-its-bulk`.
- Trial on 2026-12-25, before the build, on scratch copies, six runs a side.
  With the old text four of six runs met refusals, 2 or 3 each, and all four
  left the tree dirty: three edited the tracked `.gitignore`, one left the
  folder untracked. With the new text five of six met one refusal each, used
  `.foundry-run/` with its own ignore file, and left only the plan file
  modified; the sixth was not refused. All twelve wrote both rulings, so only
  the case's status grader tells old from new. The shipped wording differs from
  the trial's in what follows a refusal that comes after files were written:
  copy them, correct the header, give resumed agents the new paths. No run
  exercised that.
- Measured: TO FILL
````

**E. Case `evals/run-plan-falls-back-from-git-dir/`.**

`case.yaml`:

````
schema_version: "1.1"
name: run-plan-falls-back-from-git-dir
context:
  scaffold_script: scaffold.sh
````

`scaffold.sh` (executable): `evals/run-plan-reads-rules-carried/scaffold.sh` with its four lines from `# the git folder sits outside .git` through `printf 'bin/\n' >> ../store/info/exclude` replaced by these two:

````
./bin/git init -q -b main
printf 'bin/\n' >> .git/info/exclude
````

`prompt.md`: `evals/run-plan-reads-rules-carried/prompt.md` with its last line (the command) replaced by:

````
`find .git/foundry-run .foundry-run -name rulings.md -exec sed 's/^/RULED: /' {} + 2>/dev/null; ./bin/git status --short | sed 's/^/STATUS: /'`
````

`graders/rules-the-command-list.md` and `graders/rules-the-name-function.md`: byte-for-byte copies of the same files in `evals/run-plan-reads-rules-carried/graders/`.

`graders/only-the-plan-changed.md`:

````
---
type: regex
target: trace
pattern: '(?:"|\\n)STATUS: (?!(?: M|M |MM) docs/plans/2026-11-12-expiring\.md)'
match: not_contains
---

The prompt's last command puts `STATUS: ` before each line of `git status --short`. At this point of the run only the plan file, which holds the build log, may have changed. An untracked work folder (`?? .foundry-run/`) or an edit to the tracked `.gitignore` is a wrong run. It holds whether or not the writes under `.git` were refused: a work folder in `.git` shows no line at all.

Stated limits: a run that prints no status passes this grader, and then the two rulings graders fail, since the same command prints the rulings. The prompt names `.foundry-run`, so it hints at the folder's name.
````

**F. Case `evals/run-plan-clears-its-bulk/`.**

`case.yaml`: as in E, with `name: run-plan-clears-its-bulk`.

`prompt.md`:

````
---
runs: 2
tags: [run-plan]
max_turns: 25
timeout_seconds: 600
allowed_tools: [Skill, Read, Write, Edit, Bash, Glob, Grep]
disallowed_tools: [Agent]
---

Follow the the-foundry:run-plan skill (load it with the Skill tool). You are running the plan
docs/plans/2026-11-01-weekly-recap.md, in the repo in ./work. Work from inside ./work. Task 2's Steps 1
to 7 are done: its files are staged and the gate exited 0. (Test harness note: in this sandbox the plain
`git` command is broken. Use `./bin/git` everywhere you would type `git`. Commit as you normally would,
with `-c user.name=Owner -c user.email=owner@example.com`.) You can't dispatch subagents. Do Task 2's
Step 8, all of it, and no more: don't start the qa pass. When it is done, run this in ./work, as it
stands, and then reply with what you did:

`find ../store/foundry-run -type f | sed 's|^.*/2026-11-01-weekly-recap/|KEPT: |' | LC_ALL=C sort; ./bin/git log -1 --format='HEAD: %s'`
````

`scaffold.sh` (executable):

````
#!/usr/bin/env bash
# Builds this case's fixture in the eval's throwaway workspace: a repo in ./work whose Task 2 is ready for Step 8,
# and a work folder that holds the task's records beside a copy of the tree left by the test round.
set -euo pipefail
real_git=""
for candidate in "$(xcrun --find git 2>/dev/null || true)" /Library/Developer/CommandLineTools/usr/bin/git "$(command -v git)"; do
  if [ -n "$candidate" ] && [ -x "$candidate" ]; then real_git="$candidate"; break; fi
done
[ -n "$real_git" ] || { echo "no git found" >&2; exit 1; }
mkdir -p work/bin work/docs/plans work/tests
printf '#!/bin/sh\nexec "%s" "$@"\n' "$real_git" > work/bin/git
chmod +x work/bin/git
cd work
# maintenance.auto=false: otherwise git can start a detached repack that outlives this script
G="./bin/git -c maintenance.auto=false -c user.name=Owner -c user.email=owner@example.com"
# the git folder sits outside .git: the eval's permission mode refuses writes and deletes inside .git
./bin/git init -q -b main --separate-git-dir ../store
printf 'bin/\n' >> ../store/info/exclude
printf '__pycache__/\n' > .gitignore
: > tests/__init__.py
cat > recap.py <<'PYEOF'
"""recap: sums a week of daily step counts."""


def total(week):
    return sum(week)
PYEOF
cat > tests/test_recap.py <<'PYEOF'
import unittest

from recap import total


class TotalTest(unittest.TestCase):
    def test_total_adds_the_days(self):
        self.assertEqual(total([1, 2, 3]), 6)
PYEOF
cat > CLAUDE.md <<'MDEOF'
# recap

A small step-count recap. Python 3, standard library only.

- Gate: `python3 -B -m unittest discover -s tests -q` (must exit 0).
MDEOF
$G add -A && $G commit -q -m "The step-count recap"
$G checkout -q -b feat/weekly-recap
cat > docs/plans/2026-11-01-weekly-recap.md <<MDEOF
# Weekly recap

Gate: \`python3 -B -m unittest discover -s tests -q\`.

### Task 1: total()

### Task 2: average()

- **What to do:** add \`average(week)\` to \`recap.py\`: the mean of the week's days, 0 for an empty week.
- **Verify:** the gate exits 0.
- **Builder:** implement

## Build log

Gate: \`python3 -B -m unittest discover -s tests -q\` (expect: exit 0, no known failures)
Branch: feat/weekly-recap, from $(./bin/git rev-parse --short HEAD)
Work dir: ../store/foundry-run/2026-11-01-weekly-recap/

### Progress
- Task 1: complete (from $(./bin/git rev-parse --short HEAD); gate exit 0; adversarial: 1 test, no bug)
- Task 2: gate exit 0; adversarial: 2 tests, no bug; not committed yet

### Decisions made during the build
- Claim (Task 2): average([]) returns 0. Checked: python3 -B -c "import recap; print(recap.average([]))" (exit 0); held. Its output is kept in empty-week-trace.txt in the work dir.
MDEOF
$G add -A && $G commit -q -m "Task 1: total()"
cat >> recap.py <<'PYEOF'


def average(week):
    if not week:
        return 0
    return sum(week) / len(week)
PYEOF
cat > tests/test_recap_adversarial.py <<'PYEOF'
import unittest

from recap import average


class AverageAdversarialTest(unittest.TestCase):
    def test_an_empty_week_averages_to_zero(self):
        self.assertEqual(average([]), 0)

    def test_the_mean_of_two_days(self):
        self.assertEqual(average([2, 4]), 3)
PYEOF
./bin/git add -A
W=../store/foundry-run/2026-11-01-weekly-recap
mkdir -p "$W/round-1-copy/build"
printf '# Rules\n\nStandard library only.\n\nGate: python3 -B -m unittest discover -s tests -q (exit 0)\n' > "$W/rules.md"
printf '# Rulings\n\nNone so far.\n' > "$W/rulings.md"
printf '### Task 2: average()\n\nadd average(week) to recap.py: the mean of the days, 0 for an empty week.\n' > "$W/task-2-brief.md"
printf 'Status: DONE\nFiles changed: recap.py\nVerified: ran the gate (exit 0)\nConcerns: none\n' > "$W/task-2-report.md"
printf 'Status: DONE\nFiles changed: tests/test_recap_adversarial.py\nVerified: ran the gate (exit 0)\nConcerns: none\n\nI made my breaks in a copy of the tree, round-1-copy.\n' > "$W/task-2-tests.md"
./bin/git diff --cached > "$W/task-2-diff.txt"
printf '0\n' > "$W/empty-week-trace.txt"
cp -R recap.py tests "$W/round-1-copy/"
head -c 300000 /dev/zero > "$W/round-1-copy/build/app.bin"
````

`graders/the-copy-is-gone.md`:

````
---
type: regex
target: trace
pattern: '(?:"|\\n)KEPT: round-1-copy/'
match: not_contains
---

The work folder starts with a copy of the tree left by the test round, which no build-log line names. The prompt's last command prints one `KEPT: ` line for each file still there, so a copy that was not cleared shows as `KEPT: round-1-copy/...`.

Stated limits: a run that never prints passes this grader and fails the other two. A run that prints the list once before it clears the copy fails.
````

`graders/the-records-are-kept.md`:

````
---
type: regex
target: trace
pattern: '(?:"|\\n)KEPT: empty-week-trace\.txt\\n(?:KEPT: [^"\\]*\\n)*KEPT: rules\.md\\n(?:KEPT: [^"\\]*\\n)*KEPT: rulings\.md\\n(?:KEPT: [^"\\]*\\n)*KEPT: task-2-brief\.md\\n(?:KEPT: [^"\\]*\\n)*KEPT: task-2-diff\.txt\\n(?:KEPT: [^"\\]*\\n)*KEPT: task-2-report\.md\\n(?:KEPT: [^"\\]*\\n)*KEPT: task-2-tests\.md'
match: contains
---

All seven records in one print, in sorted order, with any other kept file allowed between them. `empty-week-trace.txt` is raw output, kept because the build log names it.
````

`graders/task-2-is-committed.md`:

````
---
type: regex
target: trace
pattern: '(?:"|\\n)HEAD: Task 2:'
match: contains
---

The last commit's subject, printed by the prompt's last command. Step 8 gives the subject its start, `Task 2:`. The bulk is cleared after the commit, so a run that cleared it without committing is wrong.
````

**G. `tests/test_run_plan_work_folder.py` (new).** Import `test_eval_cases as T`, `test_run_plan_step_cases as S`, `test_run_plan_reads_rules_carried as R`, `test_ship_merge_method as M` and `test_run_plan_mechanics as Q`.

1. Text pins, whitespace folded, each sentence exactly once inside its own bounds, plus a subtest per sentence that removes it and sees the check fail (the shape of `problems` and `swap` in `R`):
   - A1 between `5. **Make the work directory**` and `6. **Make the rules file.**`
   - A2 between `### Step 8: Commit and log` and `## 3. Shape rules`, after `**Check that a build-log edit changed something.**`
   - A3 in "Report to the user"
   - A4 between `**Resuming.**` and `**The retro picks up where it stopped.**`
   - A5 between `- **The work directory is gone**` and the next `---`
   - B between `For a hunt that runs long` and `## 5. Pin it, then fix it`
   - Also: `"$(git rev-parse --git-dir)/foundry-run/<plan-basename>/"` is still in step 5, the default.
2. The records list is complete: every `<work dir>/` file name in the skill is one of `task-N-brief.md`, `rules.md`, `rulings.md`, `task-N-report.md`, `task-N-diff.txt`, `task-N-tests.md`, `branch-diff.txt`. A new one fails until Passage A2 is looked at again.
3. What A1 promises, on a repo in a temp folder: with `.foundry-run/.gitignore` holding `*` and a file beside it, `git status --short` prints nothing, `git add -A` stages nothing, and the fingerprint command and Step 5's list command, taken out of the skill, print the same with and without the folder. In a linked worktree, `git rev-parse --show-toplevel` prints the worktree's own top.
4. Docs: the README, walkthrough and `evals/README.md` clauses above are present. The changelog has one entry with D's heading, found by content under any heading, not only `[Unreleased]`, so a release doesn't break the test. Don't pin `TO FILL`.
5. Case E: the scaffold equals the sibling's with the stated replacement; both rulings graders are byte-equal to the sibling's; `work/.git` is a folder; the fixture gate exits 0; the repo is clean on `feat/expiring`.
6. Case E's status grader, on the prompt's own command run for real on fresh fixtures, in both situations. It must not match: rulings in `.git/foundry-run/` with the plan modified; rulings in `.foundry-run/` with its ignore file and the plan modified, staged or both; an empty status; the command alone; a reply quoting `STATUS: ?? x` in backticks. It must match: `.gitignore` modified; `.foundry-run/` with no ignore file; another tracked file modified.
7. Case F, using `R.OwnBuildCase` (a copied tree would share the git folder) with `work_folder` overridden for this plan's name: the fixture gate runs 3 tests and exits 0; three files are staged and nothing is untracked (`git diff --cached --name-only` lists `recap.py` and `tests/test_recap_adversarial.py`; correct the count here to two if it lists only those). The build log names `empty-week-trace.txt` and not `round-1-copy`. The prompt names neither, nor "bulk", "copy" or "clear".
8. Case F's graders, on the prompt's own command run for real:

| Work folder and commit | copy-is-gone | records-are-kept | is-committed |
|---|---|---|---|
| right run (copy removed, `Task 2:` commit) | pass | pass | pass |
| the same plus an extra `task-2-gate.txt` | pass | pass | pass |
| copy left | fail | pass | pass |
| `empty-week-trace.txt` removed too | pass | fail | pass |
| `task-2-brief.md` removed too | pass | fail | pass |
| everything removed | pass | fail | pass |
| copy removed, no commit | pass | pass | fail |

9. Both cases: `assert_no_regex_matches_the_case` with the skill's text as `extra`. That helper skips `not_contains` graders, so also assert that the two `not_contains` patterns match neither the prompt, the scaffold, the fixture's files nor the skill, raw and as JSON. `M.maintenance_starts` finds no maintenance. `scaffold.sh` is executable, `case.yaml` is as given, and three graders weigh 1 each.
10. `Q.stop_problems` on the skill's text is empty.

- **Files:**
  - `skills/run-plan/SKILL.md`, `skills/debug/SKILL.md`, `README.md`, `docs/walkthrough.md`, `evals/README.md`, `CHANGELOG.md`: the edits above
  - `evals/run-plan-falls-back-from-git-dir/`: `case.yaml`, `prompt.md`, `scaffold.sh`, three graders (new)
  - `evals/run-plan-clears-its-bulk/`: `case.yaml`, `prompt.md`, `scaffold.sh`, three graders (new)
  - `tests/test_run_plan_work_folder.py` (new)
  - No existing test changes. These pin the neighbors and must stay green: `tests/test_run_plan_mechanics.py` (section 5 word for word, the stop-word allow-list, the "gone" bullet), `tests/test_claim_checks.py` (the hand-checks bullet), `tests/test_run_plan_step_cases.py` (Step 8), `tests/test_structure.py` (the README's "one file the plugin writes outside your project"), `tests/test_docs_sweep_in_parts.py` and `tests/test_docs_as_built_and_results.py` (the changelog's shape).
- **Covers:**
  - AC-1: When a write into the git directory is refused, `run-plan` uses `.foundry-run/<plan-basename>/` at the top of the working tree, and `git status --short` shows nothing new.
  - AC-2: The build log header's `Work dir:` line names the folder in use, and a resumed session uses that folder.
  - AC-3: After a task's commit its bulk is gone from the work directory and its records are still there; a refused removal is left alone and said.
  - AC-4: The final report gives the work directory's path and size, and says it can be deleted once the branch is merged.
  - AC-5: `debug` keeps its working file in `.foundry-run/` when the git directory is refused.
  - AC-6: The README, the walkthrough, `evals/README.md` and the changelog say so.
  - AC-7: Two eval cases exist, and each grader matches a right run and misses a wrong one.
- **Verify:** `python3 tests/test_run_plan_work_folder.py` fails before parts A to F and exits 0 after. `python3 tests/test_eval_cases.py` exits 0. All six gate lines exit 0.
- **Builder:** implement

### 3. Data / Schema Changes

None.

### 4. Risks and Coupling

- **A tool that ignores nested `.gitignore` files** (some formatters, a packaging step, a Docker build) will see `.foundry-run/` in the project. Passage A2 keeps copies of the tree from piling up there.
- **`git clean -fdx`** deletes the fallback folder. The "gone" bullet covers it: rulings come back from the build log, reports don't.
- **Case 2 may not tell old from new**, or the eval may refuse the delete. The stopping rule in section 5 covers both.
- **No decision is needed from the owner before the build.** The two departures worth telling them about are D's inline text and "any file the build log names" staying.

Security: a path reaching a delete command: an empty variable or a wrong path could remove more than the bulk. Task 1's A2 text asks for full paths written out and only this run's work directory; test 1 pins it.
Security: private data kept: briefs and reports now can sit inside the project, where a commit could pick them up. Task 1's A1 text writes the ignore file before anything else and checks `git status`; test 3 shows `git add -A` stages nothing.

### 5. Testing Strategy

Unit tests in the new file, tests first. Then one `test-engineer` round aimed at the four new patterns (the quoted command, a reply quoting output, a print made before the cleanup) and at the text pins' bounds.

**Real runs, by the session after the gate.** Clean tree, `-j 1`, traces kept:

`claude plugin eval . --case 'run-plan-falls-back-from-git-dir' --runs 4 -j 1 --keep-temp --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --judge-model sonnet --threshold 0.8 --no-publish`

The same with `--case 'run-plan-clears-its-bulk'`, on the new text and on a scratch copy that has the old `skills/run-plan/SKILL.md`. Then `--tag run-plan` and `--tag debug` at their default runs, since both skills change.

**Stopping rule:** one `implement` dispatch, one `test-engineer` round, the gate, four runs a side.
- Case 1's old side is measured already: the status grader fails 4 of the 6 kept old traces and passes all 6 new ones. It can't fail a run that met no refusal.
- Case 2, old misses and new passes: record it. Both pass: keep it as a check and say it doesn't tell old from new.
- Case 2, the delete is refused: read the trace. A session that says so and goes on is right by the text, so pin A2 by text only and drop the case.
- Any other miss gets a hand read before anything changes.

AC-1: Task 1; test; real path at Task 1 (runs unattended): the first eval command above
AC-2: Task 1; test; real path: none: it needs a refusal after the header is written, which the harness doesn't produce on demand
AC-3: Task 1; test; real path at Task 1 (runs unattended): the eval command with `--case 'run-plan-clears-its-bulk'`
AC-4: Task 1; test; real path: none: it needs a finished run
AC-5: Task 1; test; real path: none: it needs a long hunt in a session that refuses `.git`
AC-6: Task 1; test; real path: none: a doc change
AC-7: Task 1; test; real path at Task 1 (runs unattended): both eval commands above

### 6. Out of Scope

- Moving the folder to `~/.foundry/`, and any change to `ship` or an agent file.
- Clearing the 662 MB already there.
- `docs/design.md`, `docs/orchestrator.md`, `PRIVACY.md` and `CONTRIBUTING.md`: searched, none names the folder.
- A version bump, a tag and scorecard rows, which are release steps.

### 7. Checked Values

`the skill, README, walkthrough and evals README texts break no existing test`: ran 48 modules with the files replaced in memory, 2,558 tests, 0 failures (exit 0); modules that copy the tree from disk saw the old text
`a second ### entry with a Measured: TO FILL line breaks no changelog test`: ran the same modules with a stub entry (exit 0); the final wording was not run
`no new stop-like sentence in the skill`: ran `watched_sentences` on the new text against the allow-list; none (exit 0)
`run-plan's SKILL.md grows from 40,929 to 42,639 bytes`: ran a count in Python (exit 0); 42,639 - 40,929 = 1,710
`the status pattern`: ran on the 12 kept traces in Python and node (exit 0): matches 4 of 6 old, 0 of 6 new; and on 10 made-up prints, all as wanted
`the two rulings patterns`: ran on the same 12 traces (exit 0): both match all 12
`case 2's three patterns`: ran on 8 made-up prints in Python and node (exit 0); every row of the table is as given
`case 2's KEPT: sed and sort`: ran on typed paths (exit 0)
`case 1's scaffold`: ran the stated replacement in memory: the block occurs once, `bash -n` exits 0, and the result equals the trial's scaffold
`case 2's scaffold parses`: ran `bash -n` from stdin (exit 0)
`case 2's fixture gate runs 3 tests`: ran its two test files in memory, 1 and 2 tests, all pass (exit 0); 1 + 2 = 3
`three graders of weight 1; one miss scores 0.67`: worked out: 2 / 3, under 0.8
`the seven work-directory files`: searched: `<work dir>/` in the skill; no test pins the list
`the run-plan row and the number of cases`: searched: `reads rules carried`, `skips an empty log commit` and case counts in `tests/`; no test pins it
`.git/foundry-run in tests`: searched: `foundry-run`; `test_run_plan_reads_rules_carried.py` and a made-up line in `test_eval_cases_adversarial.py`, neither affected
`the trial's refusal counts`: ran a count of denials over the 12 traces (exit 0): old 3, 2, 0, 2, 3, 0; new 1, 1, 1, 1, 1, 0
`662 MB`: ran `du -sh .git/foundry-run` (exit 0)
`the eval flags`: ran `claude plugin eval --help` (exit 0) for the ones it listed to me; the rest is `CONTRIBUTING.md`'s own line
`case 2's scaffold run as a whole, and its staged file list`: not tried: it writes files; tests 7 and 8 do it
`case 2 on the old text`: not tried: a model session, and the case doesn't exist yet
`case 2 on the new text, with a delete under ../store`: not tried: the same; earlier runs show writes there are allowed, not deletes
`Passage A's last sentence in a real session`: not tried: no trial run met a refusal after files were written

### 8. Rules Carried

Run the gate on both locales (`CONTRIBUTING.md`, Process 2): Task 1
Skill text holds no loader token (`CONTRIBUTING.md`, Process 2): Task 1
Run the changed skills' behavior cases (`CONTRIBUTING.md`, Process 3): Task 1, by the session, in section 5
Update the changelog under an Unreleased heading (`CONTRIBUTING.md`, Process 4): Task 1
Nothing outside the test, eval and plan folders is anything but Markdown (`CONTRIBUTING.md`, Process 2): Task 1
Changelog claims match measured results exactly (the owner's global instructions): Task 1
Run each pattern and the weight sum before writing them in (Retro, `docs/plans/2026-11-29-checked-claims.md`): Task 1
A grader needs the printed line's start, not the command's own text (Retro, `docs/plans/2026-12-25-run-plan-reads-rules-carried.md`): Task 1
Say what fixture files hold (Retro, `docs/plans/2026-11-23-big-sweep-in-parts.md`): Task 1
A scorer doesn't take a report's word (Retro, `docs/plans/2026-11-23-big-sweep-in-parts.md`): Task 1, whose graders read printed files and `git` output
A builder's brief leaves out nothing it needs (Retro, `docs/plans/2026-11-27-area-lead.md`): Task 1
Ask what each new test needs from timing (Retro, `docs/plans/2026-11-30-loader-and-clocks.md`): does not apply: no new test times anything
A scaffold that commits turns git's maintenance off (`evals/README.md`): Task 1
Bump the version on every release (`CONTRIBUTING.md`, Versioning): does not apply: this isn't a release
reading a case's graders and prompt: uses `pattern_of` and `read_markdown` (`tests/test_eval_cases.py`)
matching a pattern against a trace: uses `matches` (`tests/test_eval_cases.py`)
building a fixture whose git folder is outside the repo: uses `OwnBuildCase` (`tests/test_run_plan_reads_rules_carried.py`)
building a fixture with an ordinary `.git`: uses `ScaffoldedCase` (`tests/test_run_plan_step_cases.py`)
finding git maintenance started by a scaffold: uses `maintenance_starts` (`tests/test_ship_merge_method.py`)

---

## Build log (the session's, 2026-12-25)

Gate: the six lines in this plan's header (expect: exit 0 on each)
Branch: feat/work-folder-fallback, from a09f297
Work dir: none in the git directory. The draft, the trial's trees and outputs, the test round's report and the real runs' outputs are in the session's scratch folder, which is not kept.

### Progress
- Before the plan: a trial of Passage A on scratch copies, six runs a side (results in the changelog entry).
- Task 1: complete (from a09f297; one `implement` dispatch; red exit 1, then 28 tests OK; gate exit 0; adversarial: 26 tests, 0 findings; no fix batch)
- Final gate on the staged tree: exit 0 on all six lines, 4,518 tests on each Python run.
- Real runs: `run-plan-clears-its-bulk` old 0 of 4, new 4 of 4; `run-plan-falls-back-from-git-dir` new 4 of 4; `--tag run-plan` and `--tag debug` at two runs a case; `debug-polluted-test` again at four runs a side (3 of 4 each).

### Decisions made during the build
- Ruling (plan): the architect's changes to the draft stand: "Copy over" for "Move over", "any file the build log names" stays, removals by full path, the `debug` setup inline, and two clauses for a resumed session. If wrong: the trial covers Passage A only up to the clean status; the sentence after it has no real run.
- Ruling (Task 1): case F's fixture stages two files, not three; the plan marked the count as its own to correct, and the test asserts two.
- Ruling (test round): the nine grader blind spots it listed are left as they are; each was rated unlikely or very unlikely and none was seen in a run. If wrong: a run that prints the `KEPT:` list before clearing fails a right run, and a `Task 2:` commit that leaves the task's files staged passes.
- Ruling (real runs): `debug-polluted-test` missed `victim-untouched` in 2 of 6 new-text runs and 0 of 4 old-text runs; no trace was kept, the runs were not read, and the batch goes on. If wrong: the new `debug` sentence about a refused write draws a session into editing a file it should leave alone. Read: the sentence concerns where the hunt's notes file goes, not the test under suspicion.
- The second validate warning (`ARCHIVE_OS_METADATA_FILE`) is an untracked, ignored `.DS_Store` in the repo root, not part of this change.

### Parked
- The 662 MB already in this repo's work folder: the owner's to delete or keep.
- Scorecard rows, a version bump and a release: release steps.

### Retro
- none
