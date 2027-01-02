"""The copy half of skills/run-plan/scripts/foundry_run.py: copy, copy --bring and drop. Each
test runs the script in a scratch repo. A copy is where a tester writes tests beside the builder,
so most of these are refusals: what must not get into the copy, and what must not come back.

Standard library and git. No network.
"""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_foundry_run as core  # noqa: E402

NEW = "tests/test_new.py"

# Loads the helper, breaks one function of the standard library, and runs it.
DRIVER = """
import importlib.util, os, shutil, sys
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("helper", sys.argv[1])
helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)
what = sys.argv[2]
if what == "second write":
    real, calls = os.fchmod, []
    def fchmod(fd, mode):
        calls.append(fd)
        if len(calls) == 2:
            raise OSError("no room left")
        real(fd, mode)
    os.fchmod = fchmod
if what == "rmtree":
    def rmtree(path, *args, **kwargs):
        raise PermissionError(13, "Permission denied", path + "/stuck")
    shutil.rmtree = rmtree
sys.exit(helper.main(sys.argv[3:]))
"""


class Copy(core.Helper):
    """A scratch repo with a base recorded for Task 3, and the work folder outside it."""

    def setUp(self):
        super().setUp()
        self.commit(".gitignore", "*.log\nbuild/\n", "ignore")
        self.base()

    @property
    def copy(self):
        return self.work / "copies" / "task-3"

    @property
    def gitdir(self):
        return self.work / "copies" / "task-3.git"

    def put(self, root, name, text, mode=None):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        if mode is not None:
            path.chmod(mode)
        return path

    def committed(self, name, text="x\n"):
        """A committed file, with the base moved to it."""
        self.put(self.repo, name, text)
        self.git("add", "-f", name)
        self.git("commit", "-q", "-m", name)
        self.base()

    def linked(self, name, target):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(target, path)
        self.git("add", "-f", name)
        self.git("commit", "-q", "-m", name)
        self.base()

    def make(self, *files, **kw):
        return self.after_work(*(files or (NEW,)), **kw)

    def after_work(self, *files, code=0):
        """copy, with --work before the dashes: everything after them is a file."""
        done = core.helper(["copy", "3", "--work", str(self.work), "--", *files], self.repo, self.env)
        self.assertEqual(done.returncode, code, (done.stdout, done.stderr))
        return done

    def bring(self, **kw):
        return self.run_helper("copy", "3", "--bring", **kw)

    def drop(self, **kw):
        return self.run_helper("drop", "3", **kw)

    def in_copy(self, *args):
        done = subprocess.run(["git", "--git-dir", str(self.gitdir), "--work-tree", str(self.copy), *args],
                              cwd=self.copy, env=self.env, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def refused(self, *words, files=()):
        """copy exits 1, says these words and leaves nothing behind."""
        error = self.make(*files, code=1).stderr.decode()
        for word in words:
            self.assertIn(word, error)
        self.assertFalse(os.path.lexists(self.copy))
        self.assertFalse(os.path.lexists(self.gitdir))
        self.assertNotIn("copy", self.state()["tasks"]["3"])
        self.assertNotIn(("3", "test-copy"), self.events("open"))
        return error

    def driven(self, what, *args, code):
        done = subprocess.run([sys.executable, "-c", DRIVER, str(core.SCRIPT), what, *args, "--work", str(self.work)],
                              cwd=self.repo, env=self.env, capture_output=True, text=True)
        self.assertEqual(done.returncode, code, (done.stdout, done.stderr))
        return done


class CopyTest(Copy):
    """AC-2: copy makes a copy of what git lists, with a git of its own."""

    def test_the_copy_holds_the_listed_files_and_nothing_else(self):
        self.committed("bin/run", "#!/bin/sh\n")
        (self.repo / "bin" / "run").chmod(0o755)
        self.git("add", "bin/run")
        self.git("commit", "-q", "-m", "exec")
        self.committed("kept.log", "tracked and ignored\n")
        self.put(self.repo, "other.log", "ignored\n")
        self.put(self.repo, "build/out", "ignored\n")
        (self.repo / "plan.md").write_text(self.PLAN + "edited\n")
        done = self.make()
        self.assertEqual(done.stdout.decode(), f"copy: {self.copy} (5 files)\n")
        found = sorted(str(p.relative_to(self.copy)) for p in self.copy.rglob("*") if p.is_file())
        self.assertEqual(found, [".git", ".gitignore", "bin/run", "kept.log", "plan.md", "src.txt"])
        self.assertEqual((self.copy / "plan.md").read_text(), self.PLAN + "edited\n")
        self.assertTrue((self.copy / "bin" / "run").stat().st_mode & 0o100)
        self.assertFalse((self.copy / "src.txt").stat().st_mode & 0o111)
        self.assertTrue(self.gitdir.is_dir())

    def test_the_copy_has_its_own_git_with_a_tree_and_no_commit(self):
        head = self.git("rev-parse", "HEAD")
        self.make()
        made = self.state()["tasks"]["3"]["copy"]
        self.assertEqual((made["files"], made["brought"]), ([NEW], False))
        self.assertEqual(self.in_copy("write-tree").strip(), made["tree"])
        self.assertEqual(self.in_copy("ls-tree", "-r", "--name-only", made["tree"]).split(),
                         [".gitignore", "plan.md", "src.txt"])
        self.assertEqual(self.in_copy("rev-list", "--all"), "")
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.assertIn(("3", "test-copy"), self.events("open"))

    def test_both_trees_ignore_the_same_names(self):
        self.put(self.repo, ".git/info/exclude", "secret.*\n")
        self.make()
        self.assertEqual((self.gitdir / "info" / "exclude").read_text(), "secret.*\n")
        self.put(self.copy, "secret.txt", "x\n")
        self.assertEqual(self.in_copy("ls-files", "-o", "--exclude-standard"), "")

    def test_links_that_stay_inside_are_copied_as_links(self):
        self.linked("sub/near", "../src.txt")
        self.linked("far", "build/out")
        self.put(self.repo, "build/out", "ignored\n")
        self.make()
        self.assertEqual(os.readlink(self.copy / "sub" / "near"), "../src.txt")
        self.assertEqual(os.readlink(self.copy / "far"), "build/out")
        self.assertFalse((self.copy / "far").exists())

    def test_a_link_that_is_absolute_or_leaves_the_top_folder_is_refused(self):
        """Break B3."""
        outside = self.put(self.tmp, "outside.txt", "mine\n")
        self.put(self.repo, "build/x", "x\n")
        cases = {
            "absolute": str(outside),
            "absolute-inside": str(self.repo / "src.txt"),
            "outward": "../outside.txt",
            "round-trip": "../repo/src.txt",
            "dangling": "../nothing",
        }
        for name, target in cases.items():
            with self.subTest(link=name):
                self.linked(name, target)
                self.refused(name)
                self.git("rm", "-q", name)
                self.git("commit", "-q", "-m", "unlink")
                self.base()
        os.symlink(outside, self.repo / "build" / "away")
        self.linked("through", "build/away")
        self.refused("through")

    def test_work_folders_in_the_tree_that_git_does_not_list(self):
        self.put(self.repo, ".foundry-run/.gitignore", "*\n")
        for work in (self.repo / ".git" / "foundry-run" / "x", self.repo / ".foundry-run" / "x"):
            with self.subTest(work=work):
                self.work = work
                self.base()
                self.make()
                self.assertTrue((self.copy / "src.txt").is_file())
                self.assertEqual(self.git("status", "--porcelain"), "")
                self.put(self.copy, NEW, "new\n")
                self.bring()
                self.assertEqual((self.repo / NEW).read_text(), "new\n")
                (self.repo / NEW).unlink()

    def test_git_sees_nothing_of_the_copy(self):
        """Guard G1."""
        self.put(self.repo, ".foundry-run/.gitignore", "*\n")
        for work in (self.repo / ".git" / "foundry-run" / "x", self.repo / ".foundry-run" / "x"):
            with self.subTest(work=work):
                self.work = work
                self.base()

                def seen():
                    return (self.fingerprint(), self.git("status", "--porcelain", "--untracked-files=all"),
                            self.git("ls-files", "-s", "-v"))

                before = seen()
                self.make()
                self.assertEqual(seen(), before)
                self.put(self.copy, NEW, "new\n")
                self.assertEqual(seen(), before)


class CopyRefusalTest(Copy):
    """AC-2: copy exits 1, naming what it refuses, and leaves nothing behind."""

    def test_head_is_not_the_base(self):
        self.commit("later.txt", "x\n", "later")
        self.refused("HEAD")

    def test_no_base(self):
        done = core.helper(["copy", "4", "--work", str(self.work), "--", NEW], self.repo, self.env)
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertIn(b"base 4", done.stderr)

    def test_an_untracked_file(self):
        """Break B4."""
        self.put(self.repo, "stray.txt", "x\n")
        self.refused("stray.txt")
        self.refused("stray.txt", files=("stray.txt",))

    def test_a_staged_file(self):
        """Break B4."""
        self.put(self.repo, "stray.txt", "x\n")
        self.git("add", "stray.txt")
        self.refused("stray.txt")
        self.refused("stray.txt", files=("stray.txt",))

    def test_an_intent_to_add_file(self):
        """Break B4."""
        self.put(self.repo, "stray.txt", "x\n")
        self.git("add", "-N", "stray.txt")
        self.refused("stray.txt")

    def test_an_edited_a_deleted_and_a_mode_changed_file(self):
        self.put(self.repo, "src.txt", "edited\n")
        self.refused("src.txt")
        (self.repo / "src.txt").unlink()
        self.refused("src.txt")
        self.git("checkout", "src.txt")
        (self.repo / "src.txt").chmod(0o755)
        self.refused("src.txt")

    def test_a_work_folder_that_git_lists(self):
        self.work = self.repo / "work"
        self.work.mkdir()
        self.base()
        self.refused("work/state.json")

    def test_something_stands_where_the_copy_goes(self):
        (self.work / "copies").mkdir()
        for name in ("task-3", "task-3.git"):
            with self.subTest(name=name):
                path = self.work / "copies" / name
                os.symlink(self.tmp / "nowhere", path)
                self.assertIn("drop 3", self.make(code=1).stderr.decode())
                self.assertTrue(path.is_symlink())
                path.unlink()
        self.make()
        self.put(self.copy, NEW, "mine\n")
        self.assertIn("drop 3", self.make(code=1).stderr.decode())
        self.assertEqual((self.copy / NEW).read_text(), "mine\n")

    def test_copies_is_a_link(self):
        (self.tmp / "away").mkdir()
        os.symlink(self.tmp / "away", self.work / "copies")
        self.assertIn("link", self.make(code=1).stderr.decode())
        self.assertEqual(list((self.tmp / "away").iterdir()), [])

    def test_names_that_are_not_new_files_of_this_tree(self):
        (self.repo / "build").mkdir()
        (self.repo / "empty").mkdir()
        os.symlink(self.tmp, self.repo / "build" / "away")
        self.linked("in", "empty")
        cases = (str(self.repo / NEW), "", "./a.py", "a//b.py", "a/", "../a.py", "a/../b.py", ".git/hooks/x",
                 "sub/.GIT/x", "src.txt", "src.txt/a.py", "empty", "new.log", "build/new.py", "build/away/a.py",
                 "in/a.py")
        for name in cases:
            with self.subTest(name=name):
                self.refused(files=(NEW, name))

    def test_a_name_that_looks_like_pathspec_magic_is_a_name(self):
        self.make(":!a.py", "*.py")
        self.assertEqual(self.state()["tasks"]["3"]["copy"]["files"], [":!a.py", "*.py"])

    def test_a_name_in_the_work_folder(self):
        self.work = self.repo / ".git" / "w"
        self.base()
        self.refused("work folder", files=(".git/w/a.py",))
        self.put(self.repo, ".foundry-run/.gitignore", "*\n")
        self.work = self.repo / ".foundry-run"
        self.base()
        self.refused("work folder", files=(".foundry-run/a.py",))

    def test_a_name_given_twice_or_inside_another(self):
        self.refused("twice", files=(NEW, NEW))
        self.refused("a/b.py", files=("a", "a/b.py"))

    def test_a_listed_file_that_is_not_on_disk(self):
        self.git("update-index", "--skip-worktree", "src.txt")
        (self.repo / "src.txt").unlink()
        self.refused("src.txt", "not on disk")

    def test_a_submodule(self):
        head = self.git("rev-parse", "HEAD")
        (self.repo / "dep").mkdir()
        self.git("update-index", "--add", "--cacheinfo", "160000," + head + ",dep")
        self.git("commit", "-q", "-m", "dep")
        self.base()
        self.refused("dep", "submodule")

    def test_an_unmerged_entry(self):
        blob = self.git("hash-object", "-w", "src.txt")
        lines = "".join(f"100644 {blob} {stage}\tsrc.txt\n" for stage in (1, 2, 3))
        subprocess.run(["git", "update-index", "--index-info"], cwd=self.repo, env=self.env,
                       input=("0 " + "0" * 40 + "\tsrc.txt\n" + lines).encode(), check=True)
        self.refused("src.txt")

    def test_a_failure_part_way_removes_what_was_made(self):
        wrapper = self.tmp / "git"
        wrapper.write_text('#!/bin/sh\nfor a in "$@"; do [ "$a" = write-tree ] && exit 7; done\nexec git "$@"\n')
        wrapper.chmod(0o755)
        self.run_helper("base", "3", "--plan", "plan.md", "--git", str(wrapper))
        self.refused("write-tree")

    def test_every_git_call_on_the_copy_names_its_git_folder_and_tree(self):
        log = self.tmp / "calls"
        wrapper = self.tmp / "git"
        wrapper.write_text(f'#!/bin/sh\nprintf "%s|%s\\n" "$PWD" "$*" >> "{log}"\nexec git "$@"\n')
        wrapper.chmod(0o755)
        self.run_helper("base", "3", "--plan", "plan.md", "--git", str(wrapper))
        self.make()
        self.put(self.copy, NEW, "x\n")
        self.bring()
        calls = [line.split("|", 1)[1] for line in log.read_text().splitlines()
                 if line.startswith(str(self.copy) + "|")]
        self.assertGreaterEqual(len(calls), 5)
        for call in calls:
            self.assertTrue(call.startswith(f"--git-dir {self.gitdir} --work-tree {self.copy} "), call)


class PlanFilesTest(Copy):
    """A test file the plan gives a builder is not the tester's to have (R6)."""

    def planned(self, *tasks):
        """A committed plan with these task bodies, numbered from 3, and the base moved to it."""
        text = "# Plan\n\n" + "".join("### Task %d: T\n\n%s\n\n" % (n, body) for n, body in enumerate(tasks, 3))
        self.committed("plan.md", text)

    def refused_for(self, name, task, files=None):
        said = "copy: %s is named by the plan's Files (Task %d): pick a new name" % (name, task)
        self.refused(said, files=files or (name,))

    def test_a_name_on_the_tasks_own_files_line(self):
        self.planned("- **Files:** kiln/units.py, " + NEW)
        self.refused_for(NEW, 3)

    def test_a_name_on_another_tasks_files_line(self):
        self.planned("- **Files:** a.py", "- **Files:** " + NEW)
        self.refused_for(NEW, 4)

    def test_one_planned_name_among_new_ones_makes_nothing(self):
        self.planned("- **Files:** `%s`" % NEW)
        self.refused_for(NEW, 3, files=("tests/test_other.py", NEW))

    def test_the_ways_plans_write_a_name(self):
        for line in ("- **Files:** `kiln/units.py` (new); `%s` (new)", "- **Files:** `%s`(new)",
                     "**Files**: %s (new), a.py", "- Files: a.py; ./%s.", "- **Files:** `%s:1-20`",
                     "- **Files:** new `a.py`,\n  and `%s`", "- **Files:**\n  - `%s` (new)"):
            with self.subTest(line=line):
                self.planned(line % NEW)
                self.refused_for(NEW, 3)

    def test_a_plan_that_does_not_name_it_still_copies(self):
        self.planned("- **What to do:** write `{0}`.\n- **Files:** `x/{0}`; `{0}.bak`; `tests/test_new_edges.py`; "
                     "`test_new.py`\n- **Verify:** `python3 -m unittest {0}`\n\n```\n- **Files:** {0}\n```"
                     .format(NEW))
        self.make()
        self.assertTrue(self.copy.is_dir())

    # the shape of docs/plans/2026-11-25-agent-security-rules.md:83
    SECURITY_RULES = (
        "**Files:**\n\n- Bullets A, directly above `## What NOT to Do`: `agents/frontend.md`.\n"
        "- `agents/investigate.md`:\n  - Bullets A and C only.\n\n    Skip credential files too.\n\n"
        "    ```\n    <listing> | awk\n    ```\n\n    Count them under the skip reason.\n"
        "  - In `### Reading a Part`, the parenthetical changes.\n- `{0}`: in the PINS entry, add a word.\n"
        "- `README.md`:\n  - The web.")

    # the shape of docs/plans/2026-11-26-report-opening-and-builder-checks.md:56
    REPORT_OPENING = (
        "````\nnot a failed check.\n````\n\n**Files:**\n\n- `agents/architect.md`: the section goes before it.\n"
        "- `agents/implement.md`: the section.\n  - At the end of step 6: run the linter.\n"
        "- `{0}`: the row.\n\nThe builder doesn't write `tests/test_report.py`; the tester does.\n\n"
        "**Verify:** `grep -c x tests/test_verify.py` prints 1.")

    def test_a_list_after_a_blank_line_as_real_plans_write_it(self):
        for label, body in (("security rules", self.SECURITY_RULES), ("report opening", self.REPORT_OPENING)):
            with self.subTest(plan=label):
                self.planned(body.replace("{0}", NEW))
                self.refused_for(NEW, 3)

    def test_the_other_ways_a_files_list_follows_its_line(self):
        for body in ("**Files:**\n- `a.py`\n- `{0}`", "* **Files:**\n\n  * `{0}`", "* **Files:** `{0}`",
                     "- **Files:**\n\n- `a.py`\n\n- `{0}`\n- **Verify:** x",
                     "**Files:**\n\n1. `{0}` (new)", "- **Files:** `a.py`,\n`{0}`",
                     "**Files:**\n\n- `a.py`,\n`{0}`"):
            with self.subTest(body=body):
                self.planned(body.replace("{0}", NEW))
                self.refused_for(NEW, 3)

    def test_what_comes_after_the_files_list_is_not_part_of_it(self):
        for after in ("\n\nThe tester writes `{0}`.", "\n\n**Verify:** `{0}`", "\n- **What to do:** `{0}`",
                      "\n- Verify: `{0}`", "\n\n#### Notes\n\n- `{0}`",
                      "\n\n**Breaks and guards:**\n- `{0}`", "\n#### Notes\n- `{0}`"):
            with self.subTest(after=after):
                self.planned("**Files:**\n\n- `a.py`" + after.replace("{0}", NEW))
                self.make()
                self.drop()

    def test_with_no_plan_recorded_it_still_copies(self):
        self.planned("- **Files:** " + NEW)
        state = self.state()
        state["plan"] = None
        (self.work / "state.json").write_text(json.dumps(state))
        self.make()
        self.assertTrue(self.copy.is_dir())


class CopyCommandLineTest(Copy):
    """AC-2: bad usage exits 2."""

    def test_no_file_named(self):
        for dashes in ([], ["--"]):
            with self.subTest(dashes=dashes):
                done = core.helper(["copy", "3", "--work", str(self.work), *dashes], self.repo, self.env)
                self.assertEqual(done.returncode, 2, done.stderr)
                self.assertIn(b"after", done.stderr)
        self.assertFalse(self.copy.exists())

    def test_bring_takes_no_files(self):
        done = core.helper(["copy", "3", "--bring", "--work", str(self.work), "--", NEW], self.repo, self.env)
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertIn(b"--bring", done.stderr)

    def test_files_go_after_the_dashes_which_follow_work(self):
        done = core.helper(["copy", "3", "--work", str(self.work), "--", NEW, "--bring"], self.repo, self.env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.state()["tasks"]["3"]["copy"]["files"], [NEW, "--bring"])

    def test_git_variables_in_the_environment(self):
        plain = dict(self.env)
        for name, value in (("GIT_DIR", str(self.repo / ".git")), ("GIT_WORK_TREE", str(self.repo)),
                            ("GIT_INDEX_FILE", str(self.repo / ".git" / "index"))):
            for args in (["copy", "3", "--work", str(self.work), "--", NEW],
                         ["copy", "3", "--bring", "--work", str(self.work)]):
                with self.subTest(variable=name, args=args):
                    done = core.helper(args, self.repo, dict(plain, **{name: value}))
                    self.assertEqual(done.returncode, 2, done.stderr)
                    self.assertIn(name.encode(), done.stderr)
                    self.assertFalse(self.copy.exists())


class Made(Copy):
    """A copy for Task 3 that holds one named file, not written yet."""

    FILES = (NEW,)

    def setUp(self):
        super().setUp()
        self.committed("src/lib.py", "lib\n")
        self.make(*self.FILES)

    def unbrought(self, *words):
        """--bring exits 1, says these words and writes nothing."""
        before = self.git("status", "--porcelain", "--untracked-files=all")
        error = self.bring(code=1).stderr.decode()
        for word in words:
            self.assertIn(word, error)
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=all"), before)
        self.assertFalse(self.state()["tasks"]["3"]["copy"]["brought"])
        self.assertNotIn(("3", "test-copy"), self.events("close"))
        return error


class BringTest(Made):
    """AC-2: --bring brings the named files back, and only those."""

    FILES = (NEW, "a/b/deep.py", "run.sh")

    def write_all(self):
        self.put(self.copy, NEW, "one\n")
        self.put(self.copy, "a/b/deep.py", "two\n")
        self.put(self.copy, "run.sh", "three\n", mode=0o700)

    def test_untracked_staged_and_intent_to_add_files_come_back_unstaged(self):
        self.write_all()
        self.in_copy("add", NEW)
        self.in_copy("add", "-N", "a/b/deep.py")
        out = self.bring().stdout.decode()
        self.assertEqual(out, f"brought {NEW}\nbrought a/b/deep.py\nbrought run.sh\ncopy: brought 3 files, left 0\n")
        self.assertEqual((self.repo / NEW).read_text(), "one\n")
        self.assertEqual((self.repo / "a/b/deep.py").read_text(), "two\n")
        self.assertEqual((self.repo / NEW).stat().st_mode & 0o777, 0o644)
        self.assertEqual((self.repo / "run.sh").stat().st_mode & 0o777, 0o755)
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "")
        self.assertTrue(self.state()["tasks"]["3"]["copy"]["brought"])
        self.assertIn(("3", "test-copy"), self.events("close"))

    def test_the_builders_work_does_not_stop_it(self):
        self.write_all()
        self.put(self.repo, "src/lib.py", "edited by the builder\n")
        self.put(self.repo, "src/new.py", "new\n")
        self.bring()
        self.assertEqual((self.repo / "src/lib.py").read_text(), "edited by the builder\n")

    def test_other_new_files_are_left_and_ignored_ones_not_seen(self):
        self.write_all()
        self.put(self.copy, "helper.py", "x\n")
        self.put(self.copy, "staged.py", "x\n")
        self.in_copy("add", "staged.py")
        self.put(self.copy, "noise.log", "x\n")
        out = self.bring().stdout.decode()
        self.assertTrue(out.endswith("left helper.py\nleft staged.py\ncopy: brought 3 files, left 2\n"), out)
        self.assertNotIn("noise.log", out)
        self.assertFalse((self.repo / "helper.py").exists())
        self.assertFalse((self.repo / "staged.py").exists())

    def test_a_second_bring_and_a_bring_with_no_copy(self):
        self.write_all()
        self.bring()
        self.assertIn("already", self.bring(code=1).stderr.decode())
        self.drop()
        self.assertIn("no copy", self.bring(code=1).stderr.decode())

    def test_a_write_that_fails_part_way_names_both_and_removes_nothing(self):
        self.write_all()
        error = self.driven("second write", "copy", "3", "--bring", code=1).stderr
        self.assertIn(f"brought: {NEW}", error)
        self.assertIn("not brought: a/b/deep.py, run.sh", error)
        self.assertEqual((self.repo / NEW).read_text(), "one\n")
        self.assertFalse((self.repo / "run.sh").exists())
        self.assertFalse(self.state()["tasks"]["3"]["copy"]["brought"])


class BringRefusalTest(Made):
    """AC-2: --bring checks everything before the first write."""

    def setUp(self):
        super().setUp()
        self.put(self.copy, NEW, "a test\n")

    def source_cases(self):
        """Break B1: a source file differs in the copy, staged or not."""
        self.unbrought("src/lib.py")
        self.in_copy("add", "src/lib.py")
        self.unbrought("src/lib.py")

    def test_a_source_file_edited_in_the_copy(self):
        """Break B1."""
        self.put(self.copy, "src/lib.py", "broken\n")
        self.source_cases()

    def test_a_source_file_deleted_in_the_copy(self):
        """Break B1."""
        (self.copy / "src" / "lib.py").unlink()
        self.source_cases()

    def test_a_source_file_with_its_mode_changed(self):
        """Break B1."""
        (self.copy / "src" / "lib.py").chmod(0o755)
        self.source_cases()

    def test_a_source_file_turned_into_a_link(self):
        """Break B1."""
        (self.copy / "src" / "lib.py").unlink()
        os.symlink("../src.txt", self.copy / "src" / "lib.py")
        self.source_cases()

    def test_a_commit_in_the_copy_hides_nothing(self):
        """Break B1."""
        self.put(self.copy, "src/lib.py", "broken\n")
        self.in_copy("add", "-A")
        self.in_copy("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "hide")
        self.unbrought("src/lib.py")

    def test_a_named_file_that_is_not_there(self):
        (self.copy / NEW).unlink()
        self.unbrought(NEW)

    def test_a_named_file_that_git_ignores(self):
        self.put(self.gitdir, "info/exclude", "test_new.py\n")
        self.unbrought(NEW, "ignores")
        self.in_copy("add", "-f", NEW)
        self.unbrought(NEW, "ignores")

    def test_a_named_file_that_is_a_link_or_a_folder(self):
        (self.copy / NEW).unlink()
        os.symlink("../src.txt", self.copy / NEW)
        self.unbrought(NEW, "link")
        (self.copy / NEW).unlink()
        self.put(self.copy, NEW + "/inner.py", "x\n")
        self.unbrought(NEW, "folder")

    def test_a_named_file_reached_through_a_link(self):
        (self.copy / NEW).unlink()
        (self.copy / "tests").rmdir()
        self.put(self.tmp, "away/test_new.py", "outside\n")
        os.symlink(self.tmp / "away", self.copy / "tests")
        self.unbrought(NEW, "link")

    def test_the_builder_made_a_file_of_the_same_name(self):
        """Break B2."""
        self.put(self.repo, NEW, "the builder's\n")
        self.unbrought(NEW)
        self.git("add", NEW)
        self.unbrought(NEW)
        self.git("commit", "-q", "-m", "builder")
        self.unbrought(NEW)
        self.assertEqual((self.repo / NEW).read_text(), "the builder's\n")

    def test_the_name_is_taken_by_a_link_or_an_ignore(self):
        outside = self.put(self.tmp, "outside.py", "mine\n")
        (self.repo / "tests").mkdir()
        os.symlink(outside, self.repo / NEW)
        self.unbrought(NEW)
        (self.repo / NEW).unlink()
        os.symlink(self.tmp / "nowhere", self.repo / NEW)
        self.unbrought(NEW)
        (self.repo / NEW).unlink()
        self.put(self.repo, ".gitignore", "tests/\n")
        self.unbrought(NEW, "ignores")
        self.assertEqual(outside.read_text(), "mine\n")
        self.assertFalse((self.tmp / "nowhere").exists())

    def test_the_builder_made_its_folder_a_link_or_a_file(self):
        (self.tmp / "away").mkdir()
        os.symlink(self.tmp / "away", self.repo / "tests")
        self.unbrought(NEW, "link")
        self.assertEqual(list((self.tmp / "away").iterdir()), [])
        (self.repo / "tests").unlink()
        self.put(self.repo, "tests", "a file\n")
        self.unbrought(NEW)


class DropTest(Made):
    """AC-2: drop removes the copy, and never what a link points at."""

    def test_both_folders_and_the_state_entry_go(self):
        self.put(self.copy, NEW, "x\n")
        outside = self.put(self.tmp, "away/keep.txt", "keep\n")
        os.symlink(self.tmp / "away", self.copy / "way-out")
        out = self.drop().stdout.decode()
        self.assertEqual(out, f"not brought: {NEW}\ndrop: removed {self.copy}\n")
        self.assertFalse(self.copy.exists() or self.gitdir.exists())
        self.assertTrue(outside.exists())
        self.assertNotIn("copy", self.state()["tasks"]["3"])
        self.assertIn(("3", "test-copy"), self.events("close"))
        self.make()

    def test_nothing_is_not_brought_after_a_bring(self):
        self.put(self.copy, NEW, "x\n")
        self.bring()
        self.assertEqual(self.drop().stdout.decode(), f"drop: removed {self.copy}\n")
        self.assertEqual(self.events("close").count(("3", "test-copy")), 1)

    def test_no_copy(self):
        self.drop()
        self.assertIn("no copy", self.drop(code=1).stderr.decode())

    def test_a_half_made_copy_with_no_state_entry(self):
        self.drop()
        self.put(self.copy, "x", "x\n")
        self.assertEqual(self.drop().stdout.decode(), f"drop: removed {self.copy}\n")
        self.assertFalse(self.copy.exists())

    def test_a_copy_that_is_a_link_to_a_folder_outside(self):
        """Break B5."""
        self.drop()
        kept = self.put(self.tmp, "away/keep.txt", "keep\n")
        for path in (self.copy, self.gitdir):
            with self.subTest(path=path.name):
                os.symlink(self.tmp / "away", path)
                self.assertIn("link", self.drop(code=1).stderr.decode())
                self.assertTrue(path.is_symlink())
                self.assertTrue(kept.exists())
                path.unlink()

    def test_copies_that_is_a_link(self):
        os.rename(self.work / "copies", self.tmp / "moved")
        os.symlink(self.tmp / "moved", self.work / "copies")
        self.assertIn("link", self.drop(code=1).stderr.decode())
        self.assertTrue((self.tmp / "moved" / "task-3" / "src.txt").exists())

    def test_what_cannot_be_removed_is_named(self):
        done = self.driven("rmtree", "drop", "3", code=1)
        self.assertIn(str(self.copy / "stuck"), done.stderr)
        self.assertNotIn("drop: removed", done.stdout)
        self.assertIn("copy", self.state()["tasks"]["3"])


class RecorderTest(Made):
    """The step between copy and bring has its own column."""

    def test_test_copy_has_a_column_after_build(self):
        self.put(self.copy, NEW, "x\n")
        self.bring()
        self.commit("plan.md", self.PLAN + "\n## Build log\n", "log")
        head = self.out("times").split("\n")[0]
        self.assertIn("| build | test-copy | spec-check |", head)
        self.run_helper("stamp", "--open", "test-copy", "--task", "3")


if __name__ == "__main__":
    unittest.main()
