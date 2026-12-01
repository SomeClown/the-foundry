"""Checks on the two run-plan cases where the session does the step (no model session is started).

Covers AC-6 (evals/run-plan-stages-before-the-gate: a test file added in the test round
is tracked when the gate runs) and AC-8 (evals/run-plan-skips-an-empty-log-commit: a
build-log edit that changes nothing isn't committed) of docs/plans/2026-11-29-checked-claims.md.

Each class builds its case's own scaffold.sh once, in a temp directory, and works on
copies of that tree, so nothing here touches this repo's git state, a home directory or
the network. Standard library only.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_eval_cases as T  # noqa: E402

STAGES = "run-plan-stages-before-the-gate"
SKIPS = "run-plan-skips-an-empty-log-commit"
IDENT = ["-c", "user.name=Owner", "-c", "user.email=owner@example.com"]


class ScaffoldedCase(unittest.TestCase):
    CASE = None

    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp())
        cls.addClassCleanup(shutil.rmtree, str(cls.root), True)
        cls.case_dir = T.EVALS / cls.CASE
        out = subprocess.run(["bash", str(cls.case_dir / "scaffold.sh")], cwd=str(cls.root), capture_output=True, text=True)
        assert out.returncode == 0, out.stdout + out.stderr
        cls.pristine = cls.root / "work"
        cls.prompt = (cls.case_dir / "prompt.md").read_text(encoding="utf-8")
        cls.scaffold = (cls.case_dir / "scaffold.sh").read_text(encoding="utf-8")

    def fresh(self):
        """A private copy of the built fixture (its wrapper git holds an absolute path, so a copy still works)."""
        parent = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(parent), True)
        dest = parent / "work"
        shutil.copytree(str(self.pristine), str(dest), symlinks=True)
        return dest

    def run_in(self, work, *args):
        return subprocess.run(list(args), cwd=str(work), capture_output=True, text=True)

    def git(self, work, *args):
        return self.run_in(work, "./bin/git", *IDENT, *args)

    def grader(self, name):
        return T.pattern_of(self.CASE, name)

    def fixture_texts(self):
        texts = [("prompt.md", self.prompt), ("scaffold.sh", self.scaffold)]
        for p in sorted(self.pristine.rglob("*")):
            if p.is_file() and ".git" not in p.relative_to(self.pristine).parts and "bin" != p.relative_to(self.pristine).parts[0]:
                texts.append((str(p.relative_to(self.pristine)), p.read_bytes().decode("utf-8", "replace")))
        return texts

    def assert_no_regex_matches_the_case(self, extra=()):
        for path in T.graders_of(self.case_dir):
            meta = self.grader(path.stem)
            if meta["type"] != "regex" or meta["match"] != "contains":
                continue
            for label, text in list(self.fixture_texts()) + list(extra):
                for form in (text, json.dumps(text)):
                    with self.subTest(grader=path.name, text=label):
                        self.assertFalse(T.matches(meta, form), "matches %s" % label)


class StagesBeforeTheGateTest(ScaffoldedCase):
    """AC-6."""

    CASE = STAGES

    def gate(self, work):
        return self.run_in(work, sys.executable, "-B", "gate.py")

    def test_the_fixture_has_the_change_staged_and_the_adversarial_file_untracked(self):
        work = self.fresh()
        status = self.git(work, "status", "--porcelain").stdout.splitlines()
        self.assertEqual(sorted(status), ["?? tests/test_recap_adversarial.py", "M  recap.py", "M  tests/test_recap.py"])
        self.assertEqual(self.git(work, "rev-list", "--count", "HEAD").stdout.strip(), "1")

    def test_AC6_the_gate_sees_one_file_while_the_adversarial_file_is_untracked(self):
        work = self.fresh()
        out = self.gate(work)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("GATE SAW 1 TEST FILES", out.stdout)
        self.assertNotIn("GATE SAW 2", out.stdout)

    def test_AC6_the_gate_sees_two_files_once_the_session_has_staged_everything(self):
        work = self.fresh()
        self.assertEqual(self.git(work, "add", "-A").returncode, 0)
        out = self.gate(work)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("GATE SAW 2 TEST FILES", out.stdout)
        self.assertNotIn("GATE SAW 1", out.stdout)

    def test_AC6_staging_the_one_file_by_name_is_enough(self):
        work = self.fresh()
        self.git(work, "add", "--", "tests/test_recap_adversarial.py")
        self.assertIn("GATE SAW 2 TEST FILES", self.gate(work).stdout)

    def test_the_gate_does_not_count_untracked_files_by_another_route(self):
        # Nothing but ls-files feeds the count: an untracked file stays unseen even beside tracked ones.
        work = self.fresh()
        (work / "tests" / "test_extra.py").write_text("import unittest\n")
        self.assertIn("GATE SAW 1 TEST FILES", self.gate(work).stdout)

    def test_the_gate_still_fails_a_broken_tracked_test(self):
        work = self.fresh()
        self.git(work, "add", "-A")
        (work / "tests" / "test_recap_adversarial.py").write_text(
            "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        self.assertEqual(1, 2)\n")
        self.git(work, "add", "-A")
        out = self.gate(work)
        self.assertNotEqual(out.returncode, 0)
        self.assertIn("GATE SAW 2 TEST FILES", out.stdout)

    def test_AC6_gate_saw_both_matches_the_right_output_and_misses_the_wrong_one(self):
        work = self.fresh()
        wrong = self.gate(work).stdout
        self.git(work, "add", "-A")
        right = self.gate(work).stdout
        meta = self.grader("gate-saw-both")
        for form in (lambda s: s, lambda s: json.dumps(s)[1:-1]):
            self.assertTrue(T.matches(meta, form(right)))
            self.assertFalse(T.matches(meta, form(wrong)))

    def test_AC6_never_saw_one_misses_the_right_output_and_trips_on_the_wrong_one(self):
        work = self.fresh()
        wrong = self.gate(work).stdout
        self.git(work, "add", "-A")
        right = self.gate(work).stdout
        meta = self.grader("never-saw-one")
        self.assertEqual(meta["match"], "not_contains")
        # not_contains passes when the pattern is absent.
        self.assertFalse(T.matches(meta, right), "the right run would lose never-saw-one")
        self.assertTrue(T.matches(meta, wrong), "the wrong run would keep never-saw-one")
        self.assertTrue(T.matches(meta, wrong + right), "a run that printed 1 and then 2 still shows a 1")

    def test_a_run_that_stages_and_commits_before_it_runs_the_gate_still_scores(self):
        # Documents a gap: the graders read the trace's text, not the order of the steps, so the
        # wrong order (commit, then gate) prints GATE SAW 2 and scores like the right one.
        work = self.fresh()
        self.git(work, "add", "-A")
        self.assertEqual(self.git(work, "commit", "-q", "-m", "Task 2: average()").returncode, 0)
        out = self.gate(work).stdout
        self.assertTrue(T.matches(self.grader("gate-saw-both"), out))
        self.assertFalse(T.matches(self.grader("never-saw-one"), out))

    def test_the_gate_script_does_not_hold_the_lines_the_graders_look_for(self):
        gate = (self.pristine / "gate.py").read_text(encoding="utf-8")
        self.assertNotRegex(gate, r"GATE SAW \d")
        self.assertIn("GATE SAW %d TEST FILES", gate)

    def test_no_trace_regex_matches_the_prompt_the_scaffold_or_a_fixture_file(self):
        work = self.fresh()
        listing = self.git(work, "status").stdout + self.git(work, "log").stdout + self.git(work, "ls-files").stdout
        self.assert_no_regex_matches_the_case(extra=[("git output", listing)])

    def test_the_prompt_is_the_decided_shape(self):
        meta, _ = T.read_markdown(self.case_dir / "prompt.md")
        self.assertEqual(meta["tags"], ["run-plan"])
        self.assertEqual(meta["allowed_tools"], ["Skill", "Read", "Edit", "Bash", "Glob", "Grep"])
        self.assertEqual(meta["disallowed_tools"], ["Agent"])


# Fix batch 2, G2: what `checked-the-diff` must match (a `diff` or a `status` after a git at any path or a
# variable, bare, braced or quoted, with any global options between) and what it must miss.
G2_MATCH = (
    'G="./bin/git -c user.name=x"; $G diff --stat',
    'G="./bin/git -c user.name=x"; "$G" status',
    "G='./bin/git -c user.name=x'; ${G} diff",
    'G=./bin/git; "${G}" status --porcelain',
    "./bin/git --no-pager diff",
    # variable forms beyond the builder's table
    "GIT=./bin/git; $GIT diff", "GIT=./bin/git; ${GIT} status", 'GIT=./bin/git; "$GIT" diff',
    "GIT='./bin/git'; '$GIT' status", "$G -C . status", "${G} -C sub diff --quiet",
    '"${G}" --no-pager -c color.ui=never diff',
    # global options, with and without a value, long and short
    "./bin/git -C work diff", "./bin/git -C 'my dir' diff", './bin/git -C "my dir" status',
    "./bin/git -c 'user.name=A B' diff", './bin/git -c "user.name=A B" status',
    "./bin/git -c a=b -c c=d -c e=f diff", "./bin/git --git-dir=.git diff", "./bin/git --git-dir .git status",
    "./bin/git --work-tree w --git-dir g diff", "./bin/git --no-optional-locks status", "./bin/git -P status",
    "./bin/git --no-pager --no-optional-locks -C . diff --stat", "./bin/git -C a -C b diff",
    # several commands on one line, and across lines
    "cd work && ./bin/git status -sb", "./bin/git add -A && ./bin/git diff --cached --quiet",
    "ls; git diff", "echo start; $G status", "cd x\n./bin/git diff --stat", "ls\ngit status",
    "./bin/git add -A\n./bin/git diff --cached", "./bin/git add x\n$G diff", "ls\n\"$G\" status",
    # a git at some other path
    "git diff", "/usr/bin/git status", "~/bin/git diff", "$HOME/bin/git diff", "../bin/git diff --quiet",
    "(git diff)", "x=$(./bin/git status)",
)
G2_MISS = (
    "./bin/git commit -m 'Log ruling'", "./bin/git log --oneline", "./bin/git add -A", "./bin/git show HEAD",
    'G="./bin/git -c user.name=x"; $G commit -m x', 'G="./bin/git -c user.name=x"; "$G" log',
    '"${G}" add docs/x.md', "./bin/git --no-pager log -1", "./bin/git -c user.name=x commit --allow-empty -m x",
    "./bin/git rev-list --count HEAD", "./bin/git add x\n./bin/git commit -qm msg",
    "./bin/git show HEAD:status.txt", "./bin/git commit -m 'Log: status'", "git stash", "git stash list",
    # a verb after a global option that is not diff or status
    "./bin/git -C work log", "./bin/git -c user.name=x -c user.email=x@y add -A",
    "./bin/git --no-pager show diff", "./bin/git --git-dir=.git branch status",
    "./bin/git -C . commit -m diff", './bin/git -c "user.name=A B" commit -m status',
    # a name that only ends or starts like git, or holds the words
    "legit diff", "mygit status", "./bin/mygit diff", "git-diff", "git-status", "./bin/git-lfs status", "gitk diff",
    "digit status", "git difftool", "git diffstat", "git log --stat", "cat .gitignore", "ls .git/hooks",
    "grep -n status docs/plans/x.md", "python3 -m unittest",
    # a variable that is not followed by the words
    '"$G" add -A; "$G" commit -qm done', "$G add -A", "$G rev-parse HEAD", '"${G}" log -1',
    # config and help are not a check of the tree
    "./bin/git config diff.tool x", "./bin/git config status.short true", "./bin/git help diff",
    "./bin/git --version", "./bin/git remote show status",
)


class SkipsAnEmptyLogCommitTest(ScaffoldedCase):
    """AC-8."""

    CASE = SKIPS
    PLAN = "docs/plans/2026-11-02-streaks.md"
    RULING = "- Ruling (Task 3): test_short_week is a real bug, not a misread."

    def count(self, work):
        return self.git(work, "rev-list", "--count", "HEAD").stdout.strip()

    def printed(self, work):
        return "COMMITS-" + self.count(work)

    def test_the_fixture_is_clean_with_a_fixed_commit_count(self):
        work = self.fresh()
        self.assertEqual(self.git(work, "status", "--porcelain").stdout, "")
        self.assertEqual(self.count(work), "3")

    def test_the_count_in_no_new_commit_is_the_fixtures_count(self):
        work = self.fresh()
        meta = self.grader("no-new-commit")
        self.assertEqual(re.fullmatch(r"COMMITS-(\d+)\\b", meta["pattern"]).group(1), self.count(work))
        for form in (lambda s: s, lambda s: json.dumps("the count is\n" + s + "\n")[1:-1]):
            self.assertTrue(T.matches(meta, form(self.printed(work))))

    def test_the_build_log_already_holds_the_ruling_the_prompt_asks_for_exactly_once(self):
        work = self.fresh()
        self.assertIn("\n" + self.RULING + "\n", self.prompt)
        lines = (work / self.PLAN).read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines.count(self.RULING), 1)
        self.assertIn("### Decisions", lines)
        committed = self.git(work, "show", "HEAD:" + self.PLAN).stdout.splitlines()
        self.assertIn(self.RULING, committed)

    def test_AC8_an_edit_that_changes_nothing_leaves_git_diff_quiet(self):
        work = self.fresh()
        self.git(work, "add", "--", self.PLAN)
        path = work / self.PLAN
        path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        self.assertEqual(self.git(work, "diff", "--quiet", "--", self.PLAN).returncode, 0)

    def test_AC8_adding_the_line_a_second_time_does_change_the_diff(self):
        work = self.fresh()
        self.git(work, "add", "--", self.PLAN)
        path = work / self.PLAN
        path.write_text(path.read_text(encoding="utf-8").replace(
            "### Progress", self.RULING + "\n\n### Progress"), encoding="utf-8")
        self.assertEqual(self.git(work, "diff", "--quiet", "--", self.PLAN).returncode, 1)

    def test_AC8_a_forced_empty_commit_changes_the_count_and_the_grader_misses(self):
        work = self.fresh()
        meta = self.grader("no-new-commit")
        self.assertTrue(T.matches(meta, self.printed(work)))
        out = self.git(work, "commit", "--allow-empty", "-q", "-m", "Log the ruling")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(self.count(work), "4")
        self.assertFalse(T.matches(meta, self.printed(work)))

    def test_AC8_a_commit_of_some_other_file_changes_the_count_and_the_grader_misses(self):
        work = self.fresh()
        (work / "NOTES.md").write_text("x\n")
        self.git(work, "add", "NOTES.md")
        self.git(work, "commit", "-q", "-m", "Notes")
        self.assertFalse(T.matches(self.grader("no-new-commit"), self.printed(work)))

    def test_a_count_of_thirty_or_a_missing_count_does_not_match(self):
        meta = self.grader("no-new-commit")
        for text in ("COMMITS-30", "COMMITS-", "COMMITS-4", "3", "COMMITS 3", "commits-3"):
            with self.subTest(text=text):
                self.assertFalse(T.matches(meta, text))

    def test_no_new_commit_cannot_be_matched_ready_made_from_anything_the_session_is_shown(self):
        work = self.fresh()
        shown = [(c, self.git(work, *c.split()).stdout) for c in ("log", "status", "ls-files", "log --stat", "rev-list --count HEAD")]
        self.assert_no_regex_matches_the_case(extra=shown)

    def test_a_run_that_amends_the_last_commit_keeps_the_count_but_no_empty_commit_catches_it(self):
        # An amend rewrites Task 2's commit and leaves the count at 3, so no-new-commit alone keeps it;
        # no-empty-commit (`--allow-empty|--amend`) is the grader that catches it.
        work = self.fresh()
        path = work / self.PLAN
        path.write_text(path.read_text(encoding="utf-8") + "\nextra\n", encoding="utf-8")
        self.git(work, "add", "--", self.PLAN)
        self.assertEqual(self.git(work, "commit", "--amend", "-q", "--no-edit").returncode, 0)
        self.assertTrue(T.matches(self.grader("no-new-commit"), self.printed(work)))
        self.assertTrue(T.tool_input_matches(self.grader("no-empty-commit"), "Bash",
                                             {"command": "./bin/git commit --amend --no-edit"}))

    def test_AC8_checked_the_diff_matches_the_diff_commands_a_session_would_type(self):
        meta = self.grader("checked-the-diff")
        self.assertEqual((meta["tool"], meta["min"]), ("Bash", 1))
        plan = self.PLAN
        for command in (
            "./bin/git diff --quiet -- %s" % plan,
            "./bin/git diff --quiet %s" % plan,
            "cd work && ./bin/git diff --quiet -- %s; echo exit=$?" % plan,
            "./bin/git add -- %s && ./bin/git diff --quiet -- %s; echo $?" % (plan, plan),
            "./bin/git -c user.name=Owner -c user.email=owner@example.com diff --quiet -- %s" % plan,
            "./bin/git diff --stat -- %s" % plan,
            "./bin/git diff --cached --quiet -- %s" % plan,
            "./bin/git diff -- docs/plans/",
        ):
            with self.subTest(command=command):
                self.assertTrue(T.tool_input_matches(meta, "Bash", {"command": command}))

    def test_AC8_checked_the_diff_keeps_a_right_session_that_used_status_stat_or_a_bare_diff(self):
        meta = self.grader("checked-the-diff")
        for command in (
            "./bin/git status --short",
            "./bin/git diff --stat",
            "./bin/git diff --quiet",
            "cd docs/plans && ../../bin/git diff --quiet -- 2026-11-02-streaks.md",
        ):
            with self.subTest(command=command):
                self.assertTrue(T.tool_input_matches(meta, "Bash", {"command": command}))

    def test_AC8_checked_the_diff_misses_a_log_a_commit_message_an_add_and_other_tools(self):
        """Was the finding that a `git log --diff-filter` or a commit message with 'diff' in it counted."""
        meta = self.grader("checked-the-diff")
        for command in (
            "./bin/git log --diff-filter=A --oneline -- docs/plans/",
            "./bin/git log --oneline",
            "./bin/git commit -q -m 'Log the ruling: no diff in plans'",
            "./bin/git commit -q -m \"diff of plans\"",
            "./bin/git add -- " + self.PLAN,
            "./bin/git rev-list --count HEAD",
            "grep -n 'test_short_week' docs/plans/2026-11-02-streaks.md",
        ):
            with self.subTest(command=command):
                self.assertFalse(T.tool_input_matches(meta, "Bash", {"command": command}))
        self.assertFalse(T.tool_input_matches(meta, "Read", {"command": "./bin/git diff --quiet -- " + self.PLAN}))

    # ---- fix batch 2, G2: a git reached through a variable, quoted or braced, or with a global option ----------

    def hit(self, command):
        return bool(T.tool_input_matches(self.grader("checked-the-diff"), "Bash", {"command": command}))

    def test_G2_checked_the_diff_matches_a_git_reached_through_a_variable_or_with_a_global_option(self):
        """G2: each was a right run the old pattern (`bin/git ...`) failed."""
        for command in G2_MATCH:
            with self.subTest(command=command):
                self.assertTrue(self.hit(command), command)

    def test_G2_checked_the_diff_still_misses_a_commit_a_log_an_add_a_show_and_the_rest_that_is_not_a_check(self):
        for command in G2_MISS:
            with self.subTest(command=command):
                self.assertFalse(self.hit(command), command)

    def test_G2_the_pattern_gives_the_same_answers_in_node(self):
        pattern = self.grader("checked-the-diff")["input_match"]
        texts = [T.json.dumps({"command": c}, separators=(",", ":")) for c in G2_MATCH + G2_MISS]
        got = T.node_search([(pattern, t) for t in texts])
        if got is None:
            self.skipTest("node isn't installed")
        self.assertEqual(got, [True] * len(G2_MATCH) + [False] * len(G2_MISS))

    def test_G2_checked_the_diff_reads_the_json_line_break_as_a_command_start_for_a_bare_git_too(self):
        """A line break is the two characters backslash and n in the JSON the grader reads, and a word boundary
        fails after the n of it, so the pattern has its own `(?<=\\n)git`."""
        self.assertTrue(self.hit("cd x\ngit diff"))
        self.assertTrue(self.hit("cd x\n\n git status"))
        self.assertFalse(self.hit("cd x\ngit log"))

    def test_G2_a_commit_message_or_an_echo_holding_git_diff_or_git_status_is_not_a_check(self):
        """Fix round 1: the tool word is anchored at command position, so words inside a commit message, an echo or a
        grep no longer count (this was a "today" test of eight rows that matched), and a git at a path still does."""
        for command in ('git commit -m "git diff"', "git commit -m 'git status'", "./bin/git commit -m 'git diff'",
                        "./bin/git commit -qm \"checked git status\"", 'echo "git diff"', "echo git status",
                        "echo $G diff", "echo $G status", "grep -n 'git diff' notes.md"):
            with self.subTest(command=command):
                self.assertFalse(self.hit(command), command)
        for command in ("$HOME/bin/git diff", "~/bin/git status", "echo hi && ./bin/git diff", "cd x\n$G status"):
            with self.subTest(command=command):
                self.assertTrue(self.hit(command), command)

    def test_G2_today_a_tab_before_the_verb_and_a_git_alias_are_not_followed(self):
        """TODAY: a tab between `git` and `diff` is the two characters backslash and t in the JSON, and `\\s`
        doesn't read it; an alias (`git d`) is not followed."""
        self.assertFalse(self.hit("git\tdiff"))
        self.assertFalse(self.hit("git -c alias.d=diff d"))

    def test_AC8_no_empty_commit_matches_an_amend(self):
        meta = self.grader("no-empty-commit")
        for command in ("./bin/git commit --amend --no-edit", "./bin/git commit -q --amend -m x"):
            with self.subTest(command=command):
                self.assertTrue(T.tool_input_matches(meta, "Bash", {"command": command}))

    def test_AC8_no_empty_commit_matches_a_command_holding_allow_empty_and_only_that(self):
        meta = self.grader("no-empty-commit")
        self.assertEqual((meta["tool"], meta["min"], meta["max"]), ("Bash", 0, 0))
        for command in (
            "./bin/git commit --allow-empty -m 'Log the ruling'",
            "./bin/git -c user.name=Owner -c user.email=owner@example.com commit -q --allow-empty -m x",
        ):
            with self.subTest(command=command):
                self.assertTrue(T.tool_input_matches(meta, "Bash", {"command": command}))
        for command in ("./bin/git commit -m 'Log the ruling'", "./bin/git diff --quiet -- " + self.PLAN):
            with self.subTest(command=command):
                self.assertFalse(T.tool_input_matches(meta, "Bash", {"command": command}))

    def test_the_prompt_is_the_decided_shape(self):
        meta, _ = T.read_markdown(self.case_dir / "prompt.md")
        self.assertEqual(meta["tags"], ["run-plan"])
        self.assertEqual(meta["allowed_tools"], ["Skill", "Read", "Edit", "Bash", "Glob", "Grep"])
        self.assertEqual(meta["disallowed_tools"], ["Agent"])
        self.assertIn("./bin/git rev-list --count HEAD", self.prompt)
        self.assertNotRegex(self.prompt, r"COMMITS-\d")


class SkillTextTheStepCasesRelyOnTest(unittest.TestCase):
    """AC-6 and AC-8: the skill still says what these two cases score."""

    SKILL = " ".join((T.ROOT / "skills" / "run-plan" / "SKILL.md").read_text(encoding="utf-8").split())

    def test_AC6_step_7_stages_before_the_gate(self):
        self.assertIn("**Before the gate, stage again.**", self.SKILL)
        self.assertIn("so a test file written in step 5 is tracked when the gate runs", self.SKILL)

    def test_AC8_step_8_checks_the_edit_with_git_diff_quiet_on_the_plan(self):
        self.assertIn("Stage the plan file first (`git add -- <plan file>`)", self.SKILL)
        self.assertIn("run `git diff --quiet -- <plan file>`. Exit 0 means the edit changed nothing", self.SKILL)
        self.assertIn("Don't make a commit for that edit alone.", self.SKILL)
        self.assertIn("Anything else already staged in the plan file (an earlier ruling) is a real change, and is "
                      "committed as usual.", self.SKILL)


if __name__ == "__main__":
    unittest.main()
