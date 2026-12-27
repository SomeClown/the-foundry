"""Adversarial tests for evals/timing.py: shell the reader can misread, and runs that must not reach a summary.

Every trace is made up (see test_timing.py for the helpers), so nothing waits,
starts a model session or reads a kept trace.

Standard library only.
"""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_timing import (GATE, GATES, ONE_FILE, SCRIPT, TEST, TIMINGS, TimingCase, Trace,  # noqa: E402
                         timing, worked_example)


def classes(command):
    gates = [timing.one_command(g, "--gate") for g in GATES]
    tests = [timing.one_command(TEST, "--test")]
    return [kind for kind, _ in timing.classify(timing.commands_run(command), gates, tests)]


class ReaderEdgeTest(unittest.TestCase):
    def test_an_arithmetic_shift_does_not_hide_the_gate_on_the_next_line(self):
        self.assertEqual(classes("echo $((1<<2))\n" + GATE), ["whole"])

    def test_an_arithmetic_shift_assignment_does_not_hide_the_gate(self):
        self.assertEqual(classes("(( mask <<= 1 ))\n" + GATE), ["whole"])

    def test_an_escaped_quote_in_an_ansi_c_string_does_not_hide_the_gate(self):
        self.assertEqual(classes("printf $'it\\'s\\n'; " + GATE), ["whole"])

    def test_two_heredocs_on_one_line_are_both_skipped(self):
        command = "cat <<A <<B > f\n%s\nA\n%s\nB\n%s" % (GATE, GATE, ONE_FILE)
        self.assertEqual(classes(command), ["chosen"])

    def test_an_unterminated_heredoc_or_quote_runs_nothing_that_follows(self):
        for command in ["cat <<'EOF' > f\n" + GATE, "echo 'oops; " + GATE, 'echo "oops; ' + GATE]:
            with self.subTest(command=command):
                self.assertEqual(classes(command), [])

    def test_a_heredoc_opened_inside_parentheses_is_still_only_text(self):
        self.assertEqual(classes("(cat <<EOF) > notes.md\n%s\nEOF\n" % GATE), [])

    def test_substitutions_nested_in_quotes_run_and_quoted_ones_do_not(self):
        nested = 'echo "a $(echo "b $(%s) c") d"' % ONE_FILE
        self.assertEqual(classes(nested), ["chosen"])
        for command in ["echo '$(%s)'" % GATE, 'echo "\\$(%s)"' % GATE, 'echo "\\`%s\\`"' % GATE]:
            with self.subTest(command=command):
                self.assertEqual(classes(command), [])


class TimeEdgeTest(TimingCase):
    def test_a_whole_and_a_chosen_run_in_one_message_share_no_second(self):
        t = Trace()
        one = t.use(0, "Bash", {"command": GATE})
        two = t.use(0, "Bash", {"command": ONE_FILE})
        t.result(10, two)
        t.result(30, one)
        run = self.measure(t)["run"]
        self.assertEqual((run["seconds"]["whole"], run["seconds"]["chosen"], run["agent_seconds"]), (30, 0, 30))
        self.assertEqual((run["whole_runs"], run["chosen_runs"]), (1, 1))

    def test_a_run_starting_as_a_task_ends_belongs_to_the_next_task_only(self):
        t = Trace()
        t.bash(0, 1, "N=1")
        t.commit(4, 1)
        t.bash(5, 15, GATE)
        t.commit(20, 2)
        tasks = self.measure(t)["tasks"]
        self.assertEqual([x["whole_runs"] for x in tasks], [0, 1])
        self.assertEqual([x["seconds"]["whole"] for x in tasks], [0, 10])
        self.assertEqual([x["working"] for x in tasks], [5, 16])

    def test_a_build_log_line_and_a_git_add_are_not_the_commit(self):
        t = Trace()
        t.bash(0, 1, "N=1")
        t.bash(2, 3, "cat >> plan.md <<'EOF'\nTask 1: complete\nEOF\ngit add -- plan.md")
        t.tool(4, 5, "Edit", {"file_path": "plan.md", "new_string": "Task 1: complete"})
        self.assertEqual(self.measure(t, tasks=1)["tasks"], ["not finished"])


class SummaryEdgeTest(TimingCase):
    def one_task(self, length):
        t = Trace()
        t.bash(0, 1, "N=1")
        t.commit(length - 1, 1)
        return t

    def test_the_summary_is_the_median_and_range_of_the_runs_seconds_per_task(self):
        path = self.results([self.one_task(n) for n in (80, 10, 40, 20)])
        proc = self.go(path, tasks=1)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("\nseconds per task: 30 (10 to 80)\n", proc.stdout)

    def test_a_run_with_an_unfinished_task_is_named_and_kept_out_of_the_row(self):
        short = Trace()
        short.bash(10, 11, "N=1")
        short.commit(1000, 1)
        path = self.results([worked_example() for _ in range(4)] + [short])
        proc = self.record(path)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("summary: 4 of 5 runs counted", proc.stdout)
        self.assertIn('-run4/trace.jsonl": not all 2 tasks finished', proc.stdout)
        self.assertIn("| 4 | 87.5 (87.5 to 87.5) |", self.rows()[0])

    def test_three_good_runs_and_an_errored_one_are_not_recorded(self):
        path = self.results(4)
        data = json.loads(path.read_text(encoding="utf-8"))
        data["cases"][0]["arms"]["with"][3]["error"] = ""
        path.write_text(json.dumps(data), encoding="utf-8")
        self.refused(self.record(path))
        self.assertEqual(self.card.read_text(encoding="utf-8"), TIMINGS)

    def test_commits_of_7_and_40_hex_digits_in_either_case_are_recorded(self):
        for commit, stored in [("ABCDEF1", "abcdef1"), ("A" * 40, "a" * 40)]:
            with self.subTest(commit=commit):
                proc = self.record(self.results(4), commit=commit)
                self.assertEqual(proc.returncode, 0, proc.stdout)
                self.assertIn("| %s |" % stored, self.card.read_text(encoding="utf-8"))

    def test_result_files_of_the_wrong_shape_are_refused(self):
        good = json.loads(self.results(1).read_text(encoding="utf-8"))
        shapes = {
            "plugins is a number": dict(good, suite={"plugins": 5}),
            "a case is a list": dict(good, cases=[[]]),
            "arms is a list": dict(good, cases=[{"name": "c", "arms": []}]),
            "cases is an object": dict(good, cases={}),
        }
        for name, shape in shapes.items():
            with self.subTest(shape=name):
                self.refused(self.go(self.write(shape, name="aggregate-result.json", folder="w")))
        path = self.dir / "w" / "aggregate-result.json"
        path.write_bytes(b"\xff\xfe{}")
        self.refused(self.go(path))

    def test_a_bad_start_time_on_an_ascii_terminal_still_exits_2(self):
        path = self.results(4, started="\u00e9")
        cmd = [sys.executable, "-B", str(SCRIPT), "--gate", GATE, "--test", TEST, "--tasks", "2", "--record",
               "--commit", "abc1234", "--timings", str(self.card), str(path)]
        proc = subprocess.run(cmd, capture_output=True, text=True, env=dict(os.environ, PYTHONIOENCODING="ascii"))
        self.refused(proc)


class EveryMeasureTest(TimingCase):
    def test_every_measure_is_printed_for_the_run_and_for_each_of_three_tasks(self):
        """AC-11: the measures of design section 8, Part 4."""
        t = worked_example()
        t.commit(188, 3)
        proc = self.go(self.write(t), tasks=3)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        report = proc.stdout.split("summary:")[0]
        blocks = report.split("\nTask ")
        self.assertEqual(len(blocks), 4, report)
        for block in blocks:
            for label in ["working: ", "model: ", "whole-suite: ", "chosen-test: ", "whole-suite runs: ",
                          "dispatches: ", "resumes: ", "agents at once: "]:
                with self.subTest(block=block[:12], label=label):
                    self.assertIn(label, block)


if __name__ == "__main__":
    unittest.main()
