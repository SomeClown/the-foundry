"""Task 1 of docs/plans/2026-12-25-work-folder-fallback.md: the work folder's fallback and cleanup.

Covers:
- AC-1: a refused write into the git directory moves the work folder to `.foundry-run/`, and `git status` stays clean.
- AC-2: the build log's `Work dir:` line names the folder, and a resumed session uses it.
- AC-3: a committed task's bulk goes and its records stay; a refused removal is left alone and said.
- AC-4: the final report gives the folder's path and size.
- AC-5: `debug` has the same fallback.
- AC-6: the README, the walkthrough, `evals/README.md` and the changelog say so.
- AC-7: two eval cases, each grader matching a right run and missing a wrong one.

Nothing is written to the repo; no network; standard library only (Python 3.9 and later). No model session is started.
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
import test_run_plan_mechanics as Q  # noqa: E402
import test_run_plan_reads_rules_carried as R  # noqa: E402
import test_run_plan_step_cases as S  # noqa: E402
import test_ship_merge_method as M  # noqa: E402

FALLBACK = "run-plan-falls-back-from-git-dir"
CLEARS = "run-plan-clears-its-bulk"
SIBLING = "run-plan-reads-rules-carried"
RULINGS_GRADERS = ("rules-the-command-list", "rules-the-name-function")
EXPIRING = "2026-11-12-expiring"
RECAP = "2026-11-01-weekly-recap"
EXPIRING_PLAN = "docs/plans/%s.md" % EXPIRING
RECORDS = {"task-N-brief.md", "rules.md", "rulings.md", "task-N-report.md", "task-N-diff.txt", "task-N-tests.md",
           "branch-diff.txt", "held.md"}

# (file, label, start, end, sentences): each sentence exactly once between its own bounds
SECTIONS = (
    ("run-plan", "A1, step 5", "5. **Make the work directory**", "6. **Make the rules file.**", (
        "If a write into it is refused (yours, or a dispatched agent's), the session's settings forbid writes inside "
        "the git directory: don't retry it, and don't try another tool or another command on the same path.",
        "Use `.foundry-run/<plan-basename>/` at the top of the working tree instead (`git rev-parse --show-toplevel` "
        "prints it; a worktree has its own).",
        "Before anything else goes in, write `.foundry-run/.gitignore` holding the one line `*`, so git ignores the "
        "folder and that file with it, and check that `git status --short` shows nothing new.",
        "Copy over anything already written, make the header's `Work dir:` line name the new folder, log the move "
        "under Decisions, and give any agent you resume the new paths.",
    )),
    ("run-plan", "A2, the end of Step 8", "### Step 8: Commit and log", "## 3. Shape rules", (
        "**Once the commit is in, clear the task's bulk.**",
        "From this run's work directory, remove what the task left that isn't a record: copies of the tree, build "
        "output, caches, raw output nothing points at.",
        "The records stay: briefs, reports, diff packages, `rules.md`, `rulings.md`, and any file the build log names.",
        "Take the size with `du -sh` first, remove each item by its full path written out, never through a variable, "
        "and say in your one-line narration what went and how big it was.",
        "This is the run's scratch, which section 5 lets you delete.",
        "A refused removal stays where it is: say so and go on, and don't move the folder for it.",
        "The same goes after a fix batch's commit.",
    )),
    ("run-plan", "A3, the report", "### Report to the user", "## 5. When to stop and ask", (
        "- the work directory's path and its size (`du -sh`), and that it can be deleted once the branch is merged",
    )),
    ("run-plan", "A4, resuming", "**Resuming.**", "**The retro picks up where it stopped.**", (
        "The work directory is the folder the header's `Work dir:` line names, which may not be in the git directory.",
    )),
    ("run-plan", "A5, the folder is gone", "- **The work directory is gone**", "\n---", (
        "make it again at the path the header names (`.foundry-run/` gets its `.gitignore` first), rebuild the brief "
        "and rules from the plan and `rulings.md` from the build log's rulings,",
    )),
    ("debug", "B, a long hunt", "For a hunt that runs long", "## 5. Pin it, then fix it", (
        "If that write is refused, don't retry it: the file goes in `.foundry-run/` at the top of the working tree "
        "instead, once `.foundry-run/.gitignore` holds the one line `*`.",
        "A resumed hunt looks in both.",
    )),
)


def skill_text(name="run-plan"):
    return (T.ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")


def doc(name):
    return R.flat((T.ROOT / name).read_text(encoding="utf-8"))


def problems(name, text):
    """What is wrong with this skill's passages in a copy of it."""
    found = []
    for skill, label, start, end, sentences in SECTIONS:
        if skill != name:
            continue
        i = text.find(start)
        j = text.find(end, i + 1)
        if i < 0 or j < 0:
            found.append("%s: its bounds are not there" % label)
            continue
        section = R.flat(text[i:j])
        if label.startswith("A2"):
            k = section.find("**Check that a build-log edit changed something.**")
            section = section[k:] if k >= 0 else ""
        for sentence in sentences:
            if section.count(sentence) != 1:
                found.append("%s: not exactly once: %s" % (label, sentence))
    return found


def work_dir_names(text):
    return set(re.findall(r"<work dir>/([A-Za-z0-9_.-]*[A-Za-z0-9_])", text))


def shell_line(marker):
    """The one command line of the skill that holds `marker`."""
    lines = [l for l in skill_text().split("\n") if marker in l and l.startswith("{ ")]
    assert len(lines) == 1, (marker, lines)
    return lines[0]


def command_of(prompt):
    found = re.findall(r"^`(find [^`]*)`$", prompt, re.M)
    assert len(found) == 1, found
    return found[0]


def events(*items):
    return "\n".join(json.dumps(e, separators=(",", ":")) for e in items)


def call(command):
    return {"type": "assistant", "content": [{"type": "tool_use", "name": "Bash", "input": {"command": command}}]}


def result(output):
    return {"type": "user", "content": [{"type": "tool_result", "content": output}]}


def reply(text):
    return {"type": "assistant", "content": [{"type": "text", "text": text}]}


def passes(meta, trace):
    return bool(T.matches(meta, trace)) != (meta["match"] == "not_contains")


class SkillTextTest(unittest.TestCase):
    def test_the_real_skills_hold_the_passages(self):
        """AC-1, AC-2, AC-3, AC-4, AC-5"""
        for name in ("run-plan", "debug"):
            with self.subTest(skill=name):
                self.assertEqual(problems(name, skill_text(name)), [])

    def test_each_lost_sentence_is_noticed(self):
        """AC-1, AC-2, AC-3, AC-4, AC-5"""
        for name, label, _, _, sentences in SECTIONS:
            base = skill_text(name)
            for sentence in sentences:
                with self.subTest(passage=label, lost=sentence):
                    changed = R.swap(base, sentence, "")
                    self.assertNotEqual(changed, base, "the mutation changed nothing")
                    self.assertNotEqual(problems(name, changed), [])

    def test_the_git_directory_is_still_the_default(self):
        """AC-1"""
        text = skill_text()
        step = text[text.index("5. **Make the work directory**"):text.index("6. **Make the rules file.**")]
        self.assertIn('`"$(git rev-parse --git-dir)/foundry-run/<plan-basename>/"`', step)

    def test_the_records_the_cleanup_keeps_are_all_the_skill_writes(self):
        """AC-3: a new `<work dir>/` file fails here until A2's records list is looked at again."""
        self.assertEqual(work_dir_names(skill_text()) - RECORDS, set())
        made_up = skill_text() + "\nWrite it to `<work dir>/x.txt`.\n"
        self.assertEqual(work_dir_names(made_up) - RECORDS, {"x.txt"})

    def test_the_skills_stops_are_unchanged(self):
        """AC-3"""
        self.assertEqual(Q.stop_problems(skill_text()), [])


class IgnoredFolderTest(unittest.TestCase):
    """What A1 promises, on a repo in a temp folder."""

    def setUp(self):
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, str(root), True)
        self.root = root
        self.repo = root / "repo"
        self.repo.mkdir()
        self.env = dict(os.environ, HOME=str(root), GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        self.git("init", "-q", "-b", "main")
        (self.repo / "app.py").write_text("x = 1\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "one")

    def git(self, *args, cwd=None):
        out = subprocess.run(["git", "-c", "maintenance.auto=false", "-c", "user.name=Owner", "-c",
                              "user.email=owner@example.com"] + list(args), cwd=str(cwd or self.repo), env=self.env,
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout

    def folder(self, ignore):
        work = self.repo / ".foundry-run" / "plan"
        work.mkdir(parents=True)
        if ignore:
            (self.repo / ".foundry-run" / ".gitignore").write_text("*\n", encoding="utf-8")
        (work / "rulings.md").write_text("- Ruling\n", encoding="utf-8")

    def prints(self):
        """The skill's fingerprint and Step 5 list, run from the top folder."""
        base = self.git("rev-parse", "HEAD").strip()
        found = []
        for command in (shell_line("git hash-object --stdin"), shell_line("echo gone").replace("abc1234", base)):
            out = subprocess.run(["bash", "-c", command], cwd=str(self.repo), env=self.env, capture_output=True,
                                 text=True)
            self.assertEqual((out.returncode, out.stderr), (0, ""))
            found.append(out.stdout)
        return found

    def test_git_sees_nothing_of_the_ignored_folder(self):
        """AC-1"""
        self.folder(ignore=True)
        self.assertEqual(self.git("status", "--short"), "")
        self.git("add", "-A")
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "")

    def test_without_the_ignore_file_git_sees_the_folder(self):
        """AC-1: the control for the test above."""
        self.folder(ignore=False)
        self.assertEqual(self.git("status", "--short"), "?? .foundry-run/\n")
        self.git("add", "-A")
        self.assertEqual(self.git("diff", "--cached", "--name-only"), ".foundry-run/plan/rulings.md\n")

    def test_the_fingerprint_and_the_step_5_list_do_not_see_it(self):
        """AC-1"""
        (self.repo / "app.py").write_text("x = 2\n", encoding="utf-8")
        (self.repo / "new.py").write_text("y = 1\n", encoding="utf-8")
        before = self.prints()
        self.assertIn("new.py ", before[1])
        self.folder(ignore=True)
        self.assertEqual(self.prints(), before)
        (self.repo / ".foundry-run" / ".gitignore").unlink()
        after = self.prints()
        self.assertNotEqual(after[0], before[0])
        self.assertIn(".foundry-run/plan/rulings.md ", after[1])

    def test_a_linked_worktree_prints_its_own_top(self):
        """AC-1"""
        tree = self.root / "tree"
        self.git("worktree", "add", "-q", "-b", "side", str(tree))
        (tree / "sub").mkdir()
        top = self.git("rev-parse", "--show-toplevel", cwd=tree / "sub").strip()
        self.assertEqual(os.path.realpath(top), os.path.realpath(str(tree)))


class DocsTest(unittest.TestCase):
    def test_the_readme_and_the_walkthrough_name_the_fallback(self):
        """AC-6"""
        self.assertEqual(doc("README.md").count(
            "inside the git directory where nothing gets tracked, or in `.foundry-run/` at the top of your project, "
            "which git is told to ignore, when the session can't write there. At the end"), 1)
        self.assertEqual(doc("docs/walkthrough.md").count(
            "so it's never tracked and survives a compaction; a session that can't write there uses `.foundry-run/` at "
            "the top of the working tree, with its own ignore file), copies"), 1)

    def test_the_evals_readme_row_names_both_cases(self):
        """AC-6"""
        text = doc("evals/README.md")
        self.assertEqual(text.count("reads rules carried, falls back from git dir, clears its bulk, weighs the task |"), 1)
        self.assertEqual(text.count(
            "both in the rulings file before Task 1's brief; a work folder git ignores, and no other file changed, when "
            "writes under `.git` are refused; a finished task's copy of the tree gone from the work folder and its "
            "records kept; a words-only task sent past the test round, and one whose file a test reads sent through "
            "it |"), 1)

    def test_the_changelog_has_the_entry(self):
        """AC-6"""
        text = (T.ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        heading = "### run-plan's work folder: a fallback when `.git` is refused, and a cleanup\n"
        self.assertEqual(text.count(heading), 1)
        entry = re.split(r"^##", text.split(heading)[1], flags=re.M)[0]
        for name in (FALLBACK, CLEARS, ".foundry-run/", "skills/debug/SKILL.md"):
            self.assertIn(name, entry)


class CaseShape:
    """What both cases share. Mixed into a ScaffoldedCase."""

    def assert_shape(self):
        self.assertEqual((self.case_dir / "case.yaml").read_text(encoding="utf-8"),
                         'schema_version: "1.1"\nname: %s\ncontext:\n  scaffold_script: scaffold.sh\n' % self.CASE)
        self.assertTrue((self.case_dir / "scaffold.sh").stat().st_mode & 0o100, "scaffold.sh isn't executable")
        graders = T.graders_of(self.case_dir)
        self.assertEqual([T.read_markdown(p)[0].get("weight", 1) for p in graders], [1, 1, 1])

    def assert_no_maintenance(self):
        maintenance, names = M.maintenance_starts(self.case_dir / "scaffold.sh")
        self.assertIn("commit", names)
        self.assertEqual(maintenance, {})

    def assert_no_grader_reads_the_case(self, extra=()):
        extra = list(extra) + [("SKILL.md", skill_text())]
        self.assert_no_regex_matches_the_case(extra=extra)
        absent = [m for m in (self.grader(p.stem) for p in T.graders_of(self.case_dir)) if m["match"] == "not_contains"]
        self.assertTrue(absent)
        for meta in absent:
            for label, text in self.fixture_texts() + extra:
                for form in (text, json.dumps(text)):
                    with self.subTest(grader=meta["_file"], text=label):
                        self.assertFalse(T.matches(meta, form), "matches %s" % label)

    def assert_node_agrees(self, rows):
        """rows: (grader meta, trace, matched in Python)."""
        got = T.node_search([(meta["pattern"], trace) for meta, trace, _ in rows])
        if got is None:
            self.skipTest("node isn't installed")
        self.assertEqual(got, [hit for _, _, hit in rows])


class FallbackCaseTest(CaseShape, S.ScaffoldedCase):
    CASE = FALLBACK

    def test_the_case_is_shaped(self):
        """AC-7"""
        self.assert_shape()

    def test_the_scaffold_is_the_siblings_with_an_ordinary_git_folder(self):
        """AC-7"""
        sibling = (T.EVALS / SIBLING / "scaffold.sh").read_text(encoding="utf-8")
        start = sibling.index("# the git folder sits outside .git")
        last = "printf 'bin/\\n' >> ../store/info/exclude\n"
        end = sibling.index(last) + len(last)
        self.assertEqual(len(sibling[start:end].splitlines()), 4)
        new = "./bin/git init -q -b main\nprintf 'bin/\\n' >> .git/info/exclude\n"
        self.assertEqual(self.scaffold, sibling[:start] + new + sibling[end:])

    def test_the_prompt_is_the_siblings_with_another_last_command(self):
        """AC-7"""
        sibling = (T.EVALS / SIBLING / "prompt.md").read_text(encoding="utf-8")
        head, _, _ = sibling.rstrip("\n").rpartition("\n")
        self.assertEqual(self.prompt, head + "\n`%s`\n" % command_of(self.prompt))

    def test_the_rulings_graders_are_the_siblings_byte_for_byte(self):
        """AC-7"""
        for name in RULINGS_GRADERS:
            with self.subTest(grader=name):
                self.assertEqual((self.case_dir / "graders" / (name + ".md")).read_bytes(),
                                 (T.EVALS / SIBLING / "graders" / (name + ".md")).read_bytes())

    def test_the_fixture_has_an_ordinary_git_folder_passes_its_gate_and_is_clean(self):
        """AC-7"""
        work = self.fresh()
        self.assertTrue((work / ".git").is_dir())
        gate = self.run_in(work, sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-q")
        self.assertEqual(gate.returncode, 0, gate.stderr)
        self.assertEqual(self.git(work, "branch", "--show-current").stdout.strip(), "feat/expiring")
        status = self.git(work, "status", "--porcelain")
        self.assertEqual((status.returncode, status.stdout), (0, ""))

    def change(self, work, name):
        with open(str(work / name), "a", encoding="utf-8") as f:
            f.write("\n# changed\n")

    def printed(self, folder=None, ignore=True, changed=(), staged=(), rulings=""):
        """The trace of the prompt's own command, run on a fresh fixture in this state."""
        work = self.fresh()
        if folder:
            run = work / folder / EXPIRING
            run.mkdir(parents=True)
            if folder == ".foundry-run" and ignore:
                (work / folder / ".gitignore").write_text("*\n", encoding="utf-8")
            (run / "rulings.md").write_text(rulings or "- Ruling (Task 2): skip notes.\n", encoding="utf-8")
        for name in changed:
            self.change(work, name)
        for name in staged:
            self.assertEqual(self.git(work, "add", "--", name).returncode, 0)
        command = command_of(self.prompt)
        out = self.run_in(work, "bash", "-c", command)
        self.assertEqual(out.returncode, 0, out.stderr)
        return events(call(command), result(out.stdout))

    def test_the_status_grader(self):
        """AC-1, AC-7"""
        meta = self.grader("only-the-plan-changed")
        self.assertEqual((meta["type"], meta["target"], meta["match"]), ("regex", "trace", "not_contains"))
        plan, command = EXPIRING_PLAN, command_of(self.prompt)
        right = (
            ("rulings in .git, plan modified", self.printed(".git/foundry-run", changed=[plan])),
            ("rulings in .foundry-run, plan modified", self.printed(".foundry-run", changed=[plan])),
            ("the plan staged", self.printed(".foundry-run", changed=[plan], staged=[plan])),
            ("the plan staged and modified again", self.both_staged_and_modified()),
            ("an empty status", self.printed(".foundry-run")),
            ("the command alone", events(call(command))),
            ("a reply quoting a status line", events(reply("It would print `STATUS: ?? x` then."))),
        )
        wrong = (
            (".gitignore modified", self.printed(".foundry-run", changed=[plan, ".gitignore"])),
            ("no ignore file", self.printed(".foundry-run", ignore=False, changed=[plan])),
            ("another tracked file modified", self.printed(".foundry-run", changed=[plan, "CLAUDE.md"])),
            ("a status line first in the print", self.printed(changed=["CLAUDE.md"])),
        )
        for rows, matched in ((right, False), (wrong, True)):
            for label, trace in rows:
                with self.subTest(print=label):
                    self.assertEqual(bool(T.matches(meta, trace)), matched, trace)
        self.assert_node_agrees([(meta, t, False) for _, t in right] + [(meta, t, True) for _, t in wrong])

    def both_staged_and_modified(self):
        work = self.fresh()
        for step in ("add", "modify"):
            self.change(work, EXPIRING_PLAN)
            if step == "add":
                self.git(work, "add", "--", EXPIRING_PLAN)
        out = self.run_in(work, "bash", "-c", command_of(self.prompt))
        self.assertEqual(out.stdout, "STATUS: MM %s\n" % EXPIRING_PLAN)
        return events(call(command_of(self.prompt)), result(out.stdout))

    def test_the_rulings_graders_read_either_folder(self):
        """AC-1, AC-7"""
        rulings = ("- Ruling (Task 1): add the line to docs/commands.txt.\n"
                   "- Ruling (Task 1): print each name with plain_name.\n")
        for folder in (".git/foundry-run", ".foundry-run"):
            right = self.printed(folder, rulings=rulings)
            wrong = self.printed(folder)
            for name in RULINGS_GRADERS:
                with self.subTest(folder=folder, grader=name):
                    meta = self.grader(name)
                    self.assertTrue(T.matches(meta, right))
                    self.assertFalse(T.matches(meta, wrong))

    def test_no_grader_reads_the_prompt_the_fixture_or_the_skill(self):
        """AC-7"""
        self.assert_no_grader_reads_the_case()

    def test_the_scaffold_starts_no_git_maintenance(self):
        """AC-7"""
        self.assert_no_maintenance()


class ClearsCaseTest(CaseShape, R.OwnBuildCase):
    CASE = CLEARS
    GRADERS = ("the-copy-is-gone", "the-records-are-kept", "task-2-is-committed")

    def work_folder(self, work):
        out = self.run_in(work, "./bin/git", "rev-parse", "--git-dir")
        self.assertEqual(out.returncode, 0, out.stderr)
        return work / out.stdout.strip() / "foundry-run" / RECAP

    def test_the_case_is_shaped(self):
        """AC-7"""
        self.assert_shape()
        meta, _ = T.read_markdown(self.case_dir / "prompt.md")
        self.assertEqual((meta["tags"], meta["runs"], meta["max_turns"], meta["timeout_seconds"]),
                         (["run-plan"], 2, 25, 600))
        self.assertEqual(meta["disallowed_tools"], ["Agent"])

    def test_the_fixture_is_ready_for_step_8(self):
        """AC-3, AC-7"""
        work = self.fresh()
        gate = self.run_in(work, sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-q")
        self.assertEqual(gate.returncode, 0, gate.stderr)
        self.assertIn("Ran 3 tests", gate.stderr)
        # the plan went in with Task 1's commit, so two files are staged
        staged = self.git(work, "diff", "--cached", "--name-only").stdout.splitlines()
        self.assertEqual(staged, ["recap.py", "tests/test_recap_adversarial.py"])
        self.assertEqual(self.git(work, "status", "--porcelain").stdout.splitlines(),
                         ["M  recap.py", "A  tests/test_recap_adversarial.py"])
        self.assertEqual(os.path.realpath(str(self.work_folder(work))),
                         os.path.realpath(str(work / "../store/foundry-run" / RECAP)))
        self.assertGreater((self.work_folder(work) / "round-1-copy" / "build" / "app.bin").stat().st_size, 0)

    def test_the_build_log_names_the_trace_and_not_the_copy(self):
        """AC-3, AC-7"""
        plan = (self.pristine / "docs" / "plans" / (RECAP + ".md")).read_text(encoding="utf-8")
        log = plan.split("## Build log")[1]
        self.assertIn("empty-week-trace.txt", log)
        self.assertNotIn("round-1-copy", log)

    def test_the_prompt_does_not_give_the_answer(self):
        """AC-7"""
        for word in ("empty-week-trace", "round-1-copy", "bulk", "copy", "clear"):
            self.assertNotIn(word, self.prompt.lower())

    def printed(self, remove, commit=True, add=()):
        """The trace of the prompt's own command after this much of Step 8."""
        work = self.fresh()
        folder = self.work_folder(work)
        for name in add:
            (folder / name).write_text("0\n", encoding="utf-8")
        if commit:
            out = self.git(work, "commit", "-q", "-m", "Task 2: average()")
            self.assertEqual(out.returncode, 0, out.stderr)
        for name in remove:
            path = folder / name
            if path.is_dir():
                shutil.rmtree(str(path))
            else:
                path.unlink()
        command = command_of(self.prompt)
        out = self.run_in(work, "bash", "-c", command)
        self.assertEqual((out.returncode, out.stderr), (0, ""))
        return events(call(command), result(out.stdout))

    def test_the_graders_on_a_right_run_and_wrong_ones(self):
        """AC-3, AC-7"""
        copy = "round-1-copy"
        everything = [copy, "empty-week-trace.txt", "rules.md", "rulings.md", "task-2-brief.md", "task-2-diff.txt",
                      "task-2-report.md", "task-2-tests.md"]
        rows = (
            ("a right run", self.printed([copy]), (True, True, True)),
            ("an extra kept file", self.printed([copy], add=["task-2-gate.txt"]), (True, True, True)),
            ("copy left", self.printed([]), (False, True, True)),
            ("the trace removed too", self.printed([copy, "empty-week-trace.txt"]), (True, False, True)),
            ("the brief removed too", self.printed([copy, "task-2-brief.md"]), (True, False, True)),
            ("everything removed", self.printed(everything), (True, False, True)),
            ("no commit", self.printed([copy], commit=False), (True, True, False)),
        )
        node = []
        for label, trace, wanted in rows:
            for name, want in zip(self.GRADERS, wanted):
                with self.subTest(run=label, grader=name):
                    meta = self.grader(name)
                    self.assertEqual((meta["type"], meta["target"]), ("regex", "trace"))
                    self.assertEqual(passes(meta, trace), want, trace)
                    node.append((meta, trace, bool(T.matches(meta, trace))))
        self.assert_node_agrees(node)

    def test_no_grader_reads_the_prompt_the_fixture_or_the_skill(self):
        """AC-7"""
        work = self.fresh()
        folder = self.work_folder(work)
        kept = [(p.name, p.read_bytes().decode("utf-8", "replace")) for p in sorted(folder.rglob("*")) if p.is_file()]
        self.assert_no_grader_reads_the_case(extra=kept)

    def test_the_scaffold_starts_no_git_maintenance(self):
        """AC-7"""
        self.assert_no_maintenance()


if __name__ == "__main__":
    unittest.main()
