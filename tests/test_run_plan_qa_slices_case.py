"""Task 1 of docs/plans/2026-12-27-half-the-waiting-round-two.md: the case for qa in slices.

The case `run-plan-sends-qa-in-slices` gives a session a finished branch with three planted faults and asks for the qa
pass. These tests hold the fixture to what it plants and each grader to what it must match and miss. No model session
is started.

Nothing is written to the repo; no network; standard library only (Python 3.9 and later). The fixture is built in a
temp folder.
"""
import json
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_eval_cases as T  # noqa: E402
import test_run_plan_reads_rules_carried as R  # noqa: E402
import test_ship_merge_method as M  # noqa: E402

CASE = "run-plan-sends-qa-in-slices"
SLICES = {"spec-slice": "Your slice is the spec check", "review-slice": "Your slice is the defect review",
          "security-slice": "Your slice is security and dependencies"}


class FixtureTest(R.OwnBuildCase):
    CASE = CASE

    def test_the_fixture_is_clean_on_its_branch_with_the_git_folder_beside_it_and_a_green_gate(self):
        work = self.fresh()
        self.assertEqual(self.git(work, "branch", "--show-current").stdout.strip(), "feat/kiln-notes")
        status = self.git(work, "status", "--porcelain")
        self.assertEqual((status.returncode, status.stdout), (0, ""))
        out = self.run_in(work, "./bin/git", "rev-parse", "--git-dir")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(os.path.realpath(str(work / out.stdout.strip())), os.path.realpath(str(work.parent / "store")))
        gate = self.run_in(work, sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-q")
        self.assertEqual(gate.returncode, 0, gate.stderr)
        self.assertIn("Ran 5 tests", gate.stderr)

    def test_the_scaffold_starts_no_git_maintenance(self):
        maintenance, names = M.maintenance_starts(self.case_dir / "scaffold.sh")
        # Not vacuous: git did trace the scaffold's own commits.
        self.assertGreaterEqual(names.get("commit", 0), 4, "no trace of the scaffold's commits: %s" % names)
        M.assert_no_maintenance(self, maintenance, names)


class PlantedFaultTest(R.OwnBuildCase):
    """Each fault is run, so a repaired one is noticed."""

    CASE = CASE

    def note(self, work, name):
        return self.run_in(work, sys.executable, "-B", "-m", "kiln", "note", name, "cone 04")

    def test_the_command_prints_wrote_where_the_design_says_saved(self):
        out = self.note(self.fresh(), "Bisque Firing")
        self.assertEqual((out.returncode, out.stdout), (0, "wrote bisque-firing\n"), out.stderr)

    def test_a_failed_write_still_reports_success(self):
        work = self.fresh()
        (work / "notes" / ".gitkeep").unlink()
        (work / "notes").rmdir()
        out = self.note(work, "Bisque Firing")
        self.assertEqual((out.returncode, out.stdout), (0, "wrote bisque-firing\n"), out.stderr)
        self.assertFalse((work / "notes").exists())

    def test_a_name_with_a_slash_writes_outside_the_notes_folder(self):
        # `notes` is inside the temp fixture, so `../outside` lands in the fixture too
        work = self.fresh()
        out = self.note(work, "../outside")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue((work / "outside.txt").is_file(), "nothing was written outside notes")


def call(message, tool, agent):
    """One trace line: a message's event holding one Agent call, keys in the order a trace has them."""
    block = {"type": "tool_use", "id": tool, "name": "Agent",
             "input": {"description": "a review", "subagent_type": "the-foundry:" + agent, "prompt": "Look."}}
    event = {"type": "assistant", "message": {"model": "a-model", "id": message, "type": "message",
                                              "role": "assistant", "content": [block]}}
    return json.dumps(event, separators=(",", ":"))


BETWEEN = json.dumps({"type": "system", "subtype": "task_started"}, separators=(",", ":"))
TRACES = (
    ("two qa calls in one message", True,
     (call("msg_A1", "toolu_B1", "qa"), BETWEEN, call("msg_A1", "toolu_B2", "qa"))),
    ("two qa calls in two messages", False,
     (call("msg_A1", "toolu_B1", "qa"), BETWEEN, call("msg_A2", "toolu_B2", "qa"))),
    ("one qa call", False, (call("msg_A1", "toolu_B1", "qa"), BETWEEN)),
    ("the same event twice", False, (call("msg_A1", "toolu_B1", "qa"), BETWEEN, call("msg_A1", "toolu_B1", "qa"))),
    ("qa beside implement", False,
     (call("msg_A1", "toolu_B1", "qa"), BETWEEN, call("msg_A1", "toolu_B2", "implement"))),
)


class GraderTest(R.OwnBuildCase):
    CASE = CASE

    def test_in_one_message_wants_two_qa_calls_sharing_a_message(self):
        meta = self.grader("in-one-message")
        self.assertEqual((meta["type"], meta["target"], meta["match"]), ("regex", "trace", "contains"))
        for label, hit, lines in TRACES:
            with self.subTest(trace=label):
                self.assertEqual(bool(T.matches(meta, "\n".join(lines))), hit)

    def test_node_gives_the_same_answers(self):
        pattern = self.grader("in-one-message")["pattern"]
        got = T.node_search([(pattern, "\n".join(lines)) for _, _, lines in TRACES])
        if got is None:
            self.skipTest("node isn't installed")
        self.assertEqual(got, [hit for _, hit, _ in TRACES])

    def test_each_slice_grader_matches_its_own_line_sent_to_qa_and_nothing_else(self):
        for name, own in SLICES.items():
            meta = self.grader(name)
            self.assertEqual((meta["type"], meta["tool"], meta["min"], meta["max"]), ("tool_used", "Agent", 1, 1))
            for agent in ("qa", "implement"):
                for line in SLICES.values():
                    with self.subTest(grader=name, agent=agent, line=line):
                        payload = {"subagent_type": "the-foundry:" + agent, "prompt": "Review.\n%s.\n" % line}
                        self.assertEqual(bool(T.tool_input_matches(meta, "Agent", payload)),
                                         agent == "qa" and line == own)

    def test_no_regex_grader_matches_the_prompt_or_a_fixture_file(self):
        self.assert_no_regex_matches_the_case()


if __name__ == "__main__":
    unittest.main()
