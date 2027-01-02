"""The record half of skills/run-plan/scripts/foundry_run.py: rulings, the build log, counts,
stamps, the time table, the plan lint and break runs. Each test runs the script in a scratch repo.

Standard library and git. No network.
"""
import hashlib
import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import test_foundry_run as core  # noqa: E402

PLAN = """# Plan

### Task 3: Three

body

```
## Build log
### Decisions made during the build
```

## Build log

Gate: x

### Progress
- Task 1: complete (from aaaaaaa; gate exit 0; done)

### Decisions made during the build
- a line by hand

### Parked

### From the qa pass

### Retro
- none
"""

DECISIONS = "- a line by hand\n"


class Record(core.Helper):
    """A scratch repo whose committed plan has a build log, and a gate that passes."""

    PLAN = PLAN

    def setUp(self):
        super().setUp()
        (self.work / "rules.md").write_text("# Rules\nGate: true\n")

    def plan(self):
        return (self.repo / "plan.md").read_bytes().decode()

    def section(self, heading):
        """The lines under this heading of the real build log, blank lines left out."""
        log = self.plan().split("\n## Build log\n\nGate:")[1]
        after = log.split(f"\n{heading}\n", 1)[1]
        lines = []
        for line in after.split("\n"):
            if line.startswith("#"):
                break
            if line:
                lines.append(line)
        return lines

    def decisions(self):
        return self.section("### Decisions made during the build")

    def progress(self):
        return self.section("### Progress")

    def read(self, name):
        path = self.work / name
        return path.read_text() if path.exists() else ""

    def piped(self, data, *args, code=0):
        done = subprocess.run([sys.executable, str(core.SCRIPT), *args, "--work", str(self.work)],
                              cwd=self.repo, env=self.env, input=data, capture_output=True)
        self.assertEqual(done.returncode, code, (done.stdout, done.stderr))
        return done.stdout.decode()

    def started(self):
        self.base()
        self.run_helper("brief", "3")


class RulingTest(Record):
    """AC-2: ruling writes one line in the same words wherever it goes."""

    def test_a_ruling_goes_to_rulings_and_the_build_log(self):
        self.base()
        out = self.out("ruling", "3", "Keep it. Why: a.")
        self.assertEqual(out, "ruling R1: rulings.md, build log\n")
        line = "- Ruling (Task 3): Keep it. Why: a. [R1]"
        self.assertEqual(self.read("rulings.md"), line + "\n")
        self.assertEqual(self.plan(), PLAN.replace(DECISIONS, DECISIONS + line + "\n"))
        self.assertEqual(self.state()["next_ruling"], 2)

    def test_numbers_tags_rule_and_run(self):
        self.base()
        self.run_helper("ruling", "3", "one", "--misread", "--plan-fix")
        out = self.out("ruling", "run", "two", "--rule")
        self.assertEqual(out, "ruling R2: rulings.md, build log, rules.md\n")
        self.assertEqual(self.decisions()[1:], ["- Ruling (Task 3): one [R1; plan; misread]",
                                                "- Ruling (run): two [R2]"])
        self.assertEqual(self.read("rules.md"), "# Rules\nGate: true\n- Ruling (run): two [R2]\n")

    def test_standard_input_and_line_breaks(self):
        self.base()
        self.piped(b"it's\ntwo\r\nlines\n", "ruling", "3", "-")
        self.assertEqual(self.read("rulings.md"), "- Ruling (Task 3): it's two lines [R1]\n")

    def test_empty_text_exits_2_and_writes_nothing(self):
        self.base()
        for text in ("", "  \n "):
            self.run_helper("ruling", "3", text, code=2)
        self.piped(b"\n", "ruling", "3", "-", code=2)
        self.assertEqual((self.read("rulings.md"), self.plan()), ("", PLAN))

    def test_replaces_marks_every_file_that_holds_it(self):
        self.base()
        self.run_helper("ruling", "3", "old", "--rule", "--plan-fix")
        self.run_helper("ruling", "3", "other")
        out = self.out("ruling", "3", "new", "--replaces", "1")
        self.assertEqual(out, "ruling R3: rulings.md, build log, rules.md\n")
        marked = "- Ruling (Task 3): old [R1; plan; superseded by R3]"
        for text in (self.read("rulings.md"), self.read("rules.md"), self.plan()):
            self.assertIn(marked + "\n", text)
        self.assertIn("- Ruling (Task 3): other [R2]\n", self.plan())
        self.assertNotIn("new", self.read("rules.md"))

    def test_replaces_reaches_held_lines(self):
        self.started()
        self.run_helper("ruling", "3", "old")
        out = self.out("ruling", "3", "new", "--replaces", "1")
        self.assertEqual(out, "ruling R2: rulings.md, held.md\n")
        self.assertIn("- Ruling (Task 3): old [R1; superseded by R2]\n", self.read("held.md"))

    def test_replaces_a_ruling_that_is_not_there_writes_nothing(self):
        self.base()
        self.run_helper("ruling", "3", "one")
        before = (self.read("rulings.md"), self.plan(), self.state()["next_ruling"])
        self.assertIn("R9", self.err("ruling", "3", "x", "--replaces", "9", code=1))
        self.assertEqual((self.read("rulings.md"), self.plan(), self.state()["next_ruling"]), before)

    def test_a_missing_heading_exits_1_and_is_named(self):
        self.commit("plan.md", "# Plan\n\n## Build log\n\n### Progress\n", "no decisions")
        self.base()
        err = self.err("ruling", "3", "x", code=1)
        self.assertIn("### Decisions made during the build", err)
        self.assertEqual(self.read("rulings.md"), "")

    def test_no_build_log_exits_1(self):
        self.commit("plan.md", "# Plan\n```\n## Build log\n```\n", "fenced only")
        self.base()
        self.assertIn("## Build log", self.err("log", "3", "--note", "x", code=1))

    def test_no_plan_recorded_exits_1(self):
        self.assertIn("base", self.err("ruling", "run", "x", code=1))
        self.assertEqual(self.read("rulings.md"), "")

    def test_crlf_mode_and_other_bytes_are_kept(self):
        data = PLAN.replace("\n", "\r\n").encode() + b"\xff tail, no newline"
        (self.repo / "plan.md").write_bytes(data)
        os.chmod(self.repo / "plan.md", 0o644)
        self.git("add", "plan.md")
        self.git("commit", "-q", "-m", "crlf")
        self.base()
        self.run_helper("log", "3", "--note", "n")
        anchor = DECISIONS.replace("\n", "\r\n").encode()
        self.assertEqual((self.repo / "plan.md").read_bytes(), data.replace(anchor, anchor + b"- n\r\n"))
        self.assertEqual((self.repo / "plan.md").stat().st_mode & 0o777, 0o644)


class HoldTest(Record):
    """AC-2: from brief to the complete line the build log's copy waits in held.md."""

    def test_brief_starts_the_hold(self):
        self.started()
        self.assertTrue(self.state()["tasks"]["3"]["held"])

    def test_a_brief_that_fails_holds_nothing(self):
        self.base()
        self.run_helper("brief", "9", code=1)
        self.assertNotIn("9", self.state()["tasks"])

    def test_the_fingerprint_stays_from_before_to_complete(self):
        """A ruling and a progress line between `before` and `log --complete` change no file."""
        self.started()
        self.run_helper("before", "3")
        tree = self.fingerprint()
        self.run_helper("ruling", "3", "held one")
        self.assertEqual(self.out("log", "3", "--progress", "fix round 2/3 done; open: t"), "log: held\n")
        self.assertEqual(self.out("log", "3", "--note", "a note"), "log: held\n")
        self.assertEqual(self.fingerprint(), tree)
        self.assertEqual(self.state()["tasks"]["3"]["fix_rounds"], 2)
        self.assertEqual(self.read("rulings.md"), "- Ruling (Task 3): held one [R1]\n")

    def test_a_run_line_and_another_tasks_line_are_held_too(self):
        self.started()
        tree = self.fingerprint()
        self.run_helper("ruling", "run", "for the run")
        self.run_helper("ruling", "4", "for later")
        self.run_helper("log", "run", "--note", "noted")
        self.assertEqual(self.fingerprint(), tree)
        self.run_helper("log", "3", "--flush")
        self.assertEqual(self.decisions()[1:], ["- Ruling (run): for the run [R1]",
                                                "- Ruling (Task 4): for later [R2]", "- noted"])

    def test_progress_replaces_the_held_line(self):
        self.started()
        self.run_helper("log", "3", "--progress", "first")
        self.run_helper("log", "3", "--progress", "second")
        self.assertNotIn("first", self.read("held.md"))
        self.run_helper("log", "3", "--flush")
        self.assertEqual(self.progress()[1:], ["- Task 3: second"])

    def test_flush_writes_the_held_lines_and_ends_the_hold(self):
        self.started()
        self.run_helper("ruling", "3", "r")
        self.run_helper("log", "3", "--progress", "blocked")
        self.assertEqual(self.out("log", "3", "--flush"), "log: plan.md changed\n")
        self.assertEqual(self.decisions()[1:], ["- Ruling (Task 3): r [R1]"])
        self.assertEqual(self.progress()[1:], ["- Task 3: blocked"])
        self.assertFalse((self.work / "held.md").exists())
        self.assertFalse(self.state()["tasks"]["3"]["held"])
        self.assertEqual(self.out("log", "3", "--note", "after"), "log: plan.md changed\n")

    def test_a_held_progress_line_edited_out_of_shape_is_refused_and_kept(self):
        self.started()
        held = "## Task 3\n### Progress\n- odd\n"
        (self.work / "held.md").write_text(held)
        self.assertIn("held.md", self.err("log", "3", "--flush", code=2))
        self.assertEqual((self.read("held.md"), self.plan()), (held, PLAN))

    def test_flush_with_nothing_held_exits_1_and_still_ends_the_hold(self):
        self.started()
        self.run_helper("log", "3", "--flush", code=1)
        self.assertFalse(self.state()["tasks"]["3"]["held"])
        self.assertEqual(self.plan(), PLAN)


class OtherBlockTest(Record):
    """A task's progress line can sit in another held task's block."""

    def test_flush_takes_the_tasks_line_out_of_another_block(self):
        self.started()
        self.run_helper("log", "4", "--progress", "waiting")
        self.run_helper("log", "4", "--flush")
        self.assertEqual(self.progress()[1:], ["- Task 4: waiting"])
        self.assertNotIn("Task 4", self.read("held.md"))


class LintRecordsTest(Record):
    """R15: lint records the plan, so a ruling or a note can be written before the first base."""

    def test_a_ruling_and_a_note_straight_after_lint(self):
        self.run_helper("lint", "plan.md", code=1)
        self.assertEqual(self.state()["plan"], "plan.md")
        self.assertEqual(self.out("ruling", "run", "early"), "ruling R1: rulings.md, build log\n")
        self.run_helper("log", "run", "--note", "noted")
        self.run_helper("log", "3", "--progress", "not begun")
        self.assertEqual(self.decisions()[1:], ["- Ruling (run): early [R1]", "- noted"])

    def test_the_git_given_to_lint_is_kept_by_base(self):
        fake = self.tmp / "mygit"
        fake.write_text('#!/bin/sh\nexec git "$@"\n')
        os.chmod(fake, 0o755)
        self.run_helper("lint", "plan.md", "--git", str(fake), code=1)
        self.assertEqual(self.state()["git"], str(fake))
        self.base()
        self.assertEqual((self.state()["git"], self.state()["plan"]), (str(fake), "plan.md"))

    def test_a_plan_that_cannot_be_read_is_not_recorded(self):
        self.run_helper("lint", "none.md", code=2)
        self.assertFalse((self.work / "state.json").exists())


class ResumeTest(Record):
    """R16: base --resume takes a tree in the middle of a task; a ruling number is never given twice."""

    def test_resume_records_head_on_a_dirty_tree(self):
        (self.repo / "src.txt").write_text("half done\n")
        self.run_helper("base", "3", "--plan", "plan.md", code=1)
        out = self.out("base", "3", "--plan", "plan.md", "--resume")
        sha = self.git("rev-parse", "--short", "HEAD")
        self.assertEqual(out, f"base {sha} (Task 3)\n")
        self.assertEqual((self.state()["tasks"]["3"]["base"], self.state()["plan"]), (sha, "plan.md"))

    def test_the_number_follows_the_highest_in_rulings_md_and_the_build_log(self):
        (self.work / "rulings.md").write_text("- Ruling (run): a [R5]\n")
        self.base()
        self.assertTrue(self.out("ruling", "3", "b").startswith("ruling R6:"))
        (self.work / "state.json").unlink()
        (self.work / "rulings.md").unlink()
        self.run_helper("base", "3", "--plan", "plan.md", "--resume")
        self.assertTrue(self.out("ruling", "3", "c").startswith("ruling R7:"))


class LockTest(Record):
    """R17: one lock around every write of the state, the logs and the plan."""

    def test_six_rulings_at_once_get_six_numbers_and_six_lines(self):
        self.base()
        argv = [sys.executable, str(core.SCRIPT), "ruling", "3"]
        for held in (False, True):
            if held:
                self.run_helper("brief", "3")
            calls = [subprocess.Popen([*argv, f"{held} {i}", "--work", str(self.work)], cwd=self.repo,
                                      env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                     for i in range(6)]
            done = [(call.communicate(timeout=60), call.returncode) for call in calls]
            self.assertEqual([code for _, code in done], [0] * 6, done)
            numbers = {out.split(b":")[0] for (out, _), _ in done}
            self.assertEqual(len(numbers), 6, numbers)
            both = self.read("rulings.md")
            there = self.read("held.md") if held else self.plan()
            for i in range(6):
                self.assertIn(f"{held} {i} [R", both)
                self.assertIn(f"{held} {i} [R", there)
        self.assertFalse((self.work / "lock").exists())

    def test_a_held_lock_exits_1_and_writes_nothing(self):
        self.base()
        (self.work / "lock").write_text("")
        before = self.read("state.json")
        self.assertIn("lock", self.err("ruling", "3", "x", code=1))
        self.assertEqual((self.read("rulings.md"), self.plan(), self.read("state.json")), ("", PLAN, before))
        self.assertTrue((self.work / "lock").exists())

    def test_a_lock_older_than_a_minute_is_broken(self):
        self.base()
        (self.work / "lock").write_text("")
        old = time.time() - 120
        os.utime(self.work / "lock", (old, old))
        self.run_helper("ruling", "3", "x")
        self.assertFalse((self.work / "lock").exists())

    def test_a_gate_command_runs_without_the_lock(self):
        (self.work / "rules.md").write_text(
            f"Gate: '{sys.executable}' '{core.SCRIPT}' count 'echo 1' --work '{self.work}'\n")
        self.base()
        self.assertIn("gate exit=0", self.out("gate"))


class LogTest(Record):
    """AC-2: log writes the progress and complete lines, and says whether the plan changed."""

    def test_progress_takes_the_place_of_the_tasks_line(self):
        self.base()
        self.assertEqual(self.out("log", "1", "--progress", "again"), "log: plan.md changed\n")
        self.assertEqual(self.progress(), ["- Task 1: again"])
        self.assertEqual(self.out("log", "1", "--progress", "again", code=1), "log: plan.md unchanged\n")
        self.run_helper("log", "3", "--progress", "fix round 1/3 done; open: t")
        self.assertEqual(self.progress(), ["- Task 1: again", "- Task 3: fix round 1/3 done; open: t"])
        self.assertEqual(self.state()["tasks"]["3"]["fix_rounds"], 1)

    def test_a_note_can_come_from_standard_input(self):
        self.base()
        self.piped(b"it's a note\n", "log", "3", "--note", "-")
        self.assertEqual(self.decisions()[1:], ["- it's a note"])

    def test_usage(self):
        self.base()
        self.run_helper("log", "3", code=2)
        self.run_helper("log", "3", "--note", "x", "--flush", code=2)
        self.run_helper("log", "3", "--note", "", code=2)
        for action in (["--flush"], ["--progress", "x"], ["--complete", "x"]):
            self.run_helper("log", "run", *action, code=2)

    def test_complete_writes_held_lines_and_the_line_and_ends_the_hold(self):
        self.started()
        self.run_helper("ruling", "3", "r")
        self.run_helper("log", "3", "--progress", "fix round 1/3 done")
        self.run_helper("gate")
        sha = self.state()["tasks"]["3"]["base"]
        self.assertEqual(self.out("log", "3", "--complete", "tests: 2"), "log: plan.md changed\n")
        self.assertEqual(self.progress()[1:],
                         [f"- Task 3: complete (from {sha}; gate exit 0; fix rounds: 1; tests: 2)"])
        self.assertEqual(self.decisions()[1:], ["- Ruling (Task 3): r [R1]"])
        self.assertFalse((self.work / "held.md").exists())
        self.assertFalse(self.state()["tasks"]["3"]["held"])
        self.assertEqual(self.stamps()[-1][5], "complete exit=0")

    def test_complete_without_fix_rounds_has_no_such_part(self):
        self.started()
        self.run_helper("gate")
        self.run_helper("log", "3", "--complete", "ok")
        self.assertRegex(self.progress()[-1], r"\A- Task 3: complete \(from \w+; gate exit 0; ok\)\Z")

    def test_complete_accepts_a_tree_where_only_the_plan_differs(self):
        self.started()
        self.run_helper("gate")
        with open(self.repo / "plan.md", "a") as plan:
            plan.write("- more\n")
        self.run_helper("log", "3", "--complete", "ok")

    def test_complete_refuses_after_a_source_edit(self):
        """A source file edited after the gate: the recorded result is for another tree."""
        self.started()
        self.run_helper("gate")
        (self.repo / "src.txt").write_text("two\n")
        err = self.err("log", "3", "--complete", "ok", code=1)
        self.assertEqual(err, "no gate result for this tree: run gate\n")
        self.assertEqual(self.plan(), PLAN)
        self.assertTrue(self.state()["tasks"]["3"]["held"])

    def test_complete_refuses_with_no_gate(self):
        self.started()
        self.assertIn("run gate", self.err("log", "3", "--complete", "ok", code=1))


class GateReadTest(Record):
    """AC-5: gate --read fingerprints the tree as it stands and marks no file."""

    def test_read_marks_nothing(self):
        (self.repo / "new.txt").write_text("n\n")
        self.assertNotIn("marked", self.out("gate", "--read", code=1))
        self.assertEqual(self.git("status", "--porcelain"), "?? new.txt")


class CountTest(Record):
    """AC-2: count takes a number from a command and keeps the command beside it."""

    def test_a_number(self):
        out = self.out("count", "printf ' 3 \\n'")
        self.assertEqual(out, "3 (from `printf ' 3 \\n'`)\n")
        self.assertEqual(self.read("counts.md"), out)

    def test_runs_from_the_top_and_accepts_a_failing_grep(self):
        (self.repo / "sub").mkdir()
        out = self.out("count", "grep -c absent src.txt", cwd=self.repo / "sub")
        self.assertEqual(out, "0 (from `grep -c absent src.txt`)\n")

    def test_anything_else_exits_1_and_shows_the_first_line(self):
        for command, first in (("printf 'a b\\nc\\n'", "a b"), ("printf '1\\n2\\n'", "1"), ("true", ""),
                               ("nothing-of-this-name", "nothing-of-this-name")):
            with self.subTest(command=command):
                self.assertIn(first, self.err("count", command, code=1))
        self.assertEqual(self.read("counts.md"), "")

    def test_pipefail_is_on(self):
        err = self.err("count", "false | echo 1")
        self.assertIn("exited 1", err)


class StampCommandTest(Record):
    """AC-2: stamp opens and closes the steps the script can't see."""

    def test_open_and_close_by_task_and_name(self):
        self.run_helper("stamp", "--open", "spec-check", "--task", "3")
        self.run_helper("stamp", "--open", "spec-check", "--task", "4")
        self.run_helper("stamp", "--close", "spec-check", "--task", "3")
        self.run_helper("stamp", "--close", "spec-check", "--task", "3", code=1)
        self.run_helper("stamp", "--open", "spec-check", "--task", "4", code=1)
        self.run_helper("stamp", "--close", "spec-check", "--task", "4")
        self.assertEqual(self.events("close"), [("3", "spec-check"), ("4", "spec-check")])

    def test_usage(self):
        self.run_helper("stamp", code=2)
        self.run_helper("stamp", "--open", "lunch", code=2)
        self.run_helper("stamp", "--open", "qa", "--close", "qa", code=2)
        self.run_helper("stamp", "--open", "qa")
        self.assertEqual(self.events("open"), [("-", "qa")])


def stamp_lines(*rows):
    out = core.HEADER + "\n"
    for second, task, step, event, took, detail in rows:
        at = "2027-01-01T%02d:%02d:%02d.000Z" % (10 + second // 3600, second % 3600 // 60, second % 60)
        out += "\t".join((at, task, step, event, "%.3f" % took, detail)) + "\n"
    return out


def task_rows(n, start, build, gate=5.0):
    """One task: base, a build of this many seconds, a gate call, and complete 100 s after it."""
    return [
        (start, n, "base", "call", 0.1, "exit=0"),
        (start + 10, n, "build", "open", 0, ""),
        (start + 10 + build, n, "build", "close", 0, ""),
        (start + 10 + build, n, "gate", "call", gate, "ran exit=0"),
        (start + 11 + build, n, "gate", "call", 50.0, "receipt exit=0"),
        (start + 110 + build, n, "log", "call", 0.1, "complete exit=0"),
    ]


COLUMNS = ("| Task | Working | Gate | build | test-copy | spec-check | test | fix | Session alone | Fix rounds "
           "| Plan rulings | Misread tests |")


class TimesTest(Record):
    """AC-3: times makes the table from stamps.tsv and the build log."""

    LOG = PLAN.replace("- Task 1: complete (from aaaaaaa; gate exit 0; done)\n",
                       "- Task 1: complete (from aaaaaaa; gate exit 0; fix rounds: 2; done)\n"
                       "- Task 2: complete (from bbbbbbb; gate exit 0; done)\n").replace(
        DECISIONS,
        "- Ruling (Task 1): a [R1; plan]\n- Ruling (Task 1, from Task 2): b [R2; plan; misread]\n"
        "- Ruling (Task 11): c [R3; plan]\n- qa pass: slices spec; 5 findings, 4 after merging.\n")

    def setUp(self):
        super().setUp()
        self.commit("plan.md", self.LOG, "log")
        self.base()

    def stamped(self, *rows):
        (self.work / "stamps.tsv").write_text(stamp_lines(*rows))

    def test_the_table_and_the_lines_under_it(self):
        rows = task_rows("1", 0, 100) + [
            # Owner time comes off Working; an overlapping step counts once against Session alone.
            (20, "1", "owner", "open", 0, ""), (50, "1", "owner", "close", 0, ""),
            (60, "1", "spec-check", "open", 0, ""), (130, "1", "spec-check", "close", 0, ""),
        ]
        rows += task_rows("2", 1000, 200) + task_rows("3", 2000, 900)
        self.stamped(*rows)
        out = self.out("times").split("\n")
        self.assertEqual(out[0], COLUMNS)
        self.assertEqual(out[2], "| 1 | 180 | 5 | 100 | 0 | 70 | 0 | 0 | 90 | 2 | 2 | 1 |")
        self.assertEqual(out[3], "| 2 | 310 | 5 | 200 | 0 | 0 | 0 | 0 | 110 | 0 | 0 | 0 |")
        self.assertEqual(out[4], "| 3 | 1010 | 5 | 900 | 0 | 0 | 0 | 0 | 110 | - | 0 | 0 |")
        self.assertEqual(out[5], "| median | 310 | 5 | 200 | 0 | 0 | 0 | 0 | 110 | 1 | 0 | 0 |")
        self.assertIn("Median working seconds per task: 310 (180 to 1010), 3 tasks.", out)
        self.assertIn("Findings in the final qa pass, after merging: 4.", out)
        self.assertIn("slow: Task 3, build, 900s (median of the others 150s)", out)
        self.assertEqual([line for line in out if line.startswith("slow:")], [out[-2]])

    def test_a_step_never_closed_shows_open(self):
        self.stamped((0, "3", "base", "call", 0.1, "exit=0"), (5, "3", "test", "open", 0, ""))
        out = self.out("times")
        self.assertIn("| 3 | open | 0 | 0 | 0 | 0 | open | 0 | open | - | 0 | 0 |", out)
        self.assertIn("Median working seconds per task: no completed task.", out)

    def test_write_replaces_an_earlier_table_and_goes_before_retro(self):
        self.stamped(*task_rows("1", 0, 100))
        self.run_helper("times", "--write")
        first = self.plan()
        self.assertLess(first.index("### From the qa pass"), first.index("### Where the time went"))
        self.assertLess(first.index("### Where the time went"), first.index("### Retro"))
        self.stamped(*task_rows("1", 0, 300))
        self.assertTrue(self.out("times", "--write").endswith("times: plan.md changed\n"))
        second = self.plan()
        self.assertEqual(second.count("### Where the time went"), 1)
        self.assertIn("| 1 | 410 |", second)
        self.assertNotIn("| 1 | 210 |", second)
        head, tail = self.LOG.split("### Retro")
        self.assertTrue(second.startswith(head))
        self.assertTrue(second.endswith("### Retro" + tail))

    def test_write_with_no_retro_goes_last(self):
        self.commit("plan.md", PLAN.split("### Retro")[0], "no retro")
        self.stamped(*task_rows("1", 0, 100))
        self.run_helper("times", "--write")
        self.assertTrue(self.plan().rstrip("\n").endswith("Findings in the final qa pass, after merging: not run."))

    def test_no_base_stamp_exits_1(self):
        self.stamped((0, "3", "brief", "call", 0.1, "exit=0"), (1, "3", "base", "call", 0.1, "exit=1"))
        self.assertIn("base", self.err("times", code=1))

    def test_a_real_run_fills_the_table(self):
        self.run_helper("brief", "3")
        self.run_helper("gate")
        self.run_helper("log", "3", "--complete", "ok")
        self.assertRegex(self.out("times"), r"\| 3 \| \d+ \| \d+ \| open \|")


GOOD = """# Plan

- **Source of truth:** `design.md` section 2, Part 1
- Checkout: the one the session runs in

### Task 1: One

- **Files:** `a.py`
- **Verify:** `/Users/me/repo/run` exits 0
- **Breaks for the testers:**
  - Break B1: the check is gone; should fail: the bad case
  - Guard G1: a good plan gives no line
- **Needs:** none
- **Weight:** foundation
- **Covers:**
  - AC-1: the first thing, which mentions AC-4

### Task 2: Two

- Files: `b.py`
- Verify: run it
- Needs: Task 1
- Weight: words
- Covers: none: groundwork for AC-4

```
- **Weight:** enormous
### Task 9: not a task
```

### 5. Testing Strategy

AC-1: Task 1; test
AC-2: later: round B

### 7. Checked Values

B1: worked out: the only fault goes unreported
G1: ran it (exit 0)

### 8. Rules Carried
"""

DESIGN = """# Design

## 1. Other

### Done when

- AC-9: another section's

## 2. This one

```
### Done when
- AC-8: fenced
```

### Done when

- AC-1: a thing
- AC-2: a later thing
- AC-3 (dropped 2027-01-01: no longer wanted): gone

## 3. After

- AC-7: outside
"""


class LintTest(Record):
    """AC-4: lint reports each fault on a plan built to have it, and nothing on a good one."""

    def setUp(self):
        super().setUp()
        (self.repo / "design.md").write_text(DESIGN)

    def lint(self, text, *args, code=1):
        (self.repo / "p.md").write_text(text)
        return self.out("lint", "p.md", *args, code=code).splitlines()

    def fault(self, old, new, *expected):
        self.assertEqual(GOOD.count(old), 1, old)
        self.assertEqual(self.lint(GOOD.replace(old, new)),
                         [*expected, "lint: %d faults" % len(expected)])

    def test_a_faultless_plan_gives_no_lint_line(self):
        self.assertEqual(self.lint(GOOD, code=0), ["lint: no faults"])

    def test_missing_fields(self):
        for name, line in (("Files", "- **Files:** `a.py`\n"), ("Verify", "- **Verify:** `/Users/me/repo/run` exits 0\n"),
                           ("Needs", "- **Needs:** none\n"), ("Weight", "- **Weight:** foundation\n")):
            with self.subTest(name=name):
                self.fault(line, "", f"Task 1: no {name} line")

    def test_missing_covers(self):
        self.fault("- Covers: none: groundwork for AC-4\n", "", "Task 2: no Covers line")

    def test_bad_weight(self):
        self.fault("- Weight: words\n", "- Weight: light\n",
                   "Task 2: Weight is light, not words, contract or foundation")

    def test_bad_needs(self):
        for value, text in (("Task 2", "Task 2: Needs Task 2, which isn't an earlier task"),
                            ("Task 7", "Task 2: Needs Task 7, which isn't an earlier task"),
                            ("the first", "Task 2: Needs is neither none nor a list of tasks: the first")):
            with self.subTest(value=value):
                self.fault("- Needs: Task 1\n", f"- Needs: {value}\n", text)

    def test_no_checked_values_heading(self):
        self.fault("### 7. Checked Values\n", "### 7. Values\n", "no Checked Values heading")

    def test_a_label_without_its_checked_value(self):
        self.fault("B1: worked out: the only fault goes unreported\n", "B1: probably\n",
                   "Task 1: Break B1 has no line in Checked Values")
        self.fault("G1: ran it (exit 0)\n", "", "Task 1: Guard G1 has no line in Checked Values")
        self.assertEqual(self.lint(GOOD.replace("G1: ran it (exit 0)", "G1: not tried: why"), code=0),
                         ["lint: no faults"])

    def test_a_label_used_twice(self):
        self.fault("- Files: `b.py`\n", "- Files: `b.py`\n- Guard G1: again\n", "Task 2: Guard G1 is used twice")

    def test_a_break_without_should_fail(self):
        self.fault("; should fail: the bad case", "", "Task 1: Break B1 has no '; should fail: ' part")
        wrapped = GOOD.replace("; should fail: the bad case", ";\n    should fail: the bad case")
        self.assertEqual(self.lint(wrapped, code=0), ["lint: no faults"])

    def test_a_disk_path_needs_a_checkout_line(self):
        no_line = GOOD.replace("- Checkout: the one the session runs in\n", "")
        self.assertEqual(self.lint(no_line),
                         ["line 8: /Users/me is on one machine, and the plan has no Checkout: line",
                          "lint: 1 faults"])
        for path in ("/home/a", "/root/a", "/private/a", "/Volumes/a"):
            with self.subTest(path=path):
                fenced = no_line.replace("`/Users/me/repo/run`", "run") + f"\n```\ncd {path}\n```\n"
                self.assertIn(path, self.lint(fenced)[0])
        plain = no_line.replace("`/Users/me/repo/run`", "run") + (
            "Work dir: /home/a/b\n`/home` `docs/home/x` `<work>/root/x` `~/private/y` `$X/home/z`\n")
        self.assertEqual(self.lint(plain, code=0), ["lint: no faults"])

    def test_an_id_nobody_covers(self):
        self.fault("AC-2: later: round B\n", "AC-2: Task 2; test\n", "AC-2: on no Covers line")
        self.assertEqual(self.lint(GOOD.replace("AC-2: later: round B", "AC-2: dropped"), code=0),
                         ["lint: no faults"])
        covered = GOOD.replace("AC-2: later: round B\n", "").replace(
            "- Covers: none: groundwork for AC-4\n", "- Covers: AC-2\n")
        self.assertEqual(self.lint(covered, code=0), ["lint: no faults"])

    def test_design_from_the_options(self):
        (self.repo / "other.md").write_text("## 4. X\n\n### Done when\n\n- AC-5: x\n")
        out = self.lint(GOOD, "--design", "other.md", "--section", "4")
        self.assertEqual(out, ["AC-5: on no Covers line", "lint: 1 faults"])
        self.run_helper("lint", "p.md", "--design", "other.md", code=2)

    def test_a_design_that_cannot_be_used_is_one_fault_and_the_rest_is_checked(self):
        """R18."""
        text = GOOD.replace("- Weight: words\n", "- Weight: light\n")
        weight = "Task 2: Weight is light, not words, contract or foundation"
        for args, why in ((("no.md", "4"), "can't read the design: no.md"),
                          (("design.md", "8"), "no section 8 in the design: design.md")):
            with self.subTest(args=args):
                out = self.lint(text, "--design", args[0], "--section", args[1])
                self.assertEqual(out, [weight, f"design: {why}: ids not checked", "lint: 2 faults"])

    def test_no_design_named(self):
        text = GOOD.replace("`design.md` section 2, Part 1", "the notes")
        text = text.replace("- Covers: none: groundwork for AC-4\n", "")
        self.assertEqual(self.lint(text, code=0), ["no design named: ids not checked", "lint: no faults"])

    def test_the_section_sign_names_a_design_too(self):
        text = GOOD.replace("`design.md` section 2", "`design.md` §2")
        self.assertEqual(self.lint(text, code=0), ["lint: no faults"])

    def test_a_plan_with_no_task_and_a_plan_that_cannot_be_read(self):
        self.assertIn("no tasks: no 'Task N' heading", self.lint("# Plan\n"))
        self.run_helper("lint", "none.md", code=2)

    def test_lint_makes_the_work_folder(self):
        (self.repo / "p.md").write_text(GOOD)
        self.run_helper("lint", "p.md", work=self.tmp / "new")
        self.assertTrue((self.tmp / "new" / "stamps.tsv").exists())

    def test_this_rounds_plan(self):
        plan = ROOT / "docs" / "plans" / "2027-01-01-twice-as-fast-round-a.md"
        done = core.helper(["lint", str(plan), "--work", str(self.work)], ROOT, self.env)
        self.assertEqual((done.returncode, done.stdout), (0, b"lint: no faults\n"), done.stderr)


class BreakRunTest(Record):
    """AC-2: break-run knows the files were broken, and that they were put back."""

    def start(self):
        self.run_helper("break-run", "--start", "src.txt")

    def broken(self):
        (self.repo / "src.txt").write_text("broken\n")

    def test_the_three_forms(self):
        self.start()
        record = json.loads((self.work / "break.json").read_text())
        self.assertIn(hashlib.sha256(b"one\n").hexdigest(), json.dumps(record))
        self.broken()
        out = self.out("break-run", "--run", "cat src.txt; exit 7", code=7)
        self.assertEqual(out, "broken\nbreak exit=7\n")
        self.assertFalse((self.work / "receipts").exists())
        (self.repo / "src.txt").write_text("one\n")
        self.run_helper("break-run", "--end")
        self.assertFalse((self.work / "break.json").exists())

    def test_end_names_a_file_that_was_not_restored(self):
        """--end exits 1 while the file differs, and keeps the record."""
        self.start()
        self.broken()
        self.assertIn("src.txt", self.err("break-run", "--end", code=1))
        self.assertTrue((self.work / "break.json").exists())

    def test_start_twice_exits_1(self):
        self.start()
        self.broken()
        self.run_helper("break-run", "--start", "plan.md", "src.txt", code=1)
        self.assertEqual(len(json.loads((self.work / "break.json").read_text())["files"]), 1)
        self.run_helper("break-run", "--start", "plan.md")

    def test_start_of_a_file_that_cannot_be_read_exits_2(self):
        self.run_helper("break-run", "--start", "nope", code=2)

    def test_run_without_start_exits_2(self):
        self.run_helper("break-run", "--run", "true", code=2)
        self.run_helper("break-run", "--end", code=1)

    def test_run_on_unbroken_files_exits_1_and_runs_nothing(self):
        self.start()
        self.run_helper("break-run", "--run", "touch ran", code=1)
        self.assertFalse((self.repo / "ran").exists())

    def test_stop_at_first_failure_flags_are_refused(self):
        self.start()
        self.broken()
        for flag in ("-x", "--exitfirst", "--maxfail=1", "--maxfail 1", "-failfast", "--failfast",
                     "--fail-fast", "--bail", "--bail=2"):
            with self.subTest(flag=flag):
                self.run_helper("break-run", "--run", f"touch ran; true {flag}", code=2)
                self.run_helper("break-run", "--run", f"bash -c 'touch ran; true {flag}'", code=2)
        self.assertFalse((self.repo / "ran").exists())
        self.run_helper("break-run", "--run", "echo -xq --bailout a-x")

    def test_build_folder_is_quoted_and_cleared(self):
        work = self.tmp / "a b"
        work.mkdir()
        self.run_helper("break-run", "--clear", work=work, code=1)
        self.run_helper("break-run", "--start", "src.txt", work=work)
        self.broken()
        self.run_helper("break-run", "--run", "touch {build}/one {build}/two", work=work)
        self.assertEqual(sorted(os.listdir(work / "break-build")), ["one", "two"])
        self.run_helper("break-run", "--clear", work=work)
        self.assertFalse((work / "break-build").exists())

    def test_clear_refuses_a_link(self):
        keep = self.tmp / "keep"
        keep.mkdir()
        (keep / "f").write_text("f\n")
        os.symlink(keep, self.work / "break-build")
        self.assertIn("link", self.err("break-run", "--clear", code=1))
        self.assertTrue((keep / "f").exists())

    def test_timeout(self):
        self.start()
        self.broken()
        out = self.out("break-run", "--run", "sleep 30", "--timeout", "0.2", code=124)
        self.assertEqual(out, "break exit=124 (timed out after 0.2s)\n")


if __name__ == "__main__":
    unittest.main()
