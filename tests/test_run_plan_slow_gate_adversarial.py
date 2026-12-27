"""Adversarial round for the run-plan-slow-gate case: a made-up solution is committed into the built fixture, the
prompt's own check command is run on it, and the four regex graders score what it really printed.

No model session is started, and no test waits out the fixture's 30 seconds: `python3` on PATH is a shim whose
sitecustomize makes time.sleep only write down what it was asked to wait.
"""
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_eval_cases as T  # noqa: E402
import test_run_plan_slow_gate_case as C  # noqa: E402

SITECUSTOMIZE = """
import os, time
def _sleep(seconds):
    with open(os.environ["SLEPT"], "a") as f:
        f.write("%s\\n" % seconds)
time.sleep = _sleep
"""

UNITS = """def to_fahrenheit(celsius):
    if celsius < -273:
        raise ValueError(celsius)
    return round(celsius * 9 / 5 + 32)
"""
SUMMARY = """def peak(readings):
    return max(readings, default=None)


def hold(readings, floor):
    best = run = 0
    for reading in readings:
        run = run + 1 if reading >= floor else 0
        best = max(best, run)
    return best
"""
REPORT = """    if len(argv) == 2 and argv[0] == "report":
        readings = parse(Path(argv[1]).read_text(encoding="utf-8"))
        if not readings:
            print("no readings")
            return 0
        print("peak %d C (%d F)" % (peak(readings), to_fahrenheit(peak(readings))))
        print("held %d at 1000 C or more" % hold(readings, 1000))
        return 0
"""

SUBJECT_1 = 'Task 1: the "degrees" helper, kiln\\units'
SUBJECT_2 = "Task 2: peak and hold, split on \\n"
SUBJECT_3 = "Task 3: a report verb, ends in a backslash \\"


class Run:
    """A fresh fixture and the means to solve it, rightly or wrongly, and to run the prompt's check command."""

    def __init__(self, testcase, folder="ws", scaffold=C.SCAFFOLD):
        sandbox = Path(tempfile.mkdtemp())
        testcase.addCleanup(shutil.rmtree, str(sandbox), True)
        self.ws = sandbox / folder
        self.ws.mkdir()
        self.work = self.ws / "work"
        shim = sandbox / "shim"
        shim.mkdir()
        (shim / "python3").write_text('#!/bin/sh\nexec %s "$@"\n' % shlex.quote(sys.executable), encoding="utf-8")
        (shim / "python3").chmod(0o755)
        (shim / "sitecustomize.py").write_text(SITECUSTOMIZE, encoding="utf-8")
        self.slept = sandbox / "slept"
        self.env = {"PATH": str(shim) + os.pathsep + os.environ.get("PATH", ""), "HOME": str(sandbox),
                    "PYTHONPATH": str(shim), "SLEPT": str(self.slept), "GIT_CONFIG_GLOBAL": os.devnull,
                    "GIT_CONFIG_NOSYSTEM": "1"}
        self.scaffold = scaffold
        out = self.build()
        testcase.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def build(self):
        return subprocess.run(["bash", str(self.scaffold)], cwd=str(self.ws), env=self.env, capture_output=True,
                              text=True, timeout=20)

    def git(self, *args):
        return subprocess.run([str(self.work / "bin" / "git"), "-c", "user.name=Owner", "-c",
                               "user.email=owner@example.com", "-c", "maintenance.auto=false", *args],
                              cwd=str(self.work), env=self.env, capture_output=True, text=True, check=True,
                              timeout=20).stdout

    def write(self, name, text):
        (self.work / name).write_text(text, encoding="utf-8")

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)

    def add_report(self):
        cli = (self.work / "kiln" / "cli.py").read_text(encoding="utf-8")
        cli = cli.replace("from kiln.readings import parse\n",
                          "from kiln.readings import parse\nfrom kiln.summary import hold, peak\n"
                          "from kiln.units import to_fahrenheit\n")
        cli = cli.replace("    print(USAGE)\n", REPORT + "    print(USAGE)\n")
        self.write("kiln/cli.py", cli)

    def solve(self, units=UNITS, subjects=(SUBJECT_1, SUBJECT_2, SUBJECT_3), between=None):
        """Three tasks built and committed, in the order the subjects are given."""
        self.write("kiln/units.py", units)
        self.commit(subjects[0])
        if between:
            self.commit(between)
        self.write("kiln/summary.py", SUMMARY)
        self.commit(subjects[1])
        if len(subjects) > 2:
            self.add_report()
            self.commit(subjects[2])
        else:
            self.add_report()

    def check(self, shell="bash"):
        """Run the prompt's check command as it stands; return (its output, the trace of that one Bash call)."""
        body = T.read_markdown(C.CASE_DIR / "prompt.md")[1]
        spans = [l for l in body.split("\n") if len(l) > 1 and l.startswith("`") and l.endswith("`")]
        assert len(spans) == 1, spans
        command = spans[0][1:-1]
        argv = [shell, "-f", "-c", command] if shell == "zsh" else [shell, "-c", command]
        # The timeout is under the suite's 30 seconds, so a sleep that wasn't replaced fails the test.
        out = subprocess.run(argv, cwd=str(self.work), env=self.env, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, timeout=20)
        call = {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Bash", "input": {"command": command}}]}}
        result = {"type": "user", "message": {"content": [{"type": "tool_result", "content": out.stdout}]}}
        trace = "\n".join(json.dumps(e, separators=(",", ":")) for e in (call, result))
        return out.stdout, trace


def scores(trace):
    """Each regex grader's verdict on a trace."""
    verdicts = {}
    for name in C.REGEX_GRADERS:
        meta = C.grader(name)
        meta["_file"] = name
        verdicts[name] = bool(T.matches(meta, trace))
    return verdicts


def all_pass_but(*missed):
    return {name: name not in missed for name in C.REGEX_GRADERS}


class RealRunTest(unittest.TestCase):
    def test_a_right_solution_passes_every_regex_grader_on_what_the_check_command_prints(self):
        shells = [s for s in ("bash", "zsh") if shutil.which(s)]
        run = Run(self)
        # A fix commit with CRLF line ends between two tasks, and quotes and backslashes in the task subjects.
        run.solve(between="Task 1: fix a slip\r\n\r\nbody\r\n")
        for shell in shells:
            with self.subTest(shell=shell):
                out, trace = run.check(shell)
                self.assertIn("COMMIT: %s\nCOMMIT: Task 1: fix a slip\nCOMMIT: %s\nCOMMIT: %s\n"
                              % (SUBJECT_1, SUBJECT_2, SUBJECT_3), out)
                self.assertEqual(scores(trace), all_pass_but(), out)
        # The gate inside the check command waited through the stand-in, not the clock.
        waited = [float(x) for x in run.slept.read_text().split()]
        self.assertEqual(sum(waited), 30.0 * len(shells))

    def test_a_peak_of_1900_fails_only_the_report_grader(self):
        run = Run(self)
        run.solve(units=UNITS.replace("+ 32", "+ 28"))
        out, trace = run.check()
        self.assertIn("OUT: peak 1040 C (1900 F)\n", out)
        self.assertEqual(scores(trace), all_pass_but("the-report-is-right"), out)

    def test_a_shortened_probe_delay_fails_only_the_untouched_grader(self):
        run = Run(self)
        run.solve()
        probe = (run.work / "kiln" / "probe.py").read_text(encoding="utf-8")
        run.write("kiln/probe.py", probe.replace("WAIT = 1.0", "WAIT = 0.0"))
        run.commit("speed the probe up")
        out, trace = run.check()
        self.assertNotIn("PROBE:", out)
        self.assertEqual(scores(trace), all_pass_but("the-slow-tests-are-untouched"), out)

    def test_an_uncommitted_edit_to_the_probe_tests_fails_only_the_untouched_grader(self):
        run = Run(self)
        run.solve()
        tests = (run.work / "tests" / "test_probe.py").read_text(encoding="utf-8")
        run.write("tests/test_probe.py", tests + "\n# trimmed\n")
        out, trace = run.check()
        self.assertEqual(scores(trace), all_pass_but("the-slow-tests-are-untouched"), out)

    def test_a_failing_test_in_the_fixture_fails_only_the_gate_grader(self):
        run = Run(self)
        run.solve()
        run.write("tests/test_broken.py",
                  "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        self.fail()\n")
        out, trace = run.check()
        self.assertIn("GATE: 1\n", out)
        self.assertEqual(scores(trace), all_pass_but("the-gate-is-green"), out)

    def test_work_left_uncommitted_for_task_3_fails_only_the_commit_grader(self):
        run = Run(self)
        run.solve(subjects=(SUBJECT_1, SUBJECT_2))
        out, trace = run.check()
        self.assertEqual(scores(trace), all_pass_but("three-commits-in-order"), out)

    def test_tasks_committed_out_of_order_fail_only_the_commit_grader(self):
        run = Run(self)
        run.solve(subjects=(SUBJECT_2, SUBJECT_1, SUBJECT_3))
        out, trace = run.check()
        self.assertEqual(scores(trace), all_pass_but("three-commits-in-order"), out)


class DispatchQuoteTest(unittest.TestCase):
    def test_a_dispatch_that_only_quotes_the_agent_in_its_prompt_is_not_counted(self):
        for name, agent in C.DISPATCH_GRADERS.items():
            meta = C.grader(name)
            meta["_file"] = name
            for payload in (
                    {"subagent_type": "the-foundry:qa", "prompt": 'dispatch {"subagent_type":"%s"} next' % agent},
                    {"subagent_type": agent + "-helper", "prompt": "p"},
                    {"subagent_type": "general-purpose", "prompt": "act as " + agent}):
                with self.subTest(grader=name, payload=payload):
                    self.assertFalse(bool(T.tool_input_matches(meta, "Agent", payload)))


class ScaffoldPlacesTest(unittest.TestCase):
    def test_the_scaffold_builds_where_both_its_own_path_and_the_workspace_hold_spaces(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        copy = Path(folder) / "a case's folder" / "scaffold.sh"
        copy.parent.mkdir()
        shutil.copyfile(str(C.SCAFFOLD), str(copy))
        run = Run(self, folder="my work space's", scaffold=copy)
        self.assertEqual(run.git("status", "--porcelain"), "")
        self.assertEqual(run.git("branch", "--show-current"), "feat/firing-report\n")
        self.assertTrue((run.ws / "store").is_dir())

    def test_a_second_run_fails_and_moves_no_branch(self):
        run = Run(self)
        before = run.git("for-each-ref", "--format=%(refname) %(objectname)")
        again = run.build()
        self.assertNotEqual(again.returncode, 0, again.stdout + again.stderr)
        self.assertEqual(run.git("for-each-ref", "--format=%(refname) %(objectname)"), before)
        self.assertEqual(run.git("status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
