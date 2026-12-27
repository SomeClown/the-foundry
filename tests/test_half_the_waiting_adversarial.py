"""Adversarial round on Tasks 2 and 3 of docs/plans/2026-12-27-half-the-waiting-round-two.md.

`test_half_the_waiting.py` pins each new sentence once between its step's bounds. That sees a sentence dropped, reworded
or moved out of its step, but not one moved inside it, and not a proof run the change kept without adding a sentence.
These tests hold what a weakened copy got past the rest of the suite:

- the qa pass: each slice keeps its own duties (the spec slice the named tests, Rules Carried and the ids; the security
  bullet what it adds to the review's dispatch) (AC-4).
- run-plan: the baseline line sits between the rulings sentence and "Tell it not to stage or commit" (AC-3); gaps from
  the per-task spec check still go back before the test round, and the session's gate step still asks for the real exit
  code and refuses a red gate (AC-9).
- frontend: the tests step comes after the formatter and before the preview server stops, and no old run-the-suite rule
  sits beside it (AC-2).
- test-engineer: step 6 still opens by asking for the whole suite and both results (AC-9).

And one run the others don't make: each agent's exit-code line with a stand-in that prints more than `tail -40` keeps
(AC-9).

Each text check is shown failing on a weakened copy held in memory. Nothing is written to the repo; no network; standard
library only (Python 3.9 and later).
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_half_the_waiting as H  # noqa: E402
from test_run_plan_commands import SHELLS  # noqa: E402
from test_run_plan_reads_rules_carried import flat, swap  # noqa: E402

SPEC_DUTIES = (
    "The spec slice carries the rest. Tell qa to find every test the plan names (in its Verify lines and its Testing "
    "Strategy) and to report one that doesn't exist as `[MISSING]`. When the plan has Rules Carried, tell qa to check "
    "the branch against each line that gives a task a rule or names a function to use, and to report each one the "
    "branch breaks as a gap in its spec section. When the design or the plan lists ids, its spec section has a line "
    "for every one."
)
SECURITY_BULLET = (
    '- security, unless the plan says `Security: none`: "Your slice is security and dependencies: no spec section." '
    'The review\'s dispatch then adds: "Security and dependencies have their own reviewer." A plan that says nothing '
    "of security came from an older architect and gets this slice."
)
EVERY_DISPATCH = "Every dispatch also carries:"

BASELINE_PLACE = " ".join(
    ('file path too: "Where the brief and a ruling disagree, the ruling wins."',) + H.BASELINE
    + ("Tell it not to stage or commit.",)
)
GAPS_FIRST = "Gaps go back to the builder (step 6) before the adversarial round."
GATE_READ = "Run it yourself and read the **real exit code**:"
GATE_LINE = 'set -o pipefail; { <gate command>; } 2>&1 | tail -40; echo "gate exit=$?"'
NOT_GREEN = "anything else is a failure and goes back to step 6."
FRONTEND_ORDER = ("**Run the project's formatter/linter**", "**Run the tests**", "**Stop the preview server**")
STEP_6_OPENING = "6. **Run what you wrote, then the whole suite.** Report both results."


def section(text, start, end):
    found = H.between(text, start, end)
    return None if found is None else flat(found)


def spec_slice_keeps_its_duties(text):
    step = section(text, *H.QA_PASS)
    return step is not None and SPEC_DUTIES in step


def security_bullet_is_whole(text):
    """What the security slice changes is all in its own bullet, ahead of what every dispatch carries."""
    step = H.between(text, "- security, unless the plan says", EVERY_DISPATCH)
    return step is not None and flat(step).strip() == SECURITY_BULLET


def baseline_line_is_in_its_place(text):
    step = section(text, "### Step 5: Adversarial round", "### Step 6:")
    return step is not None and BASELINE_PLACE in step


def spec_gaps_go_back_before_the_test_round(text):
    step = section(text, "### Step 4:", "### Step 5: Adversarial round")
    return step is not None and GAPS_FIRST in step


def session_reads_its_own_gate(text):
    step = section(text, "### Step 7: Run the gate", "### Step 8:")
    return step is not None and all(s in step for s in (GATE_READ, "``` " + GATE_LINE + " ```", NOT_GREEN))


def frontend_runs_tests_between_formatter_and_stop(text):
    """By the steps' titles, so renumbering them doesn't hide a move."""
    places = [text.find(title) for title in FRONTEND_ORDER]
    return -1 not in places and places == sorted(places)


def step_6_opens_with_the_whole_suite(text):
    step = section(text, "6. **Run what you wrote", "7. **Prove each test can fail.**")
    return step is not None and step.startswith(STEP_6_OPENING)


class WeakenedCase(unittest.TestCase):
    def assertRefused(self, check, mutations, rel=H.SKILL):
        text = H.read(rel)
        self.assertTrue(check(text), "the check fails on %s as written" % rel)
        for label, edit in mutations.items():
            with self.subTest(mutation=label):
                changed = edit(text)
                self.assertNotEqual(changed, text, "the mutation changed nothing")
                self.assertFalse(check(changed))


def move(sentence, before):
    """Take `sentence` out and put it back in front of `before`."""
    return lambda text: swap(swap(text, sentence, ""), before, sentence + " " + before)


class SliceOwnershipTest(WeakenedCase):
    def test_the_spec_slices_duties_stay_with_the_spec_slice(self):
        """AC-4"""
        self.assertRefused(spec_slice_keeps_its_duties, {
            "the hand-over sentence moved after the duties": move("The spec slice carries the rest.",
                                                                  "**Merge the reports yourself"),
            "another slice named between": lambda t: swap(t, "The spec slice carries the rest.",
                                                          "The spec slice carries the rest. The review does this:"),
            "no line for every id": lambda t: swap(t, "When the design or the plan lists ids, its spec section has a "
                                                      "line for every one.", ""),
        })

    def test_the_security_slices_two_additions_stay_in_its_bullet(self):
        """AC-4"""
        adds = 'The review\'s dispatch then adds: "Security and dependencies have their own reviewer."'
        older = "A plan that says nothing of security came from an older architect and gets this slice."
        self.assertRefused(security_bullet_is_whole, {
            "the review is told whatever the plan says": move(adds, "- security, unless the plan says"),
            "the older plan's rule follows what every dispatch carries": move(older, "The spec slice carries the rest."),
        })


class BaselinePlaceTest(WeakenedCase):
    def test_the_baseline_line_sits_between_the_rulings_sentence_and_the_no_commit_one(self):
        """AC-3"""
        stage = "Tell it not to stage or commit."
        self.assertRefused(baseline_line_is_in_its_place, {
            "told to send it anyway": lambda t: swap(t, stage, "Send that line every time. " + stage),
            "the whole block after the no-commit sentence": move(stage, "When the builder's report gives"),
        })


class ProofRunTest(WeakenedCase):
    def test_spec_check_gaps_still_go_back_before_the_test_round(self):
        """AC-9"""
        self.assertRefused(spec_gaps_go_back_before_the_test_round, {
            "gaps go back afterwards": lambda t: swap(t, GAPS_FIRST, "Gaps go back to the builder at the end."),
            "the rule moved into step 7": move(GAPS_FIRST, "**Before the gate, stage again.**"),
        })

    def test_the_sessions_gate_step_asks_for_the_real_exit_code_and_refuses_a_red_gate(self):
        """AC-9"""

        def in_step_7(old, new):
            def edit(text):
                i = text.index("### Step 7: Run the gate")
                return text[:i] + swap(text[i:], old, new)
            return edit

        self.assertRefused(session_reads_its_own_gate, {
            "the output is read, not the code": in_step_7("read the **real exit code**", "read the output"),
            "PIPESTATUS": in_step_7('exit=$?"', 'exit=${PIPESTATUS[0]}"'),
            "a red gate may pass": in_step_7(NOT_GREEN, "anything else may be fine."),
        })


class FrontendTest(WeakenedCase):
    def test_the_tests_step_comes_after_the_formatter_and_before_the_preview_stops(self):
        """AC-2"""
        formatter, tests, stop = FRONTEND_ORDER

        def tests_first(text):
            """The tests step cut out and put back ahead of the formatter step, its number kept."""
            i = text.index("6. " + tests)
            j = text.index("7. " + stop, i)
            rest = text[:i] + text[j:]
            k = rest.index("5. " + formatter)
            return rest[:k] + text[i:j] + rest[k:]

        self.assertRefused(frontend_runs_tests_between_formatter_and_stop,
                           {"tests before the formatter": tests_first}, rel=H.FRONTEND)

    def test_frontend_holds_no_run_the_suite_after_each_change_rule(self):
        """AC-2"""
        self.assertRefused(H.old_rule_is_gone, {
            "the old rule beside the new": lambda t: swap(
                t, "**Run the tests**, if the project has any.",
                "**Run the tests**, if the project has any. After each coherent unit of change, run the test suite."),
        }, rel=H.FRONTEND)


class TestEngineerStepTest(WeakenedCase):
    def test_step_6_still_opens_by_asking_for_the_whole_suite_and_both_results(self):
        """AC-9"""
        self.assertRefused(step_6_opens_with_the_whole_suite, {
            "the whole suite out of the title": lambda t: swap(t, "Run what you wrote, then the whole suite.",
                                                               "Run what you wrote."),
            "one result reported": lambda t: swap(t, "Report both results.", "Report what you wrote."),
        }, rel=H.TESTER)


class LongOutputTest(unittest.TestCase):
    """Each agent's exit-code line with a stand-in that prints 100 lines, the even ones on stderr."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="long-exit-line-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        Path(self.tmp, "stand-in.sh").write_text(
            'i=0\nwhile [ $i -lt 100 ]; do\n  i=$((i+1))\n'
            '  if [ $((i % 2)) -eq 0 ]; then echo "line $i" >&2; else echo "line $i"; fi\n'
            'done\nexit "$1"\n', encoding="utf-8")

    def test_over_40_lines_the_last_40_and_the_commands_own_code_are_printed(self):
        """AC-9"""
        for rel, start, end, word in H.EXIT_LINES:
            line = H.exit_line(H.read(rel), start, end)
            self.assertIsNotNone(line, "%s: not exactly one exit-code line" % rel)
            for name, argv in SHELLS:
                for status in (3, 0):
                    with self.subTest(file=rel, shell=name, status=status):
                        command = line.replace("<%s command>" % word, "sh ./stand-in.sh %d" % status)
                        self.assertNotEqual(command, line, "no placeholder in " + line)
                        out = subprocess.run(argv + [command], cwd=self.tmp, capture_output=True, text=True,
                                             timeout=30, env={"PATH": os.environ["PATH"], "HOME": self.tmp})
                        self.assertEqual(out.stdout.splitlines(),
                                         ["line %d" % n for n in range(61, 101)] + ["%s exit=%d" % (word, status)])
                        self.assertEqual(out.stderr, "")


if __name__ == "__main__":
    unittest.main()
