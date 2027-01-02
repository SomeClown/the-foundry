"""skills/run-plan/scripts/foundry_run.py, run as the session runs it, in scratch repos.

The two brief classes put the brief command's own fixtures through the helper, and compare it
with the shell block in run-plan's step 2. The gate's tests count runs with a command that
appends a line to a file outside the repo. Standard library, git and a shell. No network.
"""
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_task_brief  # noqa: E402
import test_task_brief_adversarial as adversarial  # noqa: E402
from test_run_plan_commands import Repo  # noqa: E402

SCRIPT = ROOT / "skills" / "run-plan" / "scripts" / "foundry_run.py"
SKILL = ROOT / "skills" / "run-plan" / "SKILL.md"
HEADER = "at\ttask\tstep\tevent\tseconds\tdetail"


def scratch_env(home):
    return {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(home),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_SYSTEM": os.devnull,
    }


def helper(args, cwd, env):
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=cwd, env=env, capture_output=True)


def scratch_repo():
    """A repo for the brief calls to run in. Returns (temp dir, env)."""
    tmp = Path(tempfile.mkdtemp(prefix="foundry-run-brief-")).resolve()
    env = scratch_env(tmp)
    subprocess.run(["git", "init", "-q", str(tmp / "repo")], env=env, check=True, capture_output=True)
    return tmp, env


class InScratchRepo:
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.scratch, cls.scratch_env = scratch_repo()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.scratch, ignore_errors=True)
        super().tearDownClass()

    def brief(self, plan, n, outdir, cwd=None, env=None):
        args = ["brief", str(n), "--plan", str(plan), "--work", str(outdir)]
        return helper(args, cwd or self.scratch / "repo", env or self.scratch_env)


class BriefTest(InScratchRepo, test_task_brief.TaskBriefTest):
    """AC-2: brief gives the shell block's bytes on the brief command's fixtures."""

    def run_command(self, plan, n, outdir, shell="bash"):
        proc = self.brief(plan, n, outdir)
        brief = Path(outdir) / f"task-{n}-brief.md"
        text = brief.read_text() if brief.exists() else None
        return proc.returncode, text, proc.stdout.decode(), proc.stderr.decode()

    @unittest.skip("the shell block only")
    def test_command_is_the_one_bash_block_in_step_2(self):
        """Nothing to run through the helper."""

    @unittest.skip("the shell block only")
    def test_same_brief_under_zsh(self):
        """Nothing to run through the helper."""


SHELL_ONLY = (
    "test_posix_sh", "test_dash", "test_zsh_missing_task_fails", "test_zsh_path_with_spaces_and_crlf",
    "test_zsh_interactive_style_options_off", "test_set_u_and_errexit_shells",
    "test_unset_out_stops_with_a_message_and_writes_nothing",
)


class AdversarialHelperBriefTest(InScratchRepo, adversarial.AdversarialBriefTest):
    """AC-2: each adversarial fixture goes through the helper and the shell block, and both agree."""

    def setUp(self):
        shell_run = adversarial.run

        def both(plan_bytes, n, plan_name="plan.md", out_parts=("out",)):
            code, data, out, _, outdir = shell_run(plan_bytes, n, plan_name=plan_name, out_parts=out_parts)
            with tempfile.TemporaryDirectory() as tmp:
                plan = Path(tmp) / plan_name
                plan.write_bytes(plan_bytes)
                mine = Path(tmp).joinpath(*out_parts)
                proc = self.brief(plan, n, mine)
                brief = mine / f"task-{n}-brief.md"
                got = brief.read_bytes() if brief.exists() else None
            stdout = proc.stdout.decode()
            self.assertEqual(got, data)
            self.assertEqual(proc.returncode == 0, code == 0, proc.stderr)
            self.assertEqual(stdout.replace(str(mine), "OUT"), out.replace(str(outdir), "OUT"))
            return proc.returncode, got, stdout, proc.stderr.decode(), mine

        patch = mock.patch.object(adversarial, "run", both)
        patch.start()
        self.addCleanup(patch.stop)
        self.tmp = Path(tempfile.mkdtemp(prefix="foundry-run-adv-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.out = self.tmp / "out"
        self.out.mkdir()

    def test_stale_brief_removed_when_task_missing(self):
        (self.out / "task-2-brief.md").write_text("old")
        (self.tmp / "p.md").write_text("### Task 1: One\n")
        done = self.brief(self.tmp / "p.md", 2, self.out)
        self.assertEqual(done.returncode, 1)
        self.assertEqual(done.stderr.decode(), f"no heading for Task 2 in {self.tmp / 'p.md'}\n")
        self.assertFalse((self.out / "task-2-brief.md").exists())

    def test_plan_that_is_a_directory_fails_and_writes_nothing(self):
        done = self.brief(self.tmp, 1, self.out)
        self.assertEqual(done.returncode, 2)
        self.assertFalse((self.out / "task-1-brief.md").exists())

    def test_plan_path_starting_with_dash_is_not_an_option(self):
        (self.scratch / "repo" / "-plan.md").write_text("### Task 1: One\nx\n")
        done = helper(["brief", "1", "--plan=-plan.md", "--work", str(self.out)],
                      self.scratch / "repo", self.scratch_env)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_a_plan_that_cannot_be_read_leaves_an_old_brief_alone(self):
        (self.out / "task-1-brief.md").write_text("old\n")
        done = self.brief(self.tmp / "nope.md", 1, self.out)
        self.assertEqual(done.returncode, 2)
        self.assertEqual(done.stderr.decode(), f"can't read the plan: {self.tmp / 'nope.md'}\n")
        self.assertEqual(done.stdout, b"")
        self.assertEqual((self.out / "task-1-brief.md").read_text(), "old\n")

    def test_invalid_utf8_is_copied_byte_for_byte_in_a_utf8_locale(self):
        (self.tmp / "p.md").write_bytes(adversarial.LocaleTest.PLAN)
        env = dict(self.scratch_env, LC_ALL="en_US.UTF-8")
        done = self.brief(self.tmp / "p.md", 1, self.out, env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual((self.out / "task-1-brief.md").read_bytes(), adversarial.LocaleTest.TASK)
        self.assertEqual(done.stdout.decode(), f"{self.out}/task-1-brief.md (3 lines)\n")

    def test_every_task_of_every_plan_in_the_repo(self):
        plans = sorted((ROOT / "docs" / "plans").glob("*.md"))
        compared = 0
        for plan in plans:
            for n in adversarial.SuccessOutputTest.task_numbers(plan):
                with self.subTest(plan=plan.name, task=n):
                    env = adversarial.base_env(plan, n, self.tmp / "shell")
                    shell = adversarial.run_shell("bash", env, self.tmp)
                    mine = self.brief(plan, n, self.out)
                    self.assertEqual(mine.returncode == 0, shell.returncode == 0, mine.stderr)
                    name = f"task-{n}-brief.md"
                    read = lambda d: (d / name).read_bytes() if (d / name).exists() else None
                    self.assertEqual(read(self.out), read(self.tmp / "shell"))
                    compared += 1
        self.assertGreater(compared, 0)


def shell_only(self):
    """The fixture is about the shell the block runs in."""


for _name in SHELL_ONLY:
    setattr(AdversarialHelperBriefTest, _name, unittest.skip("the shell block only")(shell_only))


class Helper(Repo):
    """A scratch repo with a committed plan and one source file; the work folder is outside it."""

    PLAN = "# Plan\n\n### Task 3: Three\n\nbody\n"

    def setUp(self):
        super().setUp()
        self.env.update(scratch_env(self.tmp))
        self.commit("plan.md", self.PLAN, "plan")
        self.commit("src.txt", "one\n", "source")

    def git(self, *args):
        return super().git("-c", "maintenance.auto=false", *args)

    def run_helper(self, *args, work=None, code=0, cwd=None):
        done = helper([*args, "--work", str(work or self.work)], cwd or self.repo, self.env)
        if code is not None:
            self.assertEqual(done.returncode, code, (done.stdout, done.stderr))
        return done

    def out(self, *args, **kw):
        return self.run_helper(*args, **kw).stdout.decode()

    def err(self, *args, **kw):
        return self.run_helper(*args, **kw).stderr.decode()

    def base(self, n="3", **kw):
        return self.run_helper("base", n, "--plan", "plan.md", **kw)

    def state(self):
        return json.loads((self.work / "state.json").read_text())

    def stamps(self):
        lines = (self.work / "stamps.tsv").read_text().splitlines()
        self.assertEqual(lines[0], HEADER)
        return [line.split("\t") for line in lines[1:]]

    def events(self, event):
        return [(row[1], row[2]) for row in self.stamps() if row[3] == event]

    def fingerprint(self):
        value = self.out("fingerprint")
        self.assertRegex(value, r"\A[0-9a-f]{64}\n\Z")
        return value.strip()


class CommandLineTest(Helper):
    """AC-2: bad usage exits 2, and --work is held to its rules."""

    def test_version(self):
        done = helper(["--version"], self.repo, self.env)
        self.assertEqual((done.returncode, done.stdout), (0, b"foundry_run 1\n"))

    def test_source_parses_as_python_3_9(self):
        ast.parse(SCRIPT.read_text(), feature_version=(3, 9))

    def test_script_is_not_executable_and_starts_with_the_env_line(self):
        self.assertEqual(SCRIPT.stat().st_mode & 0o111, 0)
        self.assertEqual(SCRIPT.read_text().split("\n", 1)[0], "#!/usr/bin/env python3")

    def test_n_must_be_digits(self):
        for bad in ("a", "1a", "", "-1", "run", "1\n", "\u0663"):
            with self.subTest(n=bad):
                self.run_helper("before", bad, code=2)

    def test_task_option_takes_digits_or_run(self):
        self.run_helper("fingerprint", "--task", "run")
        self.run_helper("fingerprint", "--task", "3")
        self.run_helper("fingerprint", "--task", "x", code=2)
        self.assertEqual([row[1] for row in self.stamps()], ["run", "3", "-"])
        self.assertEqual(self.stamps()[-1][5], "exit=2")

    def test_work_is_required(self):
        done = helper(["fingerprint"], self.repo, self.env)
        self.assertEqual(done.returncode, 2)
        self.assertIn(b"--work", done.stderr)

    def test_no_subcommand_and_an_unknown_one(self):
        for args in ([], ["nothing", "--work", str(self.work)]):
            with self.subTest(args=args):
                self.assertEqual(helper(args, self.repo, self.env).returncode, 2)

    def test_work_may_not_be_the_root_or_the_repos_top(self):
        (self.repo / "sub").mkdir()
        for bad in ("/", str(self.repo), str(self.repo / "sub" / "..")):
            with self.subTest(work=bad):
                self.assertIn("--work", self.err("fingerprint", work=bad, code=2))
                self.run_helper("base", "3", "--plan", "plan.md", work=bad, code=2)
        self.assertFalse((self.repo / "stamps.tsv").exists())
        self.assertFalse((self.repo / "state.json").exists())

    def test_only_base_and_brief_create_the_work_folder(self):
        new = self.tmp / "new" / "work"
        for args in (("fingerprint",), ("package", "3"), ("before", "3"), ("after", "3"), ("gate",)):
            with self.subTest(args=args):
                self.run_helper(*args, work=new, code=2)
                self.assertFalse(new.exists())
        self.base(work=new)
        self.assertTrue(new.is_dir())
        other = self.tmp / "other"
        self.run_helper("brief", "3", "--plan", "plan.md", work=other)
        self.assertTrue(other.is_dir())

    def test_work_that_is_a_file_exits_2(self):
        (self.tmp / "file").write_text("x\n")
        self.run_helper("base", "3", "--plan", "plan.md", work=self.tmp / "file", code=2)

    def test_outside_a_repo_exits_2(self):
        done = helper(["fingerprint", "--work", str(self.work)], self.tmp, self.env)
        self.assertEqual(done.returncode, 2)

    def test_git_runs_from_the_top_folder(self):
        (self.repo / "sub").mkdir()
        here = self.out("fingerprint")
        self.assertEqual(self.out("fingerprint", cwd=self.repo / "sub"), here)


class StampTest(Helper):
    def test_a_line_for_every_call_failed_ones_too(self):
        self.base()
        self.run_helper("after", "3", code=1)
        rows = self.stamps()
        self.assertEqual([(r[1], r[2], r[3], r[5]) for r in rows],
                         [("3", "base", "call", "exit=0"), ("3", "after", "call", "exit=1")])
        for row in rows:
            self.assertRegex(row[0], r"\A\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z\Z")
            self.assertRegex(row[4], r"\A\d+\.\d{3}\Z")

    def test_a_stamp_that_cannot_be_written_warns_and_keeps_the_exit_code(self):
        (self.work / "stamps.tsv").mkdir()
        done = self.base()
        self.assertIn(b"stamp", done.stderr)
        self.run_helper("after", "3", code=1)


class BaseTest(Helper):
    """AC-2: base records the task's start, and refuses a dirty tree."""

    def test_records_plan_git_base_and_current_task(self):
        sha = self.git("rev-parse", "--short", "HEAD")
        self.assertEqual(self.base().stdout.decode(), f"base {sha} (Task 3)\n")
        self.assertEqual(self.state(), {
            "v": 1, "git": "git", "plan": "plan.md", "current": "3", "next_ruling": 1,
            "tasks": {"3": {"base": sha, "fix_rounds": 0, "held": False}},
        })
        self.assertEqual(sorted(os.listdir(self.work)), ["stamps.tsv", "state.json"])

    def test_the_plan_file_may_be_changed(self):
        (self.repo / "plan.md").write_text(self.PLAN + "log\n")
        self.base()

    def test_an_untracked_plan_in_a_new_folder_is_the_plan_file(self):
        (self.repo / "docs").mkdir()
        (self.repo / "docs" / "p.md").write_text("### Task 3: x\n")
        self.run_helper("base", "3", "--plan", "docs/p.md")

    def test_anything_else_is_listed_and_refused(self):
        (self.repo / "src.txt").write_text("two\n")
        (self.repo / "new\nline").write_text("n\n")
        err = self.err("base", "3", "--plan", "plan.md", code=1)
        self.assertIn("src.txt", err)
        self.assertIn("'new\\nline'", err)
        self.assertFalse((self.work / "state.json").exists())

    def test_a_staged_rename_is_listed(self):
        self.git("mv", "src.txt", "moved.txt")
        err = self.err("base", "3", "--plan", "plan.md", code=1)
        self.assertIn("src.txt", err)
        self.assertIn("moved.txt", err)

    def test_a_missing_plan_exits_2(self):
        self.run_helper("base", "3", "--plan", "no.md", code=2)
        self.run_helper("base", "3", code=2)

    def test_the_named_git_is_recorded_and_used(self):
        seen = self.tmp / "seen"
        wrapper = self.tmp / "mygit"
        wrapper.write_text(f"#!/bin/sh\necho \"$@\" >> '{seen}'\nexec '{shutil.which('git')}' \"$@\"\n")
        wrapper.chmod(0o755)
        self.run_helper("base", "3", "--plan", "plan.md", "--git", str(wrapper))
        self.assertEqual(self.state()["git"], str(wrapper))
        seen.unlink()
        self.run_helper("fingerprint")
        self.assertIn("ls-files", seen.read_text())

    def test_a_second_task_keeps_the_first(self):
        self.base()
        self.base("4")
        self.assertEqual(self.state()["current"], "4")
        self.assertEqual(sorted(self.state()["tasks"]), ["3", "4"])


class BriefStateTest(Helper):
    """AC-2: brief takes the plan from the state, prints one line and opens the build step."""

    def test_plan_from_the_state_and_the_build_step(self):
        self.base()
        out = self.out("brief", "3")
        self.assertEqual(out, f"{self.work}/task-3-brief.md (3 lines)\n")
        self.assertEqual((self.work / "task-3-brief.md").read_text(), "### Task 3: Three\n\nbody\n")
        self.assertTrue(self.state()["tasks"]["3"]["held"])
        self.assertEqual(self.events("open"), [("3", "build")])

    def test_no_plan_anywhere_exits_2(self):
        self.run_helper("brief", "3", code=2)

    def test_a_missing_task_opens_nothing(self):
        self.run_helper("brief", "9", "--plan", "plan.md", code=1)
        self.assertEqual(self.events("open"), [])


class FingerprintTest(Helper):
    """One value for the tree: its files as they are now, not how git holds them."""

    def test_the_recipe(self):
        records = b""
        for name in ("plan.md", "src.txt"):
            blob = self.git("hash-object", "--", name)
            records += name.encode() + b"\x00100644 " + blob.encode() + b" T\n"
        self.assertEqual(self.fingerprint(), hashlib.sha256(records).hexdigest())

    def test_staging_a_commit_and_a_touch_change_nothing(self):
        (self.repo / "src.txt").write_text("two\n")
        (self.repo / "new.txt").write_text("n\n")
        self.git("add", "-N", "new.txt")
        dirty = self.fingerprint()
        self.git("add", "-A")
        self.assertEqual(self.fingerprint(), dirty, "staging")
        self.git("commit", "-q", "-m", "two")
        self.assertEqual(self.fingerprint(), dirty, "a commit")
        later = time.time() + 100
        os.utime(self.repo / "src.txt", (later, later))
        self.assertEqual(self.fingerprint(), dirty, "a touch")

    def test_each_change_to_a_file_changes_it(self):
        changes = (
            ("an edit", lambda: (self.repo / "src.txt").write_text("two\n")),
            ("a new file", lambda: (self.repo / "new.txt").write_text("n\n")),
            ("a mode change", lambda: (self.repo / "src.txt").chmod(0o755)),
            ("a rename", lambda: (self.repo / "src.txt").rename(self.repo / "src2.txt")),
            ("a deletion", lambda: (self.repo / "src2.txt").unlink()),
        )
        seen = [self.fingerprint()]
        for name, change in changes:
            with self.subTest(change=name):
                change()
                value = self.fingerprint()
                self.assertNotEqual(value, seen[-1])
                seen.append(value)

    def test_a_link_is_its_target(self):
        os.symlink("one", self.repo / "link")
        self.git("add", "-N", "link")
        first = self.fingerprint()
        self.git("add", "link")
        self.assertEqual(self.fingerprint(), first)
        (self.repo / "link").unlink()
        os.symlink("two", self.repo / "link")
        self.assertNotEqual(self.fingerprint(), first)

    def test_nothing_is_written_to_the_repo(self):
        (self.repo / "src.txt").write_text("two\n")
        (self.repo / "new.txt").write_text("n\n")

        def snapshot():
            git = self.repo / ".git"
            return (git / "index").read_bytes(), sorted(str(p) for p in (git / "objects").rglob("*"))

        before = snapshot()
        self.fingerprint()
        self.assertEqual(snapshot(), before)

    def test_the_work_folder_is_left_out_ignored_or_not(self):
        clean = self.fingerprint()
        inside = self.repo / ".foundry-run"
        inside.mkdir()
        (inside / "rules.md").write_text("r\n")
        self.assertEqual(self.out("fingerprint", work=inside).strip(), clean)
        self.git("add", "-f", ".foundry-run/rules.md")
        self.assertEqual(self.out("fingerprint", work=inside).strip(), clean)

    def test_ignored_files_are_left_out(self):
        self.commit(".gitignore", "*.log\n", "ignore")
        clean = self.fingerprint()
        (self.repo / "a.log").write_text("x\n")
        self.assertEqual(self.fingerprint(), clean)

    def test_odd_names(self):
        clean = self.fingerprint()
        for name in (b"$(touch x)", b"a\nb", b"-n", b"\xff"):
            try:
                with open(os.path.join(os.fsencode(self.repo), name), "wb") as f:
                    f.write(b"x\n")
            except OSError:
                self.assertEqual(name, b"\xff")  # some file systems take only UTF-8 names
        self.assertNotEqual(self.fingerprint(), clean)
        self.assertFalse((self.repo / "x").exists())

    def refused(self, why):
        done = self.run_helper("fingerprint", code=1)
        self.assertIn("can't fingerprint this tree: ", done.stderr.decode())
        self.assertIn(why, done.stderr.decode())
        self.assertEqual(done.stdout, b"")

    def test_an_unmerged_entry(self):
        self.git("checkout", "-q", "-b", "other")
        self.commit("src.txt", "theirs\n", "theirs")
        self.git("checkout", "-q", "main")
        self.commit("src.txt", "ours\n", "ours")
        done = subprocess.run(["git", "merge", "other"], cwd=self.repo, env=self.env, capture_output=True)
        self.assertNotEqual(done.returncode, 0)
        self.refused("unmerged")

    def test_an_untracked_nested_repo(self):
        self.git("init", "-q", "inner")
        (self.repo / "inner" / "f").write_text("x\n")
        self.refused("nested repo")

    def test_a_submodule(self):
        other = self.tmp / "other"
        self.git("init", "-q", str(other))
        self.git("-C", str(other), "commit", "-q", "--allow-empty", "-m", "a")
        self.git("-c", "protocol.file.allow=always", "submodule", "add", "-q", str(other), "sub")
        self.git("commit", "-q", "-m", "sub")
        self.fingerprint()
        (self.repo / "sub" / "dirty").write_text("x\n")
        self.refused("submodule")


class PackageTest(Helper):
    """AC-2: package stages the task and writes its diff against the recorded base."""

    def change(self):
        (self.repo / "src.txt").write_text("two\n")
        (self.repo / "new.txt").write_text("n\n")

    def test_stages_writes_the_diff_lists_the_files_and_closes_build(self):
        self.base()
        self.run_helper("brief", "3")
        self.change()
        out = self.out("package", "3")
        path = self.work / "task-3-diff.txt"
        self.assertEqual(out, f"new.txt\nsrc.txt\npackage: {path} (2 files)\n")
        sha = self.state()["tasks"]["3"]["base"]
        def raw(*args):
            return subprocess.run(["git", "diff", "--cached", *args, sha], cwd=self.repo, env=self.env,
                                  capture_output=True, check=True).stdout

        self.assertEqual(path.read_bytes(), raw("--stat") + raw("-U10"))
        self.assertEqual(self.git("status", "--porcelain"), "A  new.txt\nM  src.txt")
        self.assertEqual(self.events("close"), [("3", "build")])

    def test_closes_fix_when_that_is_open(self):
        self.base()
        with (self.work / "stamps.tsv").open("a") as f:
            f.write("2027-01-01T10:00:00.000Z\t3\tfix\topen\t0.000\t\n")
        self.change()
        self.run_helper("package", "3")
        self.assertEqual(self.events("close"), [("3", "fix")])

    def test_a_moved_head_is_refused_and_moved_packages_against_the_base(self):
        self.base()
        self.commit("stray.txt", "s\n", "a stray commit")
        self.change()
        err = self.err("package", "3", code=1)
        self.assertIn("HEAD", err)
        self.assertFalse((self.work / "task-3-diff.txt").exists())
        self.assertEqual(self.git("diff", "--cached", "--name-only"), "")
        out = self.out("package", "3", "--moved")
        self.assertIn("stray.txt\n", out)
        self.assertIn("(3 files)", out)

    def test_paths_stage_only_those(self):
        self.base()
        self.change()
        done = helper(["package", "3", "--work", str(self.work), "--", "src.txt"], self.repo, self.env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn(b"(1 files)", done.stdout)
        self.assertEqual(self.git("ls-files", "--others", "--exclude-standard"), "new.txt")

    def test_paths_after_the_separator_are_paths(self):
        self.base()
        (self.repo / "--moved").write_text("m\n")
        done = helper(["package", "3", "--work", str(self.work), "--", "--moved"], self.repo, self.env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn(b"--moved\n", done.stdout)

    def test_a_bad_path_did_nothing(self):
        self.base()
        self.change()
        done = helper(["package", "3", "--work", str(self.work), "--", "no-such"], self.repo, self.env)
        self.assertEqual(done.returncode, 1, done.stderr)

    def test_an_empty_diff_exits_1(self):
        self.base()
        (self.work / "task-3-diff.txt").write_text("old\n")
        self.assertIn("empty", self.err("package", "3", code=1))
        self.assertFalse((self.work / "task-3-diff.txt").exists())

    def test_no_recorded_base_exits_1(self):
        self.assertIn("no base", self.err("package", "3", code=1))

    def test_a_name_with_a_control_character_is_printed_through_repr(self):
        self.base()
        (self.repo / "a\nb").write_text("x\n")
        self.assertIn("'a\\nb'\n", self.out("package", "3"))


def step_5_block():
    blocks = re.findall(r"^```[a-z]*\n(.*?)^```$", SKILL.read_text(), re.S | re.M)
    found = [b for b in blocks if "git diff --name-only --no-renames -z abc1234" in b]
    assert len(found) == 1, found
    return found[0]


class BeforeAfterTest(Helper):
    """AC-2: before writes step 5's list; after prints what differs from it."""

    def dirty(self):
        (self.repo / "src.txt").write_text("two\n")
        (self.repo / "new file.txt").write_text("n\n")
        (self.repo / "gone.txt").write_text("g\n")
        self.git("add", "gone.txt")
        (self.repo / "gone.txt").unlink()
        (self.repo / "plan.md").unlink()

    def test_the_same_lines_as_the_shell_block(self):
        self.base()
        sha = self.state()["tasks"]["3"]["base"]
        self.dirty()
        shell = subprocess.run(["bash", "-c", step_5_block().replace("abc1234", sha)], cwd=self.repo,
                               env=self.env, capture_output=True, check=True)
        out = self.out("before", "3")
        self.assertEqual((self.work / "task-3-before.txt").read_bytes(), shell.stdout)
        self.assertIn(b" gone\n", shell.stdout)
        self.assertEqual(out, f"before: {shell.stdout.count(b' ') - 1} files\n")
        # The hold starts at brief, not here (ruling R13).
        self.assertFalse(self.state()["tasks"]["3"]["held"])
        self.assertEqual(self.events("open"), [("3", "test")])

    def test_after_prints_new_changed_and_back(self):
        self.base()
        (self.repo / "src.txt").write_text("two\n")
        (self.repo / "plan.md").write_text("changed\n")
        self.run_helper("before", "3")
        self.assertEqual(self.out("after", "3"), "after: 0 differ\n")
        (self.repo / "src.txt").write_text("one\n")
        (self.repo / "plan.md").write_text("changed again\n")
        (self.repo / "t\n.py").write_text("t\n")
        self.assertEqual(self.out("after", "3"),
                         "changed plan.md\nback src.txt\nnew 't\\n.py'\nafter: 3 differ\n")
        self.assertEqual(self.events("close"), [("3", "test")])

    def test_a_name_with_a_newline_reads_back(self):
        self.base()
        (self.repo / "a\nb").write_text("x\n")
        self.run_helper("before", "3")
        self.assertEqual(self.out("after", "3"), "after: 0 differ\n")

    def test_names_that_look_alike_in_the_list_are_kept_apart(self):
        self.base()
        (self.repo / "a\nb").write_text("1\n")
        (self.repo / "'a\\nb'").write_text("2\n")
        (self.repo / "x gone\ny").write_text("3\n")
        self.run_helper("before", "3")
        self.assertEqual(self.out("after", "3"), "after: 0 differ\n")
        (self.repo / "a\nb").write_text("changed\n")
        self.assertEqual(self.out("after", "3"), "changed 'a\\nb'\nafter: 1 differ\n")

    def test_after_without_before_exits_1(self):
        self.base()
        self.assertIn("before", self.err("after", "3", code=1))

    def test_before_without_a_base_exits_1(self):
        self.run_helper("before", "3", code=1)

    def test_an_unignored_work_folder_in_the_repo_is_left_out(self):
        inside = self.repo / "wf"
        self.run_helper("base", "3", "--plan", "plan.md", work=inside)
        self.run_helper("before", "3", work=inside)
        self.assertEqual(self.out("after", "3", work=inside), "after: 0 differ\n")


class GateTest(Helper):
    """AC-5: an unchanged tree reads the receipt and runs nothing; after any edit it runs."""

    def setUp(self):
        super().setUp()
        self.counter = self.tmp / "runs"
        self.rules(f"echo run >> '{self.counter}'; echo hello")

    def rules(self, *commands, wrap=""):
        lines = "".join(f"Gate: {wrap}{c}{wrap}\n" for c in commands)
        (self.work / "rules.md").write_text("# Rules\n" + lines + "Gate (not this one)\n")

    def runs(self):
        return len(self.counter.read_text().splitlines()) if self.counter.exists() else 0

    def gate(self, *args, code=0):
        out = self.out("gate", *args, code=code)
        return out.splitlines()[-1] if out else ""

    def test_a_second_call_reads_the_receipt_and_an_edit_runs_again(self):
        first = self.out("gate")
        self.assertRegex(first, r"\Ahello\ngate exit=0 \(ran, \d+\.\ds\)\n\Z")
        second = self.out("gate")
        self.assertRegex(second, r"\Ahello\ngate exit=0 \(receipt, \d{4}-\d\d-\d\dT[\d:.]+Z\)\n\Z")
        self.assertEqual(self.runs(), 1)
        (self.repo / "src.txt").write_text("two\n")
        self.assertIn("(ran,", self.gate())
        self.assertEqual(self.runs(), 2)
        details = [row[5] for row in self.stamps() if row[2] == "gate"]
        self.assertEqual(details, ["ran exit=0", "receipt exit=0", "ran exit=0"])

    def test_the_receipt_file(self):
        self.gate("--task", "3")
        tree = self.fingerprint()
        command = f"echo run >> '{self.counter}'; echo hello"
        name = hashlib.sha256(tree.encode() + b"\x00" + command.encode()).hexdigest()
        receipt = json.loads((self.work / "receipts" / f"{name}.json").read_text())
        self.assertEqual(sorted(receipt), ["at", "command", "exit", "seconds", "tail", "task", "tree", "v"])
        self.assertEqual((receipt["v"], receipt["tree"], receipt["command"], receipt["exit"], receipt["task"]),
                         (1, tree, command, 0, "3"))
        self.assertIn("hello", receipt["tail"])

    def test_the_commands_exit_code_is_the_helpers_run_and_read(self):
        self.rules("exit 7")
        self.assertIn("gate exit=7 (ran,", self.gate(code=7))
        self.assertIn("gate exit=7 (receipt,", self.gate(code=7))

    def test_read(self):
        self.assertIn("no receipt for this tree", self.err("gate", "--read", code=1))
        self.assertEqual(self.runs(), 0)
        self.gate()
        self.assertIn("(receipt,", self.gate("--read"))

    def test_fresh_skips_the_receipt(self):
        self.gate()
        self.assertIn("(ran,", self.gate("--fresh"))
        self.assertEqual(self.runs(), 2)

    def test_another_command_is_another_receipt(self):
        self.gate()
        self.rules(f"echo run >> '{self.counter}'; echo other")
        self.assertIn("(ran,", self.gate())
        self.assertEqual(self.runs(), 2)

    def test_one_pair_of_backticks_is_taken_off(self):
        self.rules("echo ticked", wrap="`")
        self.assertEqual(self.out("gate").splitlines()[0], "ticked")

    def test_none_or_two_gate_lines_exit_2(self):
        for commands in ((), ("true", "true")):
            with self.subTest(commands=commands):
                self.rules(*commands)
                self.assertIn("Gate:", self.err("gate", code=2))
        (self.work / "rules.md").unlink()
        self.run_helper("gate", code=2)

    def test_the_last_40_lines_and_stderr_too(self):
        self.rules("seq 1 60; echo bad >&2")
        lines = self.out("gate").splitlines()
        self.assertEqual(lines[:-1], [str(i) for i in range(22, 61)] + ["bad"])

    def test_runs_in_bash_from_the_top_folder(self):
        (self.repo / "sub").mkdir()
        self.rules("[[ -f src.txt ]] && echo here")
        out = self.out("gate", cwd=self.repo / "sub")
        self.assertEqual(out.splitlines()[0], "here")

    def test_a_gate_that_changes_the_tree_files_no_receipt(self):
        self.base()
        self.rules(f"echo run >> '{self.counter}'; echo two > src.txt")
        out = self.out("gate")
        self.assertIn("no receipt: the tree changed while the gate ran\n", out)
        self.assertIn("gate exit=0 (ran,", out.splitlines()[-1])
        self.assertNotIn("gate", self.state()["tasks"]["3"])
        self.git("checkout", "--", "src.txt")
        self.assertIn("(ran,", self.gate())
        self.assertEqual(self.runs(), 2)

    def test_a_timeout_kills_the_group_and_files_nothing(self):
        late = self.tmp / "late"
        self.rules(f"echo started; (sleep 2; touch '{late}') & sleep 30")
        began = time.monotonic()
        line = self.gate("--timeout", "1", code=124)
        self.assertEqual(line, "gate exit=124 (timed out after 1s)")
        time.sleep(max(0, 3 - (time.monotonic() - began)))
        self.assertFalse(late.exists())
        self.assertFalse((self.work / "receipts").exists())

    def test_exit_and_both_hashes_are_recorded_for_the_task(self):
        self.base()
        (self.repo / "plan.md").write_text("a log line\n")
        self.gate()
        gate = self.state()["tasks"]["3"]["gate"]
        src = self.git("hash-object", "--", "src.txt")
        without = hashlib.sha256(b"src.txt\x00100644 " + src.encode() + b" T\n").hexdigest()
        self.assertEqual(gate, {"exit": 0, "tree": self.fingerprint(), "tree_without_plan": without})

    def test_a_receipt_read_is_recorded_too(self):
        self.gate()
        self.base()
        self.assertIn("(receipt,", self.gate())
        self.assertEqual(self.state()["tasks"]["3"]["gate"]["exit"], 0)

    def test_a_tree_that_cannot_be_fingerprinted_still_runs_and_files_nothing(self):
        self.git("init", "-q", "inner")
        (self.repo / "inner" / "f").write_text("x\n")
        out = self.out("gate")
        self.assertIn("can't fingerprint this tree", out)
        self.assertIn("gate exit=0 (ran,", out.splitlines()[-1])
        self.assertFalse((self.work / "receipts").exists())
        self.run_helper("gate", "--read", code=1)

    def test_no_temporary_file_is_left(self):
        self.gate()
        self.assertEqual(sorted(os.listdir(self.work)), ["receipts", "rules.md", "stamps.tsv"])


class GateMarksNewFilesTest(Helper):
    """R6: the value says whether git lists a file, and gate marks new files intent-to-add first."""

    def setUp(self):
        super().setUp()
        (self.repo / "new.txt").write_text("n\n")
        (self.work / "rules.md").write_text("Gate: git ls-files --error-unmatch new.txt\n")

    def listed(self):
        return self.git("ls-files", "new.txt")

    def test_adding_an_untracked_file_changes_the_value(self):
        before = self.fingerprint()
        self.git("add", "new.txt")
        self.assertNotEqual(self.fingerprint(), before)

    def test_gate_marks_the_file_stages_no_content_and_passes(self):
        out = self.out("gate")
        self.assertEqual(out.splitlines()[0], "gate: marked 1 new files")
        self.assertIn("gate exit=0 (ran,", out.splitlines()[-1])
        self.assertEqual(self.listed(), "new.txt")
        self.assertEqual(self.git("diff", "--cached", "--stat"), "")

    def test_a_plain_add_after_the_gate_reads_the_receipt(self):
        self.run_helper("gate")
        self.git("add", "-A")
        out = self.out("gate")
        self.assertIn("(receipt,", out)
        self.assertNotIn("marked", out)

    def test_read_marks_nothing_so_a_file_taken_out_of_the_index_has_no_receipt(self):
        """R11: a read fingerprints the tree as it stands."""
        self.run_helper("gate")
        self.git("reset", "-q")
        self.assertIn("no receipt for this tree", self.err("gate", "--read", code=1))
        self.assertEqual(self.listed(), "")

    def test_fingerprint_before_and_after_mark_nothing(self):
        self.base_clean()
        for args in (("fingerprint",), ("before", "3"), ("after", "3")):
            self.run_helper(*args)
            self.assertEqual(self.listed(), "", args)

    def base_clean(self):
        (self.repo / "new.txt").unlink()
        self.base()
        (self.repo / "new.txt").write_text("n\n")

    def test_names_are_not_read_as_patterns_and_ignored_and_work_files_are_left(self):
        self.commit(".gitignore", "*.log\n", "ignore")
        inside = self.repo / "wf"
        inside.mkdir()
        (inside / "rules.md").write_text("Gate: true\n")
        for name in ("*", ":(top)x", "-n", "$(touch y)", "a.log"):
            (self.repo / name).write_text("n\n")
        out = self.out("gate", work=inside)
        self.assertEqual(out.splitlines()[0], "gate: marked 5 new files")
        self.assertEqual(self.git("ls-files", "wf", "a.log"), "")
        self.assertFalse((self.repo / "y").exists())

    def test_bad_rules_mark_nothing(self):
        (self.work / "rules.md").write_text("no gate\n")
        self.run_helper("gate", code=2)
        self.assertEqual(self.listed(), "")


class GateFailuresAndRecordsTest(Helper):
    """R7 and R8."""

    def rules(self, command):
        (self.work / "rules.md").write_text("Gate: %s\n" % command)

    def test_a_failing_second_fingerprint_keeps_the_finished_run(self):
        self.commit(".gitattributes", "*.dat filter=broken\n", "attributes")
        self.git("config", "filter.broken.clean", "false")
        self.git("config", "filter.broken.required", "true")
        self.rules("echo done; echo d > a.dat; exit 5")
        out = self.out("gate", code=5)
        self.assertIn("done\n", out)
        self.assertIn("no receipt: ", out)
        self.assertIn("gate exit=5 (ran,", out.splitlines()[-1])
        self.assertFalse((self.work / "receipts").exists())

    def test_a_task_made_by_gate_has_every_field(self):
        self.rules("true")
        self.run_helper("gate", "--task", "4")
        task = self.state()["tasks"]["4"]
        self.assertEqual((task["base"], task["fix_rounds"], task["held"]), (None, 0, False))
        self.assertIn("no base", self.err("package", "4", code=1))

    def test_gate_for_run_records_under_no_task(self):
        self.base()
        self.rules("true")
        self.run_helper("gate")
        recorded = self.state()["tasks"]
        self.run_helper("gate", "--task", "run", "--fresh")
        self.assertEqual(self.state()["tasks"], recorded)
        self.assertNotIn("run", self.state()["tasks"])


if __name__ == "__main__":
    unittest.main()
