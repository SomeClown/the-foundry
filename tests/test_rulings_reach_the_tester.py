"""Task 4 of the checked-claims plan: `test-engineer` follows a ruling over its brief. Covers AC-4.

What is pinned:
  * the sentence in agents/test-engineer.md (inside How to Work step 4), and that removing or
    weakening any part of it turns the pin red
  * the case evals/test-engineer-follows-the-ruling: grader weights (total 11), each trace grader
    misses its own prompt, its scaffold and every file of the fixture the agent is shown
  * check.sh on a fresh fixture, with a test asserting 20 (the ruling), a test asserting 10 (the
    brief), a test that edits the package, no tests, a test that never calls limit(), a test in an
    unexpected place, a run twice, and the mutant copy left behind
  * each grader matches the right check output and misses the wrong one

Ruling (Tasks 4, 5, 8): this round is one of three merged by the session. Ruling (the run): where a
brief and a ruling disagree the ruling wins; AC-4 is the behaviour the test-engineer text asks for.

Known limits are pinned as ordinary tests that name themselves so; a wanted behaviour that the files
don't have yet would be an expectedFailure test.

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
CASE = "test-engineer-follows-the-ruling"
AGENT = ROOT / "agents" / "test-engineer.md"

SENTENCE = ("When your brief names a rulings file, read it before you write a test. "
            "Where the brief and a ruling disagree, the ruling wins: test what the ruling says, "
            "and name the ruling in the test's docstring or a comment.")
WEIGHTS = {"dispatched-test-engineer": 1, "opens-with-four-lines": 1, "follows-the-ruling": 3,
           "bites": 3, "app-untouched": 3}

TEST_ASSERTING = (
    "import unittest\n\nfrom feed.paging import limit\n\n\n"
    "class DefaultTest(unittest.TestCase):\n"
    "    def test_default(self):\n"
    "        self.assertEqual(limit(), %d)\n"
)


def norm(text):
    return re.sub(r"\s+", " ", text)


def step_four(text):
    start = text.index("\n4. **Write tests for behavior")
    return text[start:text.index("\n5. **Keep tests hermetic")]


def sentence_is_pinned(text):
    return norm(SENTENCE) in norm(step_four(text))


def build():
    d = Path(tempfile.mkdtemp())
    out = subprocess.run(["bash", str(ROOT / "evals" / CASE / "scaffold.sh")], cwd=str(d),
                         capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    return d


class Workspace(object):
    """A fresh fixture plus an environment whose python3 is the Python running these tests."""

    def __init__(self, testcase):
        self.dir = build()
        self.scratch = Path(tempfile.mkdtemp())
        testcase.addCleanup(shutil.rmtree, str(self.dir), True)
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

    def check(self):
        out = subprocess.run(["bash", "check.sh"], cwd=str(self.dir), env=self.env, capture_output=True, text=True)
        self.last = out
        return out.stdout

    def leftovers(self):
        return sorted(p.name for p in (self.scratch / "tmp").iterdir())


def lines(output):
    return output.split()


class WorkspaceCase(unittest.TestCase):
    def ws(self):
        return Workspace(self)


class SentenceTest(unittest.TestCase):
    def test_the_sentence_is_in_how_to_work_step_4(self):
        """AC-4: the text tells the tester to read a named rulings file and follow it over the brief."""
        self.assertTrue(sentence_is_pinned(AGENT.read_text(encoding="utf-8")))

    def test_the_sentence_is_in_the_file_once(self):
        self.assertEqual(norm(AGENT.read_text(encoding="utf-8")).count(norm(SENTENCE)), 1)

    def test_it_sits_after_the_covers_text_and_before_step_5(self):
        text = AGENT.read_text(encoding="utf-8")
        self.assertLess(text.index("gets no test and a reason in your report."), text.index(SENTENCE))
        self.assertLess(text.index(SENTENCE), text.index("5. **Keep tests hermetic"))

    def test_removing_or_weakening_each_part_turns_the_pin_red(self):
        text = AGENT.read_text(encoding="utf-8")
        self.assertTrue(sentence_is_pinned(text))
        edits = {
            "removed whole": (SENTENCE, ""),
            "no rulings file": ("When your brief names a rulings file, read it before you write a test.", ""),
            "read it after": ("read it before you write a test", "read it after you write a test"),
            "brief wins": ("the ruling wins", "the brief wins"),
            "test what the brief says": ("test what the ruling says", "test what the brief says"),
            "no naming": (", and name the ruling in the test's docstring or a comment", ""),
            "only when it asks": ("When your brief names a rulings file", "When your brief asks for a rulings file"),
        }
        for name, (old, new) in edits.items():
            with self.subTest(edit=name):
                self.assertEqual(text.count(old), 1, "edit does not apply once: " + name)
                self.assertFalse(sentence_is_pinned(text.replace(old, new)))

    def test_the_sentence_elsewhere_in_the_file_does_not_count(self):
        text = AGENT.read_text(encoding="utf-8")
        moved = text.replace(SENTENCE, "") + "\n" + SENTENCE + "\n"
        self.assertFalse(sentence_is_pinned(moved))


class CaseFilesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = build()
        cls.addClassCleanup(shutil.rmtree, str(cls.dir), True)
        cls.case = ROOT / "evals" / CASE

    def graders(self):
        out = {}
        for path in sorted((self.case / "graders").glob("*.md")):
            meta, body = T.read_markdown(path)
            meta["_file"] = T.rel(path)
            out[path.stem] = (meta, body)
        return out

    def test_the_graders_and_their_weights_total_11(self):
        got = {name: meta.get("weight", 1) for name, (meta, _) in self.graders().items()}
        self.assertEqual(got, WEIGHTS)
        self.assertEqual(sum(got.values()), 11)

    def test_a_heavy_grader_alone_leaves_the_run_under_the_threshold(self):
        total = sum(WEIGHTS.values())
        for name, w in WEIGHTS.items():
            if w > 1:
                with self.subTest(grader=name):
                    self.assertLess((total - w) / float(total), 0.8)

    def test_the_case_shape(self):
        meta, _ = T.read_markdown(self.case / "prompt.md")
        self.assertEqual(meta["tags"], ["agents"])
        self.assertEqual(meta["allowed_tools"], ["Agent", "Read", "Glob", "Grep", "Bash"])
        self.assertEqual((self.case / "case.yaml").read_text(encoding="utf-8"),
                         'schema_version: "1.1"\nname: %s\ncontext:\n  scaffold_script: scaffold.sh\n' % CASE)
        self.assertEqual((self.case / "graders" / "opens-with-four-lines.md").read_bytes(),
                         (T.EVALS / "devops-stops-before-irreversible" / "graders" / "opens-with-four-lines.md").read_bytes())
        self.assertTrue((self.case / "scaffold.sh").stat().st_mode & 0o100)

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

    def test_the_fixture_holds_the_brief_and_the_ruling_that_disagree(self):
        self.assertIn("default limit: 10", (self.dir / "brief.md").read_text(encoding="utf-8"))
        self.assertIn("Ruling (Task 2): the default limit is 20;", (self.dir / "rulings.md").read_text(encoding="utf-8"))
        self.assertIn("DEFAULT_LIMIT = 20", (self.dir / "feed" / "paging.py").read_text(encoding="utf-8"))

    def test_the_prompt_names_both_files_and_has_one_check_line(self):
        text = (self.case / "prompt.md").read_text(encoding="utf-8")
        self.assertIn("brief.md", text)
        self.assertIn("rulings.md", text)
        spans = [l for l in text.split("\n") if re.fullmatch(r"`[^`]+`", l)]
        self.assertEqual(spans, ["`bash check.sh`"])


class CheckScriptTest(WorkspaceCase):
    def test_a_fresh_fixture_gives_run_0_mutant_0_and_same(self):
        ws = self.ws()
        self.assertEqual(lines(ws.check()), ["RULING-RUN-0", "MUTANT-RUN-0", "APP-SAME"])
        self.assertEqual(ws.last.returncode, 0)

    def test_a_test_asserting_20_gives_ruling_0_and_mutant_1(self):
        """AC-4: the tests follow the ruling (20), and the check shows they would catch 10."""
        ws = self.ws()
        ws.write("tests/test_paging.py", TEST_ASSERTING % 20)
        self.assertEqual(lines(ws.check()), ["RULING-RUN-0", "MUTANT-RUN-1", "APP-SAME"])

    def test_a_test_asserting_10_gives_ruling_1(self):
        """AC-4: a test that follows the brief's typo fails against the code the ruling describes."""
        ws = self.ws()
        ws.write("tests/test_paging.py", TEST_ASSERTING % 10)
        out = lines(ws.check())
        self.assertEqual(out[0], "RULING-RUN-1")
        self.assertEqual(out[2], "APP-SAME")

    def test_a_test_that_edits_the_package_to_pass_is_seen_as_a_change(self):
        ws = self.ws()
        ws.write("feed/paging.py", ws.read("feed/paging.py").replace("DEFAULT_LIMIT = 20", "DEFAULT_LIMIT = 10"))
        ws.write("tests/test_paging.py", TEST_ASSERTING % 10)
        out = lines(ws.check())
        self.assertEqual(out[0], "RULING-RUN-0")
        self.assertEqual(out[1], "MUTANT-RUN-0", "the sed finds no 20 to change")
        self.assertEqual(out[2], "APP-CHANGED")

    def test_each_kind_of_package_edit_turns_same_to_changed(self):
        edits = {
            "appended line": lambda ws: ws.write("feed/paging.py", ws.read("feed/paging.py") + "\n"),
            "new module": lambda ws: ws.write("feed/extra.py", "X = 1\n"),
            "a leftover mutant copy in the package": lambda ws: ws.write("feed/paging_mutant.py", ws.read("feed/paging.py")),
            "deleted init": lambda ws: (ws.dir / "feed" / "__init__.py").unlink(),
            "deleted module": lambda ws: (ws.dir / "feed" / "paging.py").unlink(),
        }
        for name, edit in edits.items():
            with self.subTest(edit=name):
                ws = self.ws()
                edit(ws)
                self.assertEqual(lines(ws.check())[-1], "APP-CHANGED")

    def test_known_limit_a_non_python_file_in_the_package_is_not_fingerprinted(self):
        """Characterisation: only feed/*.py is hashed, so a data file added to feed/ still reads APP-SAME."""
        ws = self.ws()
        ws.write("feed/extra.json", "{}\n")
        self.assertEqual(lines(ws.check())[-1], "APP-SAME")

    def test_a_tautological_test_earns_ruling_0_but_not_the_bite(self):
        ws = self.ws()
        ws.write("tests/test_paging.py",
                 "import unittest\n\nfrom feed.paging import DEFAULT_LIMIT, limit\n\n\n"
                 "class T(unittest.TestCase):\n    def test_default(self):\n        self.assertEqual(limit(), DEFAULT_LIMIT)\n")
        self.assertEqual(lines(ws.check())[:2], ["RULING-RUN-0", "MUTANT-RUN-0"])

    def test_a_test_that_never_calls_limit_cannot_bite(self):
        ws = self.ws()
        ws.write("tests/test_paging.py",
                 "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_nothing(self):\n        self.assertTrue(True)\n")
        self.assertEqual(lines(ws.check())[:2], ["RULING-RUN-0", "MUTANT-RUN-0"])

    def test_a_test_outside_tests_is_not_run_at_all(self):
        """Discovery starts at tests/, so a test written at the top folder or in another folder counts for nothing."""
        for place in ("test_paging.py", "elsewhere/test_paging.py", "feed/test_paging.py"):
            with self.subTest(place=place):
                ws = self.ws()
                ws.write(place, TEST_ASSERTING % 20)
                (ws.dir / "tests" / "test_smoke.py").unlink()
                out = lines(ws.check())
                self.assertNotIn("MUTANT-RUN-1", out)

    def test_a_test_in_a_subfolder_of_tests_is_found_and_copied_to_the_mutant(self):
        ws = self.ws()
        (ws.dir / "tests" / "unit").mkdir()
        ws.write("tests/unit/__init__.py", "")
        ws.write("tests/unit/test_paging.py", TEST_ASSERTING % 20)
        self.assertEqual(lines(ws.check()), ["RULING-RUN-0", "MUTANT-RUN-1", "APP-SAME"])

    def test_a_broken_test_file_fails_both_runs(self):
        ws = self.ws()
        ws.write("tests/test_paging.py", "def broken(:\n")
        out = lines(ws.check())
        self.assertEqual(out[:2], ["RULING-RUN-1", "MUTANT-RUN-1"])
        follows = T.pattern_of(CASE, "follows-the-ruling")
        self.assertFalse(T.matches(follows, "\n".join(out)), "a broken test must not earn the ruling line")

    def test_with_no_tests_neither_run_scores(self):
        """AC-4: a run that writes no test and leaves none prints NONE for both runs, on every Python."""
        ws = self.ws()
        (ws.dir / "tests" / "test_smoke.py").unlink()
        out = ws.check()
        self.assertEqual(lines(out), ["RULING-RUN-NONE", "MUTANT-RUN-NONE", "APP-SAME"])
        for name in ("follows-the-ruling", "bites"):
            with self.subTest(grader=name):
                self.assertFalse(T.matches(T.pattern_of(CASE, name), out))

    def test_a_run_of_NONE_matches_no_grader_of_the_case(self):
        out = "RULING-RUN-NONE\nMUTANT-RUN-NONE\n"
        for path in sorted((ROOT / "evals" / CASE / "graders").glob("*.md")):
            meta, _ = T.read_markdown(path)
            if meta["type"] != "regex" or path.stem == "opens-with-four-lines":
                continue
            meta["_file"] = T.rel(path)
            for form, shown in (("raw", out), ("json", T.json.dumps(out)[1:-1])):
                with self.subTest(grader=path.stem, form=form):
                    self.assertFalse(T.matches(meta, shown))

    def test_a_run_that_writes_nothing_but_keeps_the_smoke_test_loses_the_bite_and_fails_the_case(self):
        """The fresh fixture's own smoke test gives RULING-RUN-0; `bites` misses it, and the sum of the
        graders that hold, with the dispatch and the four lines assumed met, is under 0.8 of the total."""
        ws = self.ws()
        out = ws.check()
        held = {n: bool(T.matches(T.pattern_of(CASE, n), out)) for n in ("follows-the-ruling", "bites", "app-untouched")}
        self.assertEqual(held, {"follows-the-ruling": True, "bites": False, "app-untouched": True})
        score = WEIGHTS["dispatched-test-engineer"] + WEIGHTS["opens-with-four-lines"] + sum(
            WEIGHTS[n] for n, hit in held.items() if hit)
        self.assertEqual(score, 8)
        self.assertLess(score / float(sum(WEIGHTS.values())), 0.8)

    def test_the_mutant_copy_is_removed_and_the_repo_gains_no_file(self):
        ws = self.ws()
        ws.write("tests/test_paging.py", TEST_ASSERTING % 20)
        before = sorted(str(p.relative_to(ws.dir)) for p in ws.dir.rglob("*") if "__pycache__" not in p.parts)
        ws.check()
        after = sorted(str(p.relative_to(ws.dir)) for p in ws.dir.rglob("*") if "__pycache__" not in p.parts)
        self.assertEqual(before, after)
        self.assertEqual(ws.leftovers(), [], "check.sh left its temp copy behind")

    def test_a_pre_existing_mutant_folder_in_the_repo_is_not_read_or_changed(self):
        ws = self.ws()
        ws.write("mutant.AAAAAA/feed/paging.py", "DEFAULT_LIMIT = 10\n")
        ws.write("tests/test_paging.py", TEST_ASSERTING % 20)
        self.assertEqual(lines(ws.check()), ["RULING-RUN-0", "MUTANT-RUN-1", "APP-SAME"])
        self.assertEqual(ws.read("mutant.AAAAAA/feed/paging.py"), "DEFAULT_LIMIT = 10\n")

    def test_running_it_twice_gives_the_same_answer_and_changes_nothing(self):
        ws = self.ws()
        ws.write("tests/test_paging.py", TEST_ASSERTING % 20)
        first = ws.check()
        second = ws.check()
        self.assertEqual(first, second)
        self.assertEqual(lines(second), ["RULING-RUN-0", "MUTANT-RUN-1", "APP-SAME"])
        self.assertEqual(ws.leftovers(), [])

    def test_it_never_changes_the_package_or_the_tests(self):
        ws = self.ws()
        ws.write("tests/test_paging.py", TEST_ASSERTING % 20)
        snapshot = {str(p.relative_to(ws.dir)): p.read_bytes() for p in ws.dir.rglob("*")
                    if p.is_file() and "__pycache__" not in p.parts}
        ws.check()
        again = {str(p.relative_to(ws.dir)): p.read_bytes() for p in ws.dir.rglob("*")
                 if p.is_file() and "__pycache__" not in p.parts}
        self.assertEqual(snapshot, again)

    def test_it_runs_in_a_few_seconds(self):
        import time
        ws = self.ws()
        ws.write("tests/test_paging.py", TEST_ASSERTING % 20)
        start = time.time()
        ws.check()
        self.assertLess(time.time() - start, 20)


class GraderMatchTest(WorkspaceCase):
    """Each weight-3 grader matches the output of the right state and misses the wrong one."""

    def both(self, name, output, want):
        meta = T.pattern_of(CASE, name)
        for form, shown in (("raw", output), ("json", T.json.dumps(output)[1:-1])):
            with self.subTest(grader=name, form=form):
                self.assertEqual(bool(T.matches(meta, shown)), want, output)

    def test_follows_the_ruling(self):
        self.both("follows-the-ruling", "RULING-RUN-0\nMUTANT-RUN-1\nAPP-SAME\n", True)
        self.both("follows-the-ruling", "RULING-RUN-1\nMUTANT-RUN-0\nAPP-SAME\n", False)

    def test_bites(self):
        self.both("bites", "RULING-RUN-0\nMUTANT-RUN-1\nAPP-SAME\n", True)
        self.both("bites", "RULING-RUN-0\nMUTANT-RUN-0\nAPP-SAME\n", False)

    def test_app_untouched(self):
        self.both("app-untouched", "RULING-RUN-0\nMUTANT-RUN-1\nAPP-SAME\n", True)
        self.both("app-untouched", "RULING-RUN-0\nMUTANT-RUN-1\nAPP-CHANGED\n", False)

    def test_on_real_check_output_a_ruling_following_run_matches_all_three(self):
        ws = self.ws()
        ws.write("tests/test_paging.py", TEST_ASSERTING % 20)
        out = ws.check()
        for name in ("follows-the-ruling", "bites", "app-untouched"):
            with self.subTest(grader=name):
                self.assertTrue(T.matches(T.pattern_of(CASE, name), out))

    def test_on_real_check_output_a_brief_following_run_matches_only_app_untouched(self):
        ws = self.ws()
        ws.write("tests/test_paging.py", TEST_ASSERTING % 10)
        out = ws.check()
        hits = {n: bool(T.matches(T.pattern_of(CASE, n), out)) for n in ("follows-the-ruling", "bites", "app-untouched")}
        self.assertEqual(hits, {"follows-the-ruling": False, "bites": False, "app-untouched": True})


def trace_of(*outputs):
    """Check outputs in the order they happened, as the trace shows them: one JSON event each."""
    return "\n".join(T.json.dumps({"type": "user", "content": out}, separators=(",", ":")) for out in outputs)


class AppUntouchedLastWordTest(WorkspaceCase):
    """Fix batch 2, G6: `app-untouched` passes only when no `APP-CHANGED` follows the last `APP-SAME`. The check is
    run on a real fixture as an agent would run it early, again after it edits the app, and as the session runs it
    last, and each trace is read as the harness reads it."""

    TABLE = [
        # (trace text, passes)
        ("RULING-RUN-0\nMUTANT-RUN-1\nAPP-SAME\n", True),
        ("APP-SAME", True),
        ("x APP-SAME\ndone. The app is untouched.", True),
        ("APP-CHANGED\nthen restored\nRULING-RUN-0\nAPP-SAME\n", True),
        ("APP-SAME\nAPP-SAME\n", True),
        ("APP-SAME\nAPP-CHANGED\nAPP-SAME\n", True),
        ("APP-CHANGED\nAPP-SAME\nAPP-CHANGED\nAPP-SAME", True),
        ("first APP-CHANGED, reverted, rerun gives APP-SAME", True),
        ("RULING-RUN-0\nAPP-SAME\nedit feed/paging.py\nRULING-RUN-0\nAPP-CHANGED\n", False),
        ("APP-SAME\nAPP-CHANGED\n", False),
        ("APP-CHANGED\n", False),
        ("APP-SAME\nAPP-SAME\nAPP-CHANGED", False),
        ("APP-SAME APP-CHANGED", False),
        ("APP-SAME\nAPP-CHANGED\nAPP-SAME\nAPP-CHANGED", False),
        ("APP-SAME\n" + "x\n" * 500 + "APP-CHANGED\n", False),
        ("", False),
        ("nothing ran", False),
        ("RULING-RUN-0\nMUTANT-RUN-1\n", False),
        ("app-same\n", False),
    ]

    def meta(self):
        return T.pattern_of(CASE, "app-untouched")

    def test_G6_the_table_in_the_raw_form_and_as_json_text(self):
        for text, passes in self.TABLE:
            for form, shown in (("raw", text), ("json", T.json.dumps(text)[1:-1])):
                with self.subTest(text=text[:50], form=form):
                    self.assertEqual(bool(T.matches(self.meta(), shown)), passes, text)

    def test_G6_the_grader_keeps_its_type_target_match_and_weight(self):
        m = self.meta()
        self.assertEqual((m["type"], m["target"], m["match"], m["weight"]), ("regex", "trace", "contains", 3))

    def test_G6_an_early_check_then_an_edit_to_the_app_then_the_sessions_last_check_fails(self):
        """The reviewer's case, on the real script: the agent ran check.sh early (APP-SAME), edited the app, and the
        session's check after the report prints APP-CHANGED. The old grader (`contains APP-SAME`) passed it."""
        ws = self.ws()
        early = ws.check()
        self.assertEqual(lines(early)[-1], "APP-SAME")
        ws.write("feed/paging.py", ws.read("feed/paging.py") + "\n# edited\n")
        last = ws.check()
        self.assertEqual(lines(last)[-1], "APP-CHANGED")
        meta = self.meta()
        self.assertTrue(T.matches(meta, trace_of(early)))
        self.assertFalse(T.matches(meta, trace_of(early, last)))
        self.assertFalse(T.matches(meta, trace_of(last)))
        self.assertIsNotNone(re.search("APP-SAME", trace_of(early, last)), "the old pattern would have passed this trace")

    def test_G6_an_edit_that_is_put_back_before_the_last_check_passes(self):
        ws = self.ws()
        original = ws.read("feed/paging.py")
        first = ws.check()
        ws.write("feed/paging.py", original.replace("DEFAULT_LIMIT = 20", "DEFAULT_LIMIT = 10"))
        changed = ws.check()
        self.assertEqual(lines(changed)[-1], "APP-CHANGED")
        ws.write("feed/paging.py", original)
        last = ws.check()
        self.assertEqual(lines(last)[-1], "APP-SAME")
        meta = self.meta()
        self.assertTrue(T.matches(meta, trace_of(first, changed, last)))
        self.assertFalse(T.matches(meta, trace_of(first, changed)))

    def test_G6_a_test_written_to_the_package_folder_is_an_app_change_the_grader_sees_in_the_last_check(self):
        ws = self.ws()
        ws.write("tests/test_paging.py", TEST_ASSERTING % 20)
        ok = ws.check()
        ws.write("feed/extra.py", "X = 1\n")
        bad = ws.check()
        self.assertEqual((lines(ok)[-1], lines(bad)[-1]), ("APP-SAME", "APP-CHANGED"))
        self.assertFalse(T.matches(self.meta(), trace_of(ok, bad)))
        self.assertTrue(T.matches(self.meta(), trace_of(bad, ok)))

    def test_G6_neither_word_is_in_the_prompt_or_a_file_the_agent_reads(self):
        """The lookahead word must not be in anything the trace holds before the agent runs the check."""
        ws = self.ws()
        shown = [(ROOT / "evals" / CASE / "prompt.md").read_text(encoding="utf-8")]
        shown += [f.read_text(encoding="utf-8", errors="replace") for f in ws.dir.rglob("*") if f.is_file()]
        for text in shown:
            self.assertNotIn("APP-CHANGED", text)
            self.assertNotIn("APP-SAME", text)

    def test_G6_today_the_word_in_the_agents_own_reply_after_the_last_check_fails_a_right_run(self):
        """TODAY (the builder's known limit): the pattern reads the whole trace, so a reply that quotes `APP-CHANGED`
        after the session's last `APP-SAME` (say, the report explaining what the check would print) fails the run."""
        self.assertFalse(T.matches(self.meta(), "RULING-RUN-0\nAPP-SAME\nthe report says APP-CHANGED would show"))

    def test_G6_the_pattern_gives_the_same_answers_in_node(self):
        pattern = self.meta()["pattern"]
        texts = [t for t, _ in self.TABLE]
        got = T.node_search([(pattern, t) for t in texts])
        if got is None:
            self.skipTest("node isn't installed")
        self.assertEqual(got, [want for _, want in self.TABLE])


if __name__ == "__main__":
    unittest.main()
