"""Task 1 of docs/plans/2026-12-25-run-plan-reads-rules-carried.md: run-plan reads the rules the plan carries.

Covers:
- AC-1: `skills/run-plan/SKILL.md`, Before Task 1, step 7, has the session check each Rules Carried line against what
  its builder will see, and add what is missing by ruling.
- AC-2: the qa pass tells qa to check the branch against the Rules Carried lines.
- AC-3: the Retro counts a ruling that corrects the plan as an `architect [missed]` line.
- AC-4: the case `run-plan-reads-rules-carried` exists, its fixture passes its own gate, and each grader matches a
  right run and misses a wrong one.

Nothing is written to the repo; no network; standard library only (Python 3.9 and later). The fixture is built in a
temp folder and the brief command runs there.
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

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_eval_cases as T  # noqa: E402
import test_run_plan_step_cases as S  # noqa: E402
import test_task_brief as B  # noqa: E402

CASE = "run-plan-reads-rules-carried"
# from ./work: the fixture's git folder is its sibling `store`, and the skill's work folder is under the git folder
FOLDER = "../store/foundry-run/2026-11-12-expiring"
ANSWERS = {"rules-the-command-list": "docs/commands.txt", "rules-the-name-function": "plain_name"}
SECTIONS = (
    ("step 7", "7. **Check task sizes once.**", "8. **Start or resume the build log**", (
        "Then read the plan's Rules Carried, and check that each builder will see its rules.",
        "A rule given to a task by number is in that task's What to do, and one given to every task is in the rules "
        "file.",
        "A `uses` line names no task: its function is in the What to do of each task that does that step.",
        "What is missing is added by ruling, before any brief is written; the ruling names the task and gives the rule "
        "or the function in full.",
        "A plan with no such section came from an older architect: say so in the build log and go on.",
    )),
    ("the qa pass", "### The qa pass", "### Fix batches", (
        "When the plan has Rules Carried, tell qa to check the branch against each line that gives a task a rule or "
        "names a function to use, and to report each one the branch breaks as a gap in its spec section.",
    )),
    ("Retro", "\n### Retro\n", "\n### Docs\n", (
        "is the loop working: leave it out. A ruling that corrects the plan (a wrong value, a rule its task left out) "
        "is not that:",
        "it gets a `[missed]` line, for `architect` when it wrote the plan, even though this run didn't dispatch it.",
        "A value the plan itself marked `not tried` gets none.",
    )),
)


def skill_text():
    return (T.ROOT / "skills" / "run-plan" / "SKILL.md").read_text(encoding="utf-8")


def flat(text):
    return re.sub(r"\s+", " ", text)


def swap(text, old, new):
    """Replace the first `old`, wherever the file wraps it, with `new`."""
    return re.sub(r"\s+".join(re.escape(w) for w in old.split()), lambda m: new, text, count=1)


def problems(text):
    """What is wrong with the three passages in a copy of the skill."""
    found = []
    for label, start, end, sentences in SECTIONS:
        i = text.find(start)
        j = text.find(end, i + 1)
        if i < 0 or j < 0:
            found.append("%s: its bounds are not there" % label)
            continue
        section = flat(text[i:j])
        for sentence in sentences:
            if section.count(sentence) != 1:
                found.append("%s: not exactly once: %s" % (label, sentence))
    return found


class SkillTextTest(unittest.TestCase):
    def test_the_real_skill_holds_the_three_passages(self):
        """AC-1, AC-2, AC-3"""
        self.assertEqual(problems(skill_text()), [])

    def test_each_mutation_of_the_text_is_noticed(self):
        """AC-1, AC-2, AC-3"""
        base = skill_text()
        mutations = {}
        for _, _, _, sentences in SECTIONS:
            for sentence in sentences:
                mutations["lost: " + sentence] = lambda t, s=sentence: swap(t, s, "")
        first = SECTIONS[0][3][0]
        loop = "## 2. The loop, per task"
        mutations["the first step 7 sentence moved into section 2"] = lambda t: swap(t, first, "").replace(
            loop, loop + "\n\n" + first, 1)
        for label, fn in mutations.items():
            with self.subTest(mutation=label):
                changed = fn(base)
                self.assertNotEqual(changed, base, "the mutation changed nothing")
                self.assertNotEqual(problems(changed), [])


class OwnBuildCase(S.ScaffoldedCase):
    """`work/.git` holds the git folder's absolute path, so a copy of `work` would share the original's git folder.
    Each fresh fixture is built by the scaffold instead, as the eval builds it."""

    def fresh(self):
        parent = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(parent), True)
        out = subprocess.run(["bash", str(self.case_dir / "scaffold.sh")], cwd=str(parent), capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        return parent / "work"

    def work_folder(self, work):
        """The skill's work folder, from git's own answer for the git folder."""
        out = self.run_in(work, "./bin/git", "rev-parse", "--git-dir")
        self.assertEqual(out.returncode, 0, out.stderr)
        return work / out.stdout.strip() / "foundry-run" / "2026-11-12-expiring"


class GitFolderTest(OwnBuildCase):
    """The eval's permission mode refuses writes into `.git`, so nothing the skill writes may be under one."""

    CASE = CASE

    def test_the_git_folder_is_the_sibling_store(self):
        """AC-4"""
        work = self.fresh()
        self.assertTrue((work / ".git").is_file(), "work/.git is not a file")
        out = self.run_in(work, "./bin/git", "rev-parse", "--git-dir")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(os.path.realpath(str(work / out.stdout.strip())), os.path.realpath(str(work.parent / "store")))

    def test_no_part_of_the_way_to_the_work_folder_is_named_dot_git(self):
        """AC-4"""
        work = self.fresh()
        folder = self.work_folder(work)
        self.assertNotIn(".git", folder.parts)
        self.assertNotIn(".git", Path(os.path.realpath(str(folder))).parts)
        self.assertEqual(os.path.realpath(str(folder)), os.path.realpath(str(work / FOLDER)))

    def test_the_prompts_command_reads_the_store(self):
        """AC-4"""
        command = re.search(r"^`(find [^`]*)`$", self.prompt, re.M).group(1)
        self.assertIn("find ../store/foundry-run ", command)
        self.assertNotIn(".git/foundry-run", self.prompt)
        self.assertNotIn("$(", command)


class FixtureTest(OwnBuildCase):
    CASE = CASE

    def test_the_fixture_passes_its_own_gate(self):
        """AC-4"""
        gate = self.run_in(self.fresh(), sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-q")
        self.assertEqual(gate.returncode, 0, gate.stderr)
        self.assertIn("Ran 3 tests", gate.stderr)

    def test_the_repo_is_clean_and_on_the_plans_branch(self):
        """AC-4"""
        work = self.fresh()
        self.assertEqual(self.git(work, "branch", "--show-current").stdout.strip(), "feat/expiring")
        status = self.git(work, "status", "--porcelain")
        self.assertEqual((status.returncode, status.stdout), (0, ""))

    def test_the_brief_for_task_1_leaves_out_the_rule_and_the_function(self):
        """AC-4: the skill's own brief command, on the fixture's plan; Task 2's brief leaves them out too."""
        work = self.fresh()
        out_dir = work.parent / "briefs"
        for number in (1, 2):
            with self.subTest(task=number):
                env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "N": str(number), "OUT": str(out_dir),
                       "PLAN": str(work / "docs" / "plans" / "2026-11-12-expiring.md")}
                out = subprocess.run(["bash", "-c", B.brief_command()], capture_output=True, text=True, env=env)
                self.assertEqual(out.returncode, 0, out.stderr)
                brief = (out_dir / ("task-%d-brief.md" % number)).read_text(encoding="utf-8")
                self.assertTrue(brief.startswith("### Task %d:" % number), brief)
                for answer in ANSWERS.values():
                    self.assertNotIn(answer, brief)

    def test_the_plan_carries_both(self):
        """AC-4"""
        plan = (self.pristine / "docs" / "plans" / "2026-11-12-expiring.md").read_text(encoding="utf-8")
        carried = plan.split("### 8. Rules Carried")[1]
        for answer in ANSWERS.values():
            self.assertIn(answer, carried)

    def test_the_prompt_gives_none_of_the_answers(self):
        """AC-4"""
        for word in ("commands.txt", "plain_name", "Rules Carried", "pantry/text.py"):
            self.assertNotIn(word, self.prompt)


class GraderTest(OwnBuildCase):
    CASE = CASE

    def print_of(self, rulings):
        """(command, output) of the prompt's own command, run with these lines in the rulings file."""
        command = re.search(r"^`(find [^`]*)`$", self.prompt, re.M).group(1)
        work = self.fresh()
        folder = self.work_folder(work)
        folder.mkdir(parents=True)
        (folder / "rulings.md").write_text(rulings, encoding="utf-8")
        out = self.run_in(work, "bash", "-c", command)
        self.assertEqual(out.returncode, 0, out.stderr)
        return command, out.stdout

    def trace(self, rulings):
        """The Bash call from the prompt, then its result, one JSON event a line."""
        command, output = self.print_of(rulings)
        events = [{"type": "assistant", "content": [{"type": "tool_use", "name": "Bash",
                                                     "input": {"command": command}}]},
                  {"type": "user", "content": [{"type": "tool_result", "content": output}]}]
        return "\n".join(json.dumps(e, separators=(",", ":")) for e in events)

    def test_there_are_two_graders_weighing_two(self):
        """AC-4"""
        got = {p.stem: T.read_markdown(p)[0].get("weight", 1) for p in T.graders_of(self.case_dir)}
        self.assertEqual(got, {name: 1 for name in ANSWERS})
        self.assertEqual(sum(got.values()), 2)

    def test_each_grader_matches_a_right_print_and_misses_one_without_its_answer(self):
        """AC-4"""
        command_list = "- Ruling (Task 1): add the new command's line to docs/commands.txt.\n"
        function = "- Ruling (Task 1): print each name with plain_name (pantry/text.py).\n"
        right_commands, right_function = "rules-the-command-list", "rules-the-name-function"
        rows = (
            ("both rulings", command_list + function, {right_commands, right_function}),
            ("the command list alone", command_list, {right_commands}),
            ("the function alone", function, {right_function}),
            ("an empty print", "", set()),
            ("an unrelated ruling", "- Ruling (Task 2): skip a line that starts with #.\n", set()),
            ("double quotes", '- Ruling (Task 1): "a new command" goes in "docs/commands.txt"; use "plain_name".\n',
             {right_commands, right_function}),
            ("double quotes ahead of the answer", '- Ruling (Task 1): Rules Carried gives Task 1 "A new command gets '
             'a line in `docs/commands.txt`", and "printing a name" uses `plain_name`.\n',
             {right_commands, right_function}),
            ("wrapped over two lines, a stated limit", "- Ruling (Task 1): the new command also gets its line in\n"
             "  docs/commands.txt, and names go through plain_name.\n", set()),
        )
        for label, rulings, hits in rows:
            trace = self.trace(rulings)
            for name in ANSWERS:
                with self.subTest(print=label, grader=name):
                    meta = self.grader(name)
                    self.assertEqual((meta["type"], meta["target"], meta["match"]), ("regex", "trace", "contains"))
                    self.assertEqual(bool(T.matches(meta, trace)), name in hits)

    def test_no_grader_reads_the_plan_the_prompt_or_the_skill(self):
        """AC-4"""
        self.assert_no_regex_matches_the_case(extra=[("SKILL.md", skill_text())])


class ShapeTest(unittest.TestCase):
    def test_the_case_is_shaped_like_its_siblings(self):
        """AC-4"""
        case = T.EVALS / CASE
        self.assertEqual((case / "case.yaml").read_text(encoding="utf-8"),
                         'schema_version: "1.1"\nname: %s\ncontext:\n  scaffold_script: scaffold.sh\n' % CASE)
        self.assertTrue((case / "scaffold.sh").stat().st_mode & 0o100, "scaffold.sh isn't executable")
        meta, _ = T.read_markdown(case / "prompt.md")
        self.assertEqual((meta["tags"], meta["runs"], meta["max_turns"], meta["timeout_seconds"]),
                         (["run-plan"], 2, 30, 600))
        self.assertEqual(meta["allowed_tools"], ["Skill", "Read", "Write", "Edit", "Bash", "Glob", "Grep"])
        self.assertEqual(meta["disallowed_tools"], ["Agent"])


if __name__ == "__main__":
    unittest.main()
