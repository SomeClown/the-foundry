"""Task 3 of docs/plans/2027-01-01-twice-as-fast-round-a.md, attacked.

- AC-3, AC-5: every `<helper>` line run-plan shows is taken from the skill's own text, filled in and run with the
  real helper. The oracle for "is this a usage error" is the helper's own argument parser (exit 2, "usage:").
- AC-5: each agent's added sentence sits in its numbered step, after the command it replaces.
- The loader-token allowance takes out one exact string and nothing near it.
- AC-10 (Task 4): the weight words and the forms agents/architect.md shows are the ones the skill and the helper's
  `lint` take; the step numbers in the Weight paragraph name the steps it means.

No sentence, line or helper-mention count is pinned. Everything runs in scratch folders: git, bash and the
standard library, no network, no model session.
"""
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_skill_loader_tokens as loader  # noqa: E402

SKILL = ROOT / "skills" / "run-plan" / "SKILL.md"
SCRIPT = ROOT / "skills" / "run-plan" / "scripts" / "foundry_run.py"
ARCHITECT = ROOT / "agents" / "architect.md"

# The order a run makes the calls in. A subcommand a later task adds goes last.
ORDER = ("lint", "base", "copy", "brief", "stamp", "fingerprint", "package", "before", "copy --bring", "drop", "after",
         "ruling", "log --note", "log --progress", "log --flush", "gate", "log --complete", "break-run", "break-run --clear", "times")


def flat(text):
    return " ".join(text.split())


def skill_text():
    return flat(SKILL.read_text(encoding="utf-8"))


def build_log_headings():
    """The headings of the build log, from the skill's own section 6."""
    block = re.search(r"(?ms)^```\n(## Build log\n.*?)^```$", SKILL.read_text(encoding="utf-8")).group(1)
    return "".join(line + "\n\n" for line in block.splitlines() if line.startswith("##"))


def helper_lines():
    """Each different `<helper> ...` command the skill shows, as written."""
    return list(dict.fromkeys(m.strip() for m in re.findall(r"<helper> [^`]*", skill_text())))


def rank(line):
    words = line.split()
    key = words[1]
    if key == "log":
        key = next((k for k in ORDER if k.startswith("log ") and k.split()[1] in words), key)
    if "--clear" in words:
        key = "break-run --clear"
    if key == "copy" and "--bring" in words:
        key = "copy --bring"
    return ORDER.index(key) if key in ORDER else len(ORDER)


class HelperLinesRunTest(unittest.TestCase):
    """AC-3, AC-5: what the skill tells the session to type is what the helper takes."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="foundry-skill-lines-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(self.tmp),
                    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull,
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        (self.repo / "plan.md").write_text("# Plan\n\n### Task 1: One\n\ntext\n\n" + build_log_headings(), encoding="utf-8")
        (self.repo / "app.py").write_text("x = 1\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "start")
        # a space in the name: the skill's own quoting has to carry it
        self.work = self.repo / ".git" / "foundry-run" / "a plan"

    def git(self, *args):
        subprocess.run(["git", *args], cwd=str(self.repo), env=self.env, check=True, capture_output=True)

    def fill(self, line, step="spec-check"):
        """The line as a session would type it."""
        if "--work" not in line:
            words = line.split(" -- ", 1)
            words[0] += " --work '<work dir>'"
            line = " -- ".join(words)
        for old, new in (
            ("<helper>", "%s %s" % (shlex.quote(sys.executable), shlex.quote(str(SCRIPT)))),
            ("<what goes after the gate's code>", "one test added"),
            ("<work dir>", str(self.work)), ("<plan>", "plan.md"), ("<paths>", "app.py"), ("<step>", step),
            ("<test files>", "tests/test_new.py"),
            ("<line>", "a note"), ("<state>", "fix round 1/3 done"), ("<what>", "a ruling"), ("<command>", "echo 3"),
            ("<reason>", "a reason"), ("<cost>", "a cost"),
        ):
            line = line.replace(old, new)
        line = re.sub(r"\bN\b", "1", line)
        return re.sub(r"\bK\b", "1", line)

    def run_line(self, command, codes=(0,)):
        done = subprocess.run(["bash", "-c", command], cwd=str(self.repo), env=self.env, capture_output=True,
                              text=True, timeout=120)
        said = "%s\nstdout: %s\nstderr: %s" % (command, done.stdout, done.stderr)
        self.assertNotIn("usage:", done.stderr, said)
        self.assertIn(done.returncode, codes, said)
        return done

    def rules_file(self):
        """rules.md holding the three lines step 6 shows, filled in."""
        text = skill_text()
        out = []
        for head in ("Gate: ", "Gate through the helper: ", "Break runs: "):
            found = re.search("`(%s[^`]*)`" % re.escape(head), text)
            self.assertIsNotNone(found, "step 6 shows no %r line" % head)
            line = found.group(1)
            if head == "Gate: ":
                out.append("Gate: test -f app.py")
            else:
                out.append(head + self.fill(line[len(head):].replace(" --work '<work dir>'", "")))
        self.work.mkdir(parents=True, exist_ok=True)
        (self.work / "rules.md").write_text("\n".join(out) + "\n", encoding="utf-8")
        return dict(line.split(": ", 1) for line in out)

    def start_task(self):
        self.rules_file()
        self.run_line(self.fill("<helper> lint '<plan>'"), codes=(0, 1))
        self.run_line(self.fill("<helper> base N --plan '<plan>'"))
        self.run_line(self.fill("<helper> brief N"))

    def test_the_version_line_as_written_prints_a_version(self):
        """AC-3: the one line the session runs before it has a `<helper>`."""
        found = re.search(r'`(python3 "\$\{CLAUDE_SKILL_DIR\}/scripts/foundry_run\.py" --version)`', skill_text())
        self.assertIsNotNone(found)
        self.env["CLAUDE_SKILL_DIR"] = str(SKILL.parent)
        done = self.run_line(found.group(1))
        self.assertRegex(done.stdout, r"\d")

    def test_every_helper_line_in_the_skill_runs_in_loop_order(self):
        """AC-3, AC-5: exit 0 for each (lint may report faults); the parser is the oracle for usage."""
        lines = sorted(helper_lines(), key=rank)
        shown = {line.split()[1] for line in lines}
        # guards the extraction itself: a run over nothing would pass
        self.assertLessEqual({"lint", "base", "brief", "stamp", "package", "before", "after", "gate", "ruling",
                              "log", "break-run", "times", "copy", "drop"}, shown)
        rules = self.rules_file()
        for line in lines:
            words = line.split()
            sub = words[1]
            with self.subTest(line=line):
                command = self.fill(line)
                self.assertNotRegex(command, r"<[a-z][^>]*>", "a placeholder this test doesn't know")
                if sub == "break-run" and "--clear" not in words:
                    # the rules-file form is a prefix; the tester's text adds the three forms to it
                    prefix = rules["Break runs"]
                    self.run_line(prefix + " --start app.py")
                    (self.repo / "app.py").write_text("x = 3\n", encoding="utf-8")
                    # the compiled form: `{build}` makes the folder that `--clear` removes (R20: "when a break run made one")
                    self.run_line(prefix + " --run 'test -d {build}'")
                    (self.repo / "app.py").write_text("x = 2\n", encoding="utf-8")
                    self.run_line(prefix + " --end")
                    continue
                self.run_line(command, codes=(0, 1) if sub == "lint" else (0,))
                if sub == "copy" and "--bring" not in words:
                    # what the tester leaves in the copy, so the bring has something to bring
                    new = self.work / "copies" / "task-1" / "tests" / "test_new.py"
                    new.parent.mkdir(parents=True, exist_ok=True)
                    new.write_text("x = 1\n", encoding="utf-8")
                if sub == "brief":
                    (self.repo / "app.py").write_text("x = 2\n", encoding="utf-8")
                if sub == "stamp":
                    self.run_line(command.replace("--open", "--close"))

    def test_the_gate_line_in_the_rules_file_runs_and_the_session_then_reads_its_receipt(self):
        """AC-5: the agents run the rules file's line; the session's `gate --task N` runs nothing after it."""
        self.start_task()
        first = self.run_line(self.rules_file()["Gate through the helper"])
        self.assertRegex(first.stdout, r"(?m)^gate exit=0 \(ran, ")
        second = self.run_line(self.fill("<helper> gate --task N"))
        self.assertRegex(second.stdout, r"(?m)^gate exit=0 \(receipt, ")

    def test_the_flags_the_text_names_beside_its_lines_are_taken(self):
        """AC-3: `--git`, `--moved`, the ruling flags, `--task run`, `ruling run`, `log run --note`, the step names
        (R20's sentences among them)."""
        text = skill_text()
        git = " --git %s" % shlex.quote(shutil.which("git"))
        self.rules_file()
        for flag in ("--git <path>", "--moved", "--rule", "--replaces K", "--plan-fix", "--misread", "--task run",
                     "ruling run", "log run --note", "stamp --open fix"):
            self.assertIn(flag, text, "the skill no longer names %s: take it out here too" % flag)
        self.run_line(self.fill("<helper> lint '<plan>'") + git, codes=(0, 1))
        self.run_line(self.fill("<helper> base N --plan '<plan>'") + git)
        self.run_line(self.fill("<helper> brief N"))
        (self.repo / "app.py").write_text("x = 2\n", encoding="utf-8")
        self.run_line(self.fill("<helper> stamp --open fix --task N"))
        self.run_line(self.fill("<helper> package N") + " --moved")
        ruling = "<helper> ruling N '<what>.'"
        self.run_line(self.fill(ruling) + " --rule --plan-fix --misread")
        self.run_line(self.fill(ruling) + " --replaces 1")
        self.run_line(self.fill("<helper> ruling run '<what>.'"))
        self.run_line(self.fill("<helper> log run --note '<line>'"))
        named = re.search(r"The steps are (.*?) for time spent", text).group(1)
        steps = re.findall(r"`([a-z-]+)`", named)
        self.assertTrue(steps)
        for step in steps:
            task = "run" if step in ("qa", "docs") else "1"
            for event in ("--open", "--close"):
                # `package` has closed `fix` by now, so this opens it afresh
                with self.subTest(step=step, event=event):
                    self.run_line(self.fill("<helper> stamp %s <step> --task %s" % (event, task), step=step))

    def test_text_with_a_single_quote_goes_in_through_a_quoted_heredoc(self):
        """AC-3: "give `-` and a quoted heredoc"."""
        self.start_task()
        for line in ("<helper> ruling N -", "<helper> log N --note -", "<helper> log N --progress -"):
            with self.subTest(line=line):
                self.run_line(self.fill(line) + " <<'EOF'\nit's a $(false) line\nEOF")
        self.assertIn("it's a $(false) line", (self.work / "held.md").read_text(encoding="utf-8"))


def steps_of(name):
    """{number: flattened text} for the numbered steps under "## How to Work" (or the file's numbered list)."""
    text = (ROOT / name).read_text(encoding="utf-8")
    parts = re.split(r"(?m)^([0-9]+)\. (?=\*\*)", text)
    return {int(n): flat(re.split(r"(?m)^## ", body)[0]) for n, body in zip(parts[1::2], parts[2::2])}


GATE_LINE = "When the rules file has a `Gate through the helper:` line, use that command for this run"
OLD_COMMAND = "set -o pipefail; {"


class AgentStepsTest(unittest.TestCase):
    def only_step(self, name, sentence):
        """The number of the one step holding the sentence, which stands once in the whole file."""
        self.assertEqual(flat((ROOT / name).read_text(encoding="utf-8")).count(sentence), 1, (name, sentence))
        found = [n for n, body in steps_of(name).items() if sentence in body]
        self.assertEqual(len(found), 1, (name, sentence, found))
        return found[0]

    def test_the_gate_line_stands_after_the_command_it_replaces(self):
        """AC-5: "in place of the line above" needs the line above, in the same step."""
        for name, number in (("agents/implement.md", 6), ("agents/frontend.md", 6), ("agents/test-engineer.md", 6)):
            with self.subTest(name=name):
                self.assertEqual(self.only_step(name, GATE_LINE), number)
                body = steps_of(name)[number]
                self.assertIn(OLD_COMMAND, body)
                self.assertLess(body.index(OLD_COMMAND), body.index(GATE_LINE))

    def test_implement_and_frontend_carry_the_same_paragraph(self):
        """AC-5: from the sentence's first word to the next rule, the two builders read alike."""
        found = []
        for name in ("agents/implement.md", "agents/frontend.md"):
            body = steps_of(name)[6]
            found.append(body[body.index(GATE_LINE):body.index("If it fails")])
        self.assertEqual(found[0], found[1])

    def test_the_testers_break_and_repeat_run_lines_are_in_their_steps(self):
        """AC-5: `Break runs:` in step 6 (the brief's anchor), the five-runs line in step 8; once each in the file."""
        name = "agents/test-engineer.md"
        for sentence, number in (("When the file has a `Break runs:` line, step 7's runs go through it", 6),
                                 ("Make these runs with one command", 8)):
            with self.subTest(sentence=sentence):
                self.assertEqual(self.only_step(name, sentence), number)


class LoaderAllowanceNearMissTest(unittest.TestCase):
    """One exact string is let through. The token is what the loader would swap."""

    TOKEN = "${CLAUDE_SKILL_DIR}"

    def test_near_misses_of_the_helper_path_still_hit(self):
        allowed = loader.HELPER_PATH
        bare = allowed.strip('"')
        self.assertEqual(allowed, '"%s/scripts/foundry_run.py"' % self.TOKEN)
        cases = (
            ("between two allowed strings", "%s %s %s" % (allowed, self.TOKEN, allowed), 1),
            ("single quotes", "'%s'" % bare, 1),
            ("opening quote only", '"%s' % bare, 1),
            ("closing quote only", '%s"' % bare, 1),
            ("a longer file name", allowed.replace(".py", ".pyc"), 1),
            ("another folder", allowed.replace("/scripts/", "/other/"), 1),
            ("an argument inside the quotes", allowed[:-1] + ' x"', 1),
            ("twice, unquoted", "%s %s" % (bare, bare), 2),
        )
        for label, line, hits in cases:
            with self.subTest(label):
                self.assertEqual(loader.hits(line), ["text:1:" + self.TOKEN] * hits)

    def test_taking_the_string_out_does_not_join_its_neighbours_into_a_hidden_token(self):
        self.assertEqual(loader.hits("$ARGU%sMENTS" % loader.HELPER_PATH), ["text:1:$ARGUMENTS"])


class WeightWordsAgreeTest(unittest.TestCase):
    """AC-10: the architect writes the weights, the helper lints them and run-plan acts on them."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="foundry-weights-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(self.tmp),
                    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
        subprocess.run(["git", "init", "-q"], cwd=str(self.tmp), env=self.env, check=True, capture_output=True)

    def lint(self, plan):
        (self.tmp / "plan.md").write_text(plan, encoding="utf-8")
        done = subprocess.run([sys.executable, str(SCRIPT), "lint", "plan.md", "--work", str(self.tmp / "work")],
                              cwd=str(self.tmp), env=self.env, capture_output=True, text=True, timeout=120)
        self.assertIn(done.returncode, (0, 1), done.stderr)
        return done.stdout.splitlines()

    def plan(self, needs="none", weight="contract", head="", strategy="", covers=""):
        task = "### Task %d: t\n\n- **Files:** `a`\n- **Verify:** v\n- **Needs:** %s\n- **Weight:** %s\n%s\n"
        return ("# P\n\n" + head + task % (1, "none", "contract", covers) + task % (2, "none", "contract", covers)
                + task % (3, "none", "contract", covers) + task % (4, needs, weight, covers)
                + "### 5. Testing Strategy\n\n" + strategy + "\n### 7. Checked Values\n")

    def bullet(self, name):
        """The architect's description of one task line, flattened."""
        text = ARCHITECT.read_text(encoding="utf-8")
        found = re.search(r"(?ms)^- \*\*%s\*\* — (.*?)(?=^- \*\*|^###)" % name, text)
        self.assertIsNotNone(found, name)
        return flat(found.group(1))

    def test_the_architects_weights_are_the_skills_and_the_only_ones_lint_takes(self):
        """AC-10: words read from agents/architect.md and the skill's Weight list; lint is the helper's own."""
        sentence = re.search(r"one word: (.*?)\.", self.bullet("Weight")).group(1)
        words = re.findall(r"`([a-z]+)`", sentence)
        listed = re.findall(r"(?m)^- `([a-z]+)`[:,]", weight_block())
        self.assertEqual(sorted(words), sorted(listed))
        self.assertEqual(len(words), 3, words)
        for word in words:
            with self.subTest(taken=word):
                self.assertEqual(self.lint(self.plan(weight=word)), ["no design named: ids not checked",
                                                                    "lint: no faults"])
        for word in [w.capitalize() for w in words] + ["docs"]:
            with self.subTest(refused=word):
                self.assertIn("Task 4: Weight is %s, not words, contract or foundation" % word,
                              self.lint(self.plan(weight=word)))

    def test_the_architects_needs_examples_pass_lint(self):
        """AC-10: both values the Needs line shows, as written."""
        examples = re.findall(r"`([^`]+)`", self.bullet("Needs"))
        self.assertIn("none", examples)
        self.assertGreater(len(examples), 1, examples)
        for value in examples:
            with self.subTest(value=value):
                self.assertEqual(self.lint(self.plan(needs=value))[-1], "lint: no faults")

    def test_the_architects_later_form_accounts_for_an_id_no_task_covers(self):
        """AC-10: the form is read from agents/architect.md; lint would otherwise say the id is on no Covers line."""
        found = re.search(r"later round or plan is listed as `([^`]+)`", flat(ARCHITECT.read_text(encoding="utf-8")))
        self.assertIsNotNone(found)
        (self.tmp / "design.md").write_text("## 1. D\n\n### Done when\n\n- AC-1: now\n- AC-2: then\n",
                                            encoding="utf-8")
        plan = dict(head="- **Source of truth:** `design.md` §1\n\n", covers="- **Covers:** AC-1\n")
        self.assertIn("AC-2: on no Covers line", self.lint(self.plan(**plan)))
        line = found.group(1).replace("AC-n", "AC-2").replace("<which>", "round B")
        self.assertEqual(self.lint(self.plan(strategy=line + "\n", **plan)), ["lint: no faults"])


class ArchitectFormsPassLintTest(unittest.TestCase):
    """AC-13 (Task 5): the break, guard, label and Checkout forms agents/architect.md shows are the ones `lint` reads.

    The plans are built from the architect's own forms. The fault messages are the rules of the plan's Task 2 list, in
    the words tests/test_foundry_run_record.py already pins.
    """

    setUp = WeightWordsAgreeTest.setUp
    lint = WeightWordsAgreeTest.lint
    bullet = WeightWordsAgreeTest.bullet
    CLEAN = ["no design named: ids not checked", "lint: no faults"]

    def forms(self):
        """(Break line, Guard line, the Checked Values forms), each placeholder filled."""
        task = re.findall(r"`([^`]+)`", self.bullet("Breaks and guards"))
        found = re.search(r"opens with its label: `([^`]+)` or `([^`]+)`", flat(ARCHITECT.read_text(encoding="utf-8")))
        self.assertEqual(len(task), 2, task)
        self.assertIsNotNone(found)
        fill = lambda form: re.sub(r"<[^>]+>", "x", form)
        return fill(task[0]), fill(task[1]), [fill(form) for form in found.groups()]

    def labelled(self, lines, checked, more=""):
        return ("# P\n\n### Task 1: t\n\n- **Files:** `a`\n- **Verify:** v\n- **Needs:** none\n- **Weight:** contract\n"
                + "".join("- %s\n" % line for line in lines) + more
                + "\n### 7. Checked Values\n\n" + "".join(line + "\n\n" for line in checked))

    def test_the_architects_break_and_guard_forms_pass_lint_with_either_checked_form(self):
        """AC-13"""
        brk, guard, checked = self.forms()
        for form in checked:
            with self.subTest(form=form):
                plan = self.labelled([brk, guard], [form, form.replace("B1:", "G1:")])
                self.assertEqual(self.lint(plan), self.CLEAN)

    def test_a_break_without_the_should_fail_part_of_the_form_is_a_fault(self):
        """AC-13"""
        brk, guard, checked = self.forms()
        cut = brk.split("; should fail:")[0]
        self.assertNotEqual(cut, brk)
        plan = self.labelled([cut, guard], [checked[0], checked[0].replace("B1:", "G1:")])
        self.assertIn("Task 1: Break B1 has no '; should fail: ' part", self.lint(plan))

    def test_a_label_with_no_line_in_either_checked_form_is_a_fault_for_break_and_guard(self):
        """AC-13: a label line that says neither `worked out` nor `not tried` does not account for it."""
        brk, guard, _ = self.forms()
        for written in (["B1: looks right", "G1: looks right"], ["B1 worked out: x", "G1 not tried: x"], []):
            with self.subTest(written=written):
                said = self.lint(self.labelled([brk, guard], written))
                self.assertIn("Task 1: Break B1 has no line in Checked Values", said)
                self.assertIn("Task 1: Guard G1 has no line in Checked Values", said)

    def test_the_architects_checkout_field_is_the_one_that_clears_a_machine_path(self):
        """AC-13: the field's name is the architect's; the path is made from pieces so no scanner reads it as one."""
        name = re.search(r"(?m)^- \*\*(Checkout)\*\* — ", ARCHITECT.read_text(encoding="utf-8")).group(1)
        command = "- **Verify:** `ls %s`\n" % "/".join(["", "home", "someone", "repo"])
        bare = self.labelled([], [], more=command)
        self.assertIn("is on one machine, and the plan has no Checkout: line", "\n".join(self.lint(bare)))
        named = self.labelled([], [], more=command + "- **%s:** this one\n" % name)
        self.assertEqual(self.lint(named), self.CLEAN)


def weight_block():
    text = SKILL.read_text(encoding="utf-8")
    start = text.index("\n**Weight.**")
    return text[start:text.index("\n### Step 1:", start)]


class WeightStepNumbersTest(unittest.TestCase):
    """AC-10: the Weight paragraph speaks of steps by number; the numbers are checked against the headings."""

    def test_the_numbers_name_the_steps_the_paragraph_means(self):
        """AC-10: a `words` task leaves out the adversarial round and its fix rounds, and keeps gate and commit."""
        titles = {int(n): t for n, t in
                  re.findall(r"(?m)^### Step ([0-9]+): (.+)$", SKILL.read_text(encoding="utf-8"))}
        block = flat(weight_block())
        found = re.search(r"`words`: steps ([0-9]) to ([0-9]) without the spec check, then steps ([0-9]) and "
                          r"([0-9])\.", block)
        self.assertIsNotNone(found, block)
        first, last, gate, commit = map(int, found.groups())
        run = set(range(first, last + 1)) | {gate, commit}
        self.assertEqual([titles[n].split(" (")[0] for n in sorted(set(titles) - run)],
                         ["Adversarial round", "Fix rounds"])
        self.assertEqual((first, titles[gate], titles[commit]), (1, "Run the gate", "Commit and log"))
        for pattern, word in ((r"step ([0-9])'s spec check", "spec-check"), (r"goes to step ([0-9])", "gate"),
                              (r"and step ([0-9]) runs", "Adversarial")):
            with self.subTest(pattern=pattern):
                number = re.search(pattern, block)
                self.assertIsNotNone(number, block)
                self.assertIn(word, titles[int(number.group(1))])


if __name__ == "__main__":
    unittest.main()
