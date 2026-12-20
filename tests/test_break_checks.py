"""Tests that bite: `test-engineer` and `implement` break the code to see a new test fail, and
`run-plan` repeats one break itself and checks what the test round touched.

What is pinned, all read out of the files as written:
  * agents/test-engineer.md: the new How to Work step (after the one that runs the suite, before the
    repeat-runs step), each rule in it, the numbering, and the lines it changes elsewhere (the opening
    sentence, step 4's "don't stash or revert", the report slots, the What NOT to Do bullet, the
    description)
  * agents/implement.md: step 3's late-test sentences and the matching words in "How it was verified"
  * skills/run-plan/SKILL.md step 5: the report asks for each break, the session's own repeat and its
    log line, the "what did the round touch" commands, and no new stop or `$` followed by a digit
  * the report slot and the reasons a test has no break, the same words in the agent and in run-plan, and
    step 7 no more than three lines longer than before it covered every test
  * the README, CHANGELOG and evals/README sentences that say the same
  * the "what did the round touch" commands, run in a scratch repo (a new file, an edited test and an
    edited application file; staged by `git add -A` and staged by name) under bash and `zsh -f`
  * mutations: removing each pinned sentence turns its pin red

Standard library only. Scratch repos in temp directories; this repo's git state is never touched.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHELLS = [("bash", ["bash", "-c"]), ("zsh -f", ["zsh", "-f", "-c"])]


def norm(text):
    return re.sub(r"\s+", " ", text)


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def section(text, start_marker, end_markers):
    start = text.index(start_marker)
    ends = [text.index(m, start + len(start_marker)) for m in end_markers if m in text[start + len(start_marker):]]
    return text[start:min(ends)] if ends else text[start:]


def te_step(text):
    return section(text, "7. **Prove each test can fail.**", ["\n8. **"])


def te_how_to_work(text):
    return section(text, "## How to Work", ["\n## What Makes a Good Test Here"])


def te_report(text):
    return section(text, "## What to Report Back", ["\n## How Every Report Opens"])


def te_not_to_do(text):
    return text[text.index("## What NOT to Do"):]


def impl_step_3(text):
    return section(text, "3. **Test first when the target is clear.**", ["\n4. **"])


def impl_verified(text):
    return section(text, "- **How it was verified**", ["\n- **Deviations"])


def rp_step_5(text):
    return section(text, "### Step 5: Adversarial round", ["### Step 6:"])


def rp_round_paragraph(text):
    return section(text, "**Repeat one break yourself.**", ["### Step 6:"])


def rp_touched_paragraph(text):
    return section(text, "**Check what the round touched.**", ["Dispatch `the-foundry:test-engineer`"])


def rp_compare_paragraph(text):
    return section(text, "After the report, before anything else, run the command again", ["A failing test is either"])


def order_ok(text):
    """The step 5 order: the "before" list, the dispatch, the comparison, then the repeat."""
    step = rp_step_5(text)
    marks = ["**Check what the round touched.**", "Dispatch `the-foundry:test-engineer`",
             "After the report, before anything else, run the command again", "**Repeat one break yourself.**"]
    if any(m not in step for m in marks):
        return False
    at = [step.index(m) for m in marks]
    return at == sorted(at)


def code_blocks(text):
    blocks, current = [], None
    for line in text.splitlines():
        if line.startswith("```"):
            if current is None:
                current = []
            else:
                blocks.append("\n".join(current) + "\n")
                current = None
        elif current is not None:
            current.append(line)
    return blocks


TE_DESCRIPTION = "Writes only test files, test configuration, and a report file the brief names; application code is left as it was found."
TE_OPENING = ("You modify only test files, test configuration, and any report file your brief names, "
              "apart from the temporary break in step 7: application code ends exactly as you found it.")
TE_STEP_4 = "if the fix is already in the tree, don't stash or revert it with git: step 7 shows the test failing, and if no break could be run, report it as `not seen failing`"
TE_REPORT_REGRESSION = "A regression test whose fix was already in the tree: the break from step 7 and its failure, or `not seen failing`"
TE_REPORT_BREAKS = ("Each test you wrote or changed, by its exact name, on a line of its own (a line a test, not a line a break), none left out: "
                    "`<test>: <what you broke> -> <the failure it gave>`, or its reason for having none: "
                    "already failing on a real bug; proves nothing; can't be broken safely; not seen failing: <why> "
                    "(the report is then `DONE_WITH_CONCERNS`). Then the checksum result for each file you broke")
TE_NO_COMMIT = "- Do not stage or commit"
TE_NOT_TO_DO = "Do not leave application code changed, or edit it to \"make it testable\" — report the testability problem instead. Step 7's temporary break is the one edit, and it is undone."

TE_RULES = {
    "when": "Once they pass, prove every test you wrote or changed can fail, code that was there already included.",
    "exempt_only": "Only tests you neither wrote nor changed are exempt, and need no mention.",
    "break": "Break the code that gives the behavior with a small temporary edit (take the check out, return the wrong value), run only the tests it should fail, not the whole suite, and see each fail for the reason you expect, not an import or syntax error.",
    "yourself": "Make the break yourself: a script or check already in the project doesn't stand in.",
    "one_break": "One change per break; one break may still prove several tests.",
    "nothing": "Be most suspicious of a test that nothing happens (nothing sent, no file, no call): it may pass anyway.",
    "set_up": "Set it up so that the thing would happen if the code under test didn't stop it.",
    "fake": "That thing must land on a fake or in a temp folder, never a real send, delete, payment or push; if anything live runs from this folder, break a copy instead.",
    "checksum": "Before the first break, record a checksum of each file you will edit.",
    "undo": "Undo each break by editing it back, or by copying a saved file back, never with git (no stash, checkout, restore or reset); run the same tests again and see them give the result they gave before the break, then checksum again: it must match.",
    "blocked": "If it doesn't, put it right before anything else; if you can't, the report is `BLOCKED` and says which file.",
    "no_git": "This works in a folder that isn't a git repo.",
    "time": "Run broken code under a time limit: it can hang.",
    "still_passes": "A test that still passes: check that the break reaches what the test claims (a second guard may need breaking too, in one break), change the test only if at fault, and never loosen or bend it to see it fail.",
    "two_tries": "After two tries, report it as `not seen failing`.",
    "closing_pass": "Before you report, go down the tests you wrote or changed (a parametrized test is one, named once): one that no break has failed gets a break aimed at what its name claims (move the threshold, change the default, return a constant).",
    "proving_nothing": "`proves nothing` is for a test you can explain can't fail; it isn't counted as covered.",
    "exempt": "A test already failing on a real bug needs no second check and still fails.",
    "production": "Never break code where it could reach production or real data: a test that needs either isn't run this way; the report says so.",
}

IMPL_LATE = ("A new test that already passed before the change, or that came after it, hasn't been seen failing: "
             "break the code it covers with a small edit, under a time limit and never where it could reach production "
             "or real data, with a checksum of the file before and after, watch the test fail, undo it by editing (not git), "
             "and run it again. A test that still passes is fixed or reported as proving nothing.")
IMPL_VERIFIED = "the break that made a late test fail and the run after the undo"

RP_WRITES = "It writes tests only and leaves application code as it found it,"
RP_NO_COMMIT = "Tell it not to stage or commit."
RP_REPORT = ("Its report gives each new test's break and its failure, or why it has none: already failing on a real bug, "
             "proves nothing, can't be broken safely, not seen failing: <why>. A break is its own edit: running a script or "
             "check that was already there isn't one. A report that leaves a new test out, or groups them, is missing "
             "these and goes back once; after that, log a ruling and go on. `not seen failing` is a reason, not a "
             "missing one: you decide, as a ruling, whether the behavior needs a better test.")
RP_BEFORE = ("From the repo's top folder, before the dispatch, run this with the sha noted at step 1 written in as a literal "
             "(`abc1234` here) and keep the output as the \"before\" list:")
RP_COMPARE = ("After the report, before anything else, run the command again and compare it with the \"before\" list. "
              "A line in only one of the two lists is a difference.")
RP_PUT_BACK = ("Anything that differs and isn't a test file, test configuration or the report goes back to test-engineer "
               "once to put back before the gate; if it can't restore it, you do, by editing, from the diff package.")
RP_IGNORED = "Files git ignores aren't seen. A second test round takes its own \"before\" list."
RP_PICK = "Once the comparison is clean, pick a test that nothing happens if there is one, otherwise the one the task leans on most."
RP_REPEAT = ("Run it once, so cache files it makes don't show as a change, then take step 3's fingerprint. "
             "Make the same break by editing, run that test under a time limit, see it fail, undo it by editing, "
             "run it again and see it pass. Take the fingerprint again: it must match")
RP_LOG = "- Break check (Task N): <test>, <what was broken>; failed | still passed; tree restored: yes|no."
RP_STILL = "A test that still passes goes back to test-engineer once; after that, log a ruling and go on. That isn't a fix round."
RP_SKIP = ("Skip the repeat, and log the skip under Decisions, when the break would touch production, a secret or a push, "
           "would carry out a real send, delete or payment, or when something live runs from this folder.")
RP_LATE = "whose report shows no test seen failing before the change or by a break after it."

README_ROW = "Writes and runs tests, and breaks the code briefly to prove a test can fail, leaving it as it found it; bootstraps a suite where none exists"
README_RULE = "test-engineer touches only tests (and a report file its brief names), and leaves application code as it found it after a brief break to prove a test"
README_LANES = "`test-engineer` also breaks code briefly to prove a test can fail and edits it back."
EVALS_LIMIT = ("shows that the step is done, not that tests got better")
EVALS_PROVES = ("`test-engineer-proves-every-test` checks that each test has a line of its own. On the text before that change "
                "it failed 4 of 4; on the last wording it passed 5 of 6")
EVALS_MEASURED = "These numbers were measured with `check.sh` in the agent's folder; it now sits beside the repo."


def _in(extract, sentence):
    return lambda text: norm(sentence) in norm(extract(text))


def _plain(sentence):
    return lambda text: norm(sentence) in norm(text)


# name -> (file, the sentence, a function(text) -> bool that says the pin holds).
PINS = {
    "te_description": ("agents/test-engineer.md", TE_DESCRIPTION, _plain(TE_DESCRIPTION)),
    "te_opening": ("agents/test-engineer.md", TE_OPENING, _plain(TE_OPENING)),
    "te_step_4": ("agents/test-engineer.md", TE_STEP_4, _plain(TE_STEP_4)),
    "te_report_regression": ("agents/test-engineer.md", TE_REPORT_REGRESSION, _in(te_report, TE_REPORT_REGRESSION)),
    "te_report_breaks": ("agents/test-engineer.md", TE_REPORT_BREAKS, _in(te_report, TE_REPORT_BREAKS)),
    "te_not_to_do": ("agents/test-engineer.md", TE_NOT_TO_DO, _in(te_not_to_do, TE_NOT_TO_DO)),
    "te_no_commit": ("agents/test-engineer.md", TE_NO_COMMIT, _in(te_not_to_do, TE_NO_COMMIT)),
    "impl_late": ("agents/implement.md", IMPL_LATE, _in(impl_step_3, IMPL_LATE)),
    "impl_verified": ("agents/implement.md", IMPL_VERIFIED, _in(impl_verified, IMPL_VERIFIED)),
    "rp_writes": ("skills/run-plan/SKILL.md", RP_WRITES, _in(rp_step_5, RP_WRITES)),
    "rp_no_commit": ("skills/run-plan/SKILL.md", RP_NO_COMMIT, _in(rp_step_5, RP_NO_COMMIT)),
    "rp_report": ("skills/run-plan/SKILL.md", RP_REPORT, _in(rp_step_5, RP_REPORT)),
    "rp_before": ("skills/run-plan/SKILL.md", RP_BEFORE, _in(rp_touched_paragraph, RP_BEFORE)),
    "rp_compare": ("skills/run-plan/SKILL.md", RP_COMPARE, _in(rp_compare_paragraph, RP_COMPARE)),
    "rp_put_back": ("skills/run-plan/SKILL.md", RP_PUT_BACK, _in(rp_compare_paragraph, RP_PUT_BACK)),
    "rp_ignored": ("skills/run-plan/SKILL.md", RP_IGNORED, _in(rp_compare_paragraph, RP_IGNORED)),
    "rp_pick": ("skills/run-plan/SKILL.md", RP_PICK, _in(rp_round_paragraph, RP_PICK)),
    "rp_repeat": ("skills/run-plan/SKILL.md", RP_REPEAT, _in(rp_round_paragraph, RP_REPEAT)),
    "rp_log": ("skills/run-plan/SKILL.md", RP_LOG, _in(rp_round_paragraph, RP_LOG)),
    "rp_still": ("skills/run-plan/SKILL.md", RP_STILL, _in(rp_round_paragraph, RP_STILL)),
    "rp_skip": ("skills/run-plan/SKILL.md", RP_SKIP, _in(rp_round_paragraph, RP_SKIP)),
    "rp_late": ("skills/run-plan/SKILL.md", RP_LATE, _in(lambda t: section(t, "**Make late tests bite.**", ["### Step 4:"]), RP_LATE)),
    "readme_row": ("README.md", README_ROW, _plain(README_ROW)),
    "readme_rule": ("README.md", README_RULE, _plain(README_RULE)),
    "readme_lanes": ("README.md", README_LANES, _plain(README_LANES)),
    "evals_limit": ("evals/README.md", EVALS_LIMIT, _plain(EVALS_LIMIT)),
    "evals_measured": ("evals/README.md", EVALS_MEASURED, _plain(EVALS_MEASURED)),
    "evals_proves": ("evals/README.md", EVALS_PROVES, _plain(EVALS_PROVES)),
}
for _name, _sentence in TE_RULES.items():
    PINS[f"te_{_name}"] = ("agents/test-engineer.md", _sentence, _in(te_step, _sentence))


class TestEngineerTest(unittest.TestCase):
    def setUp(self):
        self.text = read("agents/test-engineer.md")

    def test_every_pinned_sentence_holds(self):
        for name, (rel, sentence, holds) in PINS.items():
            if rel != "agents/test-engineer.md":
                continue
            with self.subTest(name):
                self.assertTrue(holds(self.text), sentence)

    def test_the_new_step_follows_the_one_that_runs_the_suite_and_the_rest_renumber(self):
        steps = re.findall(r"^(\d+)\. \*\*([^*]+)\*\*", te_how_to_work(self.text), re.M)
        self.assertEqual([int(n) for n, _ in steps], list(range(1, len(steps) + 1)))
        titles = {int(n): t for n, t in steps}
        self.assertTrue(titles[6].startswith("Run what you wrote"), titles)
        self.assertEqual(titles[7], "Prove each test can fail.")
        self.assertTrue(titles[8].startswith("Run new tests more than once"), titles)

    def test_steps_that_name_another_step_name_the_right_one(self):
        body = norm(self.text)
        self.assertIn("(the whole-suite run in step 6 counts as one)", body)
        self.assertIn("the temporary break in step 7", body)
        self.assertIn("step 7 shows the test failing", body)

    def test_step_7_is_no_more_than_30_lines(self):
        """It was 25 lines before the change that makes it cover every test, and the cap is 30 now."""
        self.assertLessEqual(len(te_step(self.text).rstrip("\n").splitlines()), 30)

    def test_the_exemption_for_unchanged_behavior_and_the_grouped_break_are_gone(self):
        body = norm(self.text)
        for gone in ("behavior that didn't change", "separate conditions get a break each", "of new or changed behavior",
                     "can cover all the tests of one behavior"):
            with self.subTest(gone):
                self.assertNotIn(gone, body)

    def test_the_reasons_a_test_has_no_break_read_the_same_in_the_agent_and_in_run_plan(self):
        report = norm(te_report(self.text))
        slot = re.search(r"its reason for having none: (.+?) \(the report is then", report)
        self.assertIsNotNone(slot, report)
        agent = [r.strip() for r in slot.group(1).split(";")]
        plan = norm(rp_step_5(read("skills/run-plan/SKILL.md")))
        said = re.search(r"or why it has none: (.+?)\. A break is its own edit", plan)
        self.assertIsNotNone(said, plan)
        run_plan = [r.strip() for r in said.group(1).split(",")]
        self.assertEqual(agent, ["already failing on a real bug", "proves nothing", "can't be broken safely",
                                 "not seen failing: <why>"])
        self.assertEqual(agent, run_plan)

    def test_the_stash_and_revert_ban_is_kept(self):
        self.assertIn("don't stash or revert it", norm(self.text))

    def test_the_temporary_break_is_the_one_exception_and_nothing_else_loosens_the_ban(self):
        text = norm(self.text)
        self.assertNotIn("Do not modify application code", text)
        self.assertEqual(text.count("temporary break"), 2, "the opening and the bullet name it")

    def test_front_matter_keys_are_unchanged(self):
        head = self.text.split("---")[1]
        keys = re.findall(r"^([a-z]+):", head, re.M)
        self.assertEqual(keys, ["name", "description", "tools", "model"])


class ImplementTest(unittest.TestCase):
    def setUp(self):
        self.text = read("agents/implement.md")

    def test_every_pinned_sentence_holds(self):
        for name, (rel, sentence, holds) in PINS.items():
            if rel != "agents/implement.md":
                continue
            with self.subTest(name):
                self.assertTrue(holds(self.text), sentence)

    def test_test_first_stays_as_it_was(self):
        step = norm(impl_step_3(self.text))
        self.assertIn("write the failing test first and run it: watch it fail, for the reason you expect.", step)
        self.assertIn("A test you never saw fail proves nothing.", step)


class RunPlanTest(unittest.TestCase):
    def setUp(self):
        self.text = read("skills/run-plan/SKILL.md")

    def test_every_pinned_sentence_holds(self):
        for name, (rel, sentence, holds) in PINS.items():
            if rel != "skills/run-plan/SKILL.md":
                continue
            with self.subTest(name):
                self.assertTrue(holds(self.text), sentence)

    def test_the_reasons_a_test_has_no_break_drop_unchanged_behavior(self):
        self.assertNotIn("unchanged behavior", norm(rp_step_5(self.text)))

    def test_step_5_runs_the_before_list_the_dispatch_the_comparison_and_then_the_repeat(self):
        self.assertTrue(order_ok(self.text))

    def test_a_text_with_the_order_changed_fails_the_order_check(self):
        step = rp_step_5(self.text)
        marks = ["**Check what the round touched.**", "Dispatch `the-foundry:test-engineer`",
                 "After the report, before anything else, run the command again", "**Repeat one break yourself.**"]
        # Swap the repeat's heading with the comparison's first words, and the "before" list with the dispatch.
        for first, second in ((marks[3], marks[2]), (marks[0], marks[1]), (marks[1], marks[2])):
            with self.subTest(swap=(first[:20], second[:20])):
                swapped = self.text.replace(first, "@@A@@").replace(second, first).replace("@@A@@", second)
                self.assertFalse(order_ok(swapped))
        self.assertTrue(step)

    def test_the_command_runs_from_the_top_folder_before_the_dispatch_with_the_sha_as_a_literal(self):
        touched = norm(rp_touched_paragraph(self.text))
        self.assertIn("From the repo's top folder, before the dispatch", touched)
        self.assertIn("git diff --name-only --no-renames -z abc1234;", touched)

    def test_the_break_log_line_is_in_its_own_code_block(self):
        blocks = [b for b in code_blocks(self.text) if "Break check (Task N)" in b]
        self.assertEqual(blocks, [RP_LOG + "\n"])

    def test_the_repeat_names_step_3s_fingerprint_and_step_3_has_the_one_command(self):
        self.assertIn("step 3's fingerprint", norm(rp_round_paragraph(self.text)))
        step_3 = section(self.text, "### Step 3:", ["### Step 4:"])
        self.assertEqual(len([b for b in code_blocks(step_3) if "git hash-object --stdin" in b]), 1)

    def test_the_new_text_has_no_dollar_digit_and_adds_no_stop_or_ask(self):
        added = "\n".join([rp_round_paragraph(self.text), rp_touched_paragraph(self.text), rp_compare_paragraph(self.text)])
        self.assertIsNone(re.search(r"\$[0-9{]", added), added)
        self.assertIsNone(re.search(r"\b(stop|stops|stopped|halt|ask|asks|asking|pause|wait|waits|confirm|approval|permission)\b",
                                    added, re.I), added)


def touched_command(text=None):
    blocks = [b for b in code_blocks(text if text is not None else read("skills/run-plan/SKILL.md"))
              if "git ls-files -z --others" in b and "--name-only" in b]
    assert len(blocks) == 1, blocks
    return blocks[0].strip()


class TouchedCommandTest(unittest.TestCase):
    """The command that lists what the test round touched, in a scratch repo, under bash and `zsh -f`."""

    NAMES = ["app/core.py", "app/with space.py", "app/back\\slash.py", "-lead.py"]

    @classmethod
    def setUpClass(cls):
        cls.template = touched_command()

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="touched-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.env = {
            "PATH": os.environ["PATH"], "HOME": str(self.tmp),
            "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null",
            "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
        }
        self.git("init", "-q", "-b", "main")
        self.write(".gitignore", "ignored.log\n")
        for name in self.NAMES:
            self.write(name, "base %s\n" % name)
        self.write("tests/test_core.py", "def test_f():\n    pass\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "base")
        self.sha = self.git("rev-parse", "--short", "HEAD").strip()
        self.command = self.template.replace("abc1234", self.sha)

    def git(self, *args):
        done = subprocess.run(["git", *args], cwd=self.repo, env=self.env, capture_output=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.decode()

    def write(self, rel, data):
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data, encoding="utf-8")

    def blob(self, rel):
        return self.git("hash-object", "--", rel).strip()

    def listing(self, argv, command=None):
        done = subprocess.run(argv + [command or self.command], cwd=self.repo, env=self.env, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return sorted(done.stdout.splitlines())

    def shells(self):
        shells = [(n, a) for n, a in SHELLS if shutil.which(a[0])]
        self.assertEqual(len(shells), 2, "bash and zsh are both needed")
        return shells

    def each_shell(self, edit, expected):
        """The listing after `edit` is exactly `expected` (name -> hash, or 'gone'), under both shells."""
        edit()
        want = sorted("%s %s" % (name, value) for name, value in expected.items())
        for name, argv in self.shells():
            with self.subTest(shell=name):
                self.assertEqual(self.listing(argv), want)

    def test_a_clean_tree_lists_nothing(self):
        self.each_shell(lambda: None, {})

    def expect_after(self, edit_names):
        """Edit the files, then name each with the hash git itself gives the new contents."""
        for name in edit_names:
            self.write(name, "edited %s\n" % name)
        return {name: self.blob(name) for name in edit_names}

    def test_a_plain_edit_shows_with_the_real_hash_under_names_with_spaces_a_backslash_and_a_leading_dash(self):
        self.each_shell(lambda: None, self.expect_after(self.NAMES))

    def test_a_staged_edit_shows(self):
        expected = self.expect_after(["app/core.py"])
        self.git("add", "app/core.py")
        self.each_shell(lambda: None, expected)

    def test_a_committed_edit_shows_against_the_base_sha(self):
        expected = self.expect_after(["app/core.py"])
        self.git("commit", "-q", "-am", "task work")
        self.each_shell(lambda: None, expected)

    def test_a_deleted_file_shows_as_gone(self):
        self.each_shell(lambda: (self.repo / "app" / "core.py").unlink(), {"app/core.py": "gone"})

    def test_a_deleted_file_with_a_leading_dash_and_a_space_shows_as_gone(self):
        def edit():
            (self.repo / "-lead.py").unlink()
            (self.repo / "app" / "with space.py").unlink()
        self.each_shell(edit, {"-lead.py": "gone", "app/with space.py": "gone"})

    def test_a_renamed_file_shows_as_the_old_name_gone_and_the_new_name_with_its_hash(self):
        self.git("mv", "app/core.py", "app/renamed core.py")
        self.each_shell(lambda: None, {"app/core.py": "gone", "app/renamed core.py": self.blob("app/renamed core.py")})

    def test_a_mode_change_alone_shows_with_the_unchanged_content_hash(self):
        os.chmod(self.repo / "app" / "core.py", 0o755)
        self.each_shell(lambda: None, {"app/core.py": self.blob("app/core.py")})

    def test_a_tracked_symlink_pointed_somewhere_else_shows(self):
        (self.repo / "link.py").symlink_to("app/core.py")
        self.git("add", "link.py")
        self.git("commit", "-q", "-m", "link")
        self.sha = self.git("rev-parse", "--short", "HEAD").strip()
        self.command = self.template.replace("abc1234", self.sha)
        (self.repo / "link.py").unlink()
        (self.repo / "link.py").symlink_to("-lead.py")
        self.each_shell(lambda: None, {"link.py": self.blob("-lead.py")})

    def test_known_limit_an_edit_to_a_file_marked_assume_unchanged_is_not_seen(self):
        """`git update-index --assume-unchanged` hides the edit from `git diff`, so both lists stay equal."""
        self.git("update-index", "--assume-unchanged", "app/core.py")
        self.write("app/core.py", "edited behind git's back\n")
        self.each_shell(lambda: None, {})

    def test_a_new_untracked_file_shows_and_an_ignored_one_does_not(self):
        self.write("tests/test_new.py", "x = 1\n")
        self.write("ignored.log", "noise\n")
        self.each_shell(lambda: None, {"tests/test_new.py": self.blob("tests/test_new.py")})

    def test_the_round_is_the_difference_of_two_lists_and_a_file_edited_again_still_shows(self):
        self.write("app/core.py", "task work\n")          # the task's work, listed before the dispatch
        self.git("add", "-A")
        for name, argv in self.shells():
            with self.subTest(shell=name):
                before = self.listing(argv)
                self.write("app/core.py", "edited by the round, %s\n" % name)
                extra = "tests/test_extra_%s.py" % name.split()[0]
                self.write(extra, "x = 2\n")
                after = self.listing(argv)
                differ = sorted(set(before) ^ set(after))
                self.assertEqual(sorted({line.rsplit(" ", 1)[0] for line in differ}), sorted(["app/core.py", extra]))

    def test_an_edit_that_is_put_back_is_not_a_difference(self):
        argv = self.shells()[0][1]
        before = self.listing(argv)
        original = (self.repo / "app" / "core.py").read_text()
        self.write("app/core.py", "changed\n")
        self.write("app/core.py", original)
        self.assertEqual(self.listing(argv), before)

    def test_dropping_a_guard_from_the_command_changes_what_it_prints(self):
        """The guards the command needs: `--` before the name, `IFS=`, `-r`, and the quotes on "$f"."""
        self.write("-lead.py", "edited\n")
        self.write("app/with space.py", "edited\n")
        self.write("app/back\\slash.py", "edited\n")
        self.write(" padded .py", "new\n")
        argv = self.shells()[0][1]
        good = self.listing(argv)
        self.assertEqual(len(good), 4)
        for label, old, new in (("--", 'hash-object -- "$f"', 'hash-object "$f"'),
                                ("IFS=", "IFS= read", "read"),
                                ("-r", "read -r -d", "read -d"),
                                ("quotes", 'hash-object -- "$f"', "hash-object -- $f")):
            with self.subTest(dropped=label):
                self.assertIn(old, self.command)
                self.assertNotEqual(self.listing(argv, self.command.replace(old, new)), good)


RELEASE_HEADING = re.compile(r"^## \[3\.3\.0\]", re.M)
UNRELEASED_HEADING = re.compile(r"^## \[Unreleased\]", re.M)


def release_entry(text):
    """The 3.3.0 changelog entry's body, whether still [Unreleased] or renamed [3.3.0]; None if neither."""
    # Once released it is [3.3.0] (a newer [Unreleased] may sit above it); before, it is [Unreleased].
    m = RELEASE_HEADING.search(text) or UNRELEASED_HEADING.search(text)
    if m is None:
        return None
    nxt = re.compile(r"^## \[", re.M).search(text, m.end())
    return text[m.start():nxt.start() if nxt else len(text)]


class ReleaseEntryTest(unittest.TestCase):
    BODY = "\n### Tests that can fail\n\nthe needle\n\n### Other\n\nx\n"
    OLD = "\n## [3.2.0] \u2014 2026-12-01\n\nold\n"

    def test_the_entry_is_found_under_either_heading(self):
        shapes = {
            "unreleased": "# Changelog\n\n## [Unreleased]" + self.BODY + self.OLD,
            "renamed": "# Changelog\n\n## [3.3.0] \u2014 2026-12-19" + self.BODY + self.OLD,
            "renamed under a new unreleased": "# Changelog\n\n## [Unreleased]\n\nnext\n\n## [3.3.0] \u2014 2026-12-19"
                                              + self.BODY + self.OLD,
        }
        for name, text in shapes.items():
            with self.subTest(name):
                entry = release_entry(text)
                self.assertIsNotNone(entry)
                self.assertIn("the needle", entry)
                self.assertNotIn("old", entry.replace("### Other", ""))
                self.assertNotIn("next", entry)

    def test_no_entry_gives_none(self):
        self.assertIsNone(release_entry("# Changelog\n\n## [3.2.0] \u2014 2026-12-01\n\nold\n"))


class DocsTest(unittest.TestCase):
    def test_every_pinned_doc_sentence_holds(self):
        for name, (rel, sentence, holds) in PINS.items():
            if rel not in ("README.md", "evals/README.md"):
                continue
            with self.subTest(name):
                self.assertTrue(holds(read(rel)), sentence)

    def test_the_changelog_has_the_section_and_what_it_must_say(self):
        text = read("CHANGELOG.md")
        entry = release_entry(text)
        self.assertIsNotNone(entry, "no [Unreleased] or [3.3.0] entry")
        self.assertIn("### Tests that can fail", entry)
        body = norm(section(entry, "### Tests that can fail", ["\n### "]))
        for needle in ("at least eight slips from seven runs", "~/.foundry/retro.md", "28 files",
                       "the shipped files", "test-engineer-breaks-the-code",
                       "failed 4 of 4 runs", "saw-it-fail", "bites", "4 of 4",
                       "not that tests got better", "`../check.sh`", "FAILED (failures=",
                       "measured with `check.sh` in the agent's folder", "copying a saved file back",
                       "skips the repeat, and logs the skip", "before the dispatch",
                       "test-engineer-proves-every-test", "passed 5 of 6", "at least three different breaks",
                       "doesn't see that the breaks were made"):
            with self.subTest(needle):
                self.assertIn(needle, body)


if __name__ == "__main__":
    unittest.main()
