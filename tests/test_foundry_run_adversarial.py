"""Adversarial tests for run-plan's helper, skills/run-plan/scripts/foundry_run.py (Task 1).

Scratch repos only, built as tests/test_foundry_run.py builds them. Expected values come from
the Task 1 brief of the round A plan, or from a sum written out in the test. No network.
"""
import hashlib
import json
import os
import signal
import subprocess
import sys
import time
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_foundry_run as core  # noqa: E402


def load_helper():
    """The script as a module, for the one test that has to place a second writer by hand.
    Compiled here and not imported: an import would leave a __pycache__ under skills/."""
    module = types.ModuleType("foundry_run_under_test")
    exec(compile(core.SCRIPT.read_bytes(), str(core.SCRIPT), "exec"), module.__dict__)
    return module


class Scratch(core.Helper):
    def setUp(self):
        super().setUp()
        self.counter = self.tmp / "runs"

    def rules(self, text):
        (self.work / "rules.md").write_bytes(text.encode())

    def gate_line(self, tail="echo hello"):
        return f"Gate: echo run >> '{self.counter}'; {tail}\n"

    def runs(self):
        return len(self.counter.read_text().splitlines()) if self.counter.exists() else 0


class StampRaceTest(Scratch):
    def test_two_first_writers_leave_the_header_on_the_first_line(self):
        """Brief: stamps.tsv is the header line, then a line for every call. The second writer
        arrives between the first one's creating the file and its first write."""
        module = load_helper()
        real_open, second = os.open, []

        def open_then_let_the_other_in(path, flags, *args):
            fd = real_open(path, flags, *args)
            if flags & os.O_EXCL and not second:
                second.append(True)
                module.stamp(str(self.work), "2", "gate", "call")
            return fd

        with mock.patch.object(module.os, "open", open_then_let_the_other_in):
            module.stamp(str(self.work), "1", "base", "call")
        lines = (self.work / "stamps.tsv").read_text().splitlines()
        self.assertTrue(second, "the second writer never ran")
        self.assertEqual(len(lines), 3, lines)
        self.assertEqual(lines[0], core.HEADER, lines)


class NamesTest(Scratch):
    def test_a_name_holding_gone_and_a_line_break_reads_back(self):
        """AC-2, brief: after prints the differences from before's list. Nothing changed, so none."""
        self.base()
        (self.repo / "x gone\ny").write_text("x\n")
        self.run_helper("before", "3")
        self.assertEqual(self.out("after", "3"), "after: 0 differ\n")

    def test_shell_syntax_in_names_is_listed_and_never_run(self):
        """Testing Strategy: spaces, quotes, leading dashes, $(touch x). Three files, so three."""
        names = ["$(touch x)", "-rf", "a 'b' \"c\""]
        self.base()
        for name in names:
            (self.repo / name).write_text("n\n")
        self.assertEqual(self.out("before", "3"), "before: 3 files\n")
        self.assertEqual(self.out("after", "3"), "after: 0 differ\n")
        out = self.out("package", "3").splitlines()
        self.assertEqual(sorted(out[:-1]), sorted(names))
        self.assertTrue(out[-1].endswith("(3 files)"), out)
        self.assertFalse((self.repo / "x").exists())

    def test_a_work_folder_named_like_shell_syntax(self):
        """Brief: git and files are reached without a shell. The brief command names the path."""
        work = self.tmp / "-w $(touch x) 'q'"
        out = self.out("brief", "3", "--plan", "plan.md", work=work)
        self.assertEqual(out, f"{work}/task-3-brief.md (3 lines)\n")
        (work / "rules.md").write_text(self.gate_line())
        self.assertEqual(self.out("gate", work=work).splitlines()[0], "hello")
        self.assertIn("(receipt,", self.out("gate", work=work))
        self.assertEqual(self.runs(), 1)
        self.assertEqual(list(self.tmp.rglob("x")), [])


class TreeShapeTest(Scratch):
    def test_intent_to_add_is_listed_so_staging_after_it_changes_nothing(self):
        """Ruling R6: git lists an intent-to-add entry, so it counts as the staged file does."""
        (self.repo / "new.txt").write_text("n\n")
        untracked = self.fingerprint()
        self.git("add", "-N", "new.txt")
        listed = self.fingerprint()
        self.assertNotEqual(listed, untracked)
        self.git("add", "new.txt")
        self.assertEqual(self.fingerprint(), listed)

    def test_a_linked_worktree_goes_through_base_package_and_gate(self):
        """AC-2, AC-5: the top folder is the worktree's, and the main tree's edits are not its."""
        tree = self.tmp / "linked tree"
        self.git("worktree", "add", "-q", "-b", "side", str(tree))
        self.run_helper("base", "3", "--plan", "plan.md", cwd=tree)
        self.assertEqual(self.state()["tasks"]["3"]["base"], self.git("rev-parse", "--short", "HEAD"))
        (tree / "src.txt").write_text("linked\n")
        (self.repo / "only-in-main.txt").write_text("m\n")
        out = self.out("package", "3", cwd=tree).splitlines()
        self.assertEqual(out[0], "src.txt")
        self.assertTrue(out[1].endswith("(1 files)"), out)
        self.rules(self.gate_line("cat src.txt"))
        self.assertEqual(self.out("gate", cwd=tree).splitlines()[0], "linked")
        self.assertIn("(receipt,", self.out("gate", cwd=tree))
        self.assertEqual(self.runs(), 1)


class NoCommitTest(Scratch):
    def setUp(self):
        super().setUp()
        self.fresh = self.tmp / "fresh"
        self.git("init", "-q", str(self.fresh))
        (self.fresh / "plan.md").write_text("### Task 3: x\n")

    def test_base_refuses_and_records_nothing(self):
        """Brief: 1, did nothing, with the reason on stderr."""
        done = self.run_helper("base", "3", "--plan", "plan.md", cwd=self.fresh, code=1)
        self.assertNotIn(b"Traceback", done.stderr)
        self.assertTrue(done.stderr)
        self.assertFalse((self.work / "state.json").exists())

    def test_fingerprint_and_gate_still_work(self):
        """Brief's recipe and ruling R6 on the one untracked file: name, NUL, mode, space, blob,
        space, U, newline."""
        blob = subprocess.run(["git", "hash-object", "--", "plan.md"], cwd=self.fresh, env=self.env,
                              capture_output=True, check=True).stdout.strip()
        expected = hashlib.sha256(b"plan.md\x00100644 " + blob + b" U\n").hexdigest()
        self.assertEqual(self.out("fingerprint", cwd=self.fresh), expected + "\n")
        self.rules(self.gate_line())
        self.assertIn("(ran,", self.out("gate", cwd=self.fresh))
        self.assertIn("(receipt,", self.out("gate", cwd=self.fresh))
        self.assertEqual(self.runs(), 1)


class GateRulesTest(Scratch):
    def test_a_gate_line_inside_a_fence_counts_so_two_exit_2_and_run_nothing(self):
        """Brief: the one line that starts 'Gate: '; more than one exits 2."""
        self.rules(self.gate_line() + "```\n" + self.gate_line("echo fenced") + "```\n")
        self.assertIn("has 2", self.err("gate", code=2))
        self.assertEqual(self.runs(), 0)

    def test_a_crlf_rules_file_runs_the_command_without_the_carriage_return(self):
        """The command is the line's text; a kept CR would print 'hello\\r'."""
        self.rules("# Rules\r\n" + self.gate_line().replace("\n", "\r\n"))
        done = self.run_helper("gate")
        self.assertEqual(done.stdout.split(b"\n")[0], b"hello")


class GateReceiptTest(Scratch):
    def setUp(self):
        super().setUp()
        self.rules(self.gate_line())

    def receipt(self):
        found = list((self.work / "receipts").glob("*.json"))
        self.assertEqual(len(found), 1)
        return found[0]

    def test_a_receipt_that_is_cut_short_or_for_another_tree_is_not_trusted(self):
        """AC-5: after any doubt the gate runs; a receipt is v, tree, command, exit, ... (brief)."""
        self.run_helper("gate")
        good = json.loads(self.receipt().read_text())
        bad = {
            "cut short": self.receipt().read_text()[:20],
            "another tree": json.dumps(dict(good, tree="0" * 64)),
            "another command": json.dumps(dict(good, command="true")),
            "not an object": "[1]",
        }
        for expected_runs, (name, text) in enumerate(bad.items(), start=2):
            with self.subTest(receipt=name):
                self.receipt().write_text(text)
                done = self.run_helper("gate")
                self.assertIn(b"(ran,", done.stdout)
                self.assertNotIn(b"Traceback", done.stderr)
                self.assertEqual(self.runs(), expected_runs)

    def test_two_commands_keep_a_receipt_each(self):
        """Brief: the receipt's name is the hash of fingerprint, NUL, command (break B4).
        Commands one, two, one again: two runs, and the third call reads."""
        self.run_helper("gate")
        self.rules(self.gate_line("echo other"))
        self.run_helper("gate")
        self.rules(self.gate_line())
        self.assertIn("(receipt,", self.out("gate"))
        self.assertEqual(self.runs(), 2)

    def test_a_timeout_on_the_same_tree_leaves_no_passing_result_in_the_state(self):
        """Brief: a timeout is exit 124. The tree's latest run did not pass."""
        self.rules(f"Gate: test -e '{self.counter}' && sleep 30; echo run >> '{self.counter}'\n")
        self.base()
        self.run_helper("gate")
        self.assertEqual(self.state()["tasks"]["3"]["gate"]["exit"], 0)
        self.run_helper("gate", "--fresh", "--timeout", "1", code=124)
        self.assertNotEqual(self.state()["tasks"]["3"].get("gate", {}).get("exit"), 0)

    def test_a_gate_before_base_still_leaves_the_task_its_whole_record(self):
        """Brief's state.json: a task holds base, fix_rounds and held beside gate."""
        self.run_helper("gate", "--task", "4")
        self.base("4")
        task = self.state()["tasks"]["4"]
        self.assertEqual((task.get("fix_rounds"), task.get("held")), (0, False), task)

    def test_the_gate_still_runs_when_git_cannot_hash_a_file(self):
        """Brief: when the tree can't be fingerprinted, the gate still runs and files none."""
        self.git("config", "filter.broken.clean", "false")
        self.git("config", "filter.broken.required", "true")
        (self.repo / ".gitattributes").write_text("*.dat filter=broken\n")
        (self.repo / "a.dat").write_text("d\n")
        done = self.run_helper("gate", code=None)
        self.assertEqual((done.returncode, self.runs()), (0, 1), done.stderr)
        self.assertFalse((self.work / "receipts").exists())


def alive(pid):
    """Whether the process runs; one that has ended and waits to be reaped does not."""
    try:
        with open(f"/proc/{pid}/stat", "rb") as handle:
            return handle.read().rsplit(b") ", 1)[1][:1] not in (b"Z", b"X")
    except FileNotFoundError:
        if os.path.isdir("/proc/self"):
            return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


class GateSignalTest(Scratch):
    def terminate_a_running_gate(self):
        """Start a gate, SIGTERM the helper once the gate's child is up. (helper's code, child)."""
        pidfile = self.tmp / "pid"
        self.rules(f"Gate: sleep 30 & echo $! > '{pidfile}.new'; mv '{pidfile}.new' '{pidfile}'; wait\n")
        helper = subprocess.Popen([sys.executable, str(core.SCRIPT), "gate", "--work", str(self.work)],
                                  cwd=self.repo, env=self.env, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL)
        child = None
        try:
            until = time.monotonic() + 20
            while not pidfile.exists() and time.monotonic() < until:
                time.sleep(0.02)
            child = int(pidfile.read_text())
            helper.send_signal(signal.SIGTERM)
            code = helper.wait(20)
            while alive(child) and time.monotonic() < until:
                time.sleep(0.02)
            return code, alive(child)
        finally:
            if helper.poll() is None:
                helper.kill()
                helper.wait()
            if child and alive(child):
                os.kill(child, signal.SIGKILL)

    def test_a_terminated_helper_takes_the_gates_processes_with_it(self):
        """The gate runs in its own group (brief), so only the helper can end it: a caller's
        SIGTERM must not leave the gate's child running, nor its output file behind.
        The exit is the shell's for a signal: 128 + 15."""
        self.assertEqual(self.terminate_a_running_gate(), (128 + 15, False))
        self.assertEqual(list(self.work.glob("gate-*")), [])

    def test_the_stamp_of_a_terminated_gate_holds_the_code_it_exited_with(self):
        """Brief: detail holds exit=<n> (or ran exit=<n>) for the call."""
        code, _ = self.terminate_a_running_gate()
        self.assertEqual(self.stamps()[-1][5], f"exit={code}")


if __name__ == "__main__":
    unittest.main()
