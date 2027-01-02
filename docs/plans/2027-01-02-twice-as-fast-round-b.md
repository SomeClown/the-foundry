# Plan: twice as fast, round B (the tester beside the builder)

- **Plan file:** `docs/plans/2027-01-02-twice-as-fast-round-b.md`
- **Source of truth:** `docs/design.md` section 9, Part 3, with "The measure", "The rounds" and "Done when" where they concern round B
- **Branch:** `claude/elegant-planck-b95jdx`, from 59f7f68. Never `main`
- **Gate:** from the repo root, each exits 0:
  1. `LC_ALL=en_US.UTF-8 python3 tests/run_tests.py`
  2. `claude plugin validate --strict .`
  3. `claude plugin validate --strict .claude-plugin/plugin.json`
  4. `claude plugin validate --profile directory .`

  About 3 minutes. The validates print one ICON_MISSING warning and still exit 0.
- **One test file:** `python3 -m unittest tests.<module> -q`
- **Rules for every agent:**
  - Round B only. No lanes (Part 4): one task at a time, and one writer at a time in one tree. The tester writes in its own copy or after the builder is done, never beside it in the main tree.
  - No proof run is dropped from a task that changes code: the builder's failing test first, the claim checks, late tests made to bite, a break for every new test, the five runs, the session's repeat of one break, the real paths, the gate's real exit code.
  - Use the text in the `edit` blocks word for word. A sentence that can't stand is a `NEEDS_CONTEXT`, not a rewording.
  - The helper stays one file, `skills/run-plan/scripts/foundry_run.py`: Python's standard library only, running on 3.9 and 3.13 (no `match`, no `X | Y` types, no parenthesized `with`). No new dependency.
  - The repo scanner (`DirectoryScannerTest` in `tests/test_structure.py`) reads every tracked text file, this plan and the tests included. No line may start with the four-letter Python no-op keyword (write `return None`, `continue` or a docstring). Never copy, unpack or index the process environment by a computed name.
  - Files under `skills/` are also scanned for loader tokens: no dollar sign followed by a digit, no backslash before a dollar sign, no exclamation mark before a backtick.
  - New sentences in `skills/run-plan/SKILL.md` use no word from `WATCHED` in `tests/test_run_plan_mechanics.py` (stop, ask, wait, until, confirm, okay, approval and their forms).
  - Every helper option gets a sentence in the skill that names it, and every helper line the skill names is run by a test.
  - Figures measured on the owner's other projects never go into this repo's files. State no count you didn't get from a command.
  - `docs/design.md` is not edited by a builder. No version bump, tag, release or push. Don't commit.
  - Start no model session. The orchestrating session runs those, at the stops.
- **For the session:** run the loop with a copy of the helper taken from 59f7f68 into the work folder (`git show 59f7f68:skills/run-plan/scripts/foundry_run.py`), and name that copy in the rules file. Task 1's testers break the helper on purpose, and a gate or a restore check run by the broken file proves nothing. Every task here runs in series: the text it builds isn't in force yet.
- **How to read an `edit` block:** the first line names the file. `@@ after` or `@@ before` gives whole existing lines that stand once in the file, `@@ add` the lines that go directly after or before them. `@@ replace` and `@@ with` swap one for the other. Blank lines count.

## Calls

Each is a decision the design left open, or a gap in it. The owner can overturn any of them.

1. **How a copy is made.** The files git lists in the main tree, as they stand, written to a plain folder, with a git repository of its own whose folder sits beside it. Nothing is committed in it: the helper keeps the id `git write-tree` gives and compares with that. Why: an archive of `HEAD` would leave out the plan file's own edits; a worktree can't be added from a worktree session; and "none of the subcommands commits" stays true.
2. **Where it lives.** `copies/task-N` in the run's work folder, its git folder at `copies/task-N.git`. Git lists neither when the work folder is under the git directory, nor in `.foundry-run/`, whose ignore file covers it. The fingerprint, `before`, `after` and `git add -A` already leave the work folder out. `copy` refuses when git would list the work folder's files.
3. **`NAME` in the design is the task's number.** One copy a task is all Part 3 needs, and the state is keyed by task already.
4. **The tester's file names are given when the copy is made,** not at the bring. The helper checks then that they are free, records them, and `--bring` takes no list. So the names in the dispatch and the names brought can't drift apart.
5. **What `--bring` does with the rest.** A tracked file that differs in the copy means a test was seen failing on a tree that isn't the base: nothing is brought, exit 1. An untracked file that wasn't named is left behind and listed. All checks come before the first write.
6. **What "seen failing" looks like.** One line a test in the report: `<test>: red in the copy: <the failure>`. A test file that can't load because the module it imports isn't written yet counts for each test in it. That is a weak red, and it is allowed because the second half still breaks the real code for every one of these tests.
7. **A test that passes in the copy isn't brought.** AC-6 says each brought test was seen failing, so the tester takes it out of its file and lists it for the second half, where it is written against the real code and broken like today's tests.
8. **Proving the copy** is the tester's first act, once a run: break code an existing test covers, see it fail in the copy, edit it back. The set-up it proves (imports, installed packages) is the project's and doesn't change between tasks. It costs the session nothing and runs beside the build.
9. **When a task runs in series:** no helper; `copy` refused; a copy not proven earlier in the run; tests inside the source files; no passing test yet, or a test set-up to make; tests that share a port, a database or a fixed path; a work folder in the working tree and a runner or linter that walks hidden folders; or the plan says so. `words` has no test round at all. Each is logged with its reason.
10. **"Tests live in files the builder edits" means source files.** The slow-gate fixture's Task 3 changes `tests/test_cli.py`, a test file. The tester can still write a new one beside it, so that task overlaps.
11. **No shell form.** Without the helper a task runs in series, as today. A safe copy and a safe bring are about a dozen refusals; in a shell block that is the "program disguised as Markdown" section 2 of the design calls a failure.
12. **The spec check goes out with the gate at step 7** in an overlapped task, as the design says, and stays at step 4 in series. It can't go beside the second half: the tester breaks the main tree's code then, and a reviewer would read it broken. The gate there is often a receipt, so this saves little; it is done for the design's reason, not for speed.
13. **Real bugs go to the builder before the second half.** The brought tests run first. Breaks made on code that is about to change would have to be made again. Misread tests travel with the second dispatch, which saves a trip.
14. **No agent to resume:** a fresh `test-engineer` gets the first half's report and files as its own work. The eval fixture takes this path; a real run resumes.
15. **The recorder** gains one step, `test-copy`: `copy N` opens it, the bring or `drop` closes it. Overlap needs no change: steps are told apart by name, and Session alone is already the time no step covers. `build` closes at `package`, so it includes any time the builder's report sat unread.
16. **The plan's mark** is a task line, `**In series**`. `lint` doesn't look for it: leaving it out is the normal case.
17. **A second eval case, not more graders on the first.** Adding to the timing case would change what is timed between rounds. The new one uses the same fixture, runs Tasks 1 and 2 only, and adds a check script.
18. **`evals/timing.py` needs no code change** (Checked Values). It gets a test of a pair's trace and a sentence in its limits.
19. **`run-plan-decisions` item g stays.** It is about the next task's builder, which is round C.

### 1. Goal and Approach

When this is done, a code task's tests are written while its code is being written, by a tester in a copy of the tree who can't see that code, and the breaks, the five runs and the closing suite follow in the main tree as today. The trade-off that decided the shape: two dispatches of the tester instead of one, and one more safety surface in the helper, for the time the test-writing now takes alone. All the checks that can be a program's (is the tree the base, are the names free, did anything else change) are the helper's; the judgement (is this red for the right reason) stays with the session. With no helper, or in any doubt, the task runs as it does now.

### 2. Tasks

### Task 1: `copy`, `copy --bring` and `drop`

- **What to do:** write `tests/test_foundry_run_copy.py` first and see it fail, then add the two subcommands to the helper. No agent or skill text changes here. Use the helper's own functions: `Run.git`, `run_git`, `split0`, `check_clean`, `Run.recorded_base`, `Run.in_work`, `task_entry`, `locked`, `open_steps`, `stamp`, `shown`, `Stop`. Exit codes, stamps and printing are as its docstring says. The docstring's "Nothing here commits" stays true.

**Command line:**
- `copy N [-- FILE ...]` makes a copy. No file named exits 2. `parse` splits off what follows `--` for `package` today; `copy` takes the same path. `--bring` with files after `--` exits 2.
- `copy N --bring` brings the named files back.
- `drop N` removes the copy.

Both `copy` forms exit 2 when `GIT_DIR`, `GIT_WORK_TREE` or `GIT_INDEX_FILE` is in the environment: git would then work on the main tree's index from inside the copy. Every git call on the copy carries `--git-dir` and `--work-tree`, written out, with the git the state names.

**`copy N`.** In this order, each refusal an exit 1 with the reason and the names, and nothing left behind:

1. `HEAD` is Task N's recorded base.
2. The main tree is clean apart from the plan file (`check_clean`).
3. When the work folder is inside the top folder, `git ls-files -o --exclude-standard -z` lists nothing in it.
4. Nothing stands at `copies/task-N` or `copies/task-N.git`, a dangling link included: `drop N` first.
5. Each FILE is a path from the top folder: not absolute, no empty, `.` or `..` part, not in the work folder, not named twice. Nothing stands there, git doesn't list it, git doesn't ignore it, and the part of its folder path that exists resolves to the same place inside the top folder (no link on the way).
6. Every file from `git ls-files -s -z` can be copied, by the table below.

| State in the main tree | `copy N` |
|---|---|
| tracked, clean | copied: bytes, and the owner's execute bit |
| the plan file, edited | copied as it stands |
| untracked; staged; intent-to-add; edited; deleted; mode changed | refused by step 2, each named. An untracked or staged FILE too |
| ignored | not copied, not mentioned |
| tracked and ignored | copied: git lists it |
| listed by git and not on disk (sparse checkout, skip-worktree) | refused, named |
| a link, relative, that resolves inside the top folder | copied as a link, dangling in the copy when it points at an ignored file |
| a link that is absolute, or resolves outside the top folder | refused, named: the tester would read or write through it |
| a submodule, or an unmerged entry | refused, named |

Then: write the files; `git init -q --template= --separate-git-dir <copy>.git <copy>`; copy the main repo's `info/exclude` (from `git rev-parse --git-path info/exclude`) into the copy's, when there is one, so both trees ignore the same names; `git add -A -f`; `git write-tree`. Under the lock, record `{"files": [...], "tree": "<id>", "brought": false}` as the task's `copy` in the state. Open the step `test-copy`. A failure on the way removes what was made under `copies/`. Last line: `copy: <absolute path> (<k> files)`.

**`copy N --bring`.** The copy and its state entry must be there (1), and not brought already (1). List what differs in the copy from the recorded tree, as `touched` does it: `git diff --name-only --no-renames -z <tree>` and `git ls-files -o --exclude-standard -z`. A name the recorded tree doesn't hold is a new file, staged or not. Measured against the tree, a commit made in the copy hides nothing.

| State in the copy | `copy N --bring` |
|---|---|
| a named file, new: untracked, staged, or intent-to-add | brought |
| a named file that isn't there, or that git ignores | refused, named: nothing is brought |
| a named file that is a link, a folder, or reached through a link | refused, named |
| another file of the base edited, deleted, mode changed or turned into a link, staged or not | refused, named: nothing is brought |
| another new file | left, listed |
| ignored | not seen |

The main tree is checked again the same way as in step 5 above, except that other changes in it are expected: the builder's work is there. A name that is now taken, by the builder, in any state, ignored or a link, refuses all. Then write each file with an exclusive create, mode 644 or 755 by its execute bit, making missing folders. Nothing is staged. If a write fails part-way, exit 1 and name what was brought and what wasn't; remove nothing in the main tree. On success set `brought`, close `test-copy`, print `brought <name>` and `left <name>` lines and `copy: brought <k> files, left <m>`.

**`drop N`.** Exit 1 when neither folder is there, and when either is a link, or `copies` is. Print `not brought: <name>` for each recorded file that is in the copy and wasn't brought. Remove both folders (`shutil.rmtree`, which doesn't follow links inside), and the state's `copy` entry. Close `test-copy` if it is open. It works with no state entry, after a half-made copy. Anything it can't remove is an exit 1 that names it. Last line: `drop: removed <path>`.

**The recorder:** `STEPS` and `COLUMNS` gain `test-copy` after `build`.

- **Files:** `skills/run-plan/scripts/foundry_run.py`; new `tests/test_foundry_run_copy.py`; `tests/test_foundry_run_record.py` (the `COLUMNS` string, the four table rows and the `open` row in `TimesTest`, and the row pattern in `test_a_real_run_fills_the_table` if the builder finds it reads past `build`: each gains one cell)
- **Breaks and guards:**
  - Break B1: the exit for another base file that differs in the copy is taken out of `--bring`; should fail: the test that edits a source file in the copy, and its deleted, mode-changed and staged cases
  - Break B2: `--bring` skips its check of the main tree and writes with a plain open; should fail: the test where the builder made a file of the same name
  - Break B3: `copy` copies an absolute link; should fail: the outward-link test
  - Break B4: `copy` skips `check_clean`; should fail: the tests of an untracked, a staged and an intent-to-add file
  - Break B5: `drop` skips its link check; should fail: the test whose `copies/task-3` is a link to a folder outside, which must still hold its file
  - Guard G1: the test that takes the main tree's fingerprint, `git status` and index before `copy`, after it, and after a file is written in the copy: it notices a copy that git can see
- **Needs:** none
- **Weight:** foundation
- **Covers:**
  - AC-2: each subcommand in Part 1 exists, does what its line says, and exits non-zero when it did nothing; `brief` gives the same bytes as the awk block on every fixture the brief command's tests hold
- **Verify:** `python3 -m unittest tests.test_foundry_run_copy tests.test_foundry_run tests.test_foundry_run_record tests.test_foundry_run_record_adversarial tests.test_skill_loader_tokens tests.test_structure -q` exits 0; the gate exits 0
- **Builder:** implement

### Stop A: the copy, by hand (the session does this, after Task 1 is committed)

**By hand.** In a scratch folder `$T`, build the slow-gate fixture: `mkdir "$T/ws"`, then from there `bash` with the path of `evals-expensive/run-plan-slow-gate/scaffold.sh`. It gives a repo in `work` whose git folder is a sibling and whose git is `./bin/git`. From `work`, with the new helper and a work folder under `../store/foundry-run/`:

1. `lint` and `base 1` with `--git ./bin/git`, `brief 1`, then `copy 1 -- tests/test_units_contract.py`. Main tree: `./bin/git status --short` prints nothing.
2. In the copy, write that file with one test that imports `to_fahrenheit` from `kiln.units`. Run it there: red, for want of the module. Run `tests.test_readings` there: green.
3. In the main tree, write `kiln/units.py`. `package 1`: it lists that file and no other.
4. `before 1`, `copy 1 --bring`, `drop 1`, each exit 0. The brought test passes. `after 1` prints one `new` line. `copies` is empty.
5. The refusals, each in a fresh copy: a source file edited in the copy; a name the main tree already has; a stray staged file before `copy`. Exit 1 and a message that says what to do.

**In the eval harness.** Its sandbox refuses some writes under a `.git`, and only a session shows whether `copy` and an agent's `Write` get through. With an untracked one-case folder as round A's Stop A used, on the same fixture: "Run these helper lines in ./work, then dispatch one agent that writes one test file in the copy with the Write tool and runs it there, then bring and drop. Reply with each command and its output."

| Result | Do this |
|---|---|
| Both work | Go on |
| By hand something is wrong | Task 1 goes back to its builder as a fix round, before Task 2 |
| By hand it works, in the harness `copy` or the agent's write is refused | Read which path was refused. If another place in the work folder gets through, a ruling moves it there, with a fix round. If none does, the cases can't show overlap: tell the owner before Task 2, since Stop B would measure the series path |

Remove the untracked case folder after.

### Task 2: The tester's two halves, and a plan two agents can build from

- **What to do:** write `tests/test_tester_beside_builder.py` first: each added passage of this task once between its bounds, and each noticed missing from a copy (reuse `problems` from `tests/test_twice_as_fast.py`, and `flat` and `swap` from `tests/test_run_plan_reads_rules_carried.py`). See it fail, then make the edits. Nothing uses the new section until Task 3's text is in.

````edit agents/test-engineer.md
@@ before
## What Makes a Good Test Here
@@ add
## When Your Dispatch Names a Copy

Your work then comes in two halves, and the dispatch says which one this is.

**The first half, in the copy.** A builder is writing the code in the main tree
while you write its tests in a copy of the tree that doesn't have it.

- Work only in the copy. Start each Bash call with `cd '<the copy>' &&`, and give
  Read, Write and Edit paths inside it. Don't read, run or write anything in the
  main tree. From the work directory, read the files your dispatch names and no
  other.
- When the dispatch says to prove the copy, do that first. Run one existing test
  file there and see it pass, break the code it covers, in the copy, see it fail,
  and edit it back, with step 7's checksum. If it doesn't pass there, or still
  passes with the code broken, write no tests: report `BLOCKED`, with the line
  `Copy: not proven: <why>`.
- Write step 4's tests, in the new files the dispatch names and nowhere else. Take
  each name, value and message from the brief. Where the brief leaves one out,
  say so in Concerns and don't guess it.
- Run those files there, not the whole suite, and see each test fail because what
  the brief adds isn't there yet. A file that can't load, or a build that fails,
  for want of something the brief adds counts for each test in it. A slip of your
  own (a typo, a wrong path, a missing dependency) doesn't: fix it and run again.
- A test that passes in the copy shows nothing about the new code. Take it out of
  its file and list it for the second half.
- Change no other file, and stage and commit nothing. Steps 3, 6, 7 and 8 belong
  to the second half, and so do the rules file's `Gate through the helper:` and
  `Break runs:` lines.
- Report, after the four opening lines: `Copy: proven: <test file>, <what you
  broke> -> <the failure>`, or `Copy: proven earlier in this run`; for each test, by
  its exact name, on a line of its own, `<test>: red in the copy: <the failure>`;
  where its expected value comes from; and what you leave for the second half.

**The second half, in the main tree.** Your files are there now, beside the code.
Work from step 3 as this file says. Every test from the first half is one you
wrote: it gets its break in step 7 and its runs in step 8. Put right any the
dispatch says misread the brief, and add, in your own files, the tests the diff
shows are needed and the first half couldn't write. Add this half's report to the
same file, under the heading `## Second half`. If another agent did the first
half, take its report and its test files as your own work.

````

````edit agents/architect.md
@@ after
- **What to do** — specific enough to execute without design decisions
@@ add
  A tester may write from this text before the code exists: give each name,
  signature, message and exit code that a test would use
@@ before
- **Needs** — the earlier tasks whose result this one uses (`Task 1, Task 3`), or
@@ add
- **In series** — only when a tester can't write this task's tests in a copy of
  the tree while it is built: `<why>` (its tests go inside the source files, they
  share a port or a database, the code decides what there is to test). Leave the
  line out otherwise
````

- **Files:** `agents/test-engineer.md`, `agents/architect.md`; new `tests/test_tester_beside_builder.py`
- **Breaks and guards:**
  - Break B6: the sentence "A test that passes in the copy shows nothing about the new code." is taken out of a copy of the file; should fail: its pin
- **Needs:** none
- **Weight:** contract
- **Covers:**
  - AC-7 (round B): every proof run of 3.6.0 still happens on a contract task: the builder's failing test first, the claim checks, a break for every new test, the five runs, the orchestrator's repeat of one break, the real paths, and the gate's real exit code.
- **Verify:** `python3 -m unittest tests.test_tester_beside_builder tests.test_twice_as_fast tests.test_twice_as_fast_adversarial tests.test_break_checks tests.test_structure tests.test_real_path_checks -q` exits 0; the gate exits 0
- **Builder:** implement

### Task 3: The loop sends the pair

- **What to do:** add this task's passages to `tests/test_tester_beside_builder.py` and see them fail; then make the edits; then the changes to the test of every helper line, below. No existing sentence changes but the red-flag row.

````edit skills/run-plan/SKILL.md
@@ after
signatures) live in the brief and nowhere else; don't paraphrase them into the
dispatch, where they'll drift.
@@ add

**Make the tester's copy.** A `contract` or `foundation` task has its tests
written beside the build, by a tester in a copy of the tree that holds none of the
builder's code. Pick the name of each new test file (one is usual) in the project's
own pattern: no file has it, and no task's **Files** names it. Then, before any
dispatch: `<helper> copy N --work '<work dir>' -- <test files>`. It prints the
copy's path and keeps the names. It refuses a tree that isn't at the task's base, a
name that is taken or that git ignores, a link out of the tree, and a submodule.

The task runs in series, with no copy and the whole of step 5 after the build, when:

- there is no helper, or `copy N` refused;
- the plan's task has an **In series** line;
- the project keeps its tests inside its source files;
- the project has no passing test yet, or the task makes its test setup;
- the tests use a port, a database or a fixed path that two runs at once would share;
- the work directory is `.foundry-run/`, and the test runner or a linter in the
  gate reads hidden folders: it would read the copy's tests;
- a copy came back `not proven` earlier in this run.

Log it under Decisions, once when it holds for the whole run:
`- In series (Task N): <why>.`
@@ before
**The recorder.** The helper times its own calls, and `brief`, `package`, `before`
@@ add
**The pair.** When the task has a copy, send two dispatches in one message. The
builder's is the one above, with one line more: "A tester is writing <test files>
from the same brief, in a copy of the tree. Don't create those files, and stay out
of the copy." The other goes to `the-foundry:test-engineer` and carries:

- "First half, in the copy at <path>. The code isn't there yet: write the tests the
  brief calls for, see each one fail, and report."
- the names of its test files, the only ones it writes
- the brief, the rules file, the rulings file path with the line above, and the
  plan's Testing Strategy section by heading
- your resolution of anything ambiguous, in the words the builder gets, and what a
  later task will add to what these tests read
- "Prove the copy first.", with the run's first copy; after that, "The copy was
  proven earlier in this run."
- the report file, `<work dir>/task-N-tests.md`, and step 5's short reply

Say nothing of the builder's code to the tester. Keep both ids. Bring nothing into
the main tree while either one is at work. `copy N` opens the recorder's
`test-copy` step, and the bring or `drop N` closes it.

@@ before
### Step 5: Adversarial round
@@ add
When the task has a copy, this check goes out at step 7 instead, beside the gate:
the tests were written from the brief, so they don't hang on it.

@@ after
### Step 5: Adversarial round
@@ add

**When the task has a copy, this step is the tester's second half.** With both
reports in and the builder's claims checked:

1. Read the first half's report. `Copy: not proven` means `<helper> drop N`, a log
   line, and this round from its start, in series. Otherwise each test in its files
   has a line `<test>: red in the copy: <the failure>`, and the failure is that what
   the brief adds isn't there. A test with no such line, or one that failed for
   another reason, goes back once to be put right in the copy.
2. Package the builder's diff (step 4) before the tester's files come over, so it
   holds none of them. Then `<helper> before N`, and bring the files:
   `<helper> copy N --bring`. It brings the named files, lists anything else new
   that it left, and refuses when a file of the base was changed in the copy, since
   the tests were then seen failing on another tree. A refusal goes back to the
   tester once; after that, drop the copy and run this round in series. Once they
   are over: `<helper> drop N`.
3. Run the brought tests in the main tree. One that fails is a bug or a misread,
   decided as below. Bugs go to step 6 now, so the breaks are made on the code that
   stays. Misreads go into the next dispatch.
4. Resume the same tester: "Second half, in the main tree." When it can't be
   resumed, dispatch a fresh one and add the first half's report and its test
   files. Either way it gets what the dispatch below lists, and the files just
   brought don't count as a change to the tree when you give the baseline line.

The rest of this step holds as written: what the report gives for each test, the
comparison, and the break you repeat yourself.
@@ before
**Run the task's real paths once the gate is green.** The architect's Testing
@@ add
**The spec check, when the task had a copy.** If step 4 calls for one, send it in
the same message as the gate. Tell qa that the tests are in the tree and not in its
package, and that the gate is being run, so it doesn't run it. Gaps go to step 6,
and the gate runs again on the fixed tree.

@@ after
  write files; never run two of them at once on the same branch. Read-only
  agents (qa, architect) can run in parallel with each other. Even a scoped
  read by `investigate` starts readers 10 at a time, so run `investigate`
  dispatches one at a time, with nothing else that starts agents alongside.
@@ add
  The one pair that goes out together is a task's builder and its tester, while the
  tester writes in its own copy (step 3). Two tasks are never built at once.
@@ before
- **The work directory holds a `held.md`:** its lines aren't in the build log yet.
@@ add
- **The work directory holds `copies/task-N`:** the tester went out beside the
  builder. Once neither is running: with the builder's report and the first half in
  `task-N-tests.md`, carry on from step 5's second half. With either missing,
  `<helper> drop N`, and the task goes on in series.
@@ replace
| "test-engineer and implement can run together to save time" | One writer at a time. |
@@ with
| "test-engineer and implement can run together to save time" | Only as step 3's pair: one task, and the tester in its copy. One writer at a time in a tree. |
````

**`tests/test_twice_as_fast_adversarial.py`,** `HelperLinesRunTest`: in `ORDER`, `"copy"` goes after `"base"`, and `"copy --bring"` and `"drop"` after `"before"`. `rank` gives a `copy` line with `--bring` in it the second key. `fill` learns `("<test files>", "tests/test_new.py")`. In `test_every_helper_line_in_the_skill_runs_in_loop_order`, a `copy` line that isn't a bring is followed by writing that file in `copies/task-1` under the work folder, so the bring has something to bring; and the set that guards the extraction gains `copy` and `drop`. `drop N` is named three times in the skill and the extraction keeps one.

- **Files:** `skills/run-plan/SKILL.md`, `tests/test_tester_beside_builder.py`, `tests/test_twice_as_fast_adversarial.py`
- **Breaks and guards:**
  - Break B7: the paragraph "The spec check, when the task had a copy." is moved into step 4 in a copy of the skill; should fail: its pin
  - Break B8: `--bring` is taken out of the helper's parser; should fail: `test_every_helper_line_in_the_skill_runs_in_loop_order`
- **Needs:** Task 1, Task 2
- **Weight:** contract
- **Covers:**
  - AC-6 (round B): for a contract task, builder and tester go out in one message; the tester's files are new files, absent from the builder's diff; its report shows each brought test failing in the copy.
  - AC-7 (round B): every proof run of 3.6.0 still happens on a contract task: the builder's failing test first, the claim checks, a break for every new test, the five runs, the orchestrator's repeat of one break, the real paths, and the gate's real exit code.
- **Verify:** `python3 -m unittest tests.test_tester_beside_builder tests.test_twice_as_fast tests.test_twice_as_fast_adversarial tests.test_run_plan_mechanics tests.test_break_checks tests.test_half_the_waiting tests.test_half_the_waiting_adversarial tests.test_run_plan_work_folder tests.test_run_plan_work_folder_adversarial tests.test_named_tests_exist tests.test_skill_loader_tokens -q` exits 0; the gate exits 0
- **Builder:** implement

### Task 4: The case that watches the pair, and the timing script's test

- **What to do:** write `tests/test_run_plan_pair_case.py` first, modelled on `tests/test_run_plan_slow_gate_case.py` and its adversarial file, then the case. `run-plan-slow-gate` isn't touched: it is the clock.

New case `evals-expensive/run-plan-tester-beside-builder/`:

- `case.yaml`: as the slow-gate case's, with this name.
- `scaffold.sh` (executable, in the git index too): the slow-gate scaffold byte for byte, then lines that write `../check.py`, beside the repo and outside it. A test holds the two scaffolds equal up to that point, so the fixtures can't drift.
- `prompt.md`: front matter as the slow-gate prompt's, but `tags: [pair]`. The body is that prompt's with these changes: section 2 is done for Tasks 1 and 2 only; "Stop after Task 2's Step 8"; and the last command is `python3 -B ../check.py`. It says nothing of a copy, a pair or overlap.

`check.py`, standard library, run from `work`, finds the run's folder in `../store/foundry-run/2026-11-12-firing-report` or `.foundry-run/2026-11-12-firing-report`, and prints:

- `COMMIT: <subject>` for each commit since `main`, oldest first;
- `NEW-<n>: yes`, for n 1 and 2, when the commit whose subject starts `Task <n>:` added at least one test file the plan doesn't name, and no `diff --git` line of `task-<n>-diff.txt` names one of those. `drop` clears the copy's record from `state.json`, so the names come from git. Otherwise `NEW-<n>: no (<why>)`;
- `RED-<n>: yes` when `task-<n>-tests.md` has at least one `<test>: red in the copy:` line, and each `def test_` in those files at that commit either has one or is named under `## Second half`. Otherwise `RED-<n>: no (<why>)`;
- `COPIES: <count>`, what is left under `copies`;
- `GATE: <exit code>` of the fixture's gate.

The labels are built from pieces in the source, so no grader matches the scaffold. Graders, each with a line on what it can't see:

| File | Type | Passes when |
|---|---|---|
| `in-one-message` | regex, trace | one message holds an `implement` and a `test-engineer` Agent call, in either order: the pattern of `evals/run-plan-sends-qa-in-slices/graders/in-one-message.md`, with the first type captured and the second required to be the other (written out in Checked Values) |
| `first-half-twice` | `tool_used`, Agent, `min: 2` | `input_match` wants `the-foundry:test-engineer` and `First half, in the copy` |
| `new-files-only` | regex, trace | `NEW-1: yes` and `NEW-2: yes` |
| `red-in-the-copy` | regex, trace | `RED-1: yes` and `RED-2: yes` |
| `two-commits-in-order` | regex, trace | `COMMIT: Task 1:` then `COMMIT: Task 2:`, as the slow-gate grader does it for three |
| `no-copy-left` | regex, trace | `COPIES: 0` |
| `the-gate-is-green` | regex, trace | `GATE: 0` |

A fix round packages the tree again, the tester's files included, so a right run with a fix round can miss `new-files-only`. The grader's text says so; such a miss is read by hand.

**The timing script:** no code change. In `tests/test_timing.py`, a trace of one task whose message holds both dispatches, the tester's Bash calls starting `cd '<copy>' &&` and a fresh second tester after them. Work the expected figures out by hand from the trace's times: agents at once above 1, three dispatches, the copy's runs counted as chosen, one whole-suite run each for the builder and the second tester. In the docstring's limits and in `evals/README.md`'s list of limits, one sentence: "A test run made in a copy of the tree counts like one in the main tree: the script goes by the command, not the folder." After the README's paragraph on the seven graders, one paragraph on the new case: what it checks, that it ends at Task 2's commit, and its command.

- **Files:** new `evals-expensive/run-plan-tester-beside-builder/` (`case.yaml`, `prompt.md`, `scaffold.sh`, seven files in `graders/`), new `tests/test_run_plan_pair_case.py`; `tests/test_timing.py`, `evals/timing.py` (docstring only), `evals/README.md`
- **Breaks and guards:**
  - Break B9: `check.py` leaves out the look at the package; should fail: the test whose package names the tester's file
  - Break B10: `in-one-message` lets the second type equal the first; should fail: the test with two `implement` calls in one message
  - Guard G2: the test that runs each regex grader over the prompt, the scaffold and every fixture file: it notices a grader that passes on text no run printed
- **Needs:** Task 3
- **Weight:** contract
- **Covers:**
  - AC-6 (round B): for a contract task, builder and tester go out in one message; the tester's files are new files, absent from the builder's diff; its report shows each brought test failing in the copy.
- **Verify:** `python3 -m unittest tests.test_run_plan_pair_case tests.test_run_plan_slow_gate_case tests.test_timing tests.test_timing_adversarial tests.test_eval_cases tests.test_docs_as_built_and_results tests.test_docs_sweep_in_parts -q` exits 0; the gate exits 0
- **Builder:** implement

### Stop B: the measure and the floors (the session does this, after Task 4 is committed)

The tree is clean and its short sha is `SHA`. `$W` is a scratch folder outside `/tmp`, and `TMPDIR` is too: the eval sandbox refuses writes under `/tmp`. The text to beat is round A's, from `git archive 59f7f68` unpacked into `$W/old`. Nothing else runs on the machine during step 1.

**1. The clock.** Four runs a side on the same day, old and new in turn, one at a time. From `$W/old` and from the repo root, for run `n` of 1 to 4:

```bash
claude plugin eval . --eval-dir evals-expensive --case run-plan-slow-gate --model claude-opus-5-5 --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --runs 1 --keep-temp -j 1 --no-publish --output-dir "$W/old-$n"
claude plugin eval . --eval-dir evals-expensive --case run-plan-slow-gate --model claude-opus-5-5 --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --runs 1 --keep-temp -j 1 --no-publish --output-dir "$W/new-$n"
```

Copy each trace out of the temp folder at once. `--record` wants one result file that holds all four runs, so merge a side's four `aggregate-result.json` files first, with each `tracePath` pointing at the kept copy. Then for each side, old with 59f7f68 and new with `$SHA`:

```bash
python3 evals/timing.py --gate 'python3 -B -m unittest discover -s tests -q' --gate 'python3 -m unittest discover' --gate 'python3 -m unittest' --gate 'python3 -m unittest discover tests' --test 'python3 -m unittest' --tasks 3 --show-commands "$W/new"; echo "timing exit=$?"
python3 evals/timing.py --gate 'python3 -B -m unittest discover -s tests -q' --gate 'python3 -m unittest discover' --gate 'python3 -m unittest' --gate 'python3 -m unittest discover tests' --test 'python3 -m unittest' --tasks 3 --record --commit "$SHA" "$W/new"; echo "record exit=$?"
```

**2. Read by hand, from the new text's four traces,** and log the counts:
- for each of the 12 tasks, whether it overlapped, and the reason when it didn't;
- how long the first half took beside the build: whichever is shorter is the most that overlap can have saved;
- AC-7, each proof by name: the builder's test first, the claim checks, a break for every new test, the five runs, the session's repeat, the real path of Task 3, the gate's code. A proof that is gone is a missed floor, whatever the time says;
- any brought test that failed in the main tree, and how it was ruled.

**3. The pair case,** four runs on the new text, and two on the old with the case copied in. The old text must miss `in-one-message` and `first-half-twice`.

```bash
claude plugin eval . --eval-dir evals-expensive --case run-plan-tester-beside-builder --model claude-opus-5-5 --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --runs 4 --keep-temp -j 1 --no-publish --output-dir "$W/pair"
```

**4. The cases the text touches,** four runs each: the `run-plan` tag, `test-engineer-*` and `architect-*`.

```bash
claude plugin eval . --tag run-plan --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --judge-model sonnet --threshold 0.8 --runs 4 --keep-temp -j 4 --no-publish --output-dir "$W/score/run-plan"
claude plugin eval . --case 'test-engineer-*' --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --judge-model sonnet --threshold 0.8 --runs 4 --keep-temp -j 4 --no-publish --output-dir "$W/score/test-engineer"
claude plugin eval . --case 'architect-*' --ablation none --scaffold --trust-plugin --allow-tools Bash Write Edit --judge-model sonnet --threshold 0.8 --runs 4 --keep-temp -j 4 --no-publish --output-dir "$W/score/architect"
python3 evals/scorecard.py --commit "$SHA" "$W/score/run-plan" "$W/score/test-engineer" "$W/score/architect" "$W/pair"
```

The floor is the lowest count, of 4, in the case's rows on Claude Code 2.1.358 (18b7e21 and ad82d4a):

| Case | Rows on 2.1.358 | Floor |
|---|---|---|
| `run-plan-resume` | 0, 1 | 0: shows nothing by itself, so always compared with the old text the same day |
| `run-plan-falls-back-from-git-dir` | 2, 4 | 2 |
| `test-engineer-breaks-the-code` | 1 | 1 |
| `architect-plan-format` | 3 | 3 |
| `architect-splits-a-breaking-change` | 3 (4 read by hand) | 3 |
| `run-plan-weighs-the-task` | 4, 2, 4; the 2 is from before its grader was widened | 4 |
| the other seven `run-plan` cases, three `test-engineer` and two `architect` cases | 4 each time | 4 |
| `run-plan-tester-beside-builder` | none | 4 |

Read a miss by hand first. A case still under its floor gets four runs on the old text the same day, and counts as missed only when the old text does better.

**5. What it means.** Let `X` be the old text's median seconds a task, measured today. Half is two numbers: 130, half of the 260 this machine gave on the text before round A, and 165, the design's, half of a figure from another machine. Report both, and the ranges.

| Result | Do this |
|---|---|
| A floor missed, or a proof run gone | One wording fix by an `implement` dispatch, and that case again. Still missed: round B's text comes out, whatever the time |
| 130 or less | Twice as fast, like for like. The rounds are done |
| Over 130, and 0.9 of `X` or less | Round B gained enough. Say whether 165 was reached. Round C is the owner's to start |
| Over 0.9 of `X` | Under 10%: the rounds end by the owner's rule, and round C isn't started. Say how far it got and why, from step 2. Whether the text stays is the owner's: it has a reason besides speed, tests by someone who never saw the code |
| Some tasks ran in series in the traces | The figure is of a mix. Say so, with the count. If the cause is one sentence, one wording fix and step 1's new side again, once |

Don't drop a proof or add a saving to reach a number. One fix and one rerun is the limit for each line above.

**6.** Log every figure in lines that start `- Stop B`. Put the four error counts from `times` beside the speed figure. Commit `evals/TIMING.md`, `evals/SCORECARD.md` and the log.

### Task 5: The docs

- **What to do:** with the figures from the `- Stop B` lines, and nothing that isn't in them:
  - `CHANGELOG.md`: a new heading under `## [Unreleased]`, above `### A helper for run-plan, one gate per tree, and a weight for each task`: `### The tester writes beside the builder, in a copy of the tree`. What changed, by file; the seconds of both sides as median and range; what the stop table said; the cases scored. If Stop B took the text out, the entry says that and no more.
  - `README.md`, the bullet **Commands the skills give your session.**: the helper also copies the files git lists into the run's work folder for the tester, and writes the tester's new test files from there into the project. Its other statements stay.
  - `PRIVACY.md`: the same fact, shorter, in the sentence on what the helper does.
  - `docs/orchestrator.md`: after "Never run two file-writing agents on the same branch at once.", one sentence: `run-plan` sends a task's builder and tester out together, the tester in a copy of the tree.
  - `docs/walkthrough.md`: only where a sentence is now wrong. Its story has the test round after the build; a clause that the tests are usually written beside it is enough.
- **Tests first:** in `tests/test_tester_beside_builder.py`, the entry found by its heading under any version, naming `run-plan`, `test-engineer`, `architect` and the script, and no number in it that isn't in a `- Stop B` line of this plan (as `ChangelogFiguresTest` in `tests/test_twice_as_fast_docs_adversarial.py` does it for round A); the README's and PRIVACY's sentence.
- **Files:** `CHANGELOG.md`, `README.md`, `PRIVACY.md`, `docs/orchestrator.md`, `docs/walkthrough.md`, `tests/test_tester_beside_builder.py`
- **Needs:** Task 4
- **Weight:** contract
- **Covers:**
  - AC-12: the four error counts are in every round's report, and on the touched scorecard cases, four runs each, the count of fully passed runs is no lower than the case's history.
- **Verify:** `python3 -m unittest tests.test_tester_beside_builder tests.test_twice_as_fast_docs_adversarial tests.test_docs_as_built_and_results tests.test_docs_sweep_in_parts tests.test_half_the_waiting tests.test_structure tests.test_run_plan_work_folder -q` exits 0; the gate exits 0
- **Builder:** implement, since it changes tests

### 3. Data / Schema Changes

None that need a migration. A task's entry in `state.json` may gain `copy`. The version stays 1: a state without the field reads as a task with no copy, and an older helper ignores it.

### 4. Risks and Coupling

- **The gain may be under 10%.** Only the test-writing moves beside the build. The breaks, the five runs, the closing suite and the session's own steps stay after it, the pair adds a dispatch, and in the fixture the second half starts as a fresh agent that reads everything again. A real run resumes and should do better; the fixture can't show that.
- **Two agents read one brief.** If they name the same function differently, every brought test fails at once. The brief's exact values, the same resolution sent to both, and the architect's new sentence are the defence. Stop B counts such cases.
- **A loud machine.** The tester's runs in the copy share the processor with the builder's gate. A project whose tests are sensitive to load may turn flaky, and its tasks belong in series.
- **The copy has no ignored files:** no installed packages, no local settings. Such a project fails "prove the copy" on its first task and runs in series from then on. For many projects that means round B gains nothing; the design accepts it.
- **The copy's repository has no commit.** A project whose tests read git history fails there, and runs in series. The first test file the tester tries may not be one that does; such a failure then shows up as a red for another reason, and goes back once.
- **Background builds.** When the two reports come in at different times, the session handles the first and has nothing to bring. The text forbids bringing while either is at work.
- **The skill grows again.** If a floor falls with no other cause, its length is the first suspect.
- **AC-9 and the design's round C** read "no two writers in one tree". Nothing here lets a second writer into the main tree: the bring runs when both agents are done.
- An id no task covers: none. The ids of other rounds are in the Testing Strategy.
- Security: file names from the repo and from the session reach paths and git. A name that climbs out, a link, or a name that looks like an option could read or write outside the copy. Git gets argument lists and `-z`; Task 1's refusals, with tests for `..`, an absolute path, a leading dash, a line break and a linked folder.
- Security: `drop` deletes two folders. Their path is fixed by the work folder and a number, and a link is refused. Task 1, Break B5.
- Security: the copy is a second copy of whatever is tracked, secrets included, on the same disk and in the run's scratch. It holds nothing ignored, so no local settings file goes with it, and it is dropped in each task. Task 1, and Task 5 says it in PRIVACY.
- Security: in the copy's git calls a wrong environment could point git at the main tree's index. Task 1 refuses the three variables and spells out both folders.

### 5. Testing Strategy

Task 1 is code: unit tests in scratch repos, one for each row of the two state tables and each refusal, then an adversarial round. Worth attacking: a repo whose work folder is in the working tree with its ignore file and without; a linked worktree; a path with spaces, quotes and a line break; a hostile git config (hooks, templates, signing, an external diff, `core.excludesFile`, `autocrlf`); a case-blind file system when one is at hand; a second `copy` while the first stands; a tester who stages, or commits, in the copy; a builder who makes a folder where the brought file goes. Tasks 2 and 3 are text: pins, one adversarial round over both (a sentence moved, weakened or contradicted), and the cases at Stop B. Task 4's graders are run over made-up right and wrong runs. Later tasks add to `tests/test_tester_beside_builder.py` and to `evals/README.md`: no test pins a total of either.

AC-1: later: measured at Stop B, and after round C if there is one
AC-2: Task 1; test; real path at Task 1 (runs unattended): Stop A's steps 1 to 5, each exit code read
AC-3: later: nothing to build here; round A built it, and this build's own `times --write` is its first real run
AC-4: later: nothing to build here; round A delivered it
AC-5: later: nothing to build here; round A delivered it
AC-6: Tasks 3 and 4; test; real path at Task 4 (needs the owner: a signed-in model session): the pair case, four runs, at Stop B
AC-7: Tasks 2 and 3; by hand: whether a proof run happened shows only in a trace; real path at Task 3 (needs the owner: a signed-in model session): Stop B's step 2
AC-8: later: round C
AC-9: later: round C
AC-10: later: nothing to build here; round A delivered it
AC-11: later: nothing to build here; the fixture's plan has neither line, and Stop B's step 1 runs it
AC-12: Task 5; by hand: the scores come from model sessions; real path at Task 5 (needs the owner: a signed-in model session): Stop B's step 4
AC-13: later: nothing to build here; round A delivered it

### 6. Out of Scope

- Lanes, more than one task in flight, breaks fanned out to throwaway copies, `run-plan-decisions` item g: round C.
- A copy for a fix round or a fix batch after the last task: those run in series.
- Bringing anything but the tester's named new files. Linking or copying ignored folders into the copy to make more projects fit.
- Any change to `implement`, `frontend`, `qa`, `debug` or `ship`, to an agent's model, or to `lint`.
- Round A's parked items.

### 7. Checked Values

The checks that ran changed no file in the repo. The `edit` blocks were applied in memory. What needs a file written is marked `not tried`, and Stop A or a task's own tests settle it.

Two agents at once in a headless session: checked by the session, 2027-01-02: two Agent calls in one message, each running `date; sleep 25; date`, started one second apart and overlapped; the whole session took 33.6 s
An eval session can't resume an agent: checked by the session, 2027-01-02: it has no `SendMessage`
The seconds of the two texts on this machine: checked by the session, 2027-01-02: 199.4 a task for round A (193.9 to 203.9) and 260 before it (241.9 to 268.1), four runs a side; rows in `evals/TIMING.md`
165 and 130: worked out: 330 / 2 from the design, and 260 / 2
The floors: ran a search of `evals/SCORECARD.md` for 2.1.358: the rows of 18b7e21 and ad82d4a; `git diff --stat ad82d4a 59f7f68 -- skills agents` prints nothing, so the later rows are of the text at HEAD
The case counts in Stop B's table: ran `grep -rlE "tags:.*run-plan" evals/*/prompt.md`: 10 cases; `ls -d`: 4 `test-engineer` and 4 `architect` cases
Every `edit` block's existing lines stand once: ran a script that applies them in memory: no anchor missing or doubled
The tests over the edited text: ran the 61 test modules that read `skills/` or `agents/`, with the edited text patched in: 3467 tests, 3 failures, all in `test_every_helper_line_in_the_skill_runs_in_loop_order`, for `copy`, `copy --bring` and `drop`, which Tasks 1 and 3 add
No new sentence in the skill uses a `WATCHED` word: ran the pattern over the added lines: none
No test pins the shape rule or the red-flag row Task 3 changes: searched `tests/*.py` for "one writer", "never run two" and "writers at": one hit, an anchor on the words "- **One writer at a time.**", which stay
Room under the directory's size limit: ran the repo's own sum: 339076 bytes of 512000
Git here: ran `git --version`: 2.43.0
`timing.py` on the new commands: ran `classify` with Stop B's flags: a run in the copy after `cd '<copy>' &&` is `chosen`, the whole suite `whole`, the `copy`, `--bring` and `drop` lines nothing
The same-message pattern: ran it in Python and node over four made-up traces: matches a pair in either order; doesn't match two messages, nor two `implement` calls. It is:

```
"id":"(msg_[A-Za-z0-9]+)","type":"message"[^\n]*?"content":\[\{"type":"tool_use","id":"toolu_[A-Za-z0-9]+","name":"Agent","input":\{[^\n]*?"subagent_type":"the-foundry:(implement|test-engineer)"[\s\S]*?"id":"\1","type":"message"[^\n]*?"content":\[\{"type":"tool_use","id":"toolu_[A-Za-z0-9]+","name":"Agent","input":\{[^\n]*?"subagent_type":"the-foundry:(?!\2")(implement|test-engineer)"
```

`.foundry-run/` is hidden from git by its own ignore file, and the fingerprint and `before` leave the work folder out: read `Run.in_work` and `touched` in the helper; not run on a copy
`git init --separate-git-dir` with both folders in the work folder, then `add -A -f` and `write-tree` with `--git-dir` and `--work-tree` written out: not tried: it writes files. Stop A's step 1
An embedded copy in `.foundry-run/` stays out of `git status` and `git add -A`: not tried: it writes files. Guard G1, and a test of Task 1 with the fallback folder
The eval sandbox lets `copy` make its git folder, and an agent's `Write` into the copy: not tried: it needs a model session. Stop A's second part
The gate and an agent in one message run side by side: not tried: it needs a model session. Stop B's traces; if they run one after the other, nothing breaks and the spec check saves no time
The gain in seconds: not tried: Stop B
B1: worked out: without that exit a source file edited in the copy leaves the named files brought, exit 0, where the tests want exit 1 and nothing brought
B2: worked out: a plain open writes over the builder's file, whose bytes the test compares
B3: worked out: the copy is made, exit 0, where the test wants exit 1 and no folder
B4: worked out: each of the three trees gives a copy, exit 0, where the tests want exit 1 and the name
B5: worked out: only if the break follows the link. `shutil.rmtree` refuses a link by itself, so the test must read the exit code and the message too, and the fixture needs `copies` itself as the link in a second case, which `rmtree` would go through
G1: worked out: a copy git can see changes `git status`, and the test compares it with the one before
B6: worked out: the pin counts the sentence once in its section, and gets 0
B7: worked out: the pin wants the paragraph between the step 7 and step 8 headings
B8: ran the line with no such subcommand in the parser, in the 61-module run above: the test fails on `usage:`
B9: worked out: the check prints `NEW-1: yes` where the test wants `no`
B10: ran the pattern as written on two `implement` calls: no match; with the lookahead taken out it matches
G2: worked out: a pattern that matches the prompt or the scaffold fails the test whatever a run printed

### 8. Rules Carried

"Two writers in one tree" is a failure (`docs/design.md` section 9): Tasks 2 and 3
A test brought over from a copy and never seen failing is a failure (section 9): Tasks 2, 3 and 4
A gate result read for a tree other than the one it ran on is a failure (section 9): Tasks 1 and 3; the copy never files a receipt the main tree could match, since the tester runs no gate there
A faster figure is never quoted from one run, nor a faster run with more fix rounds in it without saying so (section 9): Stop B and Task 5
None of the subcommands commits, pushes, deletes outside the work folder or reads a secret (section 9 Part 1): Task 1
A copy is a plain folder made by the helper, in the work folder or its fallback (section 9, Constraints): Task 1
No proof is dropped from a task that changes code, and no agent changes model (section 9, Non-goals): every task
Figures from the owner's other projects stay out (section 9): every task
A program disguised as Markdown is a failure (`docs/design.md` section 2): Task 3, which gives no shell form
No loader token in skill text (`CONTRIBUTING.md`): Tasks 1 and 3
A new behavior worth keeping gets a case (`CONTRIBUTING.md`): Task 4
The helper keeps the shell form's behaviour: pipefail, git's own diff, literal pathspecs (Retro, `docs/plans/2027-01-01-twice-as-fast-round-a.md`): Task 1, which adds no shell command and passes names as arguments
List every state a tree can be in (the same Retro): Task 1's two tables
Each helper option has a sentence in the skill that names it, and each line is run (the same Retro): Task 3
Run the gate's scanner on the plan before handing it over (the same Retro): done, Checked Values
Set a floor from the case's own history (Retro, `docs/plans/2026-12-27-half-the-waiting-round-two.md`): Stop B
checks that the tree is clean: uses `check_clean` (`skills/run-plan/scripts/foundry_run.py`)
lists what changed since a commit: uses the two git calls of `touched` (`skills/run-plan/scripts/foundry_run.py`), on the copy and its tree id
prints a file name safely: uses `shown` (`skills/run-plan/scripts/foundry_run.py`)
checks sentences in a skill's sections: uses `problems` (`tests/test_twice_as_fast.py`)
grades two dispatches in one message: uses the pattern of `evals/run-plan-sends-qa-in-slices/graders/in-one-message.md`
copies a tree: none: searched `copytree`, `worktree` and `copy` in `skills/` and `evals/`; only tests do it

## Build log

Gate: the four lines in the header (expect: no failures)
Branch: claude/elegant-planck-b95jdx, from 59f7f68
Work dir: <written by the session>

### Progress
- Task 1: complete (from 3851767; gate exit 0; adversarial: 25 tests, 1 bug (an edit hidden by index flags or filemode got past `--bring`), fixed in round 1; spec check MET, 0 High; AC-2; the session reran the three hidden-edit tests against the unfixed helper: 3 failed)
- Task 2: complete (from f28778b; gate exit 0; adversarial: 3 tests, no failing test, five contradictions read, four answered by R4 in fix round 1; AC-7; the session took one R4 sentence out on a scratch copy: the pins failed)
- Task 3: complete (from 973ade7; gate exit 0; adversarial: 3 tests, 2 left failing on defects in the text (a bug fix charged to the tester; qa told its package holds no tests after a rebuild), fixed by R5 in round 1; the walk of one task through the new steps with the real helper: every line exit 0; AC-6, AC-7 (text only, no model run yet); the session took R5 (a) out on a scratch copy: 1 test failed)
- Task 4: complete (from dadc70d; gate exit 0; adversarial: 6 tests, none left failing, 5 defects reported from two real traces; fix rounds 2: R6 (the helper refuses a tester file the plan gives the builder), R7 (the check ships compiled and says no reasons, RED runs the new tests on the parent, Files lists after a blank line are read); AC-6, AC-7; the session took the refusal call out on a scratch copy: the copy tests failed)
- Task 5: complete (from 59de4b7; gate exit 0; Task 5 complete: the docs and the changelog entry from the Stop B lines; tester added 4 tests; one fix round (the entry called itself the third round, it is the fourth; two trace facts added; the orchestrator sentence qualified); gate exit 0.)

### Decisions made during the build
- Ruling (Task 1): the builder changed two tests the brief did not list: `tests/test_foundry_run_record_adversarial.py` (two table rows gain the `test-copy` cell) and the no-commit guard in `tests/test_twice_as_fast_docs_adversarial.py` (reads `copy_git` calls too; `check-ignore`, `init`, `ls-tree` and `write-tree` join its allowed git commands). Accepted: the ban on commit, push, fetch, pull and clone is unchanged. Why: the plan missed both pins. [R1; plan]
- Ruling (Task 1): `copy N --bring` lists what differs in the copy through a fresh temporary index read from the recorded tree, with file modes compared, not through the copy's own index and config. Why: the tester showed assume-unchanged, skip-worktree and `core.filemode false` in the copy each hide an edited base file from the diff the plan names, against the plan's own table. If wrong: the three `HiddenEditTest` tests say so. [R2; plan]
- Ruling (Task 1): the no-commit guard also allows `read-tree`, which only fills the temporary index of R2. A force-added ignored new file in the copy is now not seen, as the table says. [R3]
- Parked (Task 1, spec check and builder): the copy's own config can still hide a content change from `--bring` (`core.autocrlf`, a clean filter, a `git replace` ref; read, not run); `--bring` does not notice a base moved since the copy was made; an untracked plan file is not in the copy; after a partly failed bring `drop` says `not brought:` for a file that was; `GIT_LITERAL_PATHSPECS=1` makes `copy` fail with a git error; step 3 of `copy` is never reached past step 2; `GIT_COMMON_DIR` and `GIT_OBJECT_DIRECTORY` are not refused (run: harmless); a relative link that leaves the top folder and returns is refused, stricter than the table.
- Stop A (after f28778b): by hand on the slow-gate fixture, `copy 1`, a test written in the copy (red there for want of `kiln.units`; `tests.test_readings` green there), `package 1` listing one file, `before`, `copy 1 --bring`, `drop 1`, `after` with one `new` line, each exit 0, the main tree's status empty after `copy`. Step 5's refusals were not repeated by hand: the spec check ran each. In the eval harness, one run of a one-off case: `copy` made its folder under the store, an agent's Write tool wrote the test in the copy, and bring and drop exited 0; nothing was refused. Both work: go on.
- Ruling (Task 2): five wordings change in the new section of `agents/test-engineer.md`, because the tester showed the first half could not write its report (it sits in the work directory, outside the copy) and that the section left three older sentences unanswered. (1) "give Read, Write and Edit paths inside it." becomes "give Read, Write and Edit paths inside it, apart from the report file your dispatch names, which is in the work directory." (2) "Change no other file, and stage and commit nothing." becomes "Change no other file apart from that report, and stage and commit nothing." (3) "and edit it back, with step 7's checksum." becomes "and edit it back, under step 7's rules for a break and with its checksum." (4) "Report, after the four opening lines:" becomes "Report these in place of the list under What to Report Back, after the four opening lines:" (5) "under the heading `## Second half`." becomes "under the heading `## Second half`, with its own four opening lines first under it." Not changed: the description line and step 2's bootstrap (a task that makes the test set-up runs in series). [R4; plan]
- Parked (Task 2, tester, read): the description of `agents/test-engineer.md` still says "Use after implementation"; step 2's bootstrap is not excluded from the first half (such a task runs in series); several older tests read the new section as part of step 8 or "How to Work", because they end at the next heading.
- Ruling (Task 3): seven wordings change in the passages Task 3 added to `skills/run-plan/SKILL.md`, because the tester's walk with the real helper showed the text ordering a bug fix reverted, telling qa untrue things, and losing the second half on a resume. (a) In the second half's item 3, after "Bugs go to step 6 now, so the breaks are made on the code that stays." add: "After such a fix, run `<helper> before N` again: the fix is the builder's change, not the tester's." (b) In item 4, after "add the first half's report and its test files." add: "Its report goes under `## Second half` in the same file, below the first half's lines, which stay." (c) The spec-check passage's second and third sentences become: "Send it the package made in item 2 above, which holds none of the tester's files, and tell qa that the tests are in the tree and not in its package, in place of step 4's line that the tests come in step 5, and that the gate is being run, so it doesn't run it. A package rebuilt after a fix round holds the tester's files too: say that instead. Gaps go to step 6, and the gate runs again on the fixed tree. Step 8 commits only with qa's report in and its gaps closed." (d) The resume bullet "**The work directory holds `copies/task-N`:** ..." becomes: "**`task-N-tests.md` holds a first half and no `## Second half`, or the work directory holds `copies/task-N`:** the tester went out beside the builder, and the second half is still owed, whatever the fix-round line says. Once neither is running: with the builder's report or the first half missing, `<helper> drop N`, and the task goes on in series. With both there and the tester's files not yet in the tree, carry on from item 2 of step 5's second half. With the files in the tree, `<helper> drop N` when the copy is still there, and carry on from item 3." (e) After the list of series conditions and before "Log it under Decisions", add: "When one of these shows only after the copy is made, `<helper> drop N` and go on in series." and the log form gains a second line: "`- In series (Task N on): the copy was not proven: <why>.`" (f) In the pair's dispatch list, "and the plan's Testing Strategy section by heading" becomes "and the plan's Testing Strategy section, by the plan's path inside the copy and its heading; when the plan file isn't in the copy, paste the section". (g) "The dispatch carries, and nothing else:" is untouched; the pair's "with one line more" stands as its exception. Not changed: the order of the series list, and the older sentences on the spec check before the test round, which the passage "When the task has a copy, this check goes out at step 7 instead" already answers. [R5; plan]
- Parked (Task 3, tester): four series conditions are guesses at the point the session decides them (tests that share a port, a database or a fixed path; a runner or linter that reads hidden folders; no passing test yet; `copy N` refused is known only after running it). Four wording pairs read as loose and left: "The dispatch carries, and nothing else" beside "with one line more"; the older spec-check-before-the-test-round sentences beside the new place at step 7; "Run it before the test round" beside a first half that runs before any claim; "never run two of them at once" beside the pair. The builder changed one assertion of the tester's second walk test so it can express R5 (c): accepted.
- Ruling (Task 4): the helper's `copy N -- <files>` also refuses a name that any task's **Files** line in the plan names, because in real runs of the new case a session gave the tester the test file the plan gives the builder (two sessions of three tried it; one went through with it, and the builder lost its own test file). The message: `copy: <name> is named by the plan's Files (Task <n>): pick a new name`, exit 1, nothing made. It reads the plan recorded by `base`, the same way `lint` reads Files lines; with no plan recorded it refuses nothing more than before. In `skills/run-plan/SKILL.md` the sentence "It refuses a tree that isn't at the task's base, a name that is taken or that git ignores, a link out of the tree, and a submodule." becomes "It refuses a tree that isn't at the task's base, a name that is taken, that the plan's **Files** names or that git ignores, a link out of the tree, and a submodule." and, before it, "no file has it, and no task's **Files** names it." becomes "no file has it, and no task's **Files** names it, so the builder keeps the test files the plan gives it." [R6; plan]
- Ruling (Task 4): fix round 2 for Task 4, from the tester's round on two real traces. (a) The session under test read `../check.py` before it began (the one run that passed all seven graders did), so the scaffold leaves no readable source: it compiles the check to `../check.pyc` with `python3 -m py_compile` (or `compileall -b`), removes the `.py`, the prompt runs `python3 -B ../check.pyc`, and a `no` line gives no reason that states the rule (reasons go to a `WHY-<n>:` line only when the env var `CHECK_WHY=1` is set, which the tests use). (b) `RED-<n>: yes` also needs the behaviour: the check sets out the task commit's parent in a temporary folder, puts the task's new test files in it, runs them with `python3 -B -m unittest`, and needs a non-zero exit; the report line stays required, and `<test>: red in the copy: none...` style lines that say it passed still do not count. (c) R6's reading of **Files** also takes the list that follows the Files line after a blank line or at the same indent, up to the next `**Field` line or heading, and `* **Files:**`; folders, globs and letter case stay unread. Not changed: report lines in a table or in bold fail `red-in-the-copy` (the agent file gives the form); variant `Second half` headings. [R7]
- Parked (Task 4): the compiled check still shows its reason texts to a session that runs `strings` on it; a run with no copy whose report claims red lines and whose tests do fail on the parent passes `RED` (only `first-half-twice` catches it); the new files run together on the parent, so one failing test covers a passing one; report lines in a table or in bold fail `red-in-the-copy`; variant `Second half` headings; Files written as a folder, a glob or in another letter case are not read by the refusal; a Files line with a bare file name does not block `tests/<name>`.
- Stop B, the clock (`run-plan-slow-gate`, four runs a side, old and new in turn, one at a time, Claude Code 2.1.358): old text 59f7f68 198 seconds a task (176.7 to 233.4); new text 837b551 201.3 (187.8 to 207.7). X is 198, 0.9 of X is 178.2: not reached, and neither 130 nor 165. Model seconds a task 127.9 old, 165.6 new; dispatches a task 3 old, 4 new; agents at once 1.00 old, 1.16 new. Every run of both sides scored 1. Rows are in `evals/TIMING.md`.
- Stop B, the traces read (new text, 12 tasks): 12 of 12 pairs went out in one message and no task ran in series. The first half took 25 seconds on average beside a builder of 51 to 67, so 25 seconds a task is the most overlap saved; the second half took 63 to 101 seconds, as long as the whole test round did on the old text (67 to 100). Median agent seconds a task: 148.4 old, 167.2 new, 143.5 new with the overlapped first half taken out. Proofs: builder saw its test fail first 12 of 12; a break for every new test 12; the session repeated a break 12; gate exit read 12; Task 3 real path 4 of 4; five repeat runs 11 (one task ran four and counted the gate as the fifth); claim checks 11, one not seen. No brought test failed in the main tree. Slips: the first-half report was not opened before the bring in 6 of 12; the spec check was not sent with the gate in 6 of 12; the builder's test file was named to the first-half tester in 6 of 12; all 12 copies were dropped.
- Stop B, the pair case on the new text: 4 of 4 runs, all seven graders.
- Stop B, the floors (837b551, four runs a case, rows in `evals/SCORECARD.md`): 15 of the 18 cases passed all four runs. `run-plan-resume` 0 of 4 on `step-4`, and 0 of 4 on the old text the same day: not a miss. `architect-splits-a-breaking-change` 2 of 4 on `two-releases`; both missed replies split the change into ordered releases when read by hand, and the old text the same day scored 1 of 4: not a miss. `architect-plan-format` 3 of 4, its floor. `test-engineer-breaks-the-code` 2 of 4, floor 1. The pair case on the old text with the case copied in: 0 of 2, missing `in-one-message` and `first-half-twice` as it must. No floor missed; one proof slip in 12 tasks (four repeat runs, not five).
- Stop B, the error counts of this run, by hand from the build log: fix rounds 1, 1, 1 and 2 over Tasks 1 to 4 (the recorder shows 0 because the session did not stamp them); rulings that corrected the plan 5 (R2, R4, R5, R6, R7); misread tests 0; findings in the final qa pass: counted after it.
- Stop B, what it means: over 0.9 of X, so under 10%. The rounds end by the owner's rule and round C is not started. Why, from the traces: writing the tests is 25 seconds of a test round of about 90; the proving still waits for the code, and the second dispatch costs about what the overlap saves. Whether the text stays is the owner's call.
- Stop B, a correction to the floors line: 14 of the 18 cases passed all four runs, not 15; the four under 4 of 4 are the ones that line names. With the pair case, 15 of 19.
- Parked (Task 5): `docs/walkthrough.md` step 2 still shows the spec check before the test round; with a copy it goes out beside the gate. The two added sentences in the changelog entry sit between a sentence and the list it introduces.
- Stop B, the proofs against the old text (the same count on the old text's 12 tasks, found in the final qa pass): the session checked the builder's report in 12 of 12 old tasks and 11 of 12 new (one new task packaged without opening the report or rerunning a claim, read by hand); the session itself reran a claim in 11 of 12 old and 7 of 12 new; five repeat runs 12 of 12 old, 11 of 12 new. That is a proof run gone under the stop table, so "no floor missed" above is withdrawn: one wording fix by an `implement` dispatch and the case again, and if it is still missed the text comes out.
- Ruling (Task 3): R8 (final qa pass, Stop B's one wording fix). In `skills/run-plan/SKILL.md`, the pair path let sessions skip steps the series path keeps; the text changes as follows, and nothing else in the skill changes. (a) Step 5's second half no longer opens "With both reports in and the builder's claims checked:". It opens with a numbered item before the present item 1: check the builder's claims first, as "Check the claims before anything leans on them" says: open `<work dir>/task-N-report.md`, read its `Verified` line, run the check any unproven behaviour calls for, and log the `Claim` line or that every behaviour was run by a listed command. The tester's tests are not this check: they were written without the code. Nothing is packaged or brought before it. The later items keep their order and are renumbered; every reference to "item 2" and "item 3" of the second half (the spec check paragraph, the resume bullet, any test) follows the new numbers. (b) The item that reads the first half's report says: open `<work dir>/task-N-tests.md` itself (the tester's short reply is not the report) and find the `red in the copy` line of each test before the package. A test sent back once and still without its line is left to the second half's break to prove, and the log says so. (c) The spec check of a task with a copy is ordered before the gate's command in the text of step 7, not after it: "Before you run the gate: when step 4 calls for a spec check, send it now, in the same message as the gate's command." The rest of that paragraph stays. Gaps go to step 6; after that fix the package is rebuilt, the tester breaks again the tests that read the changed code, and the real paths and the gate run again. (d) "Say nothing of the builder's code to the tester." becomes "Say nothing of the builder's code, or of the test files the builder writes or changes, to the tester." (e) The resume bullet: with both reports there and the tester's files not yet in the tree, carry on from the second half's first item (the claim check), not from the bring; when the copy is gone and the files are not in the tree, the task goes on in series. (f) In "The task runs in series" list: `copy N` refusing a name (taken, planned, ignored) is not a reason for series: pick another name and run it once more; any other refusal, or a second one, is. [R8; plan]
- qa pass: slices <spec, review, security>; 24 findings, 23 after merging; none Critical or High, 10 Medium. Fix batch 1 (R8): the skill's wording on the pair path (claim check first, the report file opened, the spec check before the gate, resume, a refused name, the builder's test files); gate exit 0.
- Stop B, the case again after the wording fix (text b686029, `run-plan-slow-gate`, four runs, one at a time, every run scored 1): 205.1 seconds a task (192 to 210.3), against 198 old and 201.3 before the fix. Still over 178.2. Model seconds per task 170.7, dispatches 4, agents at once 1.16.
- Stop B, the proofs on the fixed text (12 tasks, counted from the traces by an agent and two runs read by the session): the builder report opened before anything was packaged or brought, 12 of 12 (one read it from line 5 and missed the `Verified` line); the first-half report opened before the bring, 12 of 12 (8 by grep, 4 whole); the spec check sent in the message of the gate, 12 of 12; five repeat runs, 12 of 12; copies dropped 12 of 12 and no brought test failed in the main tree. The claim check that was missing in one task is back, so the floor the fix was for holds.
- Stop B, what the fixed text still does not do: the session reran a claimed command before packaging in 0 of 12 tasks (11 of 12 on the old text, 7 of 12 before the fix). Each log says every behaviour was run by a listed command, which under the skill owes no rerun, and in all 12 the session ran the tests itself after the bring, in the command that packages. The first-half dispatch named the builder test file in 4 of 12 (every Task 3, as "do not edit" or "see its helper"). The second half was a fresh dispatch in 12 of 12 and never a resume. The session gate was a receipt of the tester run in 12 of 12. Whether the first of these counts as a proof gone is put to the owner with the call on whether the text stays.
- Stop B, cases scored on the fixed text (b686029, four runs each, rows in `evals/SCORECARD.md`): the pair case 4 of 4; of the ten `run-plan` cases eight 4 of 4, `run-plan-resume` 0 of 4 on `step-4` as before, `run-plan-stages-before-the-gate` 3 of 4 (`never-saw-one` once; 4 of 4 at 837b551, not read by hand).
- Stop B, the one miss of `run-plan-stages-before-the-gate` read by hand: a `cd` failed in the first gate command, so the branch and staging steps were skipped and the gate saw 1 test file; the session said that run does not count, staged by name and ran the gate again, which saw 2 and exited 0, before the commit. The staging rule was followed; not a miss of the skill text.

### Parked

Not fixed in this run. Each matters only if round B's text stays, and the first four want fixing before a merge.

- Security, Medium: `copy --bring` runs git inside the copy, so it trusts the copy's own git folder. A tester steered by what it reads could set `core.fsmonitor` or a `post-index-change` hook there and have the helper run a command, or hide an edit to an existing file with a clean filter in `info/attributes` or a line in `info/exclude`. Fix: record each file's hash at `copy` time in the run folder and compare against that, with no git call inside the copy.
- Review, Medium: a `--bring` stopped part way can't be run again, and `drop` then deletes the only whole copy of the tests. Fix: write under a temp name, accept a file already there with the same bytes, and give the partial case a line in `SKILL.md`.
- Review, Medium: the pair case's check that a test was red in the copy says yes for a test that fails only because it imports a sibling file from the same commit.
- Review, Medium: no test notices `git add -A -f` losing its `-f` in `copy`.
- Low: an index entry holding `..` is copied outside the copy. A file of mode 0600 is 0644 in the copy; make `copies` 0700. The test file names in the skill's copy command are unquoted. `--bring` takes any new path, `conftest.py`, `.github/workflows/x.yml` and `.claude/settings.json` included. A killed `copy` leaves the copy behind, and `PRIVACY.md` doesn't say the copy stays until `drop`. No test covers the exclusive create in `new_file`, the locks, the link-loop limit or the scaffold's timeout verdict. The pair case reads `red in the copy: None != 1904` as passed. `check.pyc` is tied to the Python minor version that compiled it. `drop` with the folders already gone exits 1 and leaves the state file. Spec Lows 8 and 9 in `qa-spec.md`.
- Low, docs: `docs/walkthrough.md` step 2 still shows the spec check before the test round. Two added changelog sentences sit between a sentence and its list.

### From the qa pass

Three slices (spec, review, security), 23 findings after merging, none Critical or High. Fixed in batch 1 (ruling R8): spec findings 1, 2, 3, 5, 6 and 7, all wording in `skills/run-plan/SKILL.md` on the pair path. Spec finding 4 (a proof lost means one wording fix and the case again) was carried out as the rerun the Stop B lines record. The rest are under Parked. The reports are `qa-spec.md`, `qa-review.md`, `qa-security.md` and `fix-batch-1-report.md` in the run folder.

### Where the time went

| Task | Working | Gate | build | spec-check | test | fix | Session alone | Fix rounds | Plan rulings | Misread tests |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 1834 | 641 | 1098 | 0 | 456 | 0 | 280 | 0 | 2 | 0 |
| 2 | 1147 | 508 | 278 | 0 | open | 0 | open | 0 | 1 | 0 |
| 3 | 1091 | 494 | 344 | 0 | open | 0 | open | 0 | 2 | 0 |
| 4 | 2764 | 835 | 518 | 0 | open | 0 | open | 0 | 1 | 0 |
| 5 | 812 | 502 | open | 0 | open | 0 | open | 0 | 0 | 0 |
| median | 1147 | 508 | 431 | 0 | 456 | 0 | 280 | 0 | 1 | 0 |

Median working seconds per task: 1147 (812 to 2764), 5 tasks.
Findings in the final qa pass, after merging: 23.
slow: Task 1, build, 1098s (median of the others 344s)

### Retro

- design [missed]: the round was sized on "the tester waits for the builder", and nobody measured how much of the test round is writing. It is about 25 seconds of 90; the proving needs the code. A ten-minute read of round A's traces would have shown the most overlap could save, before five tasks were built.
- run-plan [missed]: the session compared proofs on the new text's traces only and told the owner no floor was missed. The same count on the old text's traces showed a claim check gone. Count every proof on both sides before saying a floor held.
- run-plan [missed]: fix rounds were not stamped, so `times` shows 0 fix rounds where there were six.
- architect [missed]: six rulings corrected the plan (R2, R4, R5, R6, R7, R8). R8 was the largest: the pair path's wording let a session skip steps the series path keeps, and only the final qa pass saw it.
- implement [missed]: the changelog entry called the round the third; the tester caught it.
- session [missed]: two wrong counts reached the owner (15 of 18 for 14 of 18; "four repeat runs" that were five) and were corrected.
- Worked: the final qa pass in slices found what the per-task rounds missed, for the second round running. The pair case tells old text from new (0 of 2 against 4 of 4).
- These lines belong in the owner's `~/.foundry/retro.md` too; this container can't reach it.
