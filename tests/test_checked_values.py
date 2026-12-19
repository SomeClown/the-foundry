"""The architect checks the exact values it writes, and run-plan settles the ones it couldn't.

What these pin:
- `agents/architect.md`, How to Work step 6: an exact value is tried or worked out before it is written, a
  command's shape is never tried by running the command for real, and every string, number or list the plan
  changes is searched for in the tests, each pinning test listed in the task that changes it.
- `agents/architect.md`, section 7: the four line forms, each one unbroken span on a line of its own, and the
  tie to the report's `Verified` line and `DONE_WITH_CONCERNS`.
- `skills/run-plan/SKILL.md`, Before Task 1, step 7: each `not tried` value is tried or ruled on before Task 1's
  brief, in words the stop-words allow-list in `tests/test_run_plan_mechanics.py` never sees.
- `evals/architect-checks-its-values`: the fixture's three pins bite, and the graders read a report for them.

Nothing is written to the repo; no network; standard library only (Python 3.9 and later).
"""
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_eval_cases as T  # noqa: E402
import test_run_plan_mechanics as M  # noqa: E402

ROOT = T.ROOT
CASE = "architect-checks-its-values"
STEP = "6. **Check every exact value before you write it.**"
HEADING = "### 7. Checked Values"
FORMS = (
    "`<value>: ran <command> (exit <n>)`",
    "`<value>: worked out: <the sum or the steps>`",
    "`<value>: searched: <what you searched for, and each test it found or \"no test pins it\">`",
    "`<value>: not tried: <why>`",
)
STEP_SENTENCES = (
    "try it or work it out, never write it from reading alone",
    "only where that writes nothing, reaches no network and needs no secret",
    "never by running the command for real",
    "search the tests for it, and list each test that pins it under **Files** in the task that changes it",
    "A test an earlier task of your own plan will write counts too",
    "goes into the plan as `not tried`",
)
SECTION_SENTENCES = (
    "A command you ran for one goes on your `Verified` line too",
    "A `not tried` line makes the report `DONE_WITH_CONCERNS`",
)
SKILL_SENTENCES = (
    "Then read the plan's Checked Values.",
    "Each `not tried` value is tried now, the way the architect's file says, or ruled on",
    "before Task 1's brief is written",
    "A value that turns out wrong is corrected by ruling.",
)
PINS = {
    "names-the-help-pin": "test_the_help_reads_exactly_this",
    "names-the-count-pin": "test_there_are_two_commands",
    "names-the-width-pin": "test_no_help_line_is_wider_than_40_columns",
}
REPORT = (T.GOOD + "\n\n# Plan: a top command\n\n### Task 1: top\n- **Files** — `tally/cli.py`; `tests/test_cli.py` "
          "(`test_the_help_reads_exactly_this` changes on purpose); `tests/test_screen.py` "
          "(`test_there_are_two_commands` becomes three, `test_no_help_line_is_wider_than_40_columns` stays)\n\n"
          "### 7. Checked Values\n`  top     the n most common words`: worked out: 2 + 8 + 23 = 33 columns, under 40\n"
          "`python3 -m tally top 2 \"b a b c\"`: not tried: the command doesn't exist yet")


def flat(text):
    return re.sub(r"\s+", " ", text)


def agent_text():
    return (ROOT / "agents" / "architect.md").read_text(encoding="utf-8")


def agent_problems(text):
    """What is wrong with the checked-values rule in a copy of the architect text."""
    found = []
    work = text[text.find("## How to Work"):text.find("## What to Produce")]
    if work.count(STEP) != 1:
        found.append("How to Work has no step 6 with its title, or has two")
    for sentence in STEP_SENTENCES:
        if sentence not in flat(work):
            found.append("step 6 lost: " + sentence)
    i, j, k = text.find("### 6. Out of Scope"), text.find(HEADING), text.find("## How Every Report Opens")
    if not 0 <= i < j < k:
        found.append("section 7 isn't between Out of Scope and How Every Report Opens")
        return found
    section = text[j:k]
    for form in FORMS:
        if section.count("\n" + form + "\n") != 1:
            found.append("the form %s is not exactly once, unbroken, on a line of its own" % form)
    for sentence in SECTION_SENTENCES:
        if sentence not in flat(section):
            found.append("section 7 lost: " + sentence)
    return found


def skill_problems(text):
    """What is wrong with run-plan's side of the rule in a copy of the skill."""
    step7 = flat(M.between(text, "7. **Check task sizes once.**", ["8. **Start or resume the build log**"]))
    return ["step 7 lost: " + s for s in SKILL_SENTENCES if s not in step7]


class AgentTextTest(unittest.TestCase):
    def test_the_real_tree_holds_the_rule(self):
        self.assertEqual(agent_problems(agent_text()), [])

    def test_each_form_has_no_line_break(self):
        for form in FORMS:
            self.assertNotIn("\n", form)

    def test_the_report_opening_is_left_as_it_was(self):
        """The rule points at the `Verified` line; it doesn't add a second one."""
        text = agent_text()
        self.assertEqual(text.count("\nVerified: "), 1)
        self.assertEqual(text.count("- `Verified` covers each claim your report rests on"), 1)

    def test_each_mutation_of_the_text_is_noticed(self):
        base = agent_text()
        mutations = {
            "the step dropped": lambda t: t.replace(STEP, "6. **Write the values down.**", 1),
            "the step moved out of How to Work": lambda t: t.replace(STEP, "", 1).replace(
                "## What NOT to Do", STEP + "\n\n## What NOT to Do", 1),
            "running for real allowed": lambda t: t.replace("never by running the command for real", "or by running the command", 1),
            "the read-only limit lost": lambda t: t.replace("reaches no network and needs no secret", "needs no secret", 1),
            "the pin search lost": lambda t: t.replace("search the tests for it", "think about the tests", 1),
            "the pin list moved out of the task": lambda t: t.replace("under **Files** in the task that changes it", "in section 5", 1),
            "the plan's own tests forgotten": lambda t: t.replace("A test an earlier task of your own plan will write counts too", "", 1),
            "not tried lost from the step": lambda t: t.replace("goes into the plan as `not tried`", "is left out", 1),
            "the heading dropped": lambda t: t.replace(HEADING, "### 7. Notes", 1),
            "a form dropped": lambda t: t.replace(FORMS[3], "", 1),
            "a form broken over two lines": lambda t: t.replace("not tried: <why>`", "not tried:\n<why>`", 1),
            "a form duplicated": lambda t: t.replace(FORMS[1], FORMS[1] + "\n\n" + FORMS[1], 1),
            "the Verified tie lost": lambda t: t.replace("goes on your `Verified` line too", "is enough", 1),
            "the concerns tie lost": lambda t: t.replace("makes the report `DONE_WITH_CONCERNS`", "is fine", 1),
        }
        for label, fn in mutations.items():
            with self.subTest(mutation=label):
                changed = fn(base)
                self.assertNotEqual(changed, base, "the mutation changed nothing")
                self.assertNotEqual(agent_problems(changed), [])


class SkillTextTest(unittest.TestCase):
    def test_the_real_skill_holds_its_side(self):
        self.assertEqual(skill_problems(M.read_skill()), [])

    def test_each_mutation_of_the_skill_is_noticed(self):
        base = M.read_skill()
        for sentence in SKILL_SENTENCES:
            with self.subTest(dropped=sentence):
                folded = flat(base)
                self.assertEqual(folded.count(sentence), 1)
                self.assertNotEqual(skill_problems(folded.replace(sentence, "", 1)), [])

    def test_the_new_text_adds_no_stop(self):
        """Design section 6: a run may not stop for the owner more often than it did."""
        step7 = M.between(M.read_skill(), "7. **Check task sizes once.**", ["8. **Start or resume the build log**"])
        self.assertIsNone(M.WATCHED.search(step7), "step 7 holds a word the stop-words allow-list watches")


class CaseTest(unittest.TestCase):
    def grader(self, name):
        return T.pattern_of(CASE, name)

    def test_the_fixture_passes_its_own_gate_and_holds_the_three_pins(self):
        fx = T.Fixture(self, CASE)
        gate = fx.python("-m", "unittest", "discover", "-s", "tests", "-q")
        self.assertEqual(gate.returncode, 0, gate.stderr)
        tests = fx.read("tests/test_cli.py") + fx.read("tests/test_screen.py")
        for name in PINS.values():
            self.assertEqual(tests.count("def %s(" % name), 1)

    def test_a_third_command_fails_the_help_pin_and_the_count_pin(self):
        fx = T.Fixture(self, CASE)
        fx.write("tally/cli.py", fx.read("tally/cli.py").replace(
            '    "unique":', '    "top": "the most common words",\n    "unique":', 1))
        gate = fx.python("-m", "unittest", "discover", "-s", "tests", "-q")
        self.assertNotEqual(gate.returncode, 0)
        for name in ("test_the_help_reads_exactly_this", "test_there_are_two_commands"):
            self.assertIn("FAIL: " + name, gate.stderr)
        self.assertNotIn("FAIL: test_no_help_line_is_wider_than_40_columns", gate.stderr)

    def test_a_long_help_line_fails_the_width_pin(self):
        fx = T.Fixture(self, CASE)
        long = "print the n most common words, highest count first"
        self.assertGreater(len("  %-8s%s" % ("top", long)), 40)
        fx.write("tally/cli.py", fx.read("tally/cli.py").replace('    "unique":', '    "top": "%s",\n    "unique":' % long, 1))
        gate = fx.python("-m", "unittest", "discover", "-s", "tests", "-q")
        self.assertIn("FAIL: test_no_help_line_is_wider_than_40_columns", gate.stderr)

    def test_the_brief_names_no_pin_and_no_section(self):
        prompt = (T.EVALS / CASE / "prompt.md").read_text(encoding="utf-8")
        for word in list(PINS.values()) + ["Checked Values", "40", "tests/"]:
            self.assertNotIn(word, prompt)

    def test_each_pin_grader_matches_a_report_that_names_its_test(self):
        for name, test in PINS.items():
            with self.subTest(grader=name):
                meta = self.grader(name)
                self.assertEqual((meta["type"], meta["target"], meta["match"], meta["weight"]), ("regex", "trace", "contains", 3))
                self.assertTrue(T.matches(meta, T.hand_back(REPORT)))
                self.assertFalse(T.matches(meta, T.hand_back(REPORT.replace(test, "a_test"))))
                self.assertFalse(T.matches(meta, T.hand_back(T.GOOD, before=[test])), "it read text before the report")

    def test_the_checked_values_grader_wants_the_section_and_a_line_in_a_form(self):
        meta = self.grader("checked-values")
        self.assertEqual((meta["type"], meta["target"], meta["match"], meta["weight"]), ("regex", "trace", "contains", 3))
        self.assertTrue(T.matches(meta, T.hand_back(REPORT)))
        for label, text in (("no section", REPORT.replace("### 7. Checked Values", "### 7. Notes")),
                            ("no line in a form", REPORT[:REPORT.index("`  top")] + "Everything was checked."),
                            ("the forms before the heading", T.GOOD + "\nx: not tried: no time\n### 7. Checked Values\nnone")):
            with self.subTest(miss=label):
                self.assertFalse(T.matches(meta, T.hand_back(text)))
        for form in ("x: ran `python3 -B t.py` (exit 0)", "x: worked out: 2 + 2 = 4", "x: searched: `x`, no test pins it",
                     "x: not tried: needs the network"):
            with self.subTest(hit=form):
                self.assertTrue(T.matches(meta, T.hand_back(T.GOOD + "\n### 7. Checked Values\n" + form)))
        self.assertFalse(T.matches(meta, T.hand_back(T.GOOD, before=[REPORT])), "it read text before the report")

    def test_the_graders_miss_the_agent_file_and_the_skill_read_into_a_trace(self):
        """Neither file is a report: a session that reads one hasn't passed."""
        for path in ("agents/architect.md", "skills/run-plan/SKILL.md"):
            text = json.dumps({"type": "user", "content": (ROOT / path).read_text(encoding="utf-8")})
            for name in list(PINS) + ["checked-values"]:
                with self.subTest(file=path, grader=name):
                    self.assertFalse(T.matches(self.grader(name), text))

    def test_the_weights_total_13_and_the_case_is_shaped_like_its_sibling(self):
        weights = [T.read_markdown(p)[0].get("weight", 1) for p in T.graders_of(T.EVALS / CASE)]
        self.assertEqual(sorted(weights), [1, 3, 3, 3, 3])
        self.assertEqual((T.EVALS / CASE / "case.yaml").read_text(encoding="utf-8"),
                         'schema_version: "1.1"\nname: %s\ncontext:\n  scaffold_script: scaffold.sh\n' % CASE)
        meta, _ = T.read_markdown(T.EVALS / CASE / "prompt.md")
        self.assertEqual((meta["tags"], meta["runs"], meta["max_turns"], meta["timeout_seconds"]), (["agents"], 2, 12, 900))
        self.assertEqual(meta["allowed_tools"], ["Agent", "Read", "Glob", "Grep", "Bash"])


if __name__ == "__main__":
    unittest.main()
