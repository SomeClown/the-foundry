"""Adversarial tests for Task 6 of docs/plans/2027-01-01-twice-as-fast-round-a.md: the docs.

The builder's two tests want the helper's path in README.md and PRIVACY.md and five names in the changelog entry.
These hold the entry's figures to the build log's "- Stop B" lines, the docs' statements to the task's words, and two
of those statements to the helper itself. Each expected value is the task's ("brief") or a Stop B line's.

No network and no model session. The one repo written to is made in a temp folder. Python 3.9 and later.
"""
import ast
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HELPER = ROOT / "skills/run-plan/scripts/foundry_run.py"
PLAN = ROOT / "docs/plans/2027-01-01-twice-as-fast-round-a.md"
HEADING = "### A helper for run-plan, one gate per tree, and a weight for each task"
NEXT_HEADING = "### Builders run the whole gate once, and the last review goes out in slices"
NUMBER = r"\d+(?:\.\d+)*"


def text(path):
    return (ROOT / path).read_text(encoding="utf-8")


def fold(value):
    return " ".join(value.split())


def entry():
    found = re.search(r"(?ms)^%s\n.*?(?=^##|\Z)" % re.escape(HEADING), text("CHANGELOG.md"))
    return found.group(0) if found else ""


def stop_b():
    return "\n".join(line for line in PLAN.read_text(encoding="utf-8").split("\n") if line.startswith("- Stop B"))


class ChangelogFiguresTest(unittest.TestCase):
    def assert_all_in_entry(self, phrases):
        body = fold(entry())
        self.assertTrue(body, "the entry is not there")
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, body)

    def test_the_measured_seconds_are_those_of_stop_b_steps_1_and_2(self):
        """Stop B step 1 (the machine) and step 2 (the runs); "not reached" is the "against the plan's table" line."""
        self.assert_all_in_entry((
            "Claude Code 2.1.358, session `claude-opus-5-5`",
            "Old text, just before this round (ffbd8db): 260 (241.9 to 268.1).",
            "199.4 (193.9 to 203.9), a median 23% lower.",
            "All eight runs scored 1.00.",
            "Model seconds were 129.6 old and 132.8 new.",
            "Whole-suite seconds went from 122.5 to 45.8, and whole-suite runs per task from 4 to 1.5.",
            "the target of 165 seconds or under was not reached",
        ))

    def test_the_receipts_and_the_cases_scored_are_those_of_stop_b(self):
        """Stop B step 2 read from the traces, step 3 and step 4."""
        self.assert_all_in_entry((
            "the session's three gates were receipts in 4 of 4 new-text runs (12 of 12).",
            "The helper ran in none of the old-text runs.",
            "Cases scored: 27 on the new text, four runs each. 19 passed 4 of 4.",
            "`architect-plan-format` passed 3 of 4, its floor.",
            "`architect-splits-a-breaking-change` passed 3 of 4 by the grader and 4 of 4 read by hand",
            "`run-plan-weighs-the-task` passed 4 of 4 on the new text, and on the text before the weight was added "
            "each run passed 1 of 4 graders.",
        ))

    def test_the_cases_under_their_floor_are_the_six_stop_b_step_3_names(self):
        """Stop B step 3: six cases under their floor, on the old text too."""
        found = re.search(r"Six cases scored under their floor on both the old and the new text on that machine: "
                          r"(.*?)\. `run-plan-weighs", fold(entry()))
        self.assertIsNotNone(found, "the sentence on the six cases is not there")
        self.assertEqual(sorted(re.findall(r"`([^`]+)`", found.group(1))), [
            "brainstorm-writes-design", "frontend-honest-about-rendering", "implement-test-first",
            "run-plan-falls-back-from-git-dir", "run-plan-resume", "test-engineer-breaks-the-code"])

    def test_no_number_in_the_entry_is_missing_from_the_stop_b_lines(self):
        """Brief: "with the figures from Stop B, and nothing that isn't in its log"."""
        logged = set(re.findall(NUMBER, stop_b()))
        self.assertIn("199.4", logged, "the Stop B lines were not read")
        self.assertEqual(sorted(set(re.findall(NUMBER, entry())) - logged), [])

    def test_the_entry_stands_directly_above_the_round_before_it(self):
        """Brief: a new heading above the "Builders run the whole gate once" one, and not inside that entry."""
        headings = re.findall(r"(?m)^##.*$", text("CHANGELOG.md"))
        self.assertEqual(headings.count(HEADING), 1)
        self.assertEqual(headings[headings.index(HEADING) + 1], NEXT_HEADING)


class DocsStatementsTest(unittest.TestCase):
    def test_the_readme_bullet_says_what_the_helper_never_does_and_who_lacks_it(self):
        """Brief, the README bullet."""
        whole = text("README.md")
        start = whole.index("- **Commands the skills give your session.**")
        bullet = fold(whole[start:whole.index("\n- **", start + 5)])
        for phrase in ("never commits, pushes, or uses the network", "deletes only inside that work folder",
                       "The plugin directory's install doesn't have the script and uses the shell commands."):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, bullet)

    def test_privacy_says_what_receipts_hold_and_where(self):
        """Brief, PRIVACY.md: receipts hold the last lines of the gate's output, in the work folder."""
        body = fold(text("PRIVACY.md"))
        self.assertIn("receipts hold the last lines of the gate's output, in that work folder on your machine", body)
        self.assertNotIn("The skills ship no scripts", body)

    def test_customization_no_longer_says_everything_is_markdown(self):
        """Brief: the sentence becomes "Everything but that one script is plain Markdown ..."."""
        body = fold(text("README.md"))
        self.assertIn("Everything but that one script is plain Markdown with YAML front-matter", body)
        self.assertNotIn("Everything is plain Markdown", body)

    def test_the_evals_readme_says_timing_sees_a_gate_run_through_the_helper(self):
        """Brief, evals/README.md."""
        body = text("evals/README.md")
        section = body[body.index("## Timing a plan run"):]
        self.assertIn("It sees a gate run through the helper.", section.split("\n## ")[0])


class HelperAsDocumentedTest(unittest.TestCase):
    def tree(self):
        return ast.parse(HELPER.read_text(encoding="utf-8"))

    def test_the_helper_names_no_git_command_that_commits_pushes_or_fetches(self):
        """Brief: it never commits, pushes, or uses the network. Every git call's subcommand is one that only reads
        or stages. A `run_git` call that can't be read fails, but for the one `Run.git` makes with its own
        arguments, and so does the word of a git command that commits or uses the network, wherever it stands."""
        tree = self.tree()
        run = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Run")
        method = next(n for n in run.body if isinstance(n, ast.FunctionDef) and n.name == "git")
        passed_on = set(ast.walk(method))
        named, unread = set(), []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            called = getattr(node.func, "attr", getattr(node.func, "id", None))
            if called == "git" and isinstance(node.func, ast.Attribute):
                words = node.args
            elif called == "copy_git":
                words = node.args[2:]
            elif called == "run_git":
                words = node.args[1].elts if len(node.args) > 1 and isinstance(node.args[1], ast.Tuple) else []
                first = words[0] if words else None
                if node not in passed_on and not (isinstance(first, ast.Constant) and isinstance(first.value, str)):
                    unread.append(node.lineno)
            else:
                continue
            strings = [w.value for w in words if isinstance(w, ast.Constant) and not str(w.value).startswith("-")]
            if strings:
                named.add(strings[0])
        self.assertIn("add", named, "no git call was read")
        self.assertEqual(unread, [], "run_git calls that can't be read, by line")
        words = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        self.assertEqual(words & {"commit", "push", "fetch", "pull", "clone"}, set())
        # init and write-tree are `copy`'s, for the copy's own git folder: neither makes a commit.
        # read-tree fills the throwaway index `copy --bring` compares through.
        allowed = {"add", "check-ignore", "diff", "diff-files", "hash-object", "init", "ls-files", "ls-tree",
                   "read-tree", "rev-parse", "status", "write-tree"}
        self.assertEqual(named - allowed, set())

    def test_the_helper_imports_nothing_that_opens_a_connection(self):
        """Brief: it never uses the network."""
        modules = set()
        for node in ast.walk(self.tree()):
            if isinstance(node, ast.Import):
                modules.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                modules.add(node.module.split(".")[0])
        self.assertIn("subprocess", modules)
        network = {"asyncio", "ftplib", "http", "smtplib", "socket", "ssl", "urllib", "webbrowser", "xmlrpc"}
        self.assertEqual(modules & network, set())

    def test_a_receipt_holds_the_end_of_the_gate_output_and_not_its_start(self):
        """Brief: receipts hold the last lines of the gate's output, in the work folder."""
        with tempfile.TemporaryDirectory() as temp:
            repo, work = Path(temp, "repo"), Path(temp, "work")
            repo.mkdir()
            work.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
            Path(work, "rules.md").write_text("Gate: echo first-line; seq 1000 1999; echo last-line\n")
            done = subprocess.run([sys.executable, str(HELPER), "gate", "--work", str(work)], cwd=str(repo),
                                  capture_output=True, text=True, timeout=60)
            self.assertEqual(done.returncode, 0, done.stderr)
            receipts = list(Path(work, "receipts").glob("*.json"))
            self.assertEqual(len(receipts), 1, done.stdout[-500:])
            held = json.loads(receipts[0].read_text())["tail"]
            self.assertIn("last-line", held)
            self.assertNotIn("first-line", held)


if __name__ == "__main__":
    unittest.main()
