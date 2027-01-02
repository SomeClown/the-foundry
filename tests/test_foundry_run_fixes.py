"""The fixes from the final review of run-plan's helper (fix batch 1, F1 to F9), in scratch repos.

Expected values come from the fix batch's own lines and rulings R23 to R25. No network.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_foundry_run as core  # noqa: E402
import test_foundry_run_record as record  # noqa: E402


class Gated(record.Record):
    def rules(self, command):
        (self.work / "rules.md").write_text("# Rules\nGate: %s\n" % command)

    def receipts(self):
        return sorted((self.work / "receipts").glob("*.json"))

    def broken(self, work=None):
        """Record src.txt and change it, so that a break run has something broken."""
        self.run_helper("break-run", "--start", "src.txt", work=work)
        (self.repo / "src.txt").write_text("broken\n")


class PipefailTest(Gated):
    """F1, R23: a pipe doesn't hide a failure."""

    def test_a_gate_with_a_failing_pipe_is_red_and_files_a_red_receipt(self):
        self.rules("false | cat")
        self.assertIn("gate exit=1 (ran,", self.out("gate", code=1))
        self.assertIn("gate exit=1 (receipt,", self.out("gate", code=1))

    def test_a_break_run_with_a_failing_pipe_reports_it(self):
        self.broken()
        self.assertIn("break exit=1\n", self.out("break-run", "--run", "false | tail -5", code=1))


class FreshTest(Gated):
    """F2: a fresh run that doesn't finish leaves no older green result behind."""

    def test_a_fresh_run_that_times_out_leaves_no_receipt_and_no_recorded_gate(self):
        flag = self.tmp / "hang"
        self.rules("if [ -e '%s' ]; then sleep 30; fi; echo done" % flag)
        self.base()
        self.run_helper("gate")
        flag.write_text("")
        self.run_helper("gate", "--fresh", "--timeout", "1", code=124)
        self.assertEqual(self.receipts(), [])
        self.assertNotIn("gate", self.state()["tasks"]["3"])
        self.assertIn("no gate result", self.err("log", "3", "--complete", "ok", code=1))
        self.assertNotIn("gate exit 0; ok", self.plan())
        flag.unlink()
        self.assertIn("gate exit=0 (ran,", self.out("gate"))

    def test_a_fresh_run_during_which_the_tree_changes_leaves_no_receipt(self):
        flag = self.tmp / "write"
        self.rules("if [ -e '%s' ]; then echo more >> src.txt; fi" % flag)
        self.base()
        self.run_helper("gate")
        flag.write_text("")
        self.assertIn("the tree changed", self.out("gate", "--fresh"))
        self.assertEqual(self.receipts(), [])


class PackageFixTest(Gated):
    def test_an_external_diff_in_the_config_does_not_reach_the_package(self):
        """F3"""
        self.base()
        self.git("config", "diff.external", "echo EXTERNAL")
        (self.repo / "src.txt").write_text("two\n")
        self.run_helper("package", "3")
        text = (self.work / "task-3-diff.txt").read_text()
        self.assertIn("\n-one\n+two\n", text)
        self.assertNotIn("EXTERNAL", text)

    def test_a_named_path_with_glob_characters_stages_only_itself(self):
        """F4"""
        names = ("app/[id]/p", "app/i/p")
        for name in names:
            (self.repo / name).parent.mkdir(parents=True)
            (self.repo / name).write_text("one\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "both")
        self.base()
        for name in names:
            (self.repo / name).write_text("two\n")
        done = core.helper(["package", "3", "--work", str(self.work), "--", "app/[id]/p"], self.repo, self.env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.decode().splitlines()[0], "app/[id]/p")
        self.assertIn("(1 files)", done.stdout.decode())
        self.assertEqual(self.git("diff", "--name-only"), "app/i/p")


class ResumeFixTest(Gated):
    """F5, R24: --resume never moves a recorded base."""

    def test_a_different_recorded_base_is_refused_and_both_are_named(self):
        self.base()
        old = self.git("rev-parse", "--short", "HEAD")
        self.commit("more.txt", "m\n", "a commit mid-task")
        new = self.git("rev-parse", "--short", "HEAD")
        err = self.err("base", "3", "--plan", "plan.md", "--resume", code=1)
        self.assertIn(old, err)
        self.assertIn(new, err)
        self.assertEqual(self.state()["tasks"]["3"]["base"], old)

    def test_the_same_recorded_base_and_none_are_taken(self):
        self.base()
        sha = self.git("rev-parse", "--short", "HEAD")
        (self.repo / "src.txt").write_text("half done\n")
        for n in ("3", "4"):
            self.assertEqual(self.out("base", n, "--plan", "plan.md", "--resume"), "base %s (Task %s)\n" % (sha, n))


class BuildFolderTest(Gated):
    """F6, R25: a quoted {build} would put the folder outside the work folder."""

    def test_a_quoted_build_is_refused_when_the_path_needs_quoting(self):
        work = self.tmp / "a work"
        work.mkdir()
        self.broken(work=work)
        for command in ('echo x > "{build}/out"', "echo x > '{build}'/out", 'echo x > "x={build}"'):
            with self.subTest(command=command):
                err = self.err("break-run", "--run", command, work=work, code=2)
                self.assertIn("{build} goes in unquoted", err)
        self.assertFalse((work / "break-build").exists())
        self.run_helper("break-run", "--run", "echo x > {build}/out", work=work)
        self.assertEqual((work / "break-build" / "out").read_text(), "x\n")

    def test_a_quoted_build_runs_when_the_path_needs_no_quoting(self):
        self.broken()
        self.run_helper("break-run", "--run", 'echo x > "{build}/out"')
        self.assertEqual((self.work / "break-build" / "out").read_text(), "x\n")


class NoteAndTimesTest(Gated):
    def test_a_copied_template_note_gets_one_dash_and_times_reads_it(self):
        """F7"""
        self.base()
        self.run_helper("log", "run", "--note", "- qa pass: slices spec; 9 findings, 7 after merging.")
        self.assertIn("- qa pass: slices spec; 9 findings, 7 after merging.", self.decisions())
        self.assertIn("Findings in the final qa pass, after merging: 7.", self.out("times"))

    def test_plan_rulings_filed_under_run_are_counted(self):
        """F8"""
        self.base()
        self.run_helper("ruling", "3", "a", "--plan-fix")
        self.run_helper("ruling", "run", "b", "--plan-fix")
        self.run_helper("ruling", "run", "c", "--plan-fix")
        self.run_helper("ruling", "run", "d")
        out = self.out("times")
        self.assertIn("Plan rulings in all: 3, 2 of them under run.\n", out)


class ManyFilesTest(Gated):
    """F9a: more files than one batch of the helper's git calls."""

    def test_a_late_sorting_dirty_file_changes_the_fingerprint_and_the_gate_runs(self):
        names = ["f%03d" % i for i in range(150)]
        for name in names:
            (self.repo / name).write_text("one\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "many")
        for name in names:
            (self.repo / name).write_text("two\n")
        self.run_helper("gate")
        before = self.fingerprint()
        (self.repo / names[-1]).write_text("three\n")
        self.assertNotEqual(self.fingerprint(), before)
        self.assertIn("(ran,", self.out("gate"))

    def test_every_one_of_many_new_files_is_marked(self):
        for i in range(150):
            (self.repo / ("n%03d" % i)).write_text("n\n")
        self.assertIn("gate: marked 150 new files\n", self.out("gate"))
        self.assertEqual(self.git("ls-files", "--others", "--exclude-standard"), "")


class RedReceiptTest(Gated):
    def test_a_red_gate_read_from_a_receipt_is_recorded_red(self):
        """F9b"""
        self.rules("exit 3")
        self.base()
        self.run_helper("gate", code=3)
        self.assertIn("(receipt,", self.out("gate", code=3))
        self.run_helper("log", "3", "--complete", "ok")
        self.assertIn("gate exit 3; ok)", self.plan())


if __name__ == "__main__":
    unittest.main()
