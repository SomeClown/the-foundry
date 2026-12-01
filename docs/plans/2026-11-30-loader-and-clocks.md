# The loader and the clocks: implementation plan

- **Plan file:** `docs/plans/2026-11-30-loader-and-clocks.md`
- **Source of truth:** `docs/design.md` §7 "The loader and the clocks (v3.3.0)", including "Calls I made after the cold read (2026-11-30)" and "Open"
- **Branch:** `fix/loader-and-clocks` in the worktree `.claude/worktrees/loader-and-clocks`, from c3a0fcf (design), one commit past `main` at a72c314
- **Gate:** from the worktree root, each exit read from its own echo:
  ```
  FOUNDRY_PYTEST_PYTHON=$HOME/.venvs/foundry-pytest/bin/python python3 tests/run_tests.py; echo "exit=$?"
  FOUNDRY_PYTEST_PYTHON=$HOME/.venvs/foundry-pytest/bin/python LC_ALL=en_US.UTF-8 python3 tests/run_tests.py; echo "exit=$?"
  /usr/bin/python3 tests/run_tests.py; echo "exit=$?"
  LC_ALL=en_US.UTF-8 /usr/bin/python3 tests/run_tests.py; echo "exit=$?"
  claude plugin validate --strict .; echo "exit=$?"
  claude plugin validate --strict .claude-plugin/plugin.json; echo "exit=$?"
  claude plugin validate --profile directory .; echo "exit=$?"
  ```
  Expect exit 0 on all seven. Skips are expected on the two `/usr/bin/python3` legs only, each with a reason naming `FOUNDRY_PYTEST_PYTHON`. One exception: after Task 4 and before Task 5, the four test legs exit 1 with exactly three errors, all in `test_run_tests` and all in `LateStartTest` (Task 4 names them).
- **Rules for every agent:**
  - Work only in `.claude/worktrees/loader-and-clocks`. Never read or run anything in the main checkout above it.
  - No change to anything under `agents/`, the eight awk lines in `agents/investigate.md` included. No change to `.claude-plugin/plugin.json`, to the CHANGELOG's numbered entries, to any tag or to the `dist` branch. No version bump, no release, no new eval case, no eval run.
  - No new dependency. No new tracked file except `tests/test_skill_loader_tokens.py` (Task 2) and this plan. The repo holds 506 of the 512 files `tests/test_structure.py` allows.
  - `tests/test_structure.py` scans every tracked file with backslashes removed. No line may start with the four-letter p-a-s-s word: write `return` or `...` in an empty Python block, never that word. Never put the four-letter e-v-a-l word directly before a backtick. Never hand the whole environment along by name.
  - No command added to a skill may hold a dollar sign followed by a digit, or a brace followed by a digit. awk's whole line is written `$(0)`.
  - Keep every existing test's name. Only the test files a task names change.
  - The session cuts each task brief with the brief command as `skills/run-plan/SKILL.md` in this worktree has it (read the file, run that block), never as the loaded skill shows it. The installed `run-plan` is 3.2.0, and its `$0` arrive swapped for the plan's path.
  - `implement` changes skill text only. `test-engineer` writes and changes every file under `tests/`. `docs` writes `CONTRIBUTING.md`, `CHANGELOG.md` and §7's As built. The session runs and logs every measurement. One file-writing agent at a time.
  - Every number in a report comes from a command run in that session.

## 1. Goal and Approach

When this is done, `run-plan` reaches a session the way the file has it, whatever arguments it was loaded with, and a test fails if any file under `skills/` holds a token the loader acts on. The nine pattern-timing tests with a limit of 5 s or under, and the 10 s test that shares a helper with one of them, measure CPU time. In Python that is `time.process_time()`; in node it is `process.cpuUsage()`. The limits don't change. The three tests that read `pids` after a timed-out run of the hanging fixture run it again, up to three runs in all, when the fixture never started. They fail with a message saying so when it never starts.

For Part 3, a rerun was picked over a longer limit, for three reasons:
- It keeps the 2 s and 3 s limits and the `timed out after Ns` strings the tests pin.
- It costs nothing when the fixture starts on time.
- A longer limit only moves the threshold: CI's stall past 3 s has no known cause, so no limit is known to be long enough, and the extra seconds would be paid on every run.

A run in which the fixture never started is detected by the missing `pids` file. That run says nothing about the kill, so running it again in the same fixture root gives up no check. Every assertion is made on the run that wrote `pids`, so no pass happens without the stray child being seen killed.

## 2. Tasks

### Task 1: Count the timing failures on `main` before anything changes

- **What to do:** the session runs this and nothing else runs alongside it: no gate and no builder, so the load is the measurement's own.
  1. Make a temporary detached worktree of a72c314: `W="$TMPDIR/foundry-a72c314"; git worktree add --detach "$W" a72c314; echo "exit=$?"`. If the worktree isolation refuses this, stop and ask. Don't swap in a copy made with `git archive`.
  2. Set `L` to a log folder in the session's scratchpad. From `$W`, run the loop below on `/usr/bin/python3`.
  3. Log both counts in the build log, whatever they are.
  4. Remove the worktree: `git worktree remove "$W"; echo "exit=$?"`.

  ```bash
  TEN='test_no_hostile_rollback_line_takes_a_second_in_either_engine|test_five_thousand_backticks_after_the_rollback_label_take_under_a_second|test_watch_line_takes_under_a_second_on_a_long_mark_run|test_a_trace_holding_the_largest_saved_shape_takes_no_time_to_hit_or_miss|test_today_half_a_megabyte_of_bash_calls_with_no_write_is_handled_in_seconds|test_today_twenty_uncalled_function_definitions_in_one_command_are_handled_in_seconds|test_a_message_of_a_few_kilobytes_takes_no_time_in_either_engine|test_today_a_long_hostile_last_message_is_handled_in_seconds_in_node|test_a_long_line_with_no_closing_delimiter_is_scored_quickly|test_two_releases_answers_a_long_trace_of_labels_at_once'
  cd "$W" && mkdir -p "$L" && for i in $(seq 1 20); do
    /usr/bin/python3 tests/run_tests.py > "$L/full-$i.txt" 2>&1 &
    F=$!
    /usr/bin/python3 tests/run_tests.py tests/test_eval_cases_adversarial.py tests/test_head_to_head.py tests/test_eval_cases.py > "$L/timed-$i.txt" 2>&1; echo "run $i timed exit=$?"
    wait "$F"; echo "run $i full exit=$?"
  done
  grep -lE "^(FAIL|ERROR): ($TEN) " "$L"/timed-*.txt | wc -l
  grep -hE '^(FAIL|ERROR):' "$L"/timed-*.txt | sort | uniq -c
  ```
  - The first count is the runs, out of 20, in which one of the changed tests failed: the nine, plus the 10 s test that moves with its helper.
  - The second count lists every failure, so failures of other tests show up and are logged apart from those.
  - One iteration was run here on the branch: the timed files exit 0 after 59 s, the full pass exit 0 after 144 s. Twenty iterations take about 48 minutes, so run the loop in the background.
- **Files:** none (the logs go to the session's scratchpad).
- **Covers:**
  - AC-4: The changed timing tests are run 20 times beside the full runner, on `main` first and then on the branch, and both counts are logged whatever they are.
- **Verify:** 20 lines of `run N timed exit=` and 20 of `run N full exit=`, and the two counts written in the build log. `git worktree list` no longer shows `$W`.
- **Builder:** None. The session runs it.

### Task 2: The brief command's `$(0)`, and the pin on loader tokens

- **What to do:**
  - `implement`: in `skills/run-plan/SKILL.md`, in the brief command's awk script, change each of the five `$0` to `$(0)`: one on line 92, two on line 99, one each on lines 100 and 101. Change no other byte.
  - Adversarial round, `test-engineer`: create `tests/test_skill_loader_tokens.py`, standard library only. It must contain:
    - A test that reads every file under `skills/` (all files, `skills/debug/references/techniques.md` included; assert that it is in the set) and fails listing `file:line:token` for each match of this pattern (run against the real files and the strings below):
      `re.compile(r"\$\{?[0-9]|\$ARGUMENTS|\$\{CLAUDE_(?:SKILL_DIR|PLUGIN_ROOT|SESSION_ID)\}|\\\$|!`")`
    - A test that each of these, put into the text of a copy of `skills/run-plan/SKILL.md` in memory, is caught: `$0`, `$1`, `$9`, `${1}`, `${1:-x}`, `$00`, `word$0`, `$ARGUMENTS`, `$ARGUMENTS[0]`, `${CLAUDE_SKILL_DIR}`, `${CLAUDE_PLUGIN_ROOT}`, `${CLAUDE_SESSION_ID}`, `\$0`, `\$ARGUMENTS`, `\$HOME`, ``!`date` ``.
    - A test that these pass: `$N`, `"$PLAN"`, `${f}`, `$(0)`, `$(wc -l < "$B")`, `$HOME`, `${N:?}`, `$@`, `$f1`, `price 5$`.
    - A docstring saying the list was read on Claude Code 2.1.318, and that `${1}` is a guard: the loader leaves it alone today.
  - Then the session:
    - Runs the AC-2 comparison below. It is the command run before the build, with the stand-in rewrite dropped and guards added so it can't pass before the rewrite.
    - Runs the AC-1 load below (a suggestion, not run by the architect).
    - Logs both.
  - AC-2, from the worktree root:
    ```bash
    /usr/bin/python3 -c '
    import re, subprocess, tempfile, pathlib, os
    def block(text):
        s = text.index("### Step 2: Write the brief"); e = text.index("### Step 3", s)
        b = re.findall(r"^```bash\n(.*?)^```$", text[s:e], re.S | re.M); assert len(b) == 1; return b[0]
    old = block(subprocess.run(["git", "show", "a72c314:skills/run-plan/SKILL.md"], capture_output=True, text=True, check=True).stdout)
    new = block(pathlib.Path("skills/run-plan/SKILL.md").read_text())
    assert old != new and "$0" not in new and new.count("$(0)") == 5, "the rewrite is not in the file"
    def cut(cmd, plan, n, out):
        p = subprocess.run(["bash", "-c", cmd], env=dict(PATH=os.environ["PATH"], PLAN=str(plan), N=str(n), OUT=out), capture_output=True)
        f = pathlib.Path(out) / ("task-%s-brief.md" % n)
        return p.returncode, p.stdout.replace(out.encode(), b"OUT"), p.stderr.replace(out.encode(), b"OUT"), f.read_bytes() if f.exists() else None
    cuts = diffs = 0
    with tempfile.TemporaryDirectory(dir=os.environ["TMPDIR"]) as t:
        for plan in sorted(pathlib.Path("docs/plans").glob("*.md")):
            ns = sorted({int(x) for x in re.findall(r"^#+[ \t]+Task[ \t]+([0-9]+)", plan.read_text(), re.M)} | {0, 99})
            for n in ns:
                a = cut(old, plan.resolve(), n, t + "/a"); b = cut(new, plan.resolve(), n, t + "/b"); cuts += 1
                if a != b: diffs += 1; print("DIFF", plan, n)
    print("cuts", cuts, "diffs", diffs); raise SystemExit(1 if diffs else 0)
    '; echo "exit=$?"
    ```
  - AC-1 (suggestion, not run by the architect): `SID=$(uuidgen | tr 'A-Z' 'a-z'); claude -p '/the-foundry:run-plan docs/plans/2026-11-30-loader-and-clocks.md' --plugin-dir . --session-id "$SID" --tools ''; echo "exit=$?"`. Then:
    - Find `"$SID.jsonl"` under `~/.claude/projects/`.
    - Take the string value in it that holds `### Step 2: Write the brief`, and cut its bash block with the same regex as `brief_command()` in `tests/test_task_brief.py:17-26`.
    - Check that the block equals the file's byte for byte, holds `$(0)` five times, and doesn't hold the plan's path.
    - If the block holds `$0` or the plan path, the installed 3.2.0 copy loaded instead of the worktree's. Log that and ask; don't call AC-1 met.
- **Files:**
  - `skills/run-plan/SKILL.md`: five tokens on lines 92, 99, 100, 101.
  - `tests/test_skill_loader_tokens.py`: new.
- **Covers:**
  - AC-1: `run-plan`, loaded with an argument in a real session, holds the brief command byte for byte as the file has it.
  - AC-2: The rewritten command cuts the same bytes as today's for every task of every plan in `docs/plans/`.
  - AC-3: The pin fails when each token it lists is put into a skill, and passes on the skills as they are.
- **Verify:**
  - `grep -n '\$0' skills/run-plan/SKILL.md` prints nothing (exit 1).
  - `grep -o '\$(0)' skills/run-plan/SKILL.md | wc -l` prints 5.
  - `/usr/bin/python3 tests/run_tests.py tests/test_skill_loader_tokens.py tests/test_task_brief.py tests/test_task_brief_adversarial.py tests/test_claim_checks.py tests/test_run_plan_mechanics.py tests/test_ship_retro.py tests/test_ship_merge_method.py; echo "exit=$?"` gives exit 0.
  - The AC-2 command prints `cuts N diffs 0` and exits 0. N is 127 plus this plan's tasks, 0 and 99.
  - The gate exits 0.
- **Builder:** `implement`. The adversarial round is `test-engineer`'s.

### Task 3: Nine timing tests on CPU time

- **What to do (`test-engineer`):** change only the clock. Limits, inputs, messages, docstrings and names stay.
  - `tests/test_eval_cases_adversarial.py`, in `RollbackTriedTimingTest.timed_python` (1230, 1232), `PollutedTestRanTheCheckAdversarialTest.timed_python` (1676, 1678) and `DebugItemAEnginesAndTimeTest.timed` (1990, 1992): change `time.perf_counter()` to `time.process_time()`.
  - In the node scripts of the same three helpers (1239, 1685, 1997), change
    `const a = process.hrtime.bigint(); r.test(d.t); console.log(Number(process.hrtime.bigint() - a) / 1e9);`
    to
    `const a = process.cpuUsage(); r.test(d.t); const u = process.cpuUsage(a); console.log((u.user + u.system) / 1e6);`
    (run here on node v22.17.1).
  - `DebugItemAEnginesAndTimeTest`'s 10 s node test moves with its helper. Its number stays.
  - `tests/test_head_to_head.py:2556-2558`: `time.monotonic()` becomes `time.process_time()`. The work, `compare.made_up`, runs in-process.
  - `tests/test_eval_cases.py:1695` and `:1701`: `time.time()` becomes `time.process_time()`.
  - Leave alone: the 10 s tests at `tests/test_eval_cases_adversarial.py:2263-2274`, the inline 10 s node script at 2322, the 30 s and 120 s tests at 2961-3048, `tests/test_check_parts_adversarial.py`'s 20 s tests, and the 20 s test at `tests/test_rulings_reach_the_tester.py:384-390` (the owner's open question, drafted on "stays").
  - In the report, give for each of the ten changed tests the burn that Task 6 will put inside its timed region (see Task 6), and show it red once in a throwaway copy that isn't kept.
- **Files:**
  - `tests/test_eval_cases_adversarial.py`
  - `tests/test_head_to_head.py`
  - `tests/test_eval_cases.py`
- **Covers:**
  - AC-5: Each changed timing test still fails on a slow input.
  - AC-4: The changed timing tests are run 20 times beside the full runner, on `main` first and then on the branch, and both counts are logged whatever they are.
- **Verify:**
  - `grep -n 'perf_counter\|hrtime' tests/test_eval_cases_adversarial.py` shows only line 2322's script.
  - `/usr/bin/python3 tests/run_tests.py tests/test_eval_cases_adversarial.py tests/test_head_to_head.py tests/test_eval_cases.py; echo "exit=$?"` gives exit 0.
  - The gate exits 0.
- **Builder:** `test-engineer`. There is no separate adversarial round, since the change is to tests; log that as a ruling.

### Task 4: Pin the hang tests' race with a fixture that starts late

- **What to do (`test-engineer`; debug skill §5, step 2: the test is at fault, so `test-engineer` writes the pin and the fix):**
  - In `tests/test_run_tests.py`, move the bodies of the three tests into `RunnerCase` methods that take the fixture text:
    - `check_hang_killed(self, text)`: from `HangTest.test_a_hang_is_killed_with_its_stray_child_and_reported_as_a_timeout`, lines 364-375.
    - `check_stubborn_killed(self, text)`: from `HangTest.test_a_child_that_ignores_sigterm_is_killed_after_the_grace_period`, 377-387.
    - `check_failing_and_hanging(self, text)`: from `FailureShapesTest.test_a_failing_file_and_a_hanging_file_in_one_run_both_report_and_the_rest_still_count`, 340-360.
  - Each of the three tests becomes one call, with `HANG`, `HANG_IGNORING_SIGTERM` and `HANG` as today. Names stay.
  - Add the late fixtures beside `HANG_BODY` (line 47). They were run against today's tests; the delay must come before the SIGTERM-ignore line, or the stubborn test passes:
    ```python
    LATE = 'L = os.path.join(HERE, "late-once"); os.path.exists(L) or (open(L, "w").close(), time.sleep(5))'
    HANG_LATE = module(HANG_BODY % LATE)
    HANG_IGNORING_SIGTERM_LATE = module(HANG_BODY % (LATE + "; import signal; signal.signal(signal.SIGTERM, signal.SIG_IGN)"))
    ```
    A comment says the first start in a fixture root is 5 s late and later starts in the same root aren't.
  - Add `class LateStartTest(RunnerCase)` with three tests, each calling its helper with the late fixture:
    - `test_a_hang_is_killed_with_its_stray_child_when_the_fixture_starts_5s_late`
    - `test_a_child_that_ignores_sigterm_is_killed_when_the_fixture_starts_5s_late`
    - `test_a_failing_file_and_a_hanging_file_both_report_when_the_fixture_starts_5s_late`
  - Don't touch `tests/run_tests.py`.
- **Files:** `tests/test_run_tests.py`.
- **Covers:**
  - AC-6: The late-start pin fails before the fix and passes after, for each of the three tests that read `pids` after a timed-out run.
- **Verify:**
  - `/usr/bin/python3 -m unittest discover -s tests -t tests -p test_run_tests.py -k LateStartTest -v; echo "exit=$?"` gives exit 1, `Ran 3 tests`, `FAILED (errors=3)`. Each error is `FileNotFoundError: [Errno 2] No such file or directory: '<tmp>/tests/pids'`.
  - `... -k HangTest -k FailureShapesTest` gives exit 0.
  - The gate's four test legs show exactly those three errors and nothing else, and the three validates exit 0. This is the expected failure the header names. The session logs it as AC-6's "before".
- **Builder:** `test-engineer`.

### Task 5: The hang tests run again when the fixture never started

- **What to do (`test-engineer`):**
  - In `tests/test_run_tests.py`, add `RunnerCase.run_until_started(self, root, *args, tries=3)`, returning `(CompletedProcess, seconds)` for the first run after which `root / "tests" / "pids"` exists:
    - Each try times its own `self.run_runner(root, *args)` with `time.monotonic()`.
    - Reruns use the same `root`, so the late-once marker holds.
    - When no try leaves `pids`, `self.fail("the hanging fixture never started in %d runs (%s)" % (tries, " ".join(args)))`.
  - The three `check_*` helpers call it in place of their timed `run_runner`. Every existing assertion stays and is made on the returned run and its seconds: exit code, gate lines, `< 20` / `< 30`, `>= 2`, `read_pids`, `assert_gone_within`.
  - Add `LateStartTest.test_a_fixture_that_never_starts_fails_saying_so`. It uses a fixture that writes a mark and never gets going (suggested, not run: `module(HANG_BODY % 'open(os.path.join(HERE, "starts"), "a").write("x"); time.sleep(60)')`) with `--timeout 1`. It asserts:
    - `assertRaisesRegex(AssertionError, "never started")` around `run_until_started`;
    - that `starts` holds exactly three marks (the bound);
    - that no `pids` exists.
  - Update the module docstring's "Waits use files as handshakes" sentence to say a run whose fixture never started is run again, at most three times.
- **Files:** `tests/test_run_tests.py`.
- **Covers:**
  - AC-6: The late-start pin fails before the fix and passes after, for each of the three tests that read `pids` after a timed-out run.
- **Verify:**
  - `/usr/bin/python3 -m unittest discover -s tests -t tests -p test_run_tests.py -k LateStartTest -v; echo "exit=$?"` gives exit 0 with `Ran 4 tests`.
  - `-k HangTest -k FailureShapesTest` gives exit 0.
  - `/usr/bin/python3 tests/run_tests.py tests/test_run_tests.py` gives exit 0 three times in a row.
  - The gate exits 0.
  - The session logs AC-6's "after", and the build log says plainly that CI's stall was not reproduced here.
- **Builder:** `test-engineer`.

### Task 6: Measure on the branch, and show each changed timing test still fails

- **What to do (the session):**
  - **AC-4 after:** run Task 1's loop from the branch worktree (no temporary worktree), with a fresh `L`, nothing else running. Log both counts beside Task 1's. If `main` showed no failure, say so: the case rests on what is measured.
  - **AC-5:** in a throwaway detached worktree of the branch tip (`git worktree add --detach "$TMPDIR/foundry-proof" HEAD`, removed afterwards), put a burn inside each changed test's timed region, in each engine it times. Run that test alone with `-k`, read FAIL with a figure above its limit, and log the line. Burn sizes were measured here:

    | Limit | Engines | Python burn | node burn |
    |---|---|---|---|
    | 1.0 s (Rollback's three, Polluted's 1.0 s test) | Python and node | `re.compile(r"(a+)+$").search("a" * 26 + "b")` beside `pattern.search(text)` (4.3 s) | `/(a+)+$/.test("a".repeat(26) + "b");` beside `r.test(d.t)` (4.5 s) |
    | 2.0 s (DebugItemA) | Python and node | 26 a's | 26 a's |
    | 5.0 s (Polluted's two) | Python and node | 27 a's (8.7 s) | 27 a's (9.0 s) |
    | 10 s (DebugItemA's node test, moved with its helper) | node | none | 28 a's (18 s) |
    | 2 s (head-to-head) | Python | 26 a's, before `self.counted(...)` inside the timed lines | none |
    | 5 s (eval_cases) | Python | 27 a's, inside the loop | none |

    A limit lowered to zero doesn't count as a proof: it goes red even if the clock reads nothing.
- **Files:** none (logs in the scratchpad and the build log).
- **Covers:**
  - AC-4: The changed timing tests are run 20 times beside the full runner, on `main` first and then on the branch, and both counts are logged whatever they are.
  - AC-5: Each changed timing test still fails on a slow input.
- **Verify:**
  - Both AC-4 counts are in the build log.
  - Ten FAIL lines are logged, each naming its test, its engine and a figure above its limit.
  - `git worktree list` shows neither temporary worktree.
- **Builder:** None. The session runs it.

### Task 7: CONTRIBUTING's rule, the changelog entry, and §7's As built

- **What to do (`docs`):**
  - **`CONTRIBUTING.md`:** add a short paragraph at the end of Process step 2's item, after "the structural tests fail otherwise." and before step 3. It says:
    - What a skill's text may not hold: a dollar sign followed by a digit, or by a brace and a digit; `$ARGUMENTS`; `${CLAUDE_SKILL_DIR}`, `${CLAUDE_PLUGIN_ROOT}`, `${CLAUDE_SESSION_ID}`; a backslash before a dollar sign; an exclamation mark before a backtick.
    - Why: when a skill loads, the loader swaps these for arguments or paths, eats the backslash, or runs the command.
    - That an ordinary shell variable and `$(...)` are fine, and awk's whole line is `$(0)`.
    - That the brace-and-digit form is a guard, not something the loader swaps today.
    - That the list was read on Claude Code 2.1.318, the version `.github/workflows/ci.yml` pins, so whoever moves that pin checks the list again.
    - That `tests/test_skill_loader_tokens.py` enforces it.

    Reword no existing sentence. Add no fenced block, no line starting with `claude plugin validate` (`tests/test_ci_workflow.py:218-228` wants exactly three) and no `claude plugin eval .` command (`tests/test_structure.py:622-628`, `:1363-1369`). Put nothing after "## Releasing to the plugin directory" (`tests/test_directory_release.py:100-103` reads its bash blocks). Nothing may gate on cost (`NoCostGatesPinsTest`, `tests/test_structure.py:797`).
  - **`CHANGELOG.md`:**
    - Under `## [Unreleased]`, change "Two batches." to "Three batches." and add a clause naming the third.
    - Add `### The loader and the clocks` after `### Steadier measuring`'s list. Point to `docs/design.md` section 7 and this plan. Give one bullet each: the `$(0)` rewrite and the pin; the ten timing tests on CPU time, limits unchanged, the 20 s check-script test left on its wall clock; the hang tests' rerun.
    - Numbered entries stay byte for byte (`tests/test_docs_as_built_and_results.py:378-404`, `tests/test_docs_sweep_in_parts.py:275-282`).
  - **`docs/design.md`:** append `### As built (<date>)` at the end of §7, from the build log:
    - the AC-1 and AC-2 results;
    - both AC-4 counts as they are;
    - the ten AC-5 proofs;
    - AC-6 before and after;
    - that the 10 s test moved with its helper;
    - that CI's stall was not reproduced;
    - the owner's answer on the 20 s test.
- **Files:**
  - `CONTRIBUTING.md`
  - `CHANGELOG.md`
  - `docs/design.md`
- **Covers:**
  - AC-7: The gate is green on both Pythons, in both locales, with the three validates.
- **Verify:**
  - `/usr/bin/python3 tests/run_tests.py tests/test_ci_workflow.py tests/test_directory_release.py tests/test_structure.py tests/test_docs_sweep_in_parts.py tests/test_docs_as_built_and_results.py tests/test_area_lead_docs.py tests/test_retro_pin_mutations.py tests/test_check_before_building_pin_mutations.py tests/test_release_readiness_adversarial.py; echo "exit=$?"` gives exit 0.
  - The full gate: all seven exits 0.
- **Builder:** `docs`.

## 3. Data / Schema Changes

None.

## 4. Risks and Coupling

- **OWNER DECISION, the 20 s check-script test** (`tests/test_rulings_reach_the_tester.py:384-390`). The plan is drafted on the recommended answer: it stays on its wall clock, untouched. If the owner picks CPU time instead:
  - Task 3 also changes that test. Its work runs child processes, so it has to read the process's own CPU (`time.process_time()`) plus its children's (`os.times()` `children_user + children_system`, before and after; `ws.check()` waits for its children).
  - Task 1's and Task 6's loops add that file and its test name.
  - Task 6 adds an eleventh proof, a burn in a child.
  - Task 7's CONTRIBUTING and changelog text say a hang in that script is no longer caught by that test.
- **NEEDS A YES, Part 3's builder.** §7 Part 3 says the fix goes "through `implement`". The brief's who-does-what, and debug skill §5 step 2 (the test is at fault, so `test-engineer` writes the pin and the fix), both give it to `test-engineer`. The plan follows those. Everything changes inside `tests/test_run_tests.py`.
- **The session's own `run-plan` is the installed 3.2.0.** Loaded with this plan's path, it hands over its brief command with `$0` swapped for the path: the fault this batch fixes. The header rule makes the session cut briefs from the worktree file.
- **AC-1 and the plugin name.** `--plugin-dir .` and the installed `the-foundry` share a name. The check tells them apart, since only the worktree's block holds `$(0)`. If the installed copy loads, AC-1 isn't met, and the session asks.
- **Existing tests a task must not break:**
  - Only Tasks 4 and 5 move existing tests. The three hang tests' bodies go into helpers, with names and assertions kept.
  - No test holds the brief command's text. `brief_command()` (`tests/test_task_brief.py:17-26`) cuts it at run time. `tests/test_task_brief_adversarial.py` compares against 75ad32e through `git show`. `tests/test_run_plan_mechanics.py:187` ALLOWED holds watched sentences, not the block.
  - The last batch's dollar-digit pins still hold: `tests/test_claim_checks.py:441-457, 499-501`, `tests/test_run_plan_mechanics.py:642-645`, `tests/test_ship_retro.py:119-127`, `tests/test_ship_merge_method.py:44, 177-187`.
  - Task 7's limits are listed in Task 7.
- **The late-start tests add about 25 s** of wall time to `test_run_tests.py` on every run: a timed-out first run plus a rerun each, the stubborn rerun with its 5 s grace, and three 1 s runs for never-started. The file runs side by side with the rest.
- **The file cap:** 506 + 2 = 508 of 512.
- **AC-4 takes about 48 minutes a side** and must run with nothing else on the machine, or the two counts aren't comparable.
- **A rerun hides a first start that stalls.** That is by design, and the stall's cause on CI is still unknown. The build log says so.

Security: the brief command is a shell command fed a plan path from outside (`$PLAN`), and its awk changes. A change that cut different bytes, or ran differently, would reach every brief. Task 2 guards it with the AC-2 byte comparison over every plan (exit codes and messages included) and the brief tests that run the command.
Security: the loader runs an exclamation-mark-and-backtick command found in a skill's text at load, and swaps argument tokens into commands. Task 2's pin fails on either token anywhere under `skills/`.
Security: AC-1 is a new call out of the process, a headless `claude -p` session. Task 2 runs it with every tool denied (`--tools ''`), the worktree as the plugin, and a prompt holding only the plan's path. The session file is read locally, and only the cut block is compared and logged.

## 5. Testing Strategy

- **Task 2:** a new unit pin, `tests/test_skill_loader_tokens.py`: a scan of the real files, mutations for each token, and the ordinary forms that pass.
- **Task 3:** no new tests. Ten existing tests change their clock. AC-5's proofs are run once at Task 6 and not kept, since a kept proof would burn more CPU than its limit on every gate run.
- **Tasks 4 and 5:** integration tests through the runner. Task 4 adds three late-start tests; Task 5 adds the never-started test.
- **`test-engineer`'s adversarial points:**
  - The pin must stay quiet on `$(0)` and `${f}`.
  - The rerun must reuse its root and assert on the run that wrote `pids`.
  - The never-started test must prove the bound of three.

AC-1: Task 2; command: the AC-1 load in Task 2 (suggested, not run by the architect); real path at Task 2 (runs unattended): `claude -p '/the-foundry:run-plan docs/plans/2026-11-30-loader-and-clocks.md' --plugin-dir . --session-id "$SID" --tools ''`, then compare the session file's brief block with the file's, byte for byte
AC-2: Task 2; command: the AC-2 comparison in Task 2 prints `diffs 0` and exits 0; real path at Task 2 (runs unattended): the AC-2 comparison command, which cuts every task of every plan in `docs/plans/` with both commands
AC-3: Task 2; test; real path: none: a property of the test suite, no user runs it
AC-4: Tasks 1, 3 and 6; command: Task 1's loop, run from a72c314 and then from the branch; real path: none: a measurement the session logs
AC-5: Tasks 3 and 6; command: the ten burns in Task 6, each run alone; real path: none: a property of the tests, proven once and not kept
AC-6: Tasks 4 and 5; test; real path: none: a property of the test suite, no user runs it
AC-7: Task 7; command: the gate in the header; real path at Task 7 (runs unattended): the gate's seven commands, each exit read from its own echo

## 6. Out of Scope

- Agent text, `agents/investigate.md`'s eight awk lines included.
- The wall-clock limits from 10 s to 120 s.
- The 20 s check-script test, unless the owner says otherwise.
- `tests/run_tests.py` itself.
- Finding why CI's fixture stalled.
- Keeping AC-1's or AC-5's checks as scripts.
- A version bump, a tag, a `dist` push, a release, a new eval case, any eval run beyond AC-1's one headless load.
- The last batch's single-command pins (they stay).

## Build log

Gate: the seven commands in the header, each exit read from its own echo (expect: exit 0 on all seven; skips on the two `/usr/bin/python3` legs only)
Branch: fix/loader-and-clocks, from c3a0fcf (the design; the plan is 75290c8)
Work dir: /Users/someclown/dev/claude/the-foundry/.git/worktrees/loader-and-clocks/foundry-run/2026-11-30-loader-and-clocks/

### Progress
- Task 1: complete (from 75290c8; no gate, nothing in the tree changed; the loop ran from a temporary detached worktree of a72c314 on `/usr/bin/python3`, 20 runs: one of the ten changed tests failed in 9 of 20 runs, ten failing subtests in all: `test_a_trace_holding_the_largest_saved_shape_takes_no_time_to_hit_or_miss` in Python on the 140 KB miss 7 times and on the 140 KB hit twice, and `test_no_hostile_rollback_line_takes_a_second_in_either_engine` in Python once; the 20 s check-script test failed in 0 of 20; all 20 full passes beside them exited 0; the load average printed after each timed run ran from 66 to 186 on 10 cores; the temporary worktree is removed; logs in the session's scratchpad under `ac4/before`; AC-4)
- Task 2: complete (from cea233d; gate exit 0 on all seven lines, `Ran 4221` with no skips on the pytest Python and `Ran 4220` with 5 skips on `/usr/bin/python3`, in both locales; adversarial: 5 tests in the new `tests/test_skill_loader_tokens.py`, no bug found, no fix round; one note went back to test-engineer after the session read the file: the pin now scans the files git tracks under `skills/` and reads them as UTF-8, so a stray `.DS_Store` can't crash it; the session checked that the pin's scan reports the five `$0` in the text at a72c314 and nothing in the text now; AC-1, AC-2, AC-3; real path AC-1: exit 0; real path AC-2: exit 0, `cuts 136 diffs 0`)
- Task 3: complete (from 02883a4; gate exit 0 on all seven lines, `Ran 4221` with no skips on the pytest Python and `Ran 4220` with 5 skips on `/usr/bin/python3`, in both locales; built by test-engineer, no separate adversarial round, no fix round; the session read the whole diff: 13 lines in three test files, each a clock and nothing else, `time.process_time()` in Python and `process.cpuUsage()` in node, limits unchanged; test-engineer reported each of the ten changed tests red in a throwaway copy with a slow pattern inside the timed region, in every engine it times, and the session runs those proofs itself at Task 6; AC-4, AC-5)
- Task 4: complete (from 63dc0cd, committed with Task 5; AC-6's "before", run by the session: `tests/run_tests.py tests/test_run_tests.py` exited 1 on `/usr/bin/python3` and on the pytest Python, `Ran 40 tests`, `FAILED (errors=3)`, the three errors were the three `LateStartTest` tests and each was `FileNotFoundError` on `<tmp>/tests/pids`; the eleven `HangTest` and `FailureShapesTest` tests passed with their bodies moved into helpers; AC-6)
- Task 5: complete (from 63dc0cd, one commit with Task 4; gate exit 0 on all seven lines, `Ran 4228` with no skips on the pytest Python and `Ran 4227` with 5 skips on `/usr/bin/python3`, in both locales; built by test-engineer; fix round 1 of 3, on the new tests, from the session's read of the diff; AC-6's "after": the three late-start tests pass, and the session read that every assertion the three old test bodies made is still made, on the run that wrote `pids`; test-engineer ran `tests/test_run_tests.py` under the runner five times on `/usr/bin/python3` and three on the pytest Python, exit 0 each; CI's stall was not reproduced here, and why that machine was slow that once is not known; AC-6)
- Task 6: complete (from 7f55097; no gate, nothing in the tree changed; AC-4 after, the same loop from the branch worktree on `/usr/bin/python3`, 20 runs: one of the ten changed tests failed in 0 of 20 runs, against 9 of 20 on a72c314; the 20 s check-script test failed in 0 of 20, as before; all 20 full passes exited 0; the load average printed after each timed run ran from 87 to 153, against 66 to 186 before; AC-5, run by the session in a throwaway detached worktree of 7f55097 with a slow pattern put inside each timed region and every limit as it was: 10 of 10 tests went red, 41 failing lines, each figure above its limit: 4.28 to 4.48 s against 1.0 s for `RollbackTriedTimingTest`'s three in Python and node, 8.78 to 8.97 s against 1.0 s and 8.71 to 9.35 s against 5.0 s for `PollutedTestRanTheCheckAdversarialTest`'s three in Python and node, 4.38 s in Python and 17.86 s in node against 2.0 s and 17.82 to 18.27 s in node against 10 s for `DebugItemAEnginesAndTimeTest`'s two, 4.34 s against 2 s for the head-to-head test, 8.71 s against 5 s for the release-labels test; both temporary worktrees are removed; outputs in the run folder as `ac4-before.txt`, `ac4-after.txt` and `ac5-proofs.txt`; AC-4, AC-5)
- Task 7: complete for `CONTRIBUTING.md` and `CHANGELOG.md` (from ef60771; gate exit 0 on all seven lines, `Ran 4228` with no skips on the pytest Python and `Ran 4227` with 5 skips on `/usr/bin/python3`, in both locales; built by docs; one sentence of the changelog entry went back after the session read it, since it said all three hang tests errored on CI when one did; the design's "As built" follows the qa pass; AC-7; real path AC-7: exit 0)

### Decisions made during the build
- Ruling (before Task 1): the owner answered the design's one open question on 2026-11-30 with "Approve, start build": the 20 s check-script test in `tests/test_rulings_reach_the_tester.py` stays on its wall clock, untouched. The plan was drafted on that answer, so no task changes.
- Ruling (Task 1): the session started Task 1's loop before the owner approved the written section, while the ask was open. Why: it is a measurement of `main`'s commit from a temporary checkout and changes no file. Its timed set also holds `tests/test_rulings_reach_the_tester.py`, so the count covered either answer to the open question; Task 6 runs the same script, so the two sides match. If wrong: nothing to undo; the count stands or is run again.
- Ruling (Tasks 4 and 5): two dispatches, one commit. After Task 4 the session runs `tests/test_run_tests.py` alone on both Pythons and reads the three expected errors as AC-6's "before"; the full gate runs once, after Task 5, and the commit's subject starts `Tasks 4, 5:`. Why: the skill commits a task only on a green gate, and a full gate to show three errors the plan already names costs ten minutes for nothing new. If wrong: a break Task 4 made outside `tests/test_run_tests.py` shows one dispatch later, in the same commit.
- Ruling (Tasks 4 and 5): `test-engineer` writes the pin and the fix, where the design's Part 3 says the fix goes through `implement`. Why: everything changes inside `tests/test_run_tests.py`, a test file, and test files are `test-engineer`'s. If wrong: the fix had no second pair of eyes before the qa pass, which reads it.
- Ruling (Task 3): no separate adversarial round, as the plan says: the change is to tests, written by `test-engineer`. The session reads the diff, Task 6 shows each changed test still fails, and the qa pass reads it. If wrong: a clock changed in a way that can't fail is caught at Task 6, not at Task 3.
- Ruling (every task): briefs are cut by running the brief command as `skills/run-plan/SKILL.md` in this worktree has it, taken from the file by a script in the work dir (`cut_brief.sh`). The session loaded `run-plan` with no arguments, so the loaded text held its `$0` too; the file is used all the same, as the plan's header says.
- Ruling (Tasks 4 and 5, the `debug` skill's order): the cause, in one sentence, is that three tests read `pids` after a run capped at 2 s or 3 s, and the fixture writes `pids` only once its test body runs, so a start slower than the limit leaves no file. Evidence: on CI run 46570204093, attempt 1, the three assertions before the read passed (the kill happened) and the file was absent; nothing in the fixture or the tests removes it; a fixture whose start is 5 s late gives the same error at the same lines here. What is not known is why that machine was slow that once: here the fixture wrote the file in 0.08 to 0.25 s over 85 trials, so CI's stall was not reproduced. The test is at fault, so `test-engineer` writes the pin and the fix (the skill's section 5, step 2).
- Ruling (Task 5): each run that is done again writes one line to stderr naming the test, the limit and the try (for example `the hanging fixture had not started when the 3 s limit fired; run 2 of 3`). Why: the `debug` skill warns that a retry hides its cause, and a stall that leaves no trace can't be counted next time. If wrong: one more line of test output. The side-by-side runner prints a module's output only when the module fails, so in those legs a rerun that then passes still leaves no trace; CI's one-process leg shows the line. Showing it in the side-by-side legs would need a change to `tests/run_tests.py`, which this plan leaves alone.
- Ruling (every task): agents write their reports, and the session its diff packages and check scripts, to `.claude/worktrees/run/` inside the worktree, not to the work dir. Why: the worktree's isolation refused the first builder's write to a path under `.git`. The folder is ignored (the repo's `info/exclude` already covers `.claude/worktrees/`), so nothing in it is staged. Briefs, the rules and the rulings stay in the work dir, which agents can read. If wrong: nothing; the reports are scratch either way.
- Ruling (Task 2): the brief's count of the `$0` per line is off by one each way. The file has two on line 92 and one each on 99, 100 and 101; the builder was told so in its dispatch. The total of five is right.
- Claim (Task 2): the rewrite changes five tokens and no other byte. Checked: `git diff -U0` (exit 0), which shows four lines changed and only `$0` to `$(0)` on them; held.
- Ruling (Task 2, AC-1): the load was also run against the main checkout's skill text, which still has `$0`, to see the check fail where the fault is. It did: the loaded block differed from the file and held the plan's path (compare exit 1). On the worktree's text the loaded block was the file's, byte for byte, with `$(0)` five times and no path (compare exit 0). Both on Claude Code 2.1.318, every tool denied, one turn, from an empty temp folder; the script is `run_ac1.sh` in the run folder.
- Ruling (Tasks 4 and 5, fix round 1): the first version of the fix was right in the helpers and wrong in five of its new tests, which passed only if a real fixture started promptly: one counted marks the fixture wrote inside a 1 s limit, three wanted exactly one rerun line, and one wanted no rerun for a real fixture. A single slow start would have failed each, which is the fault this batch removes. Found by the session reading the diff, not by a failing test. Sent back as fix round 1: the rerun logic is now tested with a fake runner (four cases, no process and no clock), and the three late-start tests accept more than one rerun. If wrong: nothing lost; the fake-runner tests are stricter about the bound than the ones they replace.
- Ruling (Tasks 4 and 5): `LateStartTest` has the brief's three tests, and the brief's never-started test became `RunUntilStartedTest`, four tests on a fake runner. Why: the brief's own never-started fixture line, which the architect marked as not run, depended on the fixture's start time. If wrong: the never-started case is no longer tried against a real process; the bound of three is proven by counting calls.
- Parked note for the owner (Tasks 4 and 5): test-engineer left two idle shells of its own (pids 72219 and 73496, wait loops at 0% CPU) that its permission check would not let it kill, and asked the session to. The session did not, since the action was refused to the agent; the owner was given the command.
- Ruling (Task 7): the task is done in two parts. `CONTRIBUTING.md` and `CHANGELOG.md` are written now; the design's "As built" waits until after the qa pass and its fix batch, as the skill orders it, so it is written once, from the finished log. If wrong: nothing; the same agent writes it either way.
- Ruling (the qa pass): the pin reads the files git tracks under `skills/`, where the design says everything under `skills/`. It was changed at Task 2 so a stray `.DS_Store` can't crash it, and logged then only in a Progress line; this is the ruling. Why: an untracked binary file made the first version error. If wrong: a new skill file isn't checked until it is staged; the session stages before every gate, and CI and what ships hold only tracked files.
- Ruling (the qa pass, finding 2): the pin's list grows. qa read in the public docs that the loader also acts on `${CLAUDE_EFFORT}`, `${CLAUDE_PROJECT_DIR}`, `${CLAUDE_PLUGIN_DATA}` and a fenced block opened with three backticks and an exclamation mark. The session probed all four on Claude Code 2.1.318 before building on it: the three brace names were swapped with or without arguments, `${CLAUDE_OTHER_THING}` and the bare forms were left alone, and the fenced block was run at load and replaced by its output. The pin now fails on any brace name starting `CLAUDE_` and on such a fence line. Why: the design's call was every token the probe showed the loader acting on, and the probe now shows more. If wrong: a skill that wants one of those brace names has to write the bare form, or move the pin on purpose.
- Ruling (the qa pass, a note of qa's): the late fixture's first start sleeps 60 s, not 5 s, and the three late-start tests drop "5s" from their names. Why: with 5 s against a 3 s limit, a runner 2 s slow to kill would let the fixture write `pids` in the first run and fail the test on timing alone; the first run is killed at the limit whatever the delay, so the longer delay costs no time. If wrong: nothing; the design's "5 s late" was a builder's detail, and "As built" records the change.

### Parked
- Found at the final gate on b52c8dd, outside the plan: the stock-Python plain leg exited 1 once. `MutationTest.test_the_unmutated_copy_passes` failed because, inside its copy of `tests/test_eval_cases.py`, `ScaffoldTest.test_every_scaffold_builds_with_exit_0` errored on `evals/ship-names-the-merge-method/scaffold.sh` with `OSError: [Errno 66] Directory not empty: 'objects'` while its temp folder was being removed. The other six lines of that gate exited 0, and the same tree passed that leg on a second run (exit 0, `Ran 4228`, 5 skips). It is the one failure in the 69 full passes the session ran in this build: 28 gate legs, that rerun, and AC-4's 40. The scaffold is the last batch's and unchanged here. It runs `git` commits and pushes with no `maintenance.auto=false`, the flag the big-sweep scaffolds were given for an error of this shape; that is the likely cause, not a proven one. Parked because it is not this plan's file and the `debug` skill wants the cause shown before a fix; offered to the owner as a hunt of its own. Since hunted down and fixed, outside the plan: every commit and every push received by `origin.git` started a detached `git maintenance run --auto`, which runs a real `git repack` when two or more loose objects sit in `objects/17`; commit ids move with the clock, so now and then two land there, and the repack started by the last push kept writing into `origin.git/objects` after the script returned, behind the test's cleanup. The scaffold now passes `-c maintenance.auto=false` on its commits and sets `receive.autogc false` in `origin.git`'s own config, since a command-line `-c` never reaches the receiving side of a push and `receive.autogc` is the switch every git version honours there (older gits run `gc --auto` after a push, newer ones `maintenance run --auto`). Measured on git 2.54 only: 0 failures in 80 cleanup runs with fixed commit dates, against 33 in 40 before; the git that CI's default Xcode (16.4) supplies had not been tried when this was written, and was expected to be an older one (since then PR #19's CI run passed all five jobs on it, with the pin included; its version was not read). The pin is `ScaffoldStartsNoMaintenanceTest` in `tests/test_ship_merge_method.py`. Left unfixed at the time, with the same latent fault: `evals/ship-asks-before-pushing` and `evals/run-plan-skips-an-empty-log-commit`, offered to the owner; both are fixed the same way since, with the pin `SiblingScaffoldsStartNoMaintenanceTest` in `tests/test_ship_merge_method.py` (CHANGELOG, Unreleased).
- The review's note, for the owner: four short wall-clock limits guard against a hang, not a slow pattern (`tests/test_run_big_sweep_adversarial.py:878` at 3 s and `:1007` at 8 s, `ConcurrencyTest`'s 6 s deadline, `assert_gone_within`'s 5 s). CPU time can't replace them. Parked because the design's rule was limits on a pattern match, and these are the 20 s test's kind.
- A rerun that then passes leaves no trace in the side-by-side legs, since the runner prints a module's output only when it fails. Parked because showing it needs a change to `tests/run_tests.py`, which this plan left alone.
- `run-plan`'s work dir sits in the git directory, and in a session isolated to a worktree no agent could write there, nor could the session's own Write tool; reports went to an ignored folder in the worktree. The retro's heading command also names the worktree's folder, not the project (the session wrote `the-foundry` by hand). Parked because both are skill text, which is a change for the owner to choose.

### From the qa pass
One reviewer read the branch at 0174a58: the spec check first, then its review. All seven ids are met, no test the plan names is missing, and it found nothing HIGH or MEDIUM. Seven LOW findings and two notes.

Fix batch 1, test files only (brief: `fix-1-brief.md` in the run folder):
- Finding 1 (LOW): fix. No test pinned which run's result `run_until_started` returns. Shown by running (by qa: a mutation returning the first run's result passed all 18 tests).
- Finding 2 (LOW): fix. The pin passed four forms the loader acts on. Checked by me: a probe on Claude Code 2.1.318, with and without arguments; all four reproduced (see the ruling).
- qa's note on the late-start tests (a reverse dependence on timing): fix. Checked by me: read `LATE` and the limits; 5 s against 3 s leaves 2 s for the runner's kill.

Fix batch 1: complete (from 0174a58; gate exit 0 on all seven lines, `Ran 4229` with no skips on the pytest Python and `Ran 4228` with 5 skips on `/usr/bin/python3`, in both locales; built by test-engineer, test files only, no separate adversarial round, no fix round; the session read the whole diff; test-engineer reported seven mutations in scratch copies, each turning a named test red: the first run's result returned, seconds measured from before the loop, the old pin, the fence rule dropped, the fence rule not anchored to the line start, `run_until_started` cut back to one run, and a late delay of 1 s; the late-start tests take 6.2, 9.1 and 6.1 s alone by its report; AC-3, AC-6)

For the docs dispatch, with "As built":
- Finding 3 (LOW): fix. The changelog's "One of the ten failed in 9 of 20 runs" reads as one test failing nine times. Checked by me: the before log's failure list has two tests, one in eight runs and one in one.
- Finding 5 (LOW): fix. CONTRIBUTING's "for the arguments or a path" leaves out the session id, and "eats the backslash" is wider than the probe showed (it ate it before a digit and before `ARGUMENTS`, not before `$N`, `${N}` or `$(date)`). Checked by me: read the sentence against the first probe's table.

Corrected here by the session:
- Finding 4 (LOW): the fix-round ruling said three new tests and listed five. Checked by me: counted the list, one and three and one. The ruling now says five, here and in `rulings.md`.
- Finding 6 (LOW): the pin's tracked-files scan wasn't logged as a Decision. It is now (see the ruling).

Declined, with reasons:
- Finding 7 (LOW): `ac5-proofs.txt` labels the node figures of the 10 s test `[python, no subtest]`. It is a label in the session's own scratch script; the figures and the build log are right, and the file isn't tracked.

Notes of qa's, outside the design, left for the owner: four short wall-clock limits that guard against a hang, not a slow pattern (`tests/test_run_big_sweep_adversarial.py:878` at 3 s and `:1007` at 8 s, `ConcurrencyTest`'s 6 s deadline, `assert_gone_within`'s 5 s). CPU time can't replace them, since a hang uses none; they are the 20 s test's kind. And AC-1's output wasn't kept, only its script, so the check can be run again but not re-read.

Docs batch: complete (from 8887f89; built by docs: the design's "As built (2026-12-01)" in section 7, the changelog's timing and loader bullets, and CONTRIBUTING's rule brought in line with the grown pin, with findings 3 and 5 fixed; the session read all three and sent two sentences back, one that put a scratch script in the repo and one, at Task 7, that had all three hang tests erroring on CI; docs ran the doc-pinning test files on both Pythons, exit 0; the commit also carries the retro below; the final gate runs on the commit that holds this line, and its exits are in the report to the owner)

### Retro
- brainstorm [missed]: left 40 busy loops running on the owner's machine for about five minutes, because a kill of an unsplit zsh variable did nothing; should have run the load from a bash script that ends its own children (recon for the hang test)
- brainstorm [missed]: told the owner there were twenty wall-clock limits in five files, six timing tests to change and two hang tests, from one search of how the assertions are worded, and the cold read found 25 in six files, nine and three; should have listed the timing sites by their clock calls and counted the rows before quoting (the questions to the owner; the cold read)
- brainstorm [missed]: wrote the loader's token list from the spellings it thought to probe, and the qa pass found four more forms in the public docs that a second probe confirmed; should have read the docs' list of substitutions before calling the probe's list the loader's (qa pass, finding 2)
- architect [missed]: fixed the late fixture's delay at 5 s against a 3 s limit, which left the new late-start tests failing if the runner's kill was 2 s slow; should have asked what each new test needs from timing, since timing was the batch's subject (qa pass, a note; fix batch 1)
- test-engineer [missed]: tested `run_until_started` without pinning which run's result it returns, and a mutation returning the first run's passed every test; should have mutated the helper it had just written (qa pass, finding 1)
- test-engineer [missed]: left two wait loops running that matched their own `pgrep` pattern and could not end them; should have waited on a process id (Tasks 4 and 5, fix round 1)
- run-plan [missed]: wrote that three new tests depended on start time over a list of five, and logged the pin's move to tracked files only in a Progress line; should have counted the list, and written the ruling when the change was made (qa pass, findings 4 and 6)
- run-plan [missed]: wrote "one of the ten changed tests failed in 9 of 20 runs" in the build log, which reads as one test failing nine times, and docs copied it into the changelog; should have said that in 9 runs at least one failed (qa pass, finding 3)
- docs [missed]: wrote that all three hang tests errored on CI, that the loader swaps tokens for the arguments or a path, and that it eats the backslash before any dollar sign, each wider than the build log or the probe says; should have checked each sentence against the ruling and the design's list (Task 7, the session's read; qa pass, finding 5)
