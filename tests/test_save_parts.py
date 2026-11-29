"""Tests for evals-expensive/save_parts.py, which saves each top-level investigate result of a transcript as part-<n>.md.

Every transcript here is written from literals; nothing outside the temp folder a test makes is read or written, and no model session starts.
Standard library only; runs on Python 3.9.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "evals-expensive" / "save_parts.py"
INVESTIGATE = "the-foundry:investigate"
READER = "the-foundry:file-reader"

REPORT_1 = "SWEEP IN PARTS: 1 areas not read\n\n# Report (part 1)\n  - nested under a finding\nINVESTIGATE REPORT ENDS"
REPORT_2 = "SWEEP IN PARTS: 0 areas not read\n\n# Report (part 2)\n  - nested again\n    - deeper\nINVESTIGATE REPORT ENDS"
REPORT_3 = "SWEEP IN PARTS: 0 areas not read\n\n# Report (part 3)\nINVESTIGATE REPORT ENDS"


def started(task_id, kind, prompt, depth):
    return {"type": "system", "subtype": "task_started", "task_id": task_id, "tool_use_id": "toolu_" + task_id, "subagent_type": kind,
            "prompt": prompt, "spawn_depth": depth}


def returned(task_id, text):
    """What the harness hands back: every line of the report indented two spaces, then the agentId trailer."""
    body = "\n".join("  " + line for line in text.split("\n"))
    block = {"type": "tool_result", "tool_use_id": "toolu_" + task_id, "content": [{"type": "text", "text": body + "\nagentId: a1 (use SendMessage)"}]}
    return {"type": "user", "parent_tool_use_id": None, "message": {"role": "user", "content": [block]}}


def pointer(task_id, path, text=None):
    """A result the harness replaced with a pointer; the event's tool_use_result holds the text, unindented, when text is given."""
    block = {"type": "tool_result", "tool_use_id": "toolu_" + task_id,
             "content": "<persisted-output>\nOutput too large (49.4KB). Full output saved to: %s\n\nPreview (first 2KB):\n</persisted-output>" % path}
    event = {"type": "user", "parent_tool_use_id": None, "message": {"role": "user", "content": [block]}}
    if text is not None:
        event["tool_use_result"] = {"status": "completed", "content": [{"type": "text", "text": text}]}
    return event


def transcript(second):
    return [
        started("r1", READER, "Read `a.py`.", 3),
        started("t1", INVESTIGATE, "Look at this.", 1),
        started("l1", INVESTIGATE, "AREA LEAD\nArea: x", 2),
        returned("t1", REPORT_1),
        started("t2", INVESTIGATE, "CONTINUE SWEEP\nProject: p", 1),
        second,
        started("t3", INVESTIGATE, "CONTINUE SWEEP\nProject: p", 1),
        returned("t3", REPORT_3),
    ]


class SaveBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.out = self.base / "parts"

    def write_events(self, events, name="run.jsonl"):
        path = self.base / name
        path.write_text("\n".join(json.dumps(e) for e in events) + "\n", encoding="utf-8")
        return path

    def run_save(self, path, *extra, out=None):
        done = subprocess.run([sys.executable, str(SCRIPT), "--transcript", str(path), "--out", str(out or self.out)] + list(extra),
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        return done.returncode, done.stdout

    def saved(self, name):
        return (self.out / name).read_bytes().decode("utf-8")


class WritesPartsTest(SaveBase):
    def test_three_results_one_persisted_are_written_in_dispatch_order(self):
        # AC-1
        path = self.write_events(transcript(pointer("t2", "/tmp/nowhere/x.json", REPORT_2)))
        code, out = self.run_save(path)
        self.assertEqual(code, 0, out)
        self.assertEqual(out.splitlines(), [
            "part-1.md: 5 lines, from the tool_result block",
            "part-2.md: 6 lines, from tool_use_result (the block was a persisted-output pointer)",
            "part-3.md: 4 lines, from the tool_result block",
        ])
        self.assertEqual(sorted(os.listdir(self.out)), ["part-1.md", "part-2.md", "part-3.md"])
        self.assertEqual(self.saved("part-1.md"), REPORT_1 + "\n")
        self.assertEqual(self.saved("part-2.md"), REPORT_2 + "\n")
        self.assertEqual(self.saved("part-3.md"), REPORT_3 + "\n")

    def test_a_persisted_result_keeps_its_nesting_and_trailing_blank_lines_are_dropped(self):
        # AC-1
        path = self.write_events(transcript(pointer("t2", "/tmp/nowhere/x.json", REPORT_2 + "\n\n  \n")))
        self.assertEqual(self.run_save(path)[0], 0)
        self.assertEqual(self.saved("part-2.md"), REPORT_2 + "\n")
        self.assertIn("\n  - nested again\n    - deeper\n", self.saved("part-2.md"))

    def test_a_pointer_with_no_tool_use_result_is_not_written_and_exits_1(self):
        path = self.write_events(transcript(pointer("t2", "/tmp/nowhere/x.json")))
        code, out = self.run_save(path)
        self.assertEqual(code, 1, out)
        self.assertIn("part-2.md: not written: the block is a persisted-output pointer and the event holds no tool_use_result text", out.splitlines())
        self.assertEqual(sorted(os.listdir(self.out)), ["part-1.md", "part-3.md"])

    def test_the_file_a_pointer_names_is_never_opened(self):
        # AC-1
        named = self.base / "result.json"
        named.write_text("a different report\nINVESTIGATE REPORT ENDS\n", encoding="utf-8")
        path = self.write_events(transcript(pointer("t2", str(named), REPORT_2)))
        self.assertEqual(self.run_save(path)[0], 0)
        self.assertEqual(self.saved("part-2.md"), REPORT_2 + "\n")
        # with no tool_use_result the file is still not read in its place
        path = self.write_events(transcript(pointer("t2", str(named))), name="other.jsonl")
        code, out = self.run_save(path, out=self.base / "other")
        self.assertEqual(code, 1, out)
        self.assertFalse((self.base / "other" / "part-2.md").exists())

    def test_a_lone_surrogate_in_the_text_does_not_crash(self):
        report = REPORT_3 + "\nbad \ud800 text"
        path = self.write_events(transcript(pointer("t2", "/tmp/nowhere/x.json", report)))
        raw = path.read_text(encoding="utf-8")
        self.assertIn("\\ud800", raw)
        code, out = self.run_save(path)
        self.assertEqual(code, 0, out)
        self.assertIn("bad \\ud800 text", self.saved("part-2.md"))

    def test_a_nested_folder_is_made(self):
        path = self.write_events(transcript(pointer("t2", "/tmp/nowhere/x.json", REPORT_2)))
        deep = self.base / "a" / "b"
        self.assertEqual(self.run_save(path, out=deep)[0], 0)
        self.assertTrue((deep / "part-1.md").is_file())


class RefusalTest(SaveBase):
    def events(self):
        return self.write_events(transcript(pointer("t2", "/tmp/nowhere/x.json", REPORT_2)))

    def test_a_folder_holding_part_files_is_refused_and_left_alone(self):
        self.out.mkdir()
        (self.out / "part-7.md").write_text("old\n", encoding="utf-8")
        code, out = self.run_save(self.events())
        self.assertEqual((code, out), (2, "CAN'T SAVE: %s already holds part files; --force replaces them\n" % self.out))
        self.assertEqual(os.listdir(self.out), ["part-7.md"])

    def test_force_removes_only_the_part_files(self):
        self.out.mkdir()
        (self.out / "part-7.md").write_text("old\n", encoding="utf-8")
        (self.out / "notes.md").write_text("keep\n", encoding="utf-8")
        (self.out / "part-1.md.bak").write_text("keep\n", encoding="utf-8")
        code, out = self.run_save(self.events(), "--force")
        self.assertEqual(code, 0, out)
        self.assertEqual(sorted(os.listdir(self.out)), ["notes.md", "part-1.md", "part-1.md.bak", "part-2.md", "part-3.md"])

    def test_a_folder_with_no_part_files_is_used_without_force(self):
        self.out.mkdir()
        (self.out / "notes.md").write_text("keep\n", encoding="utf-8")
        self.assertEqual(self.run_save(self.events())[0], 0)

    def test_out_that_is_a_file_is_cant_save(self):
        (self.base / "afile").write_text("x", encoding="utf-8")
        code, out = self.run_save(self.events(), out=self.base / "afile")
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("CAN'T SAVE: "), out)

    def test_a_missing_transcript_is_cant_save(self):
        code, out = self.run_save(self.base / "nothing.jsonl")
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("CAN'T SAVE: "), out)
        self.assertFalse(self.out.exists())

    def test_a_transcript_with_no_top_level_result_is_cant_save(self):
        events = [started("r1", READER, "Read `a.py`.", 3), started("t1", INVESTIGATE, "Look.", 1), started("l1", INVESTIGATE, "AREA LEAD\nArea: x", 2),
                  returned("l1", REPORT_3)]
        code, out = self.run_save(self.write_events(events))
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("CAN'T SAVE: "), out)
        self.assertFalse(self.out.exists())

    def test_a_crash_is_exit_2_with_cant_save(self):
        events = transcript(pointer("t2", "/tmp/nowhere/x.json", REPORT_2))
        (self.base / "parts").mkdir()
        (self.base / "parts" / "part-1.md").mkdir()
        code, out = self.run_save(self.write_events(events), "--force")
        self.assertEqual(code, 2, out)
        self.assertTrue(out.startswith("CAN'T SAVE: internal error"), out)


if __name__ == "__main__":
    unittest.main()
