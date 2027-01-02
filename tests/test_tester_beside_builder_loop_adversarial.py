"""Task 3 of docs/plans/2027-01-02-twice-as-fast-round-b.md, adversarial: one pair task walked with the real helper, in
the order the skill's second-half passage gives (AC-6, AC-7, round B).

The order is read from the skill, not written here: each test finds where the passage packages, takes the "before"
list, brings the tester's files and sends a bug to step 6, and does those things in that order in a scratch repo. A
changed order in the skill changes what is replayed. Standard library only (Python 3.9 and later). No network, no
model session; nothing is written to this repo.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "run-plan" / "SKILL.md"
SCRIPT = ROOT / "skills" / "run-plan" / "scripts" / "foundry_run.py"
NEW = "tests/test_new.py"


def flat(text):
    return " ".join(text.split())


def skill_part(start, end):
    text = SKILL.read_text(encoding="utf-8")
    i = text.index(start)
    return flat(text[i:text.index(end, i)])


def second_half_events():
    """What the passage orders, as (event) words in the order they stand in it."""
    part = skill_part("**When the task has a copy, this step is the tester's second half.**",
                      "**Check what the round touched.**")
    marks = (("package", r"Package the builder's diff"), ("before", r"<helper> before N"),
             ("bring", r"<helper> copy N --bring"), ("fix", r"Bugs go to step 6"))
    found = [(match.start(), event) for event, mark in marks for match in re.finditer(mark, part)]
    return [event for _, event in sorted(found)]


class PairWalkTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="foundry-pair-walk-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(self.tmp),
                    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull,
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.write(self.repo / "plan.md", "# Plan\n\n### Task 1: One\n\ntext\n\n### Task 2: Two\n\ntext\n\n"
                   "## Build log\n\n### Progress\n\n### Decisions made during the build\n")
        self.write(self.repo / "app.py", "x = 1\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "start")
        self.work = self.repo / ".git" / "foundry-run" / "p"
        self.write(self.work / "rules.md", "Gate: test -f app.py\n")

    def write(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=str(self.repo), env=self.env, check=True, capture_output=True, timeout=60)

    def helper(self, *args, paths=()):
        command = [sys.executable, "-B", str(SCRIPT), *args, "--work", str(self.work)]
        if paths:
            command += ["--", *paths]
        done = subprocess.run(command, cwd=str(self.repo), env=self.env, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, "%s\n%s\n%s" % (args, done.stdout, done.stderr))
        return done.stdout

    def send_the_pair(self):
        """Steps 1 to 3: base, brief, copy; then the builder's edit here and the tester's file in the copy."""
        self.helper("base", "1", "--plan", "plan.md")
        self.helper("brief", "1")
        self.helper("copy", "1", paths=[NEW])
        self.write(self.repo / "app.py", "x = 2\n")
        self.write(self.work / "copies" / "task-1" / NEW, "y = 1\n")

    def replay(self):
        for event in second_half_events():
            if event == "package":
                self.helper("package", "1")
            elif event == "before":
                self.helper("before", "1")
            elif event == "bring":
                self.helper("copy", "1", "--bring")
            else:
                self.write(self.repo / "app.py", "x = 3\n")

    def test_the_skills_order_keeps_the_testers_file_out_of_the_builders_package_and_the_task_closes(self):
        """AC-6: the brought file is new, and absent from the package; AC-7: the gate's code reaches the log."""
        self.send_the_pair()
        events = second_half_events()
        self.assertLessEqual({"package", "before", "bring"}, set(events), "the passage lost a step")
        self.assertLess(events.index("package"), events.index("bring"), "the passage brings the files before packaging")
        for event in events[:events.index("bring")]:
            self.helper(event, "1")
        package = (self.work / "task-1-diff.txt").read_text(encoding="utf-8")
        self.assertIn("app.py", package)
        self.assertNotIn(NEW, package)
        self.assertFalse((self.repo / NEW).exists())
        self.helper("copy", "1", "--bring")
        self.helper("drop", "1")
        self.assertIn("new " + NEW, self.helper("after", "1"))
        self.git("add", "-A")
        self.assertIn("gate exit=0", self.helper("gate", "--task", "1"))
        self.helper("log", "1", "--complete", "one test")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "Task 1: one")
        self.helper("base", "2", "--plan", "plan.md")

    def test_a_bug_fixed_where_the_second_half_sends_it_is_not_charged_to_the_test_round(self):
        """AC-7. The comparison after the round must show test files only: the skill sends anything else back to
        test-engineer to put back, so a builder's fix listed there gets reverted."""
        self.send_the_pair()
        self.replay()
        said = self.helper("after", "1").splitlines()[:-1]
        self.assertEqual([line for line in said if not line.endswith(" " + NEW)], [],
                         "after lists the builder's fix as the round's change; order replayed: %s"
                         % second_half_events())

    def test_the_package_the_spec_check_gets_after_a_fix_round_is_what_step_7_says_it_is(self):
        """AC-6. Step 7 tells qa the tests are not in its package; step 4 rebuilds the package after each fix
        round, by then with the brought files in the tree."""
        told = "the tests are in the tree and not in its package" in skill_part(
            "**The spec check, when the task had a copy.**", "**Run the task's real paths")
        rebuilt = "Rebuild the package after each fix round." in skill_part(
            "### Step 4: Package the diff", "### Step 5:")
        self.send_the_pair()
        self.replay()
        if rebuilt and "fix" in second_half_events():
            self.helper("package", "1")
        if told and NEW in (self.work / "task-1-diff.txt").read_text(encoding="utf-8"):
            # R5 (c): the claim is about item 3's package; for a rebuilt one the passage has to say otherwise
            self.assertIn("A package rebuilt after a fix round holds the tester's files too: say that instead.",
                          skill_part("**The spec check, when the task had a copy.**", "**Run the task's real paths"))


if __name__ == "__main__":
    unittest.main()
