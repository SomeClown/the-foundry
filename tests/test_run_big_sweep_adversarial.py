"""Adversarial round on Task 3 of the steadier-measuring batch: evals-expensive/run_big_sweep.py.

Refusals (labels, roots) run in this process, because they stop before anything starts. Every run that starts a session uses a temp copy of the
scripts (so a stub scaffold and an altered prompt.md can stand in) and a fake `claude` first on PATH; each such test asserts the fake ran, or
that it did not. FOUNDRY_SWEEP_ROOT and HOME point into the test's own temp folder, so no test can touch /tmp/foundry-sweeps or a real ~/.claude.
Standard library only; runs on Python 3.9.

Tests named test_today_... pin a limit the brief does not forbid, so a change to it shows up.
"""

import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
EXP = ROOT / "evals-expensive"
INVESTIGATE = "the-foundry:investigate"
READER = "the-foundry:file-reader"

SAVE_SENTENCE = ("Each time investigate returns a report, save it, complete and word for word, to `parts/part-<n>.md` (n counting from 1) with the "
                 "Write tool before you do anything else. If a result arrives as a preview with the full text saved to a file, read that file "
                 "and save the full text.")
SAVE_INSTEAD = "If a result arrives as a preview with the full text saved to a file, read that file."
REPLY_SENTENCE = "When you're finished, reply with one line per saved file: its path and the report's first line."
REPLY_INSTEAD = "When you're finished, reply with one line per report: its first line."

FAKE = """#!%s
import json, os, signal, sys, time
rec = {"argv": sys.argv[1:], "cwd": os.getcwd(), "sentinel": os.environ.get("SWEEP_TEST_SENTINEL")}
open(os.environ["FAKE_REC"], "w").write(json.dumps(rec))
sys.stderr.write(os.environ.get("FAKE_STDERR", ""))
plant = os.environ.get("FAKE_PLANT")
if plant:
    kind, outside = plant.split("|")
    parts = os.path.join(os.path.dirname(os.getcwd()), "parts-f1")
    if kind == "dangling":
        os.symlink(os.path.join(outside, "not-there"), parts)
    elif kind == "dirlink":
        os.symlink(outside, parts)
    elif kind == "file":
        open(parts, "w").write("planted")
    elif kind == "empty":
        os.mkdir(parts)
    elif kind == "hardlink":
        os.mkdir(parts)
        os.link(os.path.join(outside, "victim.txt"), os.path.join(parts, "part-1.md"))
    elif kind == "parentlink":
        fixture = os.getcwd()
        os.chdir(os.path.dirname(fixture))
        os.rename(fixture, fixture + ".moved")
        os.symlink(outside, fixture)
if os.environ.get("FAKE_SLEEP"):
    time.sleep(float(os.environ["FAKE_SLEEP"]))
src = os.environ.get("FAKE_TRANSCRIPT")
if src:
    sys.stdout.buffer.write(open(src, "rb").read())
    sys.stdout.flush()
if os.environ.get("FAKE_KILL"):
    os.kill(os.getpid(), signal.SIGKILL)
sys.exit(int(os.environ.get("FAKE_EXIT", "0")))
""" % sys.executable

STUB_SCAFFOLD = """#!/usr/bin/env bash
if [ -n "$STUB_SCAFFOLD_FAIL" ]; then echo "scaffold boom" >&2; exit 9; fi
mkdir -p stub && echo built > stub/built.txt
"""

REPORTS = ["SWEEP IN PARTS: 1 areas not read\n\n# Report (part 1)\nINVESTIGATE REPORT ENDS",
           "SWEEP IN PARTS: 1 areas not read\n\n# Report (part 2)\n  - nested\nINVESTIGATE REPORT ENDS",
           "SWEEP IN PARTS: 0 areas not read\n\n# Report (part 3)\nINVESTIGATE REPORT ENDS"]
SUMMARY = [r"^session exit: (-?\d+|not run)$", r"^seconds: \d+$", r"^parts written: \d+ \(\d+ from tool_use_result\)$",
           r"^verdict: .* \(check exit \d+\)$", r"^limit: \d+ safeguard: \d+$", r"^NOTE: the driving session's parts: "]


def load_module(path=None):
    spec = importlib.util.spec_from_file_location("run_big_sweep_adv_under_test", str(path or EXP / "run_big_sweep.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def started(task_id, kind, prompt, depth):
    return {"type": "system", "subtype": "task_started", "task_id": task_id, "tool_use_id": "toolu_" + task_id, "subagent_type": kind,
            "prompt": prompt, "spawn_depth": depth}


def returned(task_id, text, persisted=False):
    if persisted:
        block = {"type": "tool_result", "tool_use_id": "toolu_" + task_id,
                 "content": "<persisted-output>\nOutput too large. Full output saved to: /tmp/nowhere/x.json\n</persisted-output>"}
        return {"type": "user", "parent_tool_use_id": None, "message": {"content": [block]}, "tool_use_result": {"content": [{"type": "text", "text": text}]}}
    body = "\n".join("  " + line for line in text.split("\n"))
    block = {"type": "tool_result", "tool_use_id": "toolu_" + task_id, "content": [{"type": "text", "text": body + "\nagentId: a1 (use SendMessage)"}]}
    return {"type": "user", "parent_tool_use_id": None, "message": {"content": [block]}}


def events(n=3, persisted=(1,)):
    out = [started("r1", READER, "Read `a.py`.", 3)]
    for i in range(n):
        text = REPORTS[min(i, 2)] if i < 3 else "SWEEP IN PARTS: 0 areas not read\n\n# Report (part %d)\nINVESTIGATE REPORT ENDS" % (i + 1)
        prompt = "Look." if i == 0 else "CONTINUE SWEEP\nProject: p"
        out += [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "toolu_t%d" % i, "name": "Agent",
                                                              "input": {"subagent_type": INVESTIGATE, "prompt": prompt}}]}},
                started("t%d" % i, INVESTIGATE, prompt, 1), returned("t%d" % i, text, persisted=i in persisted)]
    return out


def jsonl(items, extra=()):
    return "\n".join([json.dumps(e) for e in items] + list(extra)) + "\n"


class Base(unittest.TestCase):
    mod = None

    @classmethod
    def setUpClass(cls):
        cls.mod = load_module()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(os.path.realpath(self.tmp.name))
        self.root = self.base / "sweeps"
        self.home = self.base / "home"
        self.home.mkdir()
        self.default_run = self.transcript()

    # -- in-process refusals
    def main(self, *argv):
        """(exit-ish, text): what main raised or returned, with its output; nothing is run when a refusal comes first."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                return self.mod.main([str(a) for a in argv]), out.getvalue() + err.getvalue()
            except self.mod.CantRun as e:
                return "CantRun", str(e)
            except SystemExit as e:
                return "SystemExit(%s)" % e.code, out.getvalue() + err.getvalue()

    def transcript(self, items=None, name="run.jsonl", extra=()):
        path = self.base / name
        path.write_text(jsonl(events() if items is None else items, extra), encoding="utf-8")
        return path

    def refuse(self, *argv):
        kind, text = self.main(*argv)
        self.assertEqual(kind, "CantRun", text)
        return text

    def rescore_argv(self, label="t1", transcript=None, root=None, *extra):
        return ["--label=" + label, "--transcript", transcript or self.default_run, "--repo", self.base, "--root", root if root is not None else self.root] + list(extra)

    def snapshot(self, folder=None):
        folder = Path(folder or self.base)
        return sorted((str(p.relative_to(folder)), p.is_symlink(), p.is_dir()) for p in folder.rglob("*"))


class LabelTest(Base):
    def test_refused_labels_stop_before_anything_is_made(self):
        labels = ["", ".", "..", "a..b", "..a", "a..", "a/b", "../x", "/abs", "a\\b", ".hidden", "-x", "x" * 65, "x" * 200, "a b", "a\tb", "a;b", "a$b", "a`b`", "é",
                  "aé", "٣", "a٣", "Ａ", "a\x1b", "~"]
        before = self.snapshot()
        for label in labels:
            with self.subTest(label=label):
                self.refuse(*self.rescore_argv(label))
                self.assertEqual(self.snapshot(), before)
                self.assertFalse(self.root.exists())

    def test_a_label_ending_in_a_newline_is_refused(self):
        # the brief: 1 to 64 characters of letters, digits, dots, dashes, underscores; a newline is none of them (Python's $ lets one through)
        for label in ("a\n", "x" * 64 + "\n", "ab\n"):
            with self.subTest(label=repr(label)):
                kind, text = self.main(*self.rescore_argv(label))
                self.assertEqual(kind, "CantRun", "a label with a trailing newline was accepted: %r" % (text[-60:],))

    def test_labels_of_one_to_sixty_four_good_characters_are_accepted_by_the_pattern(self):
        for label in ("a", "0", "A", "x" * 64, "a.b", "a-b", "a_b", "a.", "a-", "9" * 64, "a" + ".x" * 31, "v1.2-rc_3"):
            with self.subTest(label=label):
                self.assertEqual(self.mod.checked_label(label), label)

    def test_a_label_with_a_leading_dash_given_with_a_space_is_a_usage_error_not_a_run(self):
        kind, text = self.main("--label", "-x", "--transcript", self.transcript(), "--repo", self.base, "--root", self.root)
        self.assertEqual(kind, "SystemExit(2)", text)
        self.assertFalse(self.root.exists())

    def test_a_refused_label_in_the_full_form_never_runs_the_fake(self):
        # a label is checked before the plugin folder and the root
        self.assertIn("label", self.refuse("--label=..", "--plugin-dir", self.base / "nowhere", "--root", self.root))
        self.assertFalse(self.root.exists())


class RootTest(Base):
    def test_relative_empty_and_dotted_roots_are_refused_before_anything_is_made(self):
        before = self.snapshot()
        for root in ("sweeps", "./sweeps", "", ".", "..", "~/sweeps", "a/../b"):
            with self.subTest(root=root):
                self.assertIn("absolute", self.refuse(*self.rescore_argv("t1", root=root)))
                self.assertEqual(self.snapshot(), before)

    def test_the_environment_root_is_used_when_no_root_is_given_and_an_empty_or_relative_one_is_refused_not_replaced_by_tmp(self):
        argv = ["--label=t1", "--transcript", self.transcript(), "--repo", self.base]
        with mock.patch.dict(os.environ, {"FOUNDRY_SWEEP_ROOT": ""}):
            self.assertIn("absolute", self.refuse(*argv))
        with mock.patch.dict(os.environ, {"FOUNDRY_SWEEP_ROOT": "rel/x"}):
            self.assertIn("absolute", self.refuse(*argv))
        with mock.patch.dict(os.environ, {"FOUNDRY_SWEEP_ROOT": str(self.root)}):
            kind, text = self.main(*argv)
        self.assertNotEqual(kind, "CantRun", text)
        self.assertTrue((self.root / "parts-t1").is_dir())

    def test_the_root_flag_wins_over_the_environment(self):
        other = self.base / "other"
        with mock.patch.dict(os.environ, {"FOUNDRY_SWEEP_ROOT": str(other)}):
            self.main(*self.rescore_argv("t1"))
        self.assertTrue((self.root / "parts-t1").is_dir())
        self.assertFalse(other.exists())

    def test_a_symlink_root_to_a_folder_a_file_or_nothing_is_refused_and_its_target_untouched(self):
        folder, file = self.base / "folder", self.base / "file.txt"
        folder.mkdir(mode=0o700)
        file.write_text("keep", encoding="utf-8")
        for name, target in (("l1", folder), ("l2", file), ("l3", self.base / "dangling")):
            with self.subTest(target=target.name):
                link = self.base / name
                link.symlink_to(target)
                self.assertIn("symlink", self.refuse(*self.rescore_argv("t1", root=link)))
        self.assertEqual((os.listdir(str(folder)), file.read_text(encoding="utf-8"), (self.base / "dangling").exists()), ([], "keep", False))

    def test_a_symlink_root_with_a_trailing_slash_is_still_refused_or_resolved_to_its_target_only_when_the_target_passes_every_check(self):
        folder = self.base / "folder"
        folder.mkdir(mode=0o700)
        link = self.base / "l1"
        link.symlink_to(folder)
        kind, text = self.main(*self.rescore_argv("t1", root=str(link) + "/"))
        # normpath drops the slash, so the link is seen as a link
        self.assertEqual(kind, "CantRun", text)
        self.assertEqual(os.listdir(str(folder)), [])

    def test_a_symlinked_parent_is_resolved_and_the_run_writes_under_the_real_parent(self):
        real = self.base / "real"
        real.mkdir(mode=0o700)
        link = self.base / "link"
        link.symlink_to(real)
        kind, text = self.main(*self.rescore_argv("t1", root=link / "sweeps"))
        self.assertNotEqual(kind, "CantRun", text)
        self.assertTrue((real / "sweeps" / "parts-t1").is_dir())
        self.assertEqual(stat.S_IMODE(os.stat(str(real / "sweeps")).st_mode), 0o700)

    def test_a_root_with_any_group_or_other_write_bit_is_refused_and_nothing_is_written_in_it(self):
        for mode in (0o777, 0o770, 0o720, 0o702, 0o707, 0o1777, 0o2770, 0o722, 0o772):
            with self.subTest(mode=oct(mode)):
                root = self.base / ("w%o" % mode)
                root.mkdir()
                os.chmod(str(root), mode)
                self.assertIn("written by its group or others", self.refuse(*self.rescore_argv("t1", root=root)))
                self.assertEqual(os.listdir(str(root)), [])

    def test_roots_that_others_can_read_but_not_write_are_accepted(self):
        for mode in (0o700, 0o750, 0o755, 0o705, 0o710):
            with self.subTest(mode=oct(mode)):
                root = self.base / ("r%o" % mode)
                root.mkdir()
                os.chmod(str(root), mode)
                self.assertEqual(self.mod.checked_root(str(root)), str(root))

    def test_a_root_that_is_a_file_or_a_special_file_is_refused(self):
        file = self.base / "f"
        file.write_text("keep", encoding="utf-8")
        fifo = self.base / "p"
        os.mkfifo(str(fifo))
        for root in (file, fifo, file / "sub"):
            with self.subTest(root=root.name):
                self.refuse(*self.rescore_argv("t1", root=root))
        self.assertEqual(file.read_text(encoding="utf-8"), "keep")

    def test_a_root_owned_by_someone_else_is_refused_system_folders_stay_untouched(self):
        for root in ("/", "/usr", "/etc", "/var"):
            if not os.path.isdir(root) or os.stat(root).st_uid == os.getuid():
                continue
            with self.subTest(root=root):
                before = sorted(os.listdir(root))
                text = self.refuse(*self.rescore_argv("t1", root=root))
                self.assertRegex(text, r"not owned by you|symlink|written by")
                self.assertEqual(sorted(os.listdir(root)), before)

    def test_a_missing_parent_is_refused_and_not_made(self):
        text = self.refuse(*self.rescore_argv("t1", root=self.base / "nope" / "deeper" / "sweeps"))
        self.assertIn("cannot make the root", text)
        self.assertFalse((self.base / "nope").exists())

    def test_a_missing_root_is_made_0700_whatever_the_umask(self):
        old = os.umask(0)
        try:
            for i, mask in enumerate((0, 0o022, 0o077, 0o777)):
                os.umask(mask)
                path = self.mod.checked_root(str(self.base / ("m%d" % i)))
                self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o700, oct(mask))
        finally:
            os.umask(old)

    def test_dot_dot_and_double_slashes_in_an_absolute_root_are_folded_before_the_checks(self):
        (self.base / "a").mkdir(mode=0o700)
        got = self.mod.checked_root(str(self.base) + "//a/../b/")
        self.assertEqual(got, str(self.base / "b"))

    def test_a_root_not_writable_by_its_owner_is_accepted_and_the_save_failure_is_a_named_cant_save_and_the_run_goes_on(self):
        root = self.base / "ro"
        root.mkdir()
        os.chmod(str(root), 0o500)
        self.addCleanup(os.chmod, str(root), 0o700)
        if os.access(str(root), os.W_OK):
            self.skipTest("this user can write a 0500 folder")
        done = subprocess.run([sys.executable, str(EXP / "run_big_sweep.py")] + [str(a) for a in self.rescore_argv("t1", root=root)],
                              capture_output=True, text=True, env=dict(os.environ, HOME=str(self.home)), stdin=subprocess.DEVNULL)
        self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
        lines = done.stdout.splitlines()
        self.assertNotIn("internal error", done.stdout)
        self.assertTrue(any(l.startswith("CAN'T SAVE: PermissionError: ") for l in lines), done.stdout)
        self.assertTrue(any(l.startswith("verdict: CAN'T CHECK") and l.endswith("(check exit 2)") for l in lines), done.stdout)
        self.assertIn("NOTE: the driving session's parts: no parts folder", lines)
        self.assertNotIn("Traceback", done.stdout + done.stderr)

    def test_a_refusal_for_the_root_is_the_cant_run_exit_two_through_the_real_command_line(self):
        done = subprocess.run([sys.executable, str(EXP / "run_big_sweep.py")] + [str(a) for a in self.rescore_argv("t1", root="relative")],
                              capture_output=True, text=True, env=dict(os.environ, HOME=str(self.home)))
        self.assertEqual((done.returncode, done.stdout.startswith("CAN'T RUN: ")), (2, True), done.stdout + done.stderr)
        self.assertNotIn("Traceback", done.stderr)


class PromptTest(Base):
    def prompt(self):
        return (EXP / "big-sweep-in-parts" / "prompt.md").read_text(encoding="utf-8")

    def test_either_sentence_changed_by_one_character_is_cant_run_and_names_what_is_missing(self):
        text = self.prompt()
        for sentence in (SAVE_SENTENCE, REPLY_SENTENCE):
            edits = {"drop last char": sentence[:-1], "drop first char": sentence[1:], "change a letter": sentence.replace("save", "sage", 1) if "save" in sentence else sentence + "x",
                     "extra space": sentence.replace(" ", "  ", 1), "curly apostrophe": sentence.replace("'", "’") if "'" in sentence else sentence.replace("`", "'", 1),
                     "capital": sentence[0].lower() + sentence[1:], "newline for space": sentence.replace(" ", "\n", 1), "trailing space": sentence + " ",
                     "insert char": sentence[:10] + "Z" + sentence[10:]}
            for name, edited in edits.items():
                if name == "trailing space":
                    continue   # a trailing space leaves the sentence itself whole; not an alteration of it
                with self.subTest(sentence=sentence[:20], edit=name):
                    self.assertNotEqual(edited, sentence)
                    with self.assertRaises(self.mod.CantRun):
                        self.mod.derived_prompt(text.replace(sentence, edited), with_saves=False)

    def test_with_saves_does_not_look_for_the_sentences_at_all(self):
        text = self.prompt().replace(SAVE_SENTENCE, "x").replace(REPLY_SENTENCE, "y")
        got = self.mod.derived_prompt(text, with_saves=True)
        self.assertEqual(got, self.mod.prompt_text(text))

    def test_the_derived_prompt_differs_from_the_original_only_by_the_two_replacements_and_both_appear_once(self):
        text = self.mod.prompt_text(self.prompt())
        got = self.mod.derived_prompt(self.prompt(), with_saves=False)
        self.assertEqual(got, text.replace(SAVE_SENTENCE, SAVE_INSTEAD).replace(REPLY_SENTENCE, REPLY_INSTEAD))
        self.assertEqual((got.count(SAVE_INSTEAD), got.count(REPLY_INSTEAD), got.count("parts/part-"), got.count("Write tool"), got.count("saved file")), (1, 1, 0, 0, 0))

    def test_a_prompt_file_with_one_rule_line_or_none_is_cant_run(self):
        for text in ("no rules at all", "---\nname: x\nbody " + SAVE_SENTENCE, "", "---"):
            with self.subTest(text=text[:15]):
                with self.assertRaises(self.mod.CantRun):
                    self.mod.prompt_text(text)

    def test_crlf_front_matter_is_read_and_a_later_rule_line_stays_in_the_prompt(self):
        text = "---\r\nname: x\r\n---\r\nBody one.\r\n---\r\nBody two.\r\n\r\n\r\n"
        self.assertEqual(self.mod.prompt_text(text), "Body one.\n---\nBody two.")

    def test_a_rule_line_with_trailing_space_is_not_a_rule_line(self):
        with self.assertRaises(self.mod.CantRun):
            self.mod.prompt_text("---\nname: x\n--- \nbody")


class FullBase(Base):
    """A temp copy of the scripts with a stub scaffold, and a fake claude first on PATH."""

    def setUp(self):
        super().setUp()
        self.copy = self.base / "copy"
        (self.copy / "big-sweep-in-parts").mkdir(parents=True)
        for name in ("run_big_sweep.py", "check_parts.py", "save_parts.py", "measure_reply.py", "big-sweep-key.json"):
            shutil.copy(str(EXP / name), str(self.copy / name))
        shutil.copy(str(EXP / "big-sweep-in-parts" / "prompt.md"), str(self.copy / "big-sweep-in-parts" / "prompt.md"))
        self.put_scaffold(STUB_SCAFFOLD)
        self.bin = self.base / "bin"
        self.bin.mkdir()
        fake = self.bin / "claude"
        fake.write_text(FAKE, encoding="utf-8")
        fake.chmod(0o755)
        self.rec = self.base / "rec.json"
        self.plugin = self.base / "plugin"
        self.plugin.mkdir()
        self.run_file = self.base / "fake-run.jsonl"
        self.run_file.write_text(jsonl(events()), encoding="utf-8")
        self.env = dict(os.environ, PATH=str(self.bin) + os.pathsep + os.environ.get("PATH", ""), FAKE_REC=str(self.rec), FAKE_TRANSCRIPT=str(self.run_file),
                        HOME=str(self.home), FOUNDRY_SWEEP_ROOT=str(self.base / "env-root"), SWEEP_TEST_SENTINEL="visible")

    def put_scaffold(self, text, copy=None):
        path = (copy or self.copy) / "big-sweep-in-parts" / "scaffold.sh"
        path.write_text(text, encoding="utf-8")

    def run_copy(self, *args, env=None, script=None, timeout=60):
        done = subprocess.run([sys.executable, str(script or self.copy / "run_big_sweep.py")] + [str(a) for a in args], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", env=dict(self.env, **(env or {})), timeout=timeout, stdin=subprocess.DEVNULL)
        return done.returncode, done.stdout + done.stderr

    def full_real(self, *extra, label="f1", env=None):
        return self.run_copy("--label=" + label, "--plugin-dir", self.plugin, "--root", self.root, *extra, env=env)

    def fast(self, *args, env=None):
        """The copy's main run in this process with both checkers stubbed (they print one line and exit 2); the fake claude and the scaffold still run for real."""
        mod = load_module(self.copy / "run_big_sweep.py")
        out = io.StringIO()

        def stub(argv):
            text = "CAN'T CHECK: stub %s\n" % os.path.basename(argv[0])
            print(text.rstrip("\n"))
            return 2, text

        with mock.patch.dict(os.environ, dict(self.env, **(env or {}))), mock.patch.object(mod, "run_checker", stub), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                code = mod.main([str(a) for a in args])
            except mod.CantRun as err:
                print("CAN'T RUN: %s" % err)
                code = 2
            except SystemExit as err:
                code = 2 if err.code not in (0, None) else 0
        return code, out.getvalue()

    def full(self, *extra, label="f1", env=None):
        return self.fast("--label=" + label, "--plugin-dir", self.plugin, "--root", self.root, *extra, env=env)

    def recorded(self):
        return json.loads(self.rec.read_text(encoding="utf-8"))

    def summary(self, out):
        lines = out.splitlines()
        tail = lines[-6:]
        for pattern, line in zip(SUMMARY, tail):
            self.assertRegex(line, pattern, out)
        self.assertEqual(len(tail), 6, out)
        return {p.split(":")[0]: line for p, line in zip(("exit", "seconds", "parts", "verdict", "limit", "note"), tail)}, lines


class FullFormTest(FullBase):
    def test_the_argv_is_exactly_the_brief_by_default_and_with_saves_it_differs_by_write_and_the_two_sentences_only(self):
        # AC-3
        code, out = self.full()
        self.assertTrue(self.rec.exists(), "the fake claude never ran:\n" + out)
        plain = self.recorded()
        prompt = plain["argv"][1]
        self.assertEqual(plain["argv"], ["-p", prompt, "--plugin-dir", str(self.plugin), "--setting-sources", "project", "--model", "sonnet",
                                         "--allowedTools", "Agent,Read,Glob,Grep,Bash", "--output-format", "stream-json", "--verbose"])
        self.rec.unlink()
        code, out = self.full("--with-saves", label="f2")
        self.assertTrue(self.rec.exists(), out)
        saves = self.recorded()
        want = list(plain["argv"])
        want[1] = saves["argv"][1]
        want[want.index("--allowedTools") + 1] = "Agent,Read,Glob,Grep,Bash,Write"
        self.assertEqual(saves["argv"], want)
        self.assertEqual(saves["argv"][1].replace(SAVE_SENTENCE, SAVE_INSTEAD).replace(REPLY_SENTENCE, REPLY_INSTEAD), prompt)
        self.assertNotIn("Write tool", prompt)
        self.assertEqual(saves["argv"][1].count("Write tool"), 1)

    def test_the_session_runs_in_the_fixture_with_the_whole_environment_and_the_scaffold_ran_there_first(self):
        code, out = self.full()
        self.assertTrue(self.rec.exists(), out)
        rec = self.recorded()
        self.assertEqual(os.path.realpath(rec["cwd"]), str(self.root / "loop-f1"))
        self.assertEqual(rec["sentinel"], "visible")   # no env argument is passed, so the child inherits
        self.assertEqual((self.root / "loop-f1" / "stub" / "built.txt").read_text(encoding="utf-8"), "built\n")

    def test_a_relative_plugin_dir_is_handed_to_claude_as_an_absolute_path(self):
        done = subprocess.run([sys.executable, str(self.copy / "run_big_sweep.py"), "--label=f1", "--plugin-dir", "plugin", "--root", str(self.root)], cwd=str(self.base),
                              capture_output=True, text=True, env=self.env, stdin=subprocess.DEVNULL)
        self.assertTrue(self.rec.exists(), done.stdout + done.stderr)
        argv = self.recorded()["argv"]
        self.assertEqual(argv[argv.index("--plugin-dir") + 1], str(self.plugin))

    def test_a_plugin_dir_that_is_missing_or_a_file_is_refused_before_the_root_is_made_and_the_fake_never_runs(self):
        file = self.base / "afile"
        file.write_text("x", encoding="utf-8")
        for plugin in (self.base / "missing", file):
            with self.subTest(plugin=plugin.name):
                code, out = self.run_copy("--label=f1", "--plugin-dir", plugin, "--root", self.root)
                self.assertEqual(code, 2, out)
                self.assertTrue(out.startswith("CAN'T RUN: "), out)
        self.assertFalse(self.rec.exists())
        self.assertFalse(self.root.exists())

    def test_the_summary_is_the_last_six_lines_in_the_brief_order_and_both_checkers_print_before_it(self):
        code, out = self.full_real()
        parts, lines = self.summary(out)
        self.assertEqual(parts["parts"], "parts written: 3 (1 from tool_use_result)")
        self.assertEqual(parts["limit"], "limit: 0 safeguard: 0")
        self.assertEqual(parts["note"], "NOTE: the driving session's parts: no parts folder")
        head = lines[:-6]
        self.assertTrue(any(l.startswith("top\t" + INVESTIGATE) for l in head), out)       # measure_reply's line comes first
        first_measure = next(i for i, l in enumerate(head) if l.startswith("top\t"))
        check_line = re.match(r"verdict: (.*) \(check exit \d+\)$", parts["verdict"]).group(1)
        self.assertIn(check_line, head[first_measure + 1:], out)                          # check_parts' first line is printed after it
        self.assertEqual(code, int(re.search(r"check exit (\d+)\)$", parts["verdict"]).group(1)))

    def test_a_nonzero_session_exit_is_reported_and_is_not_the_script_exit(self):
        code, out = self.full_real(env={"FAKE_EXIT": "7"})
        parts, _ = self.summary(out)
        self.assertEqual(parts["exit"], "session exit: 7")
        self.assertEqual(code, int(re.search(r"check exit (\d+)\)$", parts["verdict"]).group(1)))

    def test_a_session_killed_by_a_signal_is_a_negative_exit_and_the_summary_still_prints(self):
        code, out = self.full(env={"FAKE_KILL": "1"})
        parts, _ = self.summary(out)
        self.assertEqual(parts["exit"], "session exit: -9")

    def test_a_session_that_takes_a_second_reports_at_least_one_second(self):
        code, out = self.full(env={"FAKE_SLEEP": "1.1"})
        parts, _ = self.summary(out)
        self.assertGreaterEqual(int(parts["seconds"].split(": ")[1]), 1)

    def test_a_session_that_prints_nothing_gives_the_summary_cant_lines_exit_two_and_no_traceback(self):
        code, out = self.full_real(env={"FAKE_TRANSCRIPT": ""})
        parts, lines = self.summary(out)
        self.assertEqual(code, 2, out)
        self.assertEqual(parts["parts"], "parts written: 0 (0 from tool_use_result)")
        self.assertEqual(parts["note"], "NOTE: the driving session's parts: no parts folder")
        self.assertIn("CAN'T SAVE: ", out)
        self.assertNotIn("Traceback", out)
        self.assertEqual((self.root / "loop-f1.jsonl").read_bytes(), b"")
        self.assertFalse((self.root / "parts-f1").exists())

    def test_a_transcript_with_readers_but_no_top_level_result_is_the_same_shape_of_failure(self):
        self.run_file.write_text(jsonl([started("r1", READER, "Read `a.py`.", 3), started("t0", INVESTIGATE, "Look.", 1)]), encoding="utf-8")
        code, out = self.full_real()
        parts, _ = self.summary(out)
        self.assertEqual((code, parts["parts"]), (2, "parts written: 0 (0 from tool_use_result)"))
        self.assertIn("holds no top-level investigate result", out)
        self.assertNotIn("Traceback", out)

    def test_a_transcript_of_binary_garbage_does_not_crash_the_runner(self):
        garbage = self.base / "garbage.bin"
        garbage.write_bytes(b"\xff\xfe\x00\x01 not json\n{{{\n" * 50 + b"\xc3(\n")
        code, out = self.full_real(env={"FAKE_TRANSCRIPT": str(garbage)})
        self.summary(out)
        self.assertEqual(code, 2, out)
        self.assertNotIn("Traceback", out)

    def test_the_limit_and_safeguard_counts_are_lines_not_occurrences_case_sensitive_and_include_the_stderr_log(self):
        lines = ['{"x": "spend limit spend limit spend limit"}', "Spend Limit", "SPEND LIMIT", "spend  limit", "a spend limit",
                 "safeguards flagged and safety classifier on one line", "safeguards flagged", "the safety classifier", "Safety Classifier", "x" * 200000 + " spend limit"]
        self.run_file.write_text(jsonl(events(), lines), encoding="utf-8")
        code, out = self.full(env={"FAKE_STDERR": "spend limit reached\nspend limit again\nsafeguards flagged\nplain\n"})
        parts, _ = self.summary(out)
        self.assertEqual(parts["limit"], "limit: 5 safeguard: 4")   # transcript: spend limit on 3 lines, safeguard on 3; stderr adds 2 and 1

    def test_force_replaces_exactly_the_four_paths_and_leaves_look_alike_names_alone(self):
        self.root.mkdir(mode=0o700)
        for name in ("loop-f1", "parts-f1"):
            (self.root / name).mkdir()
            (self.root / name / "stale.txt").write_text("old", encoding="utf-8")
        for name in ("loop-f1.jsonl", "loop-f1.stderr"):
            (self.root / name).write_text("old", encoding="utf-8")
        keep = ["loop-f10", "loop-f10.jsonl", "parts-f", "loop-f1.jsonl.bak", "x-loop-f1", "loop-f1.log"]
        for name in keep:
            (self.root / name).write_text("keep", encoding="utf-8")
        code, out = self.full("--force")
        self.assertTrue(self.rec.exists(), out)
        self.assertFalse((self.root / "loop-f1" / "stale.txt").exists())
        self.assertFalse((self.root / "parts-f1" / "stale.txt").exists())
        for name in keep:
            self.assertEqual((self.root / name).read_text(encoding="utf-8"), "keep", name)

    def test_without_force_each_of_the_four_paths_alone_refuses_and_keeps_its_bytes_and_the_fake_never_runs(self):
        for name, is_dir in (("loop-f1", True), ("loop-f1.jsonl", False), ("loop-f1.stderr", False), ("parts-f1", True)):
            with self.subTest(path=name):
                self.setUp()
                self.root.mkdir(mode=0o700)
                path = self.root / name
                if is_dir:
                    path.mkdir()
                    (path / "f").write_text("old", encoding="utf-8")
                else:
                    path.write_text("old", encoding="utf-8")
                before = self.snapshot(self.root)
                code, out = self.full()
                self.assertEqual(code, 2, out)
                self.assertTrue(out.startswith("CAN'T RUN: "), out)
                self.assertFalse(self.rec.exists())
                self.assertEqual(self.snapshot(self.root), before)

    def test_force_against_a_symlink_at_each_of_the_four_paths_refuses_removes_nothing_and_never_runs_the_fake(self):
        for linked, to_dir in (("loop-f1", True), ("loop-f1.jsonl", False), ("loop-f1.stderr", True), ("parts-f1", False)):
            if True:
                with self.subTest(linked=linked, to_dir=to_dir):
                    self.setUp()
                    self.root.mkdir(mode=0o700)
                    victim = self.base / "victim"
                    if to_dir:
                        victim.mkdir()
                        (victim / "keep.txt").write_text("keep", encoding="utf-8")
                    else:
                        victim.write_text("keep", encoding="utf-8")
                    for name in ("loop-f1", "loop-f1.jsonl", "loop-f1.stderr", "parts-f1"):
                        path = self.root / name
                        if name == linked:
                            path.symlink_to(victim)
                        elif name in ("loop-f1", "parts-f1"):
                            path.mkdir()
                            (path / "mine.txt").write_text("mine", encoding="utf-8")
                        else:
                            path.write_text("mine", encoding="utf-8")
                    code, out = self.full("--force")
                    self.assertEqual(code, 2, out)
                    self.assertIn("is a symlink", out)
                    self.assertFalse(self.rec.exists())
                    self.assertTrue((victim / "keep.txt").exists() if to_dir else victim.read_text(encoding="utf-8") == "keep")
                    self.assertTrue((self.root / linked).is_symlink())
                    for name in ("loop-f1", "parts-f1"):
                        if name != linked:
                            self.assertEqual((self.root / name / "mine.txt").read_text(encoding="utf-8"), "mine", "the others stay when one is refused")
                    for name in ("loop-f1.jsonl", "loop-f1.stderr"):
                        if name != linked:
                            self.assertEqual((self.root / name).read_text(encoding="utf-8"), "mine")

    def test_force_removes_a_symlink_found_inside_an_old_fixture_and_not_what_it_points_at(self):
        self.root.mkdir(mode=0o700)
        victim = self.base / "victim"
        victim.mkdir()
        (victim / "keep.txt").write_text("keep", encoding="utf-8")
        (self.root / "loop-f1").mkdir()
        (self.root / "loop-f1" / "inner").symlink_to(victim)
        (self.root / "loop-f1" / "inner.txt").symlink_to(victim / "keep.txt")
        code, out = self.full("--force")
        self.assertTrue(self.rec.exists(), out)
        self.assertEqual(os.listdir(str(victim)), ["keep.txt"])
        self.assertFalse((self.root / "loop-f1" / "inner").exists())

    def test_force_with_nothing_there_is_not_an_error(self):
        code, out = self.full("--force")
        self.assertTrue(self.rec.exists(), out)
        self.summary(out)

    def test_force_replaces_paths_of_the_wrong_kind_a_file_where_a_folder_goes_and_the_reverse(self):
        self.root.mkdir(mode=0o700)
        (self.root / "loop-f1").write_text("a file", encoding="utf-8")
        (self.root / "parts-f1").write_text("a file", encoding="utf-8")
        (self.root / "loop-f1.jsonl").mkdir()
        (self.root / "loop-f1.jsonl" / "x").write_text("x", encoding="utf-8")
        code, out = self.full("--force")
        self.assertTrue(self.rec.exists(), out)
        self.assertTrue((self.root / "loop-f1").is_dir())
        self.assertTrue((self.root / "loop-f1.jsonl").is_file())

    def test_today_a_label_ending_in_dot_jsonl_collides_with_another_labels_transcript_and_force_deletes_it(self):
        # the label pattern allows dots, so label "a.jsonl" names the fixture loop-a.jsonl, which is label "a"'s transcript
        code, out = self.full(label="a")
        self.assertTrue((self.root / "loop-a.jsonl").is_file(), out)
        self.rec.unlink()
        code, out = self.full(label="a.jsonl")
        self.assertEqual(code, 2, out)
        self.assertFalse(self.rec.exists())
        self.assertTrue((self.root / "loop-a.jsonl").is_file())
        code, out = self.full("--force", label="a.jsonl")
        self.assertTrue(self.rec.exists(), out)
        self.assertTrue((self.root / "loop-a.jsonl").is_dir(), "label a's transcript was replaced by the other label's fixture")

    def test_today_a_scaffold_that_fails_is_cant_run_and_leaves_the_fixture_so_a_rerun_needs_force(self):
        code, out = self.full(env={"STUB_SCAFFOLD_FAIL": "1"})
        self.assertEqual(code, 2, out)
        self.assertIn("the scaffold failed", out)
        self.assertIn("scaffold boom", out)
        self.assertFalse(self.rec.exists())
        self.assertTrue((self.root / "loop-f1").is_dir())
        self.assertFalse((self.root / "loop-f1.jsonl").exists())
        code, out = self.full()
        self.assertEqual(code, 2, out)
        self.assertIn("already exists", out)

    def test_today_a_prompt_that_lost_a_sentence_is_cant_run_after_the_scaffold_ran_and_leaves_the_fixture(self):
        prompt = self.copy / "big-sweep-in-parts" / "prompt.md"
        for gone in (SAVE_SENTENCE, REPLY_SENTENCE):
            with self.subTest(gone=gone[:12]):
                self.setUp()
                p = self.copy / "big-sweep-in-parts" / "prompt.md"
                p.write_text(p.read_text(encoding="utf-8").replace(gone, gone[:-1]), encoding="utf-8")
                code, out = self.full()
                self.assertEqual(code, 2, out)
                self.assertIn("no longer holds the sentence", out)
                self.assertFalse(self.rec.exists())
                self.assertTrue((self.root / "loop-f1" / "stub").is_dir())
                self.assertFalse((self.root / "loop-f1.jsonl").exists())
        del prompt

    def test_with_saves_a_prompt_that_lost_a_sentence_still_runs(self):
        p = self.copy / "big-sweep-in-parts" / "prompt.md"
        p.write_text(p.read_text(encoding="utf-8").replace(SAVE_SENTENCE, "gone"), encoding="utf-8")
        code, out = self.full("--with-saves")
        self.assertTrue(self.rec.exists(), out)

    def test_today_a_claude_that_cannot_start_leaves_the_fixture_and_two_empty_logs(self):
        (self.bin / "claude").unlink()
        env = dict(self.env, PATH=str(self.bin) + ":/usr/bin:/bin")
        done = subprocess.run([sys.executable, str(self.copy / "run_big_sweep.py"), "--label=f1", "--plugin-dir", str(self.plugin), "--root", str(self.root)],
                              capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL)
        self.assertEqual((done.returncode, done.stdout.startswith("CAN'T RUN: cannot start claude")), (2, True), done.stdout)
        self.assertEqual(sorted(os.listdir(str(self.root))), ["loop-f1", "loop-f1.jsonl", "loop-f1.stderr"])

    def test_the_prompt_argument_handed_to_claude_never_starts_with_a_dash(self):
        code, out = self.full(label="a-b")
        argv = self.recorded()["argv"]
        self.assertEqual(argv[0], "-p")
        self.assertFalse(argv[1].startswith("-"))


class RescoreTest(FullBase):
    def rescore_real(self, *extra, transcript=None, label="t1", repo=None, root=None):
        return self.run_copy("--label=" + label, "--transcript", transcript or self.default_run, "--repo", repo or self.base, "--root", root or self.root, *extra)

    def rescore(self, *extra, transcript=None, label="t1", repo=None, root=None):
        return self.fast("--label=" + label, "--transcript", transcript or self.default_run, "--repo", repo or self.base, "--root", root or self.root, *extra)

    def test_a_rescore_starts_nothing_makes_only_parts_and_prints_the_not_run_summary(self):
        # AC-3
        code, out = self.rescore()
        parts, _ = self.summary(out)
        self.assertEqual((parts["exit"], parts["seconds"]), ("session exit: not run", "seconds: 0"))
        self.assertFalse(self.rec.exists(), "the fake claude ran in a re-score")
        self.assertEqual(os.listdir(str(self.root)), ["parts-t1"])
        self.assertFalse((self.base / "stub").exists())

    def test_a_rescore_does_not_read_the_stderr_log_for_the_counts_and_does_not_refuse_for_the_other_three_paths(self):
        self.root.mkdir(mode=0o700)
        (self.root / "loop-t1.stderr").write_text("spend limit\nspend limit\nsafeguards flagged\n", encoding="utf-8")
        (self.root / "loop-t1.jsonl").write_text("keep", encoding="utf-8")
        (self.root / "loop-t1").mkdir()
        code, out = self.rescore()
        parts, _ = self.summary(out)
        self.assertEqual(parts["limit"], "limit: 0 safeguard: 0")
        self.assertEqual((self.root / "loop-t1.jsonl").read_text(encoding="utf-8"), "keep")
        code, out = self.rescore("--force")
        self.assertEqual(sorted(os.listdir(str(self.root))), ["loop-t1", "loop-t1.jsonl", "loop-t1.stderr", "parts-t1"])
        self.assertEqual((self.root / "loop-t1.jsonl").read_text(encoding="utf-8"), "keep")

    def test_a_transcript_that_is_missing_prints_the_cant_lines_the_summary_and_exits_two(self):
        code, out = self.rescore_real(transcript=self.base / "missing.jsonl")
        parts, _ = self.summary(out)
        self.assertEqual((code, parts["parts"]), (2, "parts written: 0 (0 from tool_use_result)"))
        self.assertIn("CAN'T SAVE: ", out)
        self.assertNotIn("Traceback", out)

    def test_a_repo_that_does_not_exist_is_a_check_failure_not_a_crash(self):
        code, out = self.rescore_real(repo=self.base / "no-such-fixture")
        parts, _ = self.summary(out)
        self.assertEqual(code, 2, out)
        self.assertNotIn("Traceback", out)

    def test_parts_that_could_not_be_written_are_not_counted_and_the_driving_note_skips_them(self):
        items = events(3, persisted=(1,))
        for e in items:
            e.pop("tool_use_result", None)          # part 2 is a pointer and the event holds no text
        code, out = self.rescore(transcript=self.transcript(items))
        parts, _ = self.summary(out)
        self.assertEqual(parts["parts"], "parts written: 2 (0 from tool_use_result)")
        self.assertEqual(sorted(os.listdir(str(self.root / "parts-t1"))), ["part-1.md", "part-3.md"])
        self.assertIn("part-2.md: not written", out)

    def test_every_part_persisted_counts_every_part_as_from_tool_use_result(self):
        code, out = self.rescore(transcript=self.transcript(events(3, persisted=(0, 1, 2))))
        parts, _ = self.summary(out)
        self.assertEqual(parts["parts"], "parts written: 3 (3 from tool_use_result)")

    def driving(self, texts):
        folder = self.base / "driving"
        folder.mkdir(exist_ok=True)
        for name, text in texts.items():
            (folder / name).write_text(text, encoding="utf-8")
        return folder

    def test_the_driving_comparison_is_numeric_so_part_2_is_named_before_part_10(self):
        items = events(11)
        saved = {"part-%d.md" % i: "SWEEP IN PARTS: 0 areas not read\n\n# Report (part %d)\nINVESTIGATE REPORT ENDS\n" % (i + 1, ) for i in range(11)}
        # the saved parts are the first three REPORTS then the generic text; build the driving folder from what is saved by the first run
        code, out = self.rescore(transcript=self.transcript(items))
        want = {n: (self.root / "parts-t1" / n).read_text(encoding="utf-8") for n in os.listdir(str(self.root / "parts-t1"))}
        self.assertEqual(len(want), 11)
        same = self.driving(want)
        code, out = self.rescore("--saved-parts", same, "--force")
        self.assertIn("NOTE: the driving session's parts: same in all 11", out.splitlines())
        for n in ("part-10.md", "part-2.md"):
            (same / n).write_text(want[n] + "extra\n", encoding="utf-8")
        code, out = self.rescore("--saved-parts", same, "--force")
        self.assertEqual(out.splitlines()[-1], "NOTE: the driving session's parts: part-2.md differs")
        del saved

    def test_today_a_driving_folder_with_extra_parts_beyond_the_saved_ones_is_still_the_same_in_all(self):
        want = {"part-%d.md" % (i + 1): REPORTS[i] + "\n" for i in range(3)}
        extra = dict(want, **{"part-4.md": "something the transcript never returned\n", "part-99.md": "x"})
        code, out = self.rescore("--saved-parts", self.driving(extra))
        self.assertEqual(out.splitlines()[-1], "NOTE: the driving session's parts: same in all 3")

    def test_a_driving_part_that_is_a_folder_or_unreadable_bytes_is_missing_or_differs_not_a_crash(self):
        want = {"part-%d.md" % (i + 1): REPORTS[i] + "\n" for i in range(3)}
        folder = self.driving(want)
        (folder / "part-2.md").unlink()
        (folder / "part-2.md").mkdir()
        code, out = self.rescore("--saved-parts", folder)
        self.assertEqual(out.splitlines()[-1], "NOTE: the driving session's parts: part-2.md missing")
        (folder / "part-2.md").rmdir()
        (folder / "part-2.md").write_bytes(b"\xff\xfe\x00 bytes\n")
        code, out = self.rescore("--saved-parts", folder, "--force")
        self.assertEqual(out.splitlines()[-1], "NOTE: the driving session's parts: part-2.md differs")
        self.assertNotIn("Traceback", out)

    def test_a_saved_parts_that_is_a_file_is_no_parts_folder(self):
        file = self.base / "afile"
        file.write_text("x", encoding="utf-8")
        code, out = self.rescore("--saved-parts", file)
        self.assertEqual(out.splitlines()[-1], "NOTE: the driving session's parts: no parts folder")

    def test_the_driving_comparison_ignores_blank_lines_and_trailing_spaces_but_not_leading_ones(self):
        base = {"part-%d.md" % (i + 1): REPORTS[i] + "\n" for i in range(3)}
        loose = dict(base, **{"part-1.md": "\n\n" + REPORTS[0].replace("\n", "   \n\n") + "\n\n"})
        code, out = self.rescore("--saved-parts", self.driving(loose))
        self.assertEqual(out.splitlines()[-1], "NOTE: the driving session's parts: same in all 3")
        tight = dict(base, **{"part-1.md": REPORTS[0].replace("# Report", " # Report") + "\n"})
        code, out = self.rescore("--saved-parts", self.driving(tight), "--force")
        self.assertEqual(out.splitlines()[-1], "NOTE: the driving session's parts: part-1.md differs")

    def test_today_saved_parts_pointing_at_the_output_folder_with_force_wipes_the_driving_parts_first(self):
        # --force empties parts-L before the comparison, so naming it as --saved-parts compares the new files with themselves
        code, out = self.rescore()
        mine = self.root / "parts-t1"
        (mine / "part-1.md").write_text("DRIVING SESSION'S OWN TEXT\n", encoding="utf-8")
        code, out = self.rescore("--saved-parts", mine, "--force")
        self.assertEqual(out.splitlines()[-1], "NOTE: the driving session's parts: same in all 3")
        self.assertNotIn("DRIVING", (mine / "part-1.md").read_text(encoding="utf-8"))

    def test_rescoring_a_saved_run_from_inside_the_root_with_force_keeps_the_transcript(self):
        self.root.mkdir(mode=0o700)
        saved_run = self.root / "loop-t1.jsonl"
        saved_run.write_text(jsonl(events()), encoding="utf-8")
        code, out = self.rescore("--force", transcript=saved_run)
        self.assertTrue(saved_run.is_file())
        parts, _ = self.summary(out)
        self.assertEqual(parts["parts"], "parts written: 3 (1 from tool_use_result)")

    def pointer_run(self, path):
        pointer = "<persisted-output>\nOutput too large (49.4KB). Full output saved to: %s\n\nPreview (first 2KB):\nSWEEP IN PARTS\n</persisted-output>" % path
        block = {"type": "tool_result", "tool_use_id": "toolu_t0", "content": pointer}
        return [started("r1", READER, "Read `a.py`.", 3),
                {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "toolu_t0", "name": "Agent", "input": {"subagent_type": INVESTIGATE, "prompt": "Look."}}]}},
                started("t0", INVESTIGATE, "Look.", 1),
                {"type": "user", "parent_tool_use_id": None, "message": {"content": [block]},
                 "tool_use_result": {"content": [{"type": "text", "text": "SWEEP IN PARTS: 0 areas not read\n  - real\nINVESTIGATE REPORT ENDS"}]}}]

    def test_a_pointer_that_names_a_fifo_does_not_hang_the_run(self):
        # the plan: "a path in a <persisted-output> pointer is never opened". run_big_sweep runs measure_reply.py on the transcript, and that
        # script opens a saved-to path when the result is not whole. A FIFO with no writer blocks it forever.
        fifo = self.base / "pipe"
        os.mkfifo(str(fifo))
        holder = os.open(str(fifo), os.O_RDWR)      # keeps the open from blocking; the read never reaches end of file until this closes
        try:
            try:
                code, out = self.run_copy("--label=t1", "--transcript", self.transcript(self.pointer_run(fifo), "fifo.jsonl"), "--repo", self.base, "--root", self.root,
                                          timeout=3)
            except subprocess.TimeoutExpired:
                self.fail("the run hung reading the file a pointer names (a FIFO): measure_reply.py opens it")
        finally:
            os.close(holder)
        self.assertIn("parts written: 1 (1 from tool_use_result)", out.splitlines())

    def test_through_the_runner_the_file_a_pointer_names_is_never_read_planted_file_or_fifo(self):
        planted = self.base / "planted.json"
        planted.write_text("SWEEP IN PARTS: 0 areas not read\nINVESTIGATE REPORT ENDS\n", encoding="utf-8")
        code, out = self.rescore_real(transcript=self.transcript(self.pointer_run(planted), "planted.jsonl"))
        self.assertNotIn("saved-whole", out)
        self.assertNotIn("saved-not-whole", out)
        self.assertIn("\t%s\t-\tnot read (--no-saved-file)" % planted, out)
        self.assertEqual((self.root / "parts-t1" / "part-1.md").read_text(encoding="utf-8"), "SWEEP IN PARTS: 0 areas not read\n  - real\nINVESTIGATE REPORT ENDS\n")
        self.assertEqual(planted.read_text(encoding="utf-8"), "SWEEP IN PARTS: 0 areas not read\nINVESTIGATE REPORT ENDS\n")

    def test_the_rescore_and_full_forms_do_not_mix_and_each_mix_is_refused_before_the_root_is_made(self):
        for args in (["--with-saves"], ["--plugin-dir", str(self.plugin)], ["--with-saves", "--plugin-dir", str(self.plugin)]):
            with self.subTest(args=args):
                code, out = self.rescore(*args)
                self.assertEqual((code, out.startswith("CAN'T RUN: ")), (2, True), out)
        for args in (["--repo", str(self.base)], ["--saved-parts", str(self.base)], ["--plugin-dir", str(self.plugin), "--repo", str(self.base)]):
            with self.subTest(args=args):
                code, out = self.run_copy("--label=t1", *args, "--root", self.root)
                self.assertEqual((code, out.startswith("CAN'T RUN: ")), (2, True), out)
        self.assertFalse(self.root.exists())
        self.assertFalse(self.rec.exists())


class ExitCodeTest(Base):
    def test_main_returns_check_parts_exit_whatever_it_is_and_never_the_measure_or_save_exit(self):
        for code in (0, 1, 2, 3, 17):
            with self.subTest(code=code):
                self.setUp()
                calls = []

                def fake_checker(argv, code=code, calls=calls):
                    calls.append(os.path.basename(argv[0]))
                    return (code, "FIRST LINE\nsecond") if argv[0].endswith("check_parts.py") else (5, "measure output")

                with mock.patch.object(self.mod, "run_checker", fake_checker):
                    got, out = self.main(*self.rescore_argv("t1"))
                self.assertEqual(got, code)
                self.assertEqual(calls, ["measure_reply.py", "check_parts.py"])
                self.assertIn("verdict: FIRST LINE (check exit %d)" % code, out.splitlines())

    def test_a_check_parts_that_prints_nothing_gives_an_empty_verdict_not_a_crash(self):
        with mock.patch.object(self.mod, "run_checker", lambda argv: (4, "")):
            got, out = self.main(*self.rescore_argv("t1"))
        self.assertEqual(got, 4)
        self.assertIn("verdict:  (check exit 4)", out.splitlines())

    def test_a_flag_without_its_value_is_a_usage_error_exit_two_and_makes_nothing(self):
        done = subprocess.run([sys.executable, str(EXP / "run_big_sweep.py"), "--label=t1", "--transcript", str(self.transcript()), "--repo", str(self.base),
                               "--root", str(self.root), "--saved-parts"], capture_output=True, text=True, stdin=subprocess.DEVNULL, env=dict(os.environ, HOME=str(self.home)))
        self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
        self.assertFalse(self.root.exists())


class RealScaffoldTest(Base):
    """One run against the real scaffold, to see the exit equal check_parts' own exit on a real fixture."""

    def test_the_real_fixture_and_a_fake_claude_give_an_exit_equal_to_the_checkers(self):
        bin_dir = self.base / "bin"
        bin_dir.mkdir()
        fake = bin_dir / "claude"
        fake.write_text(FAKE, encoding="utf-8")
        fake.chmod(0o755)
        run = self.base / "run.jsonl"
        run.write_text(jsonl(events()), encoding="utf-8")
        rec = self.base / "rec.json"
        plugin = self.base / "plugin"
        plugin.mkdir()
        env = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ.get("PATH", ""), FAKE_REC=str(rec), FAKE_TRANSCRIPT=str(run), HOME=str(self.home),
                   FOUNDRY_SWEEP_ROOT=str(self.base / "env-root"))
        done = subprocess.run([sys.executable, str(EXP / "run_big_sweep.py"), "--label=real", "--plugin-dir", str(plugin), "--root", str(self.root)],
                              capture_output=True, text=True, env=env, timeout=120, stdin=subprocess.DEVNULL)
        out = done.stdout + done.stderr
        self.assertTrue(rec.exists(), "the fake claude never ran:\n" + out)
        verdict = [l for l in out.splitlines() if l.startswith("verdict: ")][0]
        self.assertEqual(done.returncode, int(re.search(r"check exit (\d+)\)$", verdict).group(1)), out)
        self.assertIn(done.returncode, (0, 1, 2))
        self.assertTrue((self.root / "loop-real" / "bin" / "git").exists())


MEASURE = EXP / "measure_reply.py"


class MeasureReplyNoSavedFileTest(unittest.TestCase):
    """measure_reply.py --no-saved-file: the path a preview names is never opened, statted or resolved; the default still reads it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(os.path.realpath(self.tmp.name))

    def transcript(self, path_text, name="t.jsonl"):
        text = "<persisted-output>\nOutput too large. Full output saved to: %s\n\nPreview:\nSWEEP\n</persisted-output>" % path_text
        items = [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "toolu_a", "name": "Agent", "input": {"subagent_type": INVESTIGATE, "prompt": "Look."}}]}},
                 {"type": "user", "parent_tool_use_id": None, "message": {"content": [{"type": "tool_result", "tool_use_id": "toolu_a", "content": text}]}}]
        path = self.base / name
        path.write_text(jsonl(items), encoding="utf-8")
        return path

    def measure(self, *args, timeout=15):
        done = subprocess.run([sys.executable, str(MEASURE), "--marker", "INVESTIGATE REPORT ENDS"] + [str(a) for a in args], capture_output=True, text=True,
                              timeout=timeout, stdin=subprocess.DEVNULL)
        return done.returncode, done.stdout + done.stderr

    def row(self, out):
        return [l for l in out.splitlines() if l.startswith("top\t")][0].split("\t")

    def test_the_default_still_reads_the_planted_file_and_the_flag_does_not(self):
        planted = self.base / "planted.json"
        planted.write_text("x\nINVESTIGATE REPORT ENDS\n", encoding="utf-8")
        t = self.transcript(planted)
        code, out = self.measure("--transcript", t)
        self.assertEqual((code, self.row(out)[-3:]), (0, [str(planted), "26", "saved-whole"]), out)
        code, out = self.measure("--transcript", t, "--no-saved-file")
        self.assertEqual((code, self.row(out)[-3:]), (0, [str(planted), "-", "not read (--no-saved-file)"]), out)

    def test_a_fifo_a_folder_dev_zero_a_missing_path_and_a_tilde_path_are_reported_unread_and_unchanged(self):
        fifo = self.base / "pipe"
        os.mkfifo(str(fifo))
        folder = self.base / "folder"
        folder.mkdir()
        for path in (fifo, folder, "/dev/zero", "/dev/stdin", self.base / "missing", "~/no-such-file-here", "../../etc/passwd", "relative/x"):
            with self.subTest(path=str(path)):
                code, out = self.measure("--transcript", self.transcript(path), "--no-saved-file", timeout=8)
                self.assertEqual((code, self.row(out)[-3:]), (0, [str(path), "-", "not read (--no-saved-file)"]), out)

    def test_no_file_call_names_the_path_in_process(self):
        spec = importlib.util.spec_from_file_location("measure_reply_adv", str(MEASURE))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        target = str(self.base / "secret-target.json")
        (self.base / "secret-target.json").write_text("INVESTIGATE REPORT ENDS\n", encoding="utf-8")
        t = self.transcript(target)
        seen = []
        real = {name: getattr(Path, name) for name in ("read_bytes", "stat", "resolve", "expanduser", "exists", "is_file", "open")}

        def wrap(name):
            def fn(self_, *a, **k):
                if "secret-target" in str(self_) or str(self_).startswith("~"):
                    seen.append((name, str(self_)))
                return real[name](self_, *a, **k)
            return fn

        with mock.patch.multiple(Path, **{n: wrap(n) for n in real}):
            lines = mod.analyse_transcript(str(t), "INVESTIGATE REPORT ENDS", False)
        self.assertEqual(seen, [])
        self.assertTrue(lines[0].endswith("\t-\tnot read (--no-saved-file)"), lines)

    def test_the_flag_applies_to_a_harness_result_trace_too(self):
        planted = self.base / "planted.json"
        planted.write_text("INVESTIGATE REPORT ENDS\n", encoding="utf-8")
        trace = self.transcript(planted, "trace.jsonl")
        agg = self.base / "aggregate-result.json"
        agg.write_text(json.dumps({"cases": [{"name": "reply-size-150", "arms": {"a": [{"tracePath": str(trace)}]}}]}), encoding="utf-8")
        code, out = self.measure("--harness", agg)
        self.assertIn("saved-whole", out)
        code, out = self.measure("--harness", agg, "--no-saved-file")
        self.assertEqual(code, 0, out)
        self.assertNotIn("saved-whole", out)
        self.assertIn("not read (--no-saved-file)", out)

    def test_the_flag_with_both_sources_is_still_a_usage_error_and_a_whole_result_is_untouched(self):
        t = self.transcript("/x")
        code, out = self.measure("--transcript", t, "--harness", t, "--no-saved-file")
        self.assertEqual(code, 2, out)
        whole = self.base / "w.jsonl"
        items = [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "toolu_a", "name": "Agent", "input": {"subagent_type": "x", "prompt": "p"}}]}},
                 {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "toolu_a", "content": "ok\nINVESTIGATE REPORT ENDS"}]}}]
        whole.write_text(jsonl(items), encoding="utf-8")
        self.assertEqual(self.measure("--transcript", whole)[1], self.measure("--transcript", whole, "--no-saved-file")[1])

    def test_a_flag_value_is_not_accepted(self):
        code, out = self.measure("--transcript", self.transcript("/x"), "--no-saved-file=1")
        self.assertEqual(code, 2, out)



class QaFixBatchTest(FullBase):
    """Fix batch 2: the parts path that appears while the session runs, a failed save, strict stdout encodings."""

    def rescore_real(self, *extra, transcript=None, label="t1", repo=None, root=None):
        return self.run_copy("--label=" + label, "--transcript", transcript or self.default_run, "--repo", repo or self.base, "--root", root or self.root, *extra)

    def outside(self):
        out = self.base / "outside"
        out.mkdir()
        (out / "victim.txt").write_text("victim", encoding="utf-8")
        return out

    def planted_run(self, kind, outside):
        return self.full_real(env={"FAKE_PLANT": "%s|%s" % (kind, outside)})

    def assert_refused_save(self, code, out, outside):
        lines = out.splitlines()
        root = os.path.realpath(str(self.root))
        self.assertIn("CAN'T SAVE: %s appeared while the session ran; nothing written there" % os.path.join(root, "parts-f1"), lines)
        self.assertIn("parts written: 0 (0 from tool_use_result)", lines)
        self.assertIn("NOTE: the driving session's parts: no parts folder", lines)
        self.assertTrue(any(l.startswith("verdict: CAN'T CHECK") and l.endswith("(check exit 2)") for l in lines), out)
        self.assertEqual(code, 2, out)
        self.assertTrue(any(l.startswith("top\t") for l in lines), "measure_reply still runs")
        self.assertNotIn("Traceback", out)
        self.assertEqual(sorted(os.listdir(str(outside))), ["victim.txt"], "nothing may be made in the folder the link points at")
        self.assertEqual((outside / "victim.txt").read_text(encoding="utf-8"), "victim")

    def test_a_dangling_link_a_folder_link_a_file_an_empty_folder_and_a_hard_linked_part_planted_at_parts_are_never_written_through(self):
        for kind in ("dangling", "dirlink", "file", "empty", "hardlink"):
            with self.subTest(kind=kind):
                self.setUp()
                outside = self.outside()
                code, out = self.planted_run(kind, outside)
                self.assertTrue(self.rec.exists(), out)
                self.assert_refused_save(code, out, outside)
                parts = self.root / "parts-f1"
                self.assertEqual((parts.is_symlink(), parts.is_file(), parts.is_dir() and not parts.is_symlink()),
                                 {"dangling": (True, False, False), "dirlink": (True, False, False), "file": (False, True, False),
                                  "empty": (False, False, True), "hardlink": (False, False, True)}[kind])
                if kind == "empty":
                    self.assertEqual(os.listdir(str(parts)), [])
                if kind == "file":
                    self.assertEqual(parts.read_text(encoding="utf-8"), "planted")
                if kind == "hardlink":
                    self.assertEqual(os.listdir(str(parts)), ["part-1.md"])
                    self.assertEqual(os.stat(str(parts / "part-1.md")).st_nlink, 2)

    def test_a_link_planted_at_the_fixture_folder_is_not_written_through_either(self):
        outside = self.outside()
        code, out = self.planted_run("parentlink", outside)
        self.assertTrue(self.rec.exists(), out)
        self.assertEqual(sorted(os.listdir(str(outside))), ["victim.txt"], out)
        self.assertEqual((outside / "victim.txt").read_text(encoding="utf-8"), "victim")
        self.assertNotIn("Traceback", out)
        self.assertEqual(sorted(os.listdir(str(self.root / "parts-f1"))), ["part-1.md", "part-2.md", "part-3.md"])

    def test_the_rescore_form_has_no_session_so_a_parts_folder_that_exists_is_refused_or_replaced_with_force_never_taken_for_planted(self):
        self.root.mkdir(mode=0o700)
        old = self.root / "parts-t1"
        old.mkdir()
        (old / "part-1.md").write_text("old", encoding="utf-8")
        code, out = self.rescore_real()
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("CAN'T RUN: "), out)
        self.assertNotIn("appeared", out)
        code, out = self.rescore_real("--force")
        self.assertNotIn("appeared", out)
        self.assertIn("parts written: 3 (1 from tool_use_result)", out.splitlines())
        self.assertEqual(sorted(os.listdir(str(old))), ["part-1.md", "part-2.md", "part-3.md"])

    def test_force_in_the_rescore_form_on_a_dangling_link_a_file_and_a_hard_linked_part(self):
        self.root.mkdir(mode=0o700)
        outside = self.outside()
        os.symlink(str(outside / "gone"), str(self.root / "parts-t1"))
        code, out = self.rescore_real("--force")
        self.assertEqual(code, 2, out)
        self.assertIn("is a symlink", out)
        self.assertFalse((outside / "gone").exists())
        os.unlink(str(self.root / "parts-t1"))
        (self.root / "parts-t1").write_text("a file", encoding="utf-8")
        code, out = self.rescore_real("--force")
        self.assertIn("parts written: 3 (1 from tool_use_result)", out.splitlines())
        shutil.rmtree(str(self.root / "parts-t1"))
        (self.root / "parts-t1").mkdir()
        os.link(str(outside / "victim.txt"), str(self.root / "parts-t1" / "part-1.md"))
        code, out = self.rescore_real("--force")
        self.assertIn("parts written: 3 (1 from tool_use_result)", out.splitlines())
        self.assertEqual((outside / "victim.txt").read_text(encoding="utf-8"), "victim")
        self.assertEqual(os.stat(str(outside / "victim.txt")).st_nlink, 1)

    def test_a_driving_part_that_is_a_hard_link_is_a_regular_file_and_is_compared(self):
        self.root.mkdir(mode=0o700)
        driving = self.base / "driving"
        driving.mkdir()
        keep = self.base / "keep.md"
        for i in range(3):
            (driving / ("part-%d.md" % (i + 1))).write_text(REPORTS[i] + "\n", encoding="utf-8")
        os.link(str(driving / "part-1.md"), str(keep))
        code, out = self.rescore_real("--saved-parts", driving)
        self.assertEqual(out.splitlines()[-1], "NOTE: the driving session's parts: same in all 3")

    def test_today_a_driving_folder_that_is_itself_a_symlink_to_a_folder_is_followed(self):
        real = self.base / "real-driving"
        real.mkdir()
        for i in range(3):
            (real / ("part-%d.md" % (i + 1))).write_text(REPORTS[i] + "\n", encoding="utf-8")
        link = self.base / "driving-link"
        link.symlink_to(real)
        code, out = self.rescore_real("--saved-parts", link)
        self.assertEqual(out.splitlines()[-1], "NOTE: the driving session's parts: same in all 3")

    # ---- fix 3
    def inprocess(self, *argv, patch=None):
        mod = load_module()
        out = io.StringIO()
        ctx = patch(mod) if patch else contextlib.nullcontext()
        with ctx, contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = mod.main([str(a) for a in argv])
        return code, out.getvalue(), mod

    def failing_second_write(self, mod):
        real = mod.save_parts.write_part
        calls = []

        def fn(path, lines):
            calls.append(path)
            if len(calls) == 2:
                raise OSError(28, "No space left on device")
            return real(path, lines)

        return mock.patch.object(mod.save_parts, "write_part", fn)

    def test_a_save_that_fails_halfway_is_named_and_parts_written_matches_the_files_on_disk(self):
        code, out, mod = self.inprocess(*self.rescore_argv("t1"), patch=self.failing_second_write)
        on_disk = sorted(os.listdir(str(self.root / "parts-t1")))
        self.assertEqual(on_disk, ["part-1.md"])
        lines = out.splitlines()
        self.assertTrue(any(l.startswith("CAN'T SAVE: OSError: ") and "No space left" in l for l in lines), out)
        self.assertIn("parts written: %d (0 from tool_use_result)" % len(on_disk), lines)

    def test_a_save_that_writes_nothing_reports_zero_parts_written(self):
        def patch(mod):
            return mock.patch.object(mod.save_parts, "write_part", side_effect=OSError(28, "No space left on device"))
        code, out, mod = self.inprocess(*self.rescore_argv("t1"), patch=patch)
        self.assertEqual(os.listdir(str(self.root / "parts-t1")), [])
        self.assertIn("parts written: 0 (0 from tool_use_result)", out.splitlines())

    def test_a_save_that_fails_halfway_never_ends_as_a_proved_loop_or_exit_zero(self):
        code, out, mod = self.inprocess(*self.rescore_argv("t1"), patch=self.failing_second_write)
        self.assertNotEqual(code, 0, out)
        self.assertNotIn("LOOP PROVED", out)
        self.assertTrue(any(l.startswith("verdict: ") and not l.startswith("verdict: LOOP PROVED") for l in out.splitlines()), out)

    def test_a_keyboard_interrupt_in_the_save_is_not_swallowed(self):
        def patch(mod):
            return mock.patch.object(mod.save_parts, "main", side_effect=KeyboardInterrupt)
        with self.assertRaises(KeyboardInterrupt):
            self.inprocess(*self.rescore_argv("t1"), patch=patch)

    def test_every_exception_type_from_the_save_is_named_the_run_goes_on_and_a_checker_failure_is_still_the_exit(self):
        for exc in (ValueError("bad"), KeyError("k"), MemoryError(), RecursionError("deep"), UnicodeEncodeError("ascii", "\u00e9", 0, 1, "nope")):
            with self.subTest(exc=type(exc).__name__):
                self.setUp()

                def patch(mod, exc=exc):
                    return mock.patch.object(mod.save_parts, "main", side_effect=exc)
                code, out, mod = self.inprocess(*self.rescore_argv("t1"), patch=patch)
                lines = out.splitlines()
                self.assertTrue(any(l.startswith("CAN'T SAVE: %s: " % type(exc).__name__) for l in lines), out)
                self.assertEqual(code, 2, out)
                self.assertEqual(len([l for l in lines if l.startswith("session exit:")]), 1)

    def test_today_a_system_exit_zero_from_the_save_ends_the_run_with_exit_zero_and_no_summary(self):
        # SystemExit is not an Exception, so fix 3 does not catch it; the guard in __main__ maps SystemExit(0) to exit 0. Nothing in save_parts raises it today
        mod = load_module()
        with mock.patch.object(mod.save_parts, "main", side_effect=SystemExit(0)):
            done = io.StringIO()
            with contextlib.redirect_stdout(done):
                with self.assertRaises(SystemExit):
                    mod.main([str(a) for a in self.rescore_argv("t1")])
        self.assertNotIn("session exit:", done.getvalue())

    def test_today_a_transcript_path_that_starts_with_a_dash_is_a_usage_error_from_save_parts_exit_two_without_a_summary(self):
        run = self.base / "-x.jsonl"
        run.write_text(jsonl(events()), encoding="utf-8")
        done = subprocess.run([sys.executable, str(self.copy / "run_big_sweep.py"), "--label=t1", "--transcript=-x.jsonl", "--repo", str(self.base), "--root", str(self.root)],
                              cwd=str(self.base), capture_output=True, text=True, env=self.env, stdin=subprocess.DEVNULL)
        self.assertEqual(done.returncode, 2, done.stdout + done.stderr)
        self.assertNotIn("session exit:", done.stdout)

    # ---- fixes 1 and 4: strict output encodings
    def strict(self, encoding, *args, cwd=None):
        env = dict(self.env, PYTHONIOENCODING=encoding)
        return subprocess.run([sys.executable, str(self.copy / "run_big_sweep.py")] + [str(a) for a in args], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", env=env, cwd=cwd, stdin=subprocess.DEVNULL, timeout=60)

    def test_ascii_strict_stdout_with_a_non_ascii_root_repo_transcript_and_a_lone_surrogate_prints_escaped_lines_and_no_traceback(self):
        root = self.base / "r\u00e9pertoire-\u4e2d"
        repo = self.base / "d\u00e9p\u00f4t"
        repo.mkdir()
        items = events()
        items[3]["message"]["content"][0]["content"] = "bad \ud800 lone"      # the first dispatch's result
        run = self.base / "run-\u00e9.jsonl"
        run.write_bytes(jsonl(items).replace("\\ud800", "\\ud800").encode("utf-8"))
        done = self.strict("ascii:strict", "--label=t1", "--transcript", run, "--repo", repo, "--root", root)
        out = done.stdout + done.stderr
        self.assertNotIn("Traceback", out)
        self.assertEqual(done.returncode, 2, out)
        lines = done.stdout.splitlines()
        self.summary(done.stdout)
        self.assertTrue(all(ord(c) < 128 for c in done.stdout), "stdout must hold only ASCII")
        self.assertTrue(any("\\xe9" in l or "\\u00e9" in l for l in lines), done.stdout)

    def test_ascii_strict_with_a_save_that_names_a_non_ascii_path_in_cant_save_does_not_crash(self):
        outside = self.outside()
        root = self.base / "r\u00e9"
        env_plant = {"FAKE_PLANT": "dirlink|%s" % outside}
        env = dict(self.env, PYTHONIOENCODING="ascii:strict", **env_plant)
        done = subprocess.run([sys.executable, str(self.copy / "run_big_sweep.py"), "--label=f1", "--plugin-dir", str(self.plugin), "--root", str(root)],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, stdin=subprocess.DEVNULL, timeout=60)
        self.assertNotIn("Traceback", done.stdout + done.stderr)
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertIn("appeared while the session ran", done.stdout)
        self.assertTrue(all(ord(c) < 128 for c in done.stdout))
        self.assertEqual(os.listdir(str(outside)), ["victim.txt"])

    def test_utf8_strict_with_a_surrogate_in_a_prompt_a_preview_and_a_final_result_measures_and_prints(self):
        block = {"type": "tool_result", "tool_use_id": "toolu_t0", "content": "preview \ud83d broken\nno marker"}
        items = [started("r1", READER, "Read.", 3),
                 {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "toolu_t0", "name": "Agent",
                                                               "input": {"subagent_type": INVESTIGATE + "\ud800", "prompt": "first \udfff line\nsecond"}}]}},
                 {"type": "user", "message": {"content": [block]}}, {"type": "result", "result": "done \ud800"}]
        run = self.base / "s.jsonl"
        run.write_bytes(jsonl(items).encode("utf-8"))
        for enc in ("utf-8:strict", "ascii:strict"):
            with self.subTest(enc=enc):
                done = subprocess.run([sys.executable, str(EXP / "measure_reply.py"), "--transcript", str(run), "--marker", "INVESTIGATE REPORT ENDS"],
                                      capture_output=True, text=True, encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONIOENCODING=enc), stdin=subprocess.DEVNULL)
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                self.assertNotIn("Traceback", done.stderr)
                self.assertIn("\\ud800", done.stdout)
                self.assertIn("\\udfff", done.stdout)
                self.assertIn("\\ud83d", done.stdout)

    def test_measure_reply_harness_with_surrogates_in_the_evidence_and_the_error_path_prints_under_strict_output(self):
        evidence = "RECEIVED: a \ud800 b\nSAVED OUTPUT: x\nreport \udfff body\nEND-OF-REPORT"
        agg = self.base / "agg.json"
        agg.write_text(json.dumps({"cases": [{"name": "reply-size-150", "arms": {"a": [{"graders": [{"name": "keep-report", "evidence": evidence}]}]}}]}), encoding="utf-8")
        for enc in ("utf-8:strict", "ascii:strict"):
            with self.subTest(enc=enc):
                done = subprocess.run([sys.executable, str(EXP / "measure_reply.py"), "--harness", str(agg), "--marker", "M"], capture_output=True, text=True,
                                      encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONIOENCODING=enc), stdin=subprocess.DEVNULL)
                self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                self.assertNotIn("Traceback", done.stderr)
                self.assertIn("\\ud800", done.stdout)
        done = subprocess.run([sys.executable, str(EXP / "measure_reply.py"), "--transcript", str(self.base / "nope-\u00e9.jsonl"), "--marker", "M"], capture_output=True,
                              text=True, encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONIOENCODING="ascii:strict"), stdin=subprocess.DEVNULL)
        self.assertEqual((done.returncode, "Traceback" in done.stderr), (2, False), done.stdout + done.stderr)
        self.assertTrue(done.stdout.startswith("CAN'T MEASURE: "), done.stdout)

    def test_today_measure_reply_by_hand_on_a_saved_path_with_a_lone_surrogate_still_crashes_without_the_flag(self):
        # fix 4 closes the printing and the size; the default read of a saved-to path that holds a lone surrogate is outside it
        block = {"type": "tool_result", "tool_use_id": "toolu_t0", "content": "Full output saved to: /tmp/x\ud800y\nno marker"}
        items = [{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "toolu_t0", "name": "Agent", "input": {"subagent_type": "x", "prompt": "p"}}]}},
                 {"type": "user", "message": {"content": [block]}}]
        run = self.base / "p.jsonl"
        run.write_bytes(jsonl(items).encode("utf-8"))
        done = subprocess.run([sys.executable, str(EXP / "measure_reply.py"), "--transcript", str(run), "--marker", "M"], capture_output=True, text=True,
                              encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        flagged = subprocess.run([sys.executable, str(EXP / "measure_reply.py"), "--transcript", str(run), "--marker", "M", "--no-saved-file"], capture_output=True,
                                 text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        self.assertEqual(flagged.returncode, 0, flagged.stderr)
        self.assertEqual((done.returncode != 0, "Traceback" in done.stderr), (True, True), done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
