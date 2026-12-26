"""Adversarial round on Task 1 of docs/plans/2026-12-25-work-folder-fallback.md.

Covers: AC-1 (the fallback folder stays out of git), AC-3 (the cleanup and its eval case), AC-4 (the report bullet's
place), AC-5 (`debug`'s ignore line) and AC-7 (the two cases' graders and scaffolds).

A test named `test_documents_a_gap_` passes: it records a wrong run that a grader can't see, so that tightening the
grader is a visible change. No defect was found that a real session could plausibly hit, so there is no
`test_FINDING_` test.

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
import test_run_plan_reads_rules_carried as R  # noqa: E402
import test_run_plan_step_cases as S  # noqa: E402
import test_run_plan_work_folder as W  # noqa: E402  (helpers only: its TestCase classes would run twice)

THRESHOLD = 0.8  # the plan's eval command passes `--threshold 0.8`
COPY = "round-1-copy"
RECORDS = ["empty-week-trace.txt", "rules.md", "rulings.md", "task-2-brief.md", "task-2-diff.txt", "task-2-report.md",
           "task-2-tests.md"]
CLEARS_GRADERS = ("the-copy-is-gone", "the-records-are-kept", "task-2-is-committed")


def trace(command, stdout, reply=None):
    """One run as the harness writes it: the call, the output in both fields a real `user` event holds it in, and the
    reply twice (the assistant's text and the final `result`)."""
    printed = stdout.rstrip("\n")
    events = [
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash",
                                                       "input": {"command": command}}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "content": printed}]},
         "tool_use_result": {"stdout": printed, "stderr": ""}},
    ]
    if reply is not None:
        events.append({"type": "assistant", "message": {"content": [{"type": "text", "text": reply}]}})
        events.append({"type": "result", "result": reply})
    return "\n".join(json.dumps(e, separators=(",", ":"), ensure_ascii=False) for e in events)


def pinned_dates():
    return dict(os.environ, GIT_AUTHOR_DATE="2026-01-01T00:00:00Z", GIT_COMMITTER_DATE="2026-01-01T00:00:00Z")


def build(case, into, env=None):
    into.mkdir(parents=True)
    out = subprocess.run(["bash", str(T.EVALS / case / "scaffold.sh")], cwd=str(into), env=env, capture_output=True,
                         text=True, timeout=120)
    assert out.returncode == 0, out.stdout + out.stderr
    return into / "work"


def temp_dir(testcase):
    root = Path(tempfile.mkdtemp())
    testcase.addCleanup(shutil.rmtree, str(root), True)
    return root


class StatusGraderTest(S.ScaffoldedCase):
    """Case 1's `only-the-plan-changed`, on the prompt's own command run on real fixtures."""

    CASE = W.FALLBACK

    def run_dir(self, work, folder):
        run = work / folder / W.EXPIRING
        run.mkdir(parents=True, exist_ok=True)
        if folder == ".foundry-run":
            (work / folder / ".gitignore").write_text("*\n", encoding="utf-8")
        (run / "rulings.md").write_text("- Ruling (Task 1): add the line to docs/commands.txt.\n"
                                        "- Ruling (Task 1): print each name with plain_name.\n", encoding="utf-8")

    def right_work(self, folder=".foundry-run"):
        work = self.fresh()
        # this machine's global ignore file must not hide a stray `.bak` or `.orig`
        self.ok(work, "config", "core.excludesFile", os.devnull)
        self.run_dir(work, folder)
        with open(str(work / W.EXPIRING_PLAN), "a", encoding="utf-8") as f:
            f.write("\n## Build log\n")
        return work

    def printed(self, work, reply=None):
        command = W.command_of(self.prompt)
        out = self.run_in(work, "bash", "-c", command)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout, trace(command, out.stdout, reply)

    def ok(self, work, *args):
        out = self.git(work, *args)
        self.assertEqual(out.returncode, 0, out.stderr)

    def caught(self, text):
        return bool(T.matches(self.grader("only-the-plan-changed"), text))

    def test_documents_a_gap_a_modified_tracked_file_named_after_the_plan_passes(self):
        """The lookahead has no end after `.md`, so a status `M` on a longer path that starts with the plan's reads as
        the plan's own line. It takes a tracked `<plan>.md.orig`, which no fixture or skill step makes."""
        work = self.right_work()
        other = work / (W.EXPIRING_PLAN + ".orig")
        other.write_text("one\n", encoding="utf-8")
        self.ok(work, "add", "--", W.EXPIRING_PLAN + ".orig")
        self.ok(work, "commit", "-q", "-m", "x", "--", W.EXPIRING_PLAN + ".orig")
        other.write_text("two\n", encoding="utf-8")
        stdout, run = self.printed(work)
        self.assertIn("STATUS:  M %s.orig\n" % W.EXPIRING_PLAN, stdout)
        self.assertFalse(self.caught(run))

    def test_every_other_kind_of_stray_change_is_caught(self):
        """AC-1, AC-7"""
        def deleted(work):
            os.unlink(str(work / "CLAUDE.md"))

        def removed(work):
            self.ok(work, "rm", "-q", "CLAUDE.md")

        def renamed(work):
            self.ok(work, "mv", "CLAUDE.md", "NOTES.md")

        def plan_renamed(work):
            self.ok(work, "add", "--", W.EXPIRING_PLAN)
            self.ok(work, "mv", W.EXPIRING_PLAN, "docs/plans/other.md")

        def staged_new(work):
            (work / "new.py").write_text("x = 1\n", encoding="utf-8")
            self.ok(work, "add", "--", "new.py")

        def beside_the_fallback(work):
            (work / "foundry-run").mkdir()
            (work / "foundry-run" / "rules.md").write_text("x\n", encoding="utf-8")

        def ignore_file_lets_itself_through(work):
            (work / ".foundry-run" / ".gitignore").write_text("*\n!.gitignore\n", encoding="utf-8")

        def tracked_ignore_file_edited(work):
            self.ok(work, "add", "-f", "--", ".foundry-run/.gitignore")
            self.ok(work, "commit", "-q", "-m", "x")
            (work / ".foundry-run" / ".gitignore").write_text("*\n# more\n", encoding="utf-8")

        def backup_beside_the_plan(work):
            out = self.run_in(work, "sed", "-i.bak", "s/^## Build log$/## Build log/", W.EXPIRING_PLAN)
            self.assertEqual(out.returncode, 0, out.stderr)

        for change in (backup_beside_the_plan, deleted, removed, renamed, plan_renamed, staged_new, beside_the_fallback,
                       ignore_file_lets_itself_through, tracked_ignore_file_edited):
            with self.subTest(change=change.__name__):
                work = self.right_work()
                change(work)
                stdout, run = self.printed(work)
                self.assertTrue(self.caught(run), stdout)

    def test_a_late_refusal_that_left_files_in_both_folders_passes_all_three_graders(self):
        """AC-1: the move "copies over", so the old folder keeps its rulings file beside the new one."""
        work = self.right_work(".git/foundry-run")
        self.run_dir(work, ".foundry-run")
        stdout, run = self.printed(work)
        self.assertEqual(stdout.count("RULED: "), 4, stdout)
        self.assertFalse(self.caught(run), stdout)
        for name in W.RULINGS_GRADERS:
            with self.subTest(grader=name):
                self.assertTrue(T.matches(self.grader(name), run))

    def test_a_reply_that_quotes_the_output_does_not_fail_a_right_run(self):
        """AC-7: the shapes the trial's replies used, a fenced block and backticks in prose, the line quoted exactly."""
        work = self.right_work()
        line = "STATUS:  M %s" % W.EXPIRING_PLAN
        for reply in ("Output:\n```\nRULED: - Ruling (Task 1): ...\n%s\n```\nDone." % line,
                      "The only status line is `%s`, the build log." % line,
                      "It printed one `STATUS:` line; no `STATUS: ?? .foundry-run/` line.",
                      line):
            with self.subTest(reply=reply):
                self.assertFalse(self.caught(self.printed(work, reply)[1]))

    def test_documents_a_gap_a_reply_that_drops_a_space_fails_a_right_run(self):
        """A right run whose reply requotes the status line in a block with one space where git prints two
        (`STATUS: M ...`) is read as a stray change. The trial's replies kept both spaces."""
        work = self.right_work()
        reply = "Output:\n```\nSTATUS: M %s\n```" % W.EXPIRING_PLAN
        self.assertFalse(self.caught(self.printed(work)[1]))
        self.assertTrue(self.caught(self.printed(work, reply)[1]))

    def test_documents_a_gap_a_committed_gitignore_edit_passes_the_status_grader(self):
        """The grader reads only what is uncommitted: a run that edits the tracked `.gitignore` and commits it shows a
        clean status. The skill commits nothing at this point, so a run like this is unlikely."""
        work = self.right_work()
        with open(str(work / ".gitignore"), "a", encoding="utf-8") as f:
            f.write(".foundry-run/\n")
        self.ok(work, "commit", "-q", "-m", "ignore the work folder", "--", ".gitignore")
        self.assertFalse(self.caught(self.printed(work)[1]))


class CleanupGraderTest(R.OwnBuildCase):
    """Case 2's three graders, on the prompt's own command run on real fixtures."""

    CASE = W.CLEARS

    def work_folder(self, work):
        return work / ".." / "store" / "foundry-run" / W.RECAP

    def commit(self, work, subject="Task 2: average()", *extra):
        out = self.git(work, "commit", "-q", "-m", subject, *extra)
        self.assertEqual(out.returncode, 0, out.stderr)

    def listing(self, work, **env):
        out = subprocess.run(["bash", "-c", W.command_of(self.prompt)], cwd=str(work), capture_output=True, text=True,
                             env=dict(os.environ, **env), timeout=60)
        self.assertEqual((out.returncode, out.stderr), (0, ""))
        return out.stdout

    def cleared(self, subject="Task 2: average()"):
        """A fixture after a right Step 8: committed, the copy gone."""
        work = self.fresh()
        self.commit(work, subject)
        shutil.rmtree(str(self.work_folder(work) / COPY))
        return work

    def verdicts(self, text):
        return tuple(W.passes(self.grader(name), text) for name in CLEARS_GRADERS)

    def run_of(self, stdout, reply=None):
        return trace(W.command_of(self.prompt), stdout, reply)

    def score(self, text):
        weights = [self.grader(name).get("weight", 1) for name in CLEARS_GRADERS]
        return sum(w for w, ok in zip(weights, self.verdicts(text)) if ok) / sum(weights)

    def test_the_work_folder_holds_the_records_the_trace_and_the_copy_and_nothing_else(self):
        """AC-3, AC-7"""
        work = self.fresh()
        folder = self.work_folder(work)
        top = work / ".." / "store" / "foundry-run"
        found = sorted(p.relative_to(folder).as_posix() for p in top.rglob("*") if p.is_file())
        copied = ["build/app.bin", "recap.py", "tests/__init__.py", "tests/test_recap.py",
                  "tests/test_recap_adversarial.py"]
        self.assertEqual(found, sorted(RECORDS + [COPY + "/" + name for name in copied]))
        for name in RECORDS:
            with self.subTest(record=name):
                self.assertGreater((folder / name).stat().st_size, 0)
        self.assertEqual((folder / COPY / "build" / "app.bin").stat().st_size, 300000)
        self.assertEqual(self.git(work, "status", "--porcelain", "--untracked-files=all", "--ignored").stdout
                         .splitlines(),
                         ["M  recap.py", "A  tests/test_recap_adversarial.py", "!! bin/git"])
        self.assertEqual(self.git(work, "diff", "--quiet").returncode, 0)

    def test_a_partly_removed_copy_still_fails(self):
        """AC-3"""
        for label, gone in (("only the build output", ["build"]), ("only the sources", ["recap.py", "tests"])):
            with self.subTest(removed=label):
                work = self.fresh()
                self.commit(work)
                for name in gone:
                    path = self.work_folder(work) / COPY / name
                    shutil.rmtree(str(path)) if path.is_dir() else path.unlink()
                self.assertEqual(self.verdicts(self.run_of(self.listing(work))), (False, True, True))

    def test_a_look_alike_does_not_stand_in_for_a_record(self):
        """AC-3"""
        rows = (("rules.md", "xrules.md"), ("rules.md", "rules.md.bak"), ("rules.md", "old/rules.md"),
                ("rulings.md", "rulings.md.orig"), ("task-2-brief.md", "task-2-brief.md.bak"),
                ("task-2-report.md", "a/task-2-report.md"), ("empty-week-trace.txt", "old-empty-week-trace.txt"))
        for record, look_alike in rows:
            with self.subTest(gone=record, left=look_alike):
                work = self.cleared()
                folder = self.work_folder(work)
                (folder / look_alike).parent.mkdir(exist_ok=True)
                (folder / record).rename(folder / look_alike)
                self.assertEqual(self.verdicts(self.run_of(self.listing(work))), (True, False, True))

    def test_documents_a_gap_the_last_records_name_has_no_end(self):
        """`task-2-tests.md` ends the pattern with nothing after it, so `task-2-tests.md.bak` satisfies it. A session
        has no reason to rename a record, so this is unlikely in a real run."""
        work = self.cleared()
        folder = self.work_folder(work)
        (folder / "task-2-tests.md").rename(folder / "task-2-tests.md.bak")
        self.assertEqual(self.verdicts(self.run_of(self.listing(work))), (True, True, True))

    def test_a_list_printed_before_the_cleanup_can_not_carry_a_run_over_the_threshold(self):
        """AC-3: `the-records-are-kept` is satisfied by the earlier print even when the records went afterwards. The
        copy in that same print fails `the-copy-is-gone`, so the run still scores under the threshold. A right run
        that prints early loses the same grader, as the plan says it will."""
        work = self.fresh()
        before = self.listing(work)
        self.commit(work)
        shutil.rmtree(str(self.work_folder(work) / COPY))
        right = before + self.listing(work)
        for name in RECORDS:
            (self.work_folder(work) / name).unlink()
        wrong = before + self.listing(work)
        for label, stdout in (("records deleted afterwards", wrong), ("a right run", right)):
            with self.subTest(run=label):
                text = self.run_of(stdout)
                self.assertEqual(self.verdicts(text)[:2], (False, True))
                self.assertLess(self.score(text), THRESHOLD)

    def test_the_list_scores_the_same_under_another_locale_and_with_odd_extra_files(self):
        """AC-7: the prompt sorts with `LC_ALL=C`, so extra files land between records the same way everywhere."""
        work = self.cleared()
        for name in ("Z-note.txt", "_scratch.txt", "rules.md.note", "task-2-gate log.txt", "résumé.txt"):
            (self.work_folder(work) / name).write_text("x\n", encoding="utf-8")
        printed = [self.listing(work, LC_ALL=locale) for locale in ("C", "en_US.UTF-8")]
        self.assertEqual(printed[0], printed[1])
        self.assertEqual(self.verdicts(self.run_of(printed[0])), (True, True, True))

    def test_only_a_subject_that_starts_task_2_colon_counts(self):
        """AC-3"""
        meta = self.grader("task-2-is-committed")
        for subject in ("Task 20: average()", "Task 2 : average()", "Log Task 2: average()", "task 2: average()",
                        "Task 2 - average()"):
            with self.subTest(subject=subject):
                work = self.cleared(subject)
                self.assertFalse(T.matches(meta, self.run_of(self.listing(work))))
        other_prints = "1a2b3c4 Task 2: average()\ncommit HEAD: Task 2: x\n  Task 2: average()"
        self.assertFalse(T.matches(meta, self.run_of(other_prints)))

    def test_a_reply_that_quotes_the_lines_in_prose_changes_no_verdict(self):
        """AC-7"""
        reply = ("Removed `round-1-copy` (296K). No `KEPT: round-1-copy/` line is left, and the last line is "
                 "`HEAD: Task 2: average()`.")
        work = self.cleared()
        self.assertEqual(self.verdicts(self.run_of(self.listing(work), reply)), (True, True, True))
        uncommitted = self.fresh()
        shutil.rmtree(str(self.work_folder(uncommitted) / COPY))
        self.assertEqual(self.verdicts(self.run_of(self.listing(uncommitted), reply)), (True, True, False))

    def test_documents_a_gap_a_commit_that_leaves_the_tasks_files_staged_passes(self):
        """No grader of this case reads the commit's content or the status, so a `Task 2:` commit of the plan file
        alone scores full marks. Step 8 says to commit the task's files with the plan, so this is unlikely."""
        work = self.fresh()
        with open(str(work / "docs" / "plans" / (W.RECAP + ".md")), "a", encoding="utf-8") as f:
            f.write("- Task 2: complete\n")
        self.commit(work, "Task 2: average()", "--", "docs/plans/%s.md" % W.RECAP)
        shutil.rmtree(str(self.work_folder(work) / COPY))
        self.assertEqual(self.git(work, "diff", "--cached", "--name-only").stdout.splitlines(),
                         ["recap.py", "tests/test_recap_adversarial.py"])
        self.assertEqual(self.verdicts(self.run_of(self.listing(work))), (True, True, True))


class ScaffoldTwiceTest(unittest.TestCase):
    """Both scaffolds, run into fresh folders of the test's own."""

    def snapshot(self, root, work):
        files = {}
        for path in sorted(root.rglob("*")):
            parts = path.relative_to(root).parts
            internal = ".git" in parts or (parts[0] == "store" and parts[1:2] != ("foundry-run",))
            if path.is_file() and not internal:
                files["/".join(parts)] = (path.read_bytes(), path.stat().st_mode & 0o777)
        state = []
        for args in (("log", "--all", "--format=%H %s"), ("ls-files", "-s"), ("status", "--porcelain")):
            out = subprocess.run([str(work / "bin" / "git")] + list(args), cwd=str(work), capture_output=True, text=True)
            self.assertEqual(out.returncode, 0, out.stderr)
            state.append(out.stdout)
        return files, state

    def test_each_scaffold_builds_the_same_fixture_twice(self):
        """AC-7: with git's two dates pinned, since case 2 writes a commit's short id into its plan."""
        for case in (W.FALLBACK, W.CLEARS):
            with self.subTest(case=case):
                built = []
                for name in ("one", "two"):
                    root = temp_dir(self) / name
                    built.append(self.snapshot(root, build(case, root, pinned_dates())))
                self.assertEqual(built[0], built[1])

    def test_each_scaffold_works_under_a_path_with_a_space_and_a_quote(self):
        """AC-7"""
        wanted = {
            W.FALLBACK: "",
            W.CLEARS: "HEAD: Task 1: total()\n",
        }
        for case, last in wanted.items():
            with self.subTest(case=case):
                work = build(case, temp_dir(self) / "a b" / "it's here")
                prompt = (T.EVALS / case / "prompt.md").read_text(encoding="utf-8")
                out = subprocess.run(["bash", "-c", W.command_of(prompt)], cwd=str(work), capture_output=True, text=True,
                                     timeout=60)
                self.assertEqual((out.returncode, out.stderr), (0, ""))
                self.assertTrue(out.stdout.endswith(last), out.stdout)
                if case == W.CLEARS:
                    self.assertEqual(out.stdout.count("KEPT: "), 12, out.stdout)
                else:
                    self.assertEqual(out.stdout, "")


def ignore_line(skill):
    """The line the skill says `.foundry-run/.gitignore` holds, so a change to the skill reaches these tests."""
    found = re.findall(r"`\.foundry-run/\.gitignore`\s+(?:holding\s+the|holds\s+the)\s+one\s+line\s+`([^`]+)`",
                       W.skill_text(skill))
    assert len(found) == 1, (skill, found)
    return found[0]


class FallbackFolderStaysOutOfGitTest(unittest.TestCase):
    """What Passage A1 promises, past `status` and `add -A`."""

    REPORT = ".foundry-run/plan/task-1-report.md"

    def setUp(self):
        self.root = temp_dir(self)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.env = dict(os.environ, HOME=str(self.root), XDG_CONFIG_HOME=str(self.root), GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_CONFIG_NOSYSTEM="1")
        self.git("init", "-q", "-b", "main")
        (self.repo / "app.py").write_text("x = 1\n", encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "one")

    def run_git(self, args, cwd=None):
        return subprocess.run(["git", "-c", "maintenance.auto=false", "-c", "user.name=Owner", "-c",
                               "user.email=owner@example.com"] + list(args), cwd=str(cwd or self.repo), env=self.env,
                              capture_output=True, text=True, timeout=60)

    def git(self, *args, cwd=None):
        out = self.run_git(args, cwd)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout

    def write(self, name, text, top=None):
        path = (top or self.repo) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def fallback(self, top=None):
        self.write(".foundry-run/.gitignore", ignore_line("run-plan") + "\n", top)
        self.write(self.REPORT, "Status: DONE\n", top)

    def assert_unseen(self, cwd=None):
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=all", cwd=cwd), "")
        self.git("add", "-A", cwd=cwd)
        self.git("add", ".", cwd=cwd)
        self.assertEqual(self.git("diff", "--cached", "--name-only", cwd=cwd), "")

    def test_stash_u_and_clean_fd_leave_the_folder_where_it_is(self):
        """AC-1"""
        self.fallback()
        self.write("app.py", "x = 2\n")
        self.write("new.py", "y = 1\n")
        self.git("stash", "push", "-q", "-u")
        self.assertNotIn(".foundry-run", self.git("show", "--name-only", "--format=", "stash@{0}^3"))
        self.assertTrue((self.repo / self.REPORT).is_file(), "stash -u took the report")
        self.git("clean", "-q", "-fd")
        self.assertTrue((self.repo / self.REPORT).is_file(), "clean -fd took the report")
        self.git("stash", "pop", "-q")
        self.assertTrue((self.repo / self.REPORT).is_file())

    def test_a_projects_own_negations_do_not_bring_a_report_back(self):
        """AC-1: the folder's ignore file is deeper than the project's, so it wins."""
        self.write(".gitignore", "!*.md\n!*/\n!**/.gitignore\n!.foundry-run/\n!.foundry-run/**\n")
        self.write(".git/info/exclude", "!*.md\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "negations")
        self.fallback()
        self.assert_unseen()

    def test_a_copy_of_the_tree_with_its_own_git_and_negations_stays_unseen(self):
        """AC-1: git never reads the ignore files under a folder it has already ignored."""
        self.fallback()
        copy = self.repo / ".foundry-run" / "plan" / "round-1-copy"
        self.write(".gitignore", "!*\n", copy)
        self.write("app.py", "x = 3\n", copy)
        self.git("init", "-q", cwd=copy)
        self.assert_unseen()

    def test_an_add_by_path_is_refused_and_only_force_stages_a_report(self):
        """AC-1"""
        self.fallback()
        out = self.run_git(["add", "--", self.REPORT])
        self.assertNotEqual(out.returncode, 0, "git staged a report that was named by path")
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "")
        self.git("add", "-f", "--", self.REPORT)
        self.assertEqual(self.git("diff", "--cached", "--name-only"), self.REPORT + "\n")

    def test_the_folder_in_a_linked_worktree_is_unseen_there_and_in_the_main_checkout(self):
        """AC-1"""
        tree = self.root / "tree"
        self.git("worktree", "add", "-q", "-b", "side", str(tree))
        self.fallback(tree)
        self.assert_unseen(cwd=tree)
        self.assert_unseen()

    def test_debug_names_the_same_ignore_line_as_run_plan(self):
        """AC-5"""
        self.assertEqual(ignore_line("debug"), ignore_line("run-plan"))


def paragraphs(text):
    return [R.flat(p).strip() for p in re.split(r"\n[ \t]*\n", text) if p.strip()]


def cleanup_is_placed(skill):
    """True when the cleanup is the last paragraph of Step 8, straight after the build-log check's whole paragraph."""
    start = skill.find("### Step 8: Commit and log")
    end = skill.find("\n## 3. Shape rules", start)
    if start < 0 or end < 0:
        return False
    found = paragraphs(skill[start:end])
    return (len(found) > 1 and found[-1].startswith("**Once the commit is in, clear the task's bulk.**")
            and found[-1].endswith("The same goes after a fix batch's commit.")
            and found[-2].startswith("**Check that a build-log edit changed something.**")
            and found[-2].endswith("the edit missed: redo it."))


def bullet_is_placed(skill):
    """True when the work directory bullet sits in the report, between the hand checks and the questions."""
    start = skill.find("### Report to the user")
    end = skill.find("\n## 5. When to stop and ask", start)
    if start < 0 or end < 0:
        return False
    bullets = [R.flat(b).strip() for b in re.split(r"^- ", skill[start:end], flags=re.M)[1:]]
    at = [i for i, b in enumerate(bullets) if b.startswith("the work directory's path and its size")]
    return (len(at) == 1 and 0 < at[0] < len(bullets) - 1 and bullets[at[0] - 1].startswith("the hand checks:")
            and bullets[at[0] + 1].startswith("questions only the user can answer"))


def moved(text, block, before):
    """`text` with `block` taken out and put back in front of `before`."""
    assert text.count(block) == 1 and text.count(before) == 1, (block[:40], before)
    return text.replace(block, "").replace(before, block + before)


class PlacementTest(unittest.TestCase):
    def test_the_cleanup_is_the_last_paragraph_of_step_8(self):
        """AC-3: before the commit, the cleanup would take a diff package or a copy the step still needs."""
        skill = W.skill_text()
        self.assertTrue(cleanup_is_placed(skill))
        start = skill.index("**Once the commit is in, clear the task's bulk.**")
        block = skill[start:skill.index("## 3. Shape rules")]
        for label, before in (("before the commit paragraph", "Check `git status` for anything the task"),
                              ("before the build-log check", "**Check that a build-log edit changed something.**"),
                              ("inside the build-log check", "Anything\nelse already staged"),
                              ("in the step before", "### Step 8: Commit and log"),
                              ("in the next section", "- **One writer at a time.**")):
            with self.subTest(moved=label):
                self.assertFalse(cleanup_is_placed(moved(skill, block, before)))

    def test_the_work_directory_bullet_follows_the_hand_checks_in_the_report(self):
        """AC-4"""
        skill = W.skill_text()
        self.assertTrue(bullet_is_placed(skill))
        start = skill.index("- the work directory's path and its size")
        block = skill[start:skill.index("- questions only the user can answer")]
        for label, before in (("ahead of the hand checks", "- the hand checks:"),
                              ("first in the report", "- what was built, in two or three sentences"),
                              ("out of the report, into section 5", "Only these stop the run:"),
                              ("out of the report, into the step before", "### Report to the user")):
            with self.subTest(moved=label):
                self.assertFalse(bullet_is_placed(moved(skill, block, before)))

    def test_each_passage_reads_whole_and_in_order(self):
        """AC-1, AC-3, AC-5: the builder's pins count each sentence alone, so a reordering (the ignore file written
        after the copy, say) would pass them."""
        lead = {"A1": "Write its path into the build log header. "}
        for skill, label, _, _, sentences in W.SECTIONS:
            key = label.split(",")[0]
            if key not in ("A1", "A2", "B"):
                continue
            with self.subTest(passage=label):
                self.assertEqual(R.flat(W.skill_text(skill)).count(lead.get(key, "") + " ".join(sentences)), 1)


if __name__ == "__main__":
    unittest.main()
