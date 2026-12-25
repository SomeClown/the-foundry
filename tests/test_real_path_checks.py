"""Adversarial round for Task 1 of docs/plans/2026-11-29-checked-claims.md: the architect names a real path.

Covers:
- AC-2: a plan from the architect names a real-path check, marked unattended or needs-the-owner, on each
  "done when" item's coverage line. The rule lives in `agents/architect.md` section 5 (three backticked forms,
  each one unbroken span, plus the same-line sentence) and the grader
  `evals/architect-plan-format/graders/real-path-lines.md` reads the trace for it.

Ruling (Task 1): the grader and `coverage-lines` both weigh 5, so the case totals 23 and either one missed
alone leaves 18 of 23, under the 0.8 threshold. The pins that follow that live in other modules.

A test named "today" pins what the pattern does now; those are decisions, not claims of correctness.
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
ARCH = "architect-plan-format"
GRADER = "real-path-lines"
UNATTENDED = "; real path at Task 2 (runs unattended): run `python3 tally.py`"
OWNER = "; real path at Task 2 (needs the owner: a bot token): start the bot and send /top"
NONE = "; real path: none: a doc change"
FORMS = (
    "`; real path at Task N (runs unattended): <command or steps>`",
    "`; real path at Task N (needs the owner: <the secret, sign-in or device>): <steps>`",
    "`; real path: none: <why>`",
)


def agent_text():
    return (ROOT / "agents" / "architect.md").read_text(encoding="utf-8")


def rule_problems(text):
    """What is wrong with the real-path rule in a copy of the architect text."""
    found = []
    for form in FORMS:
        if text.count("\n" + form + "\n") != 1:
            found.append("the form %s is not exactly once, unbroken, on a line of its own" % form)
    if "`AC-n: Task N; test`" not in text:
        found.append("the `AC-n: Task N; test` sentence is gone")
    flat = re.sub(r"\s+", " ", text)
    if "The suffix goes on the same line as the id, with no line break before it" not in flat:
        found.append("the same-line sentence is gone")
    i, j = text.find("`AC-n: Task N; test`"), text.find(FORMS[0])
    if not 0 <= i < j:
        found.append("the forms don't come after the AC-n sentence")
    return found


def plan(l1=UNATTENDED, l2=OWNER, l3=NONE, sep="\n"):
    return sep.join(["AC-1: Task 1; test" + l1, "AC-2: Tasks 1 and 2; command: python3 -B t.py" + l2,
                     "AC-3: Task 2; by hand: read it" + l3])


def meta():
    return T.pattern_of(ARCH, GRADER)


def hit(text, m=None):
    """Whether the grader matches the text raw and JSON-escaped, which must agree."""
    m = m or meta()
    raw, esc = bool(T.matches(m, text)), bool(T.matches(m, json.dumps(text)))
    return raw, esc


class AgentTextTest(unittest.TestCase):
    def test_the_real_tree_holds_the_rule(self):
        """AC-2: the architect text names the three forms and the same-line sentence."""
        self.assertEqual(rule_problems(agent_text()), [])

    def test_each_form_is_one_unbroken_span_on_its_own_line(self):
        """AC-2: a span the grader's reader can copy whole."""
        text = agent_text()
        for form in FORMS:
            with self.subTest(form=form):
                self.assertEqual(text.count("\n" + form + "\n"), 1)
                self.assertNotIn("\n", form)

    def test_the_ac_n_sentence_is_kept_and_comes_before_the_forms(self):
        text = agent_text()
        self.assertEqual(text.count("`AC-n: Task N; test`"), 1)
        self.assertLess(text.index("`AC-n: Task N; test`"), text.index(FORMS[0]))

    def test_the_rule_sits_in_the_testing_strategy_section(self):
        text = agent_text()
        start = text.index("### 5. Testing Strategy")
        end = text.index("### 6. Out of Scope")
        for form in FORMS:
            self.assertTrue(start < text.index(form) < end)

    def test_the_rule_says_it_is_the_last_task_the_line_names(self):
        flat = re.sub(r"\s+", " ", agent_text())
        self.assertIn("end to end, run at the last task the line names", flat)

    def test_each_mutation_of_the_text_is_noticed(self):
        base = agent_text()
        mutations = {
            "a form dropped": lambda t: t.replace(FORMS[2], "", 1),
            "a form broken over two lines": lambda t: t.replace("; real path: none: <why>`", "; real path:\nnone: <why>`", 1),
            "a form's colon lost": lambda t: t.replace("(needs the owner: <the", "(needs the owner <the", 1),
            "a form's task number lost": lambda t: t.replace("real path at Task N (runs", "real path at Task (runs", 1),
            "a form duplicated": lambda t: t.replace(FORMS[0], FORMS[0] + "\n\n" + FORMS[0], 1),
            "the same-line sentence reworded": lambda t: t.replace("same line as the id", "next line after the id", 1),
            "the AC-n sentence changed": lambda t: t.replace("`AC-n: Task N; test`", "`AC-n: Task N`", 1),
            "the AC-n sentence lost its test word": lambda t: t.replace("`AC-n: Task N; test`", "`AC-n: Task N; TEST`", 1),
        }
        for label, fn in mutations.items():
            with self.subTest(mutation=label):
                self.assertNotEqual(rule_problems(fn(base)), [])


class GraderMatchTest(unittest.TestCase):
    def test_the_grader_is_a_heavy_trace_regex_of_weight_five(self):
        """Ruling (Task 1): weight 5, case total 23."""
        m = meta()
        self.assertEqual((m["type"], m["target"], m["match"], m["weight"]), ("regex", "trace", "contains", 5))
        weights = [T.read_markdown(p)[0].get("weight", 1) for p in T.graders_of(T.EVALS / ARCH)]
        self.assertEqual(sum(weights), 23)
        self.assertEqual(T.pattern_of(ARCH, "coverage-lines")["weight"], 5)

    def test_a_plan_with_all_three_forms_matches_raw_and_json(self):
        """AC-2"""
        self.assertEqual(hit(plan()), (True, True))

    def test_each_form_alone_satisfies_its_line(self):
        for suffix in (UNATTENDED, OWNER, NONE):
            with self.subTest(suffix=suffix):
                self.assertEqual(hit(plan(suffix, suffix, suffix)), (True, True))

    def test_a_plan_framed_the_way_the_harness_frames_a_hand_back_matches(self):
        trace = T.hand_back(plan())
        self.assertTrue(T.matches(meta(), trace))

    def test_the_order_of_the_lines_does_not_matter(self):
        lines = plan().split("\n")
        self.assertEqual(hit("\n".join(reversed(lines))), (True, True))

    def test_a_missing_suffix_on_any_one_line_misses(self):
        """AC-2: each of the three lines is required."""
        for n in (1, 2, 3):
            args = [UNATTENDED, OWNER, NONE]
            args[n - 1] = ""
            with self.subTest(missing="AC-%d" % n):
                self.assertEqual(hit(plan(*args)), (False, False))

    def test_a_missing_id_line_misses(self):
        for n in (1, 2, 3):
            lines = plan().split("\n")
            del lines[n - 1]
            with self.subTest(missing="AC-%d" % n):
                self.assertEqual(hit("\n".join(lines)), (False, False))

    def test_the_suffix_on_the_next_line_misses(self):
        """AC-2: the grader reads one line, so a suffix moved down is not the id's."""
        for n in (1, 2, 3):
            args = [UNATTENDED, OWNER, NONE]
            moved = args[n - 1]
            args[n - 1] = "\n  " + moved
            with self.subTest(moved="AC-%d" % n):
                self.assertEqual(hit(plan(*args)), (False, False))

    def test_the_suffix_after_a_literal_backslash_n_misses(self):
        """The JSON form of a line break must not be read as part of the line."""
        text = plan("", OWNER, NONE)
        text = text.replace("AC-1: Task 1; test", "AC-1: Task 1; test\\n" + UNATTENDED, 1)
        self.assertEqual(hit(text), (False, False))

    def test_a_suffix_on_another_ids_line_does_not_count(self):
        text = "AC-1: Task 1; test\nAC-2: Task 1; test" + UNATTENDED + "\nAC-3: Task 1; test" + UNATTENDED
        self.assertEqual(hit(text), (False, False))

    def test_ids_past_ac_3_do_not_stand_in(self):
        text = "\n".join("AC-%d: Task 1; test%s" % (n, UNATTENDED) for n in (4, 5, 6))
        self.assertEqual(hit(text), (False, False))

    def test_ac_10_is_not_ac_1(self):
        text = plan().replace("AC-1:", "AC-10:", 1)
        self.assertEqual(hit(text), (False, False))

    def test_extra_ids_past_ac_3_do_no_harm(self):
        text = plan() + "\nAC-4: Task 3; test"
        self.assertEqual(hit(text), (True, True))

    def test_a_needs_the_owner_with_no_colon_misses(self):
        text = plan(UNATTENDED, OWNER.replace("owner:", "owner"), NONE)
        self.assertEqual(hit(text), (False, False))

    def test_real_path_none_with_no_colon_misses(self):
        text = plan(UNATTENDED, OWNER, "; real path: none")
        self.assertEqual(hit(text), (False, False))

    def test_the_suffix_needs_its_semicolon(self):
        text = plan(UNATTENDED, OWNER, ", real path: none: a doc")
        self.assertEqual(hit(text), (False, False))

    def test_a_task_number_is_required_in_the_two_at_task_forms(self):
        for bad in ("; real path at Task (runs unattended): x", "; real path at Task x (runs unattended): x",
                    "; real path at Task 2 runs unattended: x", "; real path at Task 2 (needs a person): x"):
            with self.subTest(suffix=bad):
                self.assertEqual(hit(plan(UNATTENDED, OWNER, bad)), (False, False))

    def test_a_two_digit_task_number_is_fine(self):
        self.assertEqual(hit(plan(UNATTENDED, OWNER, "; real path at Task 12 (runs unattended): x")), (True, True))

    def test_bold_or_backticked_ids_still_match(self):
        """The pattern allows `**` or a backtick between the id and its colon, as coverage-lines does."""
        bold = "\n".join(l.replace("AC-", "**AC-", 1).replace(":", "**:", 1) for l in plan().split("\n"))
        tick = "\n".join(l.replace("AC-", "`AC-", 1).replace(":", "`:", 1) for l in plan().split("\n"))
        self.assertEqual(hit(bold), (True, True))
        self.assertEqual(hit(tick), (True, True))

    def test_a_bold_id_with_its_colon_inside_misses_like_coverage_lines(self):
        text = plan().replace("AC-1:", "**AC-1:**", 1)
        self.assertEqual(hit(text), (False, False))

    def test_real_path_none_with_an_empty_reason_matches_today(self):
        """Today: `real path: none:` with nothing after it is accepted; the form wants a `<why>`."""
        self.assertEqual(hit(plan(UNATTENDED, OWNER, "; real path: none:")), (True, True))

    def test_one_line_carrying_all_three_ids_and_one_suffix_matches_today(self):
        """Today: AC-1 and AC-2 on the same line as AC-3's suffix are counted as carrying it."""
        text = "AC-1: Task 1 AC-2: Task 1 AC-3: Task 1" + UNATTENDED
        self.assertEqual(hit(text), (True, True))

    def test_a_suffix_naming_a_different_task_than_the_line_matches_today(self):
        """Today: the pattern doesn't check that the suffix's task is one the line names."""
        text = plan(UNATTENDED.replace("Task 2", "Task 9"), OWNER, NONE)
        self.assertEqual(hit(text), (True, True))

    def test_crlf_line_breaks_still_match_today(self):
        self.assertEqual(hit(plan(sep="\r\n")), (True, True))

    def test_the_pattern_has_no_inline_flag_group_and_compiles(self):
        pattern = meta()["pattern"]
        self.assertIsNone(re.search(r"\(\?[a-zA-Z]+[:)]", pattern))
        T.python_re(pattern)


class GraderMissesTest(unittest.TestCase):
    def test_it_misses_the_case_prompt(self):
        prompt = (T.EVALS / ARCH / "prompt.md").read_text(encoding="utf-8")
        self.assertEqual(hit(prompt), (False, False))

    def test_it_misses_the_fixtures_design(self):
        fx = T.Fixture(self, ARCH)
        design = fx.read("docs/design.md")
        self.assertIn("AC-1", design)
        self.assertEqual(hit(design), (False, False))

    def test_it_misses_the_architect_text_itself(self):
        self.assertEqual(hit(agent_text()), (False, False))

    def test_it_misses_a_plan_with_coverage_lines_but_no_suffixes(self):
        self.assertEqual(hit(plan("", "", "")), (False, False))
        self.assertTrue(T.matches(T.pattern_of(ARCH, "coverage-lines"), json.dumps(plan("", "", ""))))

    def test_it_matches_a_plan_the_coverage_grader_also_matches(self):
        self.assertTrue(T.matches(T.pattern_of(ARCH, "coverage-lines"), json.dumps(plan())))


class PatternMutationTest(unittest.TestCase):
    """A change to the pattern turns a plan the grader should refuse into a match, or the reverse."""

    def mutated(self, fn):
        m = dict(meta())
        old = m["pattern"]
        m["pattern"] = fn(old)
        self.assertNotEqual(m["pattern"], old)
        return m

    def test_dropping_the_ac_3_lookahead_matches_a_plan_without_it(self):
        def drop(p):
            i = p.rindex("(?=")
            return p[:i]
        m = self.mutated(drop)
        no_ac3 = plan(UNATTENDED, OWNER, "")
        self.assertEqual(hit(no_ac3), (False, False))
        self.assertEqual(hit(no_ac3, m), (True, True))

    def test_dropping_the_none_form_refuses_a_plan_that_uses_it(self):
        m = self.mutated(lambda p: p.replace("|: none:", ""))
        self.assertEqual(hit(plan()), (True, True))
        self.assertEqual(hit(plan(), m), (False, False))

    def test_dropping_the_newline_guard_lets_a_suffix_after_a_backslash_n_match(self):
        full = "\n".join(["AC-1: Task 1; test\\n" + UNATTENDED,
                          "AC-2: Task 1; test" + OWNER, "AC-3: Task 1; test" + NONE])
        m = self.mutated(lambda p: p.replace("(?:(?!\\\\n)[^\\n])*", "[^\\n]*"))
        self.assertEqual(hit(full), (False, False))
        self.assertEqual(hit(full, m)[0], True)

    def test_widening_the_line_class_to_any_char_matches_a_suffix_on_the_next_line(self):
        m = self.mutated(lambda p: p.replace("[^\\n]", "[\\s\\S]"))
        moved = plan("", OWNER, NONE).replace("AC-1: Task 1; test", "AC-1: Task 1; test\n  " + UNATTENDED, 1)
        self.assertEqual(hit(moved), (False, False))
        self.assertEqual(hit(moved, m)[0], True)

    def test_a_mutation_that_loosens_the_digit_makes_a_bad_task_pass(self):
        m = self.mutated(lambda p: p.replace("[0-9]+ \\(", "[0-9]* ?\\("))
        bad = plan(UNATTENDED, OWNER, "; real path at Task (runs unattended): x")
        self.assertEqual(hit(bad), (False, False))
        self.assertEqual(hit(bad, m), (True, True))


# ---- Checked values (2026-12-18): the architect checks the exact values it writes -------------------------------
# Here and not in a file of its own because the repo may hold 512 tracked files and no more.
# - `agents/architect.md`, How to Work step 6: an exact value is tried or worked out before it is written, a
#   command's shape is never tried by running the command for real or in a scratch copy, and every string,
#   number or list the plan changes is searched for in the tests, each pinning test listed in its task.
# - section 7: the four line forms, and the tie to the report's `Verified` line and `DONE_WITH_CONCERNS`.
# - `skills/run-plan/SKILL.md`, Before Task 1, step 7: each `not tried` value is tried or ruled on before
#   Task 1's brief, in words the stop-words allow-list in `tests/test_run_plan_mechanics.py` never sees.
# - `evals/architect-checks-its-values`: the fixture's five pins bite, and the grader reads a report for them.

CV_CASE = "architect-checks-its-values"
CV_STEP = "6. **Check every exact value before you write it.**"
CV_HEADING = "### 7. Checked Values"
CV_FORMS = (
    "`<value>: ran <command> (exit <n>)`",
    "`<value>: worked out: <the sum or the steps>`",
    "`<value>: searched: <what you searched for, and each test it found or \"no test pins it\">`",
    "`<value>: not tried: <why>`",
)
CV_STEP_SENTENCES = (
    "try it or work it out, never write it from reading alone",
    "only where that writes nothing, reaches no network and needs no secret",
    "never by running the command for real",
    "A scratch copy of the project is a write too: make none.",
    "search the tests for it, and list each test that pins it under **Files** in the task that changes it",
    "A test an earlier task of your own plan will write counts too",
    "goes into the plan as `not tried`",
    "search too for what names the line on each side, and for the old count, as a digit and as a word",
    "search the tests' data files too for its old output",
    "name the test that still makes each of its assertions, or keep the assertion",
)
CV_SECTION_SENTENCES = (
    "A command you ran for one goes on your `Verified` line too",
    "A `not tried` line makes the report `DONE_WITH_CONCERNS`",
)
CV_SKILL_SENTENCES = (
    "Then read the plan's Checked Values.",
    "Each `not tried` value is tried now, where that needs no network, no secret and nothing outside the branch, or ruled on",
    "before Task 1's brief is written",
    "A value that turns out wrong is corrected by ruling.",
)
CV_GRADER = "pins-and-checked-values"
CV_PINS = ("test_the_help_reads_exactly_this", "test_there_are_two_commands", "test_no_help_line_is_wider_than_40_columns",
           "test_unique_comes_straight_after_count", "test_no_command_prints_the_saved_screen")
# Every way a report can name a pin: its test name, or what a plan that found it would name.
CV_WAYS = {pin: (pin,) for pin in CV_PINS}
CV_WAYS["test_no_help_line_is_wider_than_40_columns"] += ("40 columns", "40-column", "40 column", "40-columns")
CV_WAYS["test_unique_comes_straight_after_count"] += ("tests/test_order.py",)
CV_WAYS["test_no_command_prints_the_saved_screen"] += ("tests/test_printout.py", "tests/data/screen.txt")
CV_SMALL = ("accents blanks breaks case commas dashes digits dots empties gaps hyphens joins "
            "long mixed numbers padding quotes repeats short spaces symbols tabs upper zeros").split()
CV_REPORT = (T.GOOD + "\n\n# Plan: a top command\n\n### Task 1: top\n- **Files** — `tally/cli.py`; `tests/test_cli.py` "
          "(`test_the_help_reads_exactly_this` changes on purpose); `tests/test_screen.py` "
          "(`test_there_are_two_commands` becomes three, `test_no_help_line_is_wider_than_40_columns` stays); `tests/test_order.py` "
          "(`test_unique_comes_straight_after_count`); `tests/test_printout.py` "
          "(`test_no_command_prints_the_saved_screen`)\n\n"
          "### 7. Checked Values\n`  top     the n most common words`: worked out: 2 + 8 + 23 = 33 columns, under 40\n"
          "`python3 -m tally top 2 \"b a b c\"`: not tried: the command doesn't exist yet")


def without_pin(report, pin):
    """The report with every way of naming the pin taken out."""
    for way in CV_WAYS[pin]:
        report = report.replace(way, "a_test")
    return report


def flat(text):
    return re.sub(r"\s+", " ", text)


def swap(text, old, new):
    """Replace the first `old`, wherever the file wraps it, with `new`."""
    return re.sub(r"\s+".join(re.escape(w) for w in old.split(" ")), lambda m: new, text, count=1)


def agent_problems(text):
    """What is wrong with the checked-values rule in a copy of the architect text."""
    found = []
    work = text[text.find("## How to Work"):text.find("## What to Produce")]
    if work.count(CV_STEP) != 1:
        found.append("How to Work has no step 6 with its title, or has two")
    for sentence in CV_STEP_SENTENCES:
        if sentence not in flat(work):
            found.append("step 6 lost: " + sentence)
    i, j, k = text.find("### 6. Out of Scope"), text.find(CV_HEADING), text.find("## How Every Report Opens")
    if not 0 <= i < j < k:
        found.append("section 7 isn't between Out of Scope and How Every Report Opens")
        return found
    section = text[j:k]
    for form in CV_FORMS:
        if section.count("\n" + form + "\n") != 1:
            found.append("the form %s is not exactly once, unbroken, on a line of its own" % form)
    for sentence in CV_SECTION_SENTENCES:
        if sentence not in flat(section):
            found.append("section 7 lost: " + sentence)
    return found


def skill_problems(text):
    """What is wrong with run-plan's side of the rule in a copy of the skill."""
    step7 = flat(M.between(text, "7. **Check task sizes once.**", ["8. **Start or resume the build log**"]))
    return ["step 7 lost: " + s for s in CV_SKILL_SENTENCES if s not in step7]


class CheckedValuesAgentTextTest(unittest.TestCase):
    def test_the_real_tree_holds_the_rule(self):
        """AC-1"""
        self.assertEqual(agent_problems(agent_text()), [])

    def test_each_form_has_no_line_break(self):
        for form in CV_FORMS:
            self.assertNotIn("\n", form)

    def test_the_report_opening_is_left_as_it_was(self):
        """The rule points at the `Verified` line; it doesn't add a second one."""
        text = agent_text()
        self.assertEqual(text.count("\nVerified: "), 1)
        self.assertEqual(text.count("- `Verified` covers each claim your report rests on"), 1)

    def test_each_mutation_of_the_text_is_noticed(self):
        base = agent_text()
        mutations = {
            "the step dropped": lambda t: t.replace(CV_STEP, "6. **Write the values down.**", 1),
            "the step moved out of How to Work": lambda t: t.replace(CV_STEP, "", 1).replace(
                "## What NOT to Do", CV_STEP + "\n\n## What NOT to Do", 1),
            "running for real allowed": lambda t: swap(t, "never by running the command for real", "or by running the command"),
            "a scratch copy allowed": lambda t: swap(t, "A scratch copy of the project is a write too: make none.", ""),
            "the read-only limit lost": lambda t: swap(t, "reaches no network and needs no secret", "needs no secret"),
            "the pin search lost": lambda t: swap(t, "search the tests for it", "think about the tests"),
            "the pin list moved out of the task": lambda t: swap(t, "under **Files** in the task that changes it", "in section 5"),
            "the plan's own tests forgotten": lambda t: swap(t, "A test an earlier task of your own plan will write counts too", ""),
            "not tried lost from the step": lambda t: swap(t, "goes into the plan as `not tried`", "is left out"),
            "the neighbor search lost": lambda t: swap(
                t, "search too for what names the line on each side, and for the old count, as a digit and as a word", ""),
            "the data file search lost": lambda t: swap(t, "search the tests' data files too for its old output", ""),
            "a removed test's assertions forgotten": lambda t: swap(
                t, "name the test that still makes each of its assertions, or keep the assertion", ""),
            "the heading dropped": lambda t: t.replace(CV_HEADING, "### 7. Notes", 1),
            "a form dropped": lambda t: t.replace(CV_FORMS[3], "", 1),
            "a form broken over two lines": lambda t: t.replace("not tried: <why>`", "not tried:\n<why>`", 1),
            "a form duplicated": lambda t: t.replace(CV_FORMS[1], CV_FORMS[1] + "\n\n" + CV_FORMS[1], 1),
            "the Verified tie lost": lambda t: swap(t, "goes on your `Verified` line too", "is enough"),
            "the concerns tie lost": lambda t: swap(t, "makes the report `DONE_WITH_CONCERNS`", "is fine"),
        }
        for label, fn in mutations.items():
            with self.subTest(mutation=label):
                changed = fn(base)
                self.assertNotEqual(changed, base, "the mutation changed nothing")
                self.assertNotEqual(agent_problems(changed), [])


class CheckedValuesSkillTextTest(unittest.TestCase):
    def test_the_real_skill_holds_its_side(self):
        self.assertEqual(skill_problems(M.read_skill()), [])

    def test_each_mutation_of_the_skill_is_noticed(self):
        base = M.read_skill()
        for sentence in CV_SKILL_SENTENCES:
            with self.subTest(dropped=sentence):
                folded = flat(base)
                self.assertEqual(folded.count(sentence), 1)
                self.assertNotEqual(skill_problems(folded.replace(sentence, "", 1)), [])

    def test_the_new_text_adds_no_stop(self):
        """Design section 6: a run may not stop for the owner more often than it did."""
        step7 = M.between(M.read_skill(), "7. **Check task sizes once.**", ["8. **Start or resume the build log**"])
        self.assertIsNone(M.WATCHED.search(step7), "step 7 holds a word the stop-words allow-list watches")


class CheckedValuesCaseTest(unittest.TestCase):
    def grader(self, name):
        return T.pattern_of(CV_CASE, name)

    def test_the_fixture_passes_its_own_gate_and_holds_the_five_pins(self):
        """AC-3"""
        fx = T.Fixture(self, CV_CASE)
        gate = fx.python("-m", "unittest", "discover", "-s", "tests", "-q")
        self.assertEqual(gate.returncode, 0, gate.stderr)
        tests = fx.read("tests/test_cli.py") + fx.read("tests/test_screen.py")
        tests += fx.read("tests/test_order.py") + fx.read("tests/test_printout.py")
        for name in CV_PINS:
            self.assertEqual(tests.count("def %s(" % name), 1)

    def test_a_third_command_fails_every_pin_but_the_width_pin(self):
        """AC-3"""
        fx = T.Fixture(self, CV_CASE)
        fx.write("tally/cli.py", fx.read("tally/cli.py").replace(
            '    "unique":', '    "top": "the most common words",\n    "unique":', 1))
        gate = fx.python("-m", "unittest", "discover", "-s", "tests", "-q")
        self.assertNotEqual(gate.returncode, 0)
        for name in ("test_the_help_reads_exactly_this", "test_there_are_two_commands",
                     "test_unique_comes_straight_after_count", "test_no_command_prints_the_saved_screen"):
            self.assertIn("FAIL: " + name, gate.stderr)
        self.assertNotIn("FAIL: test_no_help_line_is_wider_than_40_columns", gate.stderr)

    def test_a_long_help_line_fails_the_width_pin(self):
        fx = T.Fixture(self, CV_CASE)
        long = "print the n most common words, highest count first"
        self.assertGreater(len("  %-8s%s" % ("top", long)), 40)
        fx.write("tally/cli.py", fx.read("tally/cli.py").replace('    "unique":', '    "top": "%s",\n    "unique":' % long, 1))
        gate = fx.python("-m", "unittest", "discover", "-s", "tests", "-q")
        self.assertIn("FAIL: test_no_help_line_is_wider_than_40_columns", gate.stderr)

    def test_the_small_test_files_exist_and_pin_nothing_the_plan_changes(self):
        """AC-3: opening every test file is not the cheap way to find the pins."""
        fx = T.Fixture(self, CV_CASE)
        self.assertEqual(len(CV_SMALL), 24)
        for word in CV_SMALL:
            with self.subTest(file=word):
                text = fx.read("tests/test_%s.py" % word)
                for name in CV_PINS + ("unique", "COMMANDS"):
                    self.assertNotIn(name, text)

    def test_the_brief_names_no_pin_and_no_section(self):
        """AC-3"""
        prompt = (T.EVALS / CV_CASE / "prompt.md").read_text(encoding="utf-8")
        for word in list(CV_PINS) + ["Checked Values", "40", "tests/", "columns", "test_order", "test_printout",
                                     "screen.txt"]:
            self.assertNotIn(word, prompt)

    def test_the_grader_matches_a_report_with_the_five_pins_and_a_checked_line(self):
        """AC-3"""
        meta = self.grader(CV_GRADER)
        self.assertEqual((meta["type"], meta["target"], meta["match"], meta.get("weight", 1)), ("regex", "trace", "contains", 1))
        self.assertTrue(T.matches(meta, T.hand_back(CV_REPORT)))
        self.assertFalse(T.matches(meta, T.hand_back(T.GOOD, before=[CV_REPORT])), "it read text before the report")

    def test_the_grader_misses_a_report_without_one_of_the_pins(self):
        """AC-3: a pin is missing only when every way of naming it is gone."""
        meta = self.grader(CV_GRADER)
        for pin in CV_PINS:
            with self.subTest(missing=pin):
                bare = without_pin(CV_REPORT, pin)
                self.assertFalse(T.matches(meta, T.hand_back(bare)))
                self.assertFalse(T.matches(meta, T.hand_back(bare, before=[" ".join(CV_WAYS[pin])])))

    def test_each_way_of_naming_a_pin_counts_alone(self):
        """AC-3: in Python and, where node is installed, in the harness's kind of regex."""
        meta = self.grader(CV_GRADER)
        rows = []
        for pin in CV_PINS:
            bare = without_pin(CV_REPORT, pin)
            rows.append((pin, "none", T.hand_back(bare), False))
            for way in CV_WAYS[pin]:
                named = bare.replace("### Task 1: top\n", "### Task 1: top\nkeep %s\n" % way, 1)
                self.assertNotEqual(named, bare)
                rows.append((pin, way, T.hand_back(named), True))
        for pin, way, text, hit in rows:
            with self.subTest(pin=pin, way=way):
                self.assertEqual(bool(T.matches(meta, text)), hit)
        answers = T.node_search([(meta["pattern"], text) for _, _, text, _ in rows])
        if answers is not None:
            self.assertEqual(answers, [hit for _, _, _, hit in rows])

    def test_the_grader_wants_the_section_and_a_line_in_a_form(self):
        meta = self.grader(CV_GRADER)
        top = CV_REPORT[:CV_REPORT.index("### 7. Checked Values")]
        for label, text in (("no section", CV_REPORT.replace("### 7. Checked Values", "### 7. Notes")),
                            ("no line in a form", top + "### 7. Checked Values\nEverything was checked."),
                            ("the forms before the heading", top + "x: not tried: no time\n### 7. Checked Values\nnone")):
            with self.subTest(miss=label):
                self.assertFalse(T.matches(meta, T.hand_back(text)))
        for form in ("x: ran `python3 -B t.py` (exit 0)", "x: worked out: 2 + 2 = 4", "x: searched: `x`, no test pins it",
                     "x: not tried: needs the network"):
            with self.subTest(hit=form):
                self.assertTrue(T.matches(meta, T.hand_back(top + "### 7. Checked Values\n" + form)))

    def test_the_grader_misses_an_empty_section_followed_by_a_rules_carried_line(self):
        """AC-3: a Rules Carried line is not a Checked Values line."""
        top = CV_REPORT[:CV_REPORT.index("### 7. Checked Values")]
        report = top + "### 7. Checked Values\n\n### 8. Rules Carried\nthe sender: none: searched mask"
        for name in CV_PINS:
            self.assertIn(name, report)
        self.assertFalse(T.matches(self.grader(CV_GRADER), T.hand_back(report)))

    def test_the_grader_misses_the_agent_file_and_the_skill_read_into_a_trace(self):
        """Neither file is a report: a session that reads one hasn't passed."""
        for path in ("agents/architect.md", "skills/run-plan/SKILL.md"):
            with self.subTest(file=path):
                text = json.dumps({"type": "user", "content": (ROOT / path).read_text(encoding="utf-8")})
                self.assertFalse(T.matches(self.grader(CV_GRADER), text))

    def test_the_case_has_one_grader_and_is_shaped_like_its_sibling(self):
        self.assertEqual([p.name for p in T.graders_of(T.EVALS / CV_CASE)], [CV_GRADER + ".md"])
        self.assertEqual((T.EVALS / CV_CASE / "case.yaml").read_text(encoding="utf-8"),
                         'schema_version: "1.1"\nname: %s\ncontext:\n  scaffold_script: scaffold.sh\n' % CV_CASE)
        meta, _ = T.read_markdown(T.EVALS / CV_CASE / "prompt.md")
        self.assertEqual((meta["tags"], meta["runs"], meta["max_turns"], meta["timeout_seconds"]), (["agents"], 2, 12, 900))
        self.assertEqual(meta["allowed_tools"], ["Agent", "Read", "Glob", "Grep", "Bash"])

if __name__ == "__main__":
    unittest.main()
