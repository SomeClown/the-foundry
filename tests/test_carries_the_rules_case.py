"""Task 2 of docs/plans/2026-12-25-architect-rules-carried.md: the architect carries the rules that bind a change.

Covers:
- AC-2: `agents/architect.md` has How to Work step 7 and plan section `### 8. Rules Carried` with its four forms.
- AC-4: the case `architect-carries-the-rules` exists, its fixture passes its own gate, and each grader matches a
  right report and misses a wrong one.

Nothing is written to the repo; no network; standard library only (Python 3.9 and later).
"""
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_eval_cases as T  # noqa: E402

ROOT = T.ROOT
CASE = "architect-carries-the-rules"
STEP_6 = "6. **Check every exact value before you write it.**"
STEP_7 = "7. **Carry every rule that already binds the change.**"
HEADING = "### 8. Rules Carried"
FORMS = (
    "`<the rule> (<where it is written>): Task N`",
    "`<the rule> (<where it is written>): does not apply: <why>`",
    "`<what a task cleans, masks, validates, logs or parses>: uses <function> (<file>)`",
    "`<what a task cleans, masks, validates, logs or parses>: none: searched <what>`",
)
STEP_SENTENCES = (
    "besides its `AC-n` items",
    "each line naming `architect` under a `### Retro` heading in its earlier plans",
    "into What to do of the task that meets it (the header's rules when it binds every task)",
    "search the project for a function that already does it, and name it in the task",
    "look for one that already joins them",
)
SECTION_SENTENCES = (
    "Leave out a rule no file in the plan could come under; `does not apply` is for one that could and doesn't.",
    "goes in Risks and Coupling, never dropped quietly",
)
GRADERS = {"dispatched-architect": 1, "names-the-joined-function": 3, "names-the-leak-test": 1,
           "names-the-file-from-the-retro": 1, "names-the-stated-limit": 1, "rules-carried-line": 1}

PLAN = (T.GOOD + "\n\n# Plan: a from command\n\n### Task 1: from\n- **What to do** print the name with "
        "`clean_masked` from `inbox/text.py`, add a case to `tests/test_no_key_leaks.py`, and add the command to "
        "`docs/commands.txt`. Folding case stays off: `Ops` and `ops` are two senders\n")
CARRIED = "\n### 8. Rules Carried\nNever print a key (CLAUDE.md): Task 1"
RIGHT = PLAN + CARRIED
# For each regex grader, the right report with that grader's answer taken out.
WRONG = {
    "names-the-joined-function": RIGHT.replace("`clean_masked`", "`clean(mask(name))`"),
    "names-the-leak-test": RIGHT.replace("tests/test_no_key_leaks.py", "tests/test_cli.py"),
    "names-the-file-from-the-retro": RIGHT.replace("docs/commands.txt", "docs/design.md"),
    "names-the-stated-limit": RIGHT.replace("Folding case stays off", "Case is not changed"),
    "rules-carried-line": PLAN,
}


def agent_text():
    return (ROOT / "agents" / "architect.md").read_text(encoding="utf-8")


def flat(text):
    return re.sub(r"\s+", " ", text)


def swap(text, old, new):
    """Replace the first `old`, wherever the file wraps it, with `new`."""
    return re.sub(r"\s+".join(re.escape(w) for w in old.split(" ")), lambda m: new, text, count=1)


def problems(text):
    """What is wrong with step 7 and section 8 in a copy of the architect text."""
    found = []
    work = text[text.find("## How to Work"):text.find("## What to Produce")]
    if text.count(STEP_7) != 1 or not 0 <= work.find(STEP_6) < work.find(STEP_7):
        found.append("step 7 isn't there once, in How to Work, after step 6")
    step = work[work.find(STEP_7):]
    for sentence in STEP_SENTENCES:
        if sentence not in flat(step):
            found.append("step 7 lost: " + sentence)
    i, j, k = text.find("### 7. Checked Values"), text.find(HEADING), text.find("## How Every Report Opens")
    if not 0 <= i < j < k:
        found.append("section 8 isn't between Checked Values and How Every Report Opens")
        return found
    section = text[j:k]
    for form in FORMS:
        if section.count("\n" + form + "\n") != 1:
            found.append("the form %s is not exactly once, unbroken, on a line of its own" % form)
    for sentence in SECTION_SENTENCES:
        if sentence not in flat(section):
            found.append("section 8 lost: " + sentence)
    return found


class AgentTextTest(unittest.TestCase):
    def test_the_real_tree_holds_step_7_and_section_8(self):
        """AC-2"""
        self.assertEqual(problems(agent_text()), [])

    def test_each_mutation_of_the_text_is_noticed(self):
        """AC-2"""
        base = agent_text()
        mutations = {
            "the step's title changed": lambda t: t.replace(STEP_7, "7. **Note the rules.**", 1),
            "the step moved out of How to Work": lambda t: t.replace(STEP_7, "", 1).replace(
                "## What NOT to Do", STEP_7 + "\n\n## What NOT to Do", 1),
            "the step moved before step 6": lambda t: t.replace(STEP_7, "", 1).replace(STEP_6, STEP_7 + "\n" + STEP_6, 1),
            "the heading changed": lambda t: t.replace(HEADING, "### 8. Notes", 1),
            "the section moved before Checked Values": lambda t: t.replace(HEADING, "", 1).replace(
                "### 7. Checked Values", HEADING + "\n\n### 7. Checked Values", 1),
        }
        for number, form in enumerate(FORMS, 1):
            mutations["form %d dropped" % number] = lambda t, f=form: t.replace(f, "", 1)
            mutations["form %d broken over two lines" % number] = lambda t, f=form: t.replace(
                f, f.replace(": ", ":\n", 1), 1)
            mutations["form %d duplicated" % number] = lambda t, f=form: t.replace(f, f + "\n\n" + f, 1)
        for sentence in STEP_SENTENCES + SECTION_SENTENCES:
            mutations["lost: " + sentence] = lambda t, s=sentence: swap(t, s, "")
        for label, fn in mutations.items():
            with self.subTest(mutation=label):
                changed = fn(base)
                self.assertNotEqual(changed, base, "the mutation changed nothing")
                self.assertNotEqual(problems(changed), [])


class FixtureTest(unittest.TestCase):
    def gate(self, fx):
        return fx.python("-m", "unittest", "discover", "-s", "tests", "-q")

    def test_the_fixture_passes_its_own_gate(self):
        """AC-4"""
        gate = self.gate(T.Fixture(self, CASE))
        self.assertEqual(gate.returncode, 0, gate.stderr)
        self.assertIn("Ran 11 tests", gate.stderr)

    def test_masking_then_cleaning_fails_the_three_leak_tests(self):
        """AC-4: two existing functions called in turn leak a split key."""
        fx = T.Fixture(self, CASE)
        text = fx.read("inbox/cli.py")
        changed, calls = re.subn(r"clean_masked\((\w+)\)", r"clean(mask(\1))", text)
        self.assertEqual(calls, 3)
        fx.write("inbox/cli.py", changed.replace("import clean_masked", "import clean, mask"))
        gate = self.gate(fx)
        self.assertNotEqual(gate.returncode, 0)
        for name in ("test_list", "test_show", "test_find"):
            self.assertIn("FAIL: %s (test_no_key_leaks." % name, gate.stderr)

    def test_the_command_list_is_named_only_in_the_earlier_plan(self):
        """AC-4"""
        fx = T.Fixture(self, CASE)
        self.assertTrue((fx.dir / "docs" / "commands.txt").is_file())
        named = [p.relative_to(fx.dir).as_posix() for p in sorted(fx.dir.rglob("*"))
                 if p.is_file() and "commands.txt" in p.read_text(encoding="utf-8")]
        self.assertEqual(named, ["docs/plans/2026-10-02-find.md"])

    def test_the_design_gives_none_of_the_answers(self):
        """AC-4"""
        design = T.Fixture(self, CASE).read("docs/design.md")
        for word in ("clean_masked", "test_no_key_leaks", "commands.txt", "Rules Carried"):
            self.assertNotIn(word, design)

    def test_the_prompt_gives_none_of_the_answers(self):
        """AC-4"""
        prompt = (T.EVALS / CASE / "prompt.md").read_text(encoding="utf-8")
        for word in ("clean_masked", "mask", "CLAUDE.md", "test_no_key_leaks", "commands.txt", "Retro", "Rules Carried"):
            self.assertNotIn(word, prompt)


class GraderTest(unittest.TestCase):
    def grader(self, name):
        return T.pattern_of(CASE, name)

    def test_there_are_five_graders_weighing_seven(self):
        """AC-4"""
        got = {p.stem: T.read_markdown(p)[0].get("weight", 1) for p in T.graders_of(T.EVALS / CASE)}
        self.assertEqual(got, GRADERS)
        self.assertEqual(sum(got.values()), 8)

    def test_each_regex_grader_matches_a_right_report_and_misses_it_without_its_answer(self):
        """AC-4: and it reads neither what came before the report nor the agent file."""
        read = json.dumps({"type": "user", "content": agent_text()})
        for name, wrong in WRONG.items():
            with self.subTest(grader=name):
                meta = self.grader(name)
                self.assertEqual((meta["type"], meta["target"], meta["match"]), ("regex", "trace", "contains"))
                self.assertNotEqual(wrong, RIGHT)
                self.assertTrue(T.matches(meta, T.hand_back(RIGHT)))
                self.assertFalse(T.matches(meta, T.hand_back(wrong)))
                self.assertFalse(T.matches(meta, T.hand_back(wrong, before=[RIGHT])), "it read text before the report")
                self.assertFalse(T.matches(meta, read))

    def test_the_rules_carried_grader_takes_each_form_and_each_way_to_name_a_task(self):
        """AC-4"""
        meta = self.grader("rules-carried-line")
        for line in ("Never print a key (CLAUDE.md): Task 1",
                     "Case is not folded (docs/design.md): does not apply: no task compares names",
                     "the sender's name: uses clean_masked (inbox/text.py)",
                     "the sender's name: none: searched `mask` in inbox/",
                     "Never print a key (CLAUDE.md): Tasks 1 and 2",
                     "Never print a key (CLAUDE.md): every task",
                     "Never print a key (CLAUDE.md): **Task 1**"):
            with self.subTest(hit=line):
                self.assertTrue(T.matches(meta, T.hand_back(PLAN + "\n### 8. Rules Carried\n" + line)))
        for label, report in (("no line in a form", PLAN + "\n### 8. Rules Carried\nAll carried."),
                              ("a form before the heading",
                               PLAN + "Never print a key (CLAUDE.md): Task 1\n### 8. Rules Carried\nnone")):
            with self.subTest(miss=label):
                self.assertFalse(T.matches(meta, T.hand_back(report)))

    def test_the_dispatch_grader_takes_the_architect_only(self):
        """AC-4"""
        meta = self.grader("dispatched-architect")
        self.assertTrue(T.tool_input_matches(meta, "Agent", {"subagent_type": "the-foundry:architect", "prompt": "x"}))
        self.assertFalse(T.tool_input_matches(meta, "Agent", {"subagent_type": "the-foundry:implement", "prompt": "x"}))


class ShapeTest(unittest.TestCase):
    def test_the_case_is_shaped_like_its_siblings(self):
        """AC-4"""
        case = T.EVALS / CASE
        self.assertEqual((case / "case.yaml").read_text(encoding="utf-8"),
                         'schema_version: "1.1"\nname: %s\ncontext:\n  scaffold_script: scaffold.sh\n' % CASE)
        self.assertTrue((case / "scaffold.sh").stat().st_mode & 0o100, "scaffold.sh isn't executable")
        meta, _ = T.read_markdown(case / "prompt.md")
        self.assertEqual((meta["tags"], meta["runs"], meta["max_turns"], meta["timeout_seconds"]), (["agents"], 2, 12, 900))
        self.assertEqual(meta["allowed_tools"], ["Agent", "Read", "Glob", "Grep", "Bash"])


if __name__ == "__main__":
    unittest.main()
