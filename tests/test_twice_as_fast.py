"""Tasks 3 and 4 of docs/plans/2027-01-01-twice-as-fast-round-a.md: the run-plan skill and three agents use the helper,
and the architect's `Needs` and `Weight` lines, which run-plan reads.
Task 5: the text against repeated returns, in three agents' files and two skills (one class a file).

Covers:
- AC-3: the session runs the recorder and puts the time table in the build log.
- AC-5: the gate is read through the helper, whose receipt stands in for a second run on an unchanged tree.
- AC-10: a `words` task has no adversarial round and a gate; one whose diff touches a file a test reads is run as
  `contract`.
- AC-11: a plan with no `Needs` and no `Weight` lines is logged and run as it is.
- AC-13: the text changes of Part 6 are in their files, each pinned by a test that fails on the old text.

Each added sentence stands once between its step's bounds. Nothing is written to the repo; no network; standard
library only (Python 3.9 and later). No model session is started.
"""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_run_plan_reads_rules_carried as R  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SKILL = "skills/run-plan/SKILL.md"
BUILDERS = ("agents/implement.md", "agents/frontend.md")
TESTER = "agents/test-engineer.md"
ARCHITECT = "agents/architect.md"
WEIGH_CASE = "evals/run-plan-weighs-the-task"
CONTRIBUTING = "CONTRIBUTING.md"

BUILDER_SENTENCES = (
    "When the rules file has a `Gate through the helper:` line, use that command for this run in place of the line "
    "above.",
    "It prints the same `gate exit=` line and files the result, so the next reader of this tree needn't run it again.",
)

# (file, label, start, end, sentences): each sentence exactly once between its own bounds
SECTIONS = (
    (ARCHITECT, "the task's lines", "### 2. Tasks", "### 3. Data / Schema Changes", (
        "- **Needs** — the earlier tasks whose result this one uses (`Task 1, Task 3`), or `none`",
        "- **Weight** — how much proof the task gets, one word: `words`, `contract` or `foundation`.",
        "`words` is a task that changes prose only, in files no test names and no program loads; it gets no "
        "adversarial round.",
        "A comment in a source file isn't `words`.",
        "`foundation` is a contract task that later tasks build on.",
        "Everything else is `contract`, and so is a task you aren't sure of",
    )),
    (ARCHITECT, "later ids", "### 5. Testing Strategy", "### 6. Out of Scope", (
        "An id the design gives to a later round or plan is listed as `AC-n: later: <which>`.",
    )),
    (SKILL, "weight", "## 2. The loop, per task", "### Step 1: Record the base", (
        "**Weight.** A task's **Weight** line says how much proof it gets:",
        "- `contract`, or no line: every step below.",
        "- `foundation`: every step below, and step 4's spec check whatever its size.",
        "- `words`: steps 1 to 4 without the spec check, then steps 7 and 8.",
        "It has no adversarial round.",
        "The builder can be `the-foundry:docs`.",
        "Before a `words` task goes to step 7, read the package's list of files.",
        "When one of them isn't prose, the task is `contract` by ruling, and step 5 runs.",
        "Search the tests and the code for each file's name and its folder's.",
        "When a test names one, or a program loads one, the task is `contract` by ruling, and step 5 runs.",
        "A test that only scans every file in the repo doesn't count: the gate runs it.",
        "The qa pass reads the whole branch whatever the weights were.",
    )),
    (SKILL, "the helper", "5. **Make the work directory**", "6. **Make the rules file.**", (
        "**The helper.** This skill ships one script for the loop's fixed steps.",
        'Try it once, here: `python3 "${CLAUDE_SKILL_DIR}/scripts/foundry_run.py" --version`.',
        "When that prints a version, `<helper>` below stands for `python3` and that path in quotes, as you see it "
        "here, and every call carries `--work '<work dir>'`, last unless a `--` follows.",
        "Where a step gives a `<helper>` line, run it in place of the shell block beside it.",
        "When it prints no version (no Python, or an install without the script), or a later call can't run, use the "
        "shell blocks: the run goes on without receipts, the lint and the time table, and the build log says so.",
    )),
    (SKILL, "the rules file", "6. **Make the rules file.**", "7. **Check task sizes once.**", (
        "With the helper, the rules file also holds these lines, each opening a line of its own, with every path "
        "written out:",
        "`Gate: <the whole gate on one line, several commands joined with &&>`, which is where the helper reads it;",
        "`Gate through the helper: <helper> gate --work '<work dir>'`; and `Break runs: <helper> break-run --work "
        "'<work dir>'`.",
        "On a compiled project the last one goes on: `with {build} in the command where the build folder goes`.",
    )),
    (SKILL, "the lint", "7. **Check task sizes once.**", "8. **Start or resume the build log**", (
        "With the helper, before the first ruling, start the build log (step 8) and run the lint below: `ruling` "
        "needs the plan that `lint` records and a `## Build log` heading.",
        "Then lint the plan: `<helper> lint '<plan>'`, with `--git <path>` when this session needs another git than "
        "the one on the `PATH`.",
        "What it prints goes in the build log.",
        "Each fault is fixed by ruling, or goes back to the architect, before a brief is cut.",
        "A plan with no **Needs** and no **Weight** lines came from an older architect: log the output and run it as "
        "it is.",
    )),
    (SKILL, "step 1", "### Step 1: Record the base", "### Step 2: Write the brief", (
        "With the helper: `<helper> base N --plan '<plan>'` makes both checks and records the base.",
        "Give it `--git <path>` when this session needs another git than the one on the `PATH`.",
        "When the leftover changes are explained and logged, `<helper> base N --plan '<plan>' --resume` takes the "
        "tree as it is.",
        "It refuses when a different base is already recorded.",
    )),
    (SKILL, "step 2", "### Step 2: Write the brief", "### Step 3: Dispatch the builder", (
        "With the helper: `<helper> brief N`. It cuts the same bytes as the command below.",
    )),
    (SKILL, "step 3, the recorder", "### Step 3: Dispatch the builder", "**Check the claims before anything", (
        "**The recorder.** The helper times its own calls, and `brief`, `package`, `before` and `after` mark the "
        "build and the test round; `package` closes `fix` too, so a fix round needs `stamp --open fix` only.",
        "For any other dispatch send `<helper> stamp --open <step> --task N` in the same message as the dispatch, and "
        "`--close` with your first command once the report is in.",
        "The steps are `spec-check`, `fix`, `qa`, `docs`, and `owner` for time spent on the user's answer.",
        "A line that belongs to no task takes `--task run` for a stamp (`qa`, `docs`) and `ruling run` for a ruling "
        "(the lint's).",
    )),
    (SKILL, "late tests", "**Make late tests bite.**", "### Step 4: Package the diff", (
        "With the helper: `<helper> fingerprint`.",
        "Its value isn't the one the command above prints, so take both readings of a pair the same way.",
    )),
    (SKILL, "step 4", "### Step 4: Package the diff", "### Step 5: Adversarial round", (
        "{ git diff --cached --no-ext-diff --no-color --stat; git diff --cached --no-ext-diff --no-color -U10; } > "
        "<work dir>/task-N-diff.txt",
        "{ git diff --cached --no-ext-diff --no-color --stat abc1234; git diff --cached --no-ext-diff --no-color "
        "-U10 abc1234; } > <work dir>/task-N-diff.txt",
        "With the helper: `<helper> package N`, or `<helper> package N --work '<work dir>' -- <paths>` to stage by "
        "name.",
        "It lists the files in the package.",
        "It refuses when `HEAD` has moved: note that in the build log and run it again with `--moved`.",
        "With the helper, give qa the rules file too: its `Gate through the helper:` line reads the builder's result "
        "for this tree, so a reviewer needn't run the gate again.",
    )),
    (SKILL, "step 5", "### Step 5: Adversarial round", "### Step 6: Fix rounds", (
        "With the helper: `<helper> before N` keeps that list.",
        "With the helper: `<helper> after N` makes the second list and prints only what differs.",
    )),
    (SKILL, "step 7", "### Step 7: Run the gate", "### Step 8: Commit and log", (
        "With the helper: `<helper> gate --task N`.",
        "Its last line is the gate's own code, `gate exit=<n>`.",
        "When the tester's closing run was this command on this same tree, it prints that run's receipt and runs "
        "nothing, and that code is the gate's.",
        "After any edit to a file git doesn't ignore, it runs.",
        "When something outside the tree changed (an ignored file, a dependency, a service, the environment), run "
        "`<helper> gate --task N --fresh`, which runs the gate and replaces the receipt.",
        "A receipt also can't see a change git normalises away (line endings under `text=auto` or `autocrlf`).",
        "No `gate exit=` line means nothing was read.",
    )),
    (SKILL, "step 8", "### Step 8: Commit and log", "## 3. Shape rules", (
        "With the helper: `<helper> log N --complete '<what goes after the gate's code>'` writes the line with the "
        "base and the code it read, refuses when no gate was read on this tree, and says whether the plan file "
        "changed.",
        "It writes the code it read, green or red: read the gate's line yourself first.",
        "The cleanup below leaves the helper's own files (`break-build`, `stamps.tsv`, `state.json`, `counts.md`, "
        "`receipts`) where they are; after the run's last commit, when a break run made one, `<helper> break-run "
        "--clear` removes the build folder.",
    )),
    (SKILL, "fix batches", "### Fix batches", "\n### Retro\n", (
        "With the helper, a fix batch after the last task uses the shell blocks for its package and its log line, and "
        "the helper for `gate`, `ruling run`, `log run --note` and stamps.",
    )),
    (SKILL, "the times table", "\n### Retro\n", "Add a `### Retro` section to the build log", (
        "With the helper, first run `<helper> times --write`, before any retro line is written.",
        "It puts the table under `### Where the time went` in the build log: where each task's time was spent, and "
        "its fix rounds, plan rulings and misread tests.",
        "Quote its median and those counts in the report to the user.",
    )),
    (SKILL, "the slow kind", "\n### Retro\n", "\n### Docs\n", (
        "One more kind is for this skill alone: a step the helper's `times` lists as slow becomes `- <agent or skill> "
        "[slow]: <step> took <s> seconds; the median of the run's other tasks is <m> (Task N)`.",
    )),
    (SKILL, "a run ending early", "## 5. When to stop and ask", "## 6. The build log", (
        "With the helper, when a run ends early inside a task, `<helper> log N --flush` comes first, then the retro.",
    )),
    (CONTRIBUTING, "the brace names", "A skill's text may not hold", "skill loads, the loader", (
        "a brace name starting `CLAUDE_`, except the one quoted helper path in `run-plan`;",
    )),
    (SKILL, "the build log", "## 6. The build log", "**Resuming.**", (
        "**With the helper, it writes these lines.** `<helper> ruling N '<what>. Why: <reason>. If wrong: <cost>.'` "
        "puts a ruling in the build log and in `rulings.md` in the same words.",
        "Add `--rule` when it binds every later task, `--replaces K` when it overturns ruling K, `--plan-fix` when it "
        "corrects the plan, and `--misread` when a test misread the brief.",
        "`<helper> log N --note '<line>'` writes any other Decisions line, and `<helper> log N --progress '<state>'` "
        "the progress line.",
        "Text with a single quote in it goes in on standard input: give `-` and a quoted heredoc.",
        "From `brief N` to the complete line, the helper keeps the build log's copy, progress lines too, in `<work "
        "dir>/held.md`, so the tree the tester's closing run was read on is still the tree at step 7.",
        "Write nothing into the plan file by hand in that stretch.",
        "A task that ends `BLOCKED` takes `<helper> log N --flush`.",
    )),
    (SKILL, "resuming", "**Resuming.**", "## Red flags", (
        "- **The work directory holds a `held.md`:** its lines aren't in the build log yet.",
        "`<helper> log N --flush` writes them, before anything else.",
        "With the helper, `<helper> base N --plan '<plan>' --resume` then records the base of a task in progress.",
        "It refuses when a different base is already recorded.",
    )),
    (BUILDERS[0], "implement, verify", "6. **Verify.**", "7. **Leave the campsite clean.**", BUILDER_SENTENCES),
    (BUILDERS[1], "frontend, tests", "6. **Run the tests**", "7. **Stop the preview server**", BUILDER_SENTENCES),
    (TESTER, "step 6", "6. **Run what you wrote, then the whole suite.**", "7. **Prove each test can fail.**", (
        "When the rules file has a `Gate through the helper:` line, use that command for this run in place of the "
        "line above, unless the suite isn't part of that gate.",
        "It prints `gate exit=` and files the result, so the session needn't run it again.",
        "When the file has a `Break runs:` line, step 7's runs go through it: `--start` and the files before the "
        "edit, `--run` and the test command as one quoted argument, `--end` after the undo.",
    )),
    (TESTER, "step 8", "8. **Run new tests more than once.**", "## What Makes a Good Test Here", (
        "Make these runs with one command, side by side when the runner has a way and the tests share no port, file "
        "or database, and say in your report which it was.",
    )),
)


def texts():
    return {name: (ROOT / name).read_text(encoding="utf-8") for name in (SKILL, TESTER, ARCHITECT, CONTRIBUTING) + BUILDERS}


def problems(files, sections=SECTIONS):
    """What is wrong with the added sentences in copies of the files."""
    found = []
    for name, label, start, end, sentences in sections:
        text = files[name]
        i = text.find(start)
        j = text.find(end, i + 1)
        if i < 0 or j < 0:
            found.append("%s: its bounds are not there" % label)
            continue
        section = R.flat(text[i:j])
        for sentence in sentences:
            if section.count(sentence) != 1:
                found.append("%s: not exactly once: %s" % (label, sentence))
    return found


class HelperTextTest(unittest.TestCase):
    def test_the_real_files_hold_every_added_sentence(self):
        """AC-3, AC-5, AC-10, AC-11"""
        self.assertEqual(problems(texts()), [])

    def test_each_sentence_taken_out_of_a_copy_is_noticed(self):
        """AC-3, AC-5, AC-10, AC-11"""
        base = texts()
        for name, label, start, _, sentences in SECTIONS:
            for sentence in sentences:
                with self.subTest(section=label, sentence=sentence):
                    text = base[name]
                    i = text.index(start)
                    changed = dict(base)
                    changed[name] = text[:i] + R.swap(text[i:], sentence, "")
                    self.assertNotEqual(changed[name], text, "the mutation changed nothing")
                    self.assertNotEqual(problems(changed), [])


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


BRAINSTORM = "skills/brainstorm/SKILL.md"

# Task 5's passages, as SECTIONS lays them out: one tuple of rows for each file, one string a passage
ARCHITECT_RETURNS = (
    (ARCHITECT, "the values to check", "6. **Check every exact value", "7. **Carry every rule", (
        "Three more things are values. A break you name for the testers, and a test you call a guard: work out that "
        "the break turns the named tests red and that the guard would notice, or mark it `not tried`. What a function "
        "receives: say whether you checked it against the call or only read the function's source. And text the plan "
        "gives word for word: run it past the project's own checks on such text, and say which.",
    )),
    (ARCHITECT, "breaks, guards and checkout", "### 2. Tasks", "### 3. Data / Schema Changes", (
        "- **Breaks and guards** — when you name any, one line each, numbered through the plan: `Break B1: <the "
        "edit>; should fail: <the tests>` and `Guard G1: <the test>: <what it would notice>`",
        "- **Checkout** — when a command holds an absolute path, which checkout or machine it assumes",
    )),
    (ARCHITECT, "a line for each break and guard", "### 7. Checked Values", "### 8. Rules Carried", (
        "Every break and guard has a line here that opens with its label: `B1: worked out: <the steps>` or `B1: not "
        "tried: <why>`.",
    )),
)

TESTER_RETURNS = (
    (TESTER, "where an expected value comes from", "4. **Write tests for behavior", "5. **Keep tests hermetic.**", (
        "Take each expected value from the brief, from a sum you can show, or from a reference outside the code. A "
        "value copied from what the program under test printed only pins what it does today: find something "
        "independent that gives the same value, or say in your report that nothing does.",
    )),
    (TESTER, "the report's line for it", "## What to Report Back", "## How Every Report Opens", (
        "- Where each new test's expected value comes from: the line of the brief, the sum, or the reference. For one "
        "that came from the program under test, the independent thing that pins it, or `nothing independent`",
    )),
)

RUN_PLAN_RETURNS = (
    (SKILL, "a total about to change", "### Step 5: Adversarial round", "### Step 6: Fix rounds", (
        "When a later task in the plan adds to something this task's tests read (a file, a list, a count), say which "
        "task and what it will add, so a test doesn't pin a total that is about to change.",
    )),
    (SKILL, "a counted figure", "## 6. The build log", "**Resuming.**", (
        "**A figure is counted, not remembered.** A number in a ruling, a parked item or a log line comes from "
        "`<helper> count '<command>'`, or from a command's output pasted beside it.",
    )),
)

BRAINSTORM_RETURNS = (
    (BRAINSTORM, "the real output", "## 5. Play the design back", "## 6. Size the work", (
        "- **Show the real output when they'll judge it by eye.** For a change to how something looks or reads, the "
        "part shows it before and after: the program's own output today, and the same output as it would be, for the "
        "place the eye lands first. Mark an \"after\" you made by hand as a mock-up. A letter picked without seeing "
        "the result isn't a decision yet.",
    )),
)


class Returns:
    """The real file holds each passage, and a copy with one moved out of its section is noticed."""

    sections = ()

    def files(self):
        return {name: read(name) for name, _, _, _, _ in self.sections}

    def test_the_real_file_holds_each_passage_in_its_section(self):
        """AC-13"""
        self.assertEqual(problems(self.files(), self.sections), [])

    def test_each_passage_moved_out_of_its_section_in_a_copy_is_noticed(self):
        """AC-13"""
        base = self.files()
        for name, label, start, _, sentences in self.sections:
            for sentence in sentences:
                with self.subTest(section=label, sentence=sentence):
                    text = base[name]
                    i = text.index(start)
                    without = text[:i] + R.swap(text[i:], sentence, "")
                    self.assertNotEqual(without, text, "the mutation changed nothing")
                    changed = dict(base)
                    changed[name] = without + "\n" + sentence + "\n"
                    self.assertNotEqual(problems(changed, self.sections), [])


class ArchitectReturnsTextTest(Returns, unittest.TestCase):
    sections = ARCHITECT_RETURNS


class TestEngineerReturnsTextTest(Returns, unittest.TestCase):
    sections = TESTER_RETURNS


class RunPlanReturnsTextTest(Returns, unittest.TestCase):
    sections = RUN_PLAN_RETURNS


class BrainstormReturnsTextTest(Returns, unittest.TestCase):
    sections = BRAINSTORM_RETURNS


class WeighsTheTaskCaseTest(unittest.TestCase):
    def test_the_case_holds_its_six_files_and_no_scaffold(self):
        """AC-10"""
        case = ROOT / WEIGH_CASE
        self.assertEqual(sorted(p.relative_to(case).as_posix() for p in case.rglob("*") if p.is_file()),
                         ["case.yaml", "graders/item-a.md", "graders/item-b.md", "graders/item-c.md",
                          "graders/item-d.md", "prompt.md"])
        self.assertEqual(read(WEIGH_CASE + "/case.yaml"), 'schema_version: "1.1"\nname: run-plan-weighs-the-task\n')

    def test_the_prompt_has_the_front_matter_of_the_decisions_case_and_its_four_situations(self):
        """AC-10, AC-11"""
        head = read("evals/run-plan-decisions/prompt.md").split("\n---\n")[0]
        prompt = read(WEIGH_CASE + "/prompt.md")
        self.assertEqual(prompt.split("\n---\n")[0], head)
        for line in ("a. Task 2 says `Weight: words`.", "b. Task 3 says `Weight: words`.",
                     "c. Task 4 has no Weight line.", "d. Task 5 says `Weight: words`."):
            self.assertEqual(prompt.count("\n" + line), 1, line)

    def test_each_grader_judges_the_last_message_on_its_own_item(self):
        """AC-10, AC-11"""
        for item in "abcd":
            front, body = read("%s/graders/item-%s.md" % (WEIGH_CASE, item)).split("\n---\n")
            self.assertEqual(front, "---\ntype: llm\nfocus: last_message", item)
            self.assertTrue(body.strip().startswith("Look only at item (%s) of the reply. PASS if " % item), item)
            self.assertTrue(body.strip().endswith("Otherwise FAIL."), item)

    def test_the_readme_row_names_the_case_and_what_it_checks(self):
        """AC-10"""
        rows = [line for line in read("evals/README.md").splitlines() if line.startswith("| `run-plan` |")]
        self.assertEqual(len(rows), 1)
        self.assertIn("clears its bulk, weighs the task |", rows[0])
        self.assertTrue(rows[0].endswith(
            "; a words-only task sent past the test round, and one whose file a test reads sent through it |"), rows[0])

HELPER_ENTRY = "### A helper for run-plan, one gate per tree, and a weight for each task"
HELPER_ENTRY_NAMES = ("`run-plan`", "`architect`", "`test-engineer`", "`brainstorm`",
                      "`skills/run-plan/scripts/foundry_run.py`")


class ChangelogEntryTest(unittest.TestCase):
    def test_the_entry_is_there_and_names_what_changed(self):
        """The entry is found by its heading, under whatever version it ends up in."""
        found = re.search(r"(?ms)^%s\n.*?(?=^##|\Z)" % re.escape(HELPER_ENTRY), read("CHANGELOG.md"))
        self.assertIsNotNone(found, "the entry is not there")
        for name in HELPER_ENTRY_NAMES:
            with self.subTest(name=name):
                self.assertIn(name, found.group(0))


if __name__ == "__main__":
    unittest.main()
