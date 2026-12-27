"""Task 2 of docs/plans/2026-12-27-half-the-waiting-round-two.md: how often the builders and testers run tests.

Covers:
- AC-2: `implement` and `frontend` run the covering tests while they work and the whole gate once at the end, with no
  background sleep-and-poll loop.
- AC-3: under `run-plan`, `test-engineer` takes the builder's gate as its baseline and still runs the whole suite after
  its tests are written; dispatched alone, it runs its own.
- AC-9: the gate's real exit code is still read, in a form that works in bash and in zsh.

The sentences are read out of the files as written, each between its own step's bounds. The exit-code lines are run in
bash and `zsh -f` with a stand-in gate. Nothing is written to the repo; no network; standard library only (Python 3.9
and later).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_run_plan_commands import SHELLS  # noqa: E402
from test_run_plan_reads_rules_carried import flat, swap  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
IMPLEMENT = "agents/implement.md"
FRONTEND = "agents/frontend.md"
TESTER = "agents/test-engineer.md"
SKILL = "skills/run-plan/SKILL.md"

FOREGROUND = "Run every test in the foreground under a time limit, never in the background with a sleep loop that polls it."
GATE_TAIL = (
    "Read its exit code from that same run, in a form that works in any shell:",
    '`set -o pipefail; { <gate command>; } 2>&1 | tail -40; echo "gate exit=$?"`.',
    "If it fails, fix that, check the fix with the failing tests alone, then run the whole gate once more.",
    FOREGROUND,
    "Only a gate longer than a foreground command may run goes to the background: start it once, change nothing it "
    "reads, and wait for its notice.",
)
LINTER_LAST = "Don't reformat or fix files you didn't touch; name what was already failing in your report."
GATE_ONCE = "run the whole gate once"
BASELINE = (
    "When the builder's report gives the exit code of its last gate run, and no code or test file has changed since "
    "that run, add: \"The builder's gate was just read: `<gate command>`, exit <n>.",
    'Take it as your baseline."',
    "Otherwise leave that line out, and test-engineer runs its own baseline.",
)
CLOSING_RUN = "Run the whole suite once, after your tests are written,"

# (label, file, the step's first words, the next step's first words, the sentences the task adds there)
SECTIONS = (
    ("implement step 6", IMPLEMENT, "6. **Verify.**", "7. **Leave the campsite clean.**", (
        "While you work, run only the tests that cover what you just changed: the test you wrote, the file it lives in, "
        "the tests the brief's Verify lines name.",
        "The rules file or the project's docs give the command for one test file; when neither does, work it out from "
        "the project's test setup.",
        "With no test suite, run the build, import the module, or start the app briefly to prove it loads.",
        "A syntax check is the floor, not the ceiling.",
        "If verification fails, fix it before moving on — never report done with a failing check.",
        "When you believe the task is done, with step 7's clean-up behind you, run the whole gate once (the whole "
        "suite, when no gate is named).",
    ) + GATE_TAIL),
    ("frontend step 6", FRONTEND, "6. **Run the tests**", "7. **Stop the preview server**", (
        "**Run the tests**, if the project has any.",
        "While you work, run only the tests that cover what you just changed.",
        "When you believe the task is done, run the whole gate once (the whole suite, when no gate is named).",
    ) + GATE_TAIL),
    ("test-engineer step 3", TESTER, "3. **Run the existing suite first**", "4. **Write tests for behavior", (
        "When your dispatch says the builder's gate was just read, with its exit code, that is your baseline: skip this "
        "run, and say in your report whose run it was.",
    )),
    ("test-engineer step 6", TESTER, "6. **Run what you wrote", "7. **Prove each test can fail.**", (
        "Run the whole suite once, after your tests are written, and read its exit code from that same run, in a form "
        "that works in any shell:",
        '`set -o pipefail; { <suite command>; } 2>&1 | tail -40; echo "suite exit=$?"`.',
        FOREGROUND,
        "Only a suite longer than a foreground command may run goes to the background: start it once, change nothing it "
        "reads, and wait for its notice.",
    )),
    ("run-plan, before Task 1, step 6", SKILL, "6. **Make the rules file.**", "7. **Check task sizes once.**", (
        "Under the gate, write the command that runs one test file or one test, taken from the plan's Verify lines or "
        "the project's docs, as `One test file: <command>`.",
        "When neither gives one, write `One test file: none given`: the builder works it out from the project's test "
        "setup.",
    )),
    ("run-plan step 5", SKILL, "### Step 5: Adversarial round", "### Step 6:", BASELINE),
)

# (file, the step's bounds, what the line ends with)
EXIT_LINES = (
    (IMPLEMENT, "6. **Verify.**", "7. **Leave the campsite clean.**", "gate"),
    (FRONTEND, "6. **Run the tests**", "7. **Stop the preview server**", "gate"),
    (TESTER, "6. **Run what you wrote", "7. **Prove each test can fail.**", "suite"),
)


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def texts():
    return {rel: read(rel) for rel in (IMPLEMENT, FRONTEND, TESTER, SKILL)}


def between(text, start, end):
    """The text from `start` up to `end`, or None when either is missing."""
    i = text.find(start)
    j = text.find(end, i + 1)
    return None if i < 0 or j < 0 else text[i:j]


def problems(files):
    """What is wrong with the added sentences in copies of the four files."""
    found = []
    for label, rel, start, end, sentences in SECTIONS:
        section = between(files[rel], start, end)
        if section is None:
            found.append("%s: its bounds are not there" % label)
            continue
        section = flat(section)
        for sentence in sentences:
            if section.count(sentence) != 1:
                found.append("%s: not exactly once: %s" % (label, sentence))
    return found


def old_rule_is_gone(text):
    return "After each coherent unit of change" not in flat(text)


def gate_comes_after_the_linter(text):
    step = between(text, "6. **Verify.**", "7. **Leave the campsite clean.**")
    if step is None:
        return False
    step = flat(step)
    linter, gate = step.find(LINTER_LAST), step.find(GATE_ONCE)
    return 0 <= linter < gate


def baseline_and_closing_run(text):
    early = between(text, "3. **Run the existing suite first**", "4. **Write tests for behavior")
    late = between(text, "6. **Run what you wrote", "7. **Prove each test can fail.**")
    if early is None or late is None:
        return False
    return "skip this run" in flat(early) and CLOSING_RUN in flat(late)


def baseline_is_conditional(text):
    step = between(text, "### Step 5: Adversarial round", "### Step 6:")
    return step is not None and " ".join(BASELINE) in flat(step)


def exit_line(text, start, end):
    """The one `set -o pipefail; ...` line in a step, without its backticks."""
    step = between(text, start, end)
    lines = re.findall(r"^\s*`(set -o pipefail; [^`]*)`\.$", step or "", re.M)
    return lines[0] if len(lines) == 1 else None


class SentenceTest(unittest.TestCase):
    def test_every_added_sentence_is_once_in_its_own_step(self):
        """AC-2, AC-3, AC-9"""
        self.assertEqual(problems(texts()), [])

    def test_removing_doubling_or_moving_any_sentence_is_noticed(self):
        """AC-2, AC-3, AC-9"""
        base = texts()
        for label, rel, start, end, sentences in SECTIONS:
            for sentence in sentences:
                section = between(base[rel], start, end)
                self.assertIsNotNone(section, "%s: its bounds are not there" % label)
                changes = {
                    "removed": lambda s=sentence: swap(section, s, ""),
                    "doubled": lambda s=sentence: swap(section, s, s + " " + s),
                }
                copies = {how: base[rel].replace(section, fn(), 1) for how, fn in changes.items()}
                removed = copies["removed"]
                copies["moved"] = removed + "\n" + sentence + "\n"
                for how, changed in copies.items():
                    with self.subTest(section=label, how=how, sentence=sentence[:60]):
                        self.assertNotEqual(changed, base[rel], "the mutation changed nothing")
                        self.assertNotEqual(problems(dict(base, **{rel: changed})), [])


class ImplementTest(unittest.TestCase):
    def test_the_old_run_the_suite_rule_is_gone(self):
        """AC-2"""
        text = read(IMPLEMENT)
        self.assertTrue(old_rule_is_gone(text))
        self.assertFalse(old_rule_is_gone(
            text + "\nAfter each coherent unit\nof change: run the test suite if one exists.\n"))

    def test_the_whole_gate_comes_after_the_linter_paragraph(self):
        """AC-2"""
        text = read(IMPLEMENT)
        self.assertTrue(gate_comes_after_the_linter(text))
        linter = text.index("   Then run the project's linter")
        gate = text.index("   When you believe the task is done")
        end = text.index("7. **Leave the campsite clean.**")
        swapped = text[:linter] + text[gate:end] + text[linter:gate] + text[end:]
        self.assertFalse(gate_comes_after_the_linter(swapped))


class TestEngineerTest(unittest.TestCase):
    def test_step_3_has_the_baseline_exception_and_step_6_still_runs_the_whole_suite(self):
        """AC-3"""
        text = read(TESTER)
        self.assertTrue(baseline_and_closing_run(text))
        dropped = swap(text, CLOSING_RUN, "")
        self.assertNotEqual(dropped, text)
        self.assertFalse(baseline_and_closing_run(dropped))


class RunPlanTest(unittest.TestCase):
    def test_the_baseline_line_hangs_on_both_conditions_and_otherwise_follows(self):
        """AC-3"""
        text = read(SKILL)
        self.assertTrue(baseline_is_conditional(text))
        mutations = {
            "no exit code asked for": ("gives the exit code of its last gate run,", "comes back,"),
            "changed files not asked about": ("and no code or test file has changed since that run,", ""),
            "sent unconditionally": (BASELINE[2], ""),
        }
        for label, (old, new) in mutations.items():
            with self.subTest(mutation=label):
                changed = swap(text, old, new)
                self.assertNotEqual(changed, text, "the mutation changed nothing")
                self.assertFalse(baseline_is_conditional(changed))


class ExitCodeLineTest(unittest.TestCase):
    """Each agent's exit-code line, run as written with a stand-in gate in place of the placeholder."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="exit-line-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def printed(self, argv, line, word, status):
        command = line.replace("<%s command>" % word, "sh -c 'exit %d'" % status)
        self.assertNotEqual(command, line, "no placeholder in " + line)
        out = subprocess.run(argv + [command], cwd=self.tmp, capture_output=True, text=True, timeout=30,
                             env={"PATH": os.environ["PATH"], "HOME": self.tmp})
        return out.stdout.strip()

    def test_the_line_prints_the_gates_own_exit_code_in_bash_and_zsh(self):
        """AC-9"""
        for name, argv in SHELLS:
            self.assertIsNotNone(shutil.which(argv[0]), "%s is needed" % name)
        for rel, start, end, word in EXIT_LINES:
            line = exit_line(read(rel), start, end)
            self.assertIsNotNone(line, "%s: not exactly one exit-code line" % rel)
            for name, argv in SHELLS:
                for status in (3, 0):
                    with self.subTest(file=rel, shell=name, status=status):
                        self.assertEqual(self.printed(argv, line, word, status), "%s exit=%d" % (word, status))

    def test_a_line_reading_pipestatus_prints_no_code_in_zsh(self):
        """AC-9: the form the check above has to refuse."""
        zsh = dict(SHELLS)["zsh -f"]
        for rel, start, end, word in EXIT_LINES:
            with self.subTest(file=rel):
                line = exit_line(read(rel), start, end)
                self.assertIsNotNone(line, "%s: not exactly one exit-code line" % rel)
                swapped = line.replace("exit=$?", "exit=${PIPESTATUS[0]}")
                self.assertNotEqual(swapped, line)
                self.assertEqual(self.printed(zsh, swapped, word, 3), "%s exit=" % word)


if __name__ == "__main__":
    unittest.main()
