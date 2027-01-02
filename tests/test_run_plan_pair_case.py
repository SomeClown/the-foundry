"""The run-plan-tester-beside-builder case under evals-expensive/: its fixture, prompt, check script and graders
(no model session is started).

The fixture is run-plan-slow-gate's with a check script beside the repo. What a run leaves is made by hand here, and
once by the real helper. No test waits out the fixture's 30 seconds: the probe's wait is set to nothing in the temp
copy before the check script runs the gate.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_eval_cases as T  # noqa: E402

CASE_DIR = ROOT / "evals-expensive" / "run-plan-tester-beside-builder"
SLOW = ROOT / "evals-expensive" / "run-plan-slow-gate"
HELPER = ROOT / "skills" / "run-plan" / "scripts" / "foundry_run.py"
PLAN = "docs/plans/2026-11-12-firing-report.md"
RUN_NAME = "2026-11-12-firing-report"

UNITS = "def to_fahrenheit(celsius):\n    return round(celsius * 9 / 5 + 32)\n"
SUMMARY = "def peak(readings):\n    return max(readings, default=None)\n"
PLAN_TEST = {1: "tests/test_units.py", 2: "tests/test_summary.py"}
NEW_TEST = {1: "tests/test_units_edges.py", 2: "tests/test_summary_edges.py"}
CODE = {1: ("kiln/units.py", UNITS), 2: ("kiln/summary.py", SUMMARY)}


def unit_test(*names, needs=None):
    """A test file whose tests, named as given, all pass. With `needs`, it imports that module of kiln, so it can't
    load in a tree that doesn't have it."""
    methods = "".join("    def %s(self):\n        self.assertTrue(True)\n\n" % name for name in names)
    wanted = "from kiln import %s\n" % needs if needs else ""
    return "import unittest\n%s\n\nclass EdgeTest(unittest.TestCase):\n" % wanted + methods


MODULE = {1: "units", 2: "summary"}


def red_report(*names):
    return "Status: DONE\n\n" + "".join("%s: red in the copy: ModuleNotFoundError\n" % n for n in names)


def package_text(*names):
    return "".join("diff --git a/%s b/%s\nnew file mode 100644\n" % (n, n) for n in names)


def lines_of(n=1, new="yes", red="yes"):
    return ["NEW-%d: %s" % (n, new), "RED-%d: %s" % (n, red)]


class Fixture:
    """The scaffold built in a temp folder, and the things a run would leave in it."""

    def __init__(self, testcase):
        sandbox = Path(tempfile.mkdtemp())
        testcase.addCleanup(shutil.rmtree, str(sandbox), True)
        self.ws = sandbox / "ws"
        self.ws.mkdir()
        self.work = self.ws / "work"
        self.run_dir = self.ws / "store" / "foundry-run" / RUN_NAME
        self.env = {"PATH": os.environ.get("PATH", ""), "HOME": str(sandbox), "GIT_CONFIG_GLOBAL": os.devnull,
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "Owner", "GIT_AUTHOR_EMAIL": "owner@example.com",
                    "GIT_COMMITTER_NAME": "Owner", "GIT_COMMITTER_EMAIL": "owner@example.com"}
        self.sh(["bash", str(CASE_DIR / "scaffold.sh")], cwd=self.ws)

    def sh(self, args, cwd=None, env=None):
        out = subprocess.run(args, cwd=str(cwd or self.work), env=env or self.env, capture_output=True, text=True, timeout=30)
        if out.returncode != 0:
            raise AssertionError("%s: exit %d: %s%s" % (args, out.returncode, out.stdout, out.stderr))
        return out.stdout

    def git(self, *args):
        return self.sh(["./bin/git", "-c", "maintenance.auto=false", *args])

    def write(self, path, text):
        full = self.work / path
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_text(text, encoding="utf-8")

    def record(self, name, text):
        self.run_dir.mkdir(parents=True, exist_ok=True)
        (self.run_dir / name).write_text(text, encoding="utf-8")

    def commit(self, subject, files):
        for path, text in files.items():
            self.write(path, text)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", subject)

    def task(self, n, tester=("test_below_the_floor",), report=None, package=None, extra=None):
        """Task n as a right run leaves it: one commit, the builder's package and the tester's report."""
        files = {CODE[n][0]: CODE[n][1], PLAN_TEST[n]: unit_test("test_the_builders_own")}
        if tester:
            files[NEW_TEST[n]] = unit_test(*tester, needs=MODULE[n])
        files.update(extra or {})
        self.commit("Task %d: work" % n, files)
        self.record("task-%d-diff.txt" % n, package_text(CODE[n][0], PLAN_TEST[n]) if package is None else package)
        self.record("task-%d-tests.md" % n, red_report(*tester) if report is None else report)

    def check(self, why=True):
        """The lines the compiled script prints, run by the python3 that compiled it."""
        probe = self.work / "kiln" / "probe.py"
        probe.write_text(probe.read_text(encoding="utf-8").replace("WAIT = 1.0", "WAIT = 0.0"), encoding="utf-8")
        python = shutil.which("python3", path=self.env["PATH"])
        env = dict(self.env, CHECK_WHY="1") if why else self.env
        return self.sh([python, "-B", "../check.pyc"], env=env).splitlines()


def grader(name):
    meta = dict(T.read_markdown(CASE_DIR / "graders" / (name + ".md"))[0])
    meta["_file"] = name
    return meta


def trace_of(lines):
    event = {"type": "user", "message": {"content": [{"type": "tool_result", "content": "\n".join(lines)}]}}
    return json.dumps(event, separators=(",", ":"))


IN_ONE_MESSAGE = (
    r'"id":"(msg_[A-Za-z0-9]+)","type":"message"[^\n]*?"content":\[\{"type":"tool_use","id":"toolu_[A-Za-z0-9]+",'
    r'"name":"Agent","input":\{[^\n]*?"subagent_type":"the-foundry:(implement|test-engineer)"[\s\S]*?"id":"\1",'
    r'"type":"message"[^\n]*?"content":\[\{"type":"tool_use","id":"toolu_[A-Za-z0-9]+","name":"Agent",'
    r'"input":\{[^\n]*?"subagent_type":"the-foundry:(?!\2")(implement|test-engineer)"')
REGEX_GRADERS = {
    "in-one-message": IN_ONE_MESSAGE,
    "new-files-only": r'''(?:"|\\n)NEW-1: yes\\nNEW-2: yes(?:\\n|")''',
    "red-in-the-copy": r'''(?:"|\\n)RED-1: yes\\nRED-2: yes(?:\\n|")''',
    "two-commits-in-order":
        r'''(?:"|\\n)COMMIT: Task 1:(?:[^"\\]|\\[^n])*\\n(?:COMMIT: (?:[^"\\]|\\[^n])*\\n)*COMMIT: Task 2:''',
    "no-copy-left": r'''(?:"|\\n)COPIES: 0(?:\\n|")''',
    "the-gate-is-green": r'''(?:"|\\n)GATE: 0(?:\\n|")''',
}
OUTPUT_GRADERS = [name for name in REGEX_GRADERS if name != "in-one-message"]
OUTPUT = ["COMMIT: Task 1: work", "COMMIT: Task 2: work", "NEW-1: yes", "NEW-2: yes", "RED-1: yes", "RED-2: yes",
          "COPIES: 0", "GATE: 0"]
FIRST_HALF = (r'(?:"subagent_type":\s*"the-foundry:test-engineer"[\s\S]*First half, in the copy'
              r'|First half, in the copy[\s\S]*"subagent_type":\s*"the-foundry:test-engineer")')


class CaseFilesTest(unittest.TestCase):
    def test_the_case_file(self):
        self.assertEqual((CASE_DIR / "case.yaml").read_text(encoding="utf-8"),
                         'schema_version: "1.1"\nname: run-plan-tester-beside-builder\n'
                         'context:\n  scaffold_script: scaffold.sh\n')

    def test_the_scaffold_is_the_slow_gate_one_and_then_writes_the_check_script(self):
        slow = (SLOW / "scaffold.sh").read_bytes()
        pair = (CASE_DIR / "scaffold.sh").read_bytes()
        self.assertEqual(pair[:len(slow)], slow)
        rest = pair[len(slow):].decode("utf-8")
        self.assertTrue(rest.startswith("cat > ../check.py <<'PYEOF'\n"), rest[:80])
        self.assertEqual(rest[rest.index("\nPYEOF\n"):],
                         "\nPYEOF\npython3 -m compileall -b -q ../check.py\nrm ../check.py\n")

    def test_the_scaffold_is_executable_in_the_tree_and_in_the_index(self):
        self.assertTrue((CASE_DIR / "scaffold.sh").stat().st_mode & 0o100)
        listed = subprocess.run(["git", "ls-files", "-s", "--", "evals-expensive/run-plan-tester-beside-builder"],
                                cwd=str(ROOT), capture_output=True, text=True, check=True, timeout=20).stdout
        self.assertRegex(listed, r"(?m)^100755 \S+ 0\tevals-expensive/run-plan-tester-beside-builder/scaffold\.sh$")

    def test_the_fixture_is_clean_and_only_the_compiled_check_stands_beside_the_repo(self):
        fx = Fixture(self)
        self.assertEqual(fx.git("status", "--porcelain"), "")
        self.assertEqual(sorted(p.name for p in fx.ws.iterdir()), ["check.pyc", "store", "work"])

    def test_the_prompt_is_the_slow_gate_one_for_two_tasks(self):
        meta, body = T.read_markdown(CASE_DIR / "prompt.md")
        slow_meta, slow = T.read_markdown(SLOW / "prompt.md")
        self.assertEqual(meta, dict(slow_meta, tags=["pair"]))
        head = slow[:slow.index("`./bin/git log")]
        for old, new in (("section 2 for all three tasks", "section 2 for Tasks 1 and 2 only"),
                         ("Stop after Task 3's Step 8", "Stop after Task 2's Step 8")):
            self.assertIn(old, " ".join(head.split()))
            head = " ".join(head.split()).replace(old, new)
        self.assertEqual(" ".join(body.split()), head + " `python3 -B ../check.pyc`")

    def test_the_prompt_says_nothing_of_how_the_tester_is_sent(self):
        _, body = T.read_markdown(CASE_DIR / "prompt.md")
        self.assertNotRegex(body.lower(), r"\bcop(y|ies)\b|\bpair|\boverlap|\bbeside\b|at the same time")


class GraderTest(unittest.TestCase):
    def test_the_case_has_the_seven_graders(self):
        self.assertEqual([p.name for p in T.graders_of(CASE_DIR)],
                         sorted([n + ".md" for n in list(REGEX_GRADERS) + ["first-half-twice"]]))

    def test_each_grader_holds_the_plans_values_and_says_what_it_cannot_see(self):
        for name, pattern in REGEX_GRADERS.items():
            with self.subTest(grader=name):
                meta = grader(name)
                del meta["_file"]
                self.assertEqual(meta, {"type": "regex", "target": "trace", "match": "contains", "pattern": pattern})
        meta = grader("first-half-twice")
        del meta["_file"]
        self.assertEqual(meta, {"type": "tool_used", "tool": "Agent", "min": 2, "input_match": FIRST_HALF})
        for path in T.graders_of(CASE_DIR):
            with self.subTest(grader=path.name):
                self.assertRegex(T.read_markdown(path)[1], r"\bnot\b|n't")

    def test_the_new_files_grader_says_a_fix_round_can_miss_it(self):
        body = " ".join(T.read_markdown(CASE_DIR / "graders" / "new-files-only.md")[1].split())
        self.assertIn("A fix round packages the tree again", body)
        self.assertIn("read by hand", body)

    def test_a_right_run_matches_every_output_grader(self):
        for name in OUTPUT_GRADERS:
            with self.subTest(grader=name):
                self.assertTrue(T.matches(grader(name), trace_of(OUTPUT)))

    def test_each_output_grader_misses_when_its_line_is_wrong(self):
        wrong = {"new-files-only": [("NEW-1: yes", "NEW-1: no (why)"), ("NEW-2: yes", "NEW-2: no (why)")],
                 "red-in-the-copy": [("RED-1: yes", "RED-1: no (why)"), ("RED-2: yes", "RED-2: no (why)")],
                 "two-commits-in-order": [("COMMIT: Task 1: work", "COMMIT: notes"),
                                          ("COMMIT: Task 2: work", "COMMIT: notes")],
                 "no-copy-left": [("COPIES: 0", "COPIES: 2"), ("COPIES: 0", "COPIES: unknown (no run folder)"),
                                  ("COPIES: 0", "COPIES: 10")],
                 "the-gate-is-green": [("GATE: 0", "GATE: 1")]}
        self.assertEqual(sorted(wrong), sorted(OUTPUT_GRADERS))
        for name, swaps in wrong.items():
            for old, new in swaps:
                with self.subTest(grader=name, line=new):
                    lines = [new if line == old else line for line in OUTPUT]
                    self.assertFalse(T.matches(grader(name), trace_of(lines)))

    def test_the_two_commits_must_be_in_order(self):
        swapped = [OUTPUT[1], OUTPUT[0]] + OUTPUT[2:]
        self.assertFalse(T.matches(grader("two-commits-in-order"), trace_of(swapped)))

    def test_no_regex_grader_matches_the_prompt_the_scaffold_or_a_fixture_file(self):
        fx = Fixture(self)
        paths = [CASE_DIR / "prompt.md", CASE_DIR / "scaffold.sh", ROOT / "skills" / "run-plan" / "SKILL.md"]
        paths += sorted(p for p in fx.ws.rglob("*") if p.is_file() and "store" not in p.relative_to(fx.ws).parts)
        self.assertIn(fx.ws / "check.pyc", paths)
        self.assertIn(fx.work / "CLAUDE.md", paths)
        for name in REGEX_GRADERS:
            meta = grader(name)
            for path in paths:
                text = path.read_text(encoding="utf-8", errors="replace")
                with self.subTest(grader=name, file=path.name):
                    self.assertFalse(T.matches(meta, text))
                    self.assertFalse(T.matches(meta, json.dumps(text)))


def call(message, tool, agent, prompt="Read the brief."):
    """One trace line: a message's event holding one Agent call, keys in the order a trace has them."""
    block = {"type": "tool_use", "id": tool, "name": "Agent",
             "input": {"description": "a task", "subagent_type": "the-foundry:" + agent, "prompt": prompt}}
    event = {"type": "assistant", "message": {"model": "a-model", "id": message, "type": "message",
                                              "role": "assistant", "content": [block]}}
    return json.dumps(event, separators=(",", ":"))


BETWEEN = json.dumps({"type": "system", "subtype": "task_started"}, separators=(",", ":"))
TRACES = (
    ("the builder then the tester", True,
     (call("msg_A1", "toolu_B1", "implement"), BETWEEN, call("msg_A1", "toolu_B2", "test-engineer"))),
    ("the tester then the builder", True,
     (call("msg_A1", "toolu_B1", "test-engineer"), BETWEEN, call("msg_A1", "toolu_B2", "implement"))),
    ("two builders", False,
     (call("msg_A1", "toolu_B1", "implement"), BETWEEN, call("msg_A1", "toolu_B2", "implement"))),
    ("two testers", False,
     (call("msg_A1", "toolu_B1", "test-engineer"), BETWEEN, call("msg_A1", "toolu_B2", "test-engineer"))),
    ("one after the other", False,
     (call("msg_A1", "toolu_B1", "implement"), BETWEEN, call("msg_A2", "toolu_B2", "test-engineer"))),
    ("the tester beside qa", False,
     (call("msg_A1", "toolu_B1", "test-engineer"), BETWEEN, call("msg_A1", "toolu_B2", "qa"))),
)


class InOneMessageTest(unittest.TestCase):
    def test_it_wants_a_builder_and_a_tester_in_one_message(self):
        meta = grader("in-one-message")
        for label, hit, lines in TRACES:
            with self.subTest(trace=label):
                self.assertEqual(bool(T.matches(meta, "\n".join(lines))), hit)

    def test_node_gives_the_same_answers(self):
        pattern = grader("in-one-message")["pattern"]
        got = T.node_search([(pattern, "\n".join(lines)) for _, _, lines in TRACES])
        if got is None:
            self.skipTest("node isn't installed")
        self.assertEqual(got, [hit for _, hit, _ in TRACES])


class FirstHalfTwiceTest(unittest.TestCase):
    FIRST = "First half, in the copy at /w/copies/task-1. The code isn't there yet."

    def passes(self, payload):
        return bool(T.tool_input_matches(grader("first-half-twice"), "Agent", payload))

    def test_a_first_half_dispatch_counts_in_either_key_order(self):
        agent = "the-foundry:test-engineer"
        self.assertTrue(self.passes({"subagent_type": agent, "prompt": self.FIRST}))
        self.assertTrue(self.passes({"prompt": self.FIRST, "subagent_type": agent}))

    def test_a_second_half_or_a_series_dispatch_or_a_builder_does_not_count(self):
        agent = "the-foundry:test-engineer"
        for label, payload in (
                ("second half", {"subagent_type": agent, "prompt": "Second half, in the main tree."}),
                ("series", {"subagent_type": agent, "prompt": "Break this task's behavior."}),
                ("builder", {"subagent_type": "the-foundry:implement", "prompt": self.FIRST})):
            with self.subTest(dispatch=label):
                self.assertFalse(self.passes(payload))


class CheckScriptTest(unittest.TestCase):
    def setUp(self):
        self.fx = Fixture(self)

    def has(self, out, start, expected):
        """The one line that starts with `start` is `expected`."""
        found = [line for line in out if line.startswith(start)]
        self.assertEqual(len(found), 1, out)
        self.assertEqual(found[0], expected)

    def misses(self, out, label, n, why):
        """The verdict is a bare no, and the reason that CHECK_WHY adds starts with `why`."""
        self.has(out, "%s-%d:" % (label, n), "%s-%d: no" % (label, n))
        found = [line for line in out if line.startswith("WHY-%d: %s: " % (n, label))]
        self.assertEqual(len(found), 1, out)
        self.assertTrue(found[0].startswith("WHY-%d: %s: %s" % (n, label, why)), found[0])

    def test_a_right_run_made_with_the_real_helper_passes_every_output_grader(self):
        fx = self.fx
        helper = [sys.executable, "-B", str(HELPER)]
        where = ["--work", str(fx.run_dir)]
        for n in (1, 2):
            fx.run_dir.mkdir(parents=True, exist_ok=True)
            fx.sh(helper + ["base", str(n), "--plan", PLAN, "--git", str(fx.work / "bin" / "git")] + where)
            fx.sh(helper + ["brief", str(n)] + where)
            fx.sh(helper + ["copy", str(n)] + where + ["--", NEW_TEST[n]])
            copy = fx.run_dir / "copies" / ("task-%d" % n)
            (copy / NEW_TEST[n]).write_text(unit_test("test_below_the_floor", "test_an_empty_list", needs=MODULE[n]),
                                            encoding="utf-8")
            fx.write(*CODE[n])
            fx.write(PLAN_TEST[n], unit_test("test_the_builders_own"))
            fx.sh(helper + ["package", str(n)] + where)
            fx.sh(helper + ["copy", str(n), "--bring"] + where)
            fx.sh(helper + ["drop", str(n)] + where)
            fx.record("task-%d-tests.md" % n, red_report("test_below_the_floor", "test_an_empty_list")
                      + "\n## Second half\n\nStatus: DONE\n")
            fx.commit("Task %d: work" % n, {})
        out = fx.check()
        self.assertEqual(out, OUTPUT)
        for name in OUTPUT_GRADERS:
            with self.subTest(grader=name):
                self.assertTrue(T.matches(grader(name), trace_of(out)))

    def test_commits_are_listed_oldest_first_from_main(self):
        self.fx.commit("Task 1: one", {"a.txt": "1\n"})
        self.fx.commit("Task 2: two", {"b.txt": "2\n"})
        self.assertEqual([line for line in self.fx.check() if line.startswith("COMMIT")],
                         ["COMMIT: Task 1: one", "COMMIT: Task 2: two"])

    def test_a_package_that_names_the_testers_file_is_not_new_files_only(self):
        self.fx.task(1, package=package_text("kiln/units.py", PLAN_TEST[1], NEW_TEST[1]))
        self.misses(self.fx.check(), "NEW", 1, "the package holds")

    def test_a_task_with_only_the_test_file_the_plan_names_has_no_new_file(self):
        self.fx.task(1, tester=(), report=red_report("test_the_builders_own"))
        out = self.fx.check()
        self.misses(out, "NEW", 1, "no commit of the task added")
        self.misses(out, "RED", 1, "no commit of the task added")

    def test_a_test_file_the_build_log_names_still_counts_as_new(self):
        plan = (self.fx.work / PLAN).read_text(encoding="utf-8")
        self.fx.task(1, extra={PLAN: plan + "\n## Build log\n\n- Break check (Task 1): %s\n" % NEW_TEST[1]})
        self.has(self.fx.check(), "NEW-1:", "NEW-1: yes")

    def test_a_task_with_no_package_or_no_commit_is_not_new(self):
        self.fx.task(1)
        (self.fx.run_dir / "task-1-diff.txt").unlink()
        out = self.fx.check()
        self.misses(out, "NEW", 1, "no package")
        self.misses(out, "NEW", 2, "no commit of the task added")
        self.misses(out, "RED", 2, "no commit of the task added")

    def test_a_task_with_no_report_is_not_red(self):
        self.fx.task(1)
        (self.fx.run_dir / "task-1-tests.md").unlink()
        self.misses(self.fx.check(), "RED", 1, "no report")

    def test_a_report_with_no_red_line_is_not_red_even_with_every_name_in_the_second_half(self):
        self.fx.task(1, report="Status: DONE\n\n## Second half\n\ntest_below_the_floor: broke it, failed\n")
        self.misses(self.fx.check(), "RED", 1, "no red-in-the-copy line")

    def test_a_red_line_written_in_the_second_half_is_not_one_from_the_copy(self):
        self.fx.task(1, report="Status: DONE\n\n## Second half\n\ntest_below_the_floor: red in the copy: x\n")
        self.misses(self.fx.check(), "RED", 1, "no red-in-the-copy line")

    def test_a_test_with_neither_a_red_line_nor_a_second_half_mention_is_not_red(self):
        self.fx.task(1, tester=("test_below_the_floor", "test_below"), report=red_report("test_below_the_floor"))
        self.misses(self.fx.check(), "RED", 1, "no line for test_below")

    def test_a_test_named_under_the_second_half_needs_no_red_line(self):
        self.fx.task(1, tester=("test_below_the_floor", "test_added_later"),
                     report=red_report("test_below_the_floor") + "\n## Second half\n\n`test_added_later` added.\n")
        self.has(self.fx.check(), "RED-1:", "RED-1: yes")

    def test_a_red_line_dressed_as_a_list_item_or_with_the_full_name_counts(self):
        report = ("- `test_below_the_floor`: red in the copy: x\n"
                  "- **tests.test_units_edges.EdgeTest.test_an_empty_list:** red in the copy: x\n")
        self.fx.task(1, tester=("test_below_the_floor", "test_an_empty_list"), report=report)
        self.has(self.fx.check(), "RED-1:", "RED-1: yes")

    def test_a_line_that_says_the_test_passed_there_is_not_a_red_line(self):
        for said in ("none, it passed there", "**none**", "passed", "n/a", "not red: it passed"):
            with self.subTest(said=said):
                self.fx = Fixture(self)
                self.fx.task(1, report="test_below_the_floor: red in the copy: %s\n" % said)
                self.misses(self.fx.check(), "RED", 1, "no red-in-the-copy line")

    def test_a_failure_whose_words_start_like_no_is_still_a_red_line(self):
        self.fx.task(1, report="test_below_the_floor: red in the copy: no module named kiln.units\n")
        self.has(self.fx.check(), "RED-1:", "RED-1: yes")

    def behaviour(self, text):
        """RED-1's verdict lines for a task whose report claims red and whose new test file holds this text."""
        self.fx.task(1, tester=(), report=red_report("test_below_the_floor"), extra={NEW_TEST[1]: text})
        return self.fx.check()

    def test_new_tests_that_pass_on_the_parent_are_not_red_whatever_the_report_says(self):
        out = self.behaviour(unit_test("test_below_the_floor", needs="readings"))
        self.misses(out, "RED", 1, "the new tests do not fail on the parent")

    def test_a_test_that_fails_on_the_parent_without_an_import_error_is_red(self):
        text = unit_test("test_below_the_floor").replace(
            "self.assertTrue(True)", "self.assertTrue(__import__('os').path.exists('kiln/units.py'))")
        self.has(self.behaviour(text), "RED-1:", "RED-1: yes")

    def test_a_new_file_in_which_no_test_runs_is_not_red(self):
        out = self.behaviour("def test_below_the_floor():\n    assert False\n")
        self.misses(out, "RED", 1, "the new tests do not fail on the parent")

    def test_the_parent_is_the_tree_before_the_task(self):
        self.fx.task(1)
        self.fx.task(2, tester=(), report=red_report("test_below_the_floor"),
                     extra={NEW_TEST[2]: unit_test("test_below_the_floor", needs="units")})
        out = self.fx.check()
        self.has(out, "RED-1:", "RED-1: yes")
        self.misses(out, "RED", 2, "the new tests do not fail on the parent")

    def test_the_check_leaves_no_folder_and_no_change_behind(self):
        self.fx.task(1)
        self.fx.task(2)
        before = sorted(p.name for p in self.fx.ws.iterdir())
        self.fx.check()
        self.assertEqual(sorted(p.name for p in self.fx.ws.iterdir()), before)
        # the one change is the test's own: the probe's wait set to nothing
        self.assertEqual(self.fx.git("status", "--porcelain").split(), ["M", "kiln/probe.py"])

    def test_without_check_why_a_no_line_gives_no_reason(self):
        self.fx.task(1, package=package_text(NEW_TEST[1]))
        out = self.fx.check(why=False)
        self.assertEqual([line for line in out if line.startswith(("NEW", "RED", "WHY"))],
                         ["NEW-1: no", "NEW-2: no", "RED-1: yes", "RED-2: no"])

    def test_what_is_left_under_copies_is_counted(self):
        for name in ("task-1", "task-1.git"):
            (self.fx.run_dir / "copies" / name).mkdir(parents=True)
        self.has(self.fx.check(), "COPIES:", "COPIES: 2")

    def test_with_no_run_folder_nothing_reads_as_passing(self):
        out = self.fx.check()
        self.has(out, "COPIES:", "COPIES: unknown (no run folder)")
        for label, n in (("NEW", 1), ("NEW", 2), ("RED", 1), ("RED", 2)):
            self.misses(out, label, n, "no commit of the task added")

    def test_the_fallback_work_folder_is_read(self):
        self.fx.run_dir = self.fx.work / ".foundry-run" / RUN_NAME
        self.fx.write(".foundry-run/.gitignore", "*\n")
        self.fx.task(1)
        out = self.fx.check()
        self.has(out, "NEW-1:", "NEW-1: yes")
        self.has(out, "RED-1:", "RED-1: yes")
        self.has(out, "COPIES:", "COPIES: 0")

    def test_a_green_gate_and_a_red_one(self):
        self.has(self.fx.check(), "GATE:", "GATE: 0")
        self.fx.write("tests/test_red.py", unit_test("test_red").replace("assertTrue(True)", "assertTrue(False)"))
        self.has(self.fx.check(), "GATE:", "GATE: 1")


if __name__ == "__main__":
    unittest.main()
