"""Task 3 of docs/plans/2027-01-01-twice-as-fast-round-a.md: the run-plan skill and three agents use the helper.

Covers:
- AC-3: the session runs the recorder and puts the time table in the build log.
- AC-5: the gate is read through the helper, whose receipt stands in for a second run on an unchanged tree.
- AC-11: a plan with no `Needs` and no `Weight` lines is logged and run as it is.

Each added sentence stands once between its step's bounds. Nothing is written to the repo; no network; standard
library only (Python 3.9 and later). No model session is started.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_run_plan_reads_rules_carried as R  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SKILL = "skills/run-plan/SKILL.md"
BUILDERS = ("agents/implement.md", "agents/frontend.md")
TESTER = "agents/test-engineer.md"

BUILDER_SENTENCES = (
    "When the rules file has a `Gate through the helper:` line, use that command for this run in place of the line "
    "above.",
    "It prints the same `gate exit=` line and files the result, so the next reader of this tree needn't run it again.",
)

# (file, label, start, end, sentences): each sentence exactly once between its own bounds
SECTIONS = (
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
        "After any edit it runs.",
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
    (SKILL, "the slow kind", "\n### Retro\n", "\n### Docs\n", (
        "One more kind is for this skill alone: a step the helper's `times` lists as slow becomes `- <agent or skill> "
        "[slow]: <step> took <s> seconds; the median of the run's other tasks is <m> (Task N)`.",
    )),
    (SKILL, "the times table", "\n### Docs\n", "### Report to the user", (
        "With the helper, first run `<helper> times --write`.",
        "It puts the table under `### Where the time went` in the build log: where each task's time was spent, and "
        "its fix rounds, plan rulings and misread tests.",
        "Quote its median and those counts in the report to the user.",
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
    return {name: (ROOT / name).read_text(encoding="utf-8") for name in (SKILL, TESTER) + BUILDERS}


def problems(files):
    """What is wrong with the added sentences in copies of the four files."""
    found = []
    for name, label, start, end, sentences in SECTIONS:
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
        """AC-3, AC-5, AC-11"""
        self.assertEqual(problems(texts()), [])

    def test_each_sentence_taken_out_of_a_copy_is_noticed(self):
        """AC-3, AC-5, AC-11"""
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


if __name__ == "__main__":
    unittest.main()
