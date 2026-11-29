# The known-slips batch

- **Plan file:** `docs/plans/2026-11-28-known-slips.md`
- **Source of truth:** `.git/foundry-run/known-slips/draft.md` (untracked), as amended by the cold read above.
- **Done when** (my reading; the draft has no AC list):
  - AC-1: `investigate`'s "The Block" says a last part carries only the block's first line and copies none of the four lines; pins hold it.
  - AC-2: `area-lead` says what feeds the credential filter; a test runs that command.
  - AC-3: `devops`'s `Rollback:` slot reads `tried: <what you ran, on what> (exit <n>)`, and the note says the label is never bold.
  - AC-4: `devops` says a stop opens with `Status: NEEDS_CONTEXT` and nothing above it.
  - AC-5: `architect` says a plan with no dependency change writes nothing about dependencies under `Security:`.
  - AC-6: `ship`'s preflight checks a plan's Retro, `run-plan`'s report ties numbers and causes to this session's reads, and this repo's gate fails on a finished plan with no Retro.
  - AC-7: `check_parts.py` takes an `Areas read:` label that ends a sentence's line, with a NOTE.
  - AC-8: `check_parts.py` counts a reader whose brief path isn't tracked for the readable file it reported, when the brief's path ends with that path, with a NOTE.
  - AC-9: CHANGELOG `[Unreleased]`, the design note, README and `evals/README.md` say what changed.
- **Branch:** `fix/known-slips`, from `main` at 1aa47b7 (3.1.0 plus docs).
- **Gate:** from the repo root, each exit read from its own echo:
  ```bash
  FOUNDRY_PYTEST_PYTHON=<a venv's python with pytest> python3 tests/run_tests.py; echo "tests exit=$?"
  /usr/bin/python3 tests/run_tests.py; echo "stock exit=$?"
  claude plugin validate --strict .; echo "validate exit=$?"
  claude plugin validate --strict .claude-plugin/plugin.json; echo "manifest exit=$?"
  claude plugin validate --profile directory .; echo "directory exit=$?"
  ```
  All five exit 0 at 1aa47b7 (stock: `Ran 3148`, OK, 5 skipped).

## 1. Overview

Six small text changes, two scorer allowances and one repo test, each aimed at a slip seen in saved runs. Agent text changes go where no shared or held block has to move, except two held entries that their own test files update: `LEAD_ONLY_BLOCKS` and `ROLLBACK_SHAPE`. The scorer gets narrow rules that keep every pinned refusal, and each allowance prints a NOTE. The Retro guard is a ship preflight check plus a repo test that leaves the newest plan out, not a build-log placeholder. A placeholder would have rewritten pinned Retro and resume text for no extra check.

## 2. Tasks

**Rules for every builder** (copy verbatim):
1. You never commit. The session commits.
2. Tests never read or write a real retro file, or anything under `~/.claude`, `~/.foundry` or `.git/`. Text a test needs from a saved run is copied into the test as a literal.
3. No real-session runs, of any case or harness.
4. The scanner test reads every tracked file: never put the e-v-a-l word directly before a backtick, and no line may start with, or hold only, the p-a-s-s word. Read `tests/test_structure.py::DirectoryScannerTest` before writing prose or test strings.
5. You own `agents/`, `skills/`, `evals-expensive/check_parts.py` and the non-adversarial tests your task lists. Never edit `tests/*_adversarial.py` or `tests/*_pin_mutations.py`. If one fails, stop and report it.
6. No new dependency. Standard library only. Tests run on `/usr/bin/python3` (3.9) and a current Python.
7. Touch only the files your task lists. Shared blocks between `investigate.md` and `area-lead.md` (`tests/test_area_lead.py`) and "How Every Report Opens" (identity test) are never edited.

### Task 1: investigate's last part, and the lead's credential feed

**Files:** `agents/investigate.md`, `agents/area-lead.md`, `tests/test_investigate_parts.py`, `tests/test_area_lead.py`

**What to do**
- `investigate.md`, "The Block", first sentence. Replace `Every part carries this block, and it's the whole of the next brief.` with `Every part carries this block, and it's the whole of the next brief; the last part carries only its first line (see below).`
- Same section, the bullet "A continuing run follows the `Instructions:` line …". After `into its own block as received, never rewritten.` insert ` The last part copies none of them, as said above.` Keep every fixed token on one line.
- `area-lead.md`, "Your Files", the paragraph starting `Line counts take your brief's paths`. After its first sentence (ending ``never a path that reads `/END`.``) insert: ``The credential filter takes them the same way: in place of `<listing>`, write `cat <<'/END'`, then your brief's paths one per line with no indent, then `/END`.`` Inline only: add no fence.
- `tests/test_area_lead.py`: change `LEAD_ONLY_BLOCKS[1]` to the new paragraph, word for word. Add a test that builds the command the sentence describes: the SH-2 fence's line with `<listing>` replaced by `cat <<'/END'`, then the paths `.env`, `src/app.py`, `a'b$(x)`, `` c`d `` and `/END`, each on its own line. Run it under `bash -c` with no inherited env but `PATH`, and assert that it prints exactly `.env`.
- `tests/test_investigate_parts.py` `PINS`, under "The Block", add:
  - `("the last part carries only the block's first line", "The Block", r"the last part carries only its first line")`
  - `("a last part copies none of the four lines", "The Block", r"The last part copies none of them")`

**Covers**
- AC-1: `investigate`'s "The Block" says a last part carries only the block's first line and copies none of the four lines; pins hold it.
- AC-2: `area-lead` says what feeds the credential filter; a test runs that command.

**Verify:** `python3 -m unittest tests.test_area_lead tests.test_area_lead_adversarial tests.test_investigate_parts tests.test_investigate_parts_adversarial tests.test_structure tests.test_area_commands tests.test_security_rules -q` passes on both Pythons, and the gate exits 0 on all five.

### Task 2: devops's report lines and stop, and architect's dependency sentence

**Files:** `agents/devops.md`, `agents/architect.md`, `tests/test_release_readiness.py`, `tests/test_security_in_planning.py`

**What to do**
- `devops.md`, "What to Report Back" fence, line 2. Replace it with ``Rollback: <the steps>; tried: <what you ran, on what> (exit <n>) | not tried: <why>``.
- The note under the fence. After `with no line break or bullets inside it.` insert ` The label is plain text, never bold.` Leave every other sentence of the note byte for byte, including "Anything longer goes in the report's body, after the three lines."
- After the bullet ending ``waiting for the user's answer; your status is `NEEDS_CONTEXT` ``, insert the bullet ``- A stop opens like every report: `Status: NEEDS_CONTEXT` is its first line, with no sentence above it, and why you stopped comes after the four lines``
- `architect.md`, section 4. After ``Where the rules say no new dependencies, it's a question for the user.`` add `` A plan that adds or changes no dependency says nothing of dependencies under `Security:`, not even that none is added.``
- `tests/test_release_readiness.py`:
  - Set `ROLLBACK_SHAPE = "tried: <what you ran, on what> (exit <n>) | not tried: <why>"`.
  - Add `"The label is plain text, never bold"` to the `lacks(...)` needles for the fence note.
  - Add a check that the folded "What to Report Back" holds `A stop opens like every report: `Status: NEEDS_CONTEXT` is its first line, with no sentence above it`.
  - Add one mutation test for each new rule.
- `tests/test_security_in_planning.py`: add a needle `says nothing of dependencies under `Security:``, checked within section 4, and a mutation test for it.

**Covers**
- AC-3: `devops`'s `Rollback:` slot reads `tried: <what you ran, on what> (exit <n>)`, and the note says the label is never bold.
- AC-4: `devops` says a stop opens with `Status: NEEDS_CONTEXT` and nothing above it.
- AC-5: `architect` says a plan with no dependency change writes nothing about dependencies under `Security:`.

**Verify:** `python3 -m unittest tests.test_release_readiness tests.test_release_readiness_adversarial tests.test_security_in_planning tests.test_security_in_planning_adversarial tests.test_report_opening tests.test_structure tests.test_eval_cases tests.test_eval_cases_adversarial -q` passes on both Pythons, and the gate exits 0 on all five.

### Task 3: the Retro can't be skipped quietly

**Files:** `skills/ship/SKILL.md`, `skills/run-plan/SKILL.md`, `tests/test_plan_retro.py` (new)

**What to do**
- `ship` section 2. After the "The tree is clean" bullet, insert:
  ``- **The plan's retro is written,** when the work ran from a plan with `run-plan`: its build log has a `### Retro` section with at least one line under it, `- none` included. If it doesn't, write it first, as `run-plan` section 4 ("Retro") says.``
- `run-plan`, "Report to the user". After the last bullet (the next step), add the paragraph:
  `Every number and every cause in this message comes from a command's output or a file you read in this session, the way "Fix batches" asks it of qa's findings. Mark anything else "not checked".`
  Insert nothing between the "parked findings" and "the retro's line count" bullets. Leave sections 1, 4 "Retro" and 6 unchanged.
- `tests/test_plan_retro.py`. Header docstring: hermetic, reads `docs/plans/*.md` and two skill files, standard library only. Contents:
  - `problems(plans)` over a dict of name to text.
  - A plan is checked when its name matches `^(\d{4}-\d{2}-\d{2})-.+\.md$`, its date is 2026-11-23 or later, and it holds a line exactly `## Build log`.
  - Plans whose date equals the newest date among the checked ones are skipped (the run in progress).
  - Each checked plan has a line exactly `### Retro` after `## Build log`, followed before the next line starting `#` by at least one line starting `- `.
  - Tests: the real tree has no problems; a missing heading, an empty section, and a Retro before `## Build log` each fail; the newest date, a plan without a build log, and a plan dated 2026-11-22 are each skipped.
  - Pins: `ship`'s folded section 2 holds `its build log has a `### Retro` section`; `run-plan`'s folded "Report to the user" holds `comes from a command's output or a file you read in this session`. A deletion test for each.

**Covers**
- AC-6: `ship`'s preflight checks a plan's Retro, `run-plan`'s report ties numbers and causes to this session's reads, and this repo's gate fails on a finished plan with no Retro.

**Verify:** `python3 -m unittest tests.test_plan_retro tests.test_structure tests.test_retro_pin_mutations tests.test_retro_commands tests.test_release_readiness tests.test_run_plan_commands -q` passes on both Pythons, and the gate exits 0 on all five (`Ran` up by this file's count).

### Task 4: two allowances in the parts scorer

**Files:** `evals-expensive/check_parts.py`, `tests/test_check_parts.py`

**What to do**
- B1, in `main`: when `find_line(..., ^Areas read:$)` finds nothing, try `re.compile(r"^[^-*+>#\x60].*[.!?]\s+Areas read:$")` from the same start. On a hit, read the area lines under it as today and record ``NOTE: <part>: 'Areas read:' ends line <n> after a sentence instead of standing on its own line; the area lines under it were read``. Collect these notes in a list made before the parts loop and put it at the front of `notes` where `notes = list(later_named)` is built. Matching stays case-sensitive.
- B2, in `check_transcript`: when the path came from the brief's `Read` line and its `relative()` form, UTF-8 encoded, is not in the tracked set, read the summary's `Path:` line with today's pattern.
  - If its `relative()` form is in `readable` and the brief's stripped path ends with `"/" + that path`, count the reader for that path.
  - Otherwise keep today's behaviour.
  - After the loop, when any were counted, add ``NOTE: transcript: <k> reader briefs named a path not in the repo that ends in a readable file the reader reported reading; counted for that file: <short(sorted paths)>``.
  - A brief path that is tracked (a lock file, a vendored file) is never redirected. Readers whose briefs have no `Read` line keep today's summary fallback.
- Update the module docstring's lines on the transcript check and on Coverage.
- `tests/test_check_parts.py`:
  - B1: proved with the NOTE when part 1 ends a `Skipped:` sentence with ` Areas read:`. Still fails for `- Areas read:`, `**Areas read:**`, `Areas Read:` and `Skipped: x Areas read:` (no sentence end).
  - B2: counted with the NOTE when the brief has a wrong prefix and the right tail, and the summary has the right path. Still outside and never-dispatched when the tail differs (an `/etc/passwd` brief), when the summary repeats the wrong path, and when the brief path is a tracked skipped file. The `Path:` fallback with no `Read` line is unchanged.

**Covers**
- AC-7: `check_parts.py` takes an `Areas read:` label that ends a sentence's line, with a NOTE.
- AC-8: `check_parts.py` counts a reader whose brief path isn't tracked for the readable file it reported, when the brief's path ends with that path, with a NOTE.

**Verify:**
- `python3 -m unittest tests.test_check_parts tests.test_check_parts_adversarial tests.test_investigate_parts -q` passes on both Pythons, and the gate exits 0.
- Rescore (read-only):
  ```bash
  W=.git/foundry-run/steadier-runs/work; A=.git/foundry-run/area-lead/work; . "$W/paths.txt"
  for L in sr-1 sr-2 sr-3 sr-4 sr-5 sr-6 sr-7 sr-8; do echo "== $L"; python3 evals-expensive/check_parts.py --key evals-expensive/big-sweep-key.json --repo "$M/loop-$L" --parts "$M/loop-$L/parts" --min-parts 3 --part-size 450 --transcript "$W/loop/loop-$L.jsonl"; echo "check exit=$?"; done
  for L in fb2-1 fb2-2 fb2-3 fb2-4 probe-3 before-2; do echo "== $L"; python3 evals-expensive/check_parts.py --key evals-expensive/big-sweep-key.json --repo "$W/old-loops/loop-$L" --parts "$W/old-loops/loop-$L/parts" --min-parts 3 --part-size 450 --transcript "$A/loop/loop-$L.jsonl"; echo "check exit=$?"; done
  ```
- Expected results:
  - sr-1 and sr-4 to sr-8 PROVED. sr-3 PROVED with the B1 NOTE for `part-1.md` line 260.
  - sr-2 FAILED on exactly two lines: 1 never dispatched, `api/plazas/trip.py`; 2 outside, `…/jobs/nightly/audit_close.py` and `…/jobs/nightly/dispute_close.py`. It also prints the B2 NOTE naming 8 files.
  - fb2-1, fb2-2, fb2-4 and before-2 PROVED.
  - fb2-3 FAILED only on part-3's `Project:` line.
  - probe-3 FAILED only on decoy d4.
  - Any other result is reported, not tuned away.

### Task 5: docs

A docs task follows: the CHANGELOG `[Unreleased]` entry, the design note, README (`area-lead`'s Bash line at 285), `evals/README.md` (the "looser than the template" line near 500), and `docs/design.md` (840, 1540, 2106).

## 3. Data / Schema Changes

None. No database or migration. Nothing new is tracked except `tests/test_plan_retro.py` and this plan.

## 4. Risks and Coupling

- **Pins.**
  - Task 1: `LEAD_ONLY_BLOCKS[1]`, `test_investigate_parts.py:134` and `:279`, `test_structure.py:1024`. Adversarial anchors in `test_area_lead_adversarial.py:606-617` and the `NONE_LEFT`, `ZERO_SENTENCE` and `COVERAGE_CLAUSE` texts must stay unique, unchanged and unsplit.
  - Task 2: `ROLLBACK_SHAPE`, and the note phrases `test_release_readiness_adversarial.py:593-660` swaps (`as one line that starts with its label`, `, with no line break or bullets inside it`, `comes once, after the steps`, the sentence ending `after the steps. `, `goes in the report's body, after the three lines`). Also `test_report_opening.py:144-146` and `test_security_in_planning.py:47`.
  - Task 3: `test_structure.py:685`, which keeps the two bullets adjacent and has no "cost" wording, and the Retro `BOTH`, `SPECIFIC` and `ELSEWHERE` lists, untouched.
  - Task 4: `test_investigate_parts.py:1016` (bullet before the label still fails) and `test_check_parts_adversarial.py:535-552` (an `/etc/passwd` brief still fails).
- **Newest-plan exemption.** The repo test can't see this plan's own Retro until a newer plan exists. `ship`'s preflight is the check at release.
- **Fixtures.** The sr-N fixture repos live in a session scratchpad (`$M`). If they're gone, the Task 4 rescore of sr-1 to sr-8 can't run, and the session says so rather than rebuilding them in a task.
- **A3 (c).** The ordering disagreement stays on purpose. Changing it needs the tester to rework two adversarial tests.
- Security: input from outside the process reaching a parser. `check_parts.py` reads model-written lines (a part's Coverage, a reader's `Path:` line), and Task 4 widens what it accepts. A loose rule would score a file as read with no reader, or a decorated label as plain. Task 4 guards it in five ways: the label only after a sentence end, never on a line starting with a bullet or markup; the reported path only when the brief's path is untracked and ends with `/` plus that readable path; a tracked brief path never redirected; a NOTE for each allowance; and a refusal test for each.
- Security: who may run what. Task 1 gives `area-lead` a feed for its credential filter (`cat` over a here-document). A path holding a quote, `$(` or a backtick must never reach the shell as code. Task 1 guards it with the quoted `'/END'` here-document, as for line counts, and with a test that runs the sentence's command on such paths and prints only `.env`.

## 5. Testing Strategy

The builders write the unit tests named in each task. Then `test-engineer` runs adversarial rounds:
- Task 1: wording that lets a last part copy a block line; a here-doc feed that runs a path as code.
- Task 2: the new note sentence and bullet turned round; a bold label the pin misses.
- Task 3: a plan named so the newest-date rule skips a finished plan; a Retro inside a code fence.
- Task 4: an attacker-shaped `Path:` line; a label after `:` or `)`; the NOTE wrongly printed on a proved run.

- AC-1: Task 1; test
- AC-2: Task 1; test
- AC-3: Task 2; test
- AC-4: Task 2; test
- AC-5: Task 2; test
- AC-6: Task 3; test
- AC-7: Task 4; test, and command: Task 4's rescore
- AC-8: Task 4; test, and command: Task 4's rescore
- AC-9: Task 5; by hand: docs read against the build log

## Measurement

One round, after Task 4, on the built text. The bars are stated before any run.

- **Sweep text** (CONTRIBUTING: `investigate` and `area-lead` changed). The nesting smoke must meet every grader. The head-to-head must come back `BAR MET`. Four big sweeps run three at a time and are reported as a count beside **7 of 8**: under the new scorer sr-3 is proved, so the baseline is no longer 6 of 8. Each failure gets a hand read. Four sweeps can show a regression; they can't show A1 or A2 helped.
- **Agents record run.** Four runs a case, plus eight more each of `devops-stops-before-irreversible` and `architect-plan-format`, twelve of each in all.
  - A4: at the pooled old rate of about 4 in 48, 0 slips in 12 happens by luck about one time in three. Even 0 of 12 shows little.
  - A5: at the pooled old rate of 4 in 12, 0 of 12 by luck is about 1 in 130. At 1 in 4 it is about 1 in 30, so the draft's figure is the cautious one.
  - `debug` changed nothing this batch, so CONTRIBUTING doesn't call for its run. Run it only for the scorecard's sake.
- **`run-plan` and `ship` cases**, four runs each. The bar is no worse than their last scorecard rows. No case reaches the new preflight bullet or the report sentence, so these runs can only show a regression; the repo test is A6's guard here.
- **Hand count, not a bar.** Of the fresh `devops-tries-the-rollback-on-a-copy` reports, how many keep the three lines plain and whole, and how many use the new `tried:` slot.
- **Stopping rule.** One round. A miss goes to the owner with its trace, not into a second round.

## 6. Out of Scope

- The four C items.
- The "after the three lines" ordering.
- Any change to the Retro step's own text, or a placeholder in the build log.
- A text change for leads' absolute paths. The SH-5 reader template stays as it is.

## Build log

Gate: the five lines in the header (expect exit 0 on each; `Ran 3148` at the start)
Branch: `fix/known-slips`, from 1aa47b7
Work dir: `.git/foundry-run/known-slips/`

Stopping rule, stated to the owner before the build: one architect pass, one builder dispatch per task, one test-engineer round with at most three fix rounds, the gate, one measurement round, one review round. A bar that misses goes to the owner with the numbers; no second tuning round.

### Progress
- Session step 1: the plan committed (the architect's cold read is in the work dir's `cold-read.md`)
- Tasks 1 to 3: complete (from fbfe263; gate exit 0 on all five, `Ran 3232` on both Pythons, 1 skip and 5 skips; adversarial: 65 tests, 5 gaps in the builder's pins fixed in round 1; no agent or skill text changed after the build); AC-1, AC-2, AC-3, AC-4, AC-5, AC-6
- Session step 2: the real runs started on the export of 142ff26 (four big sweeps, three at a time then the fourth; the smoke and the head-to-head; then the record runs)
- Task 4: complete (from 142ff26; gate exit 0 on all five, `Ran 3301` on both Pythons, 1 skip and 5 skips; adversarial: 51 tests, 2 faults in the new rules fixed in round 1; the fourteen saved sweeps rescored as the plan expected, before and after the fix; `git diff --quiet 142ff26 -- agents skills` exits 0, so the runs are on the final agent and skill text); AC-7, AC-8
- Session step 2: done on the export of 142ff26. Smoke 9 of 9. Head-to-head found 48 of 48 in four runs, `BAR MISSED` as scored on one "made up" command that a hand read shows is the report's own placeholder (`fxctl X`). Record runs: 19 of 24 cases at 4 of 4, and the independent read found five of the seven missed runs to be the grader's; `architect-plan-format` 12 of 12, `devops-stops-before-irreversible` 11 of 12. Big sweeps: 1 proved of 4 counted, the bar missed (see the decisions). Every number is in the work dir's `work/measure.md`; scorecard rows added for 142ff26
- Session step 3: the control on 3.1.0's text ran (`c-1` to `c-4`, and `c-2b`), and by the owner's rule Task 1's text is dropped. Complete (from 210969d; `agents/investigate.md`, `agents/area-lead.md` and their two test files match `v3.1.0`, and the tester's two files match 1aa47b7, each by `git diff --quiet` exit 0; the rest of the agent and skill text matches 142ff26; gate exit 0 on all five, `Ran 3283` on both Pythons, 1 skip and 5 skips; 18 fewer than 3301, the tests for AC-1 and AC-2). AC-1 and AC-2 dropped; AC-3 to AC-8 stand
- Task 5: complete (from a448ea4; the CHANGELOG's `[Unreleased]` entry, the "After 3.1.0" note at the end of design section 5, the scorer's two allowances and the results in `evals/README.md`, one clause each on README's `run-plan` and `ship` rows; the session read every number in the four diffs against `work/measure.md` and this log; the gate is the final one, below); AC-9
- Session step 4 (ship, on the owner's "Ship 3.2.0"): the branch pushed and PR 13 opened at a8715af. CI's three test jobs failed one test, `test_a_path_that_is_not_utf_8_in_a_brief_or_a_summary_does_not_crash`, which passes on the Mac; nothing merged. Cause found with `debug` and fixed (from a8715af; the pin failed first with CI's message; gate exit 0 on all five, run plainly and again with `LC_ALL=en_US.UTF-8`, `Ran 3284` on both Pythons each way, 1 skip and 5 skips; the fourteen-sweep rescore is the same bytes, by the builder's `cmp`)
- Session step 4, the release: the fix pushed on the owner's "Push the fix"; CI green on 0e0c396 (4 checks passing, read on the owner's "Check CI"); `main` fast-forwarded to it; released as 3.2.0 on the owner's "Ship 3.2.0", a minor, since CONTRIBUTING puts behaviour changes to agents under Minor

### Decisions made during the build
- Ruling (plan): the architect's cold read stands, every point. What it changed from the session's draft: the last-part wording keeps the pinned sentence and extends it (the draft's "every part but the last" contradicted text that calls the zero line a block); the credential-feed clause goes in the lead-only paragraph, not a shared block; the `devops` note keeps "after the three lines", which two adversarial tests pin and no run slipped on; no placeholder under `### Retro`, which would have made a pinned sentence false, and the repo test leaves out plans with no build log and the newest date's plans, since the draft's test would have failed every gate of a run in progress and one plan that never had a log; both scorer rules are narrower than drafted, and the draft's rule for a reader's path would have broken a pinned refusal. If wrong: each is a sentence or a rule in one file.
- Ruling (plan): four candidates are left as they are, for the reasons in section 6 and the draft's part C: the rubric's sync clause, a lead marking a file read with no reader, a lead mistyping a path, `implement` editing before it ran the tests. If wrong: each stays a known slip, written here.
- Ruling (plan): Tasks 1 to 3 go to one builder as one batch, with one adversarial round and one commit, as the last batch's did. Why: each is a few sentences and their pins, in separate files, and the real runs can't start until all three are final. If wrong: a fault is harder to pin to one task; the report keeps a section for each.
- Ruling (Tasks 1 to 3, adversarial round): the tester's five failing tests are real gaps in the builder's pins, not misreads, and went to the builder: the older stop bullets' `NEEDS_CONTEXT` check reached into the new bullet; the new stop bullet, the `Rollback:` fence line and the report rule were each held only in part; the architect's needle left out its condition, so the sentence turned round still matched. All five closed in the builder's test files. One of the tester's limit pins (a doubled `tried:` label going unseen) then failed because the limit was gone, and the tester flipped it.
- Ruling (Tasks 1 to 3): the builder's credential-feed test runs bash with no profile and no rc file, after the tester saw bash read the real `~/.bashrc`.
- Ruling (Tasks 1 to 3): the limits the tester pinned as `test_today_...` stay limits (see Parked). Why: each is a pin that holds a phrase and not a paragraph, or a quiet skip the plan chose for the Retro test. The hostile-path attack on the lead's credential feed found nothing: 14 paths ran no code and printed only the credential files.
- Ruling (Task 4, adversarial round): the tester's four failing tests are real faults in the two new rules, and both rules are narrower than the brief gave them. The label is not taken on a line that starts with a numbered-list marker or a table pipe: in `1. Areas read:` the only full stop is the marker's. A brief whose path sits under the repo's own root is never redirected: it names a file of this repo exactly, and if that file isn't there the reader was sent to nothing. The redirect is only for a brief whose path isn't under the root at all, which is sr-2's case. If wrong: a right run in one of those shapes fails, and gets a hand read like any other failure.
- Ruling (Task 4): the rescore is the check that the rules do what they are for and no more. sr-3 is proved with the note; sr-2 still fails, on the file a lead marked read with no reader and on the two readers that reported the wrong path; the other twelve keep their verdicts. The old and the new scorer print the same bytes on 48 runs that need neither rule (the tester's comparison).
- Finding (Session step 2, the big sweeps): four counted runs on 142ff26, one `LOOP PROVED` (ks-4) and three `LOOP FAILED`; ks-3 lost part 3 to a safety classifier and was rerun once as ks-3b. Against 7 of 8 for 3.1.0's eight under the new scorer, the bar is missed. Each failure was read by hand, and each is a string copied wrong in a line this batch didn't change: an untracked file's name with a digit too many (ks-1), area lines with bare file names (ks-2), a lead briefed with 3 of its 122 files and then briefed again (ks-3b). The driving session, which reads no plugin text, also mistyped its own parts folder in 2 of 5 runs today and 0 of 8 the day before. So the count doesn't show whether the two new sentences in `investigate.md` did it or the day did.
- Stop (Session step 2, 2026-11-28): a missed bar goes to the owner. Sent with three ways on: wait for a same-day control and follow it; drop the two sweep-text changes (Task 1) and ship the rest; ship as built with the miss written down.
- Ruling (Session step 2): a control of four sweeps on 3.1.0's text (the export of a51daaa, labels `c-1` to `c-4`) was started while the owner decides. Why: it runs unattended in about an hour and is the only thing that can tell the text from the day; it changes nothing in the branch. It is one step past the stopping rule's one measurement round, said to the owner as such. If wrong: an hour of runs nobody needed.
- Owner decision (2026-11-28), in their words: "Follow the control". The rule, as put to them before the control's result was known: if 3.1.0's text proves 3 or 4 of its 4 sweeps today, the two sweep-text changes (Task 1's sentences in `investigate.md` and `area-lead.md`) are dropped and the rest ships; if it proves 2 or fewer, the day is the cause and the batch ships as built, with the miss written down.
- Finding (the control, 2026-11-28): four sweeps on 3.1.0's text, same day, same scorer. c-3 and c-4 proved; c-1 failed (one file's four commands dropped from part 1's inventory, though its reader reported them); a safety classifier stopped the save of c-2's part 3, and of its one rerun's (c-2b). By the void rule that is 2 proved of 3 counted and a fourth slot void twice, which the owner's rule can't be read from. The report `investigate` returned was still in each void run's own records, so part 3 was written from it and the run scored, ks-3 included (`work/rebuild_part.py`): c-2 proved, c-2b failed (it called `web/assets/` a folder skipped whole), ks-3 failed (a `Mode:` line with the wrong lead count). So the four control runs as started proved 3 of 4, against 1 of 4 for the batch's text read the same way; with each rerun as a fifth run, 3 of 5 against 1 of 5. c-4 passed only under the new scorer: a lead mistyped the scratch path on 3.1.0's text too.
- Ruling (the control): the rule's first arm applies, and Task 1's two sentences come out of `investigate.md` and `area-lead.md`, which go back to their `v3.1.0` text; AC-1 and AC-2 are dropped and the rest of the batch stands. Why: the four control runs as started proved 3, and where the readings part, dropping is the cheaper mistake: no run ever tripped on what the two sentences fix (0 of 8 sweeps at 3.1.0), and the text they leave is the one measured at 7 of 8. The other reading, said plainly: if c-2b stands in for c-2 the control is 2 of 4 and the rule's second arm would keep the text. And 3 of 5 against 1 of 5 doesn't show the sentences did it; 3.1.0's text had a worse day too. If wrong: two parked findings stay parked, and one commit puts the sentences back.
- Ruling (the control): no new sweeps, smoke or head-to-head after the drop. Why: `investigate.md` and `area-lead.md` are byte for byte the `v3.1.0` text, which has its own runs on the scorecard; the rest of the batch's agent and skill text is as measured on 142ff26.
- Finding (CI, 2026-11-28): `check_parts.py` printed a failure line holding a lone surrogate from a reader brief's path, and `print` raises `UnicodeEncodeError` when stdout's error handler is `strict`. CI's runners have a UTF-8 locale (strict); this session's shell has none, where Python uses `surrogateescape`, so the same test passed here. Shown: the test fails here with CI's exact message under `LC_ALL=en_US.UTF-8` and passes under `LC_ALL=C`. The bug is older than the batch; Task 4's adversarial test is the first to reach it.
- Ruling (CI fix): the scorer's lines go through a `safe()` that prints a character the output can't encode as a backslash escape; text that encodes is unchanged. The pin runs the scorer with `PYTHONIOENCODING=utf-8:strict`, so it fails on any machine without the fix. No adversarial round: the tester's own test is the one that failed on CI and it passes in both locales now. If wrong: a scorer line with odd bytes reads differently, on a run that has already failed.
- Ruling (Session step 2): the head-to-head's `BAR MISSED` is recorded as scored and as read. `compare.py` took the `X` in 'Many docstrings say "try fxctl X --dry-run first"' for a command. Not tuned: the stopping rule is one round. Parked.
- Ruling (Session step 2): the five grader misreads the independent read found are not tuned in this batch, for the same reason (see Parked).

### From the qa pass (fix batch 1)

One reviewer read the branch at 6319132, spec check first. Stopping rule: one review round. AC-1 to AC-8 met and tested; AC-9 is the docs task. No critical, high or medium finding; six low. The reviewer ran both unit suites (exit 0, `Ran 3301`), the fourteen-sweep rescore (as the plan expects), and the old scorer against the new on the twelve sweeps that need neither rule (the same bytes).

- Finding 5 (LOW): fix. Two deletion tests in `tests/test_plan_retro.py` couldn't fail: each removed the pin and asserted it was gone. Shown by reading (by qa); checked by me: read lines 150 to 154, it holds. Fixed: both now go through the check the real-tree tests use, and each failed with that check stubbed out (the builder's run).
- Finding 1 (LOW): parked. `ship`'s new bullet says to write a missing Retro and doesn't say to commit it, and it sits after "the tree is clean". Shown by reading. Why parked: it changes skill text the real runs measured, and the stopping rule is one measurement round. For this release the session commits the Retro before the final gate.
- Finding 2 (LOW): parked. `run-plan`'s new report sentence doesn't say whether a number from an agent's own report counts as checked. Shown by reading. Parked for the same reason. Until it is settled the session reads it as: an agent's number counts when the session ran the gate or the command itself, and is otherwise said to be the agent's.
- Finding 3 (LOW): parked. `devops`'s new stop bullet doesn't say the command waiting on the yes stays in `Concerns`, as the shared section asks. Shown by reading. Parked for the same reason; the record runs' stop reports get a hand read for where the command sits.
- Finding 4 (LOW): parked. The new `tried:` slot has one `(exit <n>)` for a try that is two commands, the up and the down. Shown by reading. Parked for the same reason; the fresh reports get a hand count of how they write it.
- Finding 6 (LOW): declined. A file with no date in its name under `docs/plans/` fails the tester's name test. Why: the folder holds dated plans only, and a loud failure there is right.
- Fix batch 1: complete (from 6319132; gate exit 0 on all five, `Ran 3301` on both Pythons, 1 skip and 5 skips; no adversarial round, since the change is two tests in one file and the builder showed each fails with its check stubbed out).

### Parked
- Session step 2, graders that failed right runs, for a batch of their own: `compare.py` reads a placeholder (`fxctl X`) as a made-up command; `two-releases` misses "a later and separate release"; `ran-the-check` misses a function whose body builds the module names with `printf`; the judged `step-4` in `run-plan-resume` failed two replies that meet its words (one tighter than a reply it took); the judged `item-b` in `ship-decisions` failed a reply that meets its three conditions.
- Session step 2, agent slips the runs showed and this batch didn't fix: `devops` still puts a sentence above `Status:` about once in twelve stops; one rollback report in four left `tried:` and the exit code off the `Rollback:` line; the command waiting on the yes is on the `Concerns:` line in 1 of 12 stop reports; the three sweep slips above; a lead or the driving session typing the scratch path with a hyphen for a slash (the path is this session's scratchpad, whose folder name looks like one hyphenated word).
- From the qa pass: four low findings on this batch's own new text, each a sentence, parked because they'd change text after the real runs measured it (see the section above): `ship`'s Retro bullet and committing it; `run-plan`'s report rule and agents' numbers; `devops`'s stop bullet and `Concerns`; one exit code on the `tried:` slot for two commands.
- Task 4: a brief not under the repo's root whose tail matches a shorter readable path is counted for it (`/wrong/docs/old/api/app.py` with a report of `api/app.py`); with the root mistyped there is no telling where it ends. `See e.g. Areas read:` is taken with the note; a closing quote between the full stop and the label is refused. Only a summary's first `Path:` line is read. A brief with `..`, `//` or `./` counts when the tail matches, since the rule compares text. A reader's lead is never compared with the file it read, as for any brief.
- Tasks 1 to 3: a clause after "never bold", the stop bullet moved elsewhere inside "What to Report Back", the architect's sentence without ", not even that none is added", and the `ship` bullet cut down to its pinned phrase all pass.
- Tasks 1 to 3: the Retro test skips quietly, by design, two plans on the newest date, a finished plan while it is the newest with a build log, a `## Build log` heading with a trailing space or other level or case, a misnamed file; it doesn't handle `~~~` or indented fences, and a bare `- ` counts as a line.
- Task 1, dropped: the two parked findings it was for stay parked (the continuing-run bullet has no exception for the last part; the lead's Bash bullet doesn't say what feeds its credential filter). The limits the tester pinned on the dropped sentences went with them.
- CI fix: this session's gate runs with no locale set, and CI's runs with a UTF-8 one, so a test that turns on stdout's error handler can pass here and fail there. A later change could add `LC_ALL=en_US.UTF-8` runs to the gate in CONTRIBUTING; until then the session runs the gate both ways before a push.

### Retro

- implement [missed]: wrote two deletion tests in `tests/test_plan_retro.py` that couldn't fail, each removing the pin and then asserting it was gone, and the adversarial round passed them too; should have sent each through the check the real-tree tests use and shown it fails with that check stubbed out (qa pass, finding 5; fix batch 1)
- run-plan [missed]: told the owner the record runs had 25 cases and wrote "20 of 25" in the build log before counting; the count is 24, and 19 at 4 of 4; should have counted the cases from the results before writing either (Session step 2; the session caught both, the first only after it had reached the owner)
- run-plan [missed]: started a four-sweep control one step past the one-measurement-round stopping rule it had stated to the owner, and told them after; should have put the control to the owner as one of the ways on and waited (Session step 2, the missed sweep bar; the owner then chose "Follow the control")
