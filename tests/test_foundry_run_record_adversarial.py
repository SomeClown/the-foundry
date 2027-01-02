"""Adversarial tests for the record half of run-plan's helper (Task 2 of round A): rulings, the
build log, counts, times, lint and break runs.

Scratch repos only, built as tests/test_foundry_run_record.py builds them. Expected values come
from the Task 2 brief of the round A plan, a ruling named in the test, or a sum written out in
it. Standard library, git and a shell. No network.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_foundry_run_record as record  # noqa: E402

PLAN = record.PLAN
GOOD = record.GOOD
DECISIONS = record.DECISIONS


class HeldLineTest(record.Record):
    PLAN = PLAN.replace("### Task 3: Three\n\nbody\n", "### Task 3: Three\n\nbody\n\n### Task 4: Four\n")

    def test_a_held_line_for_a_task_not_yet_briefed_does_not_undo_its_complete_line(self):
        """R13: Task 3 is held, so a line about Task 4 waits. Task 4 is then briefed and
        completed, and Task 3 completed after it (the brief: two tasks may be open at once).
        The brief says --complete puts the complete line in place of the task's progress
        line, so the older text must not come back."""
        self.started()
        self.run_helper("log", "4", "--progress", "waiting on Task 3")
        self.base("4")
        self.run_helper("brief", "4")
        self.run_helper("gate", "--task", "3")
        self.run_helper("gate", "--task", "4")
        self.run_helper("log", "4", "--complete", "four done")
        self.run_helper("log", "3", "--complete", "three done")
        mine = [line for line in self.plan().split("\n") if line.startswith("- Task 4:")]
        self.assertEqual(len(mine), 1, mine)
        self.assertIn("complete (from ", mine[0])


class CompleteTest(record.Record):
    def test_a_red_gate_goes_on_the_complete_line_with_its_code(self):
        """Brief: `gate exit <e>` is the recorded gate's result."""
        (self.work / "rules.md").write_text("Gate: exit 3\n")
        self.started()
        self.run_helper("gate", code=3)
        self.run_helper("log", "3", "--complete", "ok")
        self.assertIn("; gate exit 3; ok)", self.progress()[-1])

    def test_a_break_run_is_not_a_gate_result(self):
        """Brief: break-run --run files no receipt. Its tree has no gate result."""
        self.started()
        self.run_helper("gate")
        self.run_helper("break-run", "--start", "src.txt")
        (self.repo / "src.txt").write_text("broken\n")
        self.run_helper("break-run", "--run", "true")
        self.run_helper("log", "3", "--complete", "ok", code=1)
        self.assertEqual(self.plan(), PLAN)


class BuildLogShapeTest(record.Record):
    def test_fenced_headings_after_and_inside_the_real_build_log_are_passed_over(self):
        """Brief: the build log is the last `## Build log` heading outside a fence."""
        inside = "### Progress\n```\n### Decisions made during the build\n```\n"
        after = "\n```\n## Build log\n### Decisions made during the build\n```\n"
        text = PLAN.replace("### Progress\n", inside) + after
        self.commit("plan.md", text, "fences")
        self.base()
        self.run_helper("log", "3", "--note", "here")
        self.assertEqual(self.plan(), text.replace(DECISIONS, DECISIONS + "- here\n"))

    def test_replaces_and_times_keep_crlf_line_ends(self):
        """Brief: edits keep every other byte; the new lines take the file's line end."""
        (self.repo / "plan.md").write_bytes(PLAN.replace("\n", "\r\n").encode())
        self.git("add", "plan.md")
        self.git("commit", "-q", "-m", "crlf")
        self.base()
        self.run_helper("ruling", "3", "old")
        self.run_helper("ruling", "3", "new", "--replaces", "1")
        self.run_helper("times", "--write")
        data = (self.repo / "plan.md").read_bytes()
        self.assertIn(b"- Ruling (Task 3): old [R1; superseded by R2]\r\n", data)
        self.assertIn(b"### Where the time went\r\n", data)
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))

    def test_ruling_text_with_quotes_tabs_and_something_like_a_tag(self):
        """Brief: the line is `- Ruling (Task N): TEXT [R<k>]` and --replaces K marks ruling K.
        A tag quoted inside a text is text: there is no ruling R7 to replace."""
        self.base()
        text = "it's\ta [R7; superseded by R9] quote"
        self.run_helper("ruling", "3", text)
        self.assertIn(f"- Ruling (Task 3): {text} [R1]\n", self.plan())
        self.assertIn("R7", self.err("ruling", "3", "x", "--replaces", "7", code=1))
        self.run_helper("ruling", "3", "y", "--replaces", "1")
        self.assertIn(f"- Ruling (Task 3): {text} [R1; superseded by R2]\n", self.plan())


class TimesEdgeTest(record.Record):
    """AC-3. Each figure is a sum of the rows given."""

    def setUp(self):
        super().setUp()
        self.base()

    def stamped(self, *rows):
        (self.work / "stamps.tsv").write_text(record.stamp_lines(*rows))

    def slow(self, *builds):
        rows = []
        for n, build in enumerate(builds, 1):
            rows += record.task_rows(str(n), 1000 * n, build)
        self.stamped(*rows)
        return [line for line in self.out("times").split("\n") if line.startswith("slow:")]

    def test_slow_means_over_twice_the_median_of_the_others(self):
        """Others 100 and 100, median 100: 200 is twice and not over it; 201 is over."""
        self.assertEqual(self.slow(100, 100, 200), [])
        self.assertEqual(self.slow(100, 100, 201),
                         ["slow: Task 3, build, 201s (median of the others 100s)"])

    def test_one_other_task_is_too_few_to_call_a_step_slow(self):
        """Brief: when two or more others have it."""
        self.assertEqual(self.slow(10, 900), [])

    def test_two_tasks_open_at_once_are_timed_apart(self):
        """Brief: steps are told apart by task and name. Task 1's test is 10 to 40 s (30),
        Task 2's is 20 to 100 s (80)."""
        self.stamped((0, "1", "base", "call", 0.1, "exit=0"), (1, "2", "base", "call", 0.1, "exit=0"),
                     (10, "1", "test", "open", 0, ""), (20, "2", "test", "open", 0, ""),
                     (40, "1", "test", "close", 0, ""), (100, "2", "test", "close", 0, ""),
                     (110, "1", "log", "call", 0.1, "complete exit=0"),
                     (121, "2", "log", "call", 0.1, "complete exit=0"))
        out = self.out("times")
        # Working 110 and 121 - 1 = 120; alone 110 - 30 = 80 and 120 - 80 = 40.
        self.assertIn("| 1 | 110 | 0 | 0 | 0 | 0 | 30 | 0 | 80 |", out)
        self.assertIn("| 2 | 120 | 0 | 0 | 0 | 0 | 80 | 0 | 40 |", out)

    def test_fix_rounds_are_not_read_from_the_complete_text(self):
        """Brief: the `fix rounds` part is there only when r isn't 0, ahead of TEXT. With none,
        words in TEXT are not the count."""
        self.run_helper("brief", "3")
        self.run_helper("gate")
        self.run_helper("log", "3", "--complete", "the plan allowed fix rounds: 3")
        row = [line for line in self.out("times").split("\n") if line.startswith("| 3 |")][0]
        self.assertEqual(row.split("|")[-4].strip(), "0", row)


class CountEdgeTest(record.Record):
    def test_two_numbers_on_a_line_or_a_number_with_a_word_is_refused(self):
        """Brief: output that is one integer, white space aside."""
        for command in ("echo '1 2'", "echo '3 files'", "echo 3.0"):
            with self.subTest(command=command):
                self.run_helper("count", command, code=1)
        self.assertEqual(self.read("counts.md"), "")


class LintEdgeTest(record.Record):
    """AC-4: each plan is the builder's faultless one with one thing changed."""

    def setUp(self):
        super().setUp()
        (self.repo / "design.md").write_text(record.DESIGN)

    def lint(self, text, code=1):
        (self.repo / "p.md").write_bytes(text.encode())
        return self.out("lint", "p.md", code=code).splitlines()

    def test_a_field_only_inside_a_fence_is_missing(self):
        """Brief: nothing inside a fence is a field."""
        text = GOOD.replace("- Weight: words\n", "~~~\n- Weight: words\n~~~\n")
        self.assertEqual(self.lint(text), ["Task 2: no Weight line", "lint: 1 faults"])

    def test_a_weight_with_words_after_it_is_a_fault(self):
        """Brief: Weight is `words`, `contract` or `foundation`."""
        text = GOOD.replace("- Weight: words\n", "- Weight: words only\n")
        self.assertEqual(self.lint(text), ["Task 2: Weight is words only, not words, contract or foundation",
                                           "lint: 1 faults"])

    def test_a_checked_value_inside_a_fence_does_not_count(self):
        """Brief: Checked Values has a line that opens `G1:`; a fenced one is an example."""
        text = GOOD.replace("G1: ran it (exit 0)\n", "```\nG1: ran it (exit 0)\n```\n")
        self.assertEqual(self.lint(text), ["Task 1: Guard G1 has no line in Checked Values",
                                           "lint: 1 faults"])

    def test_a_plan_with_crlf_line_ends_has_no_fault(self):
        """Guard G2, on a CRLF copy of the faultless plan and its design."""
        (self.repo / "design.md").write_bytes(record.DESIGN.replace("\n", "\r\n").encode())
        self.assertEqual(self.lint(GOOD.replace("\n", "\r\n"), code=0), ["lint: no faults"])

    def test_an_id_whose_text_mentions_dropped_things_is_still_asked_for(self):
        """Brief: every id that isn't marked dropped. A criterion about dropped packets is not
        a dropped criterion."""
        (self.repo / "design.md").write_text(record.DESIGN.replace(
            "- AC-1: a thing\n", "- AC-1: a thing\n- AC-4: the report counts retries (dropped packets "
            "included)\n"))
        text = GOOD.replace("which mentions AC-4", "alone").replace("groundwork for AC-4", "groundwork")
        self.assertEqual(self.lint(text), ["AC-4: on no Covers line", "lint: 1 faults"])


class BreakEndTest(record.Record):
    def test_end_names_only_the_file_still_broken_and_forgets_once_all_match(self):
        """Brief: --end is 0 when every file matches, and forgets them; 1 naming each that
        doesn't. With nothing recorded, --run exits 2."""
        (self.repo / "b.txt").write_text("b\n")
        self.run_helper("break-run", "--start", "src.txt", "b.txt")
        (self.repo / "src.txt").write_text("broken\n")
        (self.repo / "b.txt").write_text("broken\n")
        (self.repo / "src.txt").write_text("one\n")
        err = self.err("break-run", "--end", code=1)
        self.assertIn("b.txt", err)
        self.assertNotIn("src.txt", err)
        (self.repo / "b.txt").write_text("b\n")
        self.run_helper("break-run", "--end")
        self.run_helper("break-run", "--run", "true", code=2)


if __name__ == "__main__":
    unittest.main()
