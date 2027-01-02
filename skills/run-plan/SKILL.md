---
name: run-plan
description: Execute a multi-task implementation plan (usually an architect plan saved in docs/plans/) task by task with Foundry agents. Per task, implement or frontend builds it, test-engineer runs an adversarial round, failures loop back with a cap, and the project's gate must pass with a real exit code before the task is committed. Ends with a qa review of the whole branch, fix batches, and docs. Use when a plan has three or more tasks, or whenever the user says "run the plan", "execute the plan", or "build it" after a plan is approved.
---

# Run the Plan

> "Plans are worthless, but planning is everything."
> — Dwight D. Eisenhower

This skill is for the orchestrating session. It turns an approved plan into
committed, tested work without depending on the session remembering how the
last release was built. The orchestrator briefs, checks, commits, and keeps
the record; agents do the building and the testing. You don't fix code
yourself here: a fix you make skips the adversarial round and fills your
context with code you'll carry for the rest of the run.

The brief command in step 2 of the loop copies Task N out of the plan into
`<work dir>/task-N-brief.md` and prints its path and line count.

---

## 1. Before Task 1

1. **Find the plan and its design.** Usually `docs/plans/YYYY-MM-DD-<topic>.md`,
   implementing a numbered section of `docs/design.md`. Read the plan once,
   end to end. Read the design section it cites; when the plan and the design
   disagree, the design is the authority and the plan is its argument.
2. **Settle open owner decisions first.** If the plan lists decisions for the
   user that haven't been answered, ask them all in one numbered message
   (options, recommendation first) before any code is written. Nothing else
   in this skill needs to stop for the user before Task 1.
3. **Get on a branch.** If the design was committed on a feature branch,
   stay on it. If you're on the default branch, create the one the plan names
   (or `feat/<topic>`). Never start a plan's work on `main`.
4. **Note the gate.** The plan should name it (the one command chain that
   proves the project is healthy: lint, format check, tests). If it doesn't,
   take it from the project's CLAUDE.md or CI config, and write it into the
   plan's build log.
5. **Make the work directory** for briefs, reports, and diff packages:
   `"$(git rev-parse --git-dir)/foundry-run/<plan-basename>/"`. Inside the git
   directory, it's never tracked and needs no `.gitignore` entry, it survives
   compaction and new sessions (a session scratchpad doesn't), and each
   worktree gets its own. Write its path into the build log header.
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
   **The helper.** This skill ships one script for the loop's fixed steps. Try it
   once, here: `python3 "${CLAUDE_SKILL_DIR}/scripts/foundry_run.py" --version`.
   When that prints a version, `<helper>` below stands for `python3` and that path
   in quotes, as you see it here, and every call carries `--work '<work dir>'`,
   last unless a `--` follows.
   Where a step gives a `<helper>` line, run it in place of the shell block
   beside it. When it prints no version (no Python, or an install without the
   script), or a later call can't run, use the shell blocks: the run goes on
   without receipts, the lint and the time table, and the build log says so.
6. **Make the rules file.** Copy the plan's global rules verbatim (hard rules,
   tripwires, "no new dependencies", voice rules, files nobody may read) into
   `<work dir>/rules.md`, then the gate from step 4 with any failures it's
   expected to show, marked as not this task's to fix. The brief starts at
   the task's heading, so this file is the only place a builder sees the
   gate. Every dispatch points at it.
   Under the gate, write the command that runs one test file or one test, taken
   from the plan's Verify lines or the project's docs, as
   `One test file: <command>`. When neither gives one, write
   `One test file: none given`: the builder works it out from the project's test
   setup.
   Make `<work dir>/rulings.md` beside the rules file. Each ruling you write to
   the build log's Decisions goes into this file in the same words, at the same
   time. Every dispatch points at it too, with this line: "Where the brief and a
   ruling disagree, the ruling wins."
   With the helper, the rules file also holds these lines, each opening a line of
   its own, with every path written out:
   `Gate: <the whole gate on one line, several commands joined with &&>`, which is
   where the helper reads it;
   `Gate through the helper: <helper> gate --work '<work dir>'`; and
   `Break runs: <helper> break-run --work '<work dir>'`. On a compiled project the
   last one goes on: `with {build} in the command where the build folder goes`.
7. **Check task sizes once.** With the helper, before the first ruling, start
   the build log (step 8) and run the lint below: `ruling` needs the plan that
   `lint` records and a `## Build log` heading. Every task should be one implement or frontend
   dispatch that leaves the gate green. Split a task that isn't; merge a run
   of tiny same-shape tasks (section 3). Record either as a ruling.
   A split task's ruling says which ids each part covers; a merged one
   covers all of theirs.
   Then read the plan's Checked Values. Each `not tried` value is tried now,
   where that needs no network, no secret and nothing outside the branch, or
   ruled on, before Task 1's brief is written. A value that turns out wrong
   is corrected by ruling.
   A plan with no such list came from an older architect: say so in the build
   log and go on.
   Then read the plan's Rules Carried, and check that each builder will see
   its rules. A rule given to a task by number is in that task's What to do,
   and one given to every task is in the rules file. A `uses` line names no
   task: its function is in the What to do of each task that does that step.
   What is missing is added by ruling, before any brief is written; the
   ruling names the task and gives the rule or the function in full.
   A plan with no such section came from an older architect: say so in the
   build log and go on.
   Then lint the plan: `<helper> lint '<plan>'`, with `--git <path>` when this
   session needs another git than the one on the `PATH`. What it prints goes in
   the build log. Each fault is fixed by ruling, or goes back to the architect,
   before a brief is cut. A plan with no **Needs** and no **Weight** lines came
   from an older architect: log the output and run it as it is.
8. **Start or resume the build log** (section 6).

## 2. The loop, per task

Narrate each step in one short line; the build log and git carry the detail.
Don't stop between tasks to ask whether to continue. The user asked for the
plan to run, so run it. Section 5 lists the only reasons to stop.

**Weight.** A task's **Weight** line says how much proof it gets:

- `contract`, or no line: every step below.
- `foundation`: every step below, and step 4's spec check whatever its size.
- `words`: steps 1 to 4 without the spec check, then steps 7 and 8. It has no
  adversarial round. The builder can be `the-foundry:docs`.

Before a `words` task goes to step 7, read the package's list of files. When one
of them isn't prose, the task is `contract` by ruling, and step 5 runs. Search the
tests and the code for each file's name and its folder's. When a test names one,
or a program loads one, the task is `contract` by ruling, and step 5 runs. A test
that only scans every file in the repo doesn't count: the gate runs it. The
qa pass reads the whole branch whatever the weights were.

### Step 1: Record the base

Note `git rev-parse --short HEAD`: it's the base the build log names at step 8,
and `HEAD` stays the base until then, since builders don't commit. Check
`git status` is clean first (apart from
the plan file's build log). Stray changes the build log doesn't explain mean
the last task wasn't committed, or the user is editing too; ask which before
going on. Changes the build log does explain are a task in progress: see
"Resuming" in section 6.

With the helper: `<helper> base N --plan '<plan>'` makes both checks and records
the base. Give it `--git <path>` when this session needs another git than the one
on the `PATH`. When the leftover changes are explained and logged,
`<helper> base N --plan '<plan>' --resume` takes the tree as it is. It refuses
when a different base is already recorded.

### Step 2: Write the brief

With the helper: `<helper> brief N`. It cuts the same bytes as the command below.

Three shell variables go in: `PLAN` (the plan file), `N` (the task number),
and `OUT` (the work dir). Bash state doesn't carry from one call to the next,
so start the same Bash call with `PLAN=... N=... OUT=...` and run this right
after them, exactly as written:

```bash
case "$N" in ''|*[!0-9]*) echo "N must be one or more digits, got: $N" >&2; exit 2 ;; esac
case "$PLAN" in '') echo "PLAN is not set" >&2; exit 2 ;; esac
case "$OUT" in '') echo "OUT is not set" >&2; exit 2 ;; esac
[ -r "$PLAN" ] || { echo "can't read the plan: $PLAN" >&2; exit 2; }
mkdir -p "$OUT"; B="$OUT/task-$N-brief.md"
LC_ALL=C awk -v n="$N" '
  { match($(0), /^ */); i = RLENGTH; s = substr($(0), i + 1) }
  i <= 3 && match(s, /^(`+|~+)/) {
    c = substr(s, 1, 1); k = RLENGTH; r = substr(s, k + 1)
    if (!f) { if (k >= 3 && !(c == "`" && index(r, "`"))) { f = 1; fc = c; fk = k } }
    else if (c == fc && k >= fk && r ~ /^[ \t]*$/) f = 0
  }
  !f && /^#+[ \t]/ {
    match($(0), /^#+/); h = RLENGTH
    if ($(0) ~ ("^#+[ \t]+Task[ \t]+" n "([^0-9]|$)")) { p = 1; ph = h; print; next }
    if (p && ($(0) ~ /^#+[ \t]+Task[ \t]+[0-9]/ || h <= ph)) p = 0
  }
  p
' "$PLAN" >| "$B" || { rm -f "$B"; echo "could not read $PLAN" >&2; exit 1; }
if [ -s "$B" ]; then echo "$B ($(wc -l < "$B" | tr -d ' ') lines)"; else rm -f "$B"; echo "no heading for Task $N in $PLAN" >&2; false; fi
```

It copies from the task's heading (`### Task N: ...`, at any heading level) up
to the next task heading, or the next heading at the same level or higher. It
skips headings inside fenced code blocks, so a `# comment` in a code sample
doesn't end the task early. It prints the brief's path and line count, or says
there's no heading for Task N, or stops if N isn't all digits, PLAN or OUT is
empty, or the plan can't be read. Don't write the brief by hand, and don't trim
it: it's the plan's own text, byte for byte.

The brief is the task's requirements. Exact values (names, limits, messages,
signatures) live in the brief and nowhere else; don't paraphrase them into the
dispatch, where they'll drift.

**Make the tester's copy.** A `contract` or `foundation` task has its tests
written beside the build, by a tester in a copy of the tree that holds none of the
builder's code. Pick the name of each new test file (one is usual) in the project's
own pattern: no file has it, and no task's **Files** names it, so the builder keeps
the test files the plan gives it. Then, before any
dispatch: `<helper> copy N --work '<work dir>' -- <test files>`. It prints the
copy's path and keeps the names. It refuses a tree that isn't at the task's base, a
name that is taken, that the plan's **Files** names or that git ignores, a link out of
the tree, and a submodule.

The task runs in series, with no copy and the whole of step 5 after the build, when:

- there is no helper, or `copy N` refused. A name it refuses (taken, planned,
  ignored) is not a reason for series: pick another name and run it once more; any
  other refusal, or a second one, is;
- the plan's task has an **In series** line;
- the project keeps its tests inside its source files;
- the project has no passing test yet, or the task makes its test setup;
- the tests use a port, a database or a fixed path that two runs at once would share;
- the work directory is `.foundry-run/`, and the test runner or a linter in the
  gate reads hidden folders: it would read the copy's tests;
- a copy came back `not proven` earlier in this run.

When one of these shows only after the copy is made, `<helper> drop N` and go on in
series.

Log it under Decisions, once when it holds for the whole run:
`- In series (Task N): <why>.`
`- In series (Task N on): the copy was not proven: <why>.`

### Step 3: Dispatch the builder

`the-foundry:implement`, or `the-foundry:frontend` for UI work (with the
`uiux` spec path if the plan has one). The dispatch carries, and nothing else:

- one line on where this task fits ("Task 4 of 12: the official reader")
- the brief path: "Read this first. It's your requirements; use its exact
  values verbatim."
- the rules file path
- the rulings file path: "Where the brief and a ruling disagree, the ruling
  wins."
- plan sections the brief cites, by heading ("also read §3.6 of the plan"),
  so the agent reads those and not the whole plan
- interfaces from earlier tasks the brief can't know about: names,
  signatures, file paths. A few lines, not a history of the run.
- your resolution of anything ambiguous in the brief
- any parked finding from the build log in the area it touches
- the report contract: "Write your full report to `<work dir>/task-N-report.md`.
  Reply with only your report's four opening lines: status (DONE,
  DONE_WITH_CONCERNS, NEEDS_CONTEXT, or BLOCKED), files changed, what you
  verified with the gate's exit code, and any concerns. Don't
  commit, don't dispatch other agents, and don't load the Foundry's own
  skills (a project's own design skill is fine)."

Keep the agent's id from the result; fix rounds resume it.

**The pair.** When the task has a copy, send two dispatches in one message. The
builder's is the one above, with one line more: "A tester is writing <test files>
from the same brief, in a copy of the tree. Don't create those files, and stay out
of the copy." The other goes to `the-foundry:test-engineer` and carries:

- "First half, in the copy at <path>. The code isn't there yet: write the tests the
  brief calls for, see each one fail, and report."
- the names of its test files, the only ones it writes
- the brief, the rules file, the rulings file path with the line above, and the
  plan's Testing Strategy section, by the plan's path inside the copy and its
  heading; when the plan file isn't in the copy, paste the section
- your resolution of anything ambiguous, in the words the builder gets, and what a
  later task will add to what these tests read
- "Prove the copy first.", with the run's first copy; after that, "The copy was
  proven earlier in this run."
- the report file, `<work dir>/task-N-tests.md`, and step 5's short reply

Say nothing of the builder's code, or of the test files the builder writes or
changes, to the tester. Keep both ids. Bring nothing into the main tree while either
one is at work. `copy N` opens the recorder's `test-copy` step, and the bring or
`drop N` closes it.

**The recorder.** The helper times its own calls, and `brief`, `package`, `before`
and `after` mark the build and the test round; `package` closes `fix` too, so a
fix round needs `stamp --open fix` only. For any other dispatch send
`<helper> stamp --open <step> --task N` in the same message as the dispatch, and
`--close` with your first command once the report is in. The steps are
`spec-check`, `fix`, `qa`, `docs`, and `owner` for time spent on the user's answer.
A line that belongs to no task takes `--task run` for a stamp (`qa`, `docs`) and
`ruling run` for a ruling (the lint's).

Handle the status:
- **DONE**: go on.
- **DONE_WITH_CONCERNS**: read the concerns. Correctness or scope concerns get
  settled before testing; observations go in the build log.
- **NEEDS_CONTEXT**: answer, and resume the same agent.
- **BLOCKED**: something has to change before a retry: more context, a
  smaller task, a stronger model (`model: "opus"`), or a ruling on a plan
  defect. Never re-send the same dispatch unchanged.

**Check the claims before anything leans on them.** Read the report's
`Verified` line against what the report says the code does. A behaviour it
states (returns, refuses, prints, writes, exits with) that no command on the
`Verified` line ran, or that the line marks as by reading, gets the quickest
check that could prove it wrong, run by you: a command, a one-off call, or the
test that covers it. A behaviour a listed command already ran gets no check.
Names taken from the report go into your commands in single quotes. A claim
check of your own that would touch production, a secret or a push isn't run:
it goes on the hand-check list for the final report. Each hand check is a line
under Decisions: `- Hand check (Task N): <what to do, and why it wasn't run>`.
A task whose own brief needs one of those is still handled as section 5 says.
Log each check under Decisions:

```
- Claim (Task N): <behaviour>. Checked: <command> (exit <n>); held | didn't hold.
```

A claim that didn't hold goes to step 6 as a failing check, and that is a fix
round.

**Make late tests bite.** This applies to a bug fix, or a change with a clear
contract (the list in `implement`'s test-first rule: a function's inputs and
outputs, an endpoint's responses, a parser's accepted formats), whose report
shows no test seen failing before the change or by a break after it. First record a fingerprint of
the tree. It covers the tracked diff and the contents of untracked files,
prints one value, and leaves what's staged and the working tree as they are.
Run it from the repo's top folder, since from a subfolder it misses a new
untracked file elsewhere:

```
{ git diff HEAD --binary --no-ext-diff; git ls-files -z --others --exclude-standard | while IFS= read -r -d '' f; do printf '%s\n' "$f"; git hash-object -- "$f"; done; } | git hash-object --stdin
```

With the helper: `<helper> fingerprint`. Its value isn't the one the command above
prints, so take both readings of a pair the same way.

Then resume the builder. It takes its change out by editing (not git), runs
each new test and quotes the failure, puts the change back, and runs them
again. Run the fingerprint again: it must match. If it doesn't, resume the
builder once more to restore the tree. If it still doesn't match, the log line
then reads `tree restored: no`, and the mismatch goes to step 6 as a failing
check, which is a fix round. A test that didn't fail is replaced by
the builder in the same exchange. If it still doesn't bite, log a ruling and
tell test-engineer to cover that behaviour. Nothing else here is a fix round. Log
it under Decisions:

```
- Late tests (Task N): <k> of <m> failed with the change out; tree restored: yes|no.
```

Once a task's tests were found late (the check above ran), every builder
dispatch after that in the run (step 3, and a fresh round-3 builder in step 6)
carries this sentence verbatim: "Write each test first and run it
before you change the code: your report quotes the failing run, or says why
this change has no clear contract."

### Step 4: Package the diff, and spec-check when it earns its cost

Package the task's diff every time; the adversarial round uses it too:

```
git add -A
{ git diff --cached --no-ext-diff --no-color --stat; git diff --cached --no-ext-diff --no-color -U10; } > <work dir>/task-N-diff.txt
```

Staging first matters: builders don't commit, and a plain `git diff` leaves
out new files. The tree was clean at step 1, so everything new is this
task's, but look at `git status --short` before `git add -A`: caches, build
output, or anything the plan's rules say never to commit get staged by name
instead (`git add <paths>`), and the build log notes that the project needs a
`.gitignore` line. Rebuild the package after each fix round.

With the helper: `<helper> package N`, or
`<helper> package N --work '<work dir>' -- <paths>` to stage by name. It lists
the files in the package. It refuses when `HEAD` has moved: note that in the build
log and run it again with `--moved`.

With the helper, give qa the rules file too: its `Gate through the helper:` line
reads the builder's result for this tree, so a reviewer needn't run the gate again.

Before packaging, check that `git rev-parse --short HEAD` is the sha noted at
step 1. If it isn't, a builder committed against its contract, and
`git diff --cached` would leave that work out of the package. Note it in the
build log, and package against the noted sha, written into the command as a
literal (`abc1234` here):

```
git add -A
{ git diff --cached --no-ext-diff --no-color --stat abc1234; git diff --cached --no-ext-diff --no-color -U10 abc1234; } > <work dir>/task-N-diff.txt
```

For a task that later tasks build on, or one with exact contracts (a schema, a
public API, a message format), dispatch `the-foundry:qa` in **spec-check
mode** with the brief, the design section the plan implements (the brief
can't carry a requirement the plan dropped), the builder's report, the
package, and the rulings file path. A small task's
spec check can run on `model: "sonnet"`. Gaps go back to the
builder (step 6) before the adversarial round. For other tasks, the spec
check happens in the final qa review of the whole branch.
When the brief has a **Covers** line, tell qa the tests come in step 5,
so it judges each id met or not and leaves tests to the final pass.

When the task has a copy, this check goes out at step 7 instead, beside the gate:
the tests were written from the brief, so they don't hang on it.

### Step 5: Adversarial round

**When the task has a copy, this step is the tester's second half.** With both
reports in:

1. Check the builder's claims first, as "Check the claims before anything leans on
   them" says: open `<work dir>/task-N-report.md`, read its `Verified` line, run the
   check any unproven behaviour calls for, and log the `Claim` line or that every
   behaviour was run by a listed command. The tester's tests are not this check:
   they were written without the code. Nothing is packaged or brought before it.
2. Read the first half's report: open `<work dir>/task-N-tests.md` itself (the
   tester's short reply is not the report) and find the `red in the copy` line of
   each test before the package. `Copy: not proven` means `<helper> drop N`, a log
   line, and this round from its start, in series. Otherwise each test in its files
   has a line `<test>: red in the copy: <the failure>`, and the failure is that what
   the brief adds isn't there. A test with no such line, or one that failed for
   another reason, goes back once to be put right in the copy. A test sent back once
   and still without its line is left to the second half's break to prove, and the
   log says so.
3. Package the builder's diff (step 4) before the tester's files come over, so it
   holds none of them. Then `<helper> before N`, and bring the files:
   `<helper> copy N --bring`. It brings the named files, lists anything else new
   that it left, and refuses when a file of the base was changed in the copy, since
   the tests were then seen failing on another tree. A refusal goes back to the
   tester once; after that, drop the copy and run this round in series. Once they
   are over: `<helper> drop N`.
4. Run the brought tests in the main tree. One that fails is a bug or a misread,
   decided as below. Bugs go to step 6 now, so the breaks are made on the code that
   stays. After such a fix, run `<helper> before N` again: the fix is the builder's
   change, not the tester's. Misreads go into the next dispatch.
5. Resume the same tester: "Second half, in the main tree." When it can't be
   resumed, dispatch a fresh one and add the first half's report and its test
   files. Its report goes under `## Second half` in the same file, below the first
   half's lines, which stay. Either way it gets what the dispatch below lists, and
   the files just brought don't count as a change to the tree when you give the
   baseline line.

The rest of this step holds as written: what the report gives for each test, the
comparison, and the break you repeat yourself.

**Check what the round touched.** The round may add or change test files only.
From the repo's top folder, before the dispatch, run this with the sha noted at
step 1 written in as a literal (`abc1234` here) and keep the output as the
"before" list:

```
{ git diff --name-only --no-renames -z abc1234; git ls-files -z --others --exclude-standard; } | while IFS= read -r -d '' f; do printf '%s %s\n' "$f" "$(git hash-object -- "$f" 2>/dev/null || echo gone)"; done
```

With the helper: `<helper> before N` keeps that list.

Dispatch `the-foundry:test-engineer` with the brief, the builder's report, the
diff package, the rules file, and the plan's Testing Strategy section by
heading (the brief holds only the task's own section). Give it the rulings
file path too: "Where the brief and a ruling disagree, the ruling wins."
When the builder's report gives exit 0 for its last gate run, and the tree is as
the builder left it (your own claim checks that put the tree back with a
matching fingerprint count as no change), add: "The builder's gate was just
read: `<gate command>`, exit 0. Take it as your baseline." Otherwise leave that
line out and say nothing about a baseline: `test-engineer`'s own steps cover it.
Tell it not to stage or commit. Its job is to break this task's behavior,
not to admire it: the brief's edge cases, error paths, boundary values, and
every exact value the brief specifies. It writes tests only and leaves application code as it found it, reports failing
tests as bugs with the test name and what the code did, writes its report to
`<work dir>/task-N-tests.md`, and replies with a short status.
When a later task in the plan adds to something this task's tests read (a file, a
list, a count), say which task and what it will add, so a test doesn't pin a total
that is about to change.
Its report gives each new test's break and its failure, or why it has none:
already failing on a real bug, proves nothing, can't be broken safely, not seen
failing: <why>. A break is its own edit: running a script or check that was
already there isn't one. A report that leaves a new test out, or groups them,
is missing these and goes back once; after that, log a ruling and go on.
`not seen failing` is a reason, not a missing one: you decide, as a ruling,
whether the behavior needs a better test.
When the brief has a **Covers** line, its report has a line per id.
Before step 7, check that each id has a test or a reason it has none: an
id with neither goes back to test-engineer, and a reason you accept is a
ruling in the build log.

After the report, before anything else, run the command again and compare it
with the "before" list. A line in only one of the two lists is a difference.
Anything that differs and isn't a test file, test configuration or the report
goes back to test-engineer once to put back before the gate; if it can't
restore it, you do, by editing, from the diff package. Files git ignores aren't
seen. A second test round takes its own "before" list.
With the helper: `<helper> after N` makes the second list and prints only what differs.

A failing test is either a bug in the code or a test that misread the brief.
You decide which, against the brief, and record each call as a ruling in the
build log, not just in the work directory. Misread tests go back to
test-engineer; real bugs go to step 6.

**Repeat one break yourself.** Once the comparison is clean, pick a test that
nothing happens if there is one, otherwise the one the task leans on most. Run
it once, so cache files it makes don't show as a change, then take step 3's
fingerprint. Make the same break by editing, run that test under a time limit,
see it fail, undo it by editing, run it again and see it pass. Take the
fingerprint again: it must match, and if it doesn't, put the tree right before
anything else. Log it under Decisions:

```
- Break check (Task N): <test>, <what was broken>; failed | still passed; tree restored: yes|no.
```

A test that still passes goes back to test-engineer once; after that, log a
ruling and go on. That isn't a fix round. Skip the repeat, and log the skip
under Decisions, when the break would touch production, a secret or a push,
would carry out a real send, delete or payment, or when something live runs
from this folder.

### Step 6: Fix rounds (cap: three)

- **Rounds 1 and 2:** resume the original builder (SendMessage to its id)
  with the failing tests or spec gaps, verbatim, the tests to re-run, and the
  rulings file path, which has grown since the last dispatch.
- **Round 3:** dispatch a fresh builder on `model: "opus"`, with everything
  step 3 lists, plus the open failures and this framing: "Two earlier rounds
  didn't fix this; read the report for what was tried." Its report contract
  says *append* to the report file, so it doesn't overwrite rounds 1 and 2.
- **After round 3,** stop and ask the user (section 5). Don't start round 4.

A round is one builder dispatch to fix failures. Answering a NEEDS_CONTEXT
question, or sending a misread test back to test-engineer, doesn't use one.

Every fix appends to the same report file. When a round's result comes back,
re-run the failing tests yourself, then update the task's progress line in
the build log (`Task N: fix round R/3 done; open: <tests>`). Writing it after
the result, not before the dispatch, means a resumed session never mistakes a
round that was sent for one that finished. If the fix touched something the
adversarial tests didn't cover, a short second test-engineer round on the fix
is worth it.

### Step 7: Run the gate

**Before the gate, stage again.** Run `git status --short`, then stage new
files exactly as step 4 says (when the rules say something is never committed,
stage the rest by name), so a test file written in step 5 is tracked when the
gate runs. Then check that every test the brief names exists. One that's
missing goes back to whoever was to write it, before the gate runs. That isn't
a fix round.

**The spec check, when the task had a copy.** Before you run the gate: when step 4
calls for a spec check, send it now, in the same message as the gate's command.
Send it the package made in item 3 above, which holds none of the tester's files,
and tell qa that the tests are in the tree and not in its package, in place of step
4's line that the tests come in step 5, and that the gate is being run, so it
doesn't run it. A package rebuilt after a fix round holds the tester's files too:
say that instead. Gaps go to step 6; after that fix the package is rebuilt, the
tester breaks again the tests that read the changed code, and the real paths and
the gate run again. Step 8 commits only with qa's report in and its gaps closed.

Run it yourself and read the **real exit code**:

```
set -o pipefail; { <gate command>; } 2>&1 | tail -40; echo "gate exit=$?"
```

Read the code from `$?` as written: `PIPESTATUS` prints blank in zsh. A gate of
several commands goes inside the braces joined with `&&`, or each command gets
this line and its own exit code.

The braces send the whole chain's output through `tail`, and `pipefail`
makes the exit code the gate's; without it you'd read `tail`'s. Known expected failures (the plan's "expect only the 2 xfails") are
fine; anything else is a failure and goes back to step 6. The one exception
to "you don't fix code": if the only failure is something the project's own
auto-fixer handles (`ruff format`, `prettier --write`, `gofmt -w`), run it,
re-run the gate, and note it in the log line. Long gates can run
in the background; don't start the next task's builder until this one's gate
is green.

With the helper: `<helper> gate --task N`. Its last line is the gate's own code,
`gate exit=<n>`. When the tester's closing run was this command on this same tree,
it prints that run's receipt and runs nothing, and that code is the gate's. After
any edit to a file git doesn't ignore, it runs. When something outside the tree
changed (an ignored file, a dependency, a service, the environment), run
`<helper> gate --task N --fresh`, which runs the gate and replaces the receipt.
A receipt also can't see a change git normalises away (line endings under
`text=auto` or `autocrlf`). No `gate exit=` line means nothing was read.

**Run the task's real paths once the gate is green.** The architect's Testing
Strategy gives an id's line one of these endings: `; real path at Task N (runs
unattended): <command or steps>`, `; real path at Task N (needs the owner: <the
secret, sign-in or device>): <steps>`, or `; real path: none: <why>`. For each
line whose real path is at this task and runs unattended, run it yourself and
read its exit code. A failure goes to step 6 like a failing test, and then the
gate and this check run again. A real path that needs the owner goes on the hand-check list
(step 3) with its id, and the run goes on. A line marked `(runs unattended)`
whose steps would push, touch production or need a secret isn't run, whatever
its ending says: it goes on the hand-check list like one that needs the owner,
and the run goes on. A real-path check of your own that would touch
production, a secret or a push goes on that list too, unrun; section 5 is
unchanged by all of this. A plan with no
real-path endings is logged once, before Task 1:

```
- No real-path checks: the plan names none.
```

It runs without them.

### Step 8: Commit and log

Check `git status` for anything the task shouldn't have touched. Replace the
task's progress line with its `complete` line (section 6), in the order the
check below gives. Then stage the task's files and the plan, and commit them
together with a subject that starts `Task N:`. When the brief has a **Covers** line, the `complete` line ends
with its ids (`; AC-1, AC-3`). When step 7 ran a real path, the line gains
`; real path AC-n: exit <n>` for each, after the ids.
The log line names the base, not the new commit (a commit can't
contain its own SHA); the subject is how to find the commit later. Local
commits only: pushing waits for the user.

With the helper: `<helper> log N --complete '<what goes after the gate's code>'`
writes the line with the base and the code it read, refuses when no gate was read
on this tree, and says whether the plan file changed. It writes the code it read,
green or red: read the gate's line yourself first. The cleanup below leaves the
helper's own files (`break-build`, `stamps.tsv`, `state.json`, `counts.md`,
`receipts`) where they are; after the run's last commit, when a break run made
one, `<helper> break-run --clear` removes the build folder.

**Check that a build-log edit changed something.** This holds for every
commit that carries the build log: a task's, a fix batch's, the docs commit.
Stage the plan file first (`git add -- <plan file>`), make the edit, and
before staging anything else run `git diff --quiet -- <plan file>`. Exit 0
means the edit changed nothing, because the line was already there: say so
in your one-line narration. Don't make a commit for that edit alone. Anything
else already staged in the plan file (an earlier ruling) is a real change, and
is committed as usual. Exit 1 means the edit landed. If the line isn't there and the
exit is 0 anyway, the edit missed: redo it.

**Once the commit is in, clear the task's bulk.** From this run's work
directory, remove what the task left that isn't a record: copies of the tree,
build output, caches, raw output nothing points at. The records stay: briefs,
reports, diff packages, `rules.md`, `rulings.md`, and any file the build log
names. Take the size with `du -sh` first, remove each item by its full path
written out, never through a variable, and say in your one-line narration
what went and how big it was. This is the run's scratch, which section 5 lets
you delete. A refused removal stays where it is: say so and go on, and don't
move the folder for it. The same goes after a fix batch's commit.

## 3. Shape rules

- **One writer at a time.** implement, frontend, test-engineer, and docs all
  write files; never run two of them at once on the same branch. Read-only
  agents (qa, architect) can run in parallel with each other. Even a scoped
  read by `investigate` starts readers 10 at a time, so run `investigate`
  dispatches one at a time, with nothing else that starts agents alongside.
  The one pair that goes out together is a task's builder and its tester, while the
  tester writes in its own copy (step 3). Two tasks are never built at once.
- **Batch small same-shape work.** Five tasks that each add one config key, or
  one rename across eight files, go to one builder as one dispatch, with one
  adversarial round and one gate.
- **No branch switch beside a builder.** Never switch branches in the
  response that starts a builder. Switch, check `git branch --show-current`,
  then dispatch in a later response.
- **Hand over files, not text.** Briefs, reports, diffs, and rules travel as
  paths. Everything pasted into a prompt, or printed back by an agent, stays in
  your context for the rest of the run. Read a report only as far as you need
  to decide the next step.
- **Don't re-brief history.** Task 9's dispatch doesn't need tasks 1 to 8,
  just the interfaces it touches.
- **Models.** The Foundry agents carry their own tiers. Override only to
  escalate (round 3, a BLOCKED for reasoning) or to downshift a small review.

## 4. After the last task

### The qa pass

Package the whole branch:

```
MB=$(git merge-base <default branch> HEAD) && [ -n "$MB" ] || { echo "no merge-base with <default branch>" >&2; exit 2; }
{ git log --oneline "$MB..HEAD"; git diff --stat "$MB" HEAD; git diff -U10 "$MB" HEAD; } > <work dir>/branch-diff.txt
```

Run both lines in the same Bash call: `MB` doesn't carry to the next one, and
an empty `MB` would package the wrong diff without an error. The first line
stops with a message when there's no merge-base.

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
the id lines are the spec slice's. Findings with the same cause are one finding,
in however many places the reviewers saw it: name every place, keep the higher
severity, and evidence that was run over evidence that was only read. A fault
and the test that pins the wrong behaviour are one finding that names both
files. Number the merged list once: the count in the log line is the count of
lines in the list. A slice that came back with no report is sent again before
any fix batch. Log the merge under Decisions:

```
- qa pass: slices <spec, review, security>; <n> findings, <m> after merging.
```

### Fix batches

You decide which findings get fixed; declining one deliberately is fine, as
long as it goes in the build log with the reason.

**Know how each finding was shown before you build on it.** qa's report says,
on a `Verified:` line in each finding, whether it ran something or only read.
A finding qa showed by running goes into a batch; it needs no second check.
A finding shown only by reading gets the quickest check that could prove it
wrong, run by you before any fix is briefed: a command, a read of the code or
of the tool's own help, a read-only agent, or a real model session if that's
what settles it. What the check costs to run is not a reason to skip it. If it
shows the finding is wrong, decline it with the reason. The one check you
can't just run is one that would be a stop under section 5: the finding waits
on the user there, and no fix is built on it meanwhile. A `Verified:` line
that's missing counts as by reading. Each accepted finding's line in the build
log says which it was: shown by running (by qa), or checked by you (and how).

Group the accepted findings
by area into batches. Each batch is one builder dispatch, then its own
adversarial round, then the gate, then a commit with its log line, exactly as
a task. Findings that live only in test files go to test-engineer, folded into
that batch's adversarial round, since builders own application code and
test-engineer owns tests. When the original builder of the affected code is
still reachable, resume it for the fix (it knows the code). Record "From the
qa pass (fix batch K)" in the build log. Anything qa says only the user can
decide goes into the final report as a question, not into a fix batch.
A finding on an id (`AC-2 NOT MET`, `AC-2 UNTESTED`) keeps the id in its
batch's brief and its log line.

With the helper, a fix batch after the last task uses the shell blocks for its
package and its log line, and the helper for `gate`, `ruling run`,
`log run --note` and stamps.

### Retro

With the helper, first run `<helper> times --write`, before any retro line is
written. It puts the table under `### Where the time went` in the build log: where
each task's time was spent, and its fix rounds, plan rulings and misread tests.
Quote its median and those counts in the report to the user.

Add a `### Retro` section to the build log: one line for each time the team
needed correcting during the run, drawn from the log. Only what the loop
didn't catch by itself counts:

- a task that took two or more fix rounds, or came back BLOCKED
- a test that misread the brief
- a qa finding the builder or test-engineer should have caught
- a fix that didn't hold
- anything the user corrected

One fix round, a builder's NEEDS_CONTEXT question, or anything tried once and
corrected on the spot, is the loop working: leave it out.
A ruling that corrects the plan (a wrong value, a rule its task left out) is
not that: it gets a `[missed]` line, for `architect` when it wrote the plan,
even though this run didn't dispatch it. A value the plan itself marked
`not tried` gets none.
Each line names who did the work: the agent, if one was dispatched, and
`run-plan` for work the session did itself. Never name an agent that wasn't
dispatched. Each line gives a kind word, what it did, what it should have
done, and where it came from:

```
- <agent or skill> [<kind>]: what it did; what it should have done (where it came from)
```

The kind is one of these six words, shown with an example line each. The
examples show the shape, not lines to reuse: write what happened in this run.
When two fit, use the one listed first, so the same mistake gets the same word
each time:

```
- run-plan [user]: committed before the user's gate had run; the user said to wait for the exit code (Task 6)
- implement [blocked]: came back BLOCKED for want of the schema file; should have named the file in its first report (Task 4)
- implement [fix-rounds]: edited the victim test, not the polluter, and needed three rounds; should have fixed the polluter (Task 3, fix rounds 1 to 3)
- test-engineer [misread]: wrote a test that expected an empty reward to raise; the brief says it reads "reward unknown" (Task 2, ruling)
- implement [missed]: left a second caller of the old signature; should have searched for callers (qa pass, finding 2)
- implement [didnt-hold]: the fix for the expiry bug broke on a daylight-saving date; should have tested a date across the change (Task 5, fix batch 1)
```

One more kind is for this skill alone: a step the helper's `times` lists as slow
becomes `- <agent or skill> [slow]: <step> took <s> seconds; the median of the run's other tasks is <m> (Task N)`.

Write what happened, not theories, and no code, file contents, or secrets.
Nothing needed correcting: write `- none` in the build log, so the log shows
the step ran, and stop there. Nothing goes to the cross-project file.

A `### Retro` section already in the log (from an early stop) gets the new
lines added to it, not a second section. If it holds `- none` and there are
now lines, the lines replace it.

When there are lines, they also go to one file outside the project, so a
repeat shows across projects. It's `~/.foundry/retro.md`, or the file named by
`FOUNDRY_RETRO_FILE` when that's set. The Read and Write tools don't expand a
shell expression, so resolve the path first, with one Bash call:

```
F="${FOUNDRY_RETRO_FILE:-$HOME/.foundry/retro.md}"; case "$F" in /*) ;; *) F="$PWD/$F" ;; esac; printf '%s\n' "$F"
```

Read the file at the path it prints (a missing file is fine: treat it as
empty; a long one, read to the end). Find any heading with the same project
and run as the one you're about to write, whatever its date, and the lines
under it: those are already written (a resumed session, a run that stopped early and
went on, or a session that finished first). Drop them from your lines. None
left: skip the append. Otherwise append the heading and the lines that are
left; a second block under the same heading text is fine, since the file is
only ever appended to. Copy lines as first written, never reworded, or the
check can't tell they're there (copy them from the build log's Retro section).

The heading is `## <date> | <project> | run-plan <plan file's name>`. The date is today's, from
`date +%F`, as `YYYY-MM-DD`. The project is the name of the repo's top folder
(what `basename "$(git rev-parse --show-toplevel)"` prints), not the subfolder
you're in; outside a git repo, the working folder's name.

Then append, with one Bash call that doesn't lean on the earlier one. Put the
heading and the lines between the `FOUNDRY_RETRO_END` markers, a blank line
first. No line of the entry may be that marker, or the shell would run the
lines after it:

```
F="${FOUNDRY_RETRO_FILE:-$HOME/.foundry/retro.md}"; case "$F" in /*) ;; *) F="$PWD/$F" ;; esac
mkdir -p "$(dirname "$F")" && cat >> "$F" <<'FOUNDRY_RETRO_END'

## 2026-11-23 | my-project | run-plan 2026-11-23-my-feature.md
- implement [fix-rounds]: edited the victim test, not the polluter, and needed three rounds; should have fixed the polluter (Task 3, fix rounds 1 to 3)
FOUNDRY_RETRO_END
echo "retro exit=$?"
```

Append, never rewrite: two sessions can finish together, and a rewrite loses
one's lines. The folder and the file are created if they're missing. If the
exit isn't 0, say in the report that the retro wasn't written, and go on.

A repeat is the same agent or skill with the same kind word as an earlier line
in that file (a line this same run wrote before an early stop isn't a repeat
of itself). When a new line is one, the report quotes both lines and offers
to work out a fix with the user through `brainstorm`.

Never edit an agent or skill file yourself, here or in the plugin's install
folder: a fix goes through the user and the repo's own review.

### Docs

Dispatch `the-foundry:docs` with the design section, the plan, the build
log, and the rulings file path. It updates the project's CLAUDE.md, README, and runbooks, and adds an
`### As built (YYYY-MM-DD)` subsection to the design section recording what
changed during the build, drawn from the build log's decisions.
It names by id any **Done when** item that changed or was dropped.
A plan rule
like "don't edit docs/design.md" is meant for the builders; tell the docs agent
it may add the "As built" subsection and nothing else. Commit, then
run the gate one last time, so the exit code you report is for `HEAD`.

### Report to the user

One message:
- what was built, in two or three sentences
- tasks and fix batches completed, with the commit range
- the final gate's command and exit code, quoted
- when the plan has ids, each one with its state at `HEAD`: met (and how
  it's checked), not met, or dropped, from the qa pass and the fix batches
  after it
- **Decisions I made**: every ruling from the build log, each with what it
  costs if it's wrong, so the user can check them
- parked findings and declined qa findings, with reasons
- the retro's line count, and any repeat it found, quoted
- the hand checks: each real path that needs the owner and each check that
  wasn't run, with its id where it has one and what to do. A plan with none
  says "the plan named no real-path checks"
- the work directory's path and its size (`du -sh`), and that it can be
  deleted once the branch is merged
- questions only the user can answer, numbered, with options and a
  recommendation; each ruling that changes what a user sees is one of them,
  with its `Tried:` or `Read:` ending
- the next step (push, PR, release) as a question. Shipping waits for their
  yes, and then the `ship` skill takes it from there.

Every number and every cause in this message comes from a command's output or a
file you read in this session, the way "Fix batches" asks it of qa's findings.
Mark anything else "not checked". The same goes for a number in a build-log
line. A total is counted from its rows in this session, not copied from a line
that already states one.

## 5. When to stop and ask

Only these stop the run:

- **A fix cap was hit** (three rounds on one task or batch). Bring the failing
  tests, what was tried, and two or three ways forward with a recommendation.
- **The plan is wrong in a way that changes what gets built**, and the design
  doesn't settle it. When the user's answers leave gaps and you fill them
  with calls of your own, write those into the design as yours ("Calls I
  made"), and give them `brainstorm`'s builder check (a cold read by a fresh
  read-only agent) before any builder is briefed on them. The user's own
  answers don't need it.
  Changing or dropping an item of the design's **Done when** list is a stop
  of this kind. Once the user answers, the design marks the old id dropped
  (date and why), a changed item takes the next number, and the plan's
  **Covers** lines follow, in one commit. A list the architect wrote
  itself changes by ruling.
- **Anything irreversible or outside the branch**: production, a migration on
  real data, deleting anything that isn't the run's scratch, a push, a merge,
  a tag, a release. The one write outside the branch that doesn't stop the run
  is the retro's append to `~/.foundry/retro.md` (or `FOUNDRY_RETRO_FILE`).
- **A secret or credential** would have to be read, written, or created.

Everything else (an ambiguous brief, a misread test, a task to split, a qa
finding to decline) you decide, log as a ruling, and keep going. A ruling the
user can see and reverse costs less than a run parked on a question. With the
helper, when a run ends early inside a task, `<helper> log N --flush` comes first,
then the retro. When you
do stop, write the retro first (see "Retro" in section 4: the build log's
section, then the append), put any repeat in the message, ask everything
that's open in one numbered message, with options, and log the stop in the
build log. The run waits for the answer; don't start
other tasks around it unless the user says to.

## 6. The build log

The run's memory lives on disk, because conversation memory doesn't survive
compaction. Keep it as the plan's last section, so it's committed with the
work and feeds the docs task:

```
## Build log

Gate: `<command>` (expect: <known expected failures>)
Branch: feat/<topic>, from <base sha>
Work dir: <path>

### Progress
- Task 1: complete (from a1b2c3d; gate exit 0; adversarial: 14 tests, 1 bug fixed in round 1)
- Task 2: fix round 2/3 done; open: test_expiry_dst, test_empty_reward

### Decisions made during the build
- Ruling (Task 2): <what you decided>. Why: <reason>. If wrong: <cost>.
- Ruling (Task 2): test_empty_reward is a real bug, not a misread; the brief says an empty reward reads "reward unknown".

### Parked
- Task 3: <finding>, parked because <reason>.

### From the qa pass (fix batch 1)
- Finding 1 (MEDIUM): fix. Shown by running (by qa: the failing request).
- Finding 2 (LOW): fix. Checked by me: read the helper's own docs; it does
  reject an empty value.
- Finding 3 (HIGH): fix. Checked by me: ran a real model session against the
  claim; it reproduced.
- Finding 4 (LOW): declined. <reason>

### Retro
- ...
```

**With the helper, it writes these lines.** `<helper> ruling N '<what>. Why:
<reason>. If wrong: <cost>.'` puts a ruling in the build log and in `rulings.md`
in the same words. Add `--rule` when it binds every later task, `--replaces K`
when it overturns ruling K, `--plan-fix` when it corrects the plan, and
`--misread` when a test misread the brief. `<helper> log N --note '<line>'` writes
any other Decisions line, and `<helper> log N --progress '<state>'` the progress
line. Text with a single quote in it goes in on standard input: give `-` and a
quoted heredoc. From `brief N` to the complete line, the helper keeps the build
log's copy, progress lines too, in `<work dir>/held.md`, so the tree the tester's
closing run was read on is still the tree at step 7. Write nothing into the plan
file by hand in that stretch. A task that ends `BLOCKED` takes `<helper> log N
--flush`.

**A figure is counted, not remembered.** A number in a ruling, a parked item or a
log line comes from `<helper> count '<command>'`, or from a command's output pasted
beside it.

**A ruling that changes what a user sees** (output text, accepted input such
as a grammar or a flag, a default, an error message, an exit code) is tried
before it's logged: run the case by hand, or read the reference the design
names. Its line ends `Tried: <command and what it showed>` or
`Read: <reference>`. It goes into the final report's questions as well as
Decisions. Trying and logging such a ruling doesn't stop the run. A ruling that
changes or drops an item of the design's **Done when** list still stops it, as
section 5 says.

**Resuming.** After compaction, a restart, or a new session: read the build
log and `git log`, and trust them over your memory. A task with a `complete`
line is done; don't redo it (its commit is the one whose subject starts
`Task N:`). For the task in progress, the base is `HEAD`, since its commit
hasn't happened yet. The work directory is the folder the header's `Work dir:`
line names, which may not be in the git directory.

**The retro picks up where it stopped.** A `### Retro` section in the build
log means the step ran up to that point (an early stop wrote it). When the run
finishes, write what happened since: add the new lines to that section, not a
second section, and if it holds `- none`, the new lines replace it. Then do
the file append from "Retro": it drops the lines the file already has, so
nothing is written twice.

**Check for a dispatch still running first.** A background agent sent before
compaction may still be working, and its result will arrive on its own.
Look for one (the agents your session lists as running, or a report file
changed in the last few minutes) before dispatching anything; two writers on
the branch is worse than a short wait. A round that landed without a log line
still counts toward the cap: if the report file has a section for round R+1,
log it as done.

Then:

- **Its line says `fix round R/3 done`:** re-run its open tests first, since
  a round may have landed just before the interruption. Still failing: the
  next round is R+1 (or a stop, if R was 3). Passing: carry on from step 7.
- **Uncommitted changes with no progress line:** an interrupted first
  dispatch. Check them against the brief, then either carry on from step 4 or
  discard them with the user's okay.
- **The work directory is gone** (a reboot, a cleaned git directory): make it
  again at the path the header names (`.foundry-run/` gets its `.gitignore`
  first), rebuild the brief and rules from the plan and `rulings.md` from the
  build log's rulings, and tell the next builder
  that the earlier report is lost and the working-tree diff is the record of
  what was tried. The builder's agent id is gone too, so the next round is a
  fresh dispatch. With the helper, `<helper> base N --plan '<plan>' --resume`
  then records the base of a task in progress. It refuses when a different base
  is already recorded.
- **`task-N-tests.md` holds a first half and no `## Second half`, or the work
  directory holds `copies/task-N`:** the tester went out beside the builder, and
  the second half is still owed, whatever the fix-round line says. Once neither is
  running: with the builder's report or the first half missing, `<helper> drop N`,
  and the task goes on in series. With both there and the tester's files not yet in
  the tree, carry on from item 1 of step 5's second half, the claim check, not from
  the bring; when the copy is gone and the files are not in the tree, the task goes
  on in series. With the files in the tree, `<helper> drop N` when the copy is still
  there, and carry on from item 4.
- **The work directory holds a `held.md`:** its lines aren't in the build log yet.
  `<helper> log N --flush` writes them, before anything else.

---

## Red flags

| Thought | What to do instead |
|---|---|
| "It's a two-line fix; I'll just make it" | Resume the builder. Your fix skips the adversarial round. |
| "Tests passed in the agent's report" | Run the gate yourself and read the exit code. |
| "Should I keep going?" | Yes. Stop only for section 5. |
| "One more fix round will do it" | Three is the cap. Stop and ask. |
| "I'll paste the plan so the agent has context" | Brief path, rules path, cited sections. Not the plan. |
| "test-engineer and implement can run together to save time" | Only as step 3's pair: one task, and the tester in its copy. One writer at a time in a tree. |
| "That qa finding is wrong; I'll skip it" | Decline it in the build log, with the reason. |
| "qa said so, so I'll brief the fix" | Look at its `Verified:` line. Only read? Check it first, whatever the check takes. |
| "I'll push so CI can check it" | Pushing waits for the user. |
| "The report says it refuses that input" | Run it before the test round, unless a command on its `Verified` line did. |
