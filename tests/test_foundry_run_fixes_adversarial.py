"""Gaps in the tests of fix batch 1 (F2, F3, F5, F6), in scratch repos.

Expected values come from the fix batch's own lines and rulings R24 and R25. No network.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_foundry_run_fixes as fixes  # noqa: E402


class FreshKilledTest(fixes.Gated):
    def test_a_killed_fresh_run_leaves_no_recorded_gate_and_no_receipt(self):
        """F2: a killed run reaches no clean-up line, so both go before the command starts."""
        flag = self.tmp / "kill"
        self.rules("if [ -e '%s' ]; then kill -KILL $PPID; fi" % flag)
        self.base()
        self.run_helper("gate")
        self.assertIn("gate", self.state()["tasks"]["3"])
        flag.write_text("")
        self.run_helper("gate", "--fresh", code=-9)
        self.assertNotIn("gate", self.state()["tasks"]["3"])
        self.assertEqual(self.receipts(), [])
        self.assertIn("no gate result", self.err("log", "3", "--complete", "ok", code=1))


class PackageDiffSettingsTest(fixes.Gated):
    def test_color_and_a_textconv_driver_do_not_reach_the_package(self):
        """F3: --no-color and --no-textconv, which the external-diff test doesn't reach."""
        self.base()
        self.git("config", "color.diff", "always")
        self.git("config", "diff.shout.textconv", "sed s/^/CONVERTED-/")
        (self.repo / ".git" / "info" / "attributes").write_text("src.txt diff=shout\n")
        (self.repo / "src.txt").write_text("two\n")
        self.run_helper("package", "3")
        text = (self.work / "task-3-diff.txt").read_text()
        self.assertNotIn("\x1b[", text)
        self.assertNotIn("CONVERTED-", text)
        self.assertIn("\n-one\n+two\n", text)


class ResumeUnreadableBaseTest(fixes.Gated):
    def test_a_recorded_base_git_cannot_resolve_is_refused_and_kept(self):
        """F5, R24: a recorded base that isn't HEAD is never replaced, readable or not."""
        self.base()
        state = self.state()
        state["tasks"]["3"]["base"] = "deadbee"
        (self.work / "state.json").write_text(json.dumps(state))
        self.assertIn("deadbee", self.err("base", "3", "--plan", "plan.md", "--resume", code=1))
        self.assertEqual(self.state()["tasks"]["3"]["base"], "deadbee")


class BuildFolderSingleQuoteTest(fixes.Gated):
    def test_a_quoted_build_is_refused_when_the_path_has_a_single_quote(self):
        """F6, R25: a single quote needs quoting as much as a space does."""
        work = self.tmp / "it's"
        work.mkdir()
        self.broken(work=work)
        err = self.err("break-run", "--run", 'echo x > "{build}/out"', work=work, code=2)
        self.assertIn("{build} goes in unquoted", err)
        self.run_helper("break-run", "--run", "echo x > {build}/out", work=work)
        self.assertEqual((work / "break-build" / "out").read_text(), "x\n")


if __name__ == "__main__":
    unittest.main()
