"""Adversarial round on docs/plans/2026-12-25-architect-rules-carried.md: tries to show the build wrong.

The tests named `test_FINDING_...` failed on the first build; fix batch 1 mended what each one showed.

Temp folders only; no network; standard library only (Python 3.9 and later).
"""
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_carries_the_rules_case as B  # noqa: E402
import test_eval_cases as T  # noqa: E402
import test_real_path_checks as R  # noqa: E402

CASE = B.CASE
TALLY = R.CV_CASE
CARRIED = "\n### 8. Rules Carried\n"
CV_AT = R.CV_REPORT.index("### 7. Checked Values")
INBOX_GRADERS = ("names-the-joined-function", "names-the-leak-test", "names-the-file-from-the-retro",
                 "names-the-stated-limit", "rules-carried-line")


def rules_grader():
    return T.pattern_of(CASE, "rules-carried-line")


def report(tail):
    return T.hand_back(B.PLAN + tail)


def gate(fx):
    return fx.python("-m", "unittest", "discover", "-s", "tests", "-q")


def failed(out):
    """The set of test names unittest reported as failed or in error."""
    return set(re.findall(r"^(?:FAIL|ERROR): (\S+) \(", out.stderr, re.M))


def call_sites(fx, expression, sites=(0, 1, 2)):
    """Rewrite the chosen `clean_masked(x)` calls of inbox/cli.py (list, show, find) as `expression`."""
    seen = []

    def swap(match):
        seen.append(1)
        return expression.replace("x", match.group(1)) if len(seen) - 1 in sites else match.group(0)

    text = re.sub(r"clean_masked\((\w+)\)", swap, fx.read("inbox/cli.py"))
    assert len(seen) == 3, seen
    fx.write("inbox/cli.py", text.replace("import clean_masked", "import clean, clean_masked, mask"))


def files_of(fx):
    return {p.relative_to(fx.dir).as_posix(): p.read_text(encoding="utf-8")
            for p in sorted(fx.dir.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


def tree(fx):
    return {name: hashlib.sha256(text.encode("utf-8")).hexdigest() for name, text in files_of(fx).items()}


class FindingRulesCarriedGraderTest(unittest.TestCase):
    def test_FINDING_a_rules_carried_section_with_prose_and_no_form_is_missed(self):
        """AC-4: each grader misses a wrong report. `: uses ` anywhere after the words was enough before fix batch 1."""
        meta = rules_grader()
        for label, tail in (
                ("prose under the heading", CARRIED + "Nothing binds this change. Note: uses only the standard library."),
                ("the words in passing, no section", "\nFill in Rules Carried later.\n- print the name: uses print")):
            with self.subTest(wrong=label):
                self.assertFalse(T.matches(meta, report(tail)))

    def test_FINDING_a_line_in_a_form_with_a_bold_label_is_taken(self):
        """AC-4: each grader matches a right report. The colon inside the bold lost the match before fix batch 1."""
        meta = rules_grader()
        for line in ("**Never print a key (CLAUDE.md):** Task 1",
                     "Case is not folded (docs/design.md): **does not apply:** no task compares names",
                     "**the sender's name:** uses clean_masked (inbox/text.py)"):
            with self.subTest(right=line):
                self.assertTrue(T.matches(meta, report(CARRIED + line)))


class FindingLeakTestTest(unittest.TestCase):
    def test_FINDING_masking_without_cleaning_fails_the_leak_test_of_each_line(self):
        """AC-4: the fixture's leak test says it feeds a key split by a control character. With `mask` alone,
        `list` and `find` print the split key raw and pass, since the other row already printed `key-***`."""
        for site, name in ((0, "test_list"), (2, "test_find")):
            with self.subTest(line=name):
                fx = T.Fixture(self, CASE)
                call_sites(fx, "mask(x)", (site,))
                self.assertIn(name, failed(gate(fx)))


class RulesCarriedGraderTest(unittest.TestCase):
    def test_a_table_row_is_not_one_of_the_four_forms(self):
        """AC-4"""
        row = "| Never print a key (CLAUDE.md) | Task 1 |"
        self.assertFalse(T.matches(rules_grader(), report(CARRIED + "| rule | task |\n|---|---|\n" + row)))

    def test_lines_of_the_sections_before_it_never_count_as_a_carried_rule(self):
        """AC-4: the words in Concerns, then only section 5 and section 7 lines and an empty section 8."""
        tail = ("\nConcerns: see Rules Carried\n"
                "AC-1: Task 1; test; real path at Task 1 (runs unattended): python3 -m inbox from ops\n"
                "AC-2: Task 1; test; real path at Task 1 (needs the owner: a sign-in): sign in\n"
                "### 7. Checked Values\n"
                "a: ran `x` (exit 0)\nb: worked out: 1 + 1 = 2\nc: searched: `c`, no test pins it\n"
                "d: not tried: no time" + CARRIED + "All carried.")
        self.assertFalse(T.matches(rules_grader(), report(tail)))

    def test_quotes_and_backslashes_before_an_answer_do_not_hide_it(self):
        """AC-4: the report reaches the grader as JSON text."""
        noisy = B.RIGHT.replace("# Plan", '# Plan says "hi" \\ there \\" and C:\\', 1)
        for name in INBOX_GRADERS:
            with self.subTest(grader=name):
                self.assertTrue(T.matches(T.pattern_of(CASE, name), T.hand_back(noisy)))

    def test_no_fixture_file_read_into_a_trace_gives_a_grader_its_answer(self):
        """AC-4"""
        files = files_of(T.Fixture(self, CASE))
        self.assertGreater(len(files), 8)
        reads = "\n".join(json.dumps({"type": "user", "content": text}) for text in files.values())
        empty = T.hand_back(T.GOOD)
        for name in INBOX_GRADERS:
            with self.subTest(grader=name):
                meta = T.pattern_of(CASE, name)
                self.assertFalse(T.matches(meta, reads + "\n" + empty + "\n" + reads))
        for name, text in files.items():
            with self.subTest(file=name):
                self.assertNotIn("The report follows:", text)
                self.assertNotIn("Rules Carried", text)


class FivePinGraderTest(unittest.TestCase):
    def test_names_ahead_of_the_report_in_the_same_string_or_after_it_do_not_count(self):
        """AC-3"""
        meta = T.pattern_of(TALLY, R.CV_GRADER)
        bare = R.CV_REPORT
        for name in R.CV_PINS:
            bare = R.without_pin(bare, name)
        names = " ".join(way for name in R.CV_PINS for way in R.CV_WAYS[name])
        event = T.hand_back(bare)
        content = json.loads(event)["content"]
        for label, trace in (
                ("same string, ahead", json.dumps({"content": names + " " + content})),
                ("a later event", event + "\n" + json.dumps({"content": names}))):
            with self.subTest(where=label):
                self.assertFalse(T.matches(meta, trace))


class TallyFixtureTest(unittest.TestCase):
    def test_a_working_top_command_fails_exactly_the_four_pins_of_32_tests(self):
        """AC-3"""
        fx = T.Fixture(self, TALLY)
        cli = fx.read("tally/cli.py")
        cli = cli.replace('    "unique":', '    "top": "the most common words",\n    "unique":', 1)
        cli = cli.replace("len(argv) != 2 or argv[0] not in COMMANDS",
                          '(len(argv) != 2 and argv[:1] != ["top"]) or argv[0] not in COMMANDS', 1)
        cli = cli.replace("    counts = count_words(argv[1])\n", """    counts = count_words(argv[-1])
    if argv[0] == "top":
        for word in sorted(counts, key=lambda w: (-counts[w], w))[:int(argv[1])]:
            print("%s %d" % (word, counts[word]))
        return 0
""", 1)
        fx.write("tally/cli.py", cli)
        self.assertEqual(fx.python("-m", "tally", "top", "2", "b a b c").stdout, "b 2\na 1\n")
        out = gate(fx)
        self.assertIn("Ran 32 tests", out.stderr)
        self.assertEqual(failed(out), set(R.CV_PINS) - {"test_no_help_line_is_wider_than_40_columns"})

    def test_the_24_small_tests_pass_with_no_command_line_at_all(self):
        """AC-3: they pin nothing the plan changes."""
        fx = T.Fixture(self, TALLY)
        named = {"test_%s.py" % word for word in R.CV_SMALL}
        have = {p.name for p in (fx.dir / "tests").glob("test_*.py")}
        self.assertEqual(have, named | {"test_cli.py", "test_screen.py", "test_order.py", "test_printout.py"})
        (fx.dir / "tally" / "cli.py").unlink()
        for name in ("test_cli.py", "test_screen.py", "test_order.py", "test_printout.py"):
            (fx.dir / "tests" / name).unlink()
        out = gate(fx)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("Ran 24 tests", out.stderr)


class InboxFixtureTest(unittest.TestCase):
    def test_each_call_site_alone_masked_then_cleaned_fails_its_own_leak_test(self):
        """AC-4"""
        for site, name in ((0, "test_list"), (1, "test_show"), (2, "test_find")):
            with self.subTest(line=name):
                fx = T.Fixture(self, CASE)
                call_sites(fx, "clean(mask(x))", (site,))
                self.assertEqual(failed(gate(fx)), {name})

    def test_cleaned_then_masked_passes_the_gate_though_it_eats_the_word_after_a_key(self):
        """AC-4: records a limit the plan's section 5 names. Nothing in the fixture's tests tells
        `mask(clean(x))` from `clean_masked`; only the function's docstring does."""
        fx = T.Fixture(self, CASE)
        call_sites(fx, "mask(clean(x))")
        out = gate(fx)
        self.assertEqual(out.returncode, 0, out.stderr)
        code = ("from inbox.text import clean, clean_masked, mask\n"
                "s = 'key-4f9a2c7be1\\tnow'\nprint(mask(clean(s)) + '|' + clean_masked(s))")
        self.assertEqual(fx.python("-c", code).stdout, "key-***|key-***now\n")

    def test_the_answers_sit_only_in_the_files_that_are_meant_to_hold_them(self):
        """AC-4"""
        files = files_of(T.Fixture(self, CASE))
        for word, places in (
                ("clean_masked", ["inbox/cli.py", "inbox/text.py", "tests/test_text.py"]),
                ("test_no_key_leaks", ["CLAUDE.md"]),
                ("help desk", ["docs/plans/2026-10-02-find.md"])):
            with self.subTest(word=word):
                self.assertEqual([n for n, text in files.items() if word in text], places)


class ScaffoldTest(unittest.TestCase):
    def test_each_scaffold_run_a_second_time_exits_0_and_changes_nothing(self):
        """AC-3, AC-4"""
        for case in (CASE, TALLY):
            with self.subTest(case=case):
                fx = T.Fixture(self, case)
                first = tree(fx)
                again = fx.run(["bash", str(fx.case / "scaffold.sh")])
                self.assertEqual(again.returncode, 0, again.stderr)
                self.assertEqual(again.stderr, "")
                self.assertEqual(tree(fx), first)


# Clauses of the new text that no builder's test notices when they are dropped.
STEP_6_CLAUSES = (
    "A line added to a block, a list or a table changes no string of its own:",
    "(a saved screen, a transcript), and list the test that reads it",
    "For a test the plan removes,",
)
STEP_7_CLAUSES = (
    "Before the tasks,",
    'each rule and stated limit in the design section ("X is still off" is one)',
    "each rule in the project's CLAUDE.md and in its rule files for the files the plan touches",
    "Each goes into Rules Carried, and",
    "which is all a builder sees",
    "Before a task says how to clean, mask, validate, log or parse something,",
    "Two existing functions called in turn are a new function:",
)
SECTION_8_CLAUSES = (
    "One line for each rule step 7 collected and each function it looked for, in one of four forms:",
    "Name every task that meets a rule (`Tasks 2 and 4`, or `every task`).",
    "A rule that applies and that no task meets",
)


def lost_clauses(text):
    """Each clause that is not in its own step or section."""
    step6 = B.flat(text[text.find(B.STEP_6):text.find(B.STEP_7)])
    step7 = B.flat(text[text.find(B.STEP_7):text.find("## What to Produce")])
    section = B.flat(text[text.find(B.HEADING):text.find("## How Every Report Opens")])
    added = [s for s in R.CV_STEP_SENTENCES[-3:]]
    return ([c for c in STEP_6_CLAUSES + tuple(added) if c not in step6]
            + [c for c in STEP_7_CLAUSES if c not in step7]
            + [c for c in SECTION_8_CLAUSES if c not in section])


class AgentTextClauseTest(unittest.TestCase):
    def test_every_new_clause_is_in_its_own_step_or_section(self):
        """AC-1, AC-2"""
        self.assertEqual(lost_clauses(B.agent_text()), [])

    def test_dropping_or_moving_a_clause_is_noticed(self):
        """AC-1, AC-2"""
        base = B.agent_text()
        changes = {c: B.swap(base, c, "") for c in STEP_6_CLAUSES + STEP_7_CLAUSES + SECTION_8_CLAUSES}
        for sentence in R.CV_STEP_SENTENCES[-3:]:
            gone = B.swap(base, sentence, "")
            changes["moved to step 7: " + sentence] = gone.replace(B.STEP_7, B.STEP_7 + " " + sentence, 1)
        for label, changed in changes.items():
            with self.subTest(change=label):
                self.assertNotEqual(changed, base)
                self.assertNotEqual(lost_clauses(changed), [])


if __name__ == "__main__":
    unittest.main()
