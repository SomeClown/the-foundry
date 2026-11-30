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


if __name__ == "__main__":
    unittest.main()
