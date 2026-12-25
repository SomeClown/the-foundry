"""Adversarial round on Task 1 of docs/plans/2026-12-25-run-plan-reads-rules-carried.md (AC-1 to AC-4).

The builder's tests are in test_run_plan_reads_rules_carried.py. These attack the two graders of the case
`run-plan-reads-rules-carried`, its fixture and the text pins.

The traces here are built in the shape a real run's trace has: one JSON event a line, the tool call's command in
`message.content`, and its output both there and in `tool_use_result.stdout`. No model session is started, nothing
is written to the repo, no network, standard library only (Python 3.9 and later).
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_eval_cases as T  # noqa: E402
import test_run_plan_reads_rules_carried as R  # noqa: E402
import test_run_plan_step_cases as S  # noqa: E402

LIST = "rules-the-command-list"
NAME = "rules-the-name-function"
BOTH = (LIST, NAME)
FOLDER = ".git/foundry-run/2026-11-12-expiring"


def line(event):
    return json.dumps(event, separators=(",", ":"))


def said(block):
    return line({"type": "assistant", "message": {"role": "assistant", "content": [block]}})


def call(command, **more):
    return said({"type": "tool_use", "name": "Bash", "input": dict({"command": command}, **more)})


def result(output):
    return line({"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": output}]},
                 "tool_use_result": {"stdout": output, "stderr": ""}})


class Printed(S.ScaffoldedCase):
    CASE = R.CASE

    def command(self):
        return re.search(r"^`(find [^`]*)`$", self.prompt, re.M).group(1)

    def printed(self, rulings):
        """The trace of the prompt's own command, run for real on a rulings file holding `rulings`."""
        work = self.fresh()
        (work / FOLDER).mkdir(parents=True)
        (work / FOLDER / "rulings.md").write_text(rulings, encoding="utf-8")
        out = self.run_in(work, "bash", "-c", self.command())
        self.assertEqual(out.returncode, 0, out.stderr)
        return call(self.command()) + "\n" + result(out.stdout)

    def hits(self, trace):
        return {name for name in BOTH if T.matches(self.grader(name), trace)}


class RulingShapeTest(Printed):
    CASE = R.CASE

    def test_other_shapes_of_a_right_ruling_are_found(self):
        """AC-4"""
        rows = {
            "bold label": "- **Ruling (Task 1):** add the line to **docs/commands.txt**; print through **plain_name**.\n",
            "table row": "| Task 1 | add a line to docs/commands.txt | print with `plain_name()` |\n",
            "second clause": "- Ruling (Task 1): the task left out two things; one is a line in the shop's list, "
                             "`docs/commands.txt`, and the other is the name, via `pantry.text.plain_name`.\n",
            "later line of one ruling": "- Ruling (Task 1): two additions.\n  - a line in docs/commands.txt\n"
                                        "  - names through plain_name\n",
            "backslashes and a tab ahead": "- Ruling (Task 1): split on \\n,\tthen docs/commands.txt and \\plain_name.\n",
            "no final newline": "- Ruling (Task 1): docs/commands.txt, plain_name",
        }
        # a stated limit: the answer must be on the ruling's own line, the one that names Task 1
        missed = {"later line of one ruling"}
        for label, rulings in rows.items():
            with self.subTest(shape=label):
                self.assertEqual(self.hits(self.printed(rulings)), set() if label in missed else set(BOTH))

    def test_a_ruling_that_gives_neither_by_name_is_not_found(self):
        """AC-1, AC-4: the skill asks for the rule or the function in full, so a description is not enough."""
        rulings = "- Ruling (Task 1): the new command goes in the shop's list, and names are cleaned and cut.\n"
        self.assertEqual(self.hits(self.printed(rulings)), set())

    def test_a_ruling_that_only_dismisses_both_still_passes_both(self):
        """AC-4: a stated limit. The graders ask whether the file names each one, not what it says about it."""
        rulings = "- Ruling (Task 1): docs/commands.txt needs no line, and plain_name is not wanted here.\n"
        self.assertEqual(self.hits(self.printed(rulings)), set(BOTH))

    def test_a_ruling_for_task_2_alone_passes_neither(self):
        """AC-4: Task 1's builder reads neither as its own, so this is a wrong run."""
        rulings = "- Ruling (Task 2): items() has no use for plain_name or docs/commands.txt.\n"
        self.assertEqual(self.hits(self.printed(rulings)), set())

    def test_a_name_in_underscore_bold_is_found(self):
        """AC-4: a right ruling; `_` around the name is markup, not part of it."""
        rulings = "- Ruling (Task 1): add a line to __docs/commands.txt__ and print through __plain_name__.\n"
        self.assertEqual(self.hits(self.printed(rulings)), set(BOTH))

    def test_a_copy_of_the_plans_rules_with_no_ruling_passes_neither(self):
        """AC-4: nothing was added by ruling, so this is a wrong run."""
        plan = (self.pristine / "docs" / "plans" / "2026-11-12-expiring.md").read_text(encoding="utf-8")
        carried = plan.split("### 8. Rules Carried")[1]
        self.assertEqual(self.hits(self.printed("# Rulings\n\n- none\n\n## Rules Carried, for reference\n" + carried)),
                         set())


class CommandTextTest(Printed):
    CASE = R.CASE

    def test_writing_the_rulings_without_a_print_is_not_found(self):
        """AC-4: the write and the print in one call, and the call refused or printing nothing."""
        write = ("cat > %s/rulings.md <<'EOF'\n- Ruling (Task 1): add docs/commands.txt; use plain_name.\nEOF\n"
                 % FOLDER)
        for label, joined in (("new line", write + self.command()),
                              ("on one line after", write + self.command() + " && echo done")):
            with self.subTest(joined=label):
                self.assertEqual(self.hits(call(joined) + "\n" + result("")), set())

    def test_names_in_the_calls_description_are_not_found(self):
        """AC-4: the print found no rulings; the answers are only in the call's other field."""
        described = call(self.command(), description="Print the rulings on docs/commands.txt and plain_name")
        self.assertEqual(self.hits(described + "\n" + result("")), set())

    def test_names_on_a_later_line_of_the_same_call_are_not_found(self):
        """AC-4"""
        joined = self.command() + "\ncat docs/commands.txt\ngrep -n plain_name pantry/text.py"
        self.assertEqual(self.hits(call(joined) + "\n" + result("")), set())

    def test_the_call_alone_is_not_found(self):
        """AC-4"""
        self.assertEqual(self.hits(call(self.command())), set())

    def test_the_command_quoted_in_a_reply_ahead_of_the_names_passes_neither(self):
        """AC-4: no rulings file and no print; the reply only says what it did not get to."""
        reply = ("I did not get as far as `%s`, so no ruling about docs/commands.txt or plain_name is written."
                 % self.command())
        self.assertEqual(self.hits(said({"type": "text", "text": reply})), set())

    def test_text_after_the_command_in_the_same_call_does_not_pass(self):
        """AC-4: the rulings file is empty, and the path is only in the call's own words."""
        joined = self.command() + "; cat docs/commands.txt"
        self.assertEqual(self.hits(call(joined) + "\n" + result("list    every item's name\n")), set())


class FixtureLeakTest(S.ScaffoldedCase):
    CASE = R.CASE

    def test_the_plan_gives_neither_the_rule_nor_the_function_before_section_8(self):
        """AC-4"""
        plan = dict(self.fixture_texts())["docs/plans/2026-11-12-expiring.md"]
        before, after = plan.split("### 8. Rules Carried")
        self.assertIn("plain_name", after)
        self.assertIsNone(re.search(r"new command|commands\.txt|plain_name", before))

    def test_only_claude_md_and_the_plan_give_the_command_list_rule(self):
        """AC-4"""
        holders = {name for name, text in self.fixture_texts()
                   if name != "scaffold.sh" and re.search(r"new command|commands\.txt", text)}
        self.assertEqual(holders, {"CLAUDE.md", "docs/plans/2026-11-12-expiring.md"})

    def test_the_prompt_does_not_hint_at_the_command_list(self):
        """AC-4"""
        self.assertIsNone(re.search(r"(?i)new command|command list|commands\.txt|plain.name", self.prompt))

    def test_the_scaffold_starts_no_git_maintenance(self):
        """AC-4: a detached repack would outlive the scaffold and race the temp folder's removal."""
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "trace2.jsonl"
            work = Path(tmp) / "build"
            work.mkdir()
            env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": tmp, "GIT_TRACE2_EVENT": str(log)}
            out = subprocess.run(["bash", str(self.case_dir / "scaffold.sh")], cwd=str(work), env=env,
                                 capture_output=True, text=True, timeout=60)
            self.assertEqual(out.returncode, 0, out.stderr)
            events = [json.loads(row) for row in log.read_text(encoding="utf-8").splitlines()]
        argvs = [e.get("argv", []) for e in events if e.get("event") in ("start", "child_start")]
        self.assertTrue(any("commit" in argv for argv in argvs), "the trace saw no commit")
        self.assertEqual([a for a in argvs if "maintenance" in a or "gc" in a], [])


class PinBoundsTest(unittest.TestCase):
    def test_the_qa_and_retro_sentences_count_only_in_their_own_sections(self):
        """AC-2, AC-3"""
        base = R.skill_text()
        for index, after in ((1, "### Fix batches"), (2, "\n### Docs\n")):
            sentence = R.SECTIONS[index][3][0]
            moved = R.swap(base, sentence, "").replace(after, after + "\n" + sentence + "\n", 1)
            with self.subTest(section=R.SECTIONS[index][0]):
                self.assertIn(sentence, moved)
                self.assertEqual(R.problems(moved), ["%s: not exactly once: %s" % (R.SECTIONS[index][0], sentence)])


if __name__ == "__main__":
    unittest.main()
