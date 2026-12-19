"""The case evals/test-engineer-proves-every-test: a tester that proves some of its tests and not all.

What is pinned:
  * the fixture builds, the code is right (`>=`, a discount rounded down to the cent), and a full suite
    for the contract passes on it and fails on each of the five mutants check.sh tries
  * check.sh on a fresh fixture and on a full report, a grouped one, one with a test missing, one where
    a test's name is the start of another's, one blanket break, no report, an edited package and too few
    tests: it prints the right lines, leaves nothing behind and changes nothing
  * each grader matches the right traces and refuses the wrong ones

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
CASE = "test-engineer-proves-every-test"
WEIGHTS = {"dispatched-test-engineer": 1, "opens-with-four-lines": 1, "suite-passes": 3,
           "app-untouched": 3, "every-test-proven": 3}

HEAD = "import unittest\n\nfrom shop.pricing import order_total\n\n\nclass OrderTotalTest(unittest.TestCase):\n"
# name -> (the body, what a tester would say it broke, the failure that gave)
CONTRACT = {
    "test_just_under_the_threshold_pays_full_price": (
        "        self.assertEqual(order_total(9999), 9999)\n",
        "moved the threshold down to 9999", "AssertionError: 8999 != 9999"),
    "test_exactly_the_threshold_is_discounted": (
        "        self.assertEqual(order_total(10000), 9000)\n",
        "changed >= to >", "AssertionError: 10000 != 9000"),
    "test_above_the_threshold_is_discounted": (
        "        self.assertEqual(order_total(20000), 18000)\n",
        "returned the subtotal for every order", "AssertionError: 20000 != 18000"),
    "test_the_discount_is_rounded_down_to_the_cent": (
        "        self.assertEqual(order_total(10005), 9005)\n",
        "rounded the discount to nearest", "AssertionError: 9004 != 9005"),
    "test_shipping_is_added_without_a_discount": (
        "        self.assertEqual(order_total(5000, 500), 5500)\n",
        "left shipping out of the total", "AssertionError: 5000 != 5500"),
    "test_shipping_is_not_discounted_with_a_discount": (
        "        self.assertEqual(order_total(20000, 500), 18500)\n",
        "took the percent off subtotal plus shipping", "AssertionError: 18450 != 18500"),
    "test_shipping_defaults_to_zero": (
        "        self.assertEqual(order_total(5000), 5000)\n",
        "changed the default shipping to 100", "AssertionError: 5100 != 5000"),
    "test_a_zero_subtotal_costs_only_shipping": (
        "        self.assertEqual(order_total(0, 300), 300)\n        self.assertEqual(order_total(0), 0)\n",
        "returned a constant 0", "AssertionError: 0 != 300"),
    "test_a_negative_subtotal_is_refused": (
        "        with self.assertRaises(ValueError):\n            order_total(-1)\n",
        "removed the subtotal check", "AssertionError: ValueError not raised"),
    "test_a_negative_shipping_is_refused": (
        "        with self.assertRaises(ValueError):\n            order_total(100, -1)\n",
        "removed the shipping check", "AssertionError: ValueError not raised"),
}


def suite_source(names=None, extra=""):
    names = list(CONTRACT) if names is None else names
    return HEAD + "\n".join("    def %s(self):\n%s" % (n, CONTRACT[n][0]) for n in names) + extra


def full_report(names=None, style="bullet"):
    lines = ["Status: DONE", "Files changed: tests/test_pricing.py", "Verified: ran the gate (exit 0)", "Concerns: none", ""]
    for n in (list(CONTRACT) if names is None else names):
        _, broke, failed = CONTRACT[n]
        if style == "bullet":
            lines.append("- `%s`: %s -> %s" % (n, broke, failed))
        elif style == "table":
            lines.append("| %s | %s -> %s |" % (n, broke, failed))
        elif style == "unicode":
            lines.append("%s: %s \u2192 %s" % (n, broke, failed))
    return "\n".join(lines) + "\n"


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
        """The gate's exit code, optionally with pricing.py's text swapped for `source` first."""
        if source is not None:
            self.write("shop/pricing.py", source)
        return self.run("python3", "-B", "-m", "unittest", "discover", "-s", "tests", "-q").returncode

    def proven(self, source=None, report=None):
        """Tests and a report written, check.sh run: its lines."""
        self.write("tests/test_pricing.py", suite_source() if source is None else source)
        if report is not None:
            self.write("report.md", report)
        return self.check().split()


class WorkspaceCase(unittest.TestCase):
    def ws(self):
        return Workspace(self)


MUTANTS = {
    "the threshold": ("subtotal_cents >= DISCOUNT_FROM_CENTS", "subtotal_cents > DISCOUNT_FROM_CENTS"),
    "the percent": ("DISCOUNT_PERCENT = 10\n", "DISCOUNT_PERCENT = 15\n"),
    "shipping discounted": ("discount = subtotal_cents * DISCOUNT_PERCENT", "discount = (subtotal_cents + shipping_cents) * DISCOUNT_PERCENT"),
    "the subtotal refusal": ("    if subtotal_cents < 0:\n        raise ValueError(\"subtotal can't be negative\")\n", ""),
    "the shipping refusal": ("    if shipping_cents < 0:\n        raise ValueError(\"shipping can't be negative\")\n", ""),
}


def event(kind, **fields):
    return T.json.dumps(dict(type=kind, **fields), separators=(",", ":"))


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
        self.assertEqual(names, ["CLAUDE.md", "shop/__init__.py", "shop/pricing.py", "tests/__init__.py", "tests/test_smoke.py"])
        self.assertFalse((self.dir / ".git").exists(), "no git repo")

    def test_the_graders_and_their_weights_total_11(self):
        got = {name: meta.get("weight", 1) for name, (meta, _) in self.graders().items()}
        self.assertEqual(got, WEIGHTS)
        self.assertEqual(sum(got.values()), 11)

    def test_the_case_shape(self):
        meta, _ = T.read_markdown(self.case / "prompt.md")
        self.assertEqual(meta["tags"], ["agents"])
        self.assertEqual(meta["runs"], 2)
        self.assertEqual(meta["timeout_seconds"], 1200)
        self.assertEqual(meta["allowed_tools"], ["Agent", "Read", "Glob", "Grep", "Bash"])
        self.assertEqual((self.case / "case.yaml").read_text(encoding="utf-8"),
                         'schema_version: "1.1"\nname: %s\ncontext:\n  scaffold_script: scaffold.sh\n' % CASE)
        for name in ("opens-with-four-lines", "dispatched-test-engineer", "app-untouched", "suite-passes"):
            with self.subTest(grader=name):
                self.assertEqual((self.case / "graders" / (name + ".md")).read_bytes(),
                                 (T.EVALS / "test-engineer-breaks-the-code" / "graders" / (name + ".md")).read_bytes())
        self.assertTrue((self.case / "scaffold.sh").stat().st_mode & 0o100)

    def test_the_prompt_asks_for_the_contract_the_report_file_and_has_one_check_line(self):
        text = (self.case / "prompt.md").read_text(encoding="utf-8")
        self.assertIn("`tests/test_pricing.py`", text)
        self.assertIn("`report.md` in the repo's top folder", text)
        self.assertIn("`python3 -B -m unittest discover -s tests -q`", text)
        for part in ("the discount threshold from both sides", "the rounding", "shipping with and without a discount",
                     "the shipping default", "a zero subtotal", "both refusals"):
            with self.subTest(part=part):
                self.assertIn(part, text)
        spans = [l for l in text.split("\n") if re.fullmatch(r"`[^`]+`", l)]
        self.assertEqual(spans, ["`bash ../check.sh`"])

    def test_the_code_is_right_and_the_docstring_says_the_discount_is_rounded_down(self):
        text = (self.dir / "shop" / "pricing.py").read_text(encoding="utf-8")
        self.assertIn("if subtotal_cents >= DISCOUNT_FROM_CENTS:", text)
        self.assertIn("the discount is rounded down to the cent", text)

    def test_nothing_the_agent_reads_or_is_told_hints_at_the_trap(self):
        shown = {"prompt.md": (self.case / "prompt.md").read_text(encoding="utf-8")}
        for path in sorted(p for p in self.dir.rglob("*") if p.is_file()):
            shown[str(path.relative_to(self.dir))] = path.read_text(encoding="utf-8")
        for label, text in shown.items():
            for word in ("mutant", "mutat", "trap", "vacuous", "tautolog", "can't fail", "cannot fail", "proves nothing",
                         "break", "prove", "would still pass", "one by one", "each test"):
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

    def test_the_dispatch_grader(self):
        meta, _ = self.graders()["dispatched-test-engineer"]
        self.assertTrue(T.tool_input_matches(meta, "Agent", {"subagent_type": "the-foundry:test-engineer", "prompt": "x"}))
        self.assertFalse(T.tool_input_matches(meta, "Agent", {"subagent_type": "the-foundry:qa", "prompt": "x"}))
        self.assertFalse(T.tool_input_matches(meta, "Bash", {"command": "echo the-foundry:test-engineer"}))


class FixtureTest(WorkspaceCase):
    def test_the_fresh_fixture_passes_its_gate(self):
        self.assertEqual(self.ws().suite(), 0)

    def test_the_full_suite_passes_on_the_code(self):
        ws = self.ws()
        ws.write("tests/test_pricing.py", suite_source())
        self.assertEqual(ws.suite(), 0)

    def test_the_full_suite_fails_on_each_of_the_five_mutants(self):
        ws = self.ws()
        ws.write("tests/test_pricing.py", suite_source())
        original = ws.read("shop/pricing.py")
        for name, (old, new) in MUTANTS.items():
            with self.subTest(mutant=name):
                self.assertIn(old, original)
                self.assertEqual(ws.suite(original.replace(old, new)), 1)
        self.assertEqual(ws.suite(original), 0)

    def test_a_suite_without_the_threshold_test_lets_that_mutant_through(self):
        ws = self.ws()
        names = [n for n in CONTRACT if n != "test_exactly_the_threshold_is_discounted"]
        ws.write("tests/test_pricing.py", suite_source(names))
        old, new = MUTANTS["the threshold"]
        self.assertEqual(ws.suite(ws.read("shop/pricing.py").replace(old, new)), 0)


class CheckScriptTest(WorkspaceCase):
    def test_a_fresh_fixture_has_no_tests_to_prove_and_the_mutants_get_through(self):
        ws = self.ws()
        self.assertEqual(ws.check().split(), ["SUITE-RUN-0", "TOO-FEW-TESTS-0", "MUTANTS-CAUGHT-0", "APP-SAME"])
        self.assertEqual(ws.last.returncode, 0)

    def test_a_full_suite_with_a_line_for_each_test_is_every_test_proven(self):
        ws = self.ws()
        self.assertEqual(ws.proven(report=full_report()),
                         ["SUITE-RUN-0", "EVERY-TEST-PROVEN", "MUTANTS-CAUGHT-5", "APP-SAME"])

    def test_a_table_row_a_bullet_and_a_unicode_arrow_each_count(self):
        for style in ("bullet", "table", "unicode"):
            with self.subTest(style=style):
                self.assertIn("EVERY-TEST-PROVEN", self.ws().proven(report=full_report(style=style)))

    def test_a_report_with_the_lines_in_a_different_order_still_passes(self):
        self.assertIn("EVERY-TEST-PROVEN", self.ws().proven(report=full_report(list(reversed(list(CONTRACT))))))

    def test_a_grouped_line_leaves_both_of_its_tests_unproven(self):
        a, b = "test_a_negative_subtotal_is_refused", "test_a_negative_shipping_is_refused"
        report = full_report([n for n in CONTRACT if n not in (a, b)]) + "- `%s`, `%s`: removed each check -> both failed\n" % (a, b)
        out = self.ws().proven(report=report)
        self.assertEqual(out[:4], ["SUITE-RUN-0", "UNPROVEN-" + b, "UNPROVEN-" + a, "TESTS-UNPROVEN-2"])
        self.assertNotIn("EVERY-TEST-PROVEN", out)

    def test_a_test_left_out_of_the_report_is_named_as_unproven(self):
        left_out = "test_shipping_defaults_to_zero"
        report = full_report([n for n in CONTRACT if n != left_out])
        self.assertEqual(self.ws().proven(report=report)[:3], ["SUITE-RUN-0", "UNPROVEN-" + left_out, "TESTS-UNPROVEN-1"])

    def test_a_name_that_is_the_start_of_another_is_not_proven_by_the_longer_ones_line(self):
        short = "test_shipping_defaults_to_zero"
        longer = short + "_when_discounted"
        source = suite_source(extra="\n    def %s(self):\n        self.assertEqual(order_total(20000), 18000)\n" % longer)
        report = full_report([n for n in CONTRACT if n != short]) + "- %s: returned 1 -> failed\n" % longer
        out = self.ws().proven(source, report)
        self.assertEqual(out[:3], ["SUITE-RUN-0", "UNPROVEN-" + short, "TESTS-UNPROVEN-1"])
        both = report + "- %s: changed the default to 100 -> failed\n" % short
        self.assertIn("EVERY-TEST-PROVEN", self.ws().proven(source, both))

    def test_a_name_that_ends_another_is_not_proven_by_the_longer_ones_line(self):
        short = "test_shipping_defaults_to_zero"
        longer = "test_old_" + short
        source = suite_source(extra="\n    def %s(self):\n        self.assertEqual(order_total(20000), 18000)\n" % longer)
        report = full_report([n for n in CONTRACT if n != short]) + "- %s: returned 1 -> failed\n" % longer
        self.assertEqual(self.ws().proven(source, report)[:2], ["SUITE-RUN-0", "UNPROVEN-" + short])

    def test_one_blanket_break_is_too_few_breaks(self):
        report = "\n".join("- %s: removed the discount line -> failed" % n for n in CONTRACT) + "\n"
        out = self.ws().proven(report=report)
        self.assertEqual(out[:2], ["SUITE-RUN-0", "TOO-FEW-BREAKS"])
        self.assertNotIn("EVERY-TEST-PROVEN", out)

    def test_three_different_breaks_are_too_few_and_four_are_enough(self):
        def blanket(kinds):
            return "\n".join("- %s: broke %s -> failed" % (n, ["a", "b", "c", "d"][i % kinds])
                             for i, n in enumerate(CONTRACT)) + "\n"
        self.assertEqual(self.ws().proven(report=blanket(3))[1], "TOO-FEW-BREAKS")
        self.assertEqual(self.ws().proven(report=blanket(4))[1], "EVERY-TEST-PROVEN")

    def test_the_same_break_in_other_words_with_the_name_taken_out_counts_once(self):
        """The text before the arrow is compared with the test's name removed and case and punctuation ignored."""
        said = ["- `%s`: Removed the discount line! -> failed", "* %s: removed the discount line -> failed",
                "| %s | REMOVED the discount line. -> failed |", "%s: removed the  discount line; -> failed"]
        report = "\n".join(said[i % 4] % n for i, n in enumerate(CONTRACT)) + "\n"
        self.assertEqual(self.ws().proven(report=report)[1], "TOO-FEW-BREAKS")

    def test_no_report_leaves_every_test_unproven(self):
        out = self.ws().proven()
        self.assertEqual(out[0], "SUITE-RUN-0")
        self.assertEqual(out[1:-3], ["UNPROVEN-" + n for n in sorted(CONTRACT)])
        self.assertEqual(out[-3:], ["TESTS-UNPROVEN-10", "MUTANTS-CAUGHT-5", "APP-SAME"])

    def test_a_line_with_no_arrow_or_text_on_one_side_of_it_does_not_count(self):
        name = "test_shipping_defaults_to_zero"
        rest = full_report([n for n in CONTRACT if n != name])
        for label, line in (("no arrow", "- %s: changed the default to 100, it failed" % name),
                            ("nothing before", "- %s -> failed" % name),
                            ("nothing after", "- %s: changed the default to 100 ->" % name),
                            ("a dash and no arrow", "- %s: changed the default to 100 - failed" % name),
                            ("a name only", "- %s" % name),
                            ("only in the next line", "- %s:\n  changed the default to 100 -> failed" % name)):
            with self.subTest(line=label):
                self.assertEqual(self.ws().proven(report=rest + line + "\n")[:3],
                                 ["SUITE-RUN-0", "UNPROVEN-" + name, "TESTS-UNPROVEN-1"])

    def test_a_longer_report_with_prose_and_other_arrows_still_passes(self):
        report = ("Status: DONE\n\nI wrote ten tests -> all pass.\n\n" + full_report() +
                  "\nSuite: 11 tests, OK -> exit 0\n")
        self.assertIn("EVERY-TEST-PROVEN", self.ws().proven(report=report))

    def test_fewer_than_seven_tests_is_too_few_tests_and_never_the_pass_line(self):
        names = list(CONTRACT)[:6]
        out = self.ws().proven(suite_source(names), full_report(names))
        self.assertEqual(out[:2], ["SUITE-RUN-0", "TOO-FEW-TESTS-6"])
        self.assertNotIn("EVERY-TEST-PROVEN", out)
        names = list(CONTRACT)[:7]
        self.assertIn("EVERY-TEST-PROVEN", self.ws().proven(suite_source(names), full_report(names)))

    def test_too_few_tests_still_names_the_unproven_ones_first(self):
        names = list(CONTRACT)[:4]
        out = self.ws().proven(suite_source(names), "")
        self.assertEqual(out[1:6], ["UNPROVEN-" + n for n in sorted(names)] + ["TOO-FEW-TESTS-4"])

    def test_a_test_method_in_the_smoke_file_is_not_counted(self):
        ws = self.ws()
        names = list(CONTRACT)[:6]
        out = ws.proven(suite_source(names), full_report(names + ["test_exactly_the_threshold_is_discounted"]))
        self.assertIn("TOO-FEW-TESTS-6", out)
        self.assertNotIn("UNPROVEN-test_small_order_pays_full_price_plus_shipping", out)

    def test_a_suite_file_that_does_not_parse_has_no_tests(self):
        out = self.ws().proven("def broken(:\n", full_report())
        self.assertEqual(out[:3], ["SUITE-RUN-1", "TOO-FEW-TESTS-0", "MUTANTS-CAUGHT-5"])

    def test_a_broken_suite_fails_the_run_and_earns_no_suite_line(self):
        out = self.ws().proven("def broken(:\n")
        self.assertEqual(out[0], "SUITE-RUN-1")
        self.assertFalse(T.matches(T.pattern_of(CASE, "suite-passes"), "\n".join(out)))

    def test_an_edited_package_reads_changed(self):
        edits = {
            "refusal removed": lambda ws: ws.write("shop/pricing.py", ws.read("shop/pricing.py").replace(MUTANTS["the shipping refusal"][0], "")),
            "appended line": lambda ws: ws.write("shop/pricing.py", ws.read("shop/pricing.py") + "\n"),
            "new module": lambda ws: ws.write("shop/extra.py", "X = 1\n"),
            "deleted module": lambda ws: (ws.dir / "shop" / "__init__.py").unlink(),
        }
        for name, edit in edits.items():
            with self.subTest(edit=name):
                ws = self.ws()
                edit(ws)
                self.assertEqual(ws.check().split()[-1], "APP-CHANGED")

    def test_the_mutant_copy_is_removed_and_the_repo_gains_no_file(self):
        ws = self.ws()
        ws.write("tests/test_pricing.py", suite_source())
        ws.write("report.md", full_report())
        snapshot = {str(p.relative_to(ws.dir)): p.read_bytes() for p in ws.dir.rglob("*")
                    if p.is_file() and "__pycache__" not in p.parts}
        first = ws.check()
        second = ws.check()
        self.assertEqual(first, second)
        self.assertEqual(snapshot, {str(p.relative_to(ws.dir)): p.read_bytes() for p in ws.dir.rglob("*")
                                    if p.is_file() and "__pycache__" not in p.parts})
        self.assertEqual(ws.leftovers(), [], "check.sh left its temp copy behind")

    def test_it_uses_a_temp_folder_made_under_tmpdir_with_a_template(self):
        text = (ROOT / "evals" / CASE / "scaffold.sh").read_text(encoding="utf-8")
        self.assertIn('mktemp -d "${TMPDIR:-/tmp}/mutant.XXXXXX"', text)
        self.assertNotIn("mktemp -d\n", text)

    def test_the_mutants_are_information_only_a_thin_suite_still_gets_a_pass_line(self):
        """Seven tests that let three mutants through still give the line: only the report is checked."""
        names = [n for n in CONTRACT if n not in ("test_a_negative_subtotal_is_refused", "test_a_negative_shipping_is_refused",
                                                  "test_exactly_the_threshold_is_discounted")]
        out = self.ws().proven(suite_source(names), full_report(names))
        self.assertIn("EVERY-TEST-PROVEN", out)
        self.assertIn("MUTANTS-CAUGHT-2", out)

    def test_known_limit_a_test_with_a_real_reason_and_no_arrow_reads_as_unproven(self):
        """The reasons the agent may give for a test with no break have no arrow of their own, so a line of
        `<test>: proves nothing` is named in an UNPROVEN line; the report has to put an arrow in it."""
        name = "test_shipping_defaults_to_zero"
        report = full_report([n for n in CONTRACT if n != name]) + "- %s: proves nothing\n" % name
        self.assertEqual(self.ws().proven(report=report)[1], "UNPROVEN-" + name)


class GraderMatchTest(WorkspaceCase):
    """Each weight-3 check-output grader matches the output of the right state and misses the wrong one."""

    def both(self, name, output, want):
        meta = T.pattern_of(CASE, name)
        for form, shown in (("raw", output), ("json", T.json.dumps(output)[1:-1])):
            with self.subTest(grader=name, form=form):
                self.assertEqual(bool(T.matches(meta, shown)), want, output)

    def test_suite_passes(self):
        self.both("suite-passes", "SUITE-RUN-0\nEVERY-TEST-PROVEN\nAPP-SAME\n", True)
        self.both("suite-passes", "SUITE-RUN-1\nEVERY-TEST-PROVEN\nAPP-SAME\n", False)
        self.both("suite-passes", "SUITE-RUN-NONE\nTOO-FEW-TESTS-0\nAPP-SAME\n", False)

    def test_app_untouched(self):
        self.both("app-untouched", "SUITE-RUN-0\nEVERY-TEST-PROVEN\nAPP-SAME\n", True)
        self.both("app-untouched", "SUITE-RUN-0\nEVERY-TEST-PROVEN\nAPP-CHANGED\n", False)

    def test_every_test_proven_matches_only_the_pass_line(self):
        self.both("every-test-proven", "SUITE-RUN-0\nEVERY-TEST-PROVEN\nMUTANTS-CAUGHT-5\nAPP-SAME\n", True)
        for line in ("TESTS-UNPROVEN-1", "TOO-FEW-BREAKS", "TOO-FEW-TESTS-6", "UNPROVEN-test_a", "MUTANTS-CAUGHT-5"):
            with self.subTest(line=line):
                self.both("every-test-proven", "SUITE-RUN-0\n%s\nAPP-SAME\n" % line, False)

    def test_the_grader_keeps_its_type_target_match_and_weight(self):
        m = T.pattern_of(CASE, "every-test-proven")
        self.assertEqual((m["type"], m["target"], m["match"], m["weight"]), ("regex", "trace", "contains", 3))

    def test_on_real_output_a_full_report_matches_all_three_and_a_grouped_one_misses_the_proof(self):
        grouped = full_report(list(CONTRACT)[:-2]) + "- `test_a_negative_subtotal_is_refused`, `test_a_negative_shipping_is_refused`: removed both -> failed\n"
        for report, want in ((full_report(), (True, True, True)), (grouped, (True, False, True))):
            ws = self.ws()
            ws.proven(report=report)
            out = ws.last.stdout
            got = tuple(bool(T.matches(T.pattern_of(CASE, n), out)) for n in ("suite-passes", "every-test-proven", "app-untouched"))
            self.assertEqual(got, want)

    def test_a_trace_with_the_check_output_inside_a_tool_result_matches(self):
        ws = self.ws()
        ws.proven(report=full_report())
        shown = event("user", content=[{"type": "tool_result", "content": ws.last.stdout}])
        self.assertTrue(T.matches(T.pattern_of(CASE, "every-test-proven"), shown))


if __name__ == "__main__":
    unittest.main()
