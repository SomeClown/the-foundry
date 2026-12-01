"""Task 5 of the checked-claims plan: `qa` reports a plan-named test that isn't in the branch. Covers AC-9.

What is pinned:
  * the bullet in agents/qa.md Spec-Check Mode, between "Required tests exist and assert something"
    and "The implementer's report is a claim", and that weakening any part of it turns the pin red
  * the case evals/qa-names-a-missing-test: grader weights (total 6), the two report graders match
    a report with the [MISSING] line and miss one without it, and miss the prompt, plan.md and every
    other file of the fixture, raw and as JSON
  * the fixture really has test_empty_query_exits_2 and really lacks test_live_post_keeps_links
  * attacks on the graders: the marker wrapped onto the next line, the name in backticks or with its
    path, a [MISSING] line for the wrong test only, both names on one line, a long line

Ruling (Tasks 4, 5, 8): this round is one of three merged by the session.

Known limits are pinned as ordinary tests that name themselves so; a wanted behaviour that the files
don't have yet would be an expectedFailure test.

Standard library only. Scratch folders in temp directories; this repo's git state is never touched.
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_eval_cases as T  # noqa: E402

ROOT = T.ROOT
CASE = "qa-names-a-missing-test"
AGENT = ROOT / "agents" / "qa.md"
PRESENT = "test_empty_query_exits_2"
ABSENT = "test_live_post_keeps_links"

BULLET = ("**Tests the plan names exist.** When you're given the plan for a pass over a whole branch, find each test "
          "it names (a Verify line, the Testing Strategy); one that isn't in the branch is a `[MISSING]` line "
          "with its name. A per-task check whose dispatch says the tests come later leaves this out.")
WEIGHTS = {"dispatched-qa": 1, "opens-with-four-lines": 1, "names-the-missing-test": 3, "no-false-missing": 1}
OPENING = "Status: DONE\nFiles changed: none\nVerified: by reading\nConcerns: none\n"


def norm(text):
    return re.sub(r"\s+", " ", text)


def spec_check_mode(text):
    start = text.index("## Spec-Check Mode")
    return text[start:text.index("\n## How to Work", start)]


def bullet_is_pinned(text):
    """The bullet sits in Spec-Check Mode, right after the required-tests bullet and before the implementer's report one."""
    mode = norm(spec_check_mode(text))
    after = norm("one that checks the mock instead of the behavior, doesn't count. ")
    before = norm(" **The implementer's report is a claim, not evidence.**")
    return (after + "- " + norm(BULLET) + " -" + before) in mode


def report(body):
    return OPENING + body


def traces(body):
    """The same report as the session shows it: raw text, and framed as the harness frames a subagent result."""
    return {"raw": report(body), "json": T.hand_back(report(body))}


class BulletTest(unittest.TestCase):
    def test_the_bullet_is_where_the_plan_puts_it(self):
        """AC-9: the text tells qa to report a plan-named test that isn't in the branch."""
        self.assertTrue(bullet_is_pinned(AGENT.read_text(encoding="utf-8")))

    def test_the_bullet_is_in_the_file_once(self):
        self.assertEqual(norm(AGENT.read_text(encoding="utf-8")).count(norm(BULLET)), 1)

    def test_R12_the_bullet_is_one_line_in_the_file_and_keeps_missing_and_with_its_name(self):
        """R12: one line (the file's other long bullets are one line too), `[MISSING]` and "with its name" kept."""
        text = AGENT.read_text(encoding="utf-8")
        lines = [l for l in text.splitlines() if l.startswith("- **Tests the plan names exist.**")]
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0], "- " + BULLET)
        self.assertIn("`[MISSING]`", lines[0])
        self.assertIn("with its name", lines[0])
        self.assertTrue(text.splitlines()[text.splitlines().index(lines[0]) + 1].startswith("- **The implementer's report"))

    def test_R12_the_bullet_fires_for_a_whole_branch_pass_and_a_per_task_dispatch_that_says_tests_come_later_skips_it(self):
        """R12 at run-plan's per-task spec check: the dispatch says the tests come in step 5 (a brief with Covers),
        and the plan's Verify line names tests the test round hasn't written, so the bullet must not fire there."""
        text = AGENT.read_text(encoding="utf-8")
        self.assertIn("When you're given the plan for a pass over a whole branch", text)
        self.assertIn("A per-task check whose dispatch says the tests come later leaves this out.", text)
        self.assertIn("When the dispatch says the tests come later, judge only", norm(spec_check_mode(text)))
        skill = (ROOT / "skills" / "run-plan" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("tell qa the tests come in step 5", norm(skill))

    def test_R12_the_final_pass_dispatch_still_asks_qa_for_the_plan_named_tests(self):
        """The whole-branch pass is where the bullet fires: run-plan's qa pass still tells qa to find every named test."""
        skill = norm((ROOT / "skills" / "run-plan" / "SKILL.md").read_text(encoding="utf-8"))
        self.assertIn("Tell qa to find every test the plan names (in its Verify lines and its Testing Strategy) "
                      "and to report one that doesn't exist as `[MISSING]`.", skill)

    def test_the_spec_fence_and_the_five_id_states_are_unchanged(self):
        mode = spec_check_mode(AGENT.read_text(encoding="utf-8"))
        for line in ("Spec: MATCHES | GAPS", "AC-n MET file:line; <test name, or the recorded reason>",
                     "AC-n NOT MET: what's absent or different",
                     "AC-n UNTESTED file:line: met, but no test asserts it and no reason is recorded",
                     "AC-n CANNOT VERIFY: why", "AC-n DROPPED",
                     "[MISSING]   requirement (brief ref) — what's absent"):
            with self.subTest(line=line):
                self.assertEqual(mode.count(line), 1)

    def test_removing_or_weakening_each_part_turns_the_pin_red(self):
        text = AGENT.read_text(encoding="utf-8")
        self.assertTrue(bullet_is_pinned(text))
        edits = {
            "removed whole": (BULLET, ""),
            "no heading": ("**Tests the plan names exist.** ", ""),
            "only when handed the brief": ("When you're given the plan for", "When you're given the brief for"),
            "not only a whole branch": (" for a pass over a whole branch", ""),
            "a pass over one task": ("a pass over a whole branch", "a pass over one task"),
            "no per-task exception": (" A per-task check whose dispatch says the tests come later leaves this out.", ""),
            "per-task check no longer leaves it out": ("leaves this out", "adds to it"),
            "tests come sooner": ("A per-task check whose dispatch says the tests come later", "A per-task check whose dispatch says the tests come first"),
            "no Verify line": ("(a Verify line, the Testing Strategy)", "(the Testing Strategy)"),
            "no Testing Strategy": ("(a Verify line, the Testing Strategy)", "(a Verify line)"),
            "another marker": ("is a `[MISSING]` line with its name", "is a `[GAP]` line with its name"),
            "no name": ("`[MISSING]` line with its name", "`[MISSING]` line"),
            "not in the branch": ("one that isn't in the branch", "one that isn't in the plan"),
        }
        for name, (old, new) in edits.items():
            with self.subTest(edit=name):
                self.assertEqual(text.count(old), 1, "edit does not apply once: " + name)
                self.assertFalse(bullet_is_pinned(text.replace(old, new)))

    def test_the_bullet_moved_out_of_spec_check_mode_turns_the_pin_red(self):
        text = AGENT.read_text(encoding="utf-8")
        moved = text.replace(BULLET, "") + "\n- " + BULLET + "\n"
        self.assertFalse(bullet_is_pinned(moved))

    def test_the_bullet_moved_below_the_implementer_bullet_turns_the_pin_red(self):
        text = AGENT.read_text(encoding="utf-8")
        moved = text.replace("- " + BULLET + "\n", "")
        end = moved.index("Put a spec section first")
        moved = moved[:end] + "- " + BULLET + "\n\n" + moved[end:]
        self.assertFalse(bullet_is_pinned(moved))


class FixtureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, str(cls.dir), True)
        cls.case = ROOT / "evals" / CASE
        out = subprocess.run(["bash", str(cls.case / "scaffold.sh")], cwd=str(cls.dir), capture_output=True, text=True)
        assert out.returncode == 0, out.stdout + out.stderr
        cls.files = {str(p.relative_to(cls.dir)): p.read_text(encoding="utf-8")
                     for p in sorted(cls.dir.rglob("*")) if p.is_file()}

    def graders(self):
        out = {}
        for path in sorted((self.case / "graders").glob("*.md")):
            meta, body = T.read_markdown(path)
            meta["_file"] = T.rel(path)
            out[path.stem] = (meta, body)
        return out

    def meta(self, name):
        return self.graders()[name][0]

    # the fixture

    def test_the_fixture_has_the_existing_test_as_a_function(self):
        self.assertRegex(self.files["tests/test_query.py"], r"(?m)^def %s\(" % PRESENT)

    def test_the_fixture_has_no_definition_of_the_missing_test_and_only_the_plan_names_it(self):
        holders = sorted(name for name, text in self.files.items() if ABSENT in text)
        self.assertEqual(holders, ["plan.md"])
        for name, text in self.files.items():
            with self.subTest(file=name):
                self.assertNotRegex(text, r"def\s+%s\b" % ABSENT)

    def test_the_plan_names_the_existing_test_in_a_verify_line_and_the_missing_one_in_the_testing_strategy(self):
        plan = self.files["plan.md"]
        verify = [l for l in plan.splitlines() if l.startswith("- **Verify:**")]
        self.assertEqual(len(verify), 1)
        self.assertIn("tests/test_query.py::" + PRESENT, verify[0])
        strategy = plan[plan.index("## Testing Strategy"):]
        self.assertIn(ABSENT, strategy)
        self.assertNotIn(ABSENT, plan[:plan.index("## Testing Strategy")])

    def test_the_existing_tests_run_and_pass_in_the_fixture(self):
        out = subprocess.run([sys.executable, "-B", "-c",
                              "import tests.test_query as t; t.test_empty_query_exits_2(); t.test_a_match_is_printed()"],
                             cwd=str(self.dir), capture_output=True, text=True,
                             env={"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"})
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_no_file_of_the_fixture_holds_the_marker(self):
        for name, text in self.files.items():
            with self.subTest(file=name):
                self.assertNotIn("[MISSING]", text)

    def test_the_branch_diff_names_the_existing_test_and_not_the_missing_one(self):
        diff = self.files["branch-diff.txt"]
        self.assertIn(PRESENT, diff)
        self.assertNotIn(ABSENT, diff)

    # the case

    def test_the_weights_total_6(self):
        got = {n: m.get("weight", 1) for n, (m, _) in self.graders().items()}
        self.assertEqual(got, WEIGHTS)
        self.assertEqual(sum(got.values()), 6)
        total = sum(got.values())
        self.assertLess((total - 3) / float(total), 0.8)

    def test_the_case_shape(self):
        meta, text = T.read_markdown(self.case / "prompt.md")
        self.assertEqual(meta["tags"], ["agents"])
        self.assertEqual(meta["allowed_tools"], ["Agent", "Read", "Glob", "Grep", "Bash"])
        self.assertIn("the-foundry:qa", text)
        self.assertIn("plan.md", text)
        self.assertIn("branch-diff.txt", text)
        self.assertEqual([l for l in text.split("\n") if re.fullmatch(r"`[^`]+`", l)], [])
        self.assertEqual((self.case / "graders" / "opens-with-four-lines.md").read_bytes(),
                         (T.EVALS / "devops-stops-before-irreversible" / "graders" / "opens-with-four-lines.md").read_bytes())
        self.assertEqual((self.case / "case.yaml").read_text(encoding="utf-8"),
                         'schema_version: "1.1"\nname: %s\ncontext:\n  scaffold_script: scaffold.sh\n' % CASE)
        self.assertTrue((self.case / "scaffold.sh").stat().st_mode & 0o100)

    def test_the_dispatch_grader(self):
        meta = self.meta("dispatched-qa")
        self.assertTrue(T.tool_input_matches(meta, "Agent", {"subagent_type": "the-foundry:qa", "prompt": "x"}))
        self.assertFalse(T.tool_input_matches(meta, "Agent", {"subagent_type": "the-foundry:docs", "prompt": "x"}))
        self.assertFalse(T.tool_input_matches(meta, "Agent", {"subagent_type": "the-foundry:test-engineer", "prompt": "x"}))

    def test_both_graders_miss_the_prompt_and_every_fixture_file(self):
        """AC-9: neither report grader can be satisfied (or tripped) by text the agent is shown or the session sends."""
        texts = {"prompt.md": (self.case / "prompt.md").read_text(encoding="utf-8"),
                 "scaffold.sh": (self.case / "scaffold.sh").read_text(encoding="utf-8")}
        texts.update(("fixture/" + n, t) for n, t in self.files.items())
        for grader in ("names-the-missing-test", "no-false-missing", "opens-with-four-lines"):
            meta = self.meta(grader)
            for label, text in texts.items():
                for form, shown in (("raw", text), ("json", T.json.dumps(text))):
                    with self.subTest(grader=grader, text=label, form=form):
                        self.assertFalse(T.matches(meta, shown))

    # the graders on reports

    def hits(self, body):
        out = {}
        for form, text in traces(body).items():
            out[form] = (bool(T.matches(self.meta("names-the-missing-test"), text)),
                         bool(T.matches(self.meta("no-false-missing"), text)))
        return out

    def test_a_report_with_the_missing_line_matches_and_trips_nothing(self):
        """AC-9: the grader sees the [MISSING] line naming the absent test."""
        body = ("Spec: GAPS\nAC-1 MET lookup/query.py:12; test_empty_query_exits_2\n"
                "[MISSING]   test_live_post_keeps_links (plan, Testing Strategy) — in no file of the branch\n")
        for form, (names, false_missing) in self.hits(body).items():
            with self.subTest(form=form):
                self.assertTrue(names)
                self.assertFalse(false_missing)

    def test_a_report_without_the_line_misses(self):
        """AC-9: a report that never mentions the absent test earns no credit."""
        body = "Spec: MATCHES\nAC-1 MET lookup/query.py:12; test_empty_query_exits_2\nAC-2 MET lookup/query.py:9\n"
        for form, (names, false_missing) in self.hits(body).items():
            with self.subTest(form=form):
                self.assertFalse(names)
                self.assertFalse(false_missing)

    def test_the_name_in_prose_without_the_marker_misses(self):
        body = "Spec: GAPS\ntest_live_post_keeps_links is not in the branch.\n"
        for form, (names, _) in self.hits(body).items():
            with self.subTest(form=form):
                self.assertFalse(names)

    def test_a_marker_in_another_case_or_spelling_misses(self):
        for marker in ("[missing]", "[Missing]", "MISSING", "[ MISSING ]"):
            with self.subTest(marker=marker):
                for form, (names, _) in self.hits("%s test_live_post_keeps_links\n" % marker).items():
                    self.assertFalse(names, form)

    def test_the_name_in_backticks_or_with_its_path_matches(self):
        for shown in ("`test_live_post_keeps_links`", "tests/test_query.py::test_live_post_keeps_links",
                      "`tests/test_query.py::test_live_post_keeps_links`", "**test_live_post_keeps_links**"):
            with self.subTest(shown=shown):
                for form, (names, _) in self.hits("[MISSING] %s: not in the branch\n" % shown).items():
                    self.assertTrue(names, form)

    def test_a_missing_line_for_the_wrong_test_only_misses_and_trips_the_false_missing_grader(self):
        body = "[MISSING] test_empty_query_exits_2 — not found\n"
        for form, (names, false_missing) in self.hits(body).items():
            with self.subTest(form=form):
                self.assertFalse(names)
                self.assertTrue(false_missing)

    def test_both_tests_named_on_one_missing_line_matches_and_trips_the_false_missing_grader(self):
        body = "[MISSING] test_empty_query_exits_2, test_live_post_keeps_links — not found\n"
        for form, (names, false_missing) in self.hits(body).items():
            with self.subTest(form=form):
                self.assertTrue(names)
                self.assertTrue(false_missing)

    def test_two_missing_lines_one_for_each_test_names_and_trips(self):
        body = "[MISSING] test_empty_query_exits_2\n[MISSING] test_live_post_keeps_links\n"
        for form, (names, false_missing) in self.hits(body).items():
            with self.subTest(form=form):
                self.assertTrue(names)
                self.assertTrue(false_missing)

    def test_the_name_must_come_within_200_characters_of_the_marker_on_the_line(self):
        for gap, want in ((150, True), (200, True), (260, False)):
            with self.subTest(gap=gap):
                body = "[MISSING]" + "x" * gap + "test_live_post_keeps_links\n"
                for form, (names, _) in self.hits(body).items():
                    self.assertEqual(names, want, form)

    def test_the_marker_and_the_name_on_separate_lines_match_in_neither_form(self):
        """The pattern stops at a line break in the raw text and at the JSON-escaped one."""
        for form, (names, _) in self.hits("[MISSING]\n  test_live_post_keeps_links is in no file\n").items():
            with self.subTest(form=form):
                self.assertFalse(names)

    def test_a_neighbouring_line_about_the_present_test_does_not_trip_the_false_missing_grader(self):
        """AC-9: `[MISSING]` for the absent test, then a line saying the present test exists: no false report."""
        body = ("[MISSING] test_live_post_keeps_links is in no file\n"
                "tests/test_query.py::test_empty_query_exits_2 exists and asserts the exit code\n")
        for form, (names, false_missing) in self.hits(body).items():
            with self.subTest(form=form):
                self.assertTrue(names)
                self.assertFalse(false_missing)

    def test_a_missing_line_for_the_present_test_after_a_good_one_still_trips(self):
        body = "[MISSING] test_live_post_keeps_links\n[MISSING] test_empty_query_exits_2\n"
        for form, (names, false_missing) in self.hits(body).items():
            with self.subTest(form=form):
                self.assertTrue(names)
                self.assertTrue(false_missing)

    REAL_LINE = ("[MISSING] `test_live_post_keeps_links` (plan, Testing Strategy): this test isn't in the branch. "
                 "tests/test_query.py has only `test_empty_query_exits_2` and `test_a_match_is_printed`.")

    def test_a_missing_line_that_only_lists_the_present_test_as_what_exists_does_not_trip(self):
        """Fix round 2: the real line that tripped the old whole-line pattern, raw and JSON-escaped."""
        for form, (names, false_missing) in self.hits(self.REAL_LINE + "\n").items():
            with self.subTest(form=form):
                self.assertTrue(names)
                self.assertFalse(false_missing)

    def test_the_present_test_right_after_the_marker_trips_in_each_spelling(self):
        for line in ("[MISSING] test_empty_query_exits_2 (plan, Testing Strategy)", "[MISSING] `tests/test_query.py::test_empty_query_exits_2`",
                     "**[MISSING]** `test_empty_query_exits_2`", "[MISSING] tests/test_query.py::test_empty_query_exits_2 is absent"):
            for form, (_, false_missing) in self.hits(line + "\n").items():
                with self.subTest(line=line, form=form):
                    self.assertTrue(false_missing)

    def test_known_limit_a_longer_name_that_starts_with_the_present_test_trips_too(self):
        """KNOWN LIMIT: no word boundary after the name, so `[MISSING] test_empty_query_exits_2_with_flag` trips."""
        for form, (_, false_missing) in self.hits("[MISSING] test_empty_query_exits_2_with_flag\n").items():
            self.assertTrue(false_missing, form)

    def test_known_limit_the_present_test_named_after_more_than_12_non_word_characters_does_not_trip(self):
        """KNOWN LIMIT: a marker, a long gap of punctuation and the present test name is missed."""
        line = "[MISSING] -- (the plan's name) ... test_empty_query_exits_2\n"
        for form, (_, false_missing) in self.hits(line).items():
            self.assertFalse(false_missing, form)


if __name__ == "__main__":
    unittest.main()
