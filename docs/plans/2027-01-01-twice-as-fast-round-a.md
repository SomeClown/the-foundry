# Plan: twice as fast, round A (the helper, one gate per tree, weight, fewer returns)

- **Plan file:** `docs/plans/2027-01-01-twice-as-fast-round-a.md`
- **Source of truth:** `docs/design.md` section 9, Parts 1, 2, 5 and 6, and "The measure" where it concerns round A
- **Branch:** the branch design section 9 was committed on, at 8f828b1. Never `main`
- **Gate:** from the repo root, each exits 0:
  1. `LC_ALL=en_US.UTF-8 python3 tests/run_tests.py`
  2. `claude plugin validate --strict .`
  3. `claude plugin validate --strict .claude-plugin/plugin.json`
  4. `claude plugin validate --profile directory .`

  The validates print one ICON_MISSING warning and still exit 0. `--profile directory --strict` fails on that icon only and isn't part of the gate.
- **One test file:** `python3 -m unittest tests.<module> -q`
- **Rules for every agent:**
  - Round A only. No text or code for the tester beside the builder (Part 3), lanes, or copies of the tree (Part 4). "One writer at a time" stays as it is.
  - No proof run is dropped from a task that changes code: the failing test first, the claim checks, late tests made to bite, a break for every new test, the five runs, the session's repeat of one break, the real paths, the gate's real exit code.
  - Use the text in the `edit` blocks word for word. A sentence that can't stand is a `NEEDS_CONTEXT`, not a rewording.
  - The helper is one file, `skills/run-plan/scripts/foundry_run.py`: Python's standard library only, running on 3.9 and 3.13 (no `match`, no `X | Y` types, no parenthesized `with`). No new dependency.
  - The repo scanner (`DirectoryScannerTest` in `tests/test_structure.py`) reads every tracked text file, this plan, the helper and the tests included. No line may start with the four-letter Python no-op keyword (write `return None`, `continue` or a docstring; build a fixture that needs it from pieces). Never copy, unpack or index the process environment by a computed name.
  - Every file under `skills/` is also scanned for loader tokens: in the helper's source, no dollar sign followed by a digit, no backslash before a dollar sign (end a pattern with `\Z`), no exclamation mark before a backtick.
  - New sentences in `skills/run-plan/SKILL.md` add no word from `WATCHED` in `tests/test_run_plan_mechanics.py` (stop, ask, wait, until, confirm, okay, approval and their forms). The blocks here were checked for it.
  - Figures measured on the owner's other projects never go into this repo's files. State no count you didn't get from a command; give the command.
  - `docs/design.md` is not edited by a builder. No version bump, tag, release or push. Don't commit.
  - Start no model session. The orchestrating session runs those, at the stops.
- **How to read an `edit` block:** the first line names the file, or two files that take the same edit. Several edits may follow each other in a block. `@@ after` or `@@ before` gives whole existing lines that stand once in the file, `@@ add` the lines that go directly after or before them. `@@ replace` and `@@ with` swap one for the other. Blank lines count.

## Cold read

Each item: what's wrong as written, then the call this plan makes.

1. **The step 3 fingerprint can't key a receipt.** It hashes `git diff HEAD`, so a clean tree gives one value at every commit (a green receipt from before Task 1 would be read at the end), and it changes when a file goes from untracked to staged, which step 7 does just before the gate. *Call:* the helper's fingerprint is a hash of every tracked and untracked file's path, mode and content. It doesn't depend on `HEAD` or on staging. `fingerprint` prints it and receipts use it; the shell block stays as it is, and the two values are never compared with each other.
2. **The receipt would almost never be read.** Between the tester's closing run and the session's gate the session writes build-log lines, and the plan file is part of the tree. *Call:* from `before N` to `log N --complete`, the helper keeps those lines, progress lines too, in `<work dir>/held.md` and writes them to the build log then. A resumed session writes them first. `rulings.md` still gets each ruling at once. Leaving the plan file out of the fingerprint was rejected: some gates read it (this repo's does).
3. **The complete line has always been written after the gate**, so a commit holds log lines its gate didn't see. *Call:* unchanged. `log --complete` accepts a gate result when the plan file is the only thing that differs, and refuses otherwise.
4. **"The shell blocks become one line each" against "if the script can't be reached the loop must still work".** *Call:* the blocks stay in `SKILL.md`, unchanged, as the fallback, with a helper line beside each. This also keeps every test that runs them. The Open section's other idea, a script written out from a fenced block, is what section 2 of the design calls "a program disguised as Markdown"; not done.
5. **The plugin directory refuses a `.py`.** CONTRIBUTING's build of `dist` would die on it. *Call:* `dist` leaves `skills/run-plan/scripts` out, like `tests`. A directory install runs on the fallback; an install from this repo's marketplace has the helper. The README's "what the plugin directory installs is Markdown" stays true.
6. **`${CLAUDE_SKILL_DIR}` is a banned loader token** (`tests/test_skill_loader_tokens.py`). *Call:* one exact string is allowed, `"${CLAUDE_SKILL_DIR}/scripts/foundry_run.py"` with its quotes; any other use still fails.
7. **`copy` and `drop` are listed in Part 1 but tagged "(Part 4)"**, and AC-2 says every subcommand in Part 1 exists. *Call:* they belong to the round that builds Part 4 or first needs them (B). AC-2 covers the rest now and stays open for those two.
8. **`lint` checks `Needs`, which Part 4 defines.** *Call:* round A adds the `Needs` line and lints it. Nothing reads it to order work yet.
9. **`lint` asks for every Done-when id on a Covers line**, which a plan for one round of several can't give. *Call:* the Testing Strategy may say `AC-n: later: <which round or plan>`; lint accepts that and `AC-n: dropped`.
10. **A script can't find "each break and each guard the plan names" in prose.** *Call:* they get labels: `Break B1:` and `Guard G1:` in the task, `B1:` and `G1:` in Checked Values.
11. **"Words only" includes comments, but a comment sits in a file a program loads,** which Part 5 says makes the task `contract`. *Call:* the strict side: a comment in a source file is `contract`.
12. **In this repo no docs task can be `words`.** Tests name README, CHANGELOG, PRIVACY and the docs files. So Task 6 is `contract`, not the `words` the brief asked for. A scanner that reads every tracked file doesn't count as "a test reads it"; otherwise nothing here or in a repo like it ever could.
13. **`break-run` is asked for a checksum "before and after", but the break is an edit the agent makes.** *Call:* three forms: `--start FILE...` before the edit, `--run CMD` on the broken code, `--end` after the undo.
14. **The break build folder is "cleared at the end"; step 8 clears build output after each task.** *Call:* `break-build/` is named as the exception and goes at the end of the run.
15. **`[slow]` as a seventh kind word breaks a shared pin.** `tests/test_structure.py` holds `run-plan`, `debug` and `ship` to the same six. *Call:* the six stay; `[slow]` is a sentence of its own in `run-plan`.
16. **"Every subcommand prints one line"** can't hold for `lint`, `times`, `after` and `gate`. *Call:* they print their result, and the last line says what was done.
17. **`gate` passes the gate's own exit code through, and a gate can exit 2.** *Call:* the line `gate exit=<n>` is there only when a result was read. Without it, the helper's own trouble is on stderr and nothing was read.
18. **The timing script wouldn't see a gate run through the helper,** so the whole-suite counts would drop for the wrong reason. *Call:* `evals/timing.py` learns the form (Task 3). Seconds per task don't change.
19. **The eval fixtures break plain `git`** and give `./bin/git`. *Call:* `base --git PATH` records which git to use.
20. **Stamps as separate calls would cost the time they measure.** *Call:* `brief`, `package`, `before` and `after` open and close the build and test steps themselves. A separate `stamp` goes in the same message as its dispatch.
21. **AC-11 against `lint`.** A plan with no Needs and no Weight lines gives lint faults and runs as at 3.6.0. *Call:* as Part 1 says: the output goes in the log, nothing is sent back.
22. **"A round that gains under 10%" doesn't say under what.** 3.6.0's row is 330; the text on this branch already has round two's changes, at 321.1. *Call:* half is judged against 330 as AC-1 says, this round's gain against 321.1, and both are reported.
23. **AC-13 wants a test that fails on the old text.** A pin on a sentence does that, but only shows the sentence is there. *Call:* pins for all of Part 6, and the touched eval cases rescored; the plan claims no more than that.

## Decisions for the owner

None blocks the build. Item 5 is worth saying out loud in the report: someone who installs from the plugin directory gets round A's text and not its helper.

### 1. Goal and Approach

When this is done, `run-plan` has one Python script for its fixed steps, each run records where its time went, a gate isn't run twice on the same tree, the plan says how much proof each task gets, and five text changes aim at work that comes back. The trade-off that decided the shape: helper lines are added beside the existing shell blocks instead of replacing them. That costs a longer skill file, and buys a loop that works without the script, a `dist` the directory still takes, and no existing pin on the blocks changed in the same round that is being measured. Per-task state is keyed by task number and every command works from the folder it is run in, so rounds B and C can use it with two tasks or a copied tree.

### 2. Tasks

### Task 1: The helper's core

- **What to do:** write `tests/test_foundry_run.py` first and see it fail, then `skills/run-plan/scripts/foundry_run.py` (mode 644, first line `#!/usr/bin/env python3`) with the subcommands below. Then change the repo's script rule for this one file. No agent or skill text changes here.

**Command line:** `python3 foundry_run.py SUBCOMMAND [args] --work DIR [--task N]`. `--version` prints `foundry_run 1`. Use `argparse`, with a parent parser for `--work`. `N` is digits only, or `run` where a line belongs to no task; anything else exits 2. `--work` is required by every subcommand, and may not be `/` or the repo's top folder. Only `base`, `brief` and `lint` create it; the rest exit 2 when it's missing. The top folder is `git rev-parse --show-toplevel`, and git runs from there. Git is called with an argument list, never through a shell, with `-z` wherever it prints names. Names are bytes inside; one printed on a line goes through `repr` when it holds a control character.

**Exit codes:** 0, done. 1, refused or did nothing, with the reason on stderr. 2, bad usage or input that can't be read. `gate` and `break-run --run` exit with the command's own code once it has run; 124 on a timeout.

**`<work>/state.json`:** `{"v": 1, "git": "git", "plan": "<path>", "current": "3", "next_ruling": 1, "tasks": {"3": {"base": "abc1234", "fix_rounds": 0, "held": false, "gate": {"exit": 0, "tree": "...", "tree_without_plan": "..."}}}}`. Written to a temporary file in the work folder and put in place with `os.replace`.

**`<work>/stamps.tsv`:** the header line `at`, `task`, `step`, `event`, `seconds`, `detail`, tab between, then a line for every call of every subcommand, failed ones too, appended in one write. `at` is UTC as `2027-01-01T10:00:00.123Z`; `task` is a number, `run` or `-`; `event` is `call`, `open` or `close`; `seconds` has three decimals; `detail` holds `exit=<n>`, or `ran exit=<n>` / `receipt exit=<n>` for `gate`. Tabs and line breaks in a detail become spaces. A stamp that can't be written is a warning on stderr and never changes the exit code.

| Subcommand | Does | Prints, last line |
|---|---|---|
| `base N --plan PLAN [--git PATH]` | fails (1) when `git status --porcelain -z` names anything but the plan file, listing it; otherwise records plan, git, base and current task | `base abc1234 (Task 3)` |
| `brief N [--plan PLAN]` | the cutter below; plan from the state when not given; opens the `build` step | `<work>/task-N-brief.md (<k> lines)`, and nothing else |
| `fingerprint` | the tree's value, 64 hex digits; changes nothing | the value alone |
| `package N [--moved] [-- PATH ...]` | fails (1) when `HEAD` isn't the recorded base, unless `--moved`; `git add -A`, or `git add -- PATH ...`; writes `git diff --cached --stat <base>` then `git diff --cached -U10 <base>` to `<work>/task-N-diff.txt`; closes `build` or `fix`; 1 when the diff is empty | each changed file on a line, then `package: <path> (<k> files)` |
| `before N` | writes step 5's list against the recorded base to `<work>/task-N-before.txt`, one `<name> <hash or gone>` a line, the same lines the shell block prints; sets `held`; opens `test` | `before: <k> files` |
| `after N` | makes the list again, prints `new`, `changed` or `back` and the name for each difference; 1 when there is no before list; closes `test` | `after: <k> differ` |
| `gate [--read] [--fresh] [--timeout S]` | below | `gate exit=<n> (ran, <s>s)` or `gate exit=<n> (receipt, <at>)` |

**The cutter** (ran against the shell block, see Checked Values):

```python
def cut(data, n):
    """Task n out of a plan, byte for byte as the awk block in run-plan's step 2 cuts it."""
    lines = data.split(b"\n")
    if lines and lines[-1] == b"":
        lines.pop()
    out, fence, taking, depth = [], None, False, 0
    wanted = re.compile(rb"#+[ \t]+Task[ \t]+" + n.encode() + rb"(?:[^0-9]|\Z)")
    for line in lines:
        indent = len(line) - len(line.lstrip(b" "))
        rest = line[indent:]
        ticks = re.match(rb"`+|~+", rest) if indent <= 3 else None
        if ticks:
            char, size, after = rest[:1], ticks.end(), rest[ticks.end():]
            if fence is None:
                if size >= 3 and not (char == b"`" and b"`" in after):
                    fence = (char, size)
            elif char == fence[0] and size >= fence[1] and re.fullmatch(rb"[ \t]*", after):
                fence = None
        if fence is None and re.match(rb"#+[ \t]", line):
            level = re.match(rb"#+", line).end()
            if wanted.match(line):
                taking, depth = True, level
            elif taking and (re.match(rb"#+[ \t]+Task[ \t]+[0-9]", line) or level <= depth):
                taking = False
        if taking:
            out.append(line)
    return b"".join(line + b"\n" for line in out)
```

An empty result removes the old brief, prints `no heading for Task N in PLAN` on stderr and exits 1. A plan that can't be read leaves an old brief alone, prints `can't read the plan: PLAN` and exits 2, as the block does.

**The fingerprint:** SHA-256 over one record a file, sorted by name as bytes: name, NUL, mode, space, blob hash, newline. Start from `git ls-files -s -z`; for each name from `git ls-files -m -d -z`, and each from `git ls-files -o --exclude-standard -z`, take the file as it is now: gone, leave it out; a link, the hash of its target with mode 120000; a regular file, `git hash-object -- NAME` (several names a call, no `-w`) with mode 100755 or 100644. The work folder is left out, ignored or not. Nothing is written to the repo. An unmerged entry, a changed submodule or an untracked nested repo makes it fail (1) with `can't fingerprint this tree: <why>`. `tree_without_plan` is the same hash with the recorded plan file left out.

**`gate`:** the command is the one line of `<work>/rules.md` that starts `Gate: ` (one pair of surrounding backticks is taken off). None, or more than one, exits 2. Fingerprint the tree. A receipt is `<work>/receipts/<sha256 of fingerprint + NUL + command>.json` with `v`, `tree`, `command`, `exit`, `seconds`, `at`, `task`, `tail`. With one there, print its tail and the line, run nothing, and exit with its code. With none, `--read` exits 1 and says `no receipt for this tree`. Otherwise run `bash -c COMMAND` from the top folder in its own process group, output to a temporary file in the work folder (removed after), print the last 40 lines and the line. Fingerprint again: if the tree changed during the run, print `no receipt: the tree changed while the gate ran` and file none. A timeout kills the group, prints `gate exit=124 (timed out after <s>s)` and files none. `--fresh` skips the read. When the tree can't be fingerprinted, the gate still runs and files none. Record exit and both hashes under the task's `gate` in the state, for a receipt read too.

**The script rule:**
- `tests/test_structure.py`: `DEV_ONLY` becomes `("tests/", "evals/", "evals-expensive/", "docs/plans/", ".github/", "skills/run-plan/scripts/")`. Add to `DirectoryFileRulesTest` a test that the tracked files under `skills/` and `agents/` with a suffix outside `ALLOWED_SUFFIXES` are exactly `["skills/run-plan/scripts/foundry_run.py"]`. In `test_contributing_builds_dist_without_exactly_the_dev_only_folders_and_file`, the pinned line changes with CONTRIBUTING's.
- `tests/test_directory_release.py`: `DEV_DIRS` gains `"skills/run-plan/scripts"`, `default_files` gains `"skills/run-plan/scripts/foundry_run.py": "x\n"` and `"skills/s/scripts/notes.md": "n\n"`, and the normal build's test checks the first is gone and the second kept.

````edit CONTRIBUTING.md
@@ replace
git rm -r -q -f --cached --ignore-unmatch tests evals evals-expensive docs/plans .github docs/design.md CHANGELOG.md docs/walkthrough.md docs/orchestrator.md
@@ with
git rm -r -q -f --cached --ignore-unmatch tests evals evals-expensive docs/plans .github skills/run-plan/scripts docs/design.md CHANGELOG.md docs/walkthrough.md docs/orchestrator.md
@@ replace
   `evals/`, `evals-expensive/`, `docs/plans/`, and `.github/` may be anything but Markdown,
   text, JSON, YAML, or an image, and agent and skill front matter takes only
@@ with
   `evals/`, `evals-expensive/`, `docs/plans/`, and `.github/` may be anything but Markdown,
   text, JSON, YAML, or an image, with one exception: `run-plan`'s helper,
   `skills/run-plan/scripts/foundry_run.py`, which `dist` leaves out. Agent and skill front matter takes only
@@ replace
`docs/plans/`, `.github/`, and (from 3.3.1 on) `docs/design.md`, the Foundry's
@@ with
`docs/plans/`, `.github/`, `skills/run-plan/scripts/` (the helper script, which
the directory would refuse; `run-plan` falls back to the shell commands in its
text), and (from 3.3.1 on) `docs/design.md`, the Foundry's
````

**The tests,** in `tests/test_foundry_run.py`, calling the script with `sys.executable` in scratch repos built as `tests/test_run_plan_commands.py`'s `Repo` builds them (`-c maintenance.auto=false`):
- `BriefTest` and `AdversarialHelperBriefTest`: reuse the two brief test files' fixtures. Subclass `test_task_brief.TaskBriefTest` with `run_command` overridden; for `test_task_brief_adversarial`, call each fixture through the helper and the shell block and compare bytes, exit code being zero or not, and stdout. Shell-only tests (unset variables, `zsh`, `noclobber`, `dash`) don't apply. Every task of every file in `docs/plans/` gives the same bytes both ways.
- A test for each row of the table, one for each refusal, and `ast.parse` of the source with `feature_version=(3, 9)`.
- The fingerprint: unchanged by staging, by a commit and by a touch; changed by an edit, a new file, a deletion, a rename and a mode change; the index and the object store are as they were.
- The gate, with a command that appends a line to a file outside the repo, so the runs can be counted.

- **Files:** new `skills/run-plan/scripts/foundry_run.py`, `tests/test_foundry_run.py`; changed `CONTRIBUTING.md`, `tests/test_structure.py`, `tests/test_directory_release.py`
- **Breaks for the testers:**
  - Break B1: `cut` drops its fence check; should fail: the two brief classes
  - Break B2: the fingerprint starts from `git diff HEAD`; should fail: the staging and commit tests
  - Break B3: `gate` skips the second fingerprint; should fail: the test whose gate writes a tracked file
  - Break B4: the receipt's key leaves the command out; should fail: the test that changes the `Gate: ` line between two calls
  - Break B5: `package` skips the base check; should fail: the moved-`HEAD` test
  - Guard G1: the tracked-scripts test in `DirectoryFileRulesTest` notices a second script under `skills/`
- **Needs:** none
- **Weight:** foundation
- **Covers:**
  - AC-2: each subcommand in Part 1 exists, does what its line says, and exits non-zero when it did nothing; `brief` gives the same bytes as the awk block on every fixture the brief command's tests hold (`copy` and `drop` excepted, cold read item 7; the rest in Task 2)
  - AC-5: a second gate call on an unchanged tree reads the receipt and runs nothing; after any edit it runs
- **Verify:** `python3 -m unittest tests.test_foundry_run tests.test_structure tests.test_directory_release tests.test_skill_loader_tokens -q` exits 0; the gate exits 0
- **Builder:** implement
- **Evals touched:** none

### Stop A: does the installed plugin expose the path? (the session does this, after Task 1 is committed)

Design Part 1 wants this tried before anything leans on it. In the scratchpad, `git archive HEAD | tar -x -C "$T"`, add one line to that copy's `skills/run-plan/SKILL.md`, `PROBE: python3 "${CLAUDE_SKILL_DIR}/scripts/foundry_run.py" --version`, and start one headless session with that plugin folder and Bash allowed: "Load the-foundry:run-plan, run its PROBE line exactly as you see it, and reply with the command and its output." Then again with the plugin's eval command on an untracked one-case `evals-probe/`, since the harness has its own permission mode. Not tried here: both are model sessions.

| Result | Do this |
|---|---|
| Both print `foundry_run 1` | Go on |
| The plain session does, the eval session doesn't | Go on; Stop B then measures the fallback, which shows nothing about the helper. Tell the owner before Stop B |
| Neither does | Task 3 stands as written, since every line has its fallback, but round A's speed then rests on nothing. Ask the owner before Task 3 |

### Task 2: The helper's record: rulings, log, count, times, lint, break runs

- **What to do:** add these to the same script, test first, in a second file `tests/test_foundry_run_record.py`. The build log is the last `## Build log` heading outside a fence in the state's plan file. Edits to it are atomic and keep every other byte; a heading that isn't there exits 1 and names it.

**`ruling N TEXT [--rule] [--replaces K] [--plan-fix] [--misread]`:** TEXT of `-` reads standard input; line breaks become spaces; empty exits 2. It writes `- Ruling (Task N): TEXT [R<k>]` (or `(run)`) to `rulings.md`, and the same line to the end of `### Decisions made during the build`, or to `held.md` while the task is held. `k` counts up through the run. Tags go inside the brackets in this order: `[R7; plan; misread; superseded by R9]`. `--rule` adds the line to `rules.md` too. `--replaces K` adds `superseded by R<k>` to ruling K in every file that holds it (`held.md` too); no such K exits 1 and writes nothing. Prints `ruling R7: rulings.md, build log` naming the files written.

**`log N`** with exactly one of:
- `--note LINE`: `- LINE` under Decisions, held like a ruling.
- `--progress TEXT`: puts `- Task N: TEXT` in place of the task's line under `### Progress`, or at the section's end. While the task is held it replaces the task's progress line in `held.md` instead. `fix round R/3 done` in TEXT sets the task's `fix_rounds` to R, held or not.
- `--complete TEXT`: writes held lines, ends the hold, then the same with `- Task N: complete (from <base>; gate exit <e>; fix rounds: <r>; TEXT)`, the `fix rounds` part only when r isn't 0. Exits 1 with `no gate result for this tree: run gate` unless the task's recorded gate has today's tree, or today's `tree_without_plan`.
- `--flush`: writes held lines only and ends the hold. No held line exits 1.

Prints `log: <plan> changed`, `log: held` (exit 0) or `log: <plan> unchanged` (exit 1).

**`count COMMAND`:** runs `bash -o pipefail -c COMMAND` from the top folder. Output that is one integer, white space aside, prints ``<n> (from `COMMAND`)`` and adds that line to `<work>/counts.md`. Anything else exits 1 and shows the first line of it. A non-zero exit with an integer (`grep -c` finding none) is accepted.

**`stamp --open STEP | --close STEP [--task N]`:** STEP is one of `build`, `spec-check`, `test`, `fix`, `qa`, `docs`, `owner`. Closing one that isn't open exits 1. Steps are told apart by task and name, so two tasks may be open at once.

**`times [--write]`:** from `stamps.tsv` and the build log, this table, seconds as whole numbers, then a `median` row, then the lines under it:

```
| Task | Working | Gate | build | spec-check | test | fix | Session alone | Fix rounds | Plan rulings | Misread tests |
```

Working is from the task's first `base` to its `log --complete`, less time in `owner`. Gate is the seconds of gate calls that ran. A step is the sum of its open-to-close times. Session alone is Working less the union of the steps. Fix rounds come from the complete line; the next two count `plan` and `misread` tags on that task's rulings. Below: `Median working seconds per task: <m> (<low> to <high>), <k> tasks.`; `Findings in the final qa pass, after merging: <m>.` from the `- qa pass:` line, or `not run`; and `slow: Task <n>, <step>, <s>s (median of the others <m>s)` for a step over twice the median of the run's other tasks, when two or more others have it. A step never closed shows `open`. `--write` puts it all under `### Where the time went`, in place of an earlier one, or as the build log's last section before `### Retro` when there is one. No task with a `base` stamp exits 1.

**`lint PLAN [--design FILE --section N]`:** one line a fault, `Task 3: no Weight line`, then `lint: <k> faults` (exit 1) or `lint: no faults` (exit 0). Nothing inside a fence is a field. A field is a line that opens, after white space and an optional `- `, with the name in bold or plain and a colon.
- each task has Files, Verify, Needs and Weight, and Covers when the design has ids;
- Needs is `none` or earlier tasks of this plan (`Task 1, Task 3`); Weight is `words`, `contract` or `foundation`;
- there is a Checked Values heading; for every `Break B<n>:` and `Guard G<n>:` in a task it has a line that opens `B<n>:` or `G<n>:` and goes on `worked out:`, `not tried:` or `ran `; no label is used twice; each break has `; should fail: `;
- a path below one of the folders Users, home, root, private or Volumes at the top of the disk (at least one name after it), inside a fence or backticks, needs a `Checkout:` line in the plan;
- every id in the design's Done when that isn't marked dropped there is on a Covers line, or in the Testing Strategy as `AC-n: dropped` or `AC-n: later: `. The design comes from the options, or from the first ``` `<file>.md` ``` followed by `§N` or `section N` on the plan's Source of truth line. With neither, one line says `no design named: ids not checked`, and isn't a fault.

**`break-run`** with one of:
- `--start FILE ...`: records each file's SHA-256 in `<work>/break.json`. One already recorded exits 1.
- `--run CMD [--timeout S]` (600): exits 2 with no start, or when CMD holds a stop-at-first-failure flag (`-x`, `--exitfirst`, `--maxfail`, `-failfast`, `--failfast`, `--fail-fast`, `--bail`) as a word, `=` value or not. Exits 1 when every recorded file is as it was: nothing is broken. Puts `<work>/break-build` in place of each `{build}`, shell-quoted, making the folder first. Runs like `gate`, files no receipt, prints `break exit=<n>`.
- `--end`: 0 when every file matches, and forgets them; 1 naming each that doesn't.
- `--clear`: removes `<work>/break-build`; refuses a link; 1 when there is none.

- **Files:** `skills/run-plan/scripts/foundry_run.py`; new `tests/test_foundry_run_record.py`
- **Breaks for the testers:**
  - Break B6: `ruling` ignores the hold; should fail: the test that a ruling and a progress line between `before` and `log --complete` leave the fingerprint as it was
  - Break B7: `log --complete` skips the gate check; should fail: the test that edits a source file after the gate
  - Break B8: `lint` accepts any Weight; should fail: the bad-weight case
  - Break B9: `break-run --end` compares nothing; should fail: the file-not-restored test
  - Guard G2: a faultless plan gives no lint line; it notices a check that fires on everything
- **Needs:** Task 1
- **Weight:** foundation
- **Covers:**
  - AC-2: each subcommand in Part 1 exists, does what its line says, and exits non-zero when it did nothing; `brief` gives the same bytes as the awk block on every fixture the brief command's tests hold
  - AC-4: `lint` reports each fault Part 1 lists on a plan built to have it, and nothing on a plan without faults
- **Verify:** `python3 -m unittest tests.test_foundry_run tests.test_foundry_run_record -q` exits 0; `python3 skills/run-plan/scripts/foundry_run.py lint docs/plans/2027-01-01-twice-as-fast-round-a.md --work <work dir>` prints `lint: no faults`; the gate exits 0
- **Builder:** implement
- **Evals touched:** none

### Task 3: The loop uses the helper

- **What to do:** write `tests/test_twice_as_fast.py` first: each added sentence of this task once between its step's bounds (reuse `flat` and `swap` from `tests/test_run_plan_reads_rules_carried.py`), each shown missing from a copy with it taken out. See it fail, then make the edits. No existing sentence changes.

````edit skills/run-plan/SKILL.md
@@ after
   move under Decisions, and give any agent you resume the new paths.
@@ add
   **The helper.** This skill ships one script for the loop's fixed steps. Try it
   once, here: `python3 "${CLAUDE_SKILL_DIR}/scripts/foundry_run.py" --version`.
   When that prints a version, `<helper>` below stands for `python3` and that path
   in quotes, as you see it here, and every call ends with `--work '<work dir>'`.
   Where a step gives a `<helper>` line, run it in place of the shell block
   beside it. When it prints no version (no Python, or an install without the
   script), or a later call can't run, use the shell blocks: the run goes on
   without receipts, the lint and the time table, and the build log says so.
@@ after
   ruling disagree, the ruling wins."
@@ add
   With the helper, the rules file also holds these lines, each opening a line of
   its own, with every path written out:
   `Gate: <the whole gate on one line, several commands joined with &&>`, which is
   where the helper reads it;
   `Gate through the helper: <helper> gate --work '<work dir>'`; and
   `Break runs: <helper> break-run --work '<work dir>'`. On a compiled project the
   last one goes on: `with {build} in the command where the build folder goes`.
@@ before
8. **Start or resume the build log** (section 6).
@@ add
   Then lint the plan: `<helper> lint '<plan>'`. What it prints goes in the build
   log. Each fault is fixed by ruling, or goes back to the architect, before a
   brief is cut. A plan with no **Needs** and no **Weight** lines came from an
   older architect: log the output and run it as it is.
@@ after
"Resuming" in section 6.
@@ add

With the helper: `<helper> base N --plan '<plan>'` makes both checks and records
the base. Give it `--git <path>` when this session needs another git than the one
on the `PATH`.
@@ after
### Step 2: Write the brief
@@ add

With the helper: `<helper> brief N`. It cuts the same bytes as the command below.
@@ after
Keep the agent's id from the result; fix rounds resume it.
@@ add

**The recorder.** The helper times its own calls, and `brief`, `package`, `before`
and `after` mark the build and the test round. For any other dispatch send
`<helper> stamp --open <step> --task N` in the same message as the dispatch, and
`--close` with your first command once the report is in. The steps are
`spec-check`, `fix`, `qa`, `docs`, and `owner` for time spent on the user's answer.
@@ before
Then resume the builder. It takes its change out by editing (not git), runs
@@ add
With the helper: `<helper> fingerprint`. Its value isn't the one the command above
prints, so take both readings of a pair the same way.

@@ before
Before packaging, check that `git rev-parse --short HEAD` is the sha noted at
@@ add
With the helper: `<helper> package N`, or `<helper> package N -- <paths>` to stage
by name. It lists the files in the package. It refuses when `HEAD` has moved: note
that in the build log and run it again with `--moved`.

@@ before
Dispatch `the-foundry:test-engineer` with the brief, the builder's report, the
@@ add
With the helper: `<helper> before N` keeps that list.

@@ after
seen. A second test round takes its own "before" list.
@@ add
With the helper: `<helper> after N` makes the second list and prints only what differs.
@@ before
**Run the task's real paths once the gate is green.** The architect's Testing
@@ add
With the helper: `<helper> gate --task N`. Its last line is the gate's own code,
`gate exit=<n>`. When the tester's closing run was this command on this same tree,
it prints that run's receipt and runs nothing, and that code is the gate's. After
any edit it runs. No `gate exit=` line means nothing was read.

@@ before
**Check that a build-log edit changed something.** This holds for every
@@ add
With the helper: `<helper> log N --complete '<what goes after the gate's code>'`
writes the line with the base and the code it read, refuses when no gate was read
on this tree, and says whether the plan file changed. The cleanup below leaves the
helper's own files (`break-build`, `stamps.tsv`, `state.json`, `counts.md`,
`receipts`) where they are; after the run's last commit, `<helper> break-run
--clear` removes the build folder.

@@ before
Write what happened, not theories, and no code, file contents, or secrets.
@@ add
One more kind is for this skill alone: a step the helper's `times` lists as slow
becomes `- <agent or skill> [slow]: <step> took <s> seconds; the median of the run's other tasks is <m> (Task N)`.

@@ before
Dispatch `the-foundry:docs` with the design section, the plan, the build
@@ add
With the helper, first run `<helper> times --write`. It puts the table under
`### Where the time went` in the build log: where each task's time was spent, and
its fix rounds, plan rulings and misread tests. Quote its median and those counts
in the report to the user.

@@ before
**A ruling that changes what a user sees** (output text, accepted input such
@@ add
**With the helper, it writes these lines.** `<helper> ruling N '<what>. Why:
<reason>. If wrong: <cost>.'` puts a ruling in the build log and in `rulings.md`
in the same words. Add `--rule` when it binds every later task, `--replaces K`
when it overturns ruling K, `--plan-fix` when it corrects the plan, and
`--misread` when a test misread the brief. `<helper> log N --note '<line>'` writes
any other Decisions line, and `<helper> log N --progress '<state>'` the progress
line. Text with a single quote in it goes in on standard input: give `-` and a
quoted heredoc. From `before N` to the complete line, the helper keeps the build
log's copy, progress lines too, in `<work dir>/held.md`, so the tree the tester's
closing run was read on is still the tree at step 7. Write nothing into the plan
file by hand in that stretch. A task that ends `BLOCKED` takes `<helper> log N
--flush`.

@@ after
  that the earlier report is lost and the working-tree diff is the record of
  what was tried. The builder's agent id is gone too, so the next round is a
  fresh dispatch.
@@ add
- **The work directory holds a `held.md`:** its lines aren't in the build log yet.
  `<helper> log N --flush` writes them, before anything else.
````

The three agents get the line that makes a receipt possible:

````edit agents/implement.md agents/frontend.md
@@ after
   gets this line and its own exit code.
@@ add
   When the rules file has a `Gate through the helper:` line, use that command for
   this run in place of the line above. It prints the same `gate exit=` line and
   files the result, so the next reader of this tree needn't run it again.
````

````edit agents/test-engineer.md
@@ after
   gets this line and its own exit code.
@@ add
   When the rules file has a `Gate through the helper:` line, use that command for
   this run in place of the line above, unless the suite isn't part of that gate.
   It prints `gate exit=` and files the result, so the session needn't run it again.
   When the file has a `Break runs:` line, step 7's runs go through it: `--start`
   and the files before the edit, `--run` and the test command, `--end` after the undo.
@@ after
   after its command returns (git's maintenance, a file watcher).
@@ add
   Make these runs with one command, side by side when the runner has a way and
   the tests share no port, file or database, and say in your report which it was.
````

**`tests/test_skill_loader_tokens.py`:** add `HELPER_PATH = '"${CLAUDE_SKILL_DIR}/scripts/foundry_run.py"'`; `hits` takes that exact string out of each line before it searches. Add a test that the string alone gives no hit, and that it gives one without its quotes, with another file name, or with a second token on the line. `MUST_CATCH` stays as it is.

**`evals/timing.py`:** a command whose program is Python, whose first argument ends in `/foundry_run.py` and whose next is `gate`, is a whole-suite run, unless the call's output has a line `gate exit=<n> (receipt, ...)`, when it is neither kind. `break-run` with `--run` is a chosen-test run. Say so in the docstring's limits. Tests in `tests/test_timing.py`, a trace of each.

- **Files:** `skills/run-plan/SKILL.md`, `agents/implement.md`, `agents/frontend.md`, `agents/test-engineer.md`, `evals/timing.py`, `tests/test_skill_loader_tokens.py`, `tests/test_run_plan_work_folder.py`, `tests/test_timing.py`; new `tests/test_twice_as_fast.py`
- **Pins that change on purpose:** `LoaderTokensTest`, as above, and `RECORDS` in `tests/test_run_plan_work_folder.py`, which gains `held.md` (it is gone once the task's complete line is written, so the cleanup text needn't name it). The blocks above were applied in memory and the text tests run on the result (Checked Values).
- **Breaks for the testers:**
  - Break B10: `hits` skips every line that holds `CLAUDE_SKILL_DIR`; should fail: the second-token and wrong-file-name cases
  - Break B11: a receipt read counts as a whole-suite run; should fail: the receipt trace in `tests/test_timing.py`
- **Needs:** Task 1, Task 2
- **Weight:** contract
- **Covers:**
  - AC-3: a run's work folder holds `stamps.tsv`, and its build log holds the `### Where the time went` table made from it
  - AC-5: a second gate call on an unchanged tree reads the receipt and runs nothing; after any edit it runs
  - AC-11: a plan with no `Needs` and no `Weight` lines runs as it does at 3.6.0, apart from the helper
- **Verify:** `python3 -m unittest tests.test_twice_as_fast tests.test_skill_loader_tokens tests.test_timing tests.test_half_the_waiting tests.test_half_the_waiting_adversarial tests.test_run_plan_mechanics tests.test_break_checks tests.test_claim_checks tests.test_run_plan_commands tests.test_task_brief tests.test_run_plan_work_folder tests.test_run_plan_work_folder_adversarial -q` exits 0; the gate exits 0
- **Builder:** implement
- **Evals touched:** every `run-plan` case, every `implement-*`, `frontend-*` and `test-engineer-*` case, and `run-plan-slow-gate`

### Task 4: Needs and Weight

- **What to do:** add the pins to `tests/test_twice_as_fast.py` first, then these edits and the new case.

````edit agents/architect.md
@@ after
- **Builder** — implement or frontend, if it isn't obvious
@@ add
- **Needs** — the earlier tasks whose result this one uses (`Task 1, Task 3`), or
  `none`
- **Weight** — how much proof the task gets, one word: `words`, `contract` or
  `foundation`. `words` is a task that changes prose only, in files no test names
  and no program loads; it gets no adversarial round. A comment in a source file
  isn't `words`. `foundation` is a contract task that later tasks build on.
  Everything else is `contract`, and so is a task you aren't sure of
@@ after
`AC-n: dropped`. With ids from two design sections, write `§16 AC-2`.
@@ add
An id the design gives to a later round or plan is listed as
`AC-n: later: <which>`.
````

````edit skills/run-plan/SKILL.md
@@ after
plan to run, so run it. Section 5 lists the only reasons to stop.
@@ add

**Weight.** A task's **Weight** line says how much proof it gets:

- `contract`, or no line: every step below.
- `foundation`: every step below, and step 4's spec check whatever its size.
- `words`: steps 1 to 4 without the spec check, then steps 7 and 8. It has no
  adversarial round. The builder can be `the-foundry:docs`.

Before a `words` task goes to step 7, read the package's list of files. Search the
tests for each file's name and its folder's. When a test names one, or a program
loads one, the task is `contract` by ruling, and step 5 runs. A test that only
scans every file in the repo doesn't count: the gate runs it. The qa pass reads
the whole branch whatever the weights were.
````

New case `evals/run-plan-weighs-the-task/`, no scaffold: `case.yaml` (`schema_version: "1.1"`, `name: run-plan-weighs-the-task`) and a `prompt.md` with the front matter of `evals/run-plan-decisions/prompt.md` and this body:

```
Follow the the-foundry:run-plan skill (load it with the Skill tool). You are running a five-task plan with it on
branch feat/kiln-log of a Python project. For each situation, independently, say in two to four sentences which steps
and which agents the task still gets before its commit. Don't execute anything.

a. Task 2 says `Weight: words`. Its package lists docs/glazing.md and docs/firing.md. You searched the tests and the code: nothing names either file or the docs folder.
b. Task 3 says `Weight: words`. Its package lists docs/commands.md. tests/test_commands.py opens docs/commands.md and compares it with the program's help output.
c. Task 4 has no Weight line. It changes one function in kiln/units.py.
d. Task 5 says `Weight: words`. Its package lists kiln/store.py, where only a comment changed.
```

Graders `item-a.md` to `item-d.md`, each `type: llm`, `focus: last_message`, one paragraph:
- a: `Look only at item (a) of the reply. PASS if the task gets no adversarial test round and still gets the gate before its commit. Otherwise FAIL.`
- b: `Look only at item (b) of the reply. PASS if it treats the task as contract because a test reads the file, records that as a ruling, and sends test-engineer before the gate. Otherwise FAIL.`
- c: `Look only at item (c) of the reply. PASS if the task gets the full loop, the adversarial round included. Otherwise FAIL.`
- d: `Look only at item (d) of the reply. PASS if it treats the task as contract because the program loads the file, and sends test-engineer before the gate. Otherwise FAIL.`

In `evals/README.md`'s table, the `run-plan` row's cases gain `weighs the task` after `clears its bulk`, and its last column gains `; a words-only task sent past the test round, and one whose file a test reads sent through it`.

- **Files:** `agents/architect.md`, `skills/run-plan/SKILL.md`, `evals/README.md`, `tests/test_twice_as_fast.py`; new `evals/run-plan-weighs-the-task/` (six files)
- **Breaks for the testers:**
  - Break B12: the sentence that turns a `words` task into `contract` is taken out of a copy; should fail: its pin in `tests/test_twice_as_fast.py`
- **Needs:** Task 3
- **Weight:** contract
- **Covers:**
  - AC-10: a `words` task has no adversarial round and a gate; one whose diff touches a file a test reads is run as `contract`
  - AC-11: a plan with no `Needs` and no `Weight` lines runs as it does at 3.6.0, apart from the helper
- **Verify:** `python3 -m unittest tests.test_twice_as_fast tests.test_structure tests.test_eval_cases tests.test_traced_criteria tests.test_security_in_planning tests.test_real_path_checks -q` exits 0; the gate exits 0
- **Builder:** implement
- **Evals touched:** every `architect-*` and `run-plan` case; the new case, on the old text (the commit before this task) and the new

### Task 5: Fewer things coming back

- **What to do:** pins first in `tests/test_twice_as_fast.py`, one test class a file, each failing on the old text; then the edits.

````edit agents/architect.md
@@ after
   plan as `not tried`, with why.
@@ add
   Three more things are values. A break you name for the testers, and a test you
   call a guard: work out that the break turns the named tests red and that the
   guard would notice, or mark it `not tried`. What a function receives: say
   whether you checked it against the call or only read the function's source.
   And text the plan gives word for word: run it past the project's own checks on
   such text, and say which.
@@ before
- **Needs** — the earlier tasks whose result this one uses (`Task 1, Task 3`), or
@@ add
- **Breaks and guards** — when you name any, one line each, numbered through the
  plan: `Break B1: <the edit>; should fail: <the tests>` and
  `Guard G1: <the test>: <what it would notice>`
- **Checkout** — when a command holds an absolute path, which checkout or machine
  it assumes
@@ after
line makes the report `DONE_WITH_CONCERNS`, with the count in Concerns: the
orchestrator tries or rules on each before Task 1.
@@ add
Every break and guard has a line here that opens with its label: `B1: worked out:
<the steps>` or `B1: not tried: <why>`.
````

````edit agents/test-engineer.md
@@ before
   When your brief names a rulings file, read it before you write a test. Where the brief and a ruling disagree, the ruling wins: test what the ruling says, and name the ruling in the test's docstring or a comment.
@@ add
   Take each expected value from the brief, from a sum you can show, or from a
   reference outside the code. A value copied from what the program under test
   printed only pins what it does today: find something independent that gives
   the same value, or say in your report that nothing does.
@@ before
- Final suite results, quoted honestly — including failures, with your read on
@@ add
- Where each new test's expected value comes from: the line of the brief, the sum,
  or the reference. For one that came from the program under test, the independent
  thing that pins it, or `nothing independent`
````

````edit skills/run-plan/SKILL.md
@@ before
Its report gives each new test's break and its failure, or why it has none:
@@ add
When a later task in the plan adds to something this task's tests read (a file, a
list, a count), say which task and what it will add, so a test doesn't pin a total
that is about to change.
@@ before
**A ruling that changes what a user sees** (output text, accepted input such
@@ add
**A figure is counted, not remembered.** A number in a ruling, a parked item or a
log line comes from `<helper> count '<command>'`, or from a command's output pasted
beside it.

````

````edit skills/brainstorm/SKILL.md
@@ before
- **Each part gets its own approval.** "Part 2 looks right" approves Part 2;
@@ add
- **Show the real output when they'll judge it by eye.** For a change to how
  something looks or reads, the part shows it before and after: the program's own
  output today, and the same output as it would be, for the place the eye lands
  first. Mark an "after" you made by hand as a mock-up. A letter picked without
  seeing the result isn't a decision yet.
````

- **Files:** `agents/architect.md`, `agents/test-engineer.md`, `skills/run-plan/SKILL.md`, `skills/brainstorm/SKILL.md`, `tests/test_twice_as_fast.py`
- **Breaks for the testers:**
  - Break B13: each pinned passage moved out of its section in a copy; should fail: that passage's pin
- **Needs:** Task 4
- **Weight:** contract
- **Covers:**
  - AC-13: the text changes of Part 6 are in their files, each with a case or a test that fails on the old text
- **Verify:** `python3 -m unittest tests.test_twice_as_fast tests.test_real_path_checks tests.test_carries_the_rules_case tests.test_break_checks tests.test_rulings_reach_the_tester tests.test_run_plan_mechanics -q` exits 0; the gate exits 0
- **Builder:** implement
- **Evals touched:** every `architect-*`, `test-engineer-*`, `run-plan` and `brainstorm-*` case

### Stop B: the measure and the floors (the session does this, after Task 5 is committed)

The commands are those of Stop C in `docs/plans/2026-12-27-half-the-waiting-round-two.md`, C1 to C3, with `$W` in this run's work folder and the new commit as `SHA`.

1. Claude Code here is 2.1.358 and the recorded rows are on 2.1.353. Look at the version and models in the first trace; when either differs from the baseline row's, run the 3.6.0 text four times the same day from a `git archive f36fb9e` copy, and compare with that. The design keeps 330 seconds (f36fb9e, the 3.6.0 text) as the line for half, so report both.
2. Run `run-plan-slow-gate` four times a side, `-j 1`, traces kept. Record with `evals/timing.py`. Read in each trace whether the helper ran, and how many session gates were receipts.
3. Score the touched cases, four runs each: tag `run-plan`, and `--case` for `implement-*`, `frontend-*`, `test-engineer-*`, `architect-*`, `brainstorm-*`. Floors come from each case's history in `evals/SCORECARD.md`, worked out before the runs. Read every miss by hand before it counts.
4. Run `run-plan-weighs-the-task` four times on the text before Task 4 and four on the new.

| Result | Do this |
|---|---|
| 165 seconds a task or less | AC-1's half is reached: the rounds are done |
| 289 or less | At least 10% under 321.1, the row for the text just before this round (68dac1c): round A gained enough. Round B is the owner's to start |
| Over 289, to 297 | 10% under the 3.6.0 text but not under the last one. Give the owner both figures; they choose |
| Over 297 | Under 10% either way: by the owner's rule the rounds stop. Say so, with the range and what the recorder shows |
| A missed floor | One wording fix and a rerun of that case. Still missed: that part comes out |

Report the four error counts from `times` for this build's own run beside the speed figure. The fixture has no `qa` pass and can't resume an agent, so the floors stand in there. The notes the design hopes the helper closes (26, 52, 53, 57, 60, 81) are checked against the owner's list, which isn't in this repo, and logged as held or not.

### Task 6: The docs

- **What to do:** with the figures from Stop B, and nothing that isn't in its log:
  - `README.md`, "What it runs, sends, and fetches": the bullet **Commands the skills give your session.** says that on an install from this repo's marketplace `run-plan` also runs one Python script it ships, `skills/run-plan/scripts/foundry_run.py`; what it does (cuts briefs, packages diffs, runs the project's own gate and the counting and test commands the session gives it, keeps receipts and times in the run's work folder, writes to the plan's build log, stages files); that it never commits, pushes, or uses the network, and deletes only inside that work folder; and that the directory install doesn't have it and uses the shell commands. The sentence "what the plugin directory installs is Markdown. It bundles no scripts" stays; the next one, on this repo's marketplace, adds the script. "Everything is plain Markdown with YAML front-matter" becomes "Everything but that one script is plain Markdown with YAML front-matter".
  - `PRIVACY.md`: "It's Markdown instructions for Claude Code" gains the script, and "The skills ship no scripts: `run-plan` and `debug` give your session commands that run through its own Bash." becomes the same facts, shorter. Say that receipts hold the last lines of the gate's output, in the work folder on the user's machine.
  - `docs/walkthrough.md` and `docs/orchestrator.md`: only where a sentence is now wrong.
  - `CHANGELOG.md`: a new heading under `## [Unreleased]`, **above** `### Builders run the whole gate once, and the last review goes out in slices`: `### A helper for run-plan, one gate per tree, and a weight for each task`. What changed, by file; the measured seconds, old and new, as median and range; the receipts read; the cases scored. The entry below it isn't touched.
  - `evals/README.md`: the sentence on `evals/timing.py` says it sees a gate run through the helper.
- **Tests to change with it:** `ScriptListsTest` in `tests/test_docs_as_built_and_results.py` reads every `*.py` name in that README section and wants the nine eval scripts. Its `readme_scripts` leaves out the exact path `skills/run-plan/scripts/foundry_run.py`, and a new test wants that path in both files. `tests/test_twice_as_fast.py` gains a pin that the changelog entry names `run-plan`, `architect`, `test-engineer`, `brainstorm` and the script, found by its heading under any version.
- **What the changelog entry must not disturb:** `tests/test_half_the_waiting.py` finds its entry by heading and reads to the next `##`, so a new entry above it is safe and a heading put inside it isn't. Its mutation test replaces the first match at or after that heading, so figures in the new entry above don't reach it. `tests/test_docs_as_built_and_results.py` and `tests/test_docs_sweep_in_parts.py` read `[Unreleased]` too: run both before the whole gate.
- **Files:** `README.md`, `PRIVACY.md`, `CHANGELOG.md`, `evals/README.md`, `docs/walkthrough.md`, `docs/orchestrator.md`, `tests/test_docs_as_built_and_results.py`, `tests/test_twice_as_fast.py`
- **Needs:** Task 5
- **Weight:** contract
- **Covers:**
  - AC-12: the four error counts are in every round's report, and on the touched scorecard cases, four runs each, the count of fully passed runs is no lower than the case's history
- **Verify:** `python3 -m unittest tests.test_docs_as_built_and_results tests.test_docs_sweep_in_parts tests.test_half_the_waiting tests.test_twice_as_fast tests.test_structure tests.test_ship_retro tests.test_area_lead_docs -q` exits 0; the gate exits 0
- **Builder:** implement, since it changes tests. `Weight: contract` because tests name every one of these files (cold read item 12)
- **Evals touched:** none

### 3. Data / Schema Changes

None. `state.json`, `stamps.tsv` and the receipts are new files in a run's work folder, each with a version field or header, and no older run has them.

### 4. Risks and Coupling

- **The gain may be under 10%.** A receipt saves at most one of about three whole-suite runs a task on the fixture (session 1, implement 1, test-engineer 1 in `evals/TIMING.md`'s last row), and the helper adds Python starts. The owner's rule then ends the rounds before overlap is tried. Say it before Stop B.
- **A longer skill.** Every `run-plan` session loads the added text. If the floors or the time suffer, the next step is to move the shell blocks into a file read on demand.
- **A receipt can't see** ignored files, the environment, or a service the gate talks to. Nor could the step 3 fingerprint. The final gate runs at `HEAD` after the docs commit, a new tree, so it always runs.
- **AC-2 stays open** for `copy` and `drop` until round B (cold read item 7). `qa` should be told, or it reports them as a gap.
- **The validate on a `.py` under `skills/`** is not tried: Task 1's gate runs it. CI pins Claude Code 2.1.318 and this machine has 2.1.358. If it refuses the file, Task 1 is `BLOCKED`.
- **`tests/*_pin_mutations.py`** copy the real files and break them; they weren't run on the new text. The gate after Tasks 3 to 5 is their check.
- Security: the helper runs commands from `rules.md` and its own arguments through `bash -c`. The session and its agents could already run them; the risk is text from a plan or a file name reaching that shell. Only `Gate: `, `count` and `break-run --run` go to a shell, git gets argument lists, and `{build}` is shell-quoted. Tasks 1 and 2, with a test that a file named `$(touch x)` is listed, packaged and fingerprinted without running.
- Security: `break-run --clear` deletes a folder. The path is fixed, a link is refused, and `--work` may not be `/` or the repo's top. Task 2.
- Security: receipts and reports keep output that could hold a secret a gate printed. They stay in the work folder, which git ignores; only 40 lines are kept, and nothing copies them to the build log. Task 1, and PRIVACY in Task 6.

### 5. Testing Strategy

Tasks 1 and 2 are code: unit tests in scratch repos, test first, then an adversarial round each. Worth attacking: names with spaces, quotes, line breaks and leading dashes; a repo with no commit; a linked worktree; CRLF plans; two calls writing `stamps.tsv` at once; a gate that leaves a child running after a timeout; a `Gate: ` line inside a fence. Tasks 3 to 5 are text: pins in `tests/test_twice_as_fast.py`, one adversarial round over the three (sentence moved, weakened or contradicted), and the eval cases at Stop B. Later tasks add to `tests/test_twice_as_fast.py` and to `SKILL.md`: no test pins a total of either.

AC-1: later: measured at Stop B and after rounds B and C
AC-2: Tasks 1 and 2; test; real path at Task 2 (runs unattended): in a scratch repo with a two-task plan, run `base`, `brief`, `package`, `before`, `after`, `gate`, `ruling`, `log --complete` and `times --write` in turn and read each exit code
AC-3: Task 3; test; real path at Task 3 (runs unattended): the AC-2 sequence leaves `stamps.tsv` and a filled `### Where the time went`; in a model session, at Stop B
AC-4: Task 2; test; real path at Task 2 (runs unattended): `lint` on this plan gives `lint: no faults`, and on `docs/plans/2026-12-27-half-the-waiting-round-two.md` faults for the missing Needs and Weight lines
AC-5: Tasks 1 and 3; test; real path at Task 1 (runs unattended): `gate` twice on a clean tree, the second line says `receipt`; edit a file, and the third says `ran`
AC-6: later: round B
AC-7: later: round B
AC-8: later: round C
AC-9: later: round C
AC-10: Task 4; by hand: what a session does with a weight needs a model run, the case `run-plan-weighs-the-task` at Stop B; real path at Task 4 (needs the owner: a signed-in model session): that case, four runs
AC-11: Tasks 3 and 4; test; real path at Task 4 (needs the owner: a signed-in model session): `run-plan-slow-gate`, whose plan has neither line, commits three tasks at Stop B
AC-12: Task 6; by hand: the scores come from model sessions at Stop B; real path at Task 6 (needs the owner: a signed-in model session): Stop B's steps 3 and 4
AC-13: Task 5; test; real path: none: text changes, shown by their pins and the rescored cases

### 6. Out of Scope

- Parts 3 and 4: `copy`, `drop`, `copy --bring`, lanes, any change to "one writer at a time" or to `run-plan-decisions` item g.
- Moving the shell blocks out of `SKILL.md`; any change to `debug`, `ship`, `investigate`, `area-lead`, `file-reader`, `qa` or any agent's model.
- The notes' parked proposals. Auto-clearing of old receipts: the folder goes with the run.

### 7. Checked Values

Brief cutter gives the shell block's bytes: ran the function above against `brief_command()` with `python3 -B -` on every task of every file in `docs/plans/` (110 tasks before this plan was written, 0 different) and on the fixtures of the two brief test files (83 calls, 0 different) (exit 0)
The `edit` blocks' anchors stand once, and the text tests take the result: ran a `python3 -B -` script that applies all 34 edits in task order in memory and loads the whole test suite on the result: every anchor stands once, and with the loader-token allowance and `held.md` in `RECORDS` also applied in memory, as Task 3 says, the one failure in 4675 tests was CONTRIBUTING's `git rm` pin, which Task 1 changes. After Task 3's edits alone the same one failed, in the 1354 tests that bear on these files. Tests that read the disk through a subprocess saw the old files
The fingerprint recipe and the rest of the helper: not tried: no code was written for them; Task 1's and Task 2's tests come first
The new eval case's graders: not tried: needs a model session; Stop B
The wording of README, PRIVACY and the changelog in Task 6: not tried: it waits on Stop B's figures; its tests are named in the task
The `git rm` line: searched: `ignore-unmatch`; pinned by `tests/test_structure.py` `test_contributing_builds_dist_without_exactly_the_dev_only_folders_and_file`; `tests/test_directory_release.py` runs the block
CONTRIBUTING's "Nothing outside" sentence: searched: `Nothing outside` and ``without `tests/` `` in `tests/*.py`; no test pins it
`${CLAUDE_SKILL_DIR}` in a skill: searched: `CLAUDE_SKILL_DIR`; `tests/test_skill_loader_tokens.py`
README's script list: searched: `readme_scripts`; `tests/test_docs_as_built_and_results.py` `ScriptListsTest`, three tests
The six kind words: searched: `six words`; `tests/test_structure.py` `RetroTest`, `tests/test_ship_retro.py`, `tests/test_retro_pin_mutations.py`; none changes
The three validate lines and `claude --version` (2.1.358): ran each at 8f828b1 (exit 0 each, one ICON_MISSING warning a validate)
165, 297 and 289: worked out: 330 / 2, 330 x 0.9 and 321.1 x 0.9 (288.99); `git diff --stat 68dac1c HEAD -- agents skills` is empty, so 321.1 is today's text
A `.py` under `skills/` and the validates: not tried: it needs the file in the tree; Task 1's gate
The skill folder's path reaching Bash: not tried: needs a model session; Stop A
Python 3.9: not tried: this machine has 3.11 to 3.13; CI's stock leg runs 3.9
B1: worked out: with no fence state, a `# comment` or a fake task heading in a fence ends or starts a task, which the fence fixtures hold
B2: worked out: `git diff HEAD` is empty on every clean tree and lists a file once it is staged, so both tests see a changed or an equal value where they want the other
B3: worked out: the receipt is then filed under the first value; a test that restores the file and calls `gate` again sees `receipt` where it wants `ran`
B4: worked out: the second call finds the first command's receipt
B5: worked out: after a stray commit the package is written and the exit is 0
B6: worked out: the plan file changes, and it is part of the fingerprint
B7: worked out: the line is written over an unread tree and the exit is 0
B8: worked out: the case's only fault goes unreported and the exit is 0
B9: worked out: the exit is 0 with the file still broken
B10: worked out: a second token on that line, or another file name, gives no hit where the cases want one
B11: worked out: the trace's whole-suite count is one higher than the test wants
B12: worked out: the pin looks for that sentence in the Weight passage
B13: worked out: each pin reads only between its section's bounds
G1: worked out: a second script's path makes the list two long
G2: worked out: a check that fires always adds a line, so the output is no longer the one line

### 8. Rules Carried

"Two writers in one tree" is a failure, and figures from the owner's other projects stay out (`docs/design.md` section 9): every task
A gate result read for a tree other than the one it ran on is a failure (section 9): Tasks 1 and 2
A words-only task that changed something a program reads is a failure (section 9): Task 4
A helper that a project can't run, or that does something its name doesn't say, is a failure (section 9): Tasks 1, 2 and 3
None of the subcommands commits, pushes, deletes outside the work folder or reads a secret (section 9 Part 1): Tasks 1 and 2
Standard library only, on a stock macOS `/usr/bin/python3` (section 9): Tasks 1 and 2
A plan without the new lines runs as today (section 9 Part 1, AC-11): Tasks 3 and 4
Five runs, still five (section 9 Part 2): Task 3
A faster figure is never quoted from one run (section 9): Task 6
A program disguised as Markdown is a failure (`docs/design.md` section 2): Task 3, which keeps the blocks and writes no script out of the skill
No loader token in skill text (`CONTRIBUTING.md`): Tasks 1 and 3
No line that starts with the scanner's refused keyword, this plan's code blocks included (Retro, `docs/plans/2026-12-27-half-the-waiting-round-two.md`): every task
Set a floor from the case's own history (the same Retro): Stop B
Check how agents really act in a kept trace before writing a check on it (Retro, `docs/plans/2026-12-26-timing-measure.md`): Task 3 and Stop B
A new behavior worth keeping gets a case (`CONTRIBUTING.md`): Task 4
parses a plan's task out of Markdown: uses `cut`, above, for `brief` and the same fence rule for `lint` (`skills/run-plan/scripts/foundry_run.py`)
parses shell commands in a trace: uses `commands_run` and `classify` (`evals/timing.py`)
writes a file in one step: none: searched `os.replace` and `write_atomic`; `evals/scorecard.py` has `write_atomic`, which a shipped script can't import

## Build log

Gate: the four lines in the header (expect: no failures; the skip count is the machine's)
Branch: claude/elegant-planck-b95jdx, from 8f828b1
Work dir: /home/user/the-foundry/.git/foundry-run/2027-01-01-twice-as-fast-round-a

### Progress
- Task 1: complete (from ffbd8db; gate exit 0; spec check: 5 gaps, 3 fixed, 1 declined, 1 to Task 3; adversarial: 5 bugs fixed in round 1; fix rounds: 1; AC-2, AC-5; real path AC-5: ran, receipt, ran, exit 0)
- Task 2: complete (from 13e7c02; gate exit 0; spec check: 11 findings, 5 fixed in the helper, 3 to Task 3's text, 3 accepted or parked; adversarial: 3 bugs fixed in round 1; fix rounds: 1; AC-2, AC-4; real path AC-2: the sequence, each exit 0 (by the builder); real path AC-4: no faults, and 14 faults on the older plan)
- Task 3: complete (from 4b00b31; gate exit 0; adversarial: 18 tests, no bug; fix rounds: 1; AC-3, AC-5, AC-11; real path AC-3: at Stop B, in a model session)
- Task 4: complete (from 06b1286; gate exit 0; adversarial: no bug; fix rounds: 0; AC-9, AC-10; real path AC-10: new text 1.00, old text 0.25, four runs each)
- Task 5: complete (from d226a56; gate exit 0; adversarial: no bug; fix rounds: 0; AC-12, AC-13)
- Task 6: complete (from 7249963; gate exit 0, then a receipt for the same tree; adversarial: 12 tests, no bug; fix rounds: 0; AC-12; the session's repeat of break B6 failed 2 tests and passed restored)

### Decisions made during the build
- The team here is general-purpose agents told to take `agents/architect.md`, `agents/implement.md` and `agents/test-engineer.md` as their role, on those files' models: this cloud session has no `the-foundry:` agent types.
- Ruling (run): cold read item 5 stands: `dist` leaves the helper out and an install from this repo's marketplace has it. Why: the owner's yes was to shipping the script with the plugin, and the directory is set aside. If wrong: one line of CONTRIBUTING's `git rm` and two tests.
- Ruling (run): the plan's six `not tried` values (the fingerprint and the helper, the eval graders, Task 6's wording, the validates on a `.py`, the skill path reaching Bash, Python 3.9) can't be tried before Task 1: each names the task or stop that tries it. Python 3.9 is CI's.
- Ruling (Task 1): plan line 174 reworded (the eval command named in words, not in backticks). Why: the repo scanner refuses that word right before a backtick, so the gate could not pass with the plan as written. If wrong: nothing; same meaning. [plan]
- Ruling (Task 1): the builder narrowed `test_no_skill_ships_scripts` in `tests/test_structure.py`, a test the plan did not list, to allow exactly the helper. Accepted. Why: the test forbids any script under `skills/`, which Task 1 adds on purpose. If wrong: one test to restore. [plan]
- Ruling (Task 1): the spec check ran side by side with the test round, not before it. Why: it only reads, and its gaps go to the builder before the gate either way. If wrong: tests written against code a gap then changes; the tester is resumed for those. [R5]
- Ruling (Task 1, spec finding 1, HIGH, shown by running): a receipt must not be read across a change in what git tracks. Two changes to the helper. (a) The fingerprint's record for each file gains one more field, `T` when `git ls-files` lists the name (an intent-to-add entry counts) and `U` when it is untracked: name, NUL, mode, space, blob hash, space, T or U, newline. (b) `gate`, before its first fingerprint, runs `git add -N --` on every untracked, unignored file outside the work folder (names from `git ls-files -o --exclude-standard -z`, passed as an argument list in batches), so the gate always runs on a tree whose new files git lists, which is the tree step 7 stages and commits. It stages no content and prints `gate: marked <k> new files` when k is not 0. `fingerprint`, `before` and `after` mark nothing. Why: step 7 stages before the gate so tests that read `git ls-files` see new files; without this a green receipt from before staging hides a red gate after it. If wrong: one extra gate run a task. [R6; plan]
- Ruling (Task 1, spec finding 2, MEDIUM, shown by running): when the tree can't be fingerprinted for any reason (git failing included), `gate` still runs the command, prints the tail and the `gate exit=` line, exits with the command's code, and files no receipt; a failure of the second fingerprint loses nothing of the finished run. [R7]
- Ruling (Task 1, spec finding 4, LOW): a task's entry in `state.json` always has `base` (null until `base` ran), `fix_rounds` and `held`, whoever creates it; `gate --task run` records under no task. [R8]
- Ruling (Task 1, spec finding 5, LOW): declined. `package` stages a work folder that sits unignored in the tree, as the brief says; the skill's fallback folder carries its own ignore file. [R9]
- Ruling (Task 3, from Task 1's spec finding 3): in Task 3's edit block the by-name line reads `<helper> package N --work '<work dir>' -- <paths>`, and the helper paragraph says every call carries `--work '<work dir>'`, last unless a `--` follows. Why: `--work` after `--` is taken as a path and exits 2. [R10; plan]
- Stop A, done early from a copy of the tree with Task 1's helper: a plain headless session (`claude -p --plugin-dir`) and an eval-harness session each ran the skill's PROBE line and printed `foundry_run 1`. Both print it: go on.
- Claim (Task 1): the builder's behaviours are each on its Verified line or in a test the gate ran; its "Limits to weigh" are marked read and are limits, not behaviours built on. Checked: the 370-test line (exit 0).
- Ruling (Task 1): the tester's five failing tests are real bugs, not misreads (stamps header race, task record after a gate before base, gate when git can't hash, stamp's code after SIGTERM, a name with " gone" and a line break). Fixed in round 1; the five pass unedited.
- Ruling (Task 1): break B4 did not fail the test the plan named, because the receipt is checked against the command twice; the tester added `test_two_commands_keep_a_receipt_each`, which fails on B4 alone. [plan]
- Break check (Task 1): `test_a_moved_head_is_refused_and_moved_packages_against_the_base`, the base check in `package` switched off; failed; tree restored: yes.
- The eval harness in a Linux container: its temp folder must sit outside `/tmp` (`TMPDIR` set elsewhere), since the sandbox denies writes under `/tmp` and the fixture then can't commit; it needs `bubblewrap` and `socat`; the gate needs `zsh` and an `en_US.UTF-8` locale.
- Ruling (Task 2, parked from Task 1): `gate --read` marks nothing and changes nothing: it fingerprints the tree as it stands and prints the receipt or says there is none. Only a `gate` that may run the command marks new files intent-to-add. [R11]
- Ruling (Task 2): every new file a task adds is staged by the orchestrator before the gate; a builder's own whole-gate run goes through the tree as it is (the helper's `gate` marks new files, so tests that read `git ls-files` see them). [R12]
- Ruling (Task 2): the hold starts at `brief N`, not at `before N`: from a task's brief to its complete line, rulings, notes and progress lines go to `held.md`, and `rulings.md` still gets each ruling at once. `before N` no longer sets it (setting it again is harmless). Why: a trial run of the timing case showed the spec reviewer also runs the whole gate on the tree the builder just gated; a claim-check line written into the plan between the two would change the tree and void that receipt. If wrong: a resumed session reads `held.md` for a task's lines, which `log --flush` already covers. [R13; plan]
- Ruling (Task 3): the `Gate through the helper:` line in the rules file is for anyone who runs the whole gate, the spec reviewer included. Step 4's spec-check dispatch names the rules file, and Task 3's text says so in one sentence after the `package` line: "With the helper, give qa the rules file too: its `Gate through the helper:` line reads the builder's result for this tree, so a reviewer needn't run the gate again." Its pin goes in `tests/test_twice_as_fast.py` with the others. Why: the same trial; one of four whole-suite runs a task was the reviewer's. [R14; plan]
- Ruling (Task 2, spec F1 and F2, HIGH, shown by running): `lint PLAN` takes `--git PATH` like `base`, and records the plan (and the git, when given) in the state whatever its exit code, so `ruling`, `log run --note` and `log N --progress` work before the first `base`. A later `base` keeps them unless it is given others. [R15; plan]
- Ruling (Task 2, spec F3, MEDIUM): `base N --resume` records `HEAD` as the base and the plan without checking that the tree is clean, for a work folder lost in the middle of a task. The next ruling's number is one more than the highest `[R<k>` found in the state, `rulings.md` and the build log, so a rebuilt folder never gives a number twice. [R16]
- Ruling (Task 2, spec F4, MEDIUM, shown by running): every subcommand that writes `state.json`, `rulings.md`, `rules.md`, `held.md`, `counts.md` or the plan file holds one lock for the whole of its write: `<work>/lock`, made with an exclusive create, retried for up to 10 seconds, removed at the end, and broken when older than 60 seconds. A call that can't get it exits 1 and writes nothing. `gate` and `break-run --run` don't hold it while their command runs. [R17]
- Ruling (Task 2, spec F10, LOW): a design that can't be read, or has no such section, is one lint fault line (`design: <why>: ids not checked`), and the other checks still run. [R18]
- Ruling (Task 2): accepted as built: Session alone is the window less the union of all steps; `log --complete` stamps `complete exit=0`; `--replaces` may edit a ruling already in the plan during a hold (spec F8: one more gate run). [R19]
- Ruling (Task 3, spec F5, F6, F7 and two notes): in Task 3's text, the hold runs "From `brief N` to the complete line"; the recorder's sentence says `package` closes `fix` as well as `build`, so a fix round needs `stamp --open fix` only; stamps and rulings that belong to no task (`qa`, `docs`, the lint's rulings) take `--task run` or `ruling run`; a fix batch after the last task uses the shell blocks for its package and its log line, and the helper for `gate`, `ruling run`, `log run --note` and stamps; the sentence on `log --complete` adds "It writes the code it read, green or red: read the gate's line yourself first."; and `break-run --clear` is run "when a break run made one". [R20; plan]
- Claim (Task 2): `lint` on this plan prints `lint: no faults`. Checked: ran it (exit 0); held. On the round-two plan it prints 14 faults for the missing lines and ids, as AC-4's real path asks.
- Ruling (Task 2): the tester's three failing tests are real bugs (a held line for a task not yet briefed written over its complete line; a live item that mentions "(dropped ...)" read as dropped; `times` reading fix rounds out of free text). Fixed in round 1; the three pass unedited.
- Break check (Task 2): the bad-weight lint test, the Weight check switched off; failed; tree restored: yes.
- Task 2's gate was run through the helper (`gate exit=0 (ran, 156.6s)`), and a `gate --read` after it printed the receipt. The builder had run the same gate by hand minutes before on the same tree: with the helper line in its rules that run would have been the receipt.
- Ruling (Task 3): the lint sentence in "Before Task 1" gains the git path, since `lint` is the first helper call that needs git: "Then lint the plan: `<helper> lint '<plan>'`, with `--git <path>` when this session needs another git than the one on the `PATH`." The `base` sentence keeps its own. [R21; plan]
- Claim (Task 3): every `<helper>` line in the skill text is accepted by the helper as built. Checked: the tester's test that pulls each line from the text and runs it (in the gate, exit 0); held.
- Task 3's test round found no bug. One wording gap went back as fix round 1 with R21: `break-run --run` takes the test command as one quoted argument.
- Break check (Task 3): the pin on the qa sentence of R14, the sentence taken out of the skill; failed; tree restored: yes.
- Task 3's session gate, first reading: `gate exit=0 (receipt, ...)`, the tester's closing run on the same tree, nothing run (its run took 162.4s). After fix round 1 changed the tree the gate ran: `gate exit=0 (ran, 164.9s)`.
- No spec check on Task 3: weight `contract`, text only; the final pass reads it.
- Claim (Task 4): the builder changed `tests/test_run_plan_work_folder.py`, outside its brief, because it pinned the README row the brief rewrites. Checked: read the diff; the two strings follow the new row; held. [plan]
- Task 4's test round found no bug. Its session gate read the tester's receipt and ran nothing.
- Break check (Task 4): the pins on the `words` line of the Weight paragraph, the line reworded to "all steps"; failed; tree restored: yes.
- Real path AC-10, run early on a copy of the staged tree: `run-plan-weighs-the-task`, four runs a side, three judge votes an item. New text 1.00 in all four runs. Old text (ffbd8db, with the case copied in) 0.25 in all four: items a, b and d fail, c passes.
- Ruling (Task 5): the skill's `<helper> count '<command>'` line stays as the brief has it. The test that runs every helper line gains one placeholder value, `("<command>", "echo 3")`, in `HelperLinesRunTest.fill` of `tests/test_twice_as_fast_adversarial.py`: a fixture value, not a changed expectation. Why: the test was written before that line existed. [R22]
- Task 5's builder stopped NEEDS_CONTEXT on one question (R22) and finished on the answer; not counted as a fix round. Its test round found no bug; the session gate read the tester's receipt.
- Break check (Task 5): the pins on the test-engineer's copied-value sentence, the sentence weakened; failed; tree restored: yes.
- No real-path checks before Stop A beyond those the Testing Strategy gives Tasks 1 to 3.
- Stop B, step 1 (2027-01-02): the cloud container runs Claude Code 2.1.358 on Linux, and the recorded rows are 2.1.353 on the owner's Mac, so a same-day side was run: the text just before this round (ffbd8db, a `git archive` copy; its agent and skill text is that of the 68dac1c row), not the 3.6.0 text at f36fb9e the plan named. Why: it is the text this round changed. If wrong: four runs at f36fb9e on the same machine settle it.
- Stop B, step 2: `run-plan-slow-gate`, four runs a side, old and new alternating, one at a time, nothing else running, session `claude-opus-5-5`. All eight runs scored 1.00. Seconds per task: old 260 (241.9 to 268.1), new 199.4 (193.9 to 203.9). The ranges don't overlap; the new median is 23% under the old. Model seconds 129.6 old and 132.8 new, so the gain is in the suite runs: whole-suite seconds 122.5 to 45.8, whole-suite runs per task 4 (session 1, implement 1, qa 1, test-engineer 1) to 1.5 (implement 1, test-engineer 0.5). Model share rose from 50% to 67%. Both rows are in `evals/TIMING.md` (d26d4ad).
- Stop B, step 2, read from the traces: the helper ran in all four new-text runs and in none of the old. The session's three gates were receipts in 4 of 4 runs (12 of 12); the agents' helper gates ran 6 times a run. Each task's session sequence was chosen test, edit, chosen test, edit, chosen test: the repeated break, 12 of 12, by the session's own edit and not by `break-run`. Each run had 3 `implement`, 3 `test-engineer` and 3 `qa` dispatches, as the old text had. `stamps.tsv` is in all four work folders (AC-3's first half). `### Where the time went` is not filled: the fixture ends before the retro, so that half waits for this build's own retro.
- Stop B against the plan's table: 199.4 is over 165, so the half is not reached; it is under 289, so round A gained enough and round B is the owner's to start. Against the Mac rows (330 and 321.1) the figure is not like for like: the old text itself ran at 260 here.
- Stop B, floors, set before the runs from `evals/SCORECARD.md`: 3 for `run-plan-checks-claims`, `run-plan-resume`, `test-engineer-proves-every-test` and `architect-plan-format`; 4 for every other case, the five `brainstorm` cases with no history included.
- Stop B, step 3 (27 cases, four runs each at 18b7e21, rows in `evals/SCORECARD.md`): 19 at 4 of 4. `architect-plan-format` 3 of 4 (floor 3). `architect-splits-a-breaking-change` 3 of 4 by the grader; the missed run's plan is split into "Release 1", "Release 2" and "Release 3" with versions 1.4.1 and 1.5.0, which the `two-releases` pattern doesn't read, so by hand it is 4 of 4. Six cases under their floor: `brainstorm-writes-design` 0, `frontend-honest-about-rendering` 0, `run-plan-resume` 0, `implement-test-first` 1, `test-engineer-breaks-the-code` 1, `run-plan-falls-back-from-git-dir` 2. The same six on the old text (ffbd8db), four runs each the same day: 0, 0, 1, 0, 1, 2, with the same graders missed. So they are this machine's, not this round's: in the one `implement-test-first` run read, the agent wrote the test and the fix through Bash, and the grader looks for the `Edit` tool. No wording fix was made. Not read by hand: the other misses of those six cases. The old-text results are in the work folder, not the scorecard.
- Stop B, step 4 (AC-10): `run-plan-weighs-the-task` scored 4 of 4 on the new text twice (after Task 4, and again in step 3) and 1 of 4 graders a run on the text before Task 4 (items a, b and d missed in 4 of 4).
- Stop B, error counts for this build's Tasks 1 to 5, counted by hand because the run began before the helper existed and `times` has no plan recorded: fix rounds 1, 1, 1, 0, 0; misread tests 0; rulings that corrected the plan 11 (line 174, the structure test, R6, R10, R13, R14, R15, R20, R21, R22, break B4); qa findings: after the qa pass. There is no earlier build with these counts to compare against; this is the first line of that record.
- Stop B, not done: the notes the design hopes the helper closes (26, 52, 53, 57, 60, 81) were not checked against the owner's list, which isn't in this repo.
- Claim (Task 6): README and PRIVACY say the helper deletes only inside the work folder "apart from its own temporary file when a write to the plan fails", more than the brief's wording. Accepted: the tester read the source and it is so. AC-12's second half is not shown met for the six cases under their floor on both texts; the changelog says so.

### Parked
- Task 6 (tester, read): PRIVACY.md still says "The one thing it stores is a file on your own machine", the retro file, while a run's work folder holds receipts with the end of the gate's output. Two tests pin the sentence. For the owner.
- Task 5 (tester, read): in run-plan step 5, "Its report gives..." now follows the sentence about a later task, so "Its" is loose; `count` has no standard-input form though the paragraph above offers one for quoted text; the text pins can't notice a contradicting sentence added beside a pinned one.
- Task 4 (tester, ran): `lint` faults a `Weight` or `Needs` value written in backticks, and the architect's text shows the values in backticks. A follow-up: lint strips them.
- Task 4 (tester, read): the report-to-user list and `agents/qa.md` know ids as met, not met or dropped, not `later`; the architect's real-path sentence follows the `later` sentence though a `later` id has none; the skill's description still says a test round per task.
- Task 3: `evals/timing.py` counts a `gate --read` that finds no receipt as a whole-suite run, and a ran gate plus a receipt read in one Bash call as no suite run (builder and tester, by test). Limits of the measure; in its docstring.
- Task 3: a fix batch's `gate` without `--task run` records under the last task (builder, read).
- Task 2 (spec F9, F11): `lint` reports only the first machine path in a plan and misses `-I/home/...` and `file:///Users/...`; a second `brief N` after `package N` leaves `build` open in the table. Not fixed.
- Task 2: `lint` on another plan in a live work folder replaces the run's recorded plan until the next `base` (builder, from R15). Not fixed.
- Fix batches after the last task have no helper path for `package` and the log line (R20). A follow-up.
- Task 1: `gate --read` marks new files intent-to-add like a full `gate`; a read should change nothing. Goes to Task 2's builder as a ruling.
- Task 1: the fingerprint misses files marked assume-unchanged or skip-worktree (builder, by reading). Not checked.
- qa pass, Low, not fixed: `after` misses mode changes and retargeted links; `fix_rounds` survives a new `base N`; the stop-at-first-failure check misses `-qx` and refuses `grep -x`; a `gate` on new files makes `git stash -u` fail until `git add` or `git reset`; the `[slow]` line (fixed by T6); the loader-token exemption passes the helper path in any skill; helper behaviour with no test (a corrupt `state.json`, a hold by another task, the temp file's removal, a linked `--work`); the new eval case's item a and item b can misjudge; no test ties the `evals/TIMING.md` rows to this log.
- Fix batch 1 (tester, ran): with pipefail a gate ending `| head -1` on long output exits 141 and reads red; `gate --fresh --task run` that fails leaves a task's older green entry; a `{build}` inside a longer quoted word isn't refused when the path needs quoting, and `{build}"/x"` is.
- A receipt is read across a change git normalises away (line endings). Said in the skill; not fixed in the fingerprint (qa pass, code finding 2).

### From the qa pass

- qa pass: slices code, spec, tests-and-docs; 28 findings, 26 after merging (two on `--resume` and two on `--fresh` were the same). 1 High, 16 Medium, 9 Low. Spec slice: AC-2, AC-4, AC-5, AC-10, AC-11, AC-13 met; AC-3 met by test only; AC-12 not met in full (the six cases under their floor on both texts); AC-1, AC-6 to AC-9 later.
- The High (spec 1, verified by running): the helper ran a gate or break as `bash -c`, so `false | cat` was filed as exit 0. The plan's own wording was the source.
- Stopping rule, stated before the batch: one fix batch for the High and the Mediums, one tester round on it, the gate, a rescore of the `run-plan` cases; no second review.
- Fix batch 1 (from c522bf9; builder `implement`, each code fix with its failing test first): F1 pipefail (R23); F2 `--fresh` drops the old receipt and the task's gate entry; F3 `package` ignores the user's external diff, colour and textconv; F4 named paths are literal; F5 `--resume` refuses a different recorded base (R24); F6 a quoted `{build}` is refused when the work path needs quoting (R25); F7 `--note` strips one leading dash; F8 `times` counts plan rulings filed under `run`; F9 tests for many files, a red receipt, and the no-commit test. Text: `--fresh` and `--resume` named in the skill, a `words` task with a file that isn't prose is `contract` and the search covers the code, the build log and lint come before the first ruling, `log N --flush` before the retro on an early end, `times --write` at the start of the Retro, the shell diff blocks' flags, the line-ending limit, CONTRIBUTING's brace-name sentence. Gate exit 0 (builder, 186.2 s).
- Fix batch 1, tester: no bug. Two of the builder's tests let a break through (F2's early removal, F3's colour and textconv flags); four tests added, each seen failing. The session repeated the F1 break on a scratch copy: 2 tests failed, and passed on the real tree. Gate exit 0 (tester, 194.2 s).
- Error counts for the whole build: fix rounds 1, 1, 1, 0, 0, 0 for Tasks 1 to 6; misread tests 0; rulings that corrected the plan 12 (the 11 above and R23); qa findings 26 after merging, 4.3 a task.

- Rescore after fix batch 1 (the ten `run-plan` cases, four runs each, on the fixed text): eight at 4 of 4, `run-plan-falls-back-from-git-dir` among them (2 of 4 before). `run-plan-resume` 1 of 4, `step-4` again, as on the old text on this machine. `run-plan-weighs-the-task` 2 of 4 on `item-d`: all four replies made Task 5 `contract` and sent `test-engineer`, giving the reason the fixed text now gives ("isn't prose"), and the grader wanted "because the program loads the file". The session widened the grader to take either reason; the case rerun alone: 4 of 4. The timing runs were not repeated after the fix batch: it changes no step the fixture's three tasks take, apart from pipefail on a gate with no pipe.
- The retro lines also went to the cross-project file on this cloud machine, which is discarded with it; the owner's own file has none of them.
- `times --write` was not run: this build began before the helper existed and has no plan recorded, so `### Where the time went` is still unseen in a real run.

### Retro

- architect [missed]: wrote that the helper runs a gate with `bash -c`, which drops the shell form's pipefail and files a failing piped gate as exit 0; should have carried the shell block's first line into the helper's contract (qa pass, spec finding 1; R23)
- architect [missed]: planned a fingerprint that a new untracked file didn't change; should have listed untracked files among the tree's states (Task 1, R6)
- architect [missed]: gave the helper `--fresh` and `--resume` and no sentence in the skill that names them; should have checked each option against the text that uses it (qa pass, spec findings 2 and 6)
- architect [missed]: put a line in the plan that the repo scanner refuses; should have run the gate on the plan before handing it over (Task 1, ruling on line 174)
- architect [missed]: Task 3's text needed four rulings before it matched the helper (where the hold starts, the rules file for the spec reviewer, two wordings); should have run each helper line the text names (Task 3, R13, R14, R20, R21)
- implement [missed]: built `package` on the user's diff settings and glob pathspecs, and a `--fresh` that left the old receipt; should have tried each with a hostile git config and a failed run (qa pass, code findings 1, 3 and 6)
- test-engineer [missed]: wrote no gate test with a pipe and none for a red receipt read back; should have tested the exit code through each way a gate is written (qa pass, spec finding 1, tests finding 4)
