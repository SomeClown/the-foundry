"""Tests for evals-expensive/run_big_sweep.py, the runner for the big sweep read in parts.

No real `claude` starts here: the full form runs with a fake `claude` first on PATH, and each test that runs it asserts the fake ran.
Every transcript is a literal, and every file a test makes is in its own temp folder. Standard library only; runs on Python 3.9.
"""

import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "evals-expensive" / "run_big_sweep.py"
PROMPT = ROOT / "evals-expensive" / "big-sweep-in-parts" / "prompt.md"
INVESTIGATE = "the-foundry:investigate"
READER = "the-foundry:file-reader"

SAVE_SENTENCE = ("Each time investigate returns a report, save it, complete and word for word, to `parts/part-<n>.md` (n counting from 1) with the "
                 "Write tool before you do anything else. If a result arrives as a preview with the full text saved to a file, read that file "
                 "and save the full text.")
SAVE_INSTEAD = "If a result arrives as a preview with the full text saved to a file, read that file."
REPLY_SENTENCE = "When you're finished, reply with one line per saved file: its path and the report's first line."
REPLY_INSTEAD = "When you're finished, reply with one line per report: its first line."

REPORTS = ["SWEEP IN PARTS: 1 areas not read\n\n# Report (part 1)\nINVESTIGATE REPORT ENDS",
           "SWEEP IN PARTS: 1 areas not read\n\n# Report (part 2)\n  - nested\nINVESTIGATE REPORT ENDS",
           "SWEEP IN PARTS: 0 areas not read\n\n# Report (part 3)\nINVESTIGATE REPORT ENDS"]


def load_module():
    spec = importlib.util.spec_from_file_location("run_big_sweep_under_test", str(SCRIPT))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def started(task_id, kind, prompt, depth):
    return {"type": "system", "subtype": "task_started", "task_id": task_id, "tool_use_id": "toolu_" + task_id, "subagent_type": kind,
            "prompt": prompt, "spawn_depth": depth}


def returned(task_id, text, persisted=False):
    if persisted:
        block = {"type": "tool_result", "tool_use_id": "toolu_" + task_id,
                 "content": "<persisted-output>\nOutput too large (49.4KB). Full output saved to: /tmp/nowhere/x.json\n</persisted-output>"}
        return {"type": "user", "parent_tool_use_id": None, "message": {"content": [block]},
                "tool_use_result": {"content": [{"type": "text", "text": text}]}}
    body = "\n".join("  " + line for line in text.split("\n"))
    block = {"type": "tool_result", "tool_use_id": "toolu_" + task_id, "content": [{"type": "text", "text": body + "\nagentId: a1 (use SendMessage)"}]}
    return {"type": "user", "parent_tool_use_id": None, "message": {"content": [block]}}


def events():
    return [started("r1", READER, "Read `a.py`.", 3),
            started("t1", INVESTIGATE, "Look.", 1), returned("t1", REPORTS[0]),
            started("t2", INVESTIGATE, "CONTINUE SWEEP\nProject: p", 1), returned("t2", REPORTS[1], persisted=True),
            started("t3", INVESTIGATE, "CONTINUE SWEEP\nProject: p", 1), returned("t3", REPORTS[2])]


def jsonl(items, extra=()):
    return "\n".join([json.dumps(e) for e in items] + list(extra)) + "\n"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.root = self.base / "sweeps"

    def run_script(self, *args, env=None):
        done = subprocess.run([sys.executable, str(SCRIPT)] + [str(a) for a in args], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", env=env)
        return done.returncode, done.stdout + done.stderr

    def transcript(self, extra=()):
        path = self.base / "run.jsonl"
        path.write_text(jsonl(events(), extra), encoding="utf-8")
        return path

    def rescore(self, *extra, transcript=None, label="t1"):
        fixture = self.base / "fixture"
        fixture.mkdir(exist_ok=True)
        return self.run_script("--label=" + label, "--transcript", transcript or self.transcript(), "--repo", fixture, "--root", self.root, *extra)

    def driving(self, texts):
        folder = self.base / "driving"
        folder.mkdir()
        for name, text in texts.items():
            (folder / name).write_text(text, encoding="utf-8")
        return folder


class PromptTest(unittest.TestCase):
    def test_both_cut_sentences_are_in_the_prompt_file_today(self):
        # a later edit of the prompt fails here instead of quietly running with saves
        text = PROMPT.read_text(encoding="utf-8")
        self.assertIn(SAVE_SENTENCE, text)
        self.assertIn(REPLY_SENTENCE, text)

    def test_the_prompt_is_the_lines_after_the_second_rule_line(self):
        got = load_module().prompt_text(PROMPT.read_text(encoding="utf-8"))
        self.assertTrue(got.lstrip().startswith("You're the session a user is working in"), got[:80])
        self.assertTrue(got.endswith("quote that reference word for word next to the gotcha.\""), got[-80:])
        self.assertNotIn("max_turns", got)

    def test_without_saves_the_derived_prompt_holds_neither_save_instruction(self):
        mod = load_module()
        got = mod.derived_prompt(PROMPT.read_text(encoding="utf-8"), with_saves=False)
        self.assertNotIn("parts/part-", got)
        self.assertNotIn("Write tool", got)
        self.assertIn(SAVE_INSTEAD, got)
        self.assertIn(REPLY_INSTEAD, got)

    def test_with_saves_the_prompt_is_unchanged(self):
        mod = load_module()
        text = PROMPT.read_text(encoding="utf-8")
        got = mod.derived_prompt(text, with_saves=True)
        self.assertIn(SAVE_SENTENCE, got)
        self.assertIn(REPLY_SENTENCE, got)

    def test_a_prompt_missing_either_sentence_is_cant_run(self):
        mod = load_module()
        text = PROMPT.read_text(encoding="utf-8")
        for gone in (SAVE_SENTENCE, REPLY_SENTENCE):
            with self.subTest(gone=gone[:20]):
                with self.assertRaises(mod.CantRun):
                    mod.derived_prompt(text.replace(gone, "x"), with_saves=False)


class LabelAndRootTest(Base):
    def test_bad_labels_are_refused_and_nothing_is_made(self):
        for label in ["", "-x", ".x", "a/b", "a b", "a..b", "x" * 65, "a;b", "a\nb"]:
            with self.subTest(label=label):
                code, out = self.rescore(label=label)
                self.assertEqual(code, 2, out)
                self.assertTrue(out.startswith("CAN'T RUN: "), out)
                self.assertFalse(self.root.exists())

    def test_good_labels_are_accepted_by_the_pattern(self):
        mod = load_module()
        for label in ["c-3", "A", "a.b_c-9", "x" * 64]:
            with self.subTest(label=label):
                self.assertEqual(mod.checked_label(label), label)

    def test_a_relative_root_is_refused(self):
        code, out = self.rescore("--root", "relative/sweeps")
        self.assertEqual(code, 2, out)
        self.assertIn("CAN'T RUN: ", out)

    def test_a_symlink_root_is_refused(self):
        target = self.base / "real"
        target.mkdir(mode=0o700)
        self.root.symlink_to(target)
        code, out = self.rescore()
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("CAN'T RUN: "), out)
        self.assertEqual(os.listdir(target), [])

    def test_a_world_or_group_writable_root_is_refused(self):
        for mode in (0o777, 0o770, 0o722):
            with self.subTest(mode=oct(mode)):
                root = self.base / ("w%o" % mode)
                root.mkdir()
                os.chmod(root, mode)
                code, out = self.run_script("--label", "t1", "--transcript", self.transcript(), "--repo", self.base, "--root", root)
                self.assertEqual(code, 2, out)
                self.assertTrue(out.startswith("CAN'T RUN: "), out)
                self.assertEqual(os.listdir(root), [])

    def test_a_root_that_is_a_file_is_refused(self):
        self.root.write_text("x", encoding="utf-8")
        code, out = self.rescore()
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("CAN'T RUN: "), out)

    def test_a_root_owned_by_someone_else_is_refused(self):
        mod = load_module()
        self.root.mkdir(mode=0o700)
        with mock.patch.object(mod.os, "getuid", return_value=os.getuid() + 1):
            with self.assertRaises(mod.CantRun):
                mod.checked_root(str(self.root))

    def test_a_missing_root_is_made_with_mode_0o700(self):
        mod = load_module()
        got = mod.checked_root(str(self.root))
        self.assertEqual(got, os.path.realpath(str(self.root)))
        self.assertEqual(stat.S_IMODE(os.stat(got).st_mode), 0o700)

    def test_a_root_under_a_symlinked_parent_is_resolved_not_refused(self):
        mod = load_module()
        real = self.base / "real"
        real.mkdir()
        link = self.base / "link"
        link.symlink_to(real)
        got = mod.checked_root(str(link / "sweeps"))
        self.assertEqual(got, os.path.join(os.path.realpath(str(real)), "sweeps"))

    def test_the_root_defaults_from_the_environment_variable_then_tmp(self):
        mod = load_module()
        with mock.patch.dict(os.environ, {"FOUNDRY_SWEEP_ROOT": "/elsewhere/sweeps"}):
            self.assertEqual(mod.default_root(), "/elsewhere/sweeps")
        with mock.patch.dict(os.environ, {}):
            os.environ.pop("FOUNDRY_SWEEP_ROOT", None)
            self.assertEqual(mod.default_root(), "/tmp/foundry-sweeps")


class RescoreTest(Base):
    def test_a_saved_run_is_rescored_and_the_summary_is_printed(self):
        # AC-3
        driving = self.driving({"part-%d.md" % (i + 1): REPORTS[i] + "\n" for i in range(3)})
        code, out = self.rescore("--saved-parts", driving)
        lines = out.splitlines()
        self.assertEqual(code, 2, out)   # the fixture is an empty folder, so check_parts can't score it
        self.assertIn("session exit: not run", lines)
        self.assertTrue(any(l.startswith("seconds: ") for l in lines), out)
        self.assertIn("parts written: 3 (1 from tool_use_result)", lines)
        self.assertTrue(any(l.startswith("verdict: CAN'T CHECK: ") and l.endswith("(check exit 2)") for l in lines), out)
        self.assertIn("limit: 0 safeguard: 0", lines)
        self.assertIn("NOTE: the driving session's parts: same in all 3", lines)
        saved = self.root / "parts-t1"
        self.assertEqual(sorted(os.listdir(saved)), ["part-1.md", "part-2.md", "part-3.md"])
        self.assertEqual((saved / "part-2.md").read_text(encoding="utf-8"), REPORTS[1] + "\n")
        self.assertFalse((self.root / "loop-t1").exists())
        self.assertFalse((self.root / "loop-t1.jsonl").exists())

    def test_the_limit_and_safeguard_counts_come_from_the_transcript(self):
        extra = ["a spend limit line", "another spend limit", "safeguards flagged here", "the safety classifier said", "plain"]
        code, out = self.rescore(transcript=self.transcript(extra))
        self.assertIn("limit: 2 safeguard: 2", out.splitlines())

    def test_the_driving_sessions_parts_are_compared_by_non_blank_lines(self):
        same = {"part-%d.md" % (i + 1): "\n\n" + REPORTS[i].replace("\n", "  \n\n") + "\n\n" for i in range(3)}
        code, out = self.rescore("--saved-parts", self.driving(same))
        self.assertIn("NOTE: the driving session's parts: same in all 3", out.splitlines())

    def test_a_part_that_differs_missing_or_no_folder_is_named(self):
        texts = {"part-%d.md" % (i + 1): REPORTS[i] + "\n" for i in range(3)}
        cases = []
        differs = dict(texts, **{"part-2.md": REPORTS[1] + "\nan extra line\n"})
        missing = {k: v for k, v in texts.items() if k != "part-3.md"}
        for n, (want, files) in enumerate([("part-2.md differs", differs), ("part-3.md missing", missing)]):
            with self.subTest(want=want):
                self.setUp()
                code, out = self.rescore("--saved-parts", self.driving(files))
                self.assertIn("NOTE: the driving session's parts: " + want, out.splitlines())
        self.setUp()
        code, out = self.rescore("--saved-parts", self.base / "nowhere")
        self.assertIn("NOTE: the driving session's parts: no parts folder", out.splitlines())

    def test_a_driving_part_that_is_not_a_regular_file_counts_as_missing(self):
        outside = self.base / "outside.md"
        outside.write_text(REPORTS[0], encoding="utf-8")
        for kind in ("symlink", "fifo", "folder"):
            with self.subTest(kind=kind):
                self.setUp()
                driving = self.driving({"part-2.md": REPORTS[1], "part-3.md": REPORTS[2]})
                target = driving / "part-1.md"
                if kind == "symlink":
                    target.symlink_to(outside)
                elif kind == "fifo":
                    os.mkfifo(str(target))
                else:
                    target.mkdir()
                done = subprocess.run([sys.executable, str(SCRIPT), "--label=t1", "--transcript", str(self.transcript()), "--repo", str(self.base),
                                       "--saved-parts", str(driving), "--root", str(self.root)], capture_output=True, text=True, timeout=60)
                self.assertIn("NOTE: the driving session's parts: part-1.md missing", done.stdout.splitlines())
                outside.write_text(REPORTS[0], encoding="utf-8")

    def test_a_transcript_text_that_is_null_or_a_number_is_cant_save_and_the_summary_still_prints(self):
        for bad in (None, 7):
            with self.subTest(text=bad):
                self.setUp()
                block = {"type": "tool_result", "tool_use_id": "toolu_t1", "content": [{"type": "text", "text": bad}]}
                items = events()
                items[2] = {"type": "user", "parent_tool_use_id": None, "message": {"content": [block]}}
                path = self.base / "bad.jsonl"
                path.write_text(jsonl(items), encoding="utf-8")
                code, out = self.rescore(transcript=path)
                lines = out.splitlines()
                self.assertTrue(any(l.startswith("CAN'T SAVE: TypeError: ") for l in lines), out)
                self.assertNotIn("internal error", out)
                self.assertIn("session exit: not run", lines)
                self.assertTrue(any(l.startswith("verdict: ") for l in lines), out)
                self.assertTrue(any(l.startswith("NOTE: the driving session's parts: ") for l in lines), out)

    def test_every_summary_line_prints_under_a_strict_ascii_stdout(self):
        # the child runs with a strict ascii stdout and a stand-in checker whose first line holds a non-ASCII character
        code_text = (
            "import sys\n"
            "sys.argv = ['run_big_sweep.py'] + sys.argv[1:]\n"
            "import importlib.util\n"
            "spec = importlib.util.spec_from_file_location('rbs', %r)\n"
            "mod = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(mod)\n"
            "mod.run_checker = lambda argv: (1, 'LOOP FAILED caf\\u00e9 \\ud800\\n')\n"
            "sys.exit(mod.main(sys.argv[1:]))\n" % str(SCRIPT))
        fixture = self.base / "caf\u00e9"
        fixture.mkdir()
        done = subprocess.run([sys.executable, "-c", code_text, "--label=t1", "--transcript", str(self.transcript()), "--repo", str(fixture),
                               "--root", str(self.root)], capture_output=True, text=True, encoding="utf-8", errors="replace",
                              env=dict(os.environ, PYTHONIOENCODING="ascii:strict"))
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("verdict: LOOP FAILED caf\\xe9 \\ud800 (check exit 1)", done.stdout.splitlines())
        self.assertIn("limit: 0 safeguard: 0", done.stdout.splitlines())

    def test_without_saved_parts_the_fixtures_parts_folder_is_used(self):
        fixture = self.base / "fixture"
        (fixture / "parts").mkdir(parents=True)
        for i in range(3):
            (fixture / "parts" / ("part-%d.md" % (i + 1))).write_text(REPORTS[i], encoding="utf-8")
        code, out = self.rescore()
        self.assertIn("NOTE: the driving session's parts: same in all 3", out.splitlines())

    def test_an_existing_parts_folder_is_refused_unless_forced(self):
        (self.root).mkdir(mode=0o700)
        old = self.root / "parts-t1"
        old.mkdir()
        (old / "part-9.md").write_text("old\n", encoding="utf-8")
        code, out = self.rescore()
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("CAN'T RUN: "), out)
        self.assertTrue((old / "part-9.md").exists())
        code, out = self.rescore("--force")
        self.assertIn("parts written: 3 (1 from tool_use_result)", out.splitlines())
        self.assertEqual(sorted(os.listdir(old)), ["part-1.md", "part-2.md", "part-3.md"])

    def test_force_refuses_a_path_that_is_a_symlink(self):
        self.root.mkdir(mode=0o700)
        victim = self.base / "victim"
        victim.mkdir()
        (victim / "keep.txt").write_text("keep", encoding="utf-8")
        (self.root / "parts-t1").symlink_to(victim)
        code, out = self.rescore("--force")
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("CAN'T RUN: "), out)
        self.assertTrue((victim / "keep.txt").exists())

    def test_a_transcript_with_no_top_level_result_still_prints_the_summary(self):
        path = self.base / "empty.jsonl"
        path.write_text(jsonl([started("r1", READER, "Read `a.py`.", 3)]), encoding="utf-8")
        code, out = self.rescore(transcript=path)
        self.assertIn("parts written: 0 (0 from tool_use_result)", out.splitlines())
        self.assertNotIn("Traceback", out)

    def test_the_two_forms_do_not_mix(self):
        for args in (["--with-saves"], ["--plugin-dir", str(self.base)]):
            with self.subTest(args=args):
                code, out = self.rescore(*args)
                self.assertEqual(code, 2, out)
                self.assertTrue(out.startswith("CAN'T RUN: "), out)
        code, out = self.run_script("--label", "t1", "--root", self.root)
        self.assertEqual(code, 2, out)
        code, out = self.run_script("--label", "t1", "--plugin-dir", self.base / "missing", "--root", self.root)
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("CAN'T RUN: "), out)


FAKE_CLAUDE = """#!/bin/sh
printf '%s\\n' "$@" > "$FAKE_CLAUDE_ARGV"
pwd > "$FAKE_CLAUDE_CWD"
echo "a line for stderr" >&2
if [ -n "$FAKE_CLAUDE_PLANT" ]; then ln -s "$FAKE_CLAUDE_PLANT" ../parts-f1; fi
cat "$FAKE_CLAUDE_TRANSCRIPT"
exit 3
"""


class FullFormTest(Base):
    def setUp(self):
        super().setUp()
        self.bin = self.base / "bin"
        self.bin.mkdir()
        fake = self.bin / "claude"
        fake.write_text(FAKE_CLAUDE, encoding="utf-8")
        fake.chmod(0o755)
        self.argv = self.base / "argv.txt"
        self.cwd = self.base / "cwd.txt"
        self.plugin = self.base / "plugin"
        self.plugin.mkdir()
        run = self.base / "fake-run.jsonl"
        run.write_text(jsonl(events()), encoding="utf-8")
        self.env = dict(os.environ, PATH=str(self.bin) + os.pathsep + os.environ.get("PATH", ""), FAKE_CLAUDE_ARGV=str(self.argv),
                        FAKE_CLAUDE_CWD=str(self.cwd), FAKE_CLAUDE_TRANSCRIPT=str(run))

    def full(self, *extra):
        return self.run_script("--label", "f1", "--plugin-dir", self.plugin, "--root", self.root, *extra, env=self.env)

    def test_the_fake_runs_without_write_and_the_summary_is_printed(self):
        # AC-3
        code, out = self.full()
        self.assertTrue(self.argv.exists(), "the fake claude never ran:\n" + out)
        argv = self.argv.read_text(encoding="utf-8").split("\n")
        self.assertEqual(argv[0], "-p")
        self.assertNotIn("Write tool", argv[1])
        self.assertNotIn("parts/part-", argv[1])
        flags = argv[2:]
        self.assertEqual(flags[flags.index("--allowedTools") + 1], "Agent,Read,Glob,Grep,Bash")
        self.assertEqual(flags[flags.index("--plugin-dir") + 1], str(self.plugin))
        self.assertEqual(flags[flags.index("--setting-sources") + 1], "project")
        self.assertEqual(flags[flags.index("--model") + 1], "sonnet")
        self.assertEqual(flags[flags.index("--output-format") + 1], "stream-json")
        self.assertIn("--verbose", flags)
        self.assertEqual(os.path.realpath(self.cwd.read_text(encoding="utf-8").strip()), os.path.join(os.path.realpath(str(self.root)), "loop-f1"))
        lines = out.splitlines()
        self.assertIn("session exit: 3", lines)
        self.assertTrue(any(l.startswith("seconds: ") for l in lines), out)
        self.assertIn("parts written: 3 (1 from tool_use_result)", lines)
        self.assertTrue(any(l.startswith("verdict: ") and "(check exit " in l for l in lines), out)
        self.assertIn("limit: 0 safeguard: 0", lines)
        self.assertIn("NOTE: the driving session's parts: no parts folder", lines)
        root = os.path.realpath(str(self.root))
        self.assertEqual(sorted(os.listdir(root)), ["loop-f1", "loop-f1.jsonl", "loop-f1.stderr", "parts-f1"])
        self.assertIn("a line for stderr", Path(root, "loop-f1.stderr").read_text(encoding="utf-8"))
        self.assertTrue(Path(root, "loop-f1", "bin", "git").exists(), "the scaffold did not run in the fixture")
        self.assertEqual(code, int([l for l in lines if l.startswith("verdict: ")][0].rsplit("check exit ", 1)[1].rstrip(")")))

    def test_with_saves_the_prompt_is_whole_and_write_is_allowed(self):
        code, out = self.full("--with-saves")
        self.assertTrue(self.argv.exists(), "the fake claude never ran:\n" + out)
        argv = self.argv.read_text(encoding="utf-8").split("\n")
        self.assertIn(SAVE_SENTENCE, "\n".join(argv))
        self.assertEqual(argv[argv.index("--allowedTools") + 1], "Agent,Read,Glob,Grep,Bash,Write")

    def test_an_existing_path_is_refused_without_force_and_the_fake_never_runs(self):
        self.root.mkdir(mode=0o700)
        (self.root / "loop-f1.jsonl").write_text("old", encoding="utf-8")
        code, out = self.full()
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("CAN'T RUN: "), out)
        self.assertFalse(self.argv.exists())
        self.assertEqual((self.root / "loop-f1.jsonl").read_text(encoding="utf-8"), "old")

    def test_force_replaces_exactly_the_four_paths(self):
        self.root.mkdir(mode=0o700)
        (self.root / "loop-f1").mkdir()
        (self.root / "loop-f1" / "stale.txt").write_text("old", encoding="utf-8")
        (self.root / "loop-f1.jsonl").write_text("old", encoding="utf-8")
        (self.root / "loop-other.jsonl").write_text("keep", encoding="utf-8")
        code, out = self.full("--force")
        self.assertTrue(self.argv.exists(), out)
        self.assertFalse((self.root / "loop-f1" / "stale.txt").exists())
        self.assertEqual((self.root / "loop-other.jsonl").read_text(encoding="utf-8"), "keep")
        self.assertIn("parts written: 3 (1 from tool_use_result)", out.splitlines())

    def test_a_parts_path_that_appeared_while_the_session_ran_is_never_written_through(self):
        outside = self.base / "outside"
        outside.mkdir()
        self.env["FAKE_CLAUDE_PLANT"] = str(outside)
        code, out = self.full()
        self.assertTrue(self.argv.exists(), out)
        self.assertEqual(os.listdir(outside), [], out)
        lines = out.splitlines()
        root = os.path.realpath(str(self.root))
        self.assertIn("CAN'T SAVE: %s appeared while the session ran; nothing written there" % os.path.join(root, "parts-f1"), lines)
        self.assertIn("parts written: 0 (0 from tool_use_result)", lines)
        self.assertEqual(code, 2, out)
        self.assertTrue(any(l.startswith("verdict: ") and l.endswith("(check exit 2)") for l in lines), out)

    def test_a_claude_that_is_not_installed_is_cant_run(self):
        (self.bin / "claude").unlink()
        env = dict(self.env, PATH=str(self.bin) + ":/usr/bin:/bin")
        done = subprocess.run([sys.executable, str(SCRIPT), "--label", "f1", "--plugin-dir", str(self.plugin), "--root", str(self.root)],
                              capture_output=True, text=True, env=env)
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertTrue(done.stdout.startswith("CAN'T RUN: "), done.stdout)


if __name__ == "__main__":
    unittest.main()
