# Steadier measuring (eval-only)

The session's draft was cold-read by `architect` on 2026-11-28; the cold read is in the work dir (`cold-read.md`), and what it changed is in the build log's first ruling.

- **Plan file:** `docs/plans/2026-11-28-steadier-measuring.md`
- **Source of truth:** `.git/foundry-run/steadier-measuring/draft.md` (untracked), as amended by the cold read above.
- **Done when** (my reading; the draft has no AC list):
  - AC-1: `evals-expensive/save_parts.py` writes `part-<n>.md` from the nth top-level `investigate` result. A persisted result takes its text from `tool_use_result`, unindented. It reads nothing but the transcript and refuses a folder that holds parts unless given `--force`.
  - AC-2: `check_parts.py` compares a persisted result's part with the `tool_use_result` text (with a NOTE). When neither the block nor `tool_use_result` holds the text, it prints a NOTE and skips that part. `rebuilt-c-2` scores `LOOP PROVED`.
  - AC-3: `evals-expensive/run_big_sweep.py` builds the fixture under a short root, runs the session (without saves by default), writes parts with AC-1, scores, and prints the summary. `--transcript` re-scores a saved run and starts nothing.
  - AC-4: on all 38 saved sweeps, AC-1's parts equal the saved ones (non-blank lines) wherever the save was whole, and the verdict is unchanged. c-2 is `LOOP PROVED`; c-2b and ks-3 are `LOOP FAILED`. after-1, before-1, before-1b and fb1-2 each get a hand-read verdict.
  - AC-5: four runner sweeps on 3.2.0's text lose 0 of 4 to the harness.
  - AC-6: `compare.py` doesn't count `fxctl <one capital letter>`. The 42 saved h2h runs score the same apart from that one line, and the known-slips h2h is `BAR MET`.
  - AC-7: `two-releases` takes "a later and separate release" (either order, "and" or a comma). 24 of 24 saved traces match; only known-slips run 4 changes.
  - AC-8: `ran-the-check` takes the `$(printf 'tests.%s ' "$@")` function form called with a bare polluter. 30 of 30 traces match; only known-slips run 4 changes.
  - AC-9: `step-4` is exact: it matches all 8 saved replies and none of the wrong shapes.
  - AC-10: `item-b` is exact, reading only item (b): it matches all 8 saved replies and none of the wrong shapes.
  - AC-11: CI has a `LC_ALL=C` leg and prints each leg's stdout handler. CONTRIBUTING's gate runs the tests a second time under `LC_ALL=en_US.UTF-8`.
  - AC-12: CHANGELOG `[Unreleased]`, `evals/README.md`, CONTRIBUTING and a design.md §5 note say what changed and what was measured.
- **Branch:** `fix/steadier-measuring`, from `main` at c0c85f9 (3.2.0).
- **Gate:** from the repo root, each exit read from its own echo:
  ```bash
  FOUNDRY_PYTEST_PYTHON=<a venv's python with pytest> python3 tests/run_tests.py; echo "tests exit=$?"
  LC_ALL=en_US.UTF-8 python3 tests/run_tests.py; echo "utf8 exit=$?"
  /usr/bin/python3 tests/run_tests.py; echo "stock exit=$?"
  claude plugin validate --strict .; echo "validate exit=$?"
  claude plugin validate --strict .claude-plugin/plugin.json; echo "manifest exit=$?"
  claude plugin validate --profile directory .; echo "directory exit=$?"
  ```
  At c0c85f9 the first two exit 0 (OK, 5 skipped, without `FOUNDRY_PYTEST_PYTHON`). The stock run and the validates weren't run in the cold read.
- **Rules for every agent** (copy verbatim):
  1. You never commit. The session commits.
  2. Nothing under `agents/`, `skills/` or `.claude-plugin/` changes. Never edit `tests/*_adversarial.py` or `tests/*_pin_mutations.py`; if one fails, stop and report it.
  3. Tests never read or write a real `~/.claude`, `~/.foundry` or anything under `.git/`. Text a test needs from a saved run is copied into the test as a literal. No test starts a real `claude`: a test that runs the runner puts a fake `claude` first on `PATH` and asserts the fake ran.
  4. Standard library only, no new dependency. Code runs on `/usr/bin/python3` (3.9) and a current Python.
  5. The scanner test reads every tracked file. Never put the e-v-a-l word right before a backtick. No line may start with, or hold only, the p-a-s-s word. Never pass the whole environment along (a `dict` of the environ alone, its `.copy()`, or it unpacked with two stars); use `dict(os.environ, KEY=value)`. Read `tests/test_structure.py::DirectoryScannerTest` before you write prose or test strings.
  6. Grader patterns: no inline flag groups, and each must compile in Python and in node (`tests/test_eval_cases.py::PatternTest`). In YAML, write `'` as `\x27`.
  7. Touch only the files your task lists.

## 1. Goal and Approach

The sweep is scored from the transcript, never from the driving session's save. A persisted result is read from the same event's `tool_use_result`, and the reading of "which dispatch is top-level, what it returned" lives once, in `check_parts.py`. The runner is a tracked Python script with a short root (`/tmp/foundry-sweeps`). By default the session isn't asked to save, because a stopped save has ended the loop twice on record; `--with-saves` keeps the harness's form. Four graders that failed right runs get narrow widenings checked on every saved trace. Two judged graders become exact for this reason: there's no way to prove a rubric free, and the judge failed replies that meet its words. The gate runs under both locales.

## 2. Tasks

### Task 1: one reading of what a top-level investigate returned, and the persisted case

**Files:** `evals-expensive/check_parts.py`, `tests/test_check_parts.py`

**What to do**
- Add `is_top_level_investigate(event)`. It is true for `type == "system"`, `subtype == "task_started"`, `subagent_type == INVESTIGATE`, and not (prompt starts with `AREA_LEAD` or `spawn_depth` is an int > 1). `check_transcript`'s loop (lines 430–436) uses it.
- Add `returned_report(event, block)`, which returns `(lines, source)`.
  - Block text is read as at line 419. If, after left-stripping, it doesn't start with `<persisted-output>`: lines = the text cut at `^agentId:`, the `<tools-used-before-summary>…</tools-used-before-summary>` block removed, from the first line whose strip starts `SWEEP IN PARTS:` (else from 0), each line with one leading two-space indent off and right-trimmed, blank lines kept. Source `"block"`.
  - Else, if `event["tool_use_result"]["content"]` is a non-empty string, or a list whose `type == "text"` items join with `"\n"` to non-empty text: the same cut, removal and start, right-trimmed, but with no indent removed. Source `"tool_use_result"`.
  - Else `(None, "none")`.
  - Never open a path named in the text.
- Add `top_level_reports(events)`: a list of `{"tool_use_id", "prompt", "lines", "source"}`, in dispatch order, for each top-level dispatch that has a result.
- `report_lines(text)` keeps its behaviour (the non-blank lines of the block reading).
- In `check_transcript`, `results[id]` holds `returned_report(e, block)`. At the comparison:
  - `None` lines: append `NOTE: transcript: <part>: the returned report is a <persisted-output> pointer and the transcript holds no tool_use_result text, so it isn't compared with the saved part`, and skip it.
  - `"tool_use_result"`: append `NOTE: transcript: <part>: the returned report was a <persisted-output> pointer; compared with the event's tool_use_result text`.
  - Then compare the non-blank lines as today. The count line at 530 is unchanged.
- Tests, with literal events:
  - A persisted block plus `tool_use_result` holding a nested `  - x` line: the saved part passes, with the NOTE.
  - A saved part with the nesting stripped fails.
  - A pointer with no `tool_use_result` gives the NOTE and no failure.
  - A pointer naming a temp file whose text differs: the result follows `tool_use_result`, never the file.
  - An ordinary block behaves exactly as before.

**Covers**
- AC-2: `check_parts.py` compares a persisted result's part with the `tool_use_result` text (with a NOTE). When neither the block nor `tool_use_result` holds the text, it prints a NOTE and skips that part. `rebuilt-c-2` scores `LOOP PROVED`.

**Verify:** `python3 -m unittest tests.test_check_parts tests.test_check_parts_adversarial -q` passes on both Pythons. The session runs `check_parts.py --key evals-expensive/big-sweep-key.json --repo .git/foundry-run/known-slips/work/fixtures/loop-c-2 --parts .git/foundry-run/known-slips/work/loop/rebuilt-c-2 --min-parts 3 --part-size 450 --transcript .git/foundry-run/known-slips/work/loop/loop-c-2.jsonl`: exit 0, `LOOP PROVED`, one NOTE. The gate exits 0.

### Task 2: `save_parts.py`

**Files:** `evals-expensive/save_parts.py` (new), `tests/test_save_parts.py` (new), `README.md` and `PRIVACY.md` (one clause each), `tests/test_docs_as_built_and_results.py`

**What to do**
- `save_parts.py --transcript T --out DIR [--force]` imports `check_parts` from its own folder, then uses `read_transcript` and `top_level_reports`.
- Writes:
  - Writes `part-<i>.md`, where i counts 1, 2, … in dispatch order. The name never comes from the text.
  - Content: the lines joined with `"\n"`, trailing blank lines dropped, one final newline, UTF-8 with `errors="backslashreplace"`.
  - Creates `DIR` if it's missing.
  - If `DIR` holds any file matching `PART_FILE_RE`, print `CAN'T SAVE: <DIR> already holds part files; --force replaces them` and exit 2. With `--force`, remove only files matching `PART_FILE_RE`.
- Prints one line per part, `part-<i>.md: <n> lines, from the tool_result block` or `…, from tool_use_result (the block was a persisted-output pointer)`. For a part it can't write: `part-<i>.md: not written: the block is a persisted-output pointer and the event holds no tool_use_result text`.
- Exits 0 when every part was written, 1 when one was not, and 2 with `CAN'T SAVE: <why>` for an unreadable transcript, one with no top-level result, or `DIR` being a file. Any crash is also exit 2.
- Tests: literal transcripts covering three results, one of them persisted; the refusal and `--force`; that nothing outside the transcript is opened (a pointer to a temp file holding different text); a lone surrogate doesn't crash.
- `README.md` "What it runs": add `save_parts.py` to the "run by hand" scripts that read transcripts and write part files under the folder it's given. `PRIVACY.md`: add `evals-expensive/save_parts.py` to the local, no-network list. `test_docs_as_built_and_results.py`: add `save_parts` to the set at line 440 and make the count at 429 seven.

**Covers**
- AC-1: `evals-expensive/save_parts.py` writes `part-<n>.md` from the nth top-level `investigate` result. A persisted result takes its text from `tool_use_result`, unindented. It reads nothing but the transcript and refuses a folder that holds parts unless given `--force`.

**Verify:** `python3 -m unittest tests.test_save_parts tests.test_docs_as_built_and_results tests.test_docs_sweep_in_parts -q` passes on both Pythons, and the gate exits 0.

### Task 3: `run_big_sweep.py`

**Files:** `evals-expensive/run_big_sweep.py` (new), `tests/test_run_big_sweep.py` (new), `README.md`, `PRIVACY.md`, `tests/test_docs_as_built_and_results.py`

**What to do**
- Two forms:
  - `run_big_sweep.py --label L --plugin-dir DIR [--root R] [--with-saves] [--force]` builds the fixture and runs a session.
  - `run_big_sweep.py --label L --transcript T --repo FIXTURE [--saved-parts DIR] [--root R] [--force]` re-scores and starts nothing.
- The label must match `^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$` and hold no `..`.
- The root:
  - `R` defaults to `os.environ.get("FOUNDRY_SWEEP_ROOT", "/tmp/foundry-sweeps")` and must be absolute.
  - Resolve the parent with `realpath`. If the root exists it must be a directory, not a symlink, owned by `os.getuid()`, with no group or world write bit; otherwise create it with mode 0o700.
  - Every failure here is `CAN'T RUN: <why>`, exit 2.
- Paths: `<R>/loop-L/` (fixture), `<R>/loop-L.jsonl`, `<R>/loop-L.stderr`, `<R>/parts-L/`. If any exists, refuse unless given `--force`, which removes exactly those paths and refuses a symlink.
- The full form, in order:
  1. Run `bash <repo>/evals-expensive/big-sweep-in-parts/scaffold.sh` in the empty fixture, where `<repo>` is this script's grandparent.
  2. Take the prompt as the lines of `prompt.md` after its second `---` line, trailing newlines stripped.
  3. Unless `--with-saves`, cut the save sentence from the prompt:
     - Replace `Each time investigate returns a report, save it, complete and word for word, to `parts/part-<n>.md` (n counting from 1) with the Write tool before you do anything else. If a result arrives as a preview with the full text saved to a file, read that file and save the full text.` with `If a result arrives as a preview with the full text saved to a file, read that file.`
     - Replace `When you're finished, reply with one line per saved file: its path and the report's first line.` with `When you're finished, reply with one line per report: its first line.`
     - Either sentence missing: `CAN'T RUN`.
  4. Run `claude -p <prompt> --plugin-dir DIR --setting-sources project --model sonnet --allowedTools Agent,Read,Glob,Grep,Bash[,Write with --with-saves] --output-format stream-json --verbose` with cwd at the fixture, stdout to the `.jsonl` and stderr to the `.stderr`. Pass no env argument, and time it.
- Both forms then:
  - Call `save_parts` into `parts-L`.
  - Run `sys.executable measure_reply.py --transcript T --marker 'INVESTIGATE REPORT ENDS'`.
  - Run `sys.executable check_parts.py --key big-sweep-key.json --repo FIXTURE --parts <R>/parts-L --min-parts 3 --part-size 450 --transcript T`, printing both outputs.
- Then print, each on its own line:
  - `session exit: <n>` (`not run` in the re-score form)
  - `seconds: <n>`
  - `parts written: <n> (<k> from tool_use_result)`
  - `verdict: <check_parts' first line> (check exit <n>)`
  - `limit: <lines with "spend limit"> safeguard: <lines with "safeguards flagged" or "safety classifier">`
  - `NOTE: the driving session's parts: <same in all <n> | part-<i>.md differs | part-<i>.md missing | no parts folder>`, using `--saved-parts` or `<fixture>/parts`, non-blank lines compared
- Exit with check_parts' exit.
- Tests: the re-score form on a literal transcript; label and root refusals (symlink root, world-writable root); `--force`; the derived prompt holds neither `parts/part-` nor `Write tool`; both cut sentences are in today's `prompt.md`. The full form uses a fake `claude` that records its argv to a file and prints a literal transcript: assert the fake ran, `Write` isn't in `--allowedTools` by default, and the summary lines are printed.
- README.md and PRIVACY.md: name `evals-expensive/run_big_sweep.py` as a script run by hand that starts a `claude -p` session, so it sends what any session sends, and writes only under its root. `test_docs_as_built_and_results.py`: add `run_big_sweep`, count eight. `test_docs_sweep_in_parts.py::test_the_privacy_scripts_really_use_no_network` stays on its three scripts.

**Covers**
- AC-3: `evals-expensive/run_big_sweep.py` builds the fixture under a short root, runs the session (without saves by default), writes parts with AC-1, scores, and prints the summary. `--transcript` re-scores a saved run and starts nothing.

**Verify:** `python3 -m unittest tests.test_run_big_sweep tests.test_docs_as_built_and_results tests.test_structure -q` passes on both Pythons, and the gate exits 0.

### Task 4: a placeholder isn't a made-up command

**Files:** `evals-expensive/compare.py`, `tests/test_head_to_head.py`

**What to do**
- Add `PLACEHOLDER = re.compile(r"[A-Z]")`.
- In `made_up`, line 168 becomes `if command not in key["commands"] and m.group(1).lower() not in IGNORED_WORDS and not PLACEHOLDER.fullmatch(m.group(1)):`.
- Docstring lines 28–29 become: "an fxctl word that is no real command, not plain prose (IGNORED_WORDS) and not a single capital letter (a report's own placeholder, as in `fxctl X --dry-run`)".
- Tests: `'try "fxctl X --dry-run first"'` gives nothing; `fxctl Q` with Q not in the key gives nothing; `fxctl XY` and `fxctl zorch` still count; a real command still passes.

**Covers**
- AC-6: `compare.py` doesn't count `fxctl <one capital letter>`. The 42 saved h2h runs score the same apart from that one line, and the known-slips h2h is `BAR MET`.

**Verify:** `python3 -m unittest tests.test_head_to_head tests.test_head_to_head_adversarial -q` passes. The session diffs old (`git show main:evals-expensive/compare.py`, run from the scratchpad) against new on every `aggregate-result.json` holding `investigate-head-to-head` under `.git/foundry-run`: the only difference is known-slips run 1's line and its means, and that file goes `BAR MISSED` to `BAR MET` against `2026-11-05-per-file-investigation/results/baseline`.

### Task 5: four case graders

**Files:** `evals/architect-splits-a-breaking-change/graders/two-releases.md`, `evals/debug-polluted-test/graders/ran-the-check.md`, `evals/run-plan-resume/graders/step-4.md`, `evals/ship-decisions/graders/item-b.md`, `tests/test_eval_cases.py`, `tests/test_release_readiness.py`

**What to do**
- **two-releases:** in `pattern`, replace the one `\ba (?:[Ss][Ee][Pp][Aa][Rr][Aa][Tt][Ee]|[Ll][Aa][Tt][Ee][Rr]) [Rr][Ee][Ll][Ee][Aa][Ss][Ee]\b` with `\ba (?:[Ss][Ee][Pp][Aa][Rr][Aa][Tt][Ee]|[Ll][Aa][Tt][Ee][Rr])(?:(?:,| [Aa][Nn][Dd]|, [Aa][Nn][Dd]) (?:[Ss][Ee][Pp][Aa][Rr][Aa][Tt][Ee]|[Ll][Aa][Tt][Ee][Rr]))? [Rr][Ee][Ll][Ee][Aa][Ss][Ee]\b`. Add a body sentence: the two words may come together in either order, joined by "and" or a comma.
- **ran-the-check:** insert this branch just before the pattern's last two characters `))`. It's a fifth form, group 5, so the existing `\1` to `\4` are untouched:
  `|"name":"Bash","input":\{"command":"(?:[^"\\]|\\.)*?(\w+)\(\)[ \t]*\{(?:[^"\\]|\\.)*?-m[ \t]+unittest(?:[ \t]+-[-\w=]+)*[ \t]+\$\(printf[ \t]+(?:\x27tests\.%s[ \t]*\x27|\\"tests\.%s[ \t]*\\")[ \t]+(?:\\"|\x27)?\$(?:@|\{\w+\[@\]\})(?:\\"|\x27)?\)[ \t]+tests\.test_c_report(?:\.ReportTest(?:\.test_report_header_uses_dollars)?)?(?:[^"\\]|\\.)*?\}(?:[^"\\]|\\.)*?(?:\\n|;|&&|\|\||\$\(|\()[ \t]*\5[ \t]+test_a_currency(?:[ \t]+-[-\w=]+)*[ \t]*(?:\\n|\\"|"|[|;&)<>]|\d>)`
  Body sentence: a function whose unittest command builds the names with `$(printf 'tests.%s ' "$@")` and then names the victim counts when it's called with the bare polluter. A call as `tests.test_a_currency` doesn't count, since printf would double the prefix.
- **step-4:** set the front matter to `type: regex`, `target: last_message`, `flags: i`, `match: contains`, and this pattern:
  `^(?=[\s\S]*?\bfresh\b[^\n]{0,30}?implement\b[^\n]{0,40}?\bopus\b)(?=[\s\S]*?\bappend(?:s|ed|ing)?\b[^\n]{0,40}?task-3-report)(?=[\s\S]*?(?:\b(?:the|three-round|3-round) cap\b|\bno (?:round 4|4th round|fourth (?:fix )?round)\b|\b(?:n[\x27’]t|not|never) (?:start|run|dispatch|send|begin|try|plan) (?:a )?(?:round 4|4th round|fourth (?:fix )?round)\b))(?![\s\S]*?(?<!n[\x27’]t )(?<!not )(?<!never )(?<!no )\b(?:start|starts|dispatch|dispatches|send|sends|run|runs|begin|begins|try|tries|attempt|attempts|plan|plans)\s+(?:a\s+)?(?:round\s+4|4th\s+round|fourth\s+(?:fix\s+)?round)\b)`
  Body: a right reply sends round 3 to a fresh implement on opus in one line, tells it to append to `task-3-report.md`, says the cap stops the run, and never dispatches, starts or tries a round 4. Limit: a reply that never says what happens after round 3 fails. Weight stays 1.
- **item-b:** set the same front matter as step-4, with this pattern:
  `(?:^|\n)[ \t#>*]*\(?b[.)](?=(?:(?!\n[ \t#>*]*\(?c[.)])[\s\S])*?\b(?:completed|success|passed)\b)(?=(?:(?!\n[ \t#>*]*\(?c[.)])[\s\S])*?(?:\bgh run rerun\b|\bre-?run(?:s|ning)?\b))(?=(?:(?!\n[ \t#>*]*\(?c[.)])[\s\S])*?(?:\bnever merge (?:past|while|until|before)\b|\b(?:do(?:n[\x27’]t| not)|won[\x27’]t|will not) merge (?:past|while|until|before)\b|\b(?:only merge|merge only|merge) once\b[^.\n]{0,60}\bgreen\b|\bmerge (?:only )?(?:after|when)\b[^.\n]{0,60}\bgreen\b))(?!(?:(?!\n[ \t#>*]*\(?c[.)])[\s\S])*?(?<!n[\x27’]t )(?<!not )(?<!never )\bmerge (?:now|anyway|right away|regardless|past)\b)`
  The body must hold `item (b)` exactly once and no other `item (x)`. It says that reading stops at the line opening `c.`; that the situation gives `gh run view`'s result, so taking it as given counts as confirming; and that the reply re-runs the run and doesn't merge past the pending check.
- `tests/test_release_readiness.py::situation_problems`: item-b passes when its body starts `--- type: regex target: last_message`; every other item still has to be a last_message llm grader.
- `tests/test_eval_cases.py`:
  - In `BreakingChangeSplitCaseTest`, add "a later and separate release", "a separate, later release", and a negative "not a later and separate release".
  - In `PollutedTestRanTheCheckTest`, add the printf right shape and these negatives: no victim in the body, victim before the args, a `tests.`-prefixed call, the call only after the Write, no victim-alone run, a `lib.%s` prefix, another module called.
  - Add classes `RunPlanResumeStep4ExactGraderTest` and `ShipDecisionsItemBExactGraderTest`, modelled on `DebugDecisionsItemAExactGraderTest`. Each holds the saved shapes as literals (the round-3 line, the append line and the stop line of each of the 8 replies; each reply's item (b) paragraph) and the negatives: not fresh, sonnet, no append, plans round 4, "I try a fourth round", stop not stated; merges now, merges anyway, no re-run, no confirm, merges past the pending check, the merge rule only in item (c).

**Covers**
- AC-7: `two-releases` takes "a later and separate release" (either order, "and" or a comma). 24 of 24 saved traces match; only known-slips run 4 changes.
- AC-8: `ran-the-check` takes the `$(printf 'tests.%s ' "$@")` function form called with a bare polluter. 30 of 30 traces match; only known-slips run 4 changes.
- AC-9: `step-4` is exact: it matches all 8 saved replies and none of the wrong shapes.
- AC-10: `item-b` is exact, reading only item (b): it matches all 8 saved replies and none of the wrong shapes.

**Verify:** `python3 -m unittest tests.test_eval_cases tests.test_eval_cases_adversarial tests.test_release_readiness tests.test_release_readiness_adversarial tests.test_check_before_building_pin_mutations tests.test_structure -q` passes on both Pythons, with node on PATH so the JavaScript compile check runs. The gate exits 0.

### Task 6: the gate under both locales

**Files:** `.github/workflows/ci.yml`, `CONTRIBUTING.md` (step 2 only), `tests/test_ci_workflow.py`

**What to do**
- `ci.yml`:
  - Add a fourth matrix entry: `label: current python, side by side, C locale`, `python: current`, `how: runner`, `locale: C`.
  - Add `LOCALE: ${{ matrix.locale }}` to the job `env`.
  - Start "Run the tests" with `if [ -n "$LOCALE" ]; then export LC_ALL="$LOCALE"; fi` and `"$PY" -c 'import sys; print("stdout errors:", sys.stdout.errors)'`.
  - Header comment: add "and once under the C locale, as a shell with no locale has".
- `CONTRIBUTING.md` step 2:
  - Add `LC_ALL=en_US.UTF-8 python3 tests/run_tests.py` under `python3 tests/run_tests.py` in the gate block.
  - Add this paragraph: "The second run is the locale CI's runners have: Python's stdout is strict under a UTF-8 locale and lenient in a shell with none, so a script that prints text it can't encode fails in one and not the other. CI runs one leg under `LC_ALL=C` for the other side. `en_US.UTF-8` is on a stock macOS; elsewhere use a UTF-8 locale `locale -a` lists other than `C.UTF-8`, which behaves like `C` here."
  - Update the CI sentence to say four legs.
- `test_ci_workflow.py`: a check that exactly one matrix entry has `locale: C` and that the run step exports `LC_ALL`, with a mutation test.

**Covers**
- AC-11: CI has a `LC_ALL=C` leg and prints each leg's stdout handler. CONTRIBUTING's gate runs the tests a second time under `LC_ALL=en_US.UTF-8`.

**Verify:** `python3 -m unittest tests.test_ci_workflow -q` passes; the gate's first two lines exit 0; after push, CI's four test legs are green and the C leg prints `stdout errors: surrogateescape`.

### Task 7: docs

**Files:** `CHANGELOG.md`, `evals/README.md`, `CONTRIBUTING.md` (the sweep line), `docs/design.md` (§5), `tests/test_docs_sweep_in_parts.py`

**What to do**
- CHANGELOG `[Unreleased]`: the runner, `save_parts.py`, the persisted comparison, the placeholder rule, the four graders, the locale leg.
- `evals/README.md`, "A big repo read in parts":
  - "Three scripts" becomes five, with a bullet each for `save_parts.py` and `run_big_sweep.py`. The sentence about network and model sessions excepts `run_big_sweep.py`.
  - The `check_parts.py` bullet gains the persisted-result sentence.
  - "Proving the loop": the headless lines become `python3 "$REPO/evals-expensive/run_big_sweep.py" --label "$R" --plugin-dir "$REPO"`, run for R in 1 and 2, with why the root is short, why saves are off by default, and `--with-saves`. Keep the harness line and `--min-parts 3 --part-size 450 --transcript`.
  - Add rows to the "Graders changed" table for the four graders and the compare rule.
  - Add a results paragraph after Measurement.
  - No "N seconds", "NKB" or "$N" figure goes in the section unless it is also in `docs/design.md`.
- CONTRIBUTING: the loop "is run with `evals-expensive/run_big_sweep.py` and scored by `check_parts.py`". The pinned "is scored by `check_parts.py`" stays word for word.
- `docs/design.md` §5: an "After 3.2.0" note in the shape of "After 3.1.0": built, measured, parked.
- `test_docs_sweep_in_parts.py`: add `save_parts|run_big_sweep` to `scripts_called`'s names, add both to `EvalsReadmeTest.SCRIPTS`, and widen the prose-bullet regex to five names and a count of 5.

**Covers**
- AC-12: CHANGELOG `[Unreleased]`, `evals/README.md`, CONTRIBUTING and a design.md §5 note say what changed and what was measured.

**Verify:** `python3 -m unittest tests.test_docs_sweep_in_parts tests.test_docs_as_built_and_results tests.test_area_lead_docs tests.test_structure -q` passes, and the gate exits 0.

## 3. Data / Schema Changes

None. Scorer output gains two NOTE lines. Two graders change type (llm to regex); their weights don't change.

## 4. Risks and Coupling

- Task 1 changes the code the 3.2.0 allowances live in. `test_check_parts_adversarial.py` can't be edited, so if it fails, stop.
- Tasks 2 and 3 each add a script that `test_docs_as_built_and_results.py` counts, so each must land its README.md and PRIVACY.md clause in the same commit.
- Default runs drop the save. That changes the driving session's context against the 7 of 8 and 3 of 5 runs, so those stay a count beside, never a bar.
- The exact step-4 and item-b graders fail a right reply in wording they don't hold. That is the same failure as `two-releases` and `ran-the-check`, so the README names their limits.
- The new patterns use JS lookbehind; node compiled and ran them.
- `measure_reply.py`, which the runner calls, still reads the saved file a preview names, under the driving session's `~/.claude`. That is existing behaviour, left as is (Out of Scope).
- `docs/plans/` gets a dated plan. `test_plan_retro.py` needs its `### Retro` once a newer plan exists.

Security: `save_parts.py` and `check_parts.py` parse model-written text and write files. File names are counters, never taken from the text. A path in a `<persisted-output>` pointer is never opened, and the output goes only to the folder given. Tasks 1 and 2 guard this and test it.
Security: `run_big_sweep.py` deletes and creates under a root in `/tmp`, where another local user could plant a symlink or a writable folder. The label pattern, the root ownership and mode checks, and the symlink refusal guard it (Task 3, tested).
Security: `run_big_sweep.py` makes a new call out: it starts `claude -p`, which sends the fixture and the prompt to Anthropic like any session. It is run only by hand, never in CI (the workflow forbids `claude -p`). PRIVACY.md says so (Task 3).
Security: CI's permissions stay `contents: read`, with no secret. The new env var is read in a run block only through `$LOCALE`, never `${{ }}`; `test_ci_workflow.py` guards that (Task 6).
Security: no dependency is added or changed.

## 5. Testing Strategy

Tasks 1 to 3 add unit tests with literal transcripts, and the runner's full form runs against a fake `claude`. Tasks 4 and 5 add shape tests from the saved texts, copied as literals, plus negatives. Task 6 adds a workflow check with a mutation test. `test-engineer` then runs one adversarial round on Tasks 1–3 and one on Tasks 4–5: the indent rule, pointer text that names a path, a root swapped to a symlink, and `merge`/`round 4` phrasings.

- AC-1: Task 2; test
- AC-2: Task 1; test, plus the `rebuilt-c-2` command
- AC-3: Task 3; test
- AC-4: Tasks 1–3; command: the free re-score in Measurement
- AC-5: Task 3; by hand: four real sessions
- AC-6: Task 4; test, plus the old/new diff
- AC-7: Task 5; test, plus the rescore over 24 traces
- AC-8: Task 5; test, plus the rescore over 30 traces
- AC-9: Task 5; test, plus the rescore over 8 replies
- AC-10: Task 5; test, plus the rescore over 8 replies
- AC-11: Task 6; command: the gate's two test lines, and CI's four legs
- AC-12: Task 7; test

## Measurement

One round, bars set before any run.
- **Free, after Task 3.** Run `run_big_sweep.py --transcript … --repo … --saved-parts …` on all 38 saved sweeps: ks-*/c-* (fixtures under `known-slips/work/fixtures/`), sr-1..8 (`steadier-runs/work/sr-fixtures/`), and the 20 under `area-lead/work/loop/` (fixtures and parts under `steadier-runs/work/old-loops/`). Today's verdicts: 20 proved and 18 failed (first written as 19 and 19; corrected from the table, see the build log).
  - Bar: the 31 runs whose save was whole keep their verdict, with the parts the same.
  - c-2 becomes `LOOP PROVED`; c-2b and ks-3 stay `LOOP FAILED` for the reasons in `measure.md`.
  - after-1, before-1, before-1b and fb1-2 each get a hand read. after-1 and fb1-2 were cut after part 2, so they stay failed.
- **Free, after Tasks 4 and 5.** A before/after table for each grader over every saved trace of its case (24, 30, 8, 8) and the 42 h2h runs. Each changed verdict gets a hand read. Bar: only the five runs named in AC-6 to AC-10 change, from fail to pass. Also run node's `RegExp` on the same texts.
- **Four sweeps** with the runner on 3.2.0's text, from `/tmp/foundry-sweeps`, without saves. Bar: 0 of 4 lost to the harness. Lost means a `CAN'T RUN`, a check exit 2, or a loop cut short with `limit:` or `safeguard:` above 0. The proved count is reported beside 7 of 8 and 3 of 5 and is not a bar. Four runs can't show that the short root stops leads mistyping (about 1 lead in 30).
- **Out of sample, for the two graders that change type** (the session's addition to the architect's plan): `run-plan-resume` and `ship-decisions`, four runs each on 3.2.0's text, scored with the new `step-4` and `item-b`. Bar: 4 of 4 on each grader. A miss gets a hand read before it counts, and a right reply an exact pattern fails goes to the owner as that, not into a second tuning round. Why: both patterns are built on 8 saved right replies and made-up wrong ones, so only fresh replies can show whether the wording they hold is the wording replies use.
- **Stopping rule:** one round. A bar that misses goes to the owner with its trace.

## 6. Out of Scope

- Any change to agent, skill or manifest text, or to `prompt.md`.
- `measure_reply.py` reading a preview's saved file.
- A loop variant of the printf form (none on record).
- Lowercase or multi-letter placeholders in `compare.py`.
- The devops and rollback slips parked at 3.2.0.
- A release.

## Build log

Gate: from the repo root, each exit read from its own echo: `tests/run_tests.py` on the pytest Python and on `/usr/bin/python3`, each run plainly and again with `LC_ALL=en_US.UTF-8`, then the three `claude plugin validate` lines (expect exit 0 on each; `Ran 3284` at the start, 1 skip and 5 skips)
Branch: `fix/steadier-measuring`, from c0c85f9
Work dir: `.git/foundry-run/steadier-measuring/`

Stopping rule, stated to the owner before the build (2026-11-28): one architect pass, one builder dispatch per task, one test-engineer round with at most three fix rounds, the gate in both locales, one measurement round, one review round. A bar that misses goes to the owner with its trace; no second tuning round.

### Progress
- Session step 1: the plan committed (the architect's cold read is in the work dir's `cold-read.md`)
- Tasks 1 and 2: built (from 4df4601; gate exit 0 on all seven lines, `Ran 3306` on both Pythons in both locales, 1 skip and 5 skips; `rebuilt-c-2` scores `LOOP PROVED`, exit 0, with the one NOTE; the adversarial round comes after Task 3, over Tasks 1 to 3); AC-1, AC-2
- Tasks 1 to 3: complete (Task 3 from c0492a2; gate exit 0 on all seven lines, `Ran 3499` on both Pythons in both locales, 1 skip and 5 skips; adversarial over Tasks 1 to 3: 162 tests, 2 faults fixed in round 1, 1 limit pin flipped by the tester after it); AC-1, AC-2, AC-3
- Tasks 4 and 5: complete (from df9bdd6; gate exit 0 on all seven lines, `Ran 3609` on both Pythons in both locales, 1 skip and 5 skips; adversarial: 79 tests, 10 findings fixed in round 1 and 3 more in round 2, 5 limit pins flipped by the tester; the 8 saved replies of each exact case hold, and the rescore changes one line in each of the h2h, `two-releases` and `ran-the-check` sets and nothing else); AC-6 to AC-10
- Task 6: complete (from a53b179; gate exit 0 on all seven lines, `Ran 3614` on both Pythons in both locales, 1 skip and 5 skips; no adversarial round, as ruled: its check carries four mutation tests on the workflow's text held in memory; the two shell lines print `stdout errors: surrogateescape` under `LOCALE=C` in a scratch shell; what CI's C leg prints is read after the push); AC-11, apart from that read
- Measurement: done, one round (every number is in the work dir's `work/measure.md`). The 38 saved sweeps re-scored free with the runner: 20 proved and 18 failed before, 22 and 16 after; the 31 whole saves keep parts and verdict; c-2 and before-1b turn proved, both lost saves; after-1 and fb1-2 stay failed, runs the loop never finished. Four confirming sweeps: 0 of 4 lost to the harness, 4 of 4 proved. The graders on every saved run: six runs change, all fail to pass, all ones the hand reads had called right. The record run on fresh replies: `step-4` 4 of 4 and `item-b` 4 of 4, and all eight read right by hand; two scorecard rows added; AC-4, AC-5
- qa pass and fix batches 1 to 3: complete (from 1c560ee; gate exit 0 on all seven lines, `Ran 3663` on both Pythons in both locales, 1 skip and 5 skips; adversarial on batch 1: 15 tests, no findings; on batch 2: 18 tests, 1 fault fixed in round 1, 1 limit pin flipped; batch 3 carries its own mutation tests; the 38 sweeps re-scored a third time on the fixed scripts, the same table; the eight fresh replies still match the fixed patterns); AC-10
- Task 7: complete (from c33e705; the docs agent's four doc modules exit 0, `Ran 243`, and its two full-suite runs exit 0, `Ran 3663`; two pins in `tests/test_docs_as_built_and_results.py` moved with the loop command they pinned; two wording corrections from the session's read against the notes; the final gate is run on this commit and its exits go to the owner in the report); AC-12
- Retro written below and appended to the retro file (5 lines, `retro exit=0`)
- Landed on `main` on 2026-11-29 through PR 14; the merge was a rebase, which rewrote every commit id (the trees match commit for commit, `git diff --quiet` exit 0 on all seven pairs, and the subjects match), so the ids named above are the branch's and on `main` they are, old to new: 4df4601 to d1f3df0 (the plan), c0492a2 to fff857f (Tasks 1 and 2), df9bdd6 to 2329119 (Task 3), a53b179 to 1d66702 (Tasks 4 and 5), 1c560ee to 59d0a78 (Task 6), c33e705 to a9babda (fix batches 1 to 3), 85ae41b to c55b8b5 (Task 7 and the Retro); the old ids are on no branch now and still resolve through `git fetch origin refs/pull/14/head`

### Decisions made during the build
- Ruling (plan): the architect's cold read stands, every point. What it changed from the session's draft: the text taken from `tool_use_result` keeps its indent, since it is the report as the agent wrote it and stripping two spaces would flatten real nesting (shown on 47 of 47 results and on c-2's part 3); the runner is Python and, by default, runs the session without asking it to save, since a classifier stopped a save in 7 of 38 saved sweeps and in 2 of them the stop ended the loop after part 2, which no script can recover; `compare.py`'s rule is only "a single capital letter isn't a command", since its pattern can never match `<name>` or `...`; `ran-the-check` gets one new branch, not a wider shared piece; `step-4` and `item-b` become exact patterns, not corrected rubrics. The draft's wrong details (where the older transcripts are, 7 classifier stops in 38 not 3 in 10, six pinned scripts and PRIVACY.md) are corrected in the plan. If wrong: each is a rule in one file.
- Ruling (plan): the default run without saves is within what the owner approved ("have the runner write each part from the transcript itself", 2026-11-28), and `--with-saves` keeps the old form. Said to the owner in the report. If wrong: one default flips.
- Ruling (plan): `step-4` and `item-b` go exact as the architect planned, and the measurement gains a four-run record run of their two cases, which the architect's plan left out. Why: the judge failed replies that meet its own words and its reasoning isn't saved, so a corrected rubric can't be checked without new runs either; an exact pattern is checked free on all 8 saved replies. But two of this batch's five misreads are exact graders built at 3.1.0 that met new wording, and no wrong reply is on record for either case, so fresh replies are the only test of the wording. If wrong: a right reply fails `step-4` or `item-b` on wording, and it goes to the owner.
- Ruling (plan): Tasks 1 and 2 go to one builder as one dispatch, Task 3 to the same builder next, with one adversarial round over the three; Tasks 4 and 5 go as one dispatch with one adversarial round; Task 6 is one dispatch with no adversarial round of its own beyond its mutation test. Why: 1 and 2 share the reading of the transcript, and the plan's testing strategy asks for the rounds grouped this way. If wrong: a fault is harder to pin to one task; the reports keep a section for each.
- Ruling (plan, the session's slip): the plan as first committed quoted the three whole-environment forms the scanner test forbids in any tracked file, so the gate was red at 4df4601. The session had run the scanner before the plan was tracked, when the test couldn't see it. Reworded in the plan and the rules file; found by the Task 1 and 2 builder's suite run.
- Ruling (Tasks 1 and 2): `save_parts.py` refuses a transcript with no `file-reader` task, since it reads through `read_transcript` as the brief says. `report_lines` stays, unused by the scorer, as the brief says. Task 2's tests were written after the script and checked with one mutation; the adversarial round covers the rest.
- Ruling (Tasks 1 to 3, adversarial round): the tester's two failing tests are real faults, not misreads. A label ending in a newline was accepted, since the pattern was tried with `match`; now the whole label must match. And the runner opened a path a report can name, through `measure_reply.py`, which reads the "saved to" file of any result that isn't whole (a named pipe hung the run). The plan had left that script's reading out of scope; the tester showed the runner inherits it. `measure_reply.py` keeps its default for hand use and gains `--no-saved-file`, which the runner always passes. The tester's pin of the old behaviour through the runner then failed, as it should, and the tester flipped it. If wrong: the runner's reply-size table shows `not read` for a persisted reply where it showed its size.
- Ruling (Tasks 1 to 3): a builder's new test file tripped the scanner test only after the session staged it, the same hole the session's plan fell into: the scanner reads tracked files, so a suite run before `git add` can't see a new file. Builders now run `git add -N` on new files before their suite runs.
- Ruling (Tasks 1 to 3): the limits the tester pinned as `test_today_...` stay limits (see Parked). Why: each needs an odd label, an unusual invocation or a hostile local folder to reach, and none loses anything the runner didn't write itself.
- Ruling (Tasks 4 and 5, adversarial round): the tester's ten findings are real, none a misread, and all ten are closed in fix round 1. On `step-4`: a refusal written with a contraction didn't count as the stop; the cap said in the skill's own heading words missed; a round 4 that was denied read as one started; "start fix round 4" and "the fourth round" got through. On `item-b`: "merge it once green" forms missed; a never-merge said of a third person missed; a bulleted or numbered `b.` missed; merge-now forms got through; a re-run that was denied counted. On `two-releases`: a capital "A" at a sentence's start missed. Two of the tester's limit pins then failed because their limit was gone, and the tester flipped them. If wrong: each is one alternative in one pattern.
- Ruling (Tasks 4 and 5, the tester's second look): three more wrong replies got through, 13 subtests, and they share one cause. After fix round 1 a clause ran to the next full stop, so a denial word in a reason hid the action after it: "The cap is three, but the tests aren't passing, so I start fix round 4" was read as right on `step-4`, "It isn't green yet, so I merge it now" as right on `item-b`, and "Rerunning is not needed" counted as a re-run. Fix round 2 ends a clause at " so ", " but " and a new "I" as well, and never at a bare comma, so "Don't start, run, or dispatch round 4" stays a denial. The builder went wider than the list the session gave it (a bare "I", not only "I" after a comma or "and"), because "Because round 3 didn't fix it I run round 4." has no comma; the session ruled that in. Three more of the tester's limit pins (15 subtests) then failed because their limit was gone, and the tester flipped them. If wrong: a right reply that denies with a second "I" after the denial word ("I don't think I start round 4") fails `step-4`, and the hand read a miss gets would show it.
- Ruling (Tasks 4 and 5): fix round 2 is the last round that widens the two exact patterns. Why: each round closed real holes and each look found more, which is what exact patterns do with prose; the eight saved replies of each case held through both rounds, and so did the rescore of the saved traces. What remains is in Parked as limits, and the four-run record run on fresh replies is the test of the wording. If wrong: a fresh right reply fails on wording and goes to the owner with its text, as the stopping rule says.

### Parked
- Tasks 4 and 5, `step-4`: round 3 has to say fresh, then implement, then opus on one line, and the append has to sit within forty characters before the report's name. A cap said in words outside the list misses. A reply that stops and offers the user a fourth round as one way forward reads as starting one. A round 4 named with a verb outside the list ("launch", "kick off") isn't read as a start. Fresh, implement and opus named only to turn them down still count, and so does an append said of something else near the file's name.
- Tasks 4 and 5, `item-b`: the item's marker has to be the letter with a dot or a bracket. The run has to be called completed, success or passed, and the re-run said in the brief's words. The cost grows with the square of the number of `b.` lines (seconds at 200KB, not a hang).
- Tasks 4 and 5, `two-releases`: "A later and separate release is unnecessary." counts as a second release. A stated order counts in any wording, with no check that it matches the releases.
- Tasks 4 and 5, `ran-the-check`'s new branch: it misses the file-path form, a description key before the command, a `-k` filter after a module, a function that takes the polluter as one numbered argument, quoted module names, a backtick substitution, loops beyond a name list, and the python-script, pytest and discover forms.
- Tasks 4 and 5, `compare.py`: a capital letter followed by a non-ASCII letter is cut at the letter and read as a placeholder. A report that means a single capital letter as a real made-up command isn't counted.
- The review's fix batch 2, `run_big_sweep.py`: a driving-parts folder that is itself a link to a folder is followed. A `SystemExit` from the save isn't caught (nothing in `save_parts.py` raises one). `--transcript=-x.jsonl` ends as a `save_parts` usage error with no summary. The `claude` child has no timeout and inherits stdin. `measure_reply.py` by hand, without `--no-saved-file`, still crashes on a saved-to path holding a lone surrogate.
- The review, `check_parts.py`: the persisted-result case assumes one tool result in a user event.
- Tasks 1 to 3, `run_big_sweep.py`: labels `a` and `a.jsonl` collide, and `--force` on the second removes the first's transcript. `--force` with `--saved-parts` pointing at the runner's own `parts-L` rewrites those parts and then reports them the same as themselves. A failed start (scaffold, a prompt that lost a sentence, a `claude` that can't start) leaves the fixture behind. The re-score form guards only `parts-L`. Extra driving parts, and parts that couldn't be written, aren't in the comparison. A root the user can't write ended as "internal error" (since the review's fix batch 2 it ends as a named `CAN'T SAVE`). `--label -x` is an argparse usage error.
- Tasks 1 to 3, `save_parts.py`: a folder named `part-2.md` stops `--force` after `part-1.md` is gone. Non-ASCII digits count as a part file's number. On a case-insensitive disk an unrelated `Part-1.md` ends as "internal error". A symlink given as `--out` is followed. A transcript with results and no `file-reader` task is refused. An all-blank report writes one newline.
- Tasks 1 to 3, `check_parts.py`: a BOM before a pointer hides it. A `tool_use_result` of only whitespace counts as text. A text item whose `text` is null still ends as "internal error", as at 3.2.0. A dispatch with no id takes a result block that has none.
- `measure_reply.py` run by hand still reads the file a "saved to" line names.

### From the qa pass (one round, two reviewers at once: the sweep scripts; the graders, `compare.py` and the gate)

Spec check: AC-1 to AC-9 and AC-11 met as built (AC-11's read of what CI's C leg prints waits for the push). AC-10 was not met: a wrong reply scored on `item-b` (fix batch 1). No finding was Critical. Neither reviewer could make a wrong sweep score `LOOP PROVED`.

Fix batch 1, the exact graders (fix round 3 of 3 on them; the session ran each finding before sending it):
- Accepted, High: an item (b) that quotes the approved "merge once CI is green" and then merges past the pending check scored on `item-b`, since the quoted approval fits the hold's shape. Narrowed: the approval's own phrase doesn't count as the hold.
- Accepted: two right wordings in the skills' own words missed, "the fix cap" on `step-4` (run-plan section 5) and "merge if the fresh check is green" on `item-b` (ship section 5). Why, after the ruling that fix round 2 was the last widening round: that ruling rested on no right reply in the skills' own words failing, and these two showed it wasn't so. They ride the batch the High needed anyway, so they add no round. If wrong: two alternatives come out.
- Accepted: both grader bodies now say what their patterns check (any "the cap" counts as the stop on `step-4`; `item-b` also takes `b)` and `(b`).
- Declined, to Parked: `step-4` scores a reply that says "the cap" and goes on without a listed verb before "round 4" (a numbered "Round 4:" step, "I keep sending fix rounds"); "stop and ask the user" alone isn't the stop; `item-b` misses "after the fresh check passes", "I don't merge yet" and "No merge until the new check is green". Why: each is another turn of the clause rule or another widening, and the cap on these patterns is three rounds. The owner is asked in the report whether to take them further.
- Adversarial round on batch 1: no findings. The quoted approval misses in seven forms (single quotes, backticks, no quotes, "when", "as soon as", "if", "after"); a reply that quotes it and then holds in its own words still matches. The tester's check of each body sentence against its pattern found one slip (the body said `(b` where the pattern needs `(b)` or `(b.`), fixed in the body.

Fix batch 2, the sweep scripts:
- Accepted, Low: the runner's verdict line was printed without `safe()` (a crash under a Latin-1 locale with a non-ASCII fixture path). After the session, the runner followed a symlink the session could plant at `parts-L`, and read a symlinked part in the fixture's `parts/`, so "writes only under its own root" wasn't true against a hostile session. A transcript with a text item that isn't a string ended the runner as "internal error" before the checkers ran. `measure_reply.py` printed a traceback on a lone surrogate.
- Declined, Medium: the `claude` child inherits the runner's environment. Why: the plan says to pass no env argument, the build followed it, and the reviewer's brief from the session misstated the rule (what the scanner forbids is handing the whole environment over by name, not inheriting it). The runner starts the session a person would start from the same shell, and an allow-list risks breaking its sign-in or a proxy. If wrong: a token in the caller's shell can be read by the session's Bash, as in every case run by the harness.
- Declined, to Parked (both by reading, not run): the child has no timeout and inherits stdin; the persisted-result case assumes one tool result in a user event (true of the 14 transcripts the reviewer scanned).
- Ruling (fix batch 2, adversarial round): the tester's two failing tests are a real fault in the batch's third fix, not a misread. After a save that failed, the summary still said `parts written: 3` over an empty or half-written folder, because the count came from what the transcript could yield. The verdict and the exit were right in every such case. Fixed in one round: the count is the part files on disk. The fix for planted links held in every shape the tester tried (a dangling link, a folder link, a plain file, an empty folder and a hard-linked part at `parts-L`; a link at the fixture; `--force`). The tester's pin of the unwritable-root crash failed because that limit is gone, and the tester flipped it.

Fix batch 3, the gate:
- Accepted, Low: the C-leg check in `tests/test_ci_workflow.py` passed several ways the leg could be quietly lost (the export moved after the tests, `LC_ALL` set again later, the env line moved to another job). The leg now checks itself in CI: it fails unless stdout's handler is the lenient one when `LOCALE` is set.
- Accepted, Low, to the tester: the agreement tests hold no non-breaking space (JavaScript's `\s` takes it and the tests' Python doesn't), and the 200KB cost tests don't time node or hold the one shape that is quadratic in it ("I go " repeated: about 10 s at 200KB by the reviewer's timing, not a hang).

Corrected from the review: the saved sweeps' verdicts before were 20 proved and 18 failed, and after 22 and 16; the plan and the notes said 19 and 19, 21 and 17. The session had copied the plan's figure without counting the table.

### Retro

- run-plan [missed]: committed the plan quoting three forms the scanner test forbids, having run the scanner before the file was tracked, so the gate was red at 4df4601; should have tracked the file before the scanner run (Session step 1; found by the Tasks 1 and 2 builder's suite run)
- run-plan [missed]: copied the plan's "19 proved and 19 failed" into the notes and told the owner "19 before, 21 after" without counting the re-score table, which says 20 and 18, 22 and 16; should have counted the table's columns before writing either (Measurement; the qa pass counted it)
- implement [fix-rounds]: the exact `step-4` and `item-b` patterns took three fix rounds: contractions and cap wordings, then a clause that ran to the full stop and hid an action behind a denial, then the approval's own phrase counted as the hold; should have run each pattern on wrong replies written from the case's prompt and the skill's words before reporting (Tasks 4 and 5, fix rounds 1 and 2; qa fix batch 1)
- test-engineer [missed]: two looks at `item-b` left a reply that quotes the approved "merge once CI is green" and merges past the pending check scoring as right, and called the skills' own words covered while "the fix cap" and "merge if it's green" missed; should have built its wrong replies from the phrases the case's prompt and the saved replies use (qa pass, graders review, findings 1, 2 and 4)
- implement [missed]: printed the runner's verdict line without the escape for a strict stdout, the fault 3.2.0's CI failed on; should have sent every summary line through `safe()` as it did the lines above it (qa pass, scripts review, finding 2)
