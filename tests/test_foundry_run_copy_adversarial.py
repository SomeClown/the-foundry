"""Adversarial cases for copy, copy --bring and drop in skills/run-plan/scripts/foundry_run.py.

Every expected value comes from Task 1's brief: the two tables of tree states ("State in the main
tree", "State in the copy"), the numbered refusals of copy N, and the paragraphs on drop and on
exit codes and last lines.

Standard library and git. No network.
"""
import os
import subprocess
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_foundry_run as core  # noqa: E402
import test_foundry_run_copy as built  # noqa: E402

NEW = built.NEW


def tree_of(folder):
    """Every file and link under a folder, with its bytes or target."""
    found = {}
    for path in sorted(folder.rglob("*")):
        if path.is_symlink():
            found[str(path.relative_to(folder))] = ("link", os.readlink(path))
        elif path.is_file():
            found[str(path.relative_to(folder))] = ("file", path.read_bytes())
    return found


class HiddenEditTest(built.Made):
    """Table "State in the copy": another file of the base edited, deleted or mode changed,
    staged or not, is refused and nothing is brought. That holds whatever the copy's own index
    or config says about the file."""

    def setUp(self):
        super().setUp()
        self.put(self.copy, NEW, "a test\n")

    def test_an_edit_hidden_by_assume_unchanged_is_still_refused(self):
        self.in_copy("update-index", "--assume-unchanged", "src/lib.py")
        self.put(self.copy, "src/lib.py", "broken\n")
        self.unbrought("src/lib.py")

    def test_an_edit_hidden_by_skip_worktree_is_still_refused(self):
        self.in_copy("update-index", "--skip-worktree", "src/lib.py")
        self.put(self.copy, "src/lib.py", "broken\n")
        self.unbrought("src/lib.py")

    def test_a_mode_change_hidden_by_core_filemode_is_still_refused(self):
        self.in_copy("config", "core.filemode", "false")
        (self.copy / "src" / "lib.py").chmod(0o755)
        self.unbrought("src/lib.py")


class CommitInTheCopyTest(built.Made):
    """"Measured against the tree, a commit made in the copy hides nothing." """

    def commit_all(self):
        self.in_copy("add", "-A")
        self.in_copy("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "c")

    def test_a_committed_named_file_is_brought_and_a_committed_extra_is_left(self):
        self.put(self.copy, NEW, "a test\n")
        self.put(self.copy, "extra.py", "x\n")
        self.commit_all()
        out = self.bring().stdout.decode()
        self.assertEqual(out, f"brought {NEW}\nleft extra.py\ncopy: brought 1 files, left 1\n")
        self.assertEqual((self.repo / NEW).read_text(), "a test\n")
        self.assertFalse((self.repo / "extra.py").exists())
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "")

    def test_a_committed_deletion_of_a_base_file_is_refused(self):
        self.put(self.copy, NEW, "a test\n")
        (self.copy / "src" / "lib.py").unlink()
        self.commit_all()
        self.unbrought("src/lib.py")


class LinkAndFolderTest(built.Made):
    """A named file that is a link, and base files swapped for links or folders."""

    def test_a_named_file_linked_to_a_main_tree_file_is_refused(self):
        (self.copy / "tests").mkdir(exist_ok=True)
        os.symlink(self.repo / "src.txt", self.copy / NEW)
        self.unbrought(NEW, "link")
        self.assertFalse(os.path.lexists(self.repo / NEW))
        self.assertEqual((self.repo / "src.txt").read_text(), "one\n")

    def test_a_base_folder_swapped_for_a_link_to_the_main_trees_is_refused(self):
        self.put(self.copy, NEW, "a test\n")
        (self.copy / "src" / "lib.py").unlink()
        (self.copy / "src").rmdir()
        os.symlink(self.repo / "src", self.copy / "src")
        self.unbrought("src/lib.py")

    def test_drop_leaves_the_main_tree_that_links_in_the_copy_point_at(self):
        os.symlink(self.repo, self.copy / "to-top")
        os.symlink(self.repo / "src.txt", self.copy / "to-file")
        os.symlink(self.repo / ".git", self.gitdir / "to-git")
        before = tree_of(self.repo)
        self.drop()
        self.assertEqual(tree_of(self.repo), before)
        self.assertFalse(os.path.lexists(self.copy) or os.path.lexists(self.gitdir))


class UntouchedBytesTest(built.Made):
    """A base file written again with the same bytes is not an edit."""

    def test_a_base_file_rewritten_with_the_same_bytes_does_not_stop_the_bring(self):
        self.put(self.copy, NEW, "a test\n")
        os.utime(self.copy / "src.txt", (1, 1))
        self.put(self.copy, "src/lib.py", "lib\n")
        os.utime(self.copy / "src" / "lib.py", (2, 2))
        self.bring()
        self.assertEqual((self.repo / NEW).read_text(), "a test\n")


class TakenNameTest(built.Made):
    """"A name that is now taken, by the builder, in any state ... refuses all": nothing is
    written, the other named files included, and nothing is overwritten."""

    FILES = ("a.py", "b.py", "c.py")

    def setUp(self):
        super().setUp()
        for name in self.FILES:
            self.put(self.copy, name, "tester " + name + "\n")

    def only_the_builders(self):
        self.unbrought("b.py")
        self.assertFalse(os.path.lexists(self.repo / "a.py"))
        self.assertFalse(os.path.lexists(self.repo / "c.py"))

    def test_the_last_but_one_name_taken_writes_none_of_the_others(self):
        self.put(self.repo, "b.py", "builder\n")
        self.only_the_builders()
        self.assertEqual((self.repo / "b.py").read_text(), "builder\n")

    def test_a_name_in_the_index_and_gone_from_disk_is_taken(self):
        self.put(self.repo, "b.py", "builder\n")
        self.git("add", "b.py")
        (self.repo / "b.py").unlink()
        self.only_the_builders()
        self.assertFalse(os.path.lexists(self.repo / "b.py"))

    def test_an_intent_to_add_name_is_taken(self):
        self.put(self.repo, "b.py", "builder\n")
        self.git("add", "-N", "b.py")
        self.only_the_builders()
        self.assertEqual((self.repo / "b.py").read_text(), "builder\n")

    def test_a_folder_at_the_name_is_taken(self):
        (self.repo / "b.py").mkdir()
        self.only_the_builders()

    def test_a_name_ignored_by_info_exclude_is_taken(self):
        self.put(self.repo, ".git/info/exclude", "b.py\n")
        self.only_the_builders()
        self.assertFalse(os.path.lexists(self.repo / "b.py"))


class OddNameTest(built.Made):
    """Refusal 5 allows any path from the top folder: these all go there and come back."""

    FILES = ("a b/c d.py", "-x.py", "--bring", ":(top)y.py", "*.py", "q[1]?.py", "ünï/日本.py",
             'quo"te\\slash.py', os.fsdecode(b"bad\xffbyte.py"), "line\nbreak.py")

    def test_every_odd_name_comes_back_with_its_own_bytes(self):
        for i, name in enumerate(self.FILES):
            self.put(self.copy, name, f"{i}\n")
        done = core.helper(["copy", "3", "--bring", "--work", str(self.work)], self.repo, self.env)
        self.assertEqual(done.returncode, 0, done.stderr)
        for i, name in enumerate(self.FILES):
            with self.subTest(name=name):
                self.assertEqual((self.repo / name).read_text(), f"{i}\n")
        self.assertTrue(done.stdout.endswith(b"\ncopy: brought 10 files, left 0\n"), done.stdout)
        self.assertIn(b"brought 'line\\nbreak.py'\n", done.stdout)


class OddBaseNameTest(built.Copy):
    """Table "State in the main tree": tracked, clean files are copied, whatever their names."""

    NAMES = ("a b.txt", "-dash.txt", ":colon.txt", "st*r.txt", "ü.txt", "line\nbreak.txt")

    def test_base_files_with_odd_names_are_copied_and_their_edits_refused(self):
        for name in self.NAMES:
            self.put(self.repo, name, "base\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "odd")
        self.base()
        self.make()
        for name in self.NAMES:
            with self.subTest(name=name):
                self.assertEqual((self.copy / name).read_text(), "base\n")
        self.put(self.copy, NEW, "t\n")
        for name in self.NAMES:
            self.put(self.copy, name, "edited\n")
        error = self.bring(code=1).stderr.decode()
        for name in self.NAMES[:-1]:
            self.assertIn(name, error)
        self.assertIn("line\\nbreak.txt", error)
        self.assertFalse(os.path.lexists(self.repo / NEW))


class MainTreeUntouchedTest(built.Copy):
    """copy, writes and git calls in the copy, and drop leave the main tree as it was."""

    def seen(self):
        return (self.fingerprint(),
                self.git("status", "--porcelain", "--untracked-files=all"),
                self.git("ls-files", "-s", "-v"),
                self.git("for-each-ref"),
                (self.repo / ".git" / "config").read_bytes())

    def test_through_copy_writes_and_drop_with_the_work_folder_in_both_places(self):
        self.put(self.repo, ".foundry-run/.gitignore", "*\n")
        for work in (self.repo / ".git" / "foundry-run" / "x", self.repo / ".foundry-run" / "x"):
            with self.subTest(work=work):
                self.work = work
                self.base()
                before = self.seen()
                self.make()
                self.assertEqual(self.seen(), before)
                self.put(self.copy, NEW, "new\n")
                self.put(self.copy, "src.txt", "edited\n")
                self.in_copy("add", "-A")
                self.in_copy("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "c")
                self.assertEqual(self.seen(), before)
                self.bring(code=1)
                self.assertEqual(self.seen(), before)
                self.drop()
                self.assertEqual(self.seen(), before)

    def test_a_linked_worktree_can_be_copied_brought_and_dropped(self):
        other = self.tmp / "linked"
        self.git("worktree", "add", "-q", "--detach", str(other))
        self.put(self.repo, ".git/info/exclude", "secret.*\n")
        self.repo = other
        self.base()
        before = (self.fingerprint(), self.git("status", "--porcelain", "--untracked-files=all"))
        self.make()
        self.assertEqual((self.gitdir / "info" / "exclude").read_text(), "secret.*\n")
        self.assertEqual((self.fingerprint(), self.git("status", "--porcelain", "--untracked-files=all")),
                         before)
        self.put(self.copy, NEW, "new\n")
        self.bring()
        self.assertEqual((other / NEW).read_text(), "new\n")
        self.drop()


class HalfMadeAndTwiceTest(built.Copy):
    """drop works after a half-made copy; two copy calls for one task make one copy."""

    def test_only_a_git_folder_blocks_copy_and_bring_until_drop(self):
        self.put(self.gitdir, "HEAD", "x\n")
        self.assertIn("drop 3", self.make(code=1).stderr.decode())
        self.assertIn("no copy", self.bring(code=1).stderr.decode())
        self.assertEqual(self.drop().stdout.decode(), f"drop: removed {self.copy}\n")
        self.assertFalse(os.path.lexists(self.gitdir))
        self.make()

    def test_a_plain_file_where_the_copy_goes_is_dropped(self):
        self.put(self.work, "copies/task-3", "x\n")
        self.drop()
        self.assertFalse(os.path.lexists(self.copy))

    def test_two_calls_at_once_make_one_whole_copy(self):
        args = [sys.executable, str(core.SCRIPT), "copy", "3", "--work", str(self.work), "--", NEW]
        for attempt in range(6):
            with self.subTest(attempt=attempt):
                calls = [subprocess.Popen(args, cwd=self.repo, env=self.env, stdout=subprocess.PIPE,
                                          stderr=subprocess.PIPE) for _ in range(2)]
                errors = [call.communicate(timeout=60)[1] for call in calls]
                self.assertEqual(sorted(call.returncode for call in calls), [0, 1], errors)
                self.assertEqual((self.copy / "src.txt").read_text(), "one\n")
                self.assertTrue((self.gitdir / "index").is_file())
                self.assertIn("copy", self.state()["tasks"]["3"])
                self.assertEqual(self.events("open").count(("3", "test-copy")), attempt + 1)
                self.drop()


class RecorderAndExitTest(built.Made):
    """The test-copy step from copy to bring or drop, its cell in the times table, and exit codes."""

    def steps(self):
        return [event for event in ("open", "close")
                for _ in range(self.events(event).count(("3", "test-copy")))]

    def row(self):
        lines = self.out("times").split("\n")
        head = [cell.strip() for cell in lines[0].split("|")]
        for line in lines[1:]:
            cells = [cell.strip() for cell in line.split("|")]
            if len(cells) > 1 and cells[1] in ("3", "Task 3"):
                return dict(zip(head, cells))
        self.fail("no row for Task 3: %r" % lines)

    def test_drop_without_a_bring_closes_the_step_once(self):
        self.assertEqual(self.steps(), ["open"])
        self.drop()
        self.assertEqual(self.steps(), ["open", "close"])

    def test_the_times_table_counts_from_copy_to_bring_in_the_test_copy_cell(self):
        """The open stamp is set 100 s back, so the cell is 100 plus the moment the test takes."""
        stamps = self.work / "stamps.tsv"
        lines = stamps.read_text().split("\n")
        for i, line in enumerate(lines):
            fields = line.split("\t")
            if fields[1:4] == ["3", "test-copy", "open"]:
                at = datetime.strptime(fields[0], "%Y-%m-%dT%H:%M:%S.%fZ") - timedelta(seconds=100)
                lines[i] = "\t".join([at.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"] + fields[1:])
        stamps.write_text("\n".join(lines))
        self.put(self.copy, NEW, "x\n")
        self.bring()
        # times reads the plan's build log.
        self.commit("plan.md", self.PLAN + "\n## Build log\n", "log")
        row = self.row()
        self.assertIn(int(row["test-copy"]), range(100, 131))
        self.assertEqual(row["build"], "0")

    def test_bad_usage_exits_2_and_writes_no_copy_and_drops_none(self):
        for args in (["drop"], ["drop", "x"], ["drop", "../3"], ["copy", "3/../.."], ["drop", "3", "--", "a"],
                     ["copy", "3", "--bring", "--"]):
            with self.subTest(args=args):
                done = core.helper([args[0], *args[1:2], "--work", str(self.work), *args[2:]],
                                   self.repo, self.env)
                self.assertEqual(done.returncode, 2, done.stderr)
                self.assertTrue((self.copy / "src.txt").is_file())

    def test_an_empty_git_variable_still_exits_2(self):
        env = dict(self.env, GIT_INDEX_FILE="")
        done = core.helper(["copy", "3", "--bring", "--work", str(self.work)], self.repo, env)
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertIn(b"GIT_INDEX_FILE", done.stderr)


if __name__ == "__main__":
    unittest.main()
