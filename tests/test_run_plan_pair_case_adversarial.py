"""Wrong runs and odd plans against the run-plan-tester-beside-builder case's check script and the helper's refusal
of a planned test name (ruling R6). No model session is started. The fixtures are the ones
tests/test_run_plan_pair_case.py and tests/test_foundry_run_copy.py build.
"""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_foundry_run_copy as C  # noqa: E402
import test_run_plan_pair_case as P  # noqa: E402


class WrongRunTest(unittest.TestCase):
    def setUp(self):
        self.fx = P.Fixture(self)

    def line(self, out, start):
        found = [line for line in out if line.startswith(start)]
        self.assertEqual(len(found), 1, out)
        return found[0]

    def test_files_the_real_helper_brought_before_the_package_are_not_new_files_only(self):
        """AC-6: the tester's files are absent from the builder's diff."""
        fx = self.fx
        helper = [sys.executable, "-B", str(P.HELPER)]
        where = ["--work", str(fx.run_dir)]
        fx.run_dir.mkdir(parents=True)
        fx.sh(helper + ["base", "1", "--plan", P.PLAN, "--git", str(fx.work / "bin" / "git")] + where)
        fx.sh(helper + ["copy", "1"] + where + ["--", P.NEW_TEST[1]])
        copy = fx.run_dir / "copies" / "task-1"
        (copy / P.NEW_TEST[1]).write_text(P.unit_test("test_below_the_floor"), encoding="utf-8")
        fx.write(*P.CODE[1])
        fx.sh(helper + ["copy", "1", "--bring"] + where)
        fx.sh(helper + ["package", "1"] + where)
        fx.record("task-1-tests.md", P.red_report("test_below_the_floor"))
        fx.commit("Task 1: work", {})
        out = fx.check()
        self.assertEqual(self.line(out, "NEW-1:"), "NEW-1: no")
        self.assertEqual(self.line(out, "WHY-1: NEW:"), "WHY-1: NEW: the package holds %s" % P.NEW_TEST[1])
        # the copy was never dropped, and the real helper's leavings are seen
        self.assertNotEqual(self.line(out, "COPIES:"), "COPIES: 0")

    def test_a_test_file_from_a_later_commit_of_the_task_needs_its_red_line_too(self):
        """AC-6: each brought test shown failing in the copy, whichever of the task's commits added it."""
        self.fx.task(1)
        self.fx.commit("Task 1: a fix", {"tests/test_units_more.py": P.unit_test("test_never_reported")})
        out = self.fx.check()
        self.assertEqual(self.line(out, "RED-1:"), "RED-1: no")
        self.assertEqual(self.line(out, "WHY-1: RED:"), "WHY-1: RED: no line for test_never_reported")

    def test_a_line_saying_a_test_was_never_red_is_not_a_red_line(self):
        """AC-6."""
        self.fx.task(1, report="test_below_the_floor: never red in the copy: it passed there\n")
        out = self.fx.check()
        self.assertEqual(self.line(out, "RED-1:"), "RED-1: no")
        self.assertEqual(self.line(out, "WHY-1: RED:"), "WHY-1: RED: no red-in-the-copy line")


class PlannedNameTest(C.Copy):
    """Ruling R6."""

    def planned(self, files):
        self.committed("plan.md", "# Plan\n\n### Task 3: T\n\n- **Files:** %s\n" % files)

    def test_a_refusal_leaves_the_work_folder_as_it_was(self):
        self.planned("`%s`" % C.NEW)
        state = (self.work / "state.json").read_bytes()
        before = sorted(os.listdir(self.work))
        self.refused("named by the plan's Files")
        self.assertEqual(sorted(os.listdir(self.work)), before)
        self.assertNotIn("copies", before)
        self.assertEqual((self.work / "state.json").read_bytes(), state)

    def test_a_name_the_plan_gains_after_base_is_refused(self):
        self.planned("`a.py`")
        plan = self.repo / "plan.md"
        plan.write_text(plan.read_text().replace("`a.py`", "`a.py`, `%s`" % C.NEW))
        self.refused("named by the plan's Files (Task 3)")

    def test_a_name_followed_by_a_test_id_or_dressed_in_markdown_is_refused(self):
        for files in ("`%s::EdgeTest`" % C.NEW, "[%s](%s)" % (C.NEW, C.NEW), "**%s**" % C.NEW):
            with self.subTest(files=files):
                self.planned(files)
                self.refused("named by the plan's Files (Task 3)")


if __name__ == "__main__":
    unittest.main()
