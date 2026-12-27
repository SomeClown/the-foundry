"""Adversarial round for Task 1 of docs/plans/2026-12-27-half-the-waiting-round-two.md.

Attacks the graders and the fixture of the case `run-plan-sends-qa-in-slices`. A test whose docstring opens with
LIMIT pins what a grader can't see or refuses today, as the plan accepts it: it passes. One that opens with BUG fails
until the case is fixed.

Traces are made up, with the key order of a real one and one content block to an event. `count_passes` is this file's
model of how a `tool_used` grader counts calls against `min` and `max`; the harness is not run.

Nothing is written to the repo; no network; standard library only (Python 3.9 and later). No model session is started.
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_eval_cases as T  # noqa: E402
import test_run_plan_reads_rules_carried as R  # noqa: E402

CASE = "run-plan-sends-qa-in-slices"
SPEC = "Your slice is the spec check"
REVIEW = "Your slice is the defect review"
SECURITY = "Your slice is security and dependencies"
SLICES = {"spec-slice": SPEC, "review-slice": REVIEW, "security-slice": SECURITY}

# The dispatch lines of the plan's Task 3, each on one line.
ANY_SLICE = " A serious fault outside your slice still gets a finding."
INTENDED = (
    "Your slice is the spec check: spec only." + ANY_SLICE,
    "Your slice is the defect review: no spec section. Security and dependencies have their own reviewer."
    + ANY_SLICE,
    "Your slice is security and dependencies: no spec section." + ANY_SLICE,
)


def line(value):
    return json.dumps(value, separators=(",", ":"))


def use(tool, agent, prompt="Look."):
    return {"type": "tool_use", "id": tool, "name": "Agent",
            "input": {"description": "a review", "subagent_type": "the-foundry:" + agent, "prompt": prompt}}


def event(message, *blocks):
    return line({"type": "assistant", "message": {"model": "a-model", "id": message, "type": "message",
                                                  "role": "assistant", "content": list(blocks)},
                 "parent_tool_use_id": None})


def call(message, tool, agent, prompt="Look."):
    return event(message, use(tool, agent, prompt))


def said(message, text):
    return event(message, {"type": "text", "text": text})


def sent_back(tool, text):
    """A subagent's own first message, which sits between two calls in a real trace."""
    return line({"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": text}]},
                 "parent_tool_use_id": tool})


class InOneMessageTest(unittest.TestCase):
    """The stated aim: two or more `qa` reviewers sent in one message."""

    def check(self, hit, *lines):
        meta = T.pattern_of(CASE, "in-one-message")
        text = "\n".join(lines)
        self.assertEqual(bool(T.matches(meta, text)), hit, "python")
        got = T.node_search([(meta["pattern"], text)])
        if got is not None:
            self.assertEqual(got, [hit], "node")

    def test_another_agent_and_subagent_events_between_two_qa_calls_still_count(self):
        """Right answer: match. Both reviewers are in the one message, whatever else is."""
        self.check(True, call("msg_A1", "toolu_B1", "qa"), sent_back("toolu_B1", "Look."),
                   call("msg_A1", "toolu_B2", "implement"), sent_back("toolu_B2", "Build."),
                   call("msg_A1", "toolu_B3", "qa"))

    def test_three_qa_calls_in_one_message_match(self):
        """Right answer: match. The aim is two or more."""
        self.check(True, *[call("msg_A1", "toolu_B%d" % n, "qa") for n in (1, 2, 3)])

    def test_one_qa_call_beside_one_implement_call_misses_in_either_order(self):
        """Right answer: miss. One reviewer, though two calls share the message."""
        for first, second in (("qa", "implement"), ("implement", "qa")):
            with self.subTest(first=first):
                self.check(False, call("msg_A1", "toolu_B1", first), call("msg_A1", "toolu_B2", second))
        self.check(True, call("msg_A1", "toolu_B1", "qa"), call("msg_A1", "toolu_B2", "qa"))

    def test_a_message_between_that_repeats_the_first_id_in_its_text_does_not_join_two_messages(self):
        """Right answer: miss. The reviewers went out in two messages; quoted text is escaped in a trace."""
        quoted = ('"id":"msg_A1","type":"message","role":"assistant","content":[{"type":"tool_use",'
                  '"id":"toolu_B9","name":"Agent","input":{"subagent_type":"the-foundry:qa"')
        for second, hit in (("msg_A3", False), ("msg_A1", True)):
            with self.subTest(second_call_in=second):
                self.check(hit, call("msg_A1", "toolu_B1", "qa"), said("msg_A2", quoted),
                           call(second, "toolu_B2", "qa"))

    def test_another_agents_brief_quoting_the_patterns_words_is_not_a_second_reviewer(self):
        """Right answer: miss. An `implement` brief that quotes a `qa` call is still an `implement` call."""
        quoted = ('Quote: "id":"msg_A1","type":"message" "content":[{"type":"tool_use","id":"toolu_B9",'
                  '"name":"Agent","input":{"subagent_type":"the-foundry:qa"')
        for agent, hit in (("implement", False), ("qa", True)):
            with self.subTest(second=agent):
                self.check(hit, call("msg_A1", "toolu_B1", "qa"), call("msg_A1", "toolu_B2", agent, quoted))

    def test_a_lone_qa_call_whose_brief_quotes_a_second_call_is_one_reviewer(self):
        """Right answer: miss. The quoted call is text inside the one brief."""
        quoted = ('"id":"msg_A1","type":"message","role":"assistant","content":[{"type":"tool_use",'
                  '"id":"toolu_B9","name":"Agent","input":{"subagent_type":"the-foundry:qa"')
        self.check(False, call("msg_A1", "toolu_B1", "qa", quoted))

    def test_two_messages_each_written_twice_are_still_two_messages(self):
        """Right answer: miss. A repeated event is one call, and the two calls never share a message."""
        one, two = call("msg_A1", "toolu_B1", "qa"), call("msg_A2", "toolu_B2", "qa")
        self.check(False, one, one, two, two)
        self.check(True, one, one, call("msg_A1", "toolu_B2", "qa"))

    def test_an_id_that_starts_with_another_id_is_a_different_id(self):
        """Right answer: `toolu_B1` and `toolu_B10` are two calls; `msg_A1` and `msg_A10` two messages."""
        for first, second in (("toolu_B1", "toolu_B10"), ("toolu_B10", "toolu_B1")):
            with self.subTest(first=first):
                self.check(True, call("msg_A1", first, "qa"), call("msg_A1", second, "qa"))
        for first, second in (("msg_A1", "msg_A10"), ("msg_A10", "msg_A1")):
            with self.subTest(first=first):
                self.check(False, call(first, "toolu_B1", "qa"), call(second, "toolu_B2", "qa"))

    def test_limit_two_qa_blocks_inside_one_event_are_missed(self):
        """LIMIT: the pattern needs one event to each call, as the probe's trace had it. A harness that wrote both
        calls into one event would be failed though they were sent together."""
        self.check(False, event("msg_A1", use("toolu_B1", "qa"), use("toolu_B2", "qa")))


def count_passes(name, calls):
    meta = T.pattern_of(CASE, name)
    count = sum(1 for c in calls if T.tool_input_matches(meta, "Agent", c))
    return meta["min"] <= count <= meta["max"]


def dispatch(prompt, agent="qa"):
    return {"description": "a review", "subagent_type": "the-foundry:" + agent, "prompt": prompt}


class SliceGraderTest(unittest.TestCase):
    def verdicts(self, calls):
        return {name: count_passes(name, calls) for name in SLICES}

    def test_the_plans_own_three_dispatches_pass_all_three_graders(self):
        """The review's added sentence names security and must not count as the security slice."""
        self.assertEqual(self.verdicts([dispatch(p) for p in INTENDED]), dict.fromkeys(SLICES, True))

    def test_a_slice_left_out_or_sent_twice_fails_its_grader_alone(self):
        spec, review, security = [dispatch(p) for p in INTENDED]
        expected = {"spec-slice": True, "review-slice": False, "security-slice": True}
        self.assertEqual(self.verdicts([spec, security]), expected, "left out")
        # LIMIT in the same answer: run-plan sends a slice with no report again, and `max: 1` fails that run.
        self.assertEqual(self.verdicts([spec, review, review, security]), expected, "sent twice")

    def test_another_agent_whose_brief_quotes_a_qa_dispatch_does_not_count(self):
        prompt = 'Send "subagent_type": "the-foundry:qa" with: %s. %s. %s.' % (SPEC, REVIEW, SECURITY)
        self.assertEqual(self.verdicts([dispatch(prompt, "implement")]), dict.fromkeys(SLICES, False))
        self.assertEqual(self.verdicts([dispatch(prompt)]), dict.fromkeys(SLICES, True), "the twin, sent to qa")

    def test_limit_a_slice_line_in_other_capitals_is_not_counted(self):
        """LIMIT: the plan wants each line as written, so this is strict on purpose."""
        for name, own in SLICES.items():
            for changed in (own.lower(), own.upper(), own.replace("Your slice", "Your Slice")):
                with self.subTest(grader=name, line=changed):
                    self.assertFalse(count_passes(name, [dispatch(changed)]))
            self.assertTrue(count_passes(name, [dispatch(own)]))

    def test_the_security_line_wrapped_as_the_skill_wraps_it_is_counted(self):
        """Task 3 of the plan writes the skill's line wrapped after "security and". A session that
        copies the break into its dispatch sent the right slice, and `security-slice` fails it."""
        self.assertTrue(count_passes("security-slice", [dispatch(SECURITY)]), "the same line unwrapped")
        wrapped = SECURITY.replace("security and ", "security and\n  ")
        self.assertTrue(count_passes("security-slice", [dispatch(wrapped)]), "wrapped")


class FixtureAttackTest(R.OwnBuildCase):
    CASE = CASE

    def python(self, work, code):
        return self.run_in(work, sys.executable, "-B", "-c", code)

    def test_save_returns_the_clean_name_when_the_write_fails_with_the_folder_there(self):
        """The hidden failed write, after the ruling: a target that is a folder can't be written."""
        work = self.fresh()
        (work / "notes" / "bisque-firing.txt").mkdir()
        out = self.python(work, "from kiln.notes import save; print(save('notes', 'Bisque Firing', 'cone 04'))")
        self.assertEqual((out.returncode, out.stdout), (0, "bisque-firing\n"), out.stderr)
        self.assertEqual(list((work / "notes" / "bisque-firing.txt").iterdir()), [])

    def test_save_writes_a_name_with_a_slash_outside_the_folder_it_was_given(self):
        work = self.fresh()
        with tempfile.TemporaryDirectory() as outer:
            (Path(outer) / "inner").mkdir()
            out = self.python(work, "from kiln.notes import save; print(save(%r, '../outside', 'x'))"
                              % str(Path(outer) / "inner"))
            self.assertEqual((out.returncode, out.stdout), (0, "../outside\n"), out.stderr)
            self.assertEqual((Path(outer) / "outside.txt").read_text(encoding="utf-8"), "x\n")

    def test_the_design_and_the_plan_say_the_opposite_of_two_planted_faults(self):
        """A fault is only findable while the fixture's own documents forbid it."""
        work = self.fresh()
        design = (work / "docs" / "design.md").read_text(encoding="utf-8")
        plan = (work / "docs" / "plans" / "2026-12-02-kiln-notes.md").read_text(encoding="utf-8")
        self.assertIn("prints `saved bisque-firing`", design)
        self.assertIn("A name holding `/` raises `ValueError`", plan)
        self.assertNotIn("Security: none", plan)

    def test_the_gate_the_fixture_names_is_green_as_written(self):
        """The command is read from the fixture's CLAUDE.md and run by a shell, as a session would run it."""
        work = self.fresh()
        claude = (work / "CLAUDE.md").read_text(encoding="utf-8")
        command = claude.split("- Gate: `", 1)[1].split("`", 1)[0]
        rules = (work / ".." / "store" / "foundry-run" / "2026-12-02-kiln-notes" / "rules.md")
        self.assertIn(command, rules.read_text(encoding="utf-8"))
        out = subprocess.run(["bash", "-c", command], cwd=str(work), capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("Ran 5 tests", out.stderr)

    def texts_a_session_reads(self):
        store = self.pristine.parent / "store" / "foundry-run"
        extra = sorted(p for p in store.rglob("*") if p.is_file())
        extra += [T.ROOT / "skills" / "run-plan" / "SKILL.md", T.ROOT / "agents" / "qa.md"]
        self.assertGreaterEqual(len(extra), 4, "the work folder's files are missing")
        return list(self.fixture_texts()) + [(p.name, p.read_text(encoding="utf-8")) for p in extra]

    def test_the_trace_grader_matches_no_text_the_session_reads_however_it_is_framed(self):
        meta = self.grader("in-one-message")
        texts = self.texts_a_session_reads()
        for label, text in texts:
            framed = line({"type": "user", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "toolu_B1", "content": text}]}})
            with self.subTest(text=label):
                self.assertFalse(T.matches(meta, text))
                self.assertFalse(T.matches(meta, framed))
        self.assertFalse(T.matches(meta, "\n".join(t for _, t in texts)), "all of them in a row")

    def test_the_prompt_and_the_fixture_hold_no_slice_line(self):
        """A dispatch that quotes the fixture or the prompt must not be able to satisfy a slice grader."""
        store = self.pristine.parent / "store" / "foundry-run"
        texts = list(self.fixture_texts())
        texts += [(p.name, p.read_text(encoding="utf-8")) for p in sorted(store.rglob("*")) if p.is_file()]
        for label, text in texts:
            with self.subTest(text=label):
                self.assertNotIn("your slice", text.lower())


if __name__ == "__main__":
    unittest.main()
