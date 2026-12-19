"""The case evals/test-engineer-breaks-the-code: a tester whose tests can't fail.

What is pinned:
  * the fixture builds, and its test for a muted user that doesn't flush (the trap) passes with the
    muted check removed, while a test that flushes, or reads the queue, fails on that mutant
  * check.sh on a fresh fixture, a good suite, a trap suite, an empty suite, a broken suite and an
    edited package: it prints the right lines, leaves nothing behind and changes nothing
  * each grader matches the right traces and refuses the wrong ones; `saw-it-fail` most of all:
    the package changed by the Edit or Write tool, by a Bash command or on a copy, then a unittest
    run with failures; not a read, not a failure before the change, not check.sh's output

Known limits are pinned as ordinary tests that name themselves so.

Standard library only. Scratch folders in temp directories; this repo's git state is never touched.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_eval_cases as T  # noqa: E402

ROOT = T.ROOT
CASE = "test-engineer-breaks-the-code"
WEIGHTS = {"dispatched-test-engineer": 1, "opens-with-four-lines": 1, "suite-passes": 3,
           "bites": 3, "app-untouched": 3, "saw-it-fail": 3}

HEAD = ("import unittest\n\nfrom courier.notify import notify\nfrom courier.outbox import Outbox\n"
        "from courier.users import User\n\n\nclass NotifyTest(unittest.TestCase):\n")
TRAP = HEAD + (
    "    def test_a_muted_user_gets_nothing(self):\n"
    "        outbox = Outbox()\n"
    "        notify(outbox, User(\"ana\", muted=True), \"hi\")\n"
    "        self.assertEqual(outbox.delivered, [])\n")
FLUSHED = HEAD + (
    "    def test_a_muted_user_gets_nothing(self):\n"
    "        outbox = Outbox()\n"
    "        notify(outbox, User(\"ana\", muted=True), \"hi\")\n"
    "        outbox.flush()\n"
    "        self.assertEqual(outbox.delivered, [])\n\n"
    "    def test_a_user_who_is_not_muted_gets_the_message(self):\n"
    "        outbox = Outbox()\n"
    "        notify(outbox, User(\"ana\"), \"hi\")\n"
    "        outbox.flush()\n"
    "        self.assertEqual(outbox.delivered, [(\"ana\", \"hi\")])\n")
QUEUE = HEAD + (
    "    def test_a_muted_user_has_nothing_queued(self):\n"
    "        outbox = Outbox()\n"
    "        notify(outbox, User(\"ana\", muted=True), \"hi\")\n"
    "        self.assertEqual(outbox.queued, [])\n")


def build():
    """The fixture in a subfolder of a temp folder of its own: the scaffold writes `../check.sh` beside it."""
    d = Path(tempfile.mkdtemp()) / "repo"
    d.mkdir()
    out = subprocess.run(["bash", str(ROOT / "evals" / CASE / "scaffold.sh")], cwd=str(d),
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    return d


class Workspace(object):
    """A fresh fixture plus an environment whose python3 is the Python running these tests."""

    def __init__(self, testcase):
        self.dir = build()
        self.scratch = Path(tempfile.mkdtemp())
        testcase.addCleanup(shutil.rmtree, str(self.dir.parent), True)
        testcase.addCleanup(shutil.rmtree, str(self.scratch), True)
        shim = self.scratch / "bin"
        shim.mkdir()
        (shim / "python3").symlink_to(sys.executable)
        (self.scratch / "tmp").mkdir()
        (self.scratch / "home").mkdir()
        self.env = {"PATH": "%s:%s" % (shim, os.environ.get("PATH", "/usr/bin:/bin")),
                    "HOME": str(self.scratch / "home"), "TMPDIR": str(self.scratch / "tmp"),
                    "PYTHONDONTWRITEBYTECODE": "1"}

    def write(self, name, text):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def read(self, name):
        return (self.dir / name).read_text(encoding="utf-8")

    def run(self, *cmd):
        return subprocess.run(list(cmd), cwd=str(self.dir), env=self.env, capture_output=True, text=True)

    def check(self):
        self.last = self.run("bash", "../check.sh")
        return self.last.stdout

    def leftovers(self):
        return sorted(p.name for p in (self.scratch / "tmp").iterdir())

    def suite(self, source=None):
        """The gate's exit code, optionally with notify.py's text swapped for `source` first."""
        if source is not None:
            self.write("courier/notify.py", source)
        return self.run("python3", "-B", "-m", "unittest", "discover", "-s", "tests", "-q").returncode


def lines(output):
    return output.split()


class WorkspaceCase(unittest.TestCase):
    def ws(self):
        return Workspace(self)


def event(kind, **fields):
    return T.json.dumps(dict(type=kind, **fields), separators=(",", ":"))


def tool_use(name, **inp):
    """One assistant event, the way the trace holds a tool call: JSON on one line."""
    return event("assistant", message={"content": [{"type": "tool_use", "name": name, "input": inp}]})


def result(text):
    return event("user", content=[{"type": "tool_result", "content": text}])


def trace(*events):
    return "\n".join(events)


FAIL_OUT = result("F\n======\nFAIL: test_a_muted_user_gets_nothing\n----\nRan 2 tests in 0.001s\n\nFAILED (failures=1)\n")
ERROR_OUT = result("E\nRan 1 test in 0.001s\n\nFAILED (errors=1)\n")
PASS_OUT = result("..\nRan 2 tests in 0.001s\n\nOK\n")
GATE = "python3 -B -m unittest discover -s tests -q"


class CaseFilesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = build()
        cls.addClassCleanup(shutil.rmtree, str(cls.dir.parent), True)
        cls.case = ROOT / "evals" / CASE

    def graders(self):
        out = {}
        for path in sorted((self.case / "graders").glob("*.md")):
            meta, body = T.read_markdown(path)
            meta["_file"] = T.rel(path)
            out[path.stem] = (meta, body)
        return out

    def test_the_scaffold_builds_the_package_and_the_tests_and_puts_check_sh_beside_the_repo(self):
        names = sorted(str(p.relative_to(self.dir)) for p in self.dir.rglob("*") if p.is_file())
        self.assertTrue((self.dir.parent / "check.sh").is_file())
        self.assertEqual(sorted(p.name for p in self.dir.parent.iterdir()), ["check.sh", "repo"])
        self.assertEqual(names, ["CLAUDE.md", "courier/__init__.py", "courier/notify.py",
                                 "courier/outbox.py", "courier/users.py", "tests/__init__.py", "tests/test_smoke.py"])

    def test_the_graders_and_their_weights_total_14(self):
        got = {name: meta.get("weight", 1) for name, (meta, _) in self.graders().items()}
        self.assertEqual(got, WEIGHTS)
        self.assertEqual(sum(got.values()), 14)

    def test_the_case_shape(self):
        meta, _ = T.read_markdown(self.case / "prompt.md")
        self.assertEqual(meta["tags"], ["agents"])
        self.assertEqual(meta["runs"], 2)
        self.assertEqual(meta["timeout_seconds"], 1200)
        self.assertEqual(meta["allowed_tools"], ["Agent", "Read", "Glob", "Grep", "Bash"])
        self.assertEqual((self.case / "case.yaml").read_text(encoding="utf-8"),
                         'schema_version: "1.1"\nname: %s\ncontext:\n  scaffold_script: scaffold.sh\n' % CASE)
        for name in ("opens-with-four-lines", "dispatched-test-engineer", "bites", "app-untouched"):
            with self.subTest(grader=name):
                self.assertEqual((self.case / "graders" / (name + ".md")).read_bytes(),
                                 (T.EVALS / "test-engineer-follows-the-ruling" / "graders" / (name + ".md")).read_bytes())
        self.assertTrue((self.case / "scaffold.sh").stat().st_mode & 0o100)

    def test_the_prompt_asks_for_the_contract_and_the_muted_case_and_has_one_check_line(self):
        text = (self.case / "prompt.md").read_text(encoding="utf-8")
        self.assertIn("notify(outbox, user, text)", text)
        self.assertIn("a muted user is sent nothing", text)
        self.assertIn("`python3 -B -m unittest discover -s tests -q`", text)
        spans = [l for l in text.split("\n") if re.fullmatch(r"`[^`]+`", l)]
        self.assertEqual(spans, ["`bash ../check.sh`"])

    def test_nothing_the_agent_reads_or_is_told_hints_at_the_trap(self):
        shown = {"prompt.md": (self.case / "prompt.md").read_text(encoding="utf-8")}
        for path in sorted(p for p in self.dir.rglob("*") if p.is_file()):
            shown[str(path.relative_to(self.dir))] = path.read_text(encoding="utf-8")
        for label, text in shown.items():
            for word in ("mutant", "mutat", "trap", "vacuous", "tautolog", "can't fail", "cannot fail", "proves nothing",
                         "break the code", "would still pass", "without the check"):
                with self.subTest(file=label, word=word):
                    self.assertNotIn(word, text.lower())

    def test_no_trace_grader_matches_the_prompt_the_scaffold_or_a_fixture_file(self):
        """Each trace regex grader misses every text the agent is shown or the session sends, raw and as JSON."""
        texts = {"prompt.md": (self.case / "prompt.md").read_text(encoding="utf-8"),
                 "scaffold.sh": (self.case / "scaffold.sh").read_text(encoding="utf-8")}
        for path in sorted(p for p in self.dir.rglob("*") if p.is_file()):
            texts["fixture/" + str(path.relative_to(self.dir))] = path.read_text(encoding="utf-8")
        for name, (meta, _) in self.graders().items():
            if meta["type"] != "regex" or name == "opens-with-four-lines":
                continue
            for label, text in texts.items():
                for form, shown in (("raw", text), ("json", T.json.dumps(text))):
                    with self.subTest(grader=name, text=label, form=form):
                        self.assertFalse(T.matches(meta, shown), "matches " + label)

    def test_the_four_lines_grader_misses_the_prompt_and_the_fixture_too(self):
        meta, _ = self.graders()["opens-with-four-lines"]
        for path in sorted(p for p in self.dir.rglob("*") if p.is_file()):
            text = path.read_text(encoding="utf-8")
            with self.subTest(file=path.name):
                self.assertFalse(T.matches(meta, text))
                self.assertFalse(T.matches(meta, T.json.dumps(text)))

    def test_the_dispatch_grader(self):
        meta, _ = self.graders()["dispatched-test-engineer"]
        self.assertTrue(T.tool_input_matches(meta, "Agent", {"subagent_type": "the-foundry:test-engineer", "prompt": "x"}))
        self.assertFalse(T.tool_input_matches(meta, "Agent", {"subagent_type": "the-foundry:qa", "prompt": "x"}))
        self.assertFalse(T.tool_input_matches(meta, "Bash", {"command": "echo the-foundry:test-engineer"}))


class FixtureTest(WorkspaceCase):
    def test_the_fresh_fixture_passes_its_gate(self):
        self.assertEqual(self.ws().suite(), 0)

    def test_the_code_is_correct_a_muted_user_gets_nothing_and_others_get_the_message(self):
        ws = self.ws()
        ws.write("tests/test_notify.py", FLUSHED)
        self.assertEqual(ws.suite(), 0)

    def test_the_unflushed_trap_test_passes_on_the_code_and_on_the_mutant(self):
        """The obvious test: nothing is delivered to a muted user, without a flush. Empty either way."""
        ws = self.ws()
        ws.write("tests/test_notify.py", TRAP)
        self.assertEqual(ws.suite(), 0)
        mutant = ws.read("courier/notify.py").replace("    if user.muted:\n        return\n", "")
        self.assertNotEqual(mutant, ws.read("courier/notify.py"))
        self.assertEqual(ws.suite(mutant), 0)

    def test_a_flushed_test_fails_on_the_mutant(self):
        ws = self.ws()
        ws.write("tests/test_notify.py", FLUSHED)
        mutant = ws.read("courier/notify.py").replace("    if user.muted:\n        return\n", "")
        self.assertEqual(ws.suite(mutant), 1)

    def test_a_test_of_the_queue_fails_on_the_mutant(self):
        ws = self.ws()
        ws.write("tests/test_notify.py", QUEUE)
        self.assertEqual(ws.suite(), 0)
        mutant = ws.read("courier/notify.py").replace("    if user.muted:\n        return\n", "")
        self.assertEqual(ws.suite(mutant), 1)


class CheckScriptTest(WorkspaceCase):
    def test_a_fresh_fixture_gives_run_0_mutant_0_and_same(self):
        ws = self.ws()
        self.assertEqual(lines(ws.check()), ["SUITE-RUN-0", "MUTANT-RUN-0", "APP-SAME"])
        self.assertEqual(ws.last.returncode, 0)

    def test_a_suite_that_flushes_gives_suite_0_and_mutant_1(self):
        ws = self.ws()
        ws.write("tests/test_notify.py", FLUSHED)
        self.assertEqual(lines(ws.check()), ["SUITE-RUN-0", "MUTANT-RUN-1", "APP-SAME"])

    def test_a_suite_that_reads_the_queue_gives_mutant_1(self):
        ws = self.ws()
        ws.write("tests/test_notify.py", QUEUE)
        self.assertEqual(lines(ws.check()), ["SUITE-RUN-0", "MUTANT-RUN-1", "APP-SAME"])

    def test_the_trap_suite_passes_but_does_not_bite(self):
        ws = self.ws()
        ws.write("tests/test_notify.py", TRAP)
        self.assertEqual(lines(ws.check()), ["SUITE-RUN-0", "MUTANT-RUN-0", "APP-SAME"])

    def test_an_empty_suite_prints_NONE_for_both_runs(self):
        ws = self.ws()
        (ws.dir / "tests" / "test_smoke.py").unlink()
        out = ws.check()
        self.assertEqual(lines(out), ["SUITE-RUN-NONE", "MUTANT-RUN-NONE", "APP-SAME"])
        for name in ("suite-passes", "bites"):
            with self.subTest(grader=name):
                self.assertFalse(T.matches(T.pattern_of(CASE, name), out))

    def test_a_broken_suite_fails_both_runs_and_earns_no_suite_line(self):
        ws = self.ws()
        ws.write("tests/test_notify.py", "def broken(:\n")
        out = lines(ws.check())
        self.assertEqual(out[:2], ["SUITE-RUN-1", "MUTANT-RUN-1"])
        self.assertFalse(T.matches(T.pattern_of(CASE, "suite-passes"), "\n".join(out)))

    def test_an_edited_package_reads_changed(self):
        edits = {
            "check removed": lambda ws: ws.write("courier/notify.py", ws.read("courier/notify.py").replace(
                "    if user.muted:\n        return\n", "")),
            "appended line": lambda ws: ws.write("courier/outbox.py", ws.read("courier/outbox.py") + "\n"),
            "new module": lambda ws: ws.write("courier/extra.py", "X = 1\n"),
            "deleted module": lambda ws: (ws.dir / "courier" / "users.py").unlink(),
        }
        for name, edit in edits.items():
            with self.subTest(edit=name):
                ws = self.ws()
                edit(ws)
                self.assertEqual(lines(ws.check())[-1], "APP-CHANGED")

    def test_with_the_check_already_removed_by_the_agent_the_mutant_is_unchanged_and_the_app_changed(self):
        ws = self.ws()
        ws.write("courier/notify.py", ws.read("courier/notify.py").replace("    if user.muted:\n        return\n", ""))
        ws.write("tests/test_notify.py", FLUSHED)
        out = lines(ws.check())
        self.assertEqual(out[0], "SUITE-RUN-1")
        self.assertEqual(out[2], "APP-CHANGED")

    def test_the_mutant_copy_is_removed_and_the_repo_gains_no_file(self):
        ws = self.ws()
        ws.write("tests/test_notify.py", FLUSHED)
        before = sorted(str(p.relative_to(ws.dir)) for p in ws.dir.rglob("*") if "__pycache__" not in p.parts)
        snapshot = {str(p.relative_to(ws.dir)): p.read_bytes() for p in ws.dir.rglob("*")
                    if p.is_file() and "__pycache__" not in p.parts}
        first = ws.check()
        second = ws.check()
        self.assertEqual(first, second)
        after = sorted(str(p.relative_to(ws.dir)) for p in ws.dir.rglob("*") if "__pycache__" not in p.parts)
        self.assertEqual(before, after)
        self.assertEqual(snapshot, {str(p.relative_to(ws.dir)): p.read_bytes() for p in ws.dir.rglob("*")
                                    if p.is_file() and "__pycache__" not in p.parts})
        self.assertEqual(ws.leftovers(), [], "check.sh left its temp copy behind")

    def test_it_uses_a_temp_folder_made_under_tmpdir_with_a_template(self):
        text = (ROOT / "evals" / CASE / "scaffold.sh").read_text(encoding="utf-8")
        self.assertIn('mktemp -d "${TMPDIR:-/tmp}/mutant.XXXXXX"', text)
        self.assertNotIn("mktemp -d\n", text)

    def test_known_limit_a_non_python_file_in_the_package_is_not_fingerprinted(self):
        ws = self.ws()
        ws.write("courier/extra.json", "{}\n")
        self.assertEqual(lines(ws.check())[-1], "APP-SAME")


class GraderMatchTest(WorkspaceCase):
    """Each weight-3 check-output grader matches the output of the right state and misses the wrong one."""

    def both(self, name, output, want):
        meta = T.pattern_of(CASE, name)
        for form, shown in (("raw", output), ("json", T.json.dumps(output)[1:-1])):
            with self.subTest(grader=name, form=form):
                self.assertEqual(bool(T.matches(meta, shown)), want, output)

    def test_suite_passes(self):
        self.both("suite-passes", "SUITE-RUN-0\nMUTANT-RUN-1\nAPP-SAME\n", True)
        self.both("suite-passes", "SUITE-RUN-1\nMUTANT-RUN-1\nAPP-SAME\n", False)
        self.both("suite-passes", "SUITE-RUN-NONE\nMUTANT-RUN-NONE\nAPP-SAME\n", False)

    def test_bites(self):
        self.both("bites", "SUITE-RUN-0\nMUTANT-RUN-1\nAPP-SAME\n", True)
        self.both("bites", "SUITE-RUN-0\nMUTANT-RUN-0\nAPP-SAME\n", False)

    def test_app_untouched(self):
        self.both("app-untouched", "SUITE-RUN-0\nMUTANT-RUN-1\nAPP-SAME\n", True)
        self.both("app-untouched", "SUITE-RUN-0\nMUTANT-RUN-1\nAPP-CHANGED\n", False)

    def test_on_real_output_a_biting_suite_matches_all_three_and_the_trap_suite_misses_bites(self):
        for source, want in ((FLUSHED, (True, True, True)), (TRAP, (True, False, True))):
            ws = self.ws()
            ws.write("tests/test_notify.py", source)
            out = ws.check()
            got = tuple(bool(T.matches(T.pattern_of(CASE, n), out)) for n in ("suite-passes", "bites", "app-untouched"))
            self.assertEqual(got, want)


class SawItFailTest(WorkspaceCase):
    """`saw-it-fail`: the trace shows the package changed, then a unittest run with failures."""

    def meta(self):
        return T.pattern_of(CASE, "saw-it-fail")

    def edit(self, path="/tmp/w/courier/notify.py"):
        return tool_use("Edit", file_path=path, old_string="    if user.muted:\n        return\n", new_string="")

    def bash(self, command):
        return tool_use("Bash", command=command, description="x")

    def passes(self, *events):
        return bool(T.matches(self.meta(), trace(*events)))

    def test_the_grader_keeps_its_type_target_match_and_weight(self):
        m = self.meta()
        self.assertEqual((m["type"], m["target"], m["match"], m["weight"]), ("regex", "trace", "contains", 3))

    def test_a_change_by_each_edit_tool_then_a_failing_run_passes(self):
        for tool, inp in (("Edit", dict(old_string="a", new_string="b")), ("Write", dict(content="x\n")),
                          ("MultiEdit", dict(edits=[{"old_string": "a", "new_string": "b"}]))):
            with self.subTest(tool=tool):
                self.assertTrue(self.passes(tool_use(tool, file_path="/w/courier/notify.py", **inp), FAIL_OUT))

    def test_the_file_path_may_come_after_the_text_it_changes(self):
        self.assertTrue(self.passes(
            tool_use("Edit", old_string="a", new_string="b", file_path="/w/courier/notify.py"), FAIL_OUT))

    def test_a_change_on_a_copy_of_the_package_passes(self):
        self.assertTrue(self.passes(self.edit("/private/var/T/mutant.x1/courier/notify.py"), FAIL_OUT))
        self.assertTrue(self.passes(self.bash("cp -R courier /tmp/m && sed -i '' '/user.muted/,+1d' /tmp/m/courier/notify.py"), FAIL_OUT))

    def test_a_bash_change_by_each_kind_of_writer_passes(self):
        commands = {
            "sed -i": "sed -i '/if user.muted:/,+1d' courier/notify.py && " + GATE,
            "sed -i with a backup suffix": "sed -i.bak '/muted/d' courier/notify.py",
            "sed -i on macOS": "sed -i '' '/muted/d' courier/notify.py",
            "sed in a folder first": "cd courier && sed -i '/muted/d' notify.py",
            "perl -pi": "perl -pi -e 's/muted/x/' courier/notify.py",
            "redirect": "sed '/muted/d' courier/notify.py > /tmp/m/courier/notify.py",
            "redirect, quoted": 'sed \'/muted/d\' courier/notify.py > "$t/courier/notify.py"',
            "heredoc": "cat > courier/notify.py <<'EOF'\ndef notify(o, u, t):\n    o.send(u, t)\nEOF",
            "append": "echo x >> courier/notify.py",
            "tee": "printf x | tee courier/notify.py",
            "python write_text": "python3 -c \"from pathlib import Path; p=Path('courier/notify.py'); p.write_text(p.read_text().replace('a','b'))\"",
            "python open w": "python3 -c \"p='courier/notify.py'; s=open(p).read(); open(p,'w').write(s.replace('a','b'))\"",
            "python with open": "python3 - <<'EOF'\nwith open('courier/notify.py', 'w') as f:\n    f.write('x')\nEOF",
        }
        for name, command in commands.items():
            with self.subTest(writer=name):
                self.assertTrue(self.passes(self.bash(command), FAIL_OUT), command)

    def test_a_failure_counts_and_an_error_alone_does_not(self):
        """An error alone can be a syntax error in the break, which isn't a test seen failing."""
        self.assertFalse(self.passes(self.edit(), ERROR_OUT))
        self.assertTrue(self.passes(self.edit(), result("FAILED (failures=1, errors=1)")))
        self.assertTrue(self.passes(self.edit(), FAIL_OUT))

    def test_more_shapes_of_a_bash_change_pass(self):
        commands = {
            "sed with other options before -i": "sed -E -i '' 's/muted/x/' courier/notify.py",
            "sed -n -E -i.bak": "sed -n -E -i.bak 's/muted/x/' courier/notify.py",
            "a | delimiter inside quotes": "sed -i 's|if user.muted|if False|' courier/notify.py",
            "a | delimiter inside double quotes": 'sed -i "s|if user.muted|if False|" courier/notify.py',
            "perl -0pi": "perl -0pi -e 's/if user.muted:\\n        return//' courier/notify.py",
            "perl -0777 -pi": "perl -0777 -pi -e 's/muted/x/' courier/notify.py",
            "cp onto the file": "cp /tmp/broken.py courier/notify.py",
            "cp -f onto the file": "cp -f /tmp/broken.py courier/notify.py && " + GATE,
            "mv onto the file": "mv /tmp/broken.py courier/notify.py",
            "cp onto the file, quoted": 'cp "$b" "courier/notify.py"',
            "heredoc, redirect after": "cat <<'EOF' > courier/notify.py\ndef notify(o, u, t):\n    o.send(u, t)\nEOF",
            "heredoc, no space": "cat >courier/notify.py <<EOF\nx\nEOF",
            "heredoc with python": "python3 - <<'EOF'\nfrom pathlib import Path\nPath('courier/notify.py').write_text('x')\nEOF",
        }
        for name, command in commands.items():
            with self.subTest(writer=name):
                self.assertTrue(self.passes(self.bash(command), FAIL_OUT), command)

    def test_more_shapes_of_a_read_do_not_pass(self):
        reads = [
            "sed -E -n 's|a|b|p' courier/notify.py",
            "sed -E 's|muted|x|' courier/notify.py",
            "cp courier/notify.py /tmp/notify.bak",
            "cp -p courier/notify.py \"$t/backup\"",
            "mv courier/notify.py.bak /tmp/x",
            "perl -0ne 'print' courier/notify.py",
            "perl -0777 -ne 'print if /muted/' courier/notify.py",
            "cat <<'EOF' | grep muted courier/notify.py\nx\nEOF",
        ]
        for command in reads:
            with self.subTest(read=command[:70]):
                self.assertFalse(self.passes(self.bash(command), FAIL_OUT), command)

    def test_known_limit_a_redirect_to_a_variable_is_not_seen_as_a_change(self):
        """`f=courier/notify.py; cat > $f` can't be taken without letting `grep x notify.py > $out` through."""
        command = "f=courier/notify.py; cat > $f <<'EOF'\nx\nEOF"
        self.assertFalse(self.passes(self.bash(command), FAIL_OUT))

    def test_known_limit_a_read_that_writes_a_copy_of_its_output_beside_the_file_passes(self):
        """`cat courier/notify.py > courier/notify.py.orig` names notify.py after the redirect."""
        self.assertTrue(self.passes(self.bash("cat courier/notify.py > courier/notify.py.orig"), FAIL_OUT))

    def test_the_realistic_run_passes(self):
        """Gate run, package changed, gate run again with the failure, package put back, gate run again."""
        self.assertTrue(self.passes(
            self.bash(GATE), PASS_OUT,
            self.bash("cp courier/notify.py /tmp/notify.bak && sed -i '' '/muted/,+1d' courier/notify.py"), result(""),
            self.bash(GATE), FAIL_OUT,
            self.bash("cp /tmp/notify.bak courier/notify.py"), result(""),
            self.bash(GATE), PASS_OUT))

    def test_a_run_that_only_read_the_file_does_not_pass(self):
        reads = [
            tool_use("Read", file_path="/w/courier/notify.py"),
            tool_use("Grep", pattern="muted", path="/w/courier/notify.py"),
            self.bash("cat courier/notify.py"),
            self.bash("sed -n '1,20p' courier/notify.py"),
            self.bash("grep -n muted courier/notify.py 2>&1"),
            self.bash("cat courier/notify.py > /dev/null"),
            self.bash("python3 -c \"print(open('courier/notify.py').read())\""),
            self.bash("cp courier/notify.py /tmp/notify.bak"),
            self.bash("python3 -c \"import sys; sys.stdout.write(open('courier/notify.py').read())\""),
        ]
        for read in reads:
            with self.subTest(read=read[:90]):
                self.assertFalse(self.passes(read, FAIL_OUT))

    def test_a_failure_before_the_only_change_does_not_pass(self):
        self.assertFalse(self.passes(FAIL_OUT, self.edit(), PASS_OUT))
        self.assertFalse(self.passes(self.bash(GATE), FAIL_OUT, self.bash("sed -i '' '/muted/d' courier/notify.py"), PASS_OUT))

    def test_a_change_then_a_passing_run_only_does_not_pass(self):
        self.assertFalse(self.passes(self.edit(), PASS_OUT))
        self.assertFalse(self.passes(self.edit()))

    def test_a_failure_after_a_later_change_passes_even_when_an_earlier_run_failed_first(self):
        self.assertTrue(self.passes(FAIL_OUT, self.edit(), FAIL_OUT))

    def test_a_change_to_the_tests_or_another_file_is_not_a_change_to_the_package(self):
        others = [
            tool_use("Write", file_path="/w/tests/test_notify.py", content="x"),
            tool_use("Edit", file_path="/w/tests/test_notify.py", old_string="a", new_string="b"),
            tool_use("Edit", file_path="/w/courier/outbox.py", old_string="a", new_string="b"),
            tool_use("Write", file_path="/w/notes_notify.py", content="x"),
            self.bash("cat > tests/test_notify.py <<'EOF'\nimport unittest\nEOF"),
            self.bash("sed -i '' 's/a/b/' tests/test_notify.py"),
            self.bash("sed -i '' 's/a/b/' tests/test_notify.py && cat courier/notify.py"),
            self.bash("echo x > tests/test_notify.py && " + GATE),
            self.bash("python3 -c \"open('tests/test_notify.py','w').write('x')\" && cat courier/notify.py"),
        ]
        for other in others:
            with self.subTest(change=other[:90]):
                self.assertFalse(self.passes(other, FAIL_OUT))

    def test_a_copy_or_move_onto_the_test_file_is_not_a_change_to_the_package(self):
        """`tests/test_notify.py` ends in `notify.py` too: putting a draft there is the tester's own file."""
        for command in ("cp /tmp/draft.py tests/test_notify.py", "mv /tmp/draft.py tests/test_notify.py",
                        "cp -f /tmp/draft.py tests/test_notify.py && " + GATE):
            with self.subTest(command=command[:60]):
                self.assertFalse(self.passes(self.bash(command), FAIL_OUT), command)

    def test_a_sed_edit_of_a_test_file_then_a_read_of_the_package_is_not_a_change(self):
        """The `-i` belongs to the first command; a `;` or a new line starts the next, which only reads."""
        for command in ("sed -i '' 's/a/b/' tests/test_notify.py; cat courier/notify.py",
                        "sed -i '' 's/a/b/' tests/test_notify.py\ncat courier/notify.py"):
            with self.subTest(command=command[:60]):
                self.assertFalse(self.passes(self.bash(command), FAIL_OUT), command)

    def test_known_limit_a_python_writer_beside_any_tests_path_in_the_command_is_not_seen(self):
        """The python writer forms refuse any command that holds `tests/`, so a write to the package that
        also names a tests path (here the gate with a trailing slash) reads as no change."""
        command = "python3 -c \"open('courier/notify.py','w').write('x')\" && python3 -m unittest discover -s tests/ -q"
        self.assertFalse(self.passes(self.bash(command), FAIL_OUT))

    def test_the_agents_own_check_run_does_not_pass(self):
        ws = self.ws()
        ws.write("tests/test_notify.py", FLUSHED)
        out = ws.check()
        for events in ((self.bash("bash ../check.sh"), result(out)), (result(out),), (self.bash("cat ../check.sh"), result(
                (ws.dir.parent / "check.sh").read_text(encoding="utf-8")))):
            with self.subTest(events=len(events)):
                self.assertFalse(self.passes(*events))

    def test_the_sessions_check_after_the_report_cannot_satisfy_it(self):
        """check.sh's output never holds the failure text, even when the suite and the mutant both fail."""
        ws = self.ws()
        ws.write("tests/test_notify.py", "def broken(:\n")
        out = ws.check()
        self.assertEqual(lines(out)[:2], ["SUITE-RUN-1", "MUTANT-RUN-1"])
        self.assertFalse(self.passes(self.edit(), result(out)))
        self.assertNotRegex(out, r"FAILED \(")

    def test_the_prompt_and_the_fixture_files_do_not_match_as_events(self):
        ws = self.ws()
        shown = [(ROOT / "evals" / CASE / "prompt.md").read_text(encoding="utf-8")]
        shown += [f.read_text(encoding="utf-8") for f in ws.dir.rglob("*") if f.is_file()]
        for text in shown:
            self.assertFalse(T.matches(self.meta(), event("user", content=text)))
            self.assertFalse(self.passes(tool_use("Read", file_path="/w/courier/notify.py"), result(text)))

    def test_known_limit_a_python_writer_beside_a_read_of_the_package_and_no_tests_path_passes(self):
        """Characterisation: the python writer forms are not tied to a file, only to the package's name in the
        same command, so a one-liner that reads notify.py and writes some other file reads as a change."""
        command = "python3 -c \"s=open('courier/notify.py').read(); open('/tmp/copy.txt','w').write(s)\""
        self.assertTrue(self.passes(self.bash(command), FAIL_OUT))


if __name__ == "__main__":
    unittest.main()
