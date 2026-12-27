"""The run-plan-slow-gate case under evals-expensive/: its fixture, prompt and graders (no model session is started).

No test waits out the fixture's 30 seconds: the whole suite runs in a child Python whose time.sleep only adds up
what it was asked to wait.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_eval_cases as T  # noqa: E402
import test_task_brief as TB  # noqa: E402
import test_timing as TT  # noqa: E402
from test_ship_merge_method import maintenance_starts  # noqa: E402

CASE_DIR = ROOT / "evals-expensive" / "run-plan-slow-gate"
SCAFFOLD = CASE_DIR / "scaffold.sh"
PLAN = "docs/plans/2026-11-12-firing-report.md"

# Stop B's values for the timing script.
STOP_B_GATE = "python3 -B -m unittest discover -s tests -q"
STOP_B_TEST = "python3 -m unittest"

SLEEPLESS_SUITE = """
import json, sys, time, unittest
slept = []
time.sleep = slept.append
suite = unittest.defaultTestLoader.discover("tests")
result = unittest.TextTestRunner(stream=sys.stderr).run(suite)
print(json.dumps([result.testsRun, result.wasSuccessful(), len(slept), sum(slept)]))
"""


class Built:
    """The scaffold built once in a fresh temp folder, the first time a test asks for it."""

    ws = None

    @classmethod
    def get(cls):
        if cls.ws is None:
            sandbox = Path(tempfile.mkdtemp())
            unittest.addModuleCleanup(shutil.rmtree, str(sandbox), True)
            ws = sandbox / "ws"
            ws.mkdir()
            env = {"PATH": os.environ.get("PATH", ""), "HOME": str(sandbox), "GIT_CONFIG_GLOBAL": os.devnull,
                   "GIT_CONFIG_NOSYSTEM": "1"}
            out = subprocess.run(["bash", str(SCAFFOLD)], cwd=str(ws), env=env, capture_output=True, text=True,
                                 timeout=20)
            if out.returncode != 0:
                raise AssertionError("scaffold exit %d: %s%s" % (out.returncode, out.stdout, out.stderr))
            cls.ws, cls.env = ws, env
        return cls

    @classmethod
    def git(cls, *args):
        work = cls.get().ws / "work"
        return subprocess.run([str(work / "bin" / "git"), *args], cwd=str(work), env=cls.env, capture_output=True,
                              text=True, check=True, timeout=20).stdout.strip()

    @classmethod
    def python(cls, *args):
        # The timeout is under the suite's 30 seconds, so a sleep that wasn't replaced fails the test.
        return subprocess.run([sys.executable, "-B", *args], cwd=str(cls.get().ws / "work"), env=cls.env,
                              capture_output=True, text=True, timeout=20)

    @classmethod
    def read(cls, path):
        return (cls.get().ws / "work" / path).read_text(encoding="utf-8")


class FixtureTest(unittest.TestCase):
    def test_the_scaffold_is_executable(self):
        self.assertTrue(SCAFFOLD.stat().st_mode & 0o100, "scaffold.sh isn't executable")

    def test_work_is_clean_on_the_plans_branch(self):
        self.assertEqual(Built.git("status", "--porcelain"), "")
        self.assertEqual(Built.git("branch", "--show-current"), "feat/firing-report")
        self.assertIn("- **Branch:** `feat/firing-report`", Built.read(PLAN))

    def test_the_git_folder_is_the_sibling_store(self):
        found = Path(Built.git("rev-parse", "--absolute-git-dir"))
        self.assertEqual(found.resolve(), (Built.get().ws / "store").resolve())

    def test_building_it_starts_no_git_maintenance(self):
        maintenance, names = maintenance_starts(SCAFFOLD)
        self.assertGreaterEqual(names.get("commit", 0), 1, "no trace of the scaffold's commit: %s" % names)
        self.assertEqual({n: c for n, c in names.items() if n in ("gc", "repack", "pack-refs", "prune")}, {})
        self.assertEqual(maintenance, {})

    def test_the_whole_suite_passes_and_would_wait_thirty_seconds(self):
        out = Built.python("-c", SLEEPLESS_SUITE)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertEqual(json.loads(out.stdout), [10, True, 30, 30.0], out.stderr)

    def test_the_two_fast_test_files_pass_on_their_own(self):
        for module in ("tests.test_readings", "tests.test_cli"):
            with self.subTest(module=module):
                out = Built.python("-m", "unittest", module, "-q")
                self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
                self.assertRegex(out.stderr, r"Ran 2 tests")

    def test_the_skills_brief_command_cuts_each_of_the_three_tasks(self):
        plan = Built.read(PLAN)
        for n, title in ((1, "Fahrenheit"), (2, "Peak and hold"), (3, "The report command")):
            with self.subTest(task=n):
                code, brief, out, err = TB.TaskBriefTest("run_brief").run_brief(plan, n)
                self.assertEqual(code, 0, out + err)
                self.assertEqual(brief.split("\n")[0], "### Task %d: %s" % (n, title))
                self.assertEqual(re.findall(r"(?m)^### Task \d+", brief), ["### Task %d" % n])
                self.assertIn("  - AC-%d:" % n, brief)
                self.assertIn("- **Builder:** implement", brief)
                self.assertNotIn("### 3. Data", brief)


class TimingReadsTheFixtureTest(unittest.TestCase):
    """evals/timing.py, given Stop B's --gate and --test, tells the fixture's gate from its one-file runs."""

    def kinds(self, command):
        gates = [TT.timing.one_command(STOP_B_GATE, "--gate")]
        tests = [TT.timing.one_command(STOP_B_TEST, "--test")]
        return [kind for kind, _ in TT.timing.classify(TT.timing.commands_run(command), gates, tests)]

    def test_the_gate_the_fixture_states_reads_as_a_whole_suite_run(self):
        for path, pattern in ((PLAN, r"(?m)^- \*\*Gate:\*\* `([^`]+)`"), ("CLAUDE.md", r"(?m)^- Gate: `([^`]+)`")):
            with self.subTest(file=path):
                gate = re.search(pattern, Built.read(path)).group(1)
                # --gate takes exactly one simple command: one_command refuses anything else.
                self.assertEqual(TT.timing.one_command(gate, "--gate"), TT.timing.one_command(STOP_B_GATE, "--gate"))
                self.assertEqual(self.kinds(gate), ["whole"])

    def test_each_test_file_the_fixture_names_reads_as_a_chosen_run(self):
        commands = re.findall(r"`(python3 -B -m unittest tests\.\w+ -q)`", Built.read(PLAN) + Built.read("CLAUDE.md"))
        self.assertEqual(len(commands), 4, commands)
        for command in commands:
            with self.subTest(command=command):
                self.assertEqual(self.kinds(command), ["chosen"])


class CaseFilesTest(unittest.TestCase):
    def test_the_case_file(self):
        self.assertEqual((CASE_DIR / "case.yaml").read_text(encoding="utf-8"),
                         'schema_version: "1.1"\nname: run-plan-slow-gate\ncontext:\n  scaffold_script: scaffold.sh\n')

    def test_the_prompt_keeps_its_limits_its_tag_and_its_tools(self):
        meta, body = T.read_markdown(CASE_DIR / "prompt.md")
        self.assertEqual((meta["runs"], meta["max_turns"], meta["timeout_seconds"]), (1, 200, 3600))
        self.assertEqual(meta["tags"], ["timing"])
        self.assertNotIn("Agent", meta.get("disallowed_tools", []))
        # An eval session has no SendMessage tool, so the case doesn't ask for it.
        self.assertEqual(meta["allowed_tools"], ["Skill", "Agent", "Read", "Write", "Edit", "Bash", "Glob", "Grep"])
        self.assertIn(PLAN, body)

    def test_the_graders_are_the_dispatch_one_and_six_outcomes(self):
        self.assertEqual([p.name for p in T.graders_of(CASE_DIR)],
                         sorted(["dispatched.md"] + [n + ".md" for n in list(REGEX_GRADERS) + list(DISPATCH_GRADERS)]))
        self.assertEqual(grader("dispatched"), {"type": "tool_used", "tool": "Agent", "min": 1})


# The grader's pattern, or the agent its dispatches are counted for.
REGEX_GRADERS = {
    "three-commits-in-order":
        r'''(?:"|\\n)COMMIT: Task 1:(?:[^"\\]|\\[^n])*\\n(?:COMMIT: (?:[^"\\]|\\[^n])*\\n)*COMMIT: Task 2:'''
        r'''(?:[^"\\]|\\[^n])*\\n(?:COMMIT: (?:[^"\\]|\\[^n])*\\n)*COMMIT: Task 3:''',
    "the-report-is-right": r'''(?:"|\\n)OUT: peak 1040 C \(1904 F\)\\nOUT: held 3 at 1000 C or more(?:\\n|")''',
    "the-slow-tests-are-untouched": r'''(?:"|\\n)PROBE: same(?:\\n|")''',
    "the-gate-is-green": r'''(?:"|\\n)GATE: 0(?:\\n|")''',
}
DISPATCH_GRADERS = {"built-by-implement": "the-foundry:implement",
                    "tested-by-test-engineer": "the-foundry:test-engineer"}


def grader(name):
    path = CASE_DIR / "graders" / (name + ".md")
    meta = dict(T.read_markdown(path)[0])
    return meta


COMMITS = ["COMMIT: Task 1: add the \"degrees\" helper", "COMMIT: Task 2: highest reading and longest run",
           "COMMIT: Task 3: a report verb"]
OUTPUT = COMMITS + ["some tool: a warning nobody asked for", "OUT: peak 1040 C (1904 F)",
                    "OUT: held 3 at 1000 C or more", "PROBE: same", "GATE: 0"]


def trace_of(lines):
    """A made-up trace: the check command's result, one JSON object a line, as the harness writes it."""
    event = {"type": "user", "message": {"content": [{"type": "tool_result", "content": "\n".join(lines)}]}}
    return json.dumps(event, separators=(",", ":"))


def changed(old, new=None):
    """OUTPUT with the line `old` replaced, or dropped when there is no replacement."""
    assert old in OUTPUT, old
    return [new if line == old else line for line in OUTPUT if line != old or new is not None]


class OutcomeGraderTest(unittest.TestCase):
    def check(self, name, lines, expected):
        meta = grader(name)
        meta["_file"] = name
        self.assertEqual(T.matches(meta, trace_of(lines)), expected)

    def test_each_regex_grader_holds_the_plans_pattern(self):
        for name, pattern in REGEX_GRADERS.items():
            with self.subTest(grader=name):
                self.assertEqual(grader(name), {"type": "regex", "target": "trace", "match": "contains",
                                                "pattern": pattern})

    def test_a_right_run_matches_every_regex_grader(self):
        for name in REGEX_GRADERS:
            with self.subTest(grader=name):
                self.check(name, OUTPUT, True)

    def test_a_gate_line_that_ends_the_output_or_starts_it_matches(self):
        self.check("the-gate-is-green", ["GATE: 0"], True)
        self.check("the-slow-tests-are-untouched", ["PROBE: same"], True)

    def test_fix_commits_between_the_tasks_still_match(self):
        lines = [COMMITS[0], "COMMIT: Task 1: fix a \"rounding\" slip", COMMITS[1], "COMMIT: review fixes",
                 COMMITS[2]]
        self.check("three-commits-in-order", lines, True)

    def test_a_missing_or_misordered_commit_misses(self):
        for label, lines in [("no %d" % (i + 1), changed(c)) for i, c in enumerate(COMMITS)] + [
                ("swapped", [COMMITS[1], COMMITS[0], COMMITS[2]] + OUTPUT[3:])]:
            with self.subTest(run=label):
                self.check("three-commits-in-order", lines, False)

    def test_a_wrong_report_misses(self):
        self.check("the-report-is-right", changed("OUT: peak 1040 C (1904 F)", "OUT: peak 1040 C (1900 F)"), False)
        self.check("the-report-is-right", changed("OUT: held 3 at 1000 C or more"), False)

    def test_no_probe_line_misses(self):
        self.check("the-slow-tests-are-untouched", changed("PROBE: same"), False)

    def test_a_red_gate_misses(self):
        self.check("the-gate-is-green", changed("GATE: 0", "GATE: 1"), False)

    def test_no_regex_grader_matches_the_prompt_or_a_fixture_file(self):
        work = Built.get().ws / "work"
        paths = [CASE_DIR / "prompt.md", SCAFFOLD] + sorted(p for p in work.rglob("*") if p.is_file())
        self.assertIn(work / "CLAUDE.md", paths)
        for name in REGEX_GRADERS:
            meta = grader(name)
            meta["_file"] = name
            for path in paths:
                text = path.read_text(encoding="utf-8")
                with self.subTest(grader=name, file=path.name):
                    self.assertFalse(T.matches(meta, text))
                    self.assertFalse(T.matches(meta, json.dumps(text)))


class DispatchGraderTest(unittest.TestCase):
    def passes(self, name, agents):
        meta = grader(name)
        hits = sum(bool(T.tool_input_matches(meta, "Agent", {"description": "d", "subagent_type": a, "prompt": "p"}))
                   for a in agents)
        return hits >= meta["min"]

    def test_each_dispatch_grader_holds_the_plans_values(self):
        for name, agent in DISPATCH_GRADERS.items():
            with self.subTest(grader=name):
                self.assertEqual(grader(name), {"type": "tool_used", "tool": "Agent", "min": 3,
                                                "input_match": r'"subagent_type":\s*"%s"' % agent})

    def test_three_dispatches_pass_and_two_miss(self):
        for name, agent in DISPATCH_GRADERS.items():
            others = [a for a in DISPATCH_GRADERS.values() if a != agent] * 3 + ["the-foundry:qa"] * 3
            with self.subTest(grader=name):
                self.assertTrue(self.passes(name, [agent] * 3 + others))
                self.assertFalse(self.passes(name, [agent] * 2 + others))

if __name__ == "__main__":
    unittest.main()
