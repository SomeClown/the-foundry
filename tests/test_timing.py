"""Tests for evals/timing.py: it turns a kept run-plan trace into timing figures.

Every trace here is made up: times are written in, so no test waits, starts a
model session or reads a kept trace.

Standard library only.
"""
import importlib.util
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "evals" / "timing.py"
HEADER = ("| Started (UTC) | Plugin | Commit | Claude Code | Session model | Case | Runs | Seconds per task | Model share "
          "| Whole-suite seconds | Chosen-test seconds | Whole-suite runs, by who | Dispatches | Resumes | Agents at once |")
RULE = "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"
TIMINGS = "# Timings\n\nIntro line.\n\n" + HEADER + "\n" + RULE + "\n"

GATE = "python3 -B -m unittest discover -s tests -q"
GATES = [GATE, "python3 -m unittest discover", "python3 -m unittest", "python3 -m unittest discover tests"]
TEST = "python3 -m unittest"
ONE_FILE = "python3 -B -m unittest tests.test_units -q"
EPOCH = datetime(2026, 1, 1, tzinfo=timezone.utc)


def load():
    spec = importlib.util.spec_from_file_location("timing", str(SCRIPT))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


timing = load()


def at(seconds):
    return (EPOCH + timedelta(seconds=seconds)).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Trace:
    """A made-up trace.jsonl: events in the order they are added, each at a time in seconds."""

    def __init__(self, model="claude-test", version="9.9.9"):
        self.events = []
        self.calls = 0
        self.add({"type": "system", "subtype": "init", "model": model, "claude_code_version": version, "written_at": at(0)})

    def add(self, event):
        self.events.append(event)

    def message(self, kind, time, content, agent=None, parent=None):
        event = {"type": kind, "message": {"content": content}, "timestamp": at(time), "parent_tool_use_id": parent}
        if agent:
            event["agent_id"] = agent
        self.add(event)

    def use(self, time, name, data, agent=None, parent=None):
        self.calls += 1
        ident = "toolu_%d" % self.calls
        self.message("assistant", time, [{"type": "tool_use", "id": ident, "name": name, "input": data}], agent, parent)
        return ident

    def result(self, time, ident, content="", agent=None, parent=None, error=False):
        block = {"type": "tool_result", "tool_use_id": ident, "content": content, "is_error": error}
        self.message("user", time, [block], agent, parent)

    def tool(self, start, end, name, data, content="", agent=None, parent=None, error=False):
        ident = self.use(start, name, data, agent, parent)
        self.result(end, ident, content, agent, parent, error)
        return ident

    def bash(self, start, end, command, **more):
        background = more.pop("background", False)
        data = {"command": command}
        if background:
            data["run_in_background"] = True
        return self.tool(start, end, "Bash", data, **more)

    def says(self, time, agent=None, parent=None, text="ok"):
        self.message("assistant", time, [{"type": "text", "text": text}], agent, parent)

    def told(self, time, agent, parent):
        self.message("user", time, [{"type": "text", "text": "go"}], agent, parent)

    def notify(self, time, task_id, ident):
        self.add({"type": "system", "subtype": "task_notification", "task_id": task_id, "tool_use_id": ident,
                  "written_at": at(time)})

    def commit(self, time, task, **more):
        return self.bash(time, time + 1, './bin/git commit -q -m "Task %d: work"' % task, **more)

    def text(self):
        return "".join(json.dumps(e) + "\n" for e in self.events)


def worked_example():
    t = Trace()
    t.bash(10, 11, "N=1; cat task-$N-brief.md")
    d1 = t.use(21, "Agent", {"subagent_type": "the-foundry:implement", "prompt": "read task-1-brief.md"})
    t.told(21, "a1", d1)
    t.bash(31, 36, ONE_FILE, agent="a1", parent=d1)
    t.bash(46, 76, GATE, agent="a1", parent=d1)
    t.says(81, "a1", d1)
    t.result(81, d1)
    t.bash(91, 121, GATE)
    t.commit(126, 1)
    d2 = t.use(137, "Agent", {"subagent_type": "the-foundry:test-engineer", "name": "tess", "prompt": "test it"})
    t.told(137, "a2", d2)
    t.tool(147, 148, "Edit", {"file_path": "x.py"}, agent="a2", parent=d2)
    t.says(158, "a2", d2)
    t.result(158, d2)
    send = t.tool(168, 169, "SendMessage", {"to": "a2", "message": "again"})
    t.told(169, "a2", d2)
    t.says(179, "a2", d2)
    t.notify(179, "a2", send)
    t.commit(184, 2)
    t.says(190)
    return t


def pair_trace():
    """One task run as a pair: one message sends the builder and the tester, whose calls start in its copy; a fresh
    second tester follows them."""
    copy_run = "cd '/w/copies/task-1' && python3 -B -m unittest tests.test_units_edges -q"
    t = Trace()
    t.bash(5, 6, "cat task-1-brief.md")
    sent = []
    for kind in ("implement", "test-engineer"):
        sent.append(t.use(10, "Agent", {"subagent_type": "the-foundry:" + kind, "prompt": "task 1"}))
        t.events[-1]["message"]["id"] = "msg_1"
    build, first = sent
    t.told(11, "a1", build)
    t.told(11, "a2", first)
    t.bash(20, 30, copy_run, agent="a2", parent=first)
    t.bash(21, 31, ONE_FILE, agent="a1", parent=build)
    t.says(41, "a2", first)
    t.result(41, first)
    t.bash(41, 71, GATE, agent="a1", parent=build)
    t.says(81, "a1", build)
    t.result(81, build)
    second = t.use(91, "Agent", {"subagent_type": "the-foundry:test-engineer", "prompt": "second half"})
    t.told(92, "a3", second)
    t.bash(102, 132, GATE, agent="a3", parent=second)
    t.says(142, "a3", second)
    t.result(142, second)
    t.commit(152, 1)
    t.says(160)
    return t


class PairTraceTest(unittest.TestCase):
    """A builder and a tester at work at once, as run-plan sends them."""

    def test_the_figures_of_one_task_run_as_a_pair(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trace.jsonl"
            path.write_text(pair_trace().text(), encoding="utf-8")
            result = timing.measure(str(path), [timing.one_command(g, "--gate") for g in GATES],
                                    [timing.one_command(TEST, "--test")], 1)
        run = result["run"]
        # Agents' stretches: a1 11 to 81 (70 s), a2 11 to 41 (30 s), a3 92 to 142 (50 s): 150 s of work while
        # 120 s had an agent working (11 to 81 and 92 to 142).
        self.assertEqual((run["worked"], run["busy"], run["at_once"]), (150, 120, 1.25))
        self.assertEqual((run["dispatches"], run["resumes"]), (3, 0))
        # The copy's run (a2, 10 s) and the builder's one-file run.
        self.assertEqual((run["chosen_runs"], run["whole_runs"]), (2, 2))
        self.assertEqual([(who, whole, order) for who, whole, order in run["who"]],
                         [("session", 0, []),
                          ("the-foundry:implement", 1, ["chosen", "whole"]),
                          ("the-foundry:test-engineer", 0, ["chosen"]),
                          ("the-foundry:test-engineer", 1, ["whole"])])
        self.assertEqual(result["tasks"][0]["dispatches"], 3)

    def test_the_docstring_and_the_readme_say_a_run_in_a_copy_counts(self):
        sentence = ("A test run made in a copy of the tree counts like one in the main tree: "
                    "the script goes by the command, not the folder.")
        readme = (ROOT / "evals" / "README.md").read_text(encoding="utf-8")
        for name, text in (("the docstring", timing.__doc__.split("Limits:")[1]),
                           ("evals/README.md", readme.split("\nThe limits:\n")[1].split("\n## ")[0])):
            with self.subTest(where=name):
                self.assertIn(sentence, " ".join(text.split()))


class TimingCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name).resolve()
        self.card = self.dir / "TIMING.md"
        self.card.write_text(TIMINGS, encoding="utf-8")

    def write(self, data, name="trace.jsonl", folder=None):
        base = self.dir if folder is None else self.dir / folder
        base.mkdir(parents=True, exist_ok=True)
        path = base / name
        if isinstance(data, Trace):
            data = data.text()
        elif not isinstance(data, str):
            data = json.dumps(data)
        path.write_text(data, encoding="utf-8")
        return path

    def measure(self, trace, tasks=2):
        gates = [timing.one_command(g, "--gate") for g in GATES]
        tests = [timing.one_command(TEST, "--test")]
        return timing.measure(str(self.write(trace)), gates, tests, tasks)

    def go(self, *args, tasks=2, gates=GATES, tests=(TEST,)):
        cmd = [sys.executable, "-B", str(SCRIPT)]
        for g in gates:
            cmd += ["--gate", g]
        for t in tests:
            cmd += ["--test", t]
        if tasks is not None:
            cmd += ["--tasks", str(tasks)]
        cmd += [str(a) for a in args]
        return subprocess.run(cmd, capture_output=True, text=True, cwd=str(self.dir))

    def refused(self, proc):
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertTrue(proc.stdout.startswith("CAN'T TIME: "), proc.stdout)
        self.assertEqual(len(proc.stdout.splitlines()), 1, proc.stdout)

    def results(self, runs, case="slow-gate", version="3.6.0", claude="2.1.0", started="2026-01-02T03:04:05.000Z",
                folder=None, models=None):
        """An aggregate-result.json over `runs` runs of the worked example, or of the Traces given."""
        traces = [worked_example() for _ in range(runs)] if isinstance(runs, int) else runs
        entries = []
        for n, trace in enumerate(traces):
            path = self.write(trace, folder="%s-run%d" % (folder or "f", n))
            entries.append({"error": None, "tracePath": str(path), "graders": []})
        data = {"schemaVersion": 1, "claudeVersion": claude, "startedAt": started,
                "suite": {"plugins": [{"name": "the-foundry", "version": version}]},
                "cases": [{"name": case, "arms": {"with": entries}}]}
        return self.write(data, name="aggregate-result.json", folder=folder)

    def record(self, *paths, commit="abc1234", **more):
        args = ["--record", "--timings", self.card]
        if commit is not None:
            args += ["--commit", commit]
        return self.go(*(args + list(paths)), **more)

    def rows(self):
        return [l for l in self.card.read_text(encoding="utf-8").splitlines() if l.startswith("| 20")]


class ShellReaderTest(unittest.TestCase):
    TABLE = [
        ("python3 -B -m unittest discover -s tests -q", ["whole"]),
        ('set -o pipefail; { python3 -B -m unittest discover -s tests -q; } 2>&1 | tail -40; echo "gate exit=$?"', ["whole"]),
        ("cd work && timeout 120 /usr/bin/python3 -m unittest discover -s tests -v 2>&1 | tail -5", ["whole"]),
        ('OUT=$(python3 -B -m unittest discover -s tests 2>&1); echo "$OUT" | tail -3', ["whole"]),
        ("bash -c 'python3 -B -m unittest discover -s tests -q'", ["whole"]),
        ("until python3 -B -m unittest discover -s tests -q; do sleep 5; done", ["whole"]),
        ("python3 -B -m unittest tests.test_units -q", ["chosen"]),
        ("python3 -B -m unittest discover -s tests -p 'test_units.py' -q", ["chosen"]),
        ("for i in 1 2 3 4 5; do python3 -B -m unittest tests.test_units -q || break; done", ["chosen"]),
        ("python3 -B -m unittest tests.test_units -q && python3 -B -m unittest discover -s tests -q", ["chosen", "whole"]),
        ("cat > r.md <<EOF && python3 -B -m unittest tests.test_units\npython3 -B -m unittest discover -s tests -q\nEOF",
         ["chosen"]),
        ("cat <<-'EOF' > a\n\tpython3 -m unittest\n\tEOF\npython3 -m unittest tests.test_probe", ["chosen"]),
        ("cat > report.md <<'EOF'\nVerified: ran ... (exit 0)\npython3 -B -m unittest discover -s tests -q\nEOF", []),
        ("./bin/git commit -q -m \"$(cat <<'EOF'\nTask 1: units (it's done)\n\n"
         "python3 -B -m unittest discover -s tests -q exits 0\nEOF\n)\"", []),
        ('grep -rn "python3 -B -m unittest discover -s tests -q" CLAUDE.md', []),
        ("echo 'python3 -B -m unittest discover -s tests -q' >> notes.md", []),
        ("# python3 -B -m unittest discover -s tests -q\nls", []),
        ("python3 - <<'PY'\nimport subprocess\nsubprocess.run(['python3','-m','unittest'])\nPY", []),
    ]

    def classes(self, command):
        gates = [timing.one_command(g, "--gate") for g in GATES]
        return [kind for kind, _ in timing.classify(timing.commands_run(command), gates, [timing.one_command(TEST, "--test")])]

    def test_the_eighteen_lines_of_the_plans_table(self):
        self.assertEqual(len(self.TABLE), 18)
        for command, expected in self.TABLE:
            with self.subTest(command=command):
                self.assertEqual(self.classes(command), expected)

    def test_unittest_named_only_inside_a_heredoc_is_not_a_test_run(self):
        self.assertEqual(self.classes("cat > notes.md <<'EOF'\npython3 -m unittest\nEOF"), [])

    def test_python_by_any_version_name_is_python(self):
        self.assertEqual(self.classes("/opt/x/python3.12 -m unittest discover"), ["whole"])


HELPER = "python3 /opt/foundry/skills/run-plan/scripts/foundry_run.py"
RECEIPT = "Ran 3 tests\nOK\ngate exit=0 (receipt, 2026-01-02T03:04:05Z)"


class HelperCommandTest(TimingCase):
    """The run-plan helper's `gate` and `break-run --run`, as a trace holds them."""

    def run_of(self, command, output):
        t = Trace()
        t.bash(10, 40, command, content=output)
        return self.measure(t)["run"]

    def test_a_gate_that_ran_is_a_whole_suite_run(self):
        """AC-5"""
        for command in (HELPER + " gate --task 1 --work /w", "cd r && " + HELPER + " gate --work /w | tail -3",
                        "python3 -B /x/foundry_run.py gate --work /w"):
            with self.subTest(command=command):
                run = self.run_of(command, "OK\ngate exit=0 (ran, 30.0s)")
                self.assertEqual((run["whole_runs"], run["chosen_runs"], run["seconds"]["whole"]), (1, 0, 30))

    def test_a_receipt_that_was_read_is_neither_kind(self):
        """AC-5"""
        run = self.run_of(HELPER + " gate --task 1 --work /w", RECEIPT)
        self.assertEqual((run["whole_runs"], run["chosen_runs"]), (0, 0))
        self.assertEqual((run["seconds"]["whole"], run["seconds"]["chosen"], run["seconds"]["other"]), (0, 0, 30))

    def test_a_break_run_with_run_is_a_chosen_test_run(self):
        command = HELPER + " break-run --work /w --run 'python3 -m unittest tests.test_units -q'"
        run = self.run_of(command, "break-run exit=1")
        self.assertEqual((run["whole_runs"], run["chosen_runs"], run["seconds"]["chosen"]), (0, 1, 30))

    def test_the_helpers_other_calls_run_no_tests(self):
        for command in (HELPER + " break-run --work /w --start a.py", HELPER + " break-run --work /w --end",
                        HELPER + " package 1 --work /w", "python3 /x/other.py gate", "cat /x/foundry_run.py gate"):
            with self.subTest(command=command):
                run = self.run_of(command, "")
                self.assertEqual((run["whole_runs"], run["chosen_runs"]), (0, 0))


class HelperCommandAdversarialTest(TimingCase):
    """Task 3's sentence for timing.py: Python, a first argument ending /foundry_run.py, then `gate` is a whole-suite
    run unless the output has a `gate exit=<n> (receipt, ...)` line; `break-run` with `--run` is a chosen-test run."""

    RAN = "gate exit=0 (ran, 30.0s)"

    def counts(self, command, output, **more):
        t = Trace()
        t.bash(10, 40, command, content=output, **more)
        run = self.measure(t)["run"]
        return run["whole_runs"], run["chosen_runs"]

    def test_a_helper_path_with_spaces_or_quote_marks_is_still_seen(self):
        """AC-5"""
        for command in ('python3 "/Users/a b/plug in/scripts/foundry_run.py" gate --work \'/w d\'',
                        "python3 '/Users/a b/scripts/foundry_run.py' gate --work /w",
                        'python3 "/Users/o\'brien/scripts/foundry_run.py" gate --work /w',
                        "python3 /Users/a\\ b/scripts/foundry_run.py gate --work /w",
                        "cd r && timeout 600 /usr/bin/python3.9 /p/scripts/foundry_run.py gate --work /w 2>&1"):
            with self.subTest(command=command):
                self.assertEqual(self.counts(command, self.RAN), (1, 0))

    def test_another_script_or_program_with_the_same_words_is_not_seen(self):
        for command in ("python3 /x/my_foundry_run.py gate", "python3 /x/foundry_run.py.bak gate",
                        "echo python3 /x/foundry_run.py gate", "python3 /x/tool.py /x/foundry_run.py gate",
                        "git log -- /x/foundry_run.py gate"):
            with self.subTest(command=command):
                self.assertEqual(self.counts(command, self.RAN), (0, 0))

    def test_gate_with_read_or_fresh(self):
        """AC-5: a receipt line makes it neither; any other output, by the brief's rule, a whole-suite run."""
        for flag, output, whole in (
            ("--fresh", self.RAN, 1),
            ("--read", "gate exit=0 (receipt, 2026-01-02T03:04:05Z)", 0),
            ("--read", "no receipt for this tree", 1),  # the docstring's stated limit
        ):
            with self.subTest(flag=flag, output=output):
                self.assertEqual(self.counts(HELPER + " gate %s --work /w" % flag, output), (whole, 0))

    def test_a_receipt_line_among_stderr_or_in_a_red_result_is_read(self):
        """AC-5: a trace's result holds both streams, and a red receipt comes back as an error."""
        line = "gate exit=%d (receipt, 2026-01-02T03:04:05Z)"
        for output, error in (
            ("warning: something on stderr\n" + line % 0, False),
            (line % 0 + "\nwarning: something on stderr", False),
            (line % 0 + "\r\n", False),
            ([{"type": "text", "text": "FAILED"}, {"type": "text", "text": line % 1}], True),
            ("Exit code 1\nFAILED (failures=1)\n" + line % 1, True),
        ):
            with self.subTest(output=output):
                self.assertEqual(self.counts(HELPER + " gate --work /w", output, error=error), (0, 0))

    def test_a_receipt_quoted_inside_another_line_does_not_hide_a_run(self):
        """AC-5: the rule is a line of its own."""
        for output in ('AssertionError: "gate exit=0 (receipt, x)" != ""\n' + self.RAN,
                       "gate exit=0 (receipt, x) was expected\n" + self.RAN):
            with self.subTest(output=output):
                self.assertEqual(self.counts(HELPER + " gate --work /w", output), (1, 0))

    def test_two_gate_calls_in_one_command_count_as_two_suite_commands_do(self):
        """AC-5: held against what two plain whole-suite commands in one call give."""
        two = HELPER + " gate --fresh --work /w; " + HELPER + " gate --fresh --work /w"
        self.assertEqual(self.counts(two, self.RAN + "\n" + self.RAN), self.counts(GATE + "; " + GATE, "OK"))
        self.assertNotEqual(self.counts(two, self.RAN), (0, 0))

    def test_two_gate_calls_where_one_read_a_receipt_are_neither_kind(self):
        """AC-5: the brief's rule is per call's output, and the docstring says so: the run that did happen is lost."""
        two = HELPER + " gate --work /w && " + HELPER + " gate --work /w"
        self.assertEqual(self.counts(two, self.RAN + "\ngate exit=0 (receipt, 2026-01-02T03:04:05Z)"), (0, 0))

    def test_break_run_with_a_whole_suite_command_is_a_chosen_run_only(self):
        for form in ("--run %s", "--run=%s", "--timeout 60 --run %s"):
            with self.subTest(form=form):
                command = HELPER + " break-run --work /w " + form % shlex.quote(GATE)
                self.assertEqual(self.counts(command, "break exit=1"), (0, 1))


class WorkedExampleTest(TimingCase):
    """AC-11: the measures of design section 8, Part 4, for the run and for each task."""

    def test_task_one(self):
        block = self.measure(worked_example())["tasks"][0]
        self.assertEqual(block["working"], 117)
        self.assertEqual(block["agent_seconds"], 117)
        self.assertEqual(block["seconds"], {"model": 50, "whole": 60, "chosen": 5, "other": 2, "waiting": 0})
        self.assertEqual((block["whole_runs"], block["chosen_runs"]), (2, 1))
        self.assertEqual((block["dispatches"], block["resumes"]), (1, 0))
        self.assertEqual(block["who"], [("session", 1, ["whole"]), ("the-foundry:implement", 1, ["chosen", "whole"])])

    def test_task_two(self):
        block = self.measure(worked_example())["tasks"][1]
        self.assertEqual((block["working"], block["agent_seconds"]), (58, 58))
        self.assertEqual(block["seconds"], {"model": 55, "whole": 0, "chosen": 0, "other": 3, "waiting": 0})
        self.assertEqual(block["session_waiting"], 10)
        self.assertEqual((block["whole_runs"], block["dispatches"], block["resumes"]), (0, 1, 1))
        self.assertEqual(block["who"], [("session", 0, []), ("the-foundry:test-engineer", 0, ["edit"])])

    def test_the_run(self):
        run = self.measure(worked_example())["run"]
        self.assertEqual(run["working"], 190)
        self.assertEqual(round(run["at_once"], 2), 1.00)

    def test_the_printed_figures(self):
        proc = self.go(self.write(worked_example()))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        out = proc.stdout
        for line in [
            'session model: "claude-test"', "working: 117 s; agent-seconds: 117 s", "model: 50 s (43%)",
            "model: 55 s (95%)", "waiting: 0 s (0%)", "session waiting: 10 s, outside agent-seconds",
            "working: 190 s", "agents at once: 1.00", '"the-foundry:implement": whole-suite 1; order: chosen, whole',
            '"the-foundry:test-engineer": whole-suite 0; order: edit', "session: whole-suite 1; order: whole",
            "1 of 1 runs counted", "seconds per task: 87.5 (87.5 to 87.5)",
        ]:
            self.assertIn(line, out)

    def test_the_shares_are_of_the_time_they_divide_and_add_to_the_whole(self):
        result = self.measure(worked_example())
        for block in [result["run"]] + result["tasks"]:
            self.assertEqual(sum(block["seconds"].values()), block["agent_seconds"])
        out = self.go(self.write(worked_example())).stdout
        self.assertIn("session waiting seconds: 5 (5 to 5)", out)
        self.assertIn("\nwaiting seconds: 0 (0 to 0)", out)

    def test_an_agents_own_waiting_keeps_its_share(self):
        t = Trace()
        d = t.use(0, "Agent", {"subagent_type": "x"})
        t.told(0, "a", d)
        t.told(10, "a", d)
        t.says(20, "a", d)
        t.result(20, d)
        run = self.measure(t)["run"]
        self.assertEqual((run["seconds"]["waiting"], run["session_waiting"], run["agent_seconds"]), (10, 0, 20))

    def test_two_agents_that_overlap(self):
        t = Trace()
        a = t.use(0, "Agent", {"subagent_type": "x"})
        b = t.use(0, "Agent", {"subagent_type": "y"})
        t.told(0, "a", a)
        t.told(5, "b", b)
        t.says(10, "a", a)
        t.says(15, "b", b)
        t.result(15, a)
        t.result(15, b)
        self.assertEqual(round(self.measure(t)["run"]["at_once"], 2), 1.33)

    def test_the_api_time_line(self):
        t = worked_example()
        t.add({"type": "result", "duration_api_ms": 105500, "written_at": at(190)})
        out = self.go(self.write(t)).stdout
        self.assertIn("API time: 105.5 s, model time by this script: 120 s", out)


class TraceRulesTest(TimingCase):
    def test_a_resume_by_the_dispatch_name_and_by_id(self):
        for to, resumes in [("a2", 1), ("tess", 1), ("nobody", 0)]:
            with self.subTest(to=to):
                t = worked_example()
                for e in t.events:
                    for block in e.get("message", {}).get("content", []):
                        if block.get("name") == "SendMessage":
                            block["input"]["to"] = to
                self.assertEqual(self.measure(t)["run"]["resumes"], resumes)

    def test_the_gap_before_a_resume_is_not_the_agents_time(self):
        run = self.measure(worked_example())["run"]
        # a1 works 60 s; a2 21 s, then 10 s after the resume; the session 190 less 81 in Agent calls and 10 waiting
        self.assertEqual(run["agent_seconds"], 60 + 31 + 99)

    def test_a_message_to_an_agent_still_inside_a_call_loses_none_of_it(self):
        t = Trace()
        d = t.use(0, "Agent", {"subagent_type": "x", "run_in_background": True})
        t.result(1, d)
        t.told(1, "a", d)
        call = t.use(2, "Bash", {"command": GATE}, agent="a", parent=d)
        t.tool(10, 11, "SendMessage", {"to": "a"})
        t.result(32, call, agent="a", parent=d)
        t.says(33, "a", d)
        self.assertEqual(self.measure(t)["run"]["seconds"]["whole"], 30)

    def test_an_agents_last_stretch_ends_at_its_task_notification(self):
        """A real trace holds no event for an agent's final report, so its time ends at the notification."""
        t = Trace()
        d = t.use(0, "Agent", {"subagent_type": "x"})
        t.told(0, "a", d)
        t.bash(5, 6, "ls", agent="a", parent=d)
        t.notify(26, "a", d)
        t.result(26, d)
        run = self.measure(t)["run"]
        self.assertEqual(run["seconds"]["model"], 25)
        self.assertEqual(run["agent_seconds"], 26)

    def test_an_agent_that_is_dispatched_but_never_speaks(self):
        t = Trace()
        t.bash(1, 2, "N=1")
        d = t.use(3, "Agent", {"subagent_type": "x"})
        t.result(4, d)
        t.commit(5, 1)
        block = self.measure(t, tasks=1)["tasks"][0]
        self.assertEqual((block["dispatches"], block["who"][1]), (1, ("x", 0, [])))

    def test_a_background_test_run_adds_no_test_time(self):
        t = Trace()
        t.bash(10, 40, GATE, background=True)
        t.bash(50, 55, "sleep 5")
        run = self.measure(t)["run"]
        self.assertEqual(run["background"], 1)
        self.assertEqual((run["whole_runs"], run["seconds"]["whole"], run["seconds"]["other"]), (0, 0, 35))
        self.assertEqual(run["sleeps"], 1)
        self.assertEqual(run["who"][0], ("session", 0, ["background whole"]))

    def test_parallel_calls_do_not_count_their_time_twice(self):
        t = Trace()
        one = t.use(0, "Bash", {"command": GATE})
        two = t.use(0, "Read", {"file_path": "x"})
        t.result(10, two)
        t.result(30, one)
        run = self.measure(t)["run"]
        self.assertEqual((run["seconds"]["whole"], run["seconds"]["other"], run["agent_seconds"]), (30, 0, 30))

    def test_a_call_with_no_result_adds_no_tool_time(self):
        t = Trace()
        t.use(5, "Bash", {"command": GATE})
        t.says(20)
        run = self.measure(t)["run"]
        self.assertEqual((run["seconds"]["model"], run["seconds"]["whole"], run["whole_runs"]), (20, 0, 1))

    def test_events_out_of_order_and_without_a_time(self):
        t = worked_example()
        t.events.reverse()
        t.add({"type": "system", "subtype": "thinking_tokens"})
        t.add({"type": "system", "subtype": "task_progress", "written_at": at(999)})
        t.add({"type": "rate_limit_event", "written_at": at(999)})
        self.assertEqual(self.measure(t)["tasks"][0]["seconds"]["model"], 50)
        self.assertEqual(self.measure(t)["run"]["working"], 190)


class TaskTest(TimingCase):
    def test_a_task_with_no_commit_is_not_finished(self):
        t = Trace()
        t.bash(1, 2, "cat task-1-brief.md")
        t.commit(3, 1)
        t.says(9)
        result = self.measure(t)
        self.assertEqual(result["tasks"][0]["working"], 3)
        self.assertEqual(result["tasks"][1], "not finished")
        self.assertIn("Task 2: not finished", self.go(self.write(t)).stdout)

    def test_a_trace_with_no_task_still_has_the_runs_figures(self):
        t = Trace()
        t.says(9)
        result = self.measure(t)
        self.assertEqual(result["run"]["working"], 9)
        self.assertEqual(result["tasks"], ["not finished", "not finished"])

    def end_of_task_one(self, *commits):
        t = Trace()
        t.bash(1, 2, "N=1")
        for start, command, content, error in commits:
            t.bash(start, start + 1, command, content=content, error=error)
        block = self.measure(t, tasks=1)["tasks"][0]
        return block if isinstance(block, str) else block["working"] + 1

    def test_what_counts_as_the_commit(self):
        heredoc = "git commit -q -m \"$(cat <<'EOF'\nTask 1: it's done\nEOF\n)\""
        output = [{"type": "text", "text": "[feat/x 1a2b3c4] Task 1: units\n 1 file changed"}]
        self.assertEqual(self.end_of_task_one((5, heredoc, "", False)), 6)
        self.assertEqual(self.end_of_task_one((5, "$G commit -m x", output, False)), 6)
        self.assertEqual(self.end_of_task_one((5, "git commit -m 'Task 1: a'", "", True),
                                              (7, "git commit -m 'Task 1: a'", "", False)), 8)
        for command in ["echo 'Task 1: commit done' >> log.md", "cat <<EOF > log\nTask 1: git commit\nEOF",
                        "git log --grep 'Task 1:'", "git commit -m 'Task 10: a'", "git commit -m 'after Task 1: a'"]:
            with self.subTest(command=command):
                self.assertEqual(self.end_of_task_one((5, command, "", False)), "not finished")


class SummaryTest(TimingCase):
    def test_median_and_range(self):
        self.assertEqual(timing.spread([300, 320, 340, 400]), "330 (300 to 400)")

    def test_an_errored_run_is_named_and_left_out(self):
        path = self.results(2)
        data = json.loads(path.read_text(encoding="utf-8"))
        data["cases"][0]["arms"]["with"][1]["error"] = "timed out"
        data["cases"][0]["arms"]["with"].append({"error": "died early", "tracePath": None})
        path.write_text(json.dumps(data), encoding="utf-8")
        proc = self.go(path)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("1 of 3 runs counted", proc.stdout)
        self.assertIn('"timed out"', proc.stdout)
        self.assertIn('"died early"', proc.stdout)

    def test_a_folder_holding_a_result_file(self):
        path = self.results(1, folder="out")
        self.assertIn("1 of 1 runs counted", self.go(path.parent).stdout)


class RecordTest(TimingCase):
    def test_one_row_from_four_runs(self):
        proc = self.record(self.results(4))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(self.rows(), [
            "| 2026-01-02 03:04 | 3.6.0 | abc1234 | 2.1.0 | claude-test | slow-gate | 4 | 87.5 (87.5 to 87.5) "
            "| 60% (60% to 60%) | 30 (30 to 30) | 2.5 (2.5 to 2.5) "
            "| session 0.5 (0.5 to 0.5); implement 0.5 (0.5 to 0.5); test-engineer 0 (0 to 0) "
            "| 1 (1 to 1) | 0.5 (0.5 to 0.5) | 1.00 (1.00 to 1.00) |"
        ])

    def test_the_same_row_is_not_added_twice(self):
        path = self.results(4)
        self.assertEqual(self.record(path).returncode, 0)
        before = self.card.read_bytes()
        self.assertEqual(self.record(path).returncode, 0)
        self.assertEqual(self.card.read_bytes(), before)
        self.assertEqual(len(self.rows()), 1)

    def assertUnchanged(self, proc):
        self.refused(proc)
        self.assertEqual(self.card.read_text(encoding="utf-8"), TIMINGS)
        self.assertEqual(list(self.dir.glob(".scorecard-*")), [])

    def typed(self, agent_type, folder):
        """Four worked examples whose first dispatch names this agent type, as a result file."""
        traces = [worked_example() for _ in range(4)]
        for t in traces:
            for e in t.events:
                for block in e.get("message", {}).get("content", []):
                    if block.get("name") == "Agent" and "implement" in block["input"]["subagent_type"]:
                        block["input"]["subagent_type"] = agent_type
        return self.results(traces, folder=folder)

    def test_an_agent_type_with_more_than_a_name_in_it_is_not_recorded(self):
        for n, agent_type in enumerate(["[x](http://example.invalid) ; session 99 (99 to 99)", "two words",
                                        "\u00e9", "x" * 81]):
            with self.subTest(agent_type=agent_type):
                self.assertUnchanged(self.record(self.typed(agent_type, "bad%d" % n)))

    def test_an_agent_type_of_name_characters_is_recorded(self):
        agent_type = "other-plugin:Agent_1." + "x" * 59
        self.assertEqual(len(agent_type), 80)
        proc = self.record(self.typed(agent_type, "good"))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn(agent_type, self.rows()[0])

    def test_fewer_than_four_counted_runs(self):
        self.assertUnchanged(self.record(self.results(3)))

    def test_no_commit_or_a_bad_one(self):
        path = self.results(4)
        for commit in [None, "abc", "not-hex1", "a" * 41]:
            with self.subTest(commit=commit):
                self.assertUnchanged(self.record(path, commit=commit))

    def test_a_trace_is_not_a_result_file(self):
        self.assertUnchanged(self.record(self.write(worked_example())))

    def test_runs_that_differ_are_not_pooled(self):
        first = self.results(4, folder="one")
        for name, other in [("case", {"case": "another"}), ("plugin", {"version": "3.7.0"}),
                            ("claude", {"claude": "3.0.0"})]:
            with self.subTest(differs=name):
                self.assertUnchanged(self.record(first, self.results(4, folder=name, **other)))
        other_model = [worked_example() for _ in range(4)]
        for t in other_model:
            t.events[0]["model"] = "claude-other"
        with self.subTest(differs="model"):
            self.assertUnchanged(self.record(first, self.results(other_model, folder="model")))

    def test_two_result_files_are_recorded_under_the_earlier_start(self):
        later = self.results(2, folder="b", started="2026-01-03T00:00:00Z")
        proc = self.record(later, self.results(2, folder="a"))
        self.assertEqual(proc.returncode, 0, proc.stdout)
        self.assertTrue(self.rows()[0].startswith("| 2026-01-02 03:04 |"))

    def test_a_pipe_in_a_name_cannot_break_the_table(self):
        self.assertEqual(self.record(self.results(4, case="a|b")).returncode, 0)
        self.assertIn("| a\\|b |", self.rows()[0])

    def test_a_table_with_no_header(self):
        path = self.results(4)
        self.card.write_text("# nothing\n", encoding="utf-8")
        self.refused(self.record(path))
        self.assertEqual(self.card.read_text(encoding="utf-8"), "# nothing\n")

    def test_the_shipped_table_has_the_header_and_rule(self):
        text = (ROOT / "evals" / "TIMING.md").read_text(encoding="utf-8")
        self.assertIn(HEADER + "\n" + RULE + "\n", text)


class RepeatedAndUnreadableRunTest(TimingCase):
    def test_a_trace_named_twice_is_refused_and_nothing_is_written(self):
        path = self.results(2, folder="out")
        trace = self.write(worked_example(), folder="solo")
        for args in [(path, path), (path.parent, path), (trace, trace), (trace.parent, trace)]:
            with self.subTest(args=args):
                self.refused(self.go(*args))
        self.refused(self.record(path, path))
        self.assertEqual(self.card.read_text(encoding="utf-8"), TIMINGS)

    def test_an_errored_run_with_an_unreadable_trace_is_left_out(self):
        whole = worked_example().text()
        for name, broken in [("empty", ""), ("cut mid-line", whole[:len(whole) - 20]), ("missing", None)]:
            with self.subTest(trace=name):
                self.card.write_text(TIMINGS, encoding="utf-8")
                path = self.results(5, folder=name)
                data = json.loads(path.read_text(encoding="utf-8"))
                entry = data["cases"][0]["arms"]["with"][4]
                entry["error"] = "timed out"
                if broken is None:
                    Path(entry["tracePath"]).unlink()
                else:
                    Path(entry["tracePath"]).write_text(broken, encoding="utf-8")
                path.write_text(json.dumps(data), encoding="utf-8")
                proc = self.record(path)
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertIn("4 of 5 runs counted", proc.stdout)
                self.assertIn("-run4/trace.jsonl", proc.stdout.split("summary:")[1])
                self.assertIn('"timed out"', proc.stdout)
                self.assertEqual(len(self.rows()), 1)


class RefusalTest(TimingCase):
    def test_inputs_that_cannot_be_read(self):
        (self.dir / "empty").mkdir()
        bad = {
            "missing": self.dir / "nope.jsonl",
            "empty folder": self.dir / "empty",
            "another kind of file": self.write("x", name="notes.txt"),
            "not JSON lines": self.write("not json\n", name="bad.jsonl"),
            "a line that is no object": self.write("[1]\n", name="list.jsonl"),
            "no timed events": self.write("", name="none.jsonl"),
        }
        shapes = [[], {"schemaVersion": 2}, {"schemaVersion": 1}, {"schemaVersion": 1, "cases": [{"name": "c"}]},
                  {"schemaVersion": 1, "cases": [{"name": "c", "arms": {"with": [1]}}]},
                  {"schemaVersion": 1, "cases": [{"name": "c", "arms": {"with": [{}]}}]}]
        for n, shape in enumerate(shapes):
            bad["result shape %d" % n] = self.write(shape, name="aggregate-result.json", folder="s%d" % n)
        for name, path in bad.items():
            with self.subTest(input=name):
                self.refused(self.go(path))

    def test_a_trace_path_that_is_not_a_regular_trace_file(self):
        secret = self.write(worked_example(), name="other.jsonl")
        (self.dir / "link").mkdir()
        (self.dir / "link" / "trace.jsonl").symlink_to(secret)
        (self.dir / "dir" / "trace.jsonl").mkdir(parents=True)
        for trace_path in [str(secret), str(self.dir / "link" / "trace.jsonl"), str(self.dir / "dir" / "trace.jsonl"),
                           str(self.dir / "gone" / "trace.jsonl"), 7, "bad\x00/trace.jsonl"]:
            with self.subTest(tracePath=trace_path):
                path = self.results(1)
                data = json.loads(path.read_text(encoding="utf-8"))
                data["cases"][0]["arms"]["with"][0]["tracePath"] = trace_path
                path.write_text(json.dumps(data), encoding="utf-8")
                self.refused(self.go(path))

    def test_gate_and_test_values_that_are_not_one_command(self):
        trace = self.write(worked_example())
        for value in ["lint && tests", "a | b", "", "# nothing", "cd x; tests"]:
            with self.subTest(value=value):
                self.refused(self.go(trace, gates=[value]))
                self.refused(self.go(trace, tests=[value]))

    def test_the_parsers_own_errors(self):
        trace = self.write(worked_example())
        for args, more in [([trace], {"tasks": None}), ([trace], {"tasks": 0}), ([trace], {"tasks": "x\n\x1b"}),
                           ([], {}), ([trace, "--nope"], {}), ([trace], {"gates": []})]:
            with self.subTest(args=args, more=more):
                proc = self.go(*args, **more)
                self.refused(proc)
                self.assertNotIn("\x1b", proc.stdout)

    def test_a_refusal_on_an_ascii_terminal_still_exits_2(self):
        env = dict(os.environ, PYTHONIOENCODING="ascii")
        for tasks in ["\u00e9", "1\u00e9"]:
            with self.subTest(tasks=tasks):
                cmd = [sys.executable, "-B", str(SCRIPT), "--gate", "a", "--test", "b", "--tasks", tasks, "x"]
                proc = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=str(self.dir))
                self.refused(proc)
                self.assertNotIn("Traceback", proc.stderr)

    def test_an_unexpected_exception(self):
        t = Trace()
        t.add({"type": "assistant", "timestamp": at(1), "message": {"content": [
            {"type": "tool_use", "id": "a", "name": "Bash", "input": {"command": "(" * 5000}}]}})
        self.refused(self.go(self.write(t)))


class SafetyTest(TimingCase):
    def test_a_control_character_in_trace_text_is_printed_escaped(self):
        t = Trace(model="m\x1b[2J")
        t.bash(1, 2, GATE + " \x1b[31m\udcff")
        t.bash(3, 4, "echo unittest \x07" + "x" * 500)
        d = t.use(5, "Agent", {"subagent_type": "ty\x1bpe"})
        t.result(6, d)
        proc = self.go("--show-commands", self.write(t))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        for bad in "\x1b\x07":
            self.assertNotIn(bad, proc.stdout)
        self.assertIn("\\u001b[31m", proc.stdout)
        self.assertLess(max(len(l) for l in proc.stdout.splitlines() if "xxxx" in l), 220)

    def test_show_commands_lists_what_was_counted_and_what_was_not(self):
        t = Trace()
        t.bash(1, 2, GATE)
        t.bash(3, 4, "grep unittest CLAUDE.md")
        t.bash(5, 6, "ls")
        out = self.go("--show-commands", self.write(t)).stdout
        self.assertIn('session, whole: "python3 -B -m unittest discover -s tests -q"', out)
        self.assertIn('session, nothing: "grep unittest CLAUDE.md"', out)
        self.assertNotIn('"ls"', out)

    def test_no_path_inside_a_trace_is_opened(self):
        secret = self.write("secret", name="secret.txt")
        t = worked_example()
        t.tool(186, 187, "Read", {"file_path": str(secret)}, content=str(secret))
        t.bash(188, 189, "cat " + str(secret))
        t.add({"type": "system", "subtype": "task_notification", "output_file": str(secret), "tool_use_id": "x",
               "written_at": at(189)})
        trace = self.write(t)
        probe = (
            "import runpy, sys\n"
            "seen = []\n"
            "sys.argv.pop(0)\n"
            "root = sys.argv.pop(0)\n"
            "sys.addaudithook(lambda e, a: seen.append(str(a[0])) if e == 'open' and str(a[0]).startswith(root) else None)\n"
            "try:\n"
            "    runpy.run_path(sys.argv[0], run_name='__main__')\n"
            "finally:\n"
            "    print('OPENED', sorted(set(seen)))\n"
        )
        cmd = [sys.executable, "-B", "-c", probe, str(self.dir), str(SCRIPT), "--gate", GATE, "--test", TEST,
               "--tasks", "2", str(trace)]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout.splitlines()[-1], "OPENED %r" % [str(trace)])


class DocsTest(unittest.TestCase):
    def section(self):
        text = (ROOT / "evals" / "README.md").read_text(encoding="utf-8")
        found = re.search(r"(?ms)^## Timing a plan run\n.*?(?=^## )", text)
        self.assertIsNotNone(found, "evals/README.md has no section on timing a plan run")
        return found.group(0)

    def test_the_readme_names_the_script_the_case_and_the_timings_file(self):
        section = self.section()
        for name in ("evals/timing.py", "evals-expensive/run-plan-slow-gate", "evals/TIMING.md"):
            with self.subTest(name=name):
                self.assertIn(name, section)

    def test_the_changelog_has_the_entry(self):
        text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn("\n### A timing measure for run-plan, and its 3.6.0 baseline\n", text)

    def test_every_flag_in_the_documented_command_is_one_the_parser_takes(self):
        commands = [line for line in self.section().split("\n") if line.startswith("python3 evals/timing.py ")]
        self.assertTrue(commands, "the section gives no timing command")
        flags = {word.split("=")[0] for line in commands for word in shlex.split(line) if word.startswith("--")}
        self.assertLessEqual({"--gate", "--test", "--tasks"}, flags)
        self.assertLessEqual(flags, set(timing.build_parser()._option_string_actions))


if __name__ == "__main__":
    unittest.main()
