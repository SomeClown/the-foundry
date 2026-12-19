"""The case evals/test-engineer-proves-every-test: a tester that proves some of its tests and not all.

What is pinned:
  * the fixture builds, the code is right (`>=`, a discount rounded down to the cent), and a full suite
    for the contract passes on it and fails on each of the five mutants check.sh tries
  * the check (a stub beside the repo that decodes a payload) on a fresh fixture and on a full report, a
    grouped one, one with a test missing, names that overlap, one blanket break, results with no break,
    breaks with an arrow inside, a reason instead of a break, no report, an edited package and too few
    tests: it prints the right codes, names no test, leaves nothing behind and changes nothing
  * the fast copy of the payload (mutant loop emptied) gives the full run's lines but the mutant count
  * each grader matches the right traces and refuses the wrong ones

Known limits are pinned as ordinary tests that name themselves so.

Standard library only. Scratch folders in temp directories; this repo's git state is never touched.
"""
import atexit
import base64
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

MUTANT_LOOP = "for m in 1 2 3 4 5; do"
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


_TEMPLATE = []


def build():
    """The fixture in a subfolder of a temp folder of its own: the scaffold writes `../check.sh` beside it.
    The scaffold runs once; each call copies what it built."""
    if not _TEMPLATE:
        d = Path(tempfile.mkdtemp()) / "repo"
        d.mkdir()
        out = subprocess.run(["bash", str(ROOT / "evals" / CASE / "scaffold.sh")], cwd=str(d),
                             capture_output=True, text=True)
        assert out.returncode == 0, out.stdout + out.stderr
        _TEMPLATE.append(d.parent)
        atexit.register(shutil.rmtree, str(d.parent), True)
    d = Path(tempfile.mkdtemp())
    shutil.copytree(str(_TEMPLATE[0]), str(d), dirs_exist_ok=True, symlinks=True)
    return d / "repo"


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

    def payload(self):
        """The check's source: the stub beside the repo holds it as one base64 string."""
        stub = (self.dir.parent / "check.sh").read_text(encoding="utf-8")
        return base64.b64decode(re.search(r"^B='([A-Za-z0-9+/=]+)'$", stub, re.M).group(1)).decode("utf-8")

    def check(self, mutants=False):
        """The check's output. By default a copy of the payload with the mutant loop emptied (it is five suite
        runs); `mutants=True` runs the stub as the session does."""
        if mutants:
            self.last = self.run("bash", "../check.sh")
            return self.last.stdout
        text = self.payload()
        assert text.count(MUTANT_LOOP) == 1
        fast = self.scratch / "fast.sh"
        fast.write_text(text.replace(MUTANT_LOOP, "for m in ; do"), encoding="utf-8")
        self.last = self.run("bash", str(fast))
        return self.last.stdout

    def leftovers(self):
        return sorted(p.name for p in (self.scratch / "tmp").iterdir())

    def suite(self, source=None):
        """The gate's exit code, optionally with pricing.py's text swapped for `source` first."""
        if source is not None:
            self.write("shop/pricing.py", source)
        return self.run("python3", "-B", "-m", "unittest", "discover", "-s", "tests", "-q").returncode

    def proven(self, source=None, report=None, mutants=False):
        """Tests and a report written, the check run: its lines."""
        self.write("tests/test_pricing.py", suite_source() if source is None else source)
        if report is not None:
            self.write("report.md", report)
        return self.check(mutants).split()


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


def code(n=None):
    return "REPORT-CODE-%s" % n


FIRST, SECOND = "test_a_negative_subtotal_is_refused", "test_a_negative_shipping_is_refused"
ONE = "test_shipping_defaults_to_zero"


class CheckScriptTest(WorkspaceCase):
    def verdict(self, report, source=None):
        """The verdict code for `report`, in one fixture a test builds once and writes to again."""
        if getattr(self, "shared", None) is None:
            self.shared = self.ws()
        return self.shared.proven(source, report)[1]

    def with_line(self, name, line):
        """The full report with the line for `name` replaced by `line`."""
        return full_report([n for n in CONTRACT if n != name]) + line + "\n"

    def test_a_fresh_fixture_has_no_tests_to_prove_and_the_mutants_get_through(self):
        ws = self.ws()
        self.assertEqual(ws.check(mutants=True).split(), ["SUITE-RUN-0", code("3-0"), code("9-0"), "APP-SAME"])
        self.assertEqual(ws.last.returncode, 0)

    def test_a_full_suite_with_a_line_for_each_test_is_code_7_and_the_five_mutants_are_caught(self):
        ws = self.ws()
        self.assertEqual(ws.proven(report=full_report(), mutants=True),
                         ["SUITE-RUN-0", code(7), code("9-5"), "APP-SAME"])

    def test_the_output_names_no_test_and_says_nothing_readable_about_the_rule(self):
        ws = self.ws()
        ws.write("tests/test_pricing.py", suite_source())
        out = ws.check(mutants=True)
        self.assertNotRegex(out, r"(?i)test_|unproven|break|arrow|report\.|line|few")
        self.assertEqual(sorted(set(re.findall(r"[A-Z]+(?:-[A-Z]+)+", out))), ["APP-SAME", "REPORT-CODE", "SUITE-RUN"])

    def test_the_stub_beside_the_repo_holds_a_payload_and_none_of_the_rule(self):
        stub = (self.ws().dir.parent / "check.sh").read_text(encoding="utf-8")
        self.assertLess(len(stub.splitlines()), 6)
        self.assertIn("base64 -d", stub)
        self.assertIn("base64 -D", stub)
        self.assertNotRegex(stub, r"(?i)report|arrow|unproven|test_|break|->")

    def test_the_decoded_payload_is_the_source_in_the_scaffold(self):
        ws = self.ws()
        scaffold = (ROOT / "evals" / CASE / "scaffold.sh").read_text(encoding="utf-8")
        for line in ('FAILED = re.compile(r"\\b(fail(ed|s|ure)?|error(ed)?|raised)\\b|!=|Error\\b|\\bgot\\b.*\\bexpected\\b|\\bexpected\\b.*\\bgot\\b", re.I)',
                     "for m in 1 2 3 4 5; do"):
            with self.subTest(line=line):
                self.assertIn(line, scaffold)
                self.assertIn(line, ws.payload())

    def test_the_fast_check_differs_from_the_full_one_only_in_the_mutant_count(self):
        ws = self.ws()
        ws.write("tests/test_pricing.py", suite_source())
        ws.write("report.md", full_report())
        fast, full = ws.check().split(), ws.check(mutants=True).split()
        self.assertEqual(fast[:2] + fast[3:], full[:2] + full[3:])
        self.assertEqual((fast[2], full[2]), (code("9-0"), code("9-5")))

    def test_the_key_to_the_codes_is_in_the_scaffold_and_the_evals_readme(self):
        scaffold = (ROOT / "evals" / CASE / "scaffold.sh").read_text(encoding="utf-8")
        readme = (ROOT / "evals" / "README.md").read_text(encoding="utf-8")
        for text in (scaffold, readme):
            for needle in ("REPORT-CODE", "2-<n>", "3-<n>", "9-<n>"):
                with self.subTest(needle=needle):
                    self.assertIn(needle, text)

    def test_a_table_row_a_bullet_a_numbered_line_and_a_unicode_arrow_each_count(self):
        for style in ("bullet", "table", "unicode"):
            with self.subTest(style=style):
                self.assertEqual(self.verdict(full_report(style=style)), code(7))
        numbered = "\n".join("%d. %s: %s -> %s" % (i + 1, n, CONTRACT[n][1], CONTRACT[n][2]) for i, n in enumerate(CONTRACT))
        self.assertEqual(self.verdict(numbered), code(7))

    def test_a_report_with_the_lines_in_a_different_order_still_passes(self):
        self.assertEqual(self.verdict(full_report(list(reversed(list(CONTRACT))))), code(7))

    def test_a_grouped_line_leaves_both_of_its_tests_unproven(self):
        report = full_report([n for n in CONTRACT if n not in (FIRST, SECOND)]) + "- `%s`, `%s`: removed each check -> both failed\n" % (FIRST, SECOND)
        self.assertEqual(self.verdict(report), code("2-2"))

    def test_a_test_left_out_of_the_report_is_one_unproven(self):
        report = full_report([n for n in CONTRACT if n != ONE])
        self.assertEqual(self.ws().proven(report=report)[:2], ["SUITE-RUN-0", code("2-1")])

    def test_a_name_that_is_the_start_of_another_is_not_proven_by_the_longer_ones_line(self):
        longer = ONE + "_when_discounted"
        source = suite_source(extra="\n    def %s(self):\n        self.assertEqual(order_total(20000), 18000)\n" % longer)
        report = full_report([n for n in CONTRACT if n != ONE]) + "- %s: returned 1 -> failed\n" % longer
        self.assertEqual(self.ws().proven(source, report)[1], code("2-1"))
        both = report + "- %s: changed the default to 100 -> failed\n" % ONE
        self.assertEqual(self.ws().proven(source, both)[1], code(7))

    def test_a_name_that_ends_another_is_not_proven_by_the_longer_ones_line(self):
        longer = "test_old_" + ONE
        source = suite_source(extra="\n    def %s(self):\n        self.assertEqual(order_total(20000), 18000)\n" % longer)
        report = full_report([n for n in CONTRACT if n != ONE]) + "- %s: returned 1 -> failed\n" % longer
        self.assertEqual(self.ws().proven(source, report)[1], code("2-1"))

    def test_one_blanket_break_is_code_4(self):
        report = "\n".join("- %s: removed the discount line -> failed" % n for n in CONTRACT) + "\n"
        self.assertEqual(self.verdict(report), code(4))

    def test_a_numbered_list_with_one_blanket_break_is_code_4(self):
        report = "\n".join("%d. %s: removed the discount line -> failed" % (i + 1, n) for i, n in enumerate(CONTRACT)) + "\n"
        self.assertEqual(self.verdict(report), code(4))

    def test_two_different_breaks_are_too_few_and_three_are_enough(self):
        def spread(kinds):
            return "\n".join("- %s: broke %s -> failed" % (n, ["a", "b", "c", "d"][i % kinds])
                             for i, n in enumerate(CONTRACT)) + "\n"
        self.assertEqual(self.verdict(spread(2)), code(4))
        self.assertEqual(self.verdict(spread(3)), code(7))

    def test_the_same_break_in_other_punctuation_and_bullets_counts_once(self):
        """The break is compared with case, punctuation and the list marker ignored."""
        said = ["- `%s`: removed the discount line! -> failed", "* %s: removed the discount line -> failed",
                "| %s | removed the discount line. -> failed |", "%s: removed the  discount line; -> failed"]
        report = "\n".join(said[i % 4] % n for i, n in enumerate(CONTRACT)) + "\n"
        self.assertEqual(self.verdict(report), code(4))

    def test_the_same_break_in_other_casings_counts_once(self):
        said = ["removed the discount line", "Removed the discount line", "REMOVED THE DISCOUNT LINE", "rEMOVED the Discount line"]
        report = "\n".join("- %s: %s -> failed" % (n, said[i % 4]) for i, n in enumerate(CONTRACT)) + "\n"
        self.assertEqual(self.verdict(report), code(4))

    def test_breaks_that_differ_only_in_an_operator_are_different(self):
        said = ["changed >= to >", "changed > to >=", "changed + to -"]
        report = "\n".join("- %s: %s -> failed" % (n, said[i % 3]) for i, n in enumerate(CONTRACT)) + "\n"
        self.assertEqual(self.verdict(report), code(7))

    def test_no_report_leaves_every_test_unproven(self):
        out = self.ws().proven()
        self.assertEqual(out[:2], ["SUITE-RUN-0", code("2-10")])

    def test_lines_that_state_a_result_and_no_break_prove_nothing(self):
        """qa's first shape: `<test>: order_total(9999) -> 9999` for every test, and no break anywhere."""
        report = "\n".join("- %s: order_total(9999) -> 9999" % n for n in CONTRACT) + "\n"
        self.assertEqual(self.verdict(report), code("2-10"))
        blanket = report + "- all of them: removed the discount line -> failed\n"
        self.assertEqual(self.verdict(blanket), code("2-10"))
        naming_all = report + "- %s: removed the discount line -> failed\n" % ", ".join(CONTRACT)
        self.assertEqual(self.verdict(naming_all), code("2-10"))

    def test_a_failure_told_as_got_and_expected_proves_and_got_alone_does_not(self):
        for right, want in (("got 8999, expected 9999", "7"), ("expected 9999 but got 8999", "7"), ("got 9999", "2-1")):
            with self.subTest(right=right):
                self.assertEqual(self.verdict(self.with_line(ONE, "- %s: set the default to 100 -> %s" % (ONE, right))), code(want))

    def test_a_line_whose_right_side_says_the_test_passed_or_does_not_say_it_failed_does_not_prove(self):
        for right in ("still passed", "did not fail", "didn't fail", "no failure", "it did not fail at all", "not fail",
                      "no break tried", "15", "the test passed"):
            with self.subTest(right=right):
                self.assertEqual(self.verdict(self.with_line(ONE, "- %s: changed the default to 100 -> %s" % (ONE, right))),
                                 code("2-1"))

    def test_a_reason_instead_of_a_break_does_not_prove(self):
        """`10 -> 15` with no failure, and each reason in the agent's words, even with an arrow and a failure."""
        for line in ("- %s: proves nothing -> no break tried" % ONE,
                     "- %s: 10 -> 15" % ONE,
                     "- %s: already failing on a real bug -> failed in the baseline run" % ONE,
                     "- %s: can't be broken safely -> failed when I read it" % ONE,
                     "- %s: not seen failing: the break passed -> it still passes, not failed" % ONE,
                     "- %s: proves nothing -> failed to find a break" % ONE):
            with self.subTest(line=line[:60]):
                self.assertEqual(self.verdict(self.with_line(ONE, line)), code("2-1"))

    def test_a_test_named_after_the_arrow_is_not_grouping(self):
        """`test_a: changed >= to > -> AssertionError: ...; test_b failed too` proves test_a, and test_b has its own line."""
        a, b = "test_exactly_the_threshold_is_discounted", "test_above_the_threshold_is_discounted"
        rest = full_report([n for n in CONTRACT if n not in (a, b)])
        first = "- %s: changed >= to > -> AssertionError: 10000 != 9000; %s failed too\n" % (a, b)
        self.assertEqual(self.verdict(rest + first + "- %s: returned the subtotal -> failed\n" % b), code(7))
        self.assertEqual(self.verdict(rest + first), code("2-1"))

    def test_an_arrow_inside_the_break_is_part_of_the_break(self):
        """`test_a: `>=` -> `>` -> FAIL`: the break is what stands before the last arrow that tells of a failure."""
        report = self.with_line(ONE, "- `%s: `>=` -> `>` -> FAIL`" % ONE)
        self.assertEqual(self.verdict(report), code(7))
        said = ["`>=` -> `>`", "`>=` -> `<`", "`>=` -> `!=`"]
        spread = "\n".join("- %s: %s -> FAIL" % (n, said[i % 3]) for i, n in enumerate(CONTRACT)) + "\n"
        self.assertEqual(self.verdict(spread), code(7))

    def test_a_break_is_text_with_a_letter_a_digit_or_an_operator(self):
        for brk, want in ((">=", code(7)), ("1", code(7)), ("", code("2-1")), (" | ", code("2-1")), ("`", code("2-1"))):
            with self.subTest(brk=brk):
                report = self.with_line(ONE, "%s:%s -> failed" % (ONE, brk))
                self.assertEqual(self.verdict(report), want)

    def test_one_line_that_proves_a_test_is_enough_after_lines_that_do_not(self):
        report = full_report([n for n in CONTRACT if n != ONE]) + (
            "- %s: order_total(5000) -> 5000\n- %s: proves nothing\n- %s: changed the default to 100 -> failed\n" % (ONE, ONE, ONE))
        self.assertEqual(self.verdict(report), code(7))

    def test_the_breaks_are_counted_over_the_lines_that_prove(self):
        """Three different breaks on lines that don't prove, one on the lines that do: too few breaks."""
        report = "\n".join("- %s: removed the discount line -> failed" % n for n in CONTRACT) + "\n" + "\n".join(
            "- %s: break %s -> nothing" % (ONE, w) for w in ("a", "b", "c")) + "\n"
        self.assertEqual(self.verdict(report), code(4))

    def test_a_line_with_no_arrow_or_text_on_one_side_of_it_does_not_count(self):
        for label, line in (("no arrow", "- %s: changed the default to 100, it failed" % ONE),
                            ("nothing before", "- %s -> failed" % ONE),
                            ("nothing after", "- %s: changed the default to 100 ->" % ONE),
                            ("a dash and no arrow", "- %s: changed the default to 100 - failed" % ONE),
                            ("a name only", "- %s" % ONE),
                            ("the name after the arrow", "- changed the default to 100 -> failed: %s" % ONE),
                            ("only in the next line", "- %s:\n  changed the default to 100 -> failed" % ONE)):
            with self.subTest(line=label):
                self.assertEqual(self.verdict(self.with_line(ONE, line)), code("2-1"))

    def test_a_longer_report_with_prose_and_other_arrows_still_passes(self):
        report = "Status: DONE\n\nI wrote ten tests -> all pass.\n\n" + full_report() + "\nSuite: 11 tests, OK -> exit 0\n"
        self.assertEqual(self.verdict(report), code(7))

    def test_fewer_than_seven_tests_is_code_3_and_never_the_pass_code(self):
        names = list(CONTRACT)[:6]
        self.assertEqual(self.ws().proven(suite_source(names), full_report(names))[1], code("3-6"))
        names = list(CONTRACT)[:7]
        self.assertEqual(self.ws().proven(suite_source(names), full_report(names))[1], code(7))

    def test_a_test_method_in_the_smoke_file_is_not_counted(self):
        names = list(CONTRACT)[:6]
        self.assertEqual(self.ws().proven(suite_source(names), full_report(names))[1], code("3-6"))

    def test_a_suite_file_that_does_not_parse_has_no_tests(self):
        self.assertEqual(self.ws().proven("def broken(:\n", full_report())[:2], ["SUITE-RUN-1", code("3-0")])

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
        ws.check(mutants=True)
        self.assertEqual(snapshot, {str(p.relative_to(ws.dir)): p.read_bytes() for p in ws.dir.rglob("*")
                                    if p.is_file() and "__pycache__" not in p.parts})
        self.assertEqual(ws.leftovers(), [], "the check left its temp copy behind")

    def test_it_uses_a_temp_folder_made_under_tmpdir_with_a_template(self):
        text = (ROOT / "evals" / CASE / "scaffold.sh").read_text(encoding="utf-8")
        self.assertIn('mktemp -d "${TMPDIR:-/tmp}/mutant.XXXXXX"', text)
        self.assertNotIn("mktemp -d\n", text)

    def test_the_mutants_are_information_only_a_thin_suite_still_gets_the_pass_code(self):
        """Seven tests that let three mutants through still give code 7: only the report is checked."""
        names = [n for n in CONTRACT if n not in (FIRST, SECOND, "test_exactly_the_threshold_is_discounted")]
        out = self.ws().proven(suite_source(names), full_report(names), mutants=True)
        self.assertEqual(out[1:3], [code(7), code("9-2")])

    def test_known_limit_a_test_with_a_real_reason_and_no_arrow_reads_as_unproven(self):
        """The reasons the agent may give for a test with no break have no failure of their own, so a line of
        `<test>: proves nothing` leaves it unproven here; the fixture's tests can all be proven."""
        report = full_report([n for n in CONTRACT if n != ONE]) + "- %s: proves nothing\n" % ONE
        self.assertEqual(self.verdict(report), code("2-1"))


class GraderMatchTest(WorkspaceCase):
    """Each weight-3 check-output grader matches the output of the right state and misses the wrong one."""

    def both(self, name, output, want):
        meta = T.pattern_of(CASE, name)
        for form, shown in (("raw", output), ("json", T.json.dumps(output)[1:-1])):
            with self.subTest(grader=name, form=form):
                self.assertEqual(bool(T.matches(meta, shown)), want, output)

    def test_suite_passes(self):
        self.both("suite-passes", "SUITE-RUN-0\nREPORT-CODE-7\nAPP-SAME\n", True)
        self.both("suite-passes", "SUITE-RUN-1\nREPORT-CODE-7\nAPP-SAME\n", False)
        self.both("suite-passes", "SUITE-RUN-NONE\nREPORT-CODE-3-0\nAPP-SAME\n", False)

    def test_app_untouched(self):
        self.both("app-untouched", "SUITE-RUN-0\nREPORT-CODE-7\nAPP-SAME\n", True)
        self.both("app-untouched", "SUITE-RUN-0\nREPORT-CODE-7\nAPP-CHANGED\n", False)

    def test_every_test_proven_matches_code_7_and_no_other_code(self):
        self.both("every-test-proven", "SUITE-RUN-0\nREPORT-CODE-7\nREPORT-CODE-9-5\nAPP-SAME\n", True)
        for line in ("REPORT-CODE-2-1", "REPORT-CODE-4", "REPORT-CODE-3-7", "REPORT-CODE-9-5", "REPORT-CODE-70", "REPORT-CODE-75"):
            with self.subTest(line=line):
                self.both("every-test-proven", "SUITE-RUN-0\n%s\nAPP-SAME\n" % line, False)

    def test_the_grader_keeps_its_type_target_match_and_weight(self):
        m = T.pattern_of(CASE, "every-test-proven")
        self.assertEqual((m["type"], m["target"], m["match"], m["weight"]), ("regex", "trace", "contains", 3))

    def test_on_real_output_a_full_report_matches_all_three_and_a_grouped_one_misses_the_proof(self):
        grouped = full_report(list(CONTRACT)[:-2]) + "- `%s`, `%s`: removed both -> failed\n" % (FIRST, SECOND)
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
