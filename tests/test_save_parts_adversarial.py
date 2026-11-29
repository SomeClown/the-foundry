"""Adversarial round on Task 2 of the steadier-measuring batch: evals-expensive/save_parts.py.

Every transcript is a literal built here; every folder is a fresh temp one; nothing outside it is opened (a pointer names a planted file or a
FIFO, and the tests prove by result that it was never read). No model session starts. Standard library only; runs on Python 3.9.

Tests named test_today_... pin a limit the brief does not forbid, so a change to it shows up.
"""

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "evals-expensive" / "save_parts.py"
INVESTIGATE = "the-foundry:investigate"
READER = "the-foundry:file-reader"
GONE = "part-%d.md: not written: the block is a persisted-output pointer and the event holds no tool_use_result text"
FROM_BLOCK = "part-%d.md: %d lines, from the tool_result block"
FROM_RESULT = "part-%d.md: %d lines, from tool_use_result (the block was a persisted-output pointer)"


def started(task_id, kind=INVESTIGATE, prompt="Look.", depth=1, **extra):
    e = {"type": "system", "subtype": "task_started", "task_id": task_id, "tool_use_id": "toolu_" + task_id, "subagent_type": kind,
         "prompt": prompt, "spawn_depth": depth}
    e.update(extra)
    return e


def returned(task_id, text, parent=None, trailer="\nagentId: a1 (use SendMessage)"):
    body = "\n".join("  " + line for line in text.split("\n"))
    block = {"type": "tool_result", "tool_use_id": "toolu_" + task_id, "content": [{"type": "text", "text": body + trailer}]}
    return {"type": "user", "parent_tool_use_id": parent, "message": {"role": "user", "content": [block]}}


def pointer(task_id, path, tool_use_result="absent", leading=""):
    block = {"type": "tool_result", "tool_use_id": "toolu_" + task_id,
             "content": leading + "<persisted-output>\nOutput too large (49.4KB). Full output saved to: %s\n\nPreview (first 2KB):\n</persisted-output>" % path}
    event = {"type": "user", "parent_tool_use_id": None, "message": {"role": "user", "content": [block]}}
    if tool_use_result != "absent":
        event["tool_use_result"] = tool_use_result
    return event


def text_result(text):
    return {"status": "completed", "content": [{"type": "text", "text": text}]}


def run_of(*middle):
    return [started("r1", READER, "Read `a.py`.", 3)] + list(middle)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.out = self.base / "parts"

    def write(self, events, name="run.jsonl", raw=None):
        path = self.base / name
        if raw is not None:
            path.write_bytes(raw)
        else:
            path.write_text("\n".join(json.dumps(e) for e in events) + "\n", encoding="utf-8")
        return path

    def save(self, transcript, *extra, out=None, env=None, timeout=30):
        done = subprocess.run([sys.executable, str(SCRIPT), "--transcript", str(transcript), "--out", str(out if out is not None else self.out)] + list(extra),
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env, stdin=subprocess.DEVNULL)
        return done.returncode, done.stdout, done.stderr

    def names(self, folder=None):
        return sorted(os.listdir(str(folder or self.out)))

    def text(self, name):
        return (self.out / name).read_bytes().decode("utf-8")

    def three(self):
        return self.write(run_of(started("a"), returned("a", "SWEEP IN PARTS: 1 areas not read\nA"), started("b"), returned("b", "SWEEP IN PARTS: 1 areas not read\nB"),
                                 started("c"), returned("c", "SWEEP IN PARTS: 0 areas not read\nC")))


class CountsAndNumberingTest(Base):
    def test_a_dispatch_with_no_result_does_not_take_a_number(self):
        # AC-1: the nth top-level result is part-n
        path = self.write(run_of(started("a"), started("b"), returned("b", "SWEEP IN PARTS: 0 areas not read\nB"), started("c"), returned("c", "C")))
        code, out, _ = self.save(path)
        self.assertEqual((code, out.splitlines()), (0, [FROM_BLOCK % (1, 2), FROM_BLOCK % (2, 1)]))
        self.assertEqual(self.text("part-1.md"), "SWEEP IN PARTS: 0 areas not read\nB\n")
        self.assertEqual(self.text("part-2.md"), "C\n")

    def test_results_that_have_no_dispatch_are_ignored(self):
        path = self.write(run_of(started("a"), returned("a", "A"), returned("ghost", "G"), returned("ghost2", "H")))
        code, out, _ = self.save(path)
        self.assertEqual((code, self.names()), (0, ["part-1.md"]))

    def test_results_arriving_out_of_order_are_numbered_by_dispatch_order(self):
        path = self.write(run_of(started("a"), started("b"), started("c"), returned("c", "C"), returned("a", "A"), returned("b", "B")))
        self.assertEqual(self.save(path)[0], 0)
        self.assertEqual([self.text("part-%d.md" % i) for i in (1, 2, 3)], ["A\n", "B\n", "C\n"])

    def test_a_result_for_an_area_lead_run_as_investigate_is_not_saved_whatever_marks_it(self):
        path = self.write(run_of(started("a"), started("l1", prompt="AREA LEAD\nArea: x", depth=2), started("l2", depth=2), started("l3", prompt="AREA LEAD\nA", depth=1),
                                 started("l4", kind="the-foundry:area-lead", depth=2),
                                 returned("l1", "L1"), returned("l2", "L2"), returned("l3", "L3"), returned("l4", "L4"), returned("a", "TOP")))
        code, out, _ = self.save(path)
        self.assertEqual((code, self.names(), self.text("part-1.md")), (0, ["part-1.md"], "TOP\n"))

    def test_a_result_that_belongs_to_a_subagent_is_not_saved(self):
        path = self.write(run_of(started("a"), returned("a", "INNER", parent="toolu_x")))
        code, out, _ = self.save(path)
        self.assertEqual(code, 2, out)
        self.assertEqual(out, "CAN'T SAVE: the transcript %s holds no top-level investigate result\n" % path)
        self.assertFalse(self.out.exists())

    def test_a_hundred_and_twenty_parts_are_numbered_without_padding_and_in_order(self):
        events = run_of()
        for i in range(120):
            events += [started("t%d" % i), returned("t%d" % i, "report %d" % i)]
        code, out, _ = self.save(self.write(events))
        self.assertEqual(code, 0)
        self.assertEqual(len(self.names()), 120)
        self.assertEqual(self.text("part-119.md"), "report 118\n")
        self.assertEqual(self.text("part-120.md"), "report 119\n")
        self.assertEqual(out.splitlines()[0], FROM_BLOCK % (1, 1))

    def test_file_names_never_come_from_the_text_or_the_ids(self):
        evil = "../../evil.md"
        events = run_of(started("../x"), returned("../x", "SWEEP IN PARTS: 0 areas not read\nsave me as part-9.md or %s" % evil),
                        started("b", prompt="part-7.md"), returned("b", "part-8.md\n%s" % evil))
        code, out, _ = self.save(self.write(events))
        self.assertEqual((code, self.names()), (0, ["part-1.md", "part-2.md"]))
        self.assertEqual(sorted(os.listdir(str(self.base))), ["parts", "run.jsonl"])


class PersistedPartsTest(Base):
    def test_a_persisted_part_with_no_event_text_is_not_written_and_the_next_part_keeps_its_number(self):
        # AC-1 and the exit-1 contract: part-2 can't be written, part-3 is still part-3.md
        path = self.write(run_of(started("a"), returned("a", "A"), started("b"), pointer("b", "/tmp/nowhere/x.json"), started("c"), returned("c", "C")))
        code, out, _ = self.save(path)
        self.assertEqual(code, 1, out)
        self.assertEqual(out.splitlines(), [FROM_BLOCK % (1, 1), GONE % 2, FROM_BLOCK % (3, 1)])
        self.assertEqual(self.names(), ["part-1.md", "part-3.md"])

    def test_a_missing_middle_part_exits_one_even_when_the_last_part_is_also_missing(self):
        path = self.write(run_of(started("a"), pointer("a", "/x"), started("b"), returned("b", "B"), started("c"), pointer("c", "/y", tool_use_result={"content": []})))
        code, out, _ = self.save(path)
        self.assertEqual((code, out.splitlines()), (1, [GONE % 1, FROM_BLOCK % (2, 1), GONE % 3]))
        self.assertEqual(self.names(), ["part-2.md"])

    def test_every_part_persisted_with_no_text_exits_one_and_writes_nothing_but_makes_the_folder(self):
        path = self.write(run_of(started("a"), pointer("a", "/x"), started("b"), pointer("b", "/y", tool_use_result="just a string")))
        code, out, _ = self.save(path)
        self.assertEqual((code, self.names()), (1, []))

    def test_a_pointer_with_text_in_the_event_is_saved_with_every_indent_kept_and_trailing_blanks_dropped(self):
        text = "noise\nSWEEP IN PARTS: 1 areas not read\n# H\n  - x\n    - y\n\t- tab\n  \n\nlast  \n\n   \n"
        path = self.write(run_of(started("a"), pointer("a", "/nowhere", text_result(text))))
        code, out, _ = self.save(path)
        self.assertEqual((code, out.splitlines()), (0, [FROM_RESULT % (1, 8)]))
        self.assertEqual(self.text("part-1.md"), "SWEEP IN PARTS: 1 areas not read\n# H\n  - x\n    - y\n\t- tab\n\n\nlast\n")

    def test_a_whitespace_led_pointer_is_still_a_pointer(self):
        path = self.write(run_of(started("a"), pointer("a", "/nowhere", text_result("SWEEP IN PARTS: 0 areas not read\n  - n"), leading="  \n")))
        code, out, _ = self.save(path)
        self.assertEqual((code, self.text("part-1.md")), (0, "SWEEP IN PARTS: 0 areas not read\n  - n\n"))

    def test_the_pointer_path_is_never_opened_planted_file_fifo_and_folder(self):
        planted = self.base / "planted.json"
        planted.write_text("SWEEP IN PARTS: 0 areas not read\nFROM THE FILE\n", encoding="utf-8")
        fifo = self.base / "pipe"
        os.mkfifo(str(fifo))
        folder = self.base / "afolder"
        folder.mkdir()
        (folder / "inside.txt").write_text("keep", encoding="utf-8")
        events = run_of(started("a"), pointer("a", str(planted), text_result("FROM THE EVENT")),
                        started("b"), pointer("b", str(fifo), text_result("FIFO EVENT")),
                        started("c"), pointer("c", str(folder), text_result("FOLDER EVENT")),
                        started("d"), pointer("d", "/dev/zero", text_result("ZERO EVENT")),
                        started("e"), pointer("e", str(fifo), "no text here"))
        code, out, _ = self.save(self.write(events), timeout=30)
        self.assertEqual(code, 1, out)
        self.assertEqual([self.text("part-%d.md" % i) for i in (1, 2, 3, 4)], ["FROM THE EVENT\n", "FIFO EVENT\n", "FOLDER EVENT\n", "ZERO EVENT\n"])
        self.assertEqual(out.splitlines()[-1], GONE % 5)
        self.assertEqual(planted.read_text(encoding="utf-8"), "SWEEP IN PARTS: 0 areas not read\nFROM THE FILE\n")
        self.assertEqual(os.listdir(str(folder)), ["inside.txt"])
        self.assertTrue(stat.S_ISFIFO(os.stat(str(fifo)).st_mode))

    def test_a_pointer_whose_path_is_the_out_folder_or_a_part_file_changes_nothing_there(self):
        self.out.mkdir()
        victim = self.out / "x.txt"
        victim.write_text("keep", encoding="utf-8")
        events = run_of(started("a"), pointer("a", str(self.out / "part-1.md"), text_result("A")), started("b"), pointer("b", str(self.out), text_result("B")))
        code, out, _ = self.save(self.write(events))
        self.assertEqual((code, self.names(), victim.read_text(encoding="utf-8")), (0, ["part-1.md", "part-2.md", "x.txt"], "keep"))
        self.assertEqual((self.text("part-1.md"), self.text("part-2.md")), ("A\n", "B\n"))

    def test_today_a_tool_use_result_of_only_spaces_is_taken_as_the_report_and_writes_a_file_of_one_newline(self):
        path = self.write(run_of(started("a"), pointer("a", "/x", text_result("   "))))
        code, out, _ = self.save(path)
        self.assertEqual((code, out.splitlines(), self.text("part-1.md")), (0, [FROM_RESULT % (1, 0)], "\n"))

    def test_the_tool_use_result_of_an_ordinary_block_is_never_used(self):
        ev = returned("a", "REAL")
        ev["tool_use_result"] = text_result("FAKE")
        code, out, _ = self.save(self.write(run_of(started("a"), ev)))
        self.assertEqual((code, self.text("part-1.md")), (0, "REAL\n"))


class RefusalAndForceTest(Base):
    def test_a_folder_holding_a_part_file_is_refused_with_the_exact_line_and_nothing_changes(self):
        self.out.mkdir()
        (self.out / "part-4.md").write_text("old", encoding="utf-8")
        (self.out / "notes.txt").write_text("n", encoding="utf-8")
        code, out, _ = self.save(self.three())
        self.assertEqual((code, out), (2, "CAN'T SAVE: %s already holds part files; --force replaces them\n" % self.out))
        self.assertEqual((self.names(), self.text("part-4.md")), (["notes.txt", "part-4.md"], "old"))

    def test_a_folder_of_unrelated_files_and_near_miss_names_is_not_refused_and_nothing_is_removed(self):
        self.out.mkdir()
        keep = ["notes.txt", "part-1.md.bak", "part-.md", "part-x.md", "xpart-1.md", "part-1.mdx", "part-1.md~", ".part-1.md", "part_1.md", "part- 1.md"]
        for name in keep:
            (self.out / name).write_text("keep", encoding="utf-8")
        code, out, _ = self.save(self.three(), "--force")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.names(), sorted(keep + ["part-1.md", "part-2.md", "part-3.md"]))
        self.assertTrue(all((self.out / n).read_text(encoding="utf-8") == "keep" for n in keep))

    def test_today_on_a_case_insensitive_disk_an_unrelated_Part_1_md_collides_with_part_1_md_and_is_a_crash_exit_two(self):
        self.out.mkdir()
        (self.out / "Part-1.md").write_text("keep", encoding="utf-8")
        (self.out / "part-1.MD").write_text("keep", encoding="utf-8")
        insensitive = (self.out / "PART-1.MD").exists()
        code, out, _ = self.save(self.three())
        self.assertEqual(code, 2 if insensitive else 0, out)
        if insensitive:
            self.assertTrue(out.startswith("CAN'T SAVE: internal error, FileExistsError"), out)
            self.assertEqual((self.out / "Part-1.md").read_text(encoding="utf-8"), "keep")

    def test_near_miss_names_alone_do_not_trigger_the_refusal(self):
        self.out.mkdir()
        (self.out / "part-1.md.bak").write_text("keep", encoding="utf-8")
        self.assertEqual(self.save(self.three())[0], 0)

    def test_force_removes_every_part_file_including_ones_the_new_run_will_not_rewrite(self):
        self.out.mkdir()
        for n in (1, 2, 3, 4, 9, 10, 100):
            (self.out / ("part-%d.md" % n)).write_text("old", encoding="utf-8")
        (self.out / "keep.txt").write_text("keep", encoding="utf-8")
        code, out, _ = self.save(self.three(), "--force")
        self.assertEqual((code, self.names()), (0, ["keep.txt", "part-1.md", "part-2.md", "part-3.md"]))
        self.assertTrue(self.text("part-1.md").endswith("A\n"))

    def test_force_on_a_symlink_named_like_a_part_file_removes_the_link_not_its_target(self):
        self.out.mkdir()
        target = self.base / "target.txt"
        target.write_text("precious", encoding="utf-8")
        os.symlink(str(target), str(self.out / "part-1.md"))
        code, out, _ = self.save(self.three())
        self.assertEqual(code, 2, out)   # the link counts as a part file, so it is refused
        self.assertEqual(target.read_text(encoding="utf-8"), "precious")
        code, out, _ = self.save(self.three(), "--force")
        self.assertEqual(code, 0, out)
        self.assertEqual(target.read_text(encoding="utf-8"), "precious")
        self.assertFalse((self.out / "part-1.md").is_symlink())
        self.assertEqual(self.text("part-1.md"), "SWEEP IN PARTS: 1 areas not read\nA\n")

    def test_a_dangling_symlink_named_like_a_part_file_is_never_written_through(self):
        self.out.mkdir()
        elsewhere = self.base / "elsewhere.txt"
        os.symlink(str(elsewhere), str(self.out / "part-2.md"))
        self.assertEqual(self.save(self.three())[0], 2)
        self.assertEqual(self.save(self.three(), "--force")[0], 0)
        self.assertFalse(elsewhere.exists())

    def test_force_does_not_follow_a_symlinked_part_folder_name_inside_out(self):
        self.out.mkdir()
        real = self.base / "real"
        real.mkdir()
        (real / "part-1.md").write_text("keep", encoding="utf-8")
        os.symlink(str(real), str(self.out / "sub"))
        code, out, _ = self.save(self.three(), "--force")
        self.assertEqual((code, (real / "part-1.md").read_text(encoding="utf-8")), (0, "keep"))

    def test_today_a_directory_named_like_a_part_file_stops_force_with_exit_two_after_removing_earlier_part_files(self):
        # the brief: --force removes only files matching the part pattern; a folder named part-2.md matches the name but is not a file.
        # os.remove fails on it, the crash is exit 2, and part-1.md (earlier in sorted order) is already gone
        self.out.mkdir()
        (self.out / "part-1.md").write_text("old", encoding="utf-8")
        (self.out / "part-2.md").mkdir()
        code, out, _ = self.save(self.three(), "--force")
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("CAN'T SAVE: internal error, "), out)
        self.assertTrue((self.out / "part-2.md").is_dir())
        self.assertFalse((self.out / "part-1.md").exists())

    def test_today_non_ascii_digits_in_a_part_name_count_as_a_part_file(self):
        self.out.mkdir()
        (self.out / "part-٣.md").write_text("old", encoding="utf-8")
        self.assertEqual(self.save(self.three())[0], 2)
        self.assertEqual(self.save(self.three(), "--force")[0], 0)
        self.assertEqual(self.names(), ["part-1.md", "part-2.md", "part-3.md"])

    def test_a_refused_run_changes_no_byte_in_the_folder_and_makes_no_file_elsewhere(self):
        self.out.mkdir()
        (self.out / "part-1.md").write_text("old", encoding="utf-8")
        path = self.three()
        before = sorted(os.listdir(str(self.base)))
        self.save(path)
        self.assertEqual(sorted(os.listdir(str(self.base))), before)
        self.assertEqual(self.text("part-1.md"), "old")

    def test_a_missing_folder_is_made_with_its_missing_parents(self):
        deep = self.base / "a" / "b" / "c"
        code, out, _ = self.save(self.three(), out=deep)
        self.assertEqual((code, self.names(deep)), (0, ["part-1.md", "part-2.md", "part-3.md"]))


class OutPathTest(Base):
    def test_out_being_a_file_is_cant_save_and_the_file_is_untouched(self):
        self.out.write_text("i am a file", encoding="utf-8")
        code, out, _ = self.save(self.three())
        self.assertEqual((code, out), (2, "CAN'T SAVE: %s is a file, not a folder\n" % self.out))
        self.assertEqual(self.out.read_text(encoding="utf-8"), "i am a file")
        self.assertEqual(self.save(self.three(), "--force")[0], 2)
        self.assertEqual(self.out.read_text(encoding="utf-8"), "i am a file")

    def test_out_being_a_symlink_to_a_file_is_refused_and_the_file_is_untouched(self):
        target = self.base / "t.txt"
        target.write_text("keep", encoding="utf-8")
        os.symlink(str(target), str(self.out))
        code, out, _ = self.save(self.three())
        self.assertEqual((code, target.read_text(encoding="utf-8")), (2, "keep"))
        self.assertIn("CAN'T SAVE: ", out)

    def test_today_out_being_a_symlink_to_a_folder_writes_into_the_folder_it_points_at(self):
        real = self.base / "real"
        real.mkdir()
        os.symlink(str(real), str(self.out))
        code, out, _ = self.save(self.three())
        self.assertEqual((code, self.names(real)), (0, ["part-1.md", "part-2.md", "part-3.md"]))

    def test_today_force_through_a_symlink_to_a_folder_removes_its_part_files_and_only_those(self):
        real = self.base / "real"
        real.mkdir()
        (real / "part-1.md").write_text("old", encoding="utf-8")
        (real / "other.txt").write_text("keep", encoding="utf-8")
        os.symlink(str(real), str(self.out))
        self.assertEqual(self.save(self.three())[0], 2)
        code, out, _ = self.save(self.three(), "--force")
        self.assertEqual((code, self.names(real)), (0, ["other.txt", "part-1.md", "part-2.md", "part-3.md"]))

    def test_today_out_being_a_dangling_symlink_is_exit_two_through_the_crash_path_and_makes_nothing(self):
        gone = self.base / "gone"
        os.symlink(str(gone), str(self.out))
        code, out, _ = self.save(self.three())
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("CAN'T SAVE: "), out)
        self.assertFalse(gone.exists())

    def test_a_read_only_out_folder_is_exit_two_not_a_traceback(self):
        self.out.mkdir()
        os.chmod(str(self.out), 0o500)
        self.addCleanup(os.chmod, str(self.out), 0o700)
        if os.access(str(self.out), os.W_OK):
            self.skipTest("this user can write to a mode 0500 folder (root?)")
        code, out, err = self.save(self.three())
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("CAN'T SAVE: internal error, "), out)
        self.assertNotIn("Traceback", out + err)

    def test_an_empty_out_name_is_not_a_crash(self):
        code, out, err = self.save(self.three(), out="")
        self.assertEqual(code, 2, out + err)
        self.assertNotIn("Traceback", out + err)


class ExitCodeTest(Base):
    def test_zero_when_every_part_is_written(self):
        self.assertEqual(self.save(self.three())[0], 0)

    def test_exit_two_for_an_unreadable_transcript_a_missing_one_a_folder_and_one_with_no_reader_task(self):
        folder = self.base / "afolder"
        folder.mkdir()
        cases = {"missing": self.base / "missing.jsonl", "folder": folder, "empty": self.write([], "empty.jsonl"),
                 "no reader": self.write([started("a"), returned("a", "A")], "noreader.jsonl"),
                 "garbage": self.write(None, "garbage.jsonl", raw=b"\xff\xfe not json\n{{{\n")}
        for label, path in cases.items():
            with self.subTest(label=label):
                code, out, err = self.save(path)
                self.assertEqual(code, 2, out + err)
                self.assertTrue(out.startswith("CAN'T SAVE: "), out)
                self.assertNotIn("Traceback", out + err)
                self.assertFalse(self.out.exists(), "a refused transcript must not leave the folder behind")

    def test_today_a_transcript_with_results_but_no_reader_task_is_refused(self):
        # the brief says use read_transcript, which demands a file-reader task; a run whose reader never started is refused though its results are saveable
        code, out, _ = self.save(self.write([started("a"), returned("a", "A")]))
        self.assertEqual(code, 2, out)
        self.assertIn("holds no the-foundry:file-reader task", out)

    def test_exit_two_for_no_top_level_result(self):
        code, out, _ = self.save(self.write(run_of(started("a"))))
        self.assertEqual((code, out.startswith("CAN'T SAVE: ")), (2, True))
        self.assertFalse(self.out.exists())

    def test_the_usage_errors_are_exit_two(self):
        for argv in ([], ["--transcript", "x"], ["--out", "y"], ["--bogus"], ["--transcript", "a", "--out", "b", "extra"]):
            with self.subTest(argv=argv):
                done = subprocess.run([sys.executable, str(SCRIPT)] + argv, capture_output=True, text=True, stdin=subprocess.DEVNULL)
                self.assertEqual(done.returncode, 2, done.stdout + done.stderr)

    def test_help_exits_zero(self):
        done = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
        self.assertEqual(done.returncode, 0)

    def test_a_crash_inside_the_reader_is_exit_two_with_the_error_named(self):
        bad = returned("a", "x")
        bad["message"]["content"][0]["content"] = [{"type": "text", "text": None}]
        code, out, err = self.save(self.write(run_of(started("a"), bad)))
        self.assertEqual(code, 2, out + err)
        self.assertTrue(out.startswith("CAN'T SAVE: internal error, TypeError"), out)

    def test_one_when_a_part_is_missing_zero_never_and_two_never_for_that(self):
        code, out, _ = self.save(self.write(run_of(started("a"), pointer("a", "/x"))))
        self.assertEqual(code, 1)


class ContentTest(Base):
    def test_lone_surrogates_in_a_block_and_in_a_tool_use_result_are_written_as_escapes_and_nothing_crashes(self):
        path = self.write(None, "s.jsonl", raw=(json.dumps(started("r1", READER, "Read.", 3)) + "\n" +
                                              json.dumps(started("a")) + "\n" +
                                              json.dumps(returned("a", "SWEEP IN PARTS: 0 areas not read\nbad \ud800 here")) + "\n" +
                                              json.dumps(started("b")) + "\n" +
                                              json.dumps(pointer("b", "/x", text_result("also \udfff bad"))) + "\n").encode("utf-8"))
        for env in (None, dict(os.environ, PYTHONIOENCODING="ascii"), dict(os.environ, LC_ALL="C", PYTHONIOENCODING="")):
            with self.subTest(env=None if env is None else sorted(set(env) - set(os.environ))):
                code, out, err = self.save(path, "--force", env=env)
                self.assertEqual(code, 0, out + err)
                self.assertNotIn("Traceback", err)
                self.assertEqual(self.text("part-1.md"), "SWEEP IN PARTS: 0 areas not read\nbad \\ud800 here\n")
                self.assertEqual(self.text("part-2.md"), "also \\udfff bad\n")

    def test_non_ascii_text_is_written_as_utf_8_bytes(self):
        path = self.write(run_of(started("a"), returned("a", "café ☃ \U0001f600 中")))
        self.assertEqual(self.save(path)[0], 0)
        self.assertEqual((self.out / "part-1.md").read_bytes(), "café ☃ \U0001f600 中\n".encode("utf-8"))

    def test_a_five_megabyte_line_and_a_hundred_thousand_short_lines_are_saved_whole(self):
        big = "x" * 5_000_000
        many = "\n".join("l%d" % i for i in range(100_000))
        path = self.write(run_of(started("a"), returned("a", "SWEEP IN PARTS: 0 areas not read\n" + big), started("b"), returned("b", many)))
        code, out, _ = self.save(path, timeout=60)
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.text("part-1.md")), len("SWEEP IN PARTS: 0 areas not read\n") + 5_000_000 + 1)
        self.assertEqual(self.text("part-2.md").count("\n"), 100_000)
        self.assertEqual(out.splitlines(), [FROM_BLOCK % (1, 2), FROM_BLOCK % (2, 100_000)])

    def test_trailing_blank_lines_are_dropped_inner_ones_kept_and_one_final_newline_is_written(self):
        path = self.write(run_of(started("a"), returned("a", "one\n\n\ntwo\n\n  \n\n")))
        self.assertEqual(self.save(path)[0], 0)
        self.assertEqual(self.text("part-1.md"), "one\n\n\ntwo\n")

    def test_a_report_of_only_blank_lines_is_a_file_of_one_newline_counted_as_zero_lines(self):
        path = self.write(run_of(started("a"), returned("a", "\n\n  \n")))
        code, out, _ = self.save(path)
        self.assertEqual((code, out.splitlines(), self.text("part-1.md")), (0, [FROM_BLOCK % (1, 0)], "\n"))

    def test_crlf_and_bare_cr_line_ends_in_the_report_are_written_as_newlines_only(self):
        path = self.write(run_of(started("a"), returned("a", "a\r\nb\rc")))
        self.assertEqual(self.save(path)[0], 0)
        self.assertEqual((self.out / "part-1.md").read_bytes(), b"a\nb\nc\n")

    def test_the_report_starts_at_the_sweep_line_and_stops_at_the_agent_id_line(self):
        path = self.write(run_of(started("a"), returned("a", "intro\nmore intro\nSWEEP IN PARTS: 2 areas not read\nbody\n  agentId: indented stays",
                                                        trailer="\nagentId: a1\n<usage>tokens</usage>")))
        self.assertEqual(self.save(path)[0], 0)
        self.assertEqual(self.text("part-1.md"), "SWEEP IN PARTS: 2 areas not read\nbody\n  agentId: indented stays\n")

    def test_the_tools_used_block_is_removed_even_across_lines(self):
        path = self.write(run_of(started("a"), returned("a", "<tools-used-before-summary>\nRead\nBash\n</tools-used-before-summary>\nSWEEP IN PARTS: 0 areas not read\nok")))
        self.assertEqual(self.save(path)[0], 0)
        self.assertEqual(self.text("part-1.md"), "SWEEP IN PARTS: 0 areas not read\nok\n")

    def test_the_file_mode_is_not_executable_and_not_group_or_world_writable(self):
        self.assertEqual(self.save(self.three())[0], 0)
        mode = stat.S_IMODE(os.stat(str(self.out / "part-1.md")).st_mode)
        self.assertEqual(mode & 0o133, 0, oct(mode))

    def test_a_rerun_into_a_forced_folder_gives_the_same_bytes(self):
        path = self.three()
        self.save(path)
        first = {n: (self.out / n).read_bytes() for n in self.names()}
        self.assertEqual(self.save(path, "--force")[0], 0)
        self.assertEqual({n: (self.out / n).read_bytes() for n in self.names()}, first)

    def test_the_script_reads_nothing_but_the_transcript_proved_by_running_in_an_empty_cwd_with_no_home(self):
        empty = self.base / "empty"
        empty.mkdir()
        env = {"PATH": os.environ.get("PATH", "")}
        done = subprocess.run([sys.executable, str(SCRIPT), "--transcript", str(self.three()), "--out", str(self.out)], cwd=str(empty), env=env,
                              capture_output=True, text=True, stdin=subprocess.DEVNULL)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(os.listdir(str(empty)), [])


if __name__ == "__main__":
    unittest.main()
