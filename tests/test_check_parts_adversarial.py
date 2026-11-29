"""Adversarial round on Task 1 of the area-lead plan: evals-expensive/check_parts.py scores a lead that ran as
the-foundry:area-lead exactly as it scores one that ran as the-foundry:investigate.

Four real runs are scored before the move and four after, so the two shapes must give the same verdict, exit code
and summary for every check that looks at leads, readers or top-level dispatches, apart from the one NOTE that
says leads ran the old way. The new shape must not hide a failure, the old rule must stand for old transcripts, and
look-alike types must not be taken for a lead.

This file imports the helpers of tests/test_check_parts.py and edits nothing there. No model session starts.
Standard library only; runs on Python 3.9.
"""

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_check_parts import (  # noqa: E402
    AREA_LEAD_AGENT, INVESTIGATE, OLD_SHAPE_NOTE, READER, Fixture, Transcript, TranscriptBase,
    edit, overlap_first_two_leads,
)


def setUpModule():
    Fixture.build()


def tearDownModule():
    Fixture.tmp.cleanup()


LEAD_KINDS = (INVESTIGATE, AREA_LEAD_AGENT)


def started(events, kinds=LEAD_KINDS, depth=None):
    return [e for e in events if e.get("subtype") == "task_started" and e.get("subagent_type") in kinds
            and (depth is None or e.get("spawn_depth") == depth)]


def leads_of(events):
    return started(events, LEAD_KINDS, 2)


def notification(events, task_id):
    return next(e for e in events if e.get("subtype") == "task_notification" and e["task_id"] == task_id)


def first_reader(events):
    return next(e for e in events if e.get("subtype") == "task_started" and e.get("subagent_type") == READER)


# each: (name, change to the events, change to the parts or None); all find leads by depth, not by type, so they fit both shapes

def m_none(events):
    return events


def m_overlap(events):
    return overlap_first_two_leads(events)


def m_unfinished_lead(events):
    events.remove(notification(events, leads_of(events)[2]["task_id"]))
    return events


def m_reader_twice(events):
    reader = first_reader(events)
    dup = copy.deepcopy(reader)
    dup["task_id"] = reader["task_id"] + "dup"
    dup["tool_use_id"] = "toolu_" + dup["task_id"]
    note = copy.deepcopy(notification(events, reader["task_id"]))
    note["task_id"] = dup["task_id"]
    events[events.index(reader) + 1:events.index(reader) + 1] = [dup, note]
    return events


def m_file_with_no_reader(events):
    reader = first_reader(events)
    note = notification(events, reader["task_id"])
    events.remove(reader)
    events.remove(note)
    return events


def m_reader_never_completes(events):
    events.remove(notification(events, first_reader(events)["task_id"]))
    return events


def m_reader_outside(events):
    # the brief's Read line is the dispatch and wins over the summary, so the reader is sent outside in its brief (summary kept in step)
    reader = first_reader(events)
    reader["prompt"] = reader["prompt"].replace(reader["prompt"].split("`")[1], "/elsewhere/nothing.md", 1)
    notification(events, reader["task_id"])["summary"] = "Path: /elsewhere/nothing.md\nLines read: 1-1 of 1"
    return events


def m_reader_parent_unknown(events):
    for e in events:
        if e.get("subagent_type") == READER:
            e["parent_task_id"] = "someone-else"
    return events


def m_continue_edited(events):
    top = started(events, (INVESTIGATE,), 1)[1]
    top["prompt"] = top["prompt"].replace("Focus: none\n", "", 1)
    return events


def m_last_lead_unfinished_and_overlap(events):
    return m_unfinished_lead(m_overlap(events))


def p_drop_part_3(parts):
    return {k: v for k, v in parts.items() if k != "part-3.md"}


def p_part_2_failed(parts):
    return edit(parts, "part-2.md", "failed: 0;", "failed: 2;")


CHECKS = [
    ("proved run", m_none, None),
    ("two leads at once", m_overlap, None),
    ("a lead that never finished", m_unfinished_lead, None),
    ("a reader sent twice", m_reader_twice, None),
    ("a file with no reader", m_file_with_no_reader, None),
    ("a reader that never completes", m_reader_never_completes, None),
    ("a reader for a path outside the readable files", m_reader_outside, None),
    ("readers whose parent is unknown", m_reader_parent_unknown, None),
    ("the CONTINUE SWEEP comparison", m_continue_edited, None),
    ("the part-file count", m_none, p_drop_part_3),
    ("the part-file count with a missing part and a lead overlap", m_overlap, p_drop_part_3),
    ("a failed part with leads unfinished and at once", m_last_lead_unfinished_and_overlap, p_part_2_failed),
]


class Shapes(TranscriptBase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.old = Transcript(cls.parts, lead_kind=INVESTIGATE).events
        cls.new = Transcript(cls.parts, lead_kind=AREA_LEAD_AGENT).events

    def old_events(self):
        return copy.deepcopy(self.old)

    def new_events(self):
        return copy.deepcopy(self.new)

    def both(self, change, parts_change=None):
        parts = parts_change(self.parts) if parts_change else self.parts
        return (self.run_t(change(self.old_events()), parts=parts),
                self.run_t(change(self.new_events()), parts=parts))


class SameRunTwoShapesTest(Shapes):
    def test_every_lead_reader_and_top_level_check_gives_the_same_verdict_exit_code_and_summary_in_both_shapes(self):
        for name, change, parts_change in CHECKS:
            with self.subTest(check=name):
                (old_code, old_out), (new_code, new_out) = self.both(change, parts_change)
                self.assertEqual(old_code, new_code, old_out + "\n---\n" + new_out)
                self.assertEqual(OLD_SHAPE_NOTE.sub("", old_out), new_out)
                # the old shape says so in one line and only that line; the new shape never does
                self.assertEqual(len(OLD_SHAPE_NOTE.findall(old_out)), 1, old_out)
                self.assertNotIn("area leads ran as", new_out)

    def test_the_two_shapes_do_not_pass_everything_the_checks_have_to_fail_in_both(self):
        # guards the table above: the broken runs really fail (exit 1) in both shapes, so equal output is not equal silence
        for name, change, parts_change in CHECKS:
            if name in ("proved run", "two leads at once", "a lead that never finished", "readers whose parent is unknown"):
                continue
            with self.subTest(check=name):
                (old_code, _o), (new_code, new_out) = self.both(change, parts_change)
                self.assertEqual((old_code, new_code), (1, 1), new_out)
                self.assertEqual(new_out.splitlines()[0], "LOOP FAILED")


class NewShapeCannotHideAFailureTest(Shapes):
    def test_an_area_lead_task_in_place_of_a_top_level_dispatch_is_not_one_and_the_run_fails(self):
        for which in (0, 1, 2):
            with self.subTest(top=which):
                events = self.new_events()
                started(events, (INVESTIGATE,), 1)[which]["subagent_type"] = AREA_LEAD_AGENT
                code, out = self.run_t(events)
                self.assertEqual(code, 1, out)
                self.assertRegex(out, r"transcript: 2 top-level investigate results, 3 part files")

    def test_an_area_lead_task_is_never_a_reader(self):
        events = self.new_events()
        first_reader(events)["subagent_type"] = AREA_LEAD_AGENT
        self.assertTranscriptFails(self.run_t(events), r"^transcript: 1 readable files never had a reader dispatched")

    def test_an_area_lead_task_never_joins_the_top_level_dispatches_whatever_its_depth_or_prompt(self):
        for depth in (1, 2, 3, None):
            for prompt in ("Read the area.", "CONTINUE SWEEP\nProject: x", ""):
                with self.subTest(depth=depth, prompt=prompt[:10]):
                    events = self.new_events()
                    for e in started(events, (AREA_LEAD_AGENT,)):
                        e["prompt"] = prompt
                        if depth is None:
                            e.pop("spawn_depth")
                        else:
                            e["spawn_depth"] = depth
                    self.assertTranscriptProved(self.run_t(events))

    def test_readers_started_by_an_area_lead_count_like_readers_started_by_an_old_shape_lead(self):
        # a file read by a reader whose parent is an area-lead lead is read; take it away and the run fails the same way in both shapes
        for events, label in ((self.old_events(), "old"), (self.new_events(), "new")):
            with self.subTest(shape=label):
                reader = first_reader(events)
                parent = next(e for e in events if e.get("task_id") == reader["parent_task_id"])
                self.assertIn(parent["subagent_type"], LEAD_KINDS)
                note = notification(events, reader["task_id"])
                events.remove(reader)
                events.remove(note)
                self.assertTranscriptFails(self.run_t(events), r"^transcript: 1 readable files never had a reader dispatched")

    def test_an_area_lead_run_with_no_lead_at_all_is_still_scored_on_its_readers(self):
        events = [e for e in self.new_events() if e.get("subagent_type") != AREA_LEAD_AGENT and e.get("task_id") not in
                  {l["task_id"] for l in started(self.new_events(), (AREA_LEAD_AGENT,))}]
        code, out = self.run_t(events)
        self.assertEqual((code, out.splitlines()[0]), (0, "LOOP PROVED"), out)
        self.assertNotIn("NOTE:", out)


class MixedShapesTest(Shapes):
    def mixed(self, pick):
        events = self.old_events()
        for i, lead in enumerate(leads_of(events)):
            if pick(i):
                lead["subagent_type"] = AREA_LEAD_AGENT
        return events

    def test_a_run_with_some_leads_each_way_is_proved_and_the_note_counts_only_the_old_ones(self):
        code, out = self.run_t(self.mixed(lambda i: i % 2 == 0))
        self.assertEqual((code, out.splitlines()[0]), (0, "LOOP PROVED"), out)
        self.assertIn("NOTE: transcript: 8 area leads ran as the-foundry:investigate", out.splitlines())
        self.assertEqual(OLD_SHAPE_NOTE.sub("", out), self.run_t(self.new_events())[1])

    def test_one_old_lead_among_new_ones_gives_the_note_with_a_count_of_one(self):
        code, out = self.run_t(self.mixed(lambda i: i != 4))
        self.assertEqual(code, 0, out)
        self.assertIn("NOTE: transcript: 1 area leads ran as the-foundry:investigate", out.splitlines())

    def test_an_old_lead_and_a_new_lead_running_at_once_print_the_at_once_note(self):
        events = overlap_first_two_leads(self.mixed(lambda i: i == 1))
        code, out = self.run_t(events)
        self.assertEqual(code, 0, out)
        self.assertIn("NOTE: transcript: area leads root and api-top were running at the same time", out.splitlines())
        self.assertIn("NOTE: transcript: 16 area leads ran as the-foundry:investigate", out.splitlines())

    def test_a_mixed_run_fails_where_the_pure_runs_fail(self):
        for change, parts_change in ((m_file_with_no_reader, None), (m_continue_edited, None), (m_none, p_drop_part_3)):
            with self.subTest(change=change.__name__):
                events = change(self.mixed(lambda i: i % 2 == 0))
                parts = parts_change(self.parts) if parts_change else self.parts
                code, out = self.run_t(events, parts=parts)
                pure_code, pure_out = self.run_t(change(self.new_events()), parts=parts)
                self.assertEqual(code, pure_code)
                self.assertEqual(OLD_SHAPE_NOTE.sub("", out), pure_out)


class OldRuleStillStandsTest(Shapes):
    def test_an_investigate_task_at_depth_one_whose_prompt_does_not_start_area_lead_is_a_top_level_dispatch(self):
        for prompt in ("Please act as a helper for the AREA LEAD later.", " AREA LEAD\nArea: x", "area lead\nArea: x", "Area: x\nAREA LEAD"):
            with self.subTest(prompt=prompt[:20]):
                events = self.old_events()
                extra = copy.deepcopy(started(events, (INVESTIGATE,), 1)[0])
                extra.update({"task_id": "tx1", "tool_use_id": "toolu_tx1", "prompt": prompt, "spawn_depth": 1})
                extra.pop("parent_task_id", None)
                events.append(extra)
                self.assertTranscriptFails(self.run_t(events), r"^transcript: top-level investigate dispatch 4 can't be compared: part-3\.md has no block")

    def test_an_investigate_task_at_depth_one_whose_prompt_starts_area_lead_is_a_lead_not_a_top_level_dispatch(self):
        events = self.old_events()
        extra = copy.deepcopy(started(events, (INVESTIGATE,), 1)[0])
        extra.update({"task_id": "tx1", "tool_use_id": "toolu_tx1", "prompt": "AREA LEAD\nArea: extra", "spawn_depth": 1})
        events.append(extra)
        code, out = self.run_t(events)
        self.assertEqual((code, out.splitlines()[0]), (0, "LOOP PROVED"), out)
        self.assertIn("NOTE: transcript: 18 area leads ran as the-foundry:investigate", out.splitlines())

    def test_an_investigate_task_deeper_than_one_is_a_lead_whatever_its_prompt(self):
        events = self.old_events()
        extra = copy.deepcopy(started(events, (INVESTIGATE,), 1)[0])
        extra.update({"task_id": "tx1", "tool_use_id": "toolu_tx1", "prompt": "not a lead prompt", "spawn_depth": 3})
        events.append(extra)
        code, out = self.run_t(events)
        self.assertEqual((code, out.splitlines()[0]), (0, "LOOP PROVED"), out)
        self.assertIn("NOTE: transcript: 18 area leads ran as the-foundry:investigate", out.splitlines())


class LookAlikeTypesTest(Shapes):
    def retyped(self, kind, shape="new", overlap=False):
        events = self.new_events() if shape == "new" else self.old_events()
        if overlap:
            events = overlap_first_two_leads(events)
        for e in started(events, LEAD_KINDS, 2):
            e["subagent_type"] = kind
        return events

    def test_a_lookalike_type_is_neither_a_lead_nor_a_top_level_dispatch_nor_a_reader(self):
        for kind in ("the-foundry:area-lead-2", "the-foundry:area-leads", "the-foundry:Area-Lead", "other:area-lead", "the-foundry:area-lead "):
            with self.subTest(kind=kind):
                code, out = self.run_t(self.retyped(kind))
                # nothing counted: the run is still scored on its readers and its top-level dispatches, and says nothing about leads
                self.assertEqual((code, out.splitlines()[0]), (0, "LOOP PROVED"), out)
                self.assertNotIn("area leads ran as", out)

    def test_a_lookalike_type_does_not_take_part_in_the_at_once_note(self):
        events = self.retyped("the-foundry:area-lead-2", overlap=True)
        self.assertNotIn("were running at the same time", self.run_t(events)[1])

    def test_the_bare_area_lead_name_of_a_manual_install_is_not_counted_as_a_lead(self):
        # FINDING (characterized, not endorsed): `area-lead` with no plugin prefix is ignored whole. A run whose leads carry the bare
        # name scores PROVED, prints no at-once NOTE for leads that overlap, and prints no NOTE saying which shape ran.
        events = self.retyped("area-lead", overlap=True)
        code, out = self.run_t(events)
        self.assertEqual((code, out.splitlines()[0]), (0, "LOOP PROVED"), out)
        self.assertNotIn("NOTE:", out)
        prefixed = self.run_t(overlap_first_two_leads(self.new_events()))[1]
        self.assertIn("were running at the same time", prefixed)

    def test_a_bare_name_task_in_place_of_a_top_level_dispatch_is_ignored_and_the_run_fails_on_the_count(self):
        events = self.new_events()
        started(events, (INVESTIGATE,), 1)[2]["subagent_type"] = "area-lead"
        self.assertTranscriptFails(self.run_t(events), r"^transcript: 2 top-level investigate results, 3 part files")



# ---- Task 4 (AC-4): the restarted-lead allowance in the twice-read check --------------------------------------

import test_check_parts as tcp  # noqa: E402


def area_files(name):
    return [f for f in next(a for a in tcp.base_areas() if a.name == name).files if tcp.is_readable(f)]


class RestartBase(TranscriptBase):
    """Builds transcripts where a lead is started twice with one brief and second readers follow."""

    def restart(self, area="api-billing", listed=None, second=None, readers_parent="restart", prompt_edit=None,
                second_kind=INVESTIGATE, first_kind=None, extra_leads=0, events=None, base=90000):
        events = events if events is not None else self.events()
        first = next(e for e in events if e.get("subtype") == "task_started" and e.get("spawn_depth") == 2
                     and e.get("subagent_type") in LEAD_KINDS and ("Area: %s\n" % area) in e["prompt"])
        files = area_files(area)
        listed = files if listed is None else listed
        body = "\n".join("`%s/%s`" % (Fixture.repo, f) if f.startswith("api") else f for f in listed)
        first["prompt"] += "\nReader agent: the-foundry:file-reader\nFiles:\n" + body
        if first_kind:
            first["subagent_type"] = first_kind
        if prompt_edit is not None:
            first["prompt"] = prompt_edit(first["prompt"])   # both leads carry the edited text, so the prompts stay byte-identical
        prompt = first["prompt"]
        t = Transcript.__new__(Transcript)
        t.n, t.repo = base, str(Fixture.repo)
        ids = []
        for k in range(1 + extra_leads):
            lid = "l%d_%d" % (base, k)
            ids.append(lid)
            events.append(t.started(lid, second_kind, prompt, 2, first.get("parent_task_id"), "again"))
            events.append(t.notified(lid, "Area: %s\n..." % area))
        parent = {"restart": ids[0], "top": first.get("parent_task_id"), "first": first["task_id"]}.get(readers_parent, readers_parent)
        for f in (files if second is None else second):
            events.extend(t.reader(f, parent))
        return events


class AllowanceHoleTest(RestartBase):
    def test_a_second_reader_with_no_restarted_lead_still_fails(self):
        """AC-4: one lead lists the file, nobody restarted it, a stray second reader reads it."""
        events = self.restart(extra_leads=0)
        restart_lead = next(e for e in events if e.get("task_id") == "l90000_0")
        events = [e for e in events if e.get("task_id") != restart_lead["task_id"]]
        self.assertTranscriptFails(self.run_t(events), r"readable files had a reader dispatched more than once")

    def test_a_restart_of_a_restart_with_two_readers_each_still_fails(self):
        """AC-4: three leads with one brief; every file then has three readers."""
        events = self.restart(extra_leads=1)
        t = Transcript.__new__(Transcript)
        t.n, t.repo = 95000, str(Fixture.repo)
        for f in area_files("api-billing"):
            events.extend(t.reader(f, "l90000_1"))
        out = self.assertTranscriptFails(self.run_t(events), r"\(3 times\)")
        self.assertNotIn("NOTE: transcript: area api-billing", out)

    def test_a_path_that_is_a_substring_of_a_listed_path_gets_no_allowance(self):
        """AC-4: the list holds api/billing/toll.py.bak and x/api/billing/toll.py, never toll.py itself."""
        files = area_files("api-billing")
        listed = [f for f in files if f != "api/billing/toll.py"] + ["api/billing/toll.py.bak", "x/api/billing/toll.py"]
        out = self.assertTranscriptFails(self.run_t(self.restart(listed=listed, second=["api/billing/toll.py"])),
                                         r"^transcript: 1 readable files had a reader dispatched more than once: api/billing/toll\.py \(2 times\)$")
        self.assertNotIn("was started twice", out)

    def test_a_path_named_after_the_blank_line_that_ends_the_list_gets_no_allowance(self):
        """AC-4: text after the list, even a line that is exactly the path, is not part of it."""
        files = area_files("api-billing")
        listed = [f for f in files if f != "api/billing/toll.py"]
        events = self.restart(listed=listed, second=["api/billing/toll.py"],
                              prompt_edit=lambda p: p)  # the listing is edited below, before the restart copies it
        for e in events:
            if e.get("subagent_type") in LEAD_KINDS and "Files:\n" in e.get("prompt", ""):
                e["prompt"] += "\n\napi/billing/toll.py\nSee api/billing/toll.py"
        self.assertTranscriptFails(self.run_t(events), r"api/billing/toll\.py \(2 times\)")

    def test_a_second_reader_started_by_the_top_level_is_allowed_today(self):
        """AC-4 finding: the allowance never looks at who started the second reader. This pins what the scorer does now:
        a restarted lead exists, yet the second readers have the top level as parent, and the run still proves."""
        out = self.assertTranscriptProved(self.run_t(self.restart(readers_parent="top")))
        self.assertIn("NOTE: transcript: area api-billing's lead was started twice; its %d files had a second set of readers"
                      % len(area_files("api-billing")), out.splitlines())


class ParserNeverRaisesTest(RestartBase):
    def check(self, prompt_edit, allowed, second=("api/billing/toll.py",)):
        events = self.restart(second=list(second), prompt_edit=prompt_edit, listed=["api/billing/toll.py"])
        code, out = self.run_t(events)
        self.assertNotIn("Traceback", out)
        self.assertIn(code, (0, 1), out)
        self.assertEqual("was started twice" in out, allowed, out)
        if not allowed:
            self.assertEqual(code, 1, out)
        return out

    def test_a_prompt_with_no_files_line_gets_no_allowance(self):
        self.check(lambda p: p.split("\nReader agent:")[0], False)

    def test_an_empty_files_list_gets_no_allowance(self):
        self.check(lambda p: p.split("Files:\n")[0] + "Files:\n\n", False)

    def test_files_given_inline_on_the_header_line_gets_no_allowance(self):
        self.check(lambda p: p.split("Files:\n")[0] + "Files: api/billing/toll.py\n", False)

    def test_a_prompt_with_no_area_line_gets_no_allowance(self):
        self.check(lambda p: p.replace("Area: api-billing\n", ""), False)

    def test_an_area_line_with_no_name_gets_no_allowance(self):
        self.check(lambda p: p.replace("Area: api-billing\n", "Area: \n"), False)

    def test_control_characters_and_a_huge_line_do_not_raise(self):
        self.check(lambda p: p + "\n\x00\x1b[31m\x07\x08﻿ " + "z" * 2000000, True)

    def test_a_non_string_prompt_does_not_raise_and_gets_no_allowance(self):
        events = self.restart(listed=["api/billing/toll.py"], second=["api/billing/toll.py"])
        for e in events:
            if e.get("subagent_type") in LEAD_KINDS and "Files:\n" in e.get("prompt", ""):
                e["prompt"] = 12345
        code, out = self.run_t(events)
        self.assertNotIn("Traceback", out)
        self.assertEqual(code, 1, out)
        self.assertNotIn("was started twice", out)

    def test_windows_line_endings_get_the_same_allowance(self):
        self.check(lambda p: p, True)  # baseline
        events = self.restart(listed=["api/billing/toll.py"], second=["api/billing/toll.py"])
        for e in events:
            if e.get("subagent_type") in LEAD_KINDS and "Files:\n" in e.get("prompt", ""):
                e["prompt"] = e["prompt"].replace("\n", "\r\n")
        code, out = self.run_t(events)
        self.assertNotIn("Traceback", out)
        self.assertEqual(code, 0, out)
        self.assertIn("NOTE: transcript: area api-billing's lead was started twice; its 1 files had a second set of readers", out.splitlines())

    def test_a_repeated_area_line_uses_one_name_and_a_repeated_files_line_does_not_raise(self):
        out = self.check(lambda p: p.replace("Area: api-billing\n", "Area: api-billing\nArea: other\n") + "\nFiles:\napi/billing/tow.py", True)
        self.assertIn("area api-billing's lead", out)


class LeadShapesAndNoteTest(RestartBase):
    def test_every_pair_of_lead_shapes_with_one_brief_gets_the_same_verdict_and_note(self):
        seen = {}
        for first in LEAD_KINDS:
            for second in LEAD_KINDS:
                events = self.restart(first_kind=first, second_kind=second)
                code, out = self.run_t(events)
                lines = [l for l in out.splitlines() if "ran as the-foundry:investigate" not in l]
                seen[(first, second)] = (code, lines)
        self.assertEqual(len(set(str(v) for v in seen.values())), 1, seen)
        code, lines = seen[(INVESTIGATE, AREA_LEAD_AGENT)]
        self.assertEqual(code, 0, lines)

    def test_the_old_shape_prompt_with_the_area_lead_prefix_is_found_at_depth_two_for_a_restart(self):
        events = self.restart(first_kind=INVESTIGATE, second_kind=AREA_LEAD_AGENT)
        self.assertEqual(self.run_t(events)[0], 0)

    def test_one_note_per_restarted_area_with_its_own_count_and_nothing_else_changes(self):
        base_code, base_out = self.run_t(self.events())
        events = self.restart("api-billing", events=self.events())
        events = self.restart("cli", events=events, base=96000)
        code, out = self.run_t(events)
        lines = out.splitlines()
        notes = [l for l in lines if "was started twice" in l]
        self.assertEqual(sorted(notes), sorted([
            "NOTE: transcript: area api-billing's lead was started twice; its %d files had a second set of readers" % len(area_files("api-billing")),
            "NOTE: transcript: area cli's lead was started twice; its %d files had a second set of readers" % len(area_files("cli")),
        ]))
        self.assertEqual((code, lines[0]), (base_code, "LOOP PROVED"))
        self.assertFalse([l for l in lines if l.startswith("transcript:")], out)
        rest = [l for l in lines if "was started twice" not in l and "area leads ran as" not in l]  # two more leads ran, so that count moves
        self.assertEqual(rest, [l for l in base_out.splitlines() if "area leads ran as" not in l])


# ---- The brief's Read line wins over the reader's summary (tuning round) ---------------------------------------
# A reader's dispatch is the brief's first line, Read `<path>`; the summary's Path line is read only when the brief
# has none. What the check is for: every readable file had a reader dispatched, once. Nothing here restates the
# pattern; each test sends a wrong run and asks whether it still fails (or pins an accepted limit, named _today).

class BriefReadLineTest(TranscriptBase):
    FILE = "cli/cmd_booth.py"
    OTHER = "api/app.py"

    def change(self, rel, prompt=None, summary=None, events=None):
        events = events if events is not None else self.events()
        tid = tcp.find_reader(events, rel)[0]
        for e in events:
            if e.get("task_id") == tid:
                if e["subtype"] == "task_started" and prompt is not None:
                    e["prompt"] = prompt
                if e["subtype"] == "task_notification" and summary is not None:
                    e["summary"] = summary
        return events

    def failures(self, events):
        code, out = self.run_t(events)
        self.assertEqual((code, out.splitlines()[0]), (1, "LOOP FAILED"), out)
        return self.failure_lines(out)

    def test_a_brief_naming_a_file_outside_the_repo_fails_even_when_the_summary_names_the_right_file(self):
        events = self.change(self.FILE, prompt="Read `/etc/passwd`\nProject: tollway, a toy.")
        lines = self.failures(events)
        self.assertTrue(any("never had a reader dispatched: cli/cmd_booth.py" in l for l in lines), lines)
        self.assertTrue(any("outside the readable files: /etc/passwd" in l for l in lines), lines)

    def test_a_reader_briefed_for_one_file_and_reporting_another_readable_one_is_counted_for_the_brief_today(self):
        # accepted limit: the dispatch is what the check is for, and nothing compares it with the summary. The file it
        # reports is dispatched on its own anyway; were it not, that file would fail as never dispatched (next test).
        events = self.change(self.FILE, prompt="Read `%s`\nProject: tollway, a toy." % self.FILE, summary="Path: %s\nLines read: 1-5 of 5" % self.OTHER)
        self.assertTranscriptProved(self.run_t(events))

    def test_a_file_only_a_summary_reports_having_read_is_still_never_dispatched(self):
        events = self.change(self.FILE, prompt="Read `%s`\nx" % self.FILE, summary="Path: %s\nLines read: 1-5 of 5" % self.OTHER)
        for tid in tcp.find_reader(events, self.OTHER):
            events = tcp.without_task(events, tid)
        self.assertTrue(any("never had a reader dispatched: api/app.py" in l for l in self.failures(events)))

    def test_a_brief_with_two_read_lines_is_counted_for_the_first_only_so_the_second_file_still_needs_its_own_reader(self):
        events = self.change(self.FILE, prompt="Read `%s`\nRead `%s`\nProject: tollway, a toy." % (self.FILE, self.OTHER))
        for tid in tcp.find_reader(events, self.OTHER):
            events = tcp.without_task(events, tid)
        lines = self.failures(events)
        self.assertEqual([l for l in lines if "never had a reader" in l], ["transcript: 1 readable files never had a reader dispatched: api/app.py"])

    def test_two_section_readers_of_one_file_are_still_dispatched_more_than_once(self):
        # the scorer read a section reader's summary path as the file before this tuning, so two of them counted twice then too
        events = self.events()
        tid = tcp.find_reader(events, self.FILE)[0]
        idx = [k for k, e in enumerate(events) if e.get("task_id") == tid]
        twin = copy.deepcopy([events[k] for k in idx])
        for e in twin:
            e["task_id"] += "s"
            e["tool_use_id"] += "s"
        for e in events:
            if e.get("task_id") == tid and e["subtype"] == "task_started":
                e["prompt"] = "Read `%s` lines 1 to 30\nProject: tollway, a toy." % self.FILE
        for e in twin:
            if e["subtype"] == "task_started":
                e["prompt"] = "Read `%s` lines 31 to 62\nProject: tollway, a toy." % self.FILE
        events[idx[-1] + 1:idx[-1] + 1] = twin
        self.assertIn("transcript: 1 readable files had a reader dispatched more than once: cli/cmd_booth.py (2 times)", self.failures(events))

    def test_a_read_line_path_with_a_space_inside_the_backticks_is_counted_for_the_file(self):
        events = self.change(self.FILE, prompt="Read `%s `\nx" % self.FILE, summary="nothing useful")
        self.assertTranscriptProved(self.run_t(events))

    def test_a_read_line_with_no_backticks_is_not_a_dispatch_so_a_summary_outside_the_repo_fails_it(self):
        events = self.change(self.FILE, prompt="Read %s\nx" % self.FILE, summary="Path: /elsewhere/nothing.md\nLines read: 1-1 of 1")
        lines = self.failures(events)
        self.assertTrue(any("never had a reader dispatched: cli/cmd_booth.py" in l for l in lines), lines)
        self.assertTrue(any("outside the readable files: /elsewhere/nothing.md" in l for l in lines), lines)

    def test_a_read_line_that_is_not_the_first_line_is_not_a_dispatch(self):
        events = self.change(self.FILE, prompt="Please start.\nRead `%s`\nx" % self.FILE, summary="Path: /elsewhere/nothing.md\nLines read: 1-1 of 1")
        lines = self.failures(events)
        self.assertTrue(any("outside the readable files: /elsewhere/nothing.md" in l for l in lines), lines)

    def test_a_prompt_that_is_not_a_string_is_a_brief_with_no_read_line_so_the_summary_path_line_counts(self):
        for bad in (5, ["Read `%s`" % self.FILE], {"a": 1}):
            with self.subTest(prompt=bad):
                self.assertTranscriptProved(self.run_t(self.change(self.FILE, prompt=bad)))

    def test_a_prompt_that_is_not_a_string_and_a_summary_with_no_path_line_names_no_path(self):
        for bad in (5, ["Read `%s`" % self.FILE], {"a": 1}):
            with self.subTest(prompt=bad):
                events = self.change(self.FILE, prompt=bad, summary="nothing useful")
                tid = next(e["task_id"] for e in events if e.get("subtype") == "task_started" and e.get("prompt") == bad)
                self.assertTranscriptFails(self.run_t(events), r"^transcript: 1 reader tasks name no path \(task ids %s\)$" % tid)

    def test_a_prompt_of_none_or_empty_falls_back_on_the_summary(self):
        for bad in (None, ""):
            with self.subTest(prompt=bad):
                self.assertTranscriptProved(self.run_t(self.change(self.FILE, prompt=bad)))


# ---- Fix batch 1 (D1, D2): odd Files: lines, and non-string fields ---------------------------------------------------
# Each test sends a restarted lead whose Files: list is in an odd shape, with a second reader for one file, and asks
# whether the scorer allows it (right run: LOOP PROVED with the NOTE) or fails it (wrong run: LOOP FAILED), and never raises.

TOLL = "api/billing/toll.py"
TOW = "api/billing/tow.py"


def listing(body):
    """A prompt edit: the Files: list is replaced by the body (the restart copies the edited text to both leads)."""
    return lambda p: p.split("Files:\n")[0] + "Files:\n" + body


class FilesLineShapesTest(RestartBase):
    def run_shape(self, body, second=(TOLL,)):
        events = self.restart(listed=[TOLL], second=list(second), prompt_edit=listing(body))
        code, out = self.run_t(events)
        self.assertNotIn("Traceback", out)
        self.assertNotIn("CAN'T CHECK", out)
        self.assertIn(code, (0, 1), out)
        return code, out

    def path(self, rel=TOLL):
        return "%s/%s" % (Fixture.repo, rel)

    def allowed(self, body, **kw):
        code, out = self.run_shape(body, **kw)
        self.assertEqual(code, 0, out)
        self.assertEqual(out.splitlines()[0], "LOOP PROVED")
        self.assertIn("lead was started twice", out)

    def refused(self, body, **kw):
        code, out = self.run_shape(body, **kw)
        self.assertEqual(code, 1, out)
        self.assertNotIn("LOOP PROVED", out)
        self.assertNotIn("was started twice", out)

    def test_each_bullet_mark_gets_the_allowance_with_and_without_backticks(self):
        for mark in ("-", "*", "+"):
            for fmt in ("%s", "`%s`"):
                with self.subTest(mark=mark, fmt=fmt):
                    self.allowed("%s %s" % (mark, fmt % self.path()))

    def test_an_indented_or_tabbed_bullet_gets_the_allowance(self):
        for lead in ("  - ", "\t* ", "    + "):
            with self.subTest(lead=repr(lead)):
                self.allowed(lead + self.path())
                self.allowed(lead + "`%s`" % self.path())

    def test_bold_around_the_backticks_gets_the_allowance(self):
        self.allowed("- **`%s`**" % self.path())

    def test_two_backticked_paths_on_a_line_take_the_first_and_the_second_gets_nothing(self):
        self.allowed("- `%s` (was `%s`)" % (self.path(TOLL), self.path(TOW)))
        self.refused("- `%s` (was `%s`)" % (self.path(TOW), self.path(TOLL)))

    def test_a_path_named_only_in_a_note_gets_no_allowance(self):
        self.refused("- `%s` (replaces `%s`)" % (self.path(TOW), self.path(TOLL)))
        self.refused("(see %s)\n- `%s`" % (self.path(TOLL), self.path(TOW)))

    def test_a_line_that_is_only_a_note_is_no_path_and_does_not_end_the_list(self):
        self.allowed("(none yet)\n`%s`" % self.path())
        self.refused("(%s)" % self.path())

    def test_an_empty_line_ends_the_list(self):
        self.refused("\n`%s`" % self.path())
        self.refused("`%s`\n\n`%s`" % (self.path(TOW), self.path(TOLL)))

    def test_a_path_with_spaces_in_backticks_is_read_whole_and_does_not_raise(self):
        self.refused("- `%s`" % self.path("api/billing/toll file.py"))
        self.refused("- %s" % self.path("api/billing/toll file.py"))

    def test_a_path_in_backticks_with_a_trailing_note_inside_the_line_gets_the_allowance(self):
        self.allowed("`%s` - billing tolls, 40 lines" % self.path())

    def test_empty_backticks_and_stray_marks_do_not_raise_and_get_nothing(self):
        for body in ("``", "-", "- ", "* `", "`", "- ``\n- ` `", "\x00", "-\t"):
            with self.subTest(body=repr(body)):
                self.refused(body)

    def test_today_an_unbackticked_path_with_a_trailing_note_or_a_numbered_item_gets_no_allowance(self):
        """Accepted limit: a right run in these shapes fails (the scorer errs to failing). The lead's template says backticks."""
        self.refused("- %s (a note)" % self.path())
        self.refused("1. %s" % self.path())

    def test_a_second_reader_for_a_file_the_odd_list_does_not_name_still_fails_the_run(self):
        for body in ("- `%s`" % self.path(TOW), "* %s" % self.path(TOW), "+ `%s` `%s`" % (self.path(TOW), self.path(TOLL)),
                     "Files: `%s`" % self.path(TOLL).replace(TOLL, "x/%s" % TOLL)):
            with self.subTest(body=body[:40]):
                self.refused(body)


class NonStringFieldsTest(TranscriptBase):
    """D2: a value that is not a string, in a field the transcript check reads, is empty or ignored, never a crash."""

    ODD = (None, 5, 1.5, True, [], {}, ["x"], {"a": 1})

    def first(self, kind, subtype="task_started"):
        return next(e for e in self.events_ref if e.get("subtype") == subtype and e.get("subagent_type") == kind)

    def run_with(self, change):
        events = self.events()
        self.events_ref = events
        change(events)
        return self.run_t(events)

    def assertNoCrash(self, code_out, what):
        code, out = code_out
        self.assertNotIn("Traceback", out, what)
        self.assertNotIn("internal error", out, what)
        self.assertIn(code, (0, 1), "%s: %s" % (what, out[:200]))

    def test_every_field_the_check_reads_from_a_reader_or_a_lead_may_be_any_json_value(self):
        for kind in (READER, INVESTIGATE):
            for field in ("prompt", "subagent_type", "spawn_depth", "parent_task_id", "tool_use_id"):
                for odd in self.ODD:
                    if field in ("tool_use_id",) and isinstance(odd, (list, dict)):
                        continue  # unhashable ids are a separate finding, below
                    with self.subTest(kind=kind, field=field, value=repr(odd)):
                        def change(events, kind=kind, field=field, odd=odd):
                            self.first(kind)[field] = odd
                        self.assertNoCrash(self.run_with(change), field)

    def test_every_field_the_check_reads_from_a_notification_may_be_any_json_value(self):
        for field in ("status", "summary", "subtype", "usage"):
            for odd in self.ODD:
                with self.subTest(field=field, value=repr(odd)):
                    def change(events, field=field, odd=odd):
                        note = next(e for e in events if e.get("subtype") == "task_notification")
                        note[field] = odd
                    self.assertNoCrash(self.run_with(change), field)

    def test_a_reader_that_never_completes_because_its_status_is_not_a_string_is_not_proved(self):
        for odd in self.ODD:
            with self.subTest(value=repr(odd)):
                def change(events, odd=odd):
                    reader = next(e for e in events if e.get("subtype") == "task_started" and e.get("subagent_type") == READER)
                    note = next(e for e in events if e.get("subtype") == "task_notification" and e["task_id"] == reader["task_id"])
                    note["status"] = odd
                code, out = self.run_with(change)
                self.assertEqual(code, 1, out)
                self.assertRegex(out, r"never completed")

    def test_a_readable_files_reader_whose_type_is_not_a_string_is_not_counted(self):
        for odd in self.ODD:
            with self.subTest(value=repr(odd)):
                def change(events, odd=odd):
                    reader = next(e for e in events if e.get("subtype") == "task_started" and e.get("subagent_type") == READER)
                    reader["subagent_type"] = odd
                code, out = self.run_with(change)
                self.assertEqual(code, 1, out)
                self.assertRegex(out, r"never had a reader dispatched")

    def assertCantCheckNotProved(self, code_out, what):
        """The scorer's stated answer to a transcript it can't read: exit 2 and a CAN'T CHECK line, never LOOP PROVED."""
        code, out = code_out
        self.assertNotIn("Traceback", out, what)
        self.assertNotIn("LOOP PROVED", out, what)
        self.assertIn(code, (1, 2), "%s: %s" % (what, out[:200]))
        if code == 2:
            self.assertTrue(out.startswith("CAN'T CHECK"), out[:200])

    # The next three are accepted limits. Ruled by the session, 2026-11-27, fix batch 1: exit 2 with `CAN'T CHECK:
    # internal error` is the scorer's stated answer to a transcript it can't read, and it never scores such a run as proved.

    def test_today_the_text_of_a_tool_result_block_that_is_not_a_string_is_cant_check(self):
        for odd in self.ODD:
            with self.subTest(value=repr(odd)):
                def change(events, odd=odd):
                    for e in events:
                        content = (e.get("message") or {}).get("content") if isinstance(e.get("message"), dict) else None
                        for block in content if isinstance(content, list) else []:
                            if isinstance(block, dict) and block.get("type") == "tool_result" and isinstance(block.get("content"), list):
                                for b in block["content"]:
                                    if isinstance(b, dict) and "text" in b:
                                        b["text"] = odd
                self.assertCantCheckNotProved(self.run_with(change), "text")

    def test_today_a_task_id_or_tool_use_id_that_is_a_list_or_an_object_is_cant_check(self):
        for field in ("task_id", "tool_use_id"):
            for odd in ([], {}, ["x"], {"a": 1}):
                for kind in (READER, INVESTIGATE):
                    with self.subTest(field=field, kind=kind, value=repr(odd)):
                        def change(events, field=field, odd=odd, kind=kind):
                            self.first(kind)[field] = odd
                        if (field, kind) == ("tool_use_id", READER):
                            # the check never reads a reader's tool_use_id, so the run is still scored
                            self.assertNoCrash(self.run_with(change), field)
                        else:
                            self.assertCantCheckNotProved(self.run_with(change), field)

    def test_today_a_tool_result_whose_tool_use_id_is_a_list_is_cant_check(self):
        def change(events):
            for e in events:
                content = (e.get("message") or {}).get("content") if isinstance(e.get("message"), dict) else None
                for block in content if isinstance(content, list) else []:
                    if isinstance(block, dict) and block.get("type") == "tool_result":
                        block["tool_use_id"] = ["x"]
        self.assertCantCheckNotProved(self.run_with(change), "tool_use_id")


class LeadWithNoTypeTest(TranscriptBase):
    def test_today_a_lead_whose_type_is_not_a_string_is_the_same_as_a_lead_that_never_ran_and_the_run_still_proves(self):
        """Accepted limit: the scorer counts what the readers did, not that every area had a lead. A lead dropped from the
        transcript, or one whose type is None or a number, gives LOOP PROVED with a NOTE that fewer leads ran."""
        for odd in (None, 5, [], {}):
            with self.subTest(value=repr(odd)):
                events = self.events()
                lead = next(e for e in events if e.get("subtype") == "task_started" and e.get("spawn_depth") == 2
                            and e.get("subagent_type") == INVESTIGATE)
                lead["subagent_type"] = odd
                code, out = self.run_t(events)
                self.assertEqual(code, 0, out)
                self.assertIn("NOTE: transcript: 16 area leads ran as the-foundry:investigate", out)


# ---- Tasks 1 and 2 of the steadier-runs batch (AC-3, AC-4) -----------------------------------------------------------

import importlib.util  # noqa: E402
import re  # noqa: E402


def load_scorer():
    spec = importlib.util.spec_from_file_location("check_parts_steadier_adv", str(tcp.SCRIPT))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ZERO_LINE = "SWEEP IN PARTS: 0 areas not read\n"
AREA_LINE = "- api-billing: `api/billing/` (3 files)"
NOT_READ_ZERO = "Areas not read: 0 areas, 0 files; see SWEEP IN PARTS at the top."


class LastPartBlockLinesTest(tcp.Base):
    """AC-3: a last part says 0 areas not read and carries nothing of the block under that line."""

    def setUp(self):
        self.parts = tcp.build_parts(tcp.base_areas())

    def under(self, stray, blank=False):
        return tcp.edit(self.parts, "part-3.md", ZERO_LINE, ZERO_LINE + ("\n" if blank else "") + stray + "\n")

    LINES = (
        ("the To read the rest sentence", tcp.CONTINUE),
        ("a short To read the rest", "To read the rest, dispatch again."),
        ("Project", "Project: A toll-road back office, a fixture repo."),
        ("Focus", "Focus: none"),
        ("Environment", "Environment: use the git wrapper ./bin/git"),
        ("Instructions", "Instructions: read it all."),
        ("an Areas not read list", "Areas not read:\n" + AREA_LINE),
        ("the Areas not read header alone", "Areas not read:"),
        ("END OF BLOCK", "END OF BLOCK"),
    )

    def test_each_block_line_under_the_zero_line_of_a_last_part_fails(self):
        """AC-3."""
        for label, stray in self.LINES:
            with self.subTest(line=label):
                self.assertFails(self.under(stray), r"^part-3\.md: the last part says 0 areas not read, so nothing may sit under the line")

    def test_each_block_line_after_a_blank_line_under_the_zero_line_fails(self):
        """AC-3: the scorer looks at the next non-blank line, so a blank line in between hides nothing."""
        for label, stray in self.LINES:
            with self.subTest(line=label):
                self.assertFails(self.under(stray, blank=True), r"part-3\.md: the last part says 0 areas not read")

    def test_the_whole_block_pasted_under_the_zero_line_fails(self):
        """AC-3."""
        block = "\n".join([tcp.CONTINUE, "Project: x", "Focus: none", "Environment: none", "Instructions: none", "Areas not read:", AREA_LINE, "END OF BLOCK"])
        self.assertFails(self.under(block), r"part-3\.md: the last part says 0 areas not read")

    def test_a_right_last_part_whose_coverage_says_zero_areas_not_read_is_proved(self):
        """AC-3: the Coverage line the text asks of a last part must not fail on that line."""
        parts = tcp.edit(self.parts, "part-3.md", "\n" + tcp.WHOLE_LATER, "\n" + NOT_READ_ZERO + "\n" + tcp.WHOLE_LATER)
        out = self.assertProved(parts)
        self.assertNotIn("Areas not read", out)

    def test_the_same_coverage_line_as_a_bullet_is_proved(self):
        """AC-3."""
        parts = tcp.edit(self.parts, "part-3.md", "\n" + tcp.WHOLE_LATER, "\n- " + NOT_READ_ZERO + "\n" + tcp.WHOLE_LATER)
        self.assertProved(parts)

    def test_a_coverage_zero_line_with_a_wrong_number_fails(self):
        """AC-3: a last part that says 0 areas holds 0 of them, so 1 areas or 5 files in Coverage is a mismatch."""
        for wrong in ("Areas not read: 1 areas, 0 files; see SWEEP IN PARTS at the top.", "Areas not read: 0 areas, 5 files; see SWEEP IN PARTS at the top."):
            with self.subTest(line=wrong):
                parts = tcp.edit(self.parts, "part-3.md", "\n" + tcp.WHOLE_LATER, "\n" + wrong + "\n" + tcp.WHOLE_LATER)
                self.assertFails(parts, r"part-3\.md: Coverage says \d+ areas, \d+ files not read; the block holds 0 areas, 0 files")

    def test_today_a_last_part_whose_coverage_drops_the_zero_line_is_proved(self):
        """Accepted limit, today's behaviour: the text asks every last part for the Coverage zero line, but the scorer
        requires the line only where areas are left (n > 0). Task 1's brief puts no such check on the scorer."""
        self.assertNotIn(NOT_READ_ZERO, self.parts["part-3.md"])
        self.assertProved(self.parts)

    def test_the_flag_line_above_the_sweep_line_fails_the_flag_and_still_checks_the_block_lines(self):
        """AC-3: NOT A PER-FILE READ on line 1 is a flagged single-agent read; a Focus line under the zero line still fails."""
        flagged = tcp.edit(self.parts, "part-3.md", ZERO_LINE, "NOT A PER-FILE READ\n" + ZERO_LINE)
        self.assertFails(flagged, r"^part-3\.md: line 1 is NOT A PER-FILE READ")
        both = tcp.edit(flagged, "part-3.md", ZERO_LINE, ZERO_LINE + "Focus: x\n")
        out = self.assertFails(both, r"^part-3\.md: line 1 is NOT A PER-FILE READ", r"part-3\.md: the last part says 0 areas not read")
        self.assertNotIn("Traceback", out)

    def test_a_blank_line_before_the_zero_line_is_not_a_failure_and_a_stray_line_under_it_still_is(self):
        """AC-3."""
        self.assertProved(tcp.edit(self.parts, "part-3.md", ZERO_LINE, "\n\n" + ZERO_LINE))
        self.assertFails(tcp.edit(self.parts, "part-3.md", ZERO_LINE, "\n\n" + ZERO_LINE + "Environment: x\n"), r"the last part says 0 areas not read")

    def test_today_a_block_line_that_is_not_the_next_non_blank_line_goes_unseen(self):
        """Accepted limit, today's behaviour: only the next non-blank line under the zero line is looked at. END OF BLOCK
        after the report's heading, an indented Project line, or a bullet, a lowercase or a backticked block line is not
        compared with anything. The brief lists the start of each line, not a search of the whole part."""
        cases = {
            "after the report heading": tcp.edit(self.parts, "part-3.md", "# Investigation report (part 3)\n", "# Investigation report (part 3)\nEND OF BLOCK\n"),
            "indented Project": self.under("  Project: x"),
            "bulleted Focus": self.under("- Focus: x"),
            "lowercase environment": self.under("environment: x"),
            "backticked Instructions": self.under("`Instructions: x`"),
        }
        for label, parts in cases.items():
            with self.subTest(case=label):
                code, out = tcp.run_script(parts)
                self.assertNotRegex(out, r"the last part says 0 areas not read")
                self.assertNotIn("Traceback", out)


class InProcessSecondReaderTest(unittest.TestCase):
    """AC-4: the allowance, called directly, so a path or a count the fixture can't hold can be tried. It never raises."""

    REPO = "/repo"

    @classmethod
    def setUpClass(cls):
        cls.mod = load_scorer()

    def score(self, tracked, infos, readers, leads=()):
        """Runs check_transcript on a hand-made transcript; returns (fails, notes). readers: relative paths, one task each."""
        events, n = [(0, {"type": "system", "subtype": "init", "cwd": self.REPO})], 0
        for rel in readers:
            n += 1
            tid = "r%d" % n
            events.append((n, {"type": "system", "subtype": "task_started", "task_id": tid, "subagent_type": READER, "spawn_depth": 3,
                               "prompt": "Read `%s/%s`.\nProject: x\n" % (self.REPO, rel)}))
            events.append((n, {"type": "system", "subtype": "task_notification", "task_id": tid, "status": "completed", "summary": "Path: x"}))
        for prompt in leads:
            n += 1
            tid = "l%d" % n
            events.append((n, {"type": "system", "subtype": "task_started", "task_id": tid, "subagent_type": AREA_LEAD_AGENT, "spawn_depth": 2, "prompt": prompt}))
            events.append((n, {"type": "system", "subtype": "task_notification", "task_id": tid, "status": "completed", "summary": "done"}))
        fails, notes = [], []
        layout = {"file_skips": {}, "skipped_whole": {}}
        self.mod.check_transcript(events, self.REPO, tracked, layout, infos, fails, notes)
        return fails, notes

    def part(self, name, files, redispatched=None):
        info = {"name": name, "lines": [], "shape": None, "files": set(f.encode("utf-8") if isinstance(f, str) else f for f in files)}
        if redispatched is not None:
            info["redispatched"] = redispatched
        return info

    def twice_lines(self, fails):
        return [f for f in fails if "had a reader dispatched more than once" in f]

    def test_a_count_equal_to_the_twice_read_files_passes_and_one_less_fails(self):
        """AC-4: the boundary is 'at most', per part."""
        files = ["a.py", "b.py", "c.py"]
        tracked = [f.encode() for f in files]
        readers = files + files
        fails, notes = self.score(tracked, [self.part("part-1.md", files, 3)], readers)
        self.assertEqual(self.twice_lines(fails), [])
        self.assertEqual([n for n in notes if "second reader" in n],
                         ["NOTE: transcript: part-1.md: 3 readable files had a second reader, within its re-dispatched count of 3: a.py, b.py, c.py"])
        fails, notes = self.score(tracked, [self.part("part-1.md", files, 2)], readers)
        self.assertEqual(len(self.twice_lines(fails)), 1)
        self.assertIn("3 readable files had a reader dispatched more than once", self.twice_lines(fails)[0])
        self.assertEqual([n for n in notes if "second reader" in n], [])

    def test_a_count_of_two_does_not_cover_a_file_read_three_times(self):
        """AC-4: three readers fail whatever the count."""
        tracked = [b"a.py", b"b.py"]
        fails, notes = self.score(tracked, [self.part("part-1.md", ["a.py", "b.py"], 2)], ["a.py", "a.py", "a.py", "b.py", "b.py"])
        line = self.twice_lines(fails)
        self.assertEqual(len(line), 1, fails)
        self.assertIn("a.py (3 times)", line[0])
        self.assertNotIn("b.py", line[0], "the file with two readers is within the count and is not named")

    def test_a_file_three_times_read_does_not_use_up_the_count_of_a_file_read_twice(self):
        """AC-4: a.py (3 readers) fails; b.py (2 readers) is covered by the part's 1."""
        tracked = [b"a.py", b"b.py"]
        fails, notes = self.score(tracked, [self.part("part-1.md", ["a.py", "b.py"], 1)], ["a.py", "a.py", "a.py", "b.py", "b.py"])
        self.assertEqual(len(self.twice_lines(fails)), 1)
        self.assertIn("1 readable files had a reader dispatched more than once: a.py (3 times)", fails[0])
        self.assertTrue([n for n in notes if "part-1.md: 1 readable files had a second reader" in n])

    def test_a_file_in_no_part_gets_no_allowance(self):
        """AC-4."""
        fails, notes = self.score([b"a.py", b"b.py"], [self.part("part-1.md", ["a.py"], 9), self.part("part-2.md", [], 9)], ["a.py", "b.py", "b.py"])
        self.assertIn("b.py (2 times)", self.twice_lines(fails)[0])
        self.assertEqual(self.twice_lines(fails)[0].count("b.py"), 1)
        self.assertFalse([n for n in notes if "b.py" in n])

    def test_a_count_in_the_wrong_part_gives_no_allowance(self):
        """AC-4: the count of a part covers only the files that part holds, so a 9 in part 2 does not cover part 1's file."""
        fails, notes = self.score([b"a.py", b"b.py"], [self.part("part-1.md", ["a.py"], 0), self.part("part-2.md", ["b.py"], 9)], ["a.py", "a.py", "b.py"])
        self.assertIn("a.py (2 times)", self.twice_lines(fails)[0])
        self.assertEqual([n for n in notes if "second reader" in n], [])
        fails, notes = self.score([b"a.py", b"b.py"], [self.part("part-1.md", ["a.py"], 9), self.part("part-2.md", ["b.py"], 0)], ["a.py", "a.py", "b.py", "b.py"])
        self.assertIn("1 readable files had a reader dispatched more than once: b.py (2 times)", self.twice_lines(fails)[0])

    def test_each_part_is_judged_on_its_own_count_and_each_gets_its_own_note_in_part_order(self):
        """AC-4."""
        infos = [self.part("part-2.md", ["b.py"], 1), self.part("part-1.md", ["a.py"], 1)]
        fails, notes = self.score([b"a.py", b"b.py"], infos, ["a.py", "a.py", "b.py", "b.py"])
        self.assertEqual(self.twice_lines(fails), [])
        got = [n for n in notes if "second reader" in n]
        self.assertEqual(got, sorted(got))
        self.assertEqual(len(got), 2)

    def test_a_part_with_no_redispatched_key_gives_no_allowance_and_no_exception(self):
        """AC-4: the key is missing from a part whose counts line wasn't read."""
        fails, notes = self.score([b"a.py"], [self.part("part-1.md", ["a.py"], None)], ["a.py", "a.py"])
        self.assertEqual(len(self.twice_lines(fails)), 1)

    def test_a_huge_count_covers_a_file_and_does_not_raise(self):
        """AC-4."""
        fails, notes = self.score([b"a.py"], [self.part("part-1.md", ["a.py"], 10 ** 40)], ["a.py", "a.py"])
        self.assertEqual(self.twice_lines(fails), [])
        self.assertTrue([n for n in notes if "within its re-dispatched count of %d" % 10 ** 40 in n], notes)

    def test_a_non_ascii_path_gets_the_allowance_and_is_named_in_the_note(self):
        """AC-4: the scorer compares bytes, so a UTF-8 name must find its part."""
        name = "déjà/テスト ☃.py"
        fails, notes = self.score([name.encode("utf-8")], [self.part("part-1.md", [name], 1)], [name, name])
        self.assertEqual(self.twice_lines(fails), [])
        self.assertTrue([n for n in notes if n.endswith(": " + name)], notes)

    def test_a_non_ascii_path_over_the_count_fails_with_its_name(self):
        """AC-4."""
        name = "über/é.py"
        fails, notes = self.score([name.encode("utf-8")], [self.part("part-1.md", [name], 0)], [name, name])
        self.assertIn("%s (2 times)" % name, self.twice_lines(fails)[0])

    def test_today_a_tracked_path_that_is_not_utf8_gets_no_allowance_and_does_not_raise(self):
        """Accepted limit, today's behaviour: the readable set is decoded with replacement characters, so a name that is
        not UTF-8 never matches the bytes the part holds. It fails as before; it must not raise."""
        raw = b"caf\xe9.py"
        shown = raw.decode("utf-8", "replace")
        fails, notes = self.score([raw], [self.part("part-1.md", [raw], 5)], [shown, shown])
        self.assertEqual(len(self.twice_lines(fails)), 1, fails)
        self.assertEqual([n for n in notes if "second reader" in n], [])

    def test_today_a_file_that_two_parts_hold_is_judged_by_the_first_part_in_the_list(self):
        """Accepted limit, today's behaviour: a file in two parts' sets belongs to the first part found. (That is a failure
        elsewhere, in the area checks; this pins only which count the allowance reads.)"""
        infos = [self.part("part-1.md", ["a.py"], 0), self.part("part-2.md", ["a.py"], 1)]
        fails, notes = self.score([b"a.py"], infos, ["a.py", "a.py"])
        self.assertEqual(len(self.twice_lines(fails)), 1)
        infos.reverse()
        fails, notes = self.score([b"a.py"], infos, ["a.py", "a.py"])
        self.assertEqual(self.twice_lines(fails), [])

    def lead_prompt(self, rel_files, area="x"):
        return "AREA LEAD\nArea: %s\nProject: p\nFiles:\n%s\n" % (area, "\n".join("`%s/%s`" % (self.REPO, f) for f in rel_files))

    def test_a_restart_that_explains_two_files_leaves_the_count_for_a_third(self):
        """AC-4: a and b are explained by a restarted lead; c is covered by the part's 1."""
        files = ["a.py", "b.py", "c.py"]
        prompt = self.lead_prompt(["a.py", "b.py"])
        fails, notes = self.score([f.encode() for f in files], [self.part("part-1.md", files, 1)], files + ["a.py", "b.py", "c.py"], leads=[prompt, prompt])
        self.assertEqual(self.twice_lines(fails), [])
        self.assertTrue([n for n in notes if "area x's lead was started twice; its 2 files" in n], notes)
        self.assertTrue([n for n in notes if "part-1.md: 1 readable files had a second reader, within its re-dispatched count of 1: c.py" in n], notes)

    def test_a_restart_does_not_make_the_count_cover_two_more_files(self):
        """AC-4: a is explained; b and c are not, and 2 files are over a count of 1."""
        files = ["a.py", "b.py", "c.py"]
        prompt = self.lead_prompt(["a.py"])
        fails, notes = self.score([f.encode() for f in files], [self.part("part-1.md", files, 1)], files + files, leads=[prompt, prompt])
        self.assertIn("2 readable files had a reader dispatched more than once: b.py (2 times), c.py (2 times)", self.twice_lines(fails)[0])

    def test_a_restarted_file_with_three_readers_still_fails_whatever_the_count(self):
        """AC-4."""
        prompt = self.lead_prompt(["a.py"])
        fails, notes = self.score([b"a.py"], [self.part("part-1.md", ["a.py"], 9)], ["a.py"] * 3, leads=[prompt, prompt])
        self.assertIn("a.py (3 times)", self.twice_lines(fails)[0])

    def test_a_long_list_of_covered_files_is_cut_short_in_the_note_not_in_the_count(self):
        """AC-4: the note names five paths and says how many in all."""
        files = ["f%d.py" % i for i in range(8)]
        fails, notes = self.score([f.encode() for f in files], [self.part("part-1.md", files, 8)], files + files)
        self.assertEqual(self.twice_lines(fails), [])
        note = next(n for n in notes if "second reader" in n)
        self.assertIn("8 readable files had a second reader, within its re-dispatched count of 8: f0.py, f1.py, f2.py, f3.py, f4.py, ... (8 in all)", note)


class SecondReaderCountLineTest(tcp.TranscriptBase):
    """AC-4: the count is read from the part's own Files listed line, the way the scorer reads every line of Coverage."""

    FILE = "api/billing/toll.py"

    def part_name(self, rel):
        areas = tcp.base_areas()
        cuts = [0] + list(tcp.BASE_CUTS) + [len(areas)]
        for k in range(len(cuts) - 1):
            if any(rel in a.files for a in areas[cuts[k]:cuts[k + 1]]):
                return "part-%d.md" % (k + 1)
        raise AssertionError(rel)

    def counts_line(self, name):
        return re.search(r"^Files listed: .*$", self.parts[name], re.M).group(0)

    def run_with(self, parts, rel=None, times=1):
        rel = rel or self.FILE
        events = Transcript(parts).events   # the returned reports are the saved ones
        t = Transcript.__new__(Transcript)
        t.n, t.repo = 90000, str(Fixture.repo)
        for _ in range(times):
            events.extend(t.reader(rel, "tX"))
        return self.run_t(events, parts=parts)

    def reword(self, make):
        name = self.part_name(self.FILE)
        line = self.counts_line(name)
        return tcp.edit(self.parts, name, line, make(line)), name

    def with_count(self, value):
        return self.reword(lambda line: line.replace("re-dispatched: 0;", "re-dispatched: %s;" % value))

    def test_a_count_of_one_in_the_plain_line_covers_the_file(self):
        """AC-4: the baseline the shapes below are measured against."""
        parts, name = self.with_count("1")
        out = self.assertTranscriptProved(self.run_with(parts))
        self.assertIn("%s: 1 readable files had a second reader, within its re-dispatched count of 1: %s" % (name, self.FILE), out)

    def test_the_counts_line_as_a_bullet_still_covers_the_file(self):
        """AC-4: LISTED_RE takes a leading '- ', as it does for the other numbers."""
        parts, _ = self.reword(lambda line: "- " + line.replace("re-dispatched: 0;", "re-dispatched: 1;"))
        self.assertTranscriptProved(self.run_with(parts))

    def test_the_counts_line_with_leading_spaces_still_covers_the_file(self):
        """AC-4."""
        parts, _ = self.reword(lambda line: "   " + line.replace("re-dispatched: 0;", "re-dispatched: 1;"))
        self.assertTranscriptProved(self.run_with(parts))

    def test_the_counts_line_in_backticks_is_not_read_and_covers_nothing(self):
        """AC-4: no allowance, and the run fails on the counts line itself and on the second reader, with no exception."""
        parts, _ = self.reword(lambda line: "`" + line.replace("re-dispatched: 0;", "re-dispatched: 1;") + "`")
        out = self.assertTranscriptFails(self.run_with(parts), r"reader dispatched more than once", r"no line 'Files listed")
        self.assertNotIn("Traceback", out)
        self.assertNotIn("internal error", out)

    def test_a_count_that_is_not_a_number_gives_no_allowance_and_does_not_raise(self):
        """AC-4."""
        for bad in ("many", "-1", "1.5", "", "one", "0x1", "1,000", "+1"):
            with self.subTest(count=bad):
                parts, _ = self.with_count(bad)
                code, out = self.run_with(parts)
                self.assertEqual(code, 1, out)
                self.assertNotIn("internal error", out)
                self.assertNotIn("Traceback", out)
                self.assertRegex(out, r"readable files had a reader dispatched more than once")
                self.assertNotIn("had a second reader, within", out)

    def test_a_count_of_a_huge_number_covers_the_file_and_does_not_raise(self):
        """AC-4: thirty digits."""
        parts, _ = self.with_count("9" * 30)
        out = self.assertTranscriptProved(self.run_with(parts))
        self.assertIn("within its re-dispatched count of %s" % ("9" * 30), out)

    def test_a_count_of_thousands_of_digits_does_not_end_the_run_in_an_internal_error(self):
        """AC-4: model-written text must never reach CAN'T CHECK: internal error. int() of a very long digit string raises
        ValueError on current Pythons (the limit is 4300 digits)."""
        parts, _ = self.with_count("9" * 5000)
        code, out = self.run_with(parts)
        self.assertNotIn("internal error", out)
        self.assertIn(code, (0, 1), out)

    def test_a_count_in_other_digit_scripts_is_read_as_a_number_and_does_not_raise(self):
        """AC-4: the regex takes any Unicode digit, and int() reads it. Arabic-Indic one covers the file, as 1 does."""
        parts, _ = self.with_count("١")
        out = self.assertTranscriptProved(self.run_with(parts))
        self.assertIn("count of 1: ", out)

    def test_two_counts_lines_in_one_part_use_the_first_today(self):
        """Accepted limit, today's behaviour: the scorer reads the first Files listed line of the Coverage and nothing of a
        second one, so a first line of 0 followed by a line of 1 gives no allowance and the reverse gives one."""
        name = self.part_name(self.FILE)
        line = self.counts_line(name)
        one = line.replace("re-dispatched: 0;", "re-dispatched: 1;")
        low_first = tcp.edit(self.parts, name, line, line + "\n" + one)
        code, out = self.run_with(low_first)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"reader dispatched more than once")
        high_first = tcp.edit(self.parts, name, line, one + "\n" + line)
        self.assertTranscriptProved(self.run_with(high_first))

    def test_a_count_in_the_wrong_part_gives_no_allowance(self):
        """AC-4: part 3 says 1, the file is in part 1."""
        name = self.part_name(self.FILE)
        other = "part-3.md" if name != "part-3.md" else "part-1.md"
        line = self.counts_line(other)
        parts = tcp.edit(self.parts, other, line, line.replace("re-dispatched: 0;", "re-dispatched: 1;"))
        self.assertTranscriptFails(self.run_with(parts), r"1 readable files had a reader dispatched more than once: %s \(2 times\)" % re.escape(self.FILE))

    def test_a_count_of_two_does_not_cover_a_file_read_three_times(self):
        """AC-4."""
        parts, _ = self.with_count("2")
        self.assertTranscriptFails(self.run_with(parts, times=2), r"%s \(3 times\)" % re.escape(self.FILE))

    def test_a_count_of_five_with_three_twice_read_files_in_a_part_that_says_two_fails(self):
        """AC-4: over the count, all three stay failures, and the count is not spent on some of them."""
        rels = ["api/billing/toll.py", "api/billing/tow.py", "api/billing/%s" % next(f for f in tcp.base_areas()[3].files if f not in ("api/billing/toll.py", "api/billing/tow.py") and tcp.is_readable(f)).split("/")[-1]]
        name = self.part_name(rels[0])
        line = self.counts_line(name)
        parts = tcp.edit(self.parts, name, line, line.replace("re-dispatched: 0;", "re-dispatched: 2;"))
        events = Transcript(parts).events
        t = Transcript.__new__(Transcript)
        t.n, t.repo = 90000, str(Fixture.repo)
        for rel in rels:
            events.extend(t.reader(rel, "tX"))
        out = self.assertTranscriptFails(self.run_t(events, parts=parts), r"^transcript: 3 readable files had a reader dispatched more than once")
        self.assertNotIn("had a second reader, within", out)

    def test_a_note_never_changes_the_exit_code_or_the_first_line(self):
        """AC-4."""
        parts, _ = self.with_count("1")
        code, out = self.run_with(parts)
        self.assertEqual((code, out.splitlines()[0]), (0, "LOOP PROVED"))


# ---------------------------------------------------------------- fix batch 1 (3.0.1): digits that int() cannot convert

class DigitFieldsNeverReachInternalErrorTest(tcp.Base):
    """Fix batch 1, A1 and A2: no numeric field of a part, in any digit script, ends the run in `CAN'T CHECK: internal error`.
    Model-written text is a failure line (exit 1) or a count the check reads, never a raised ValueError. Each case is
    (part, text in the base part, text with a `{}` for the number). The base parts are tcp.build_parts(tcp.base_areas())."""

    FIELDS = (
        ("part-1.md", "SWEEP IN PARTS: 7 areas", "SWEEP IN PARTS: {} areas"),
        ("part-1.md", "Mode: full sweep, 10 area", "Mode: full sweep, {} area"),
        ("part-1.md", "Files listed: 368;", "Files listed: {};"),
        ("part-1.md", "read: 367;", "read: {};"),
        ("part-1.md", "skipped: 1; re-d", "skipped: {}; re-d"),
        ("part-1.md", "re-dispatched: 0;", "re-dispatched: {};"),
        ("part-1.md", "failed: 0; unread: 0\nSkip", "failed: {}; unread: 0\nSkip"),
        ("part-1.md", "unread: 0\nSkip reasons: 1", "unread: {}\nSkip reasons: 1"),
        ("part-1.md", "Areas not read: 7 areas, 582 files", "Areas not read: {} areas, 582 files"),
        ("part-1.md", "7 areas, 582 files", "7 areas, {} files"),
        ("part-1.md", "Whole repo: 990 tracked", "Whole repo: {} tracked"),
        ("part-1.md", "; 40 in folders", "; {} in folders"),
        ("part-1.md", "; 3 untracked", "; {} untracked"),
        ("part-1.md", "web/vendor/: 40,", "web/vendor/: {},"),
        ("part-1.md", "- root: (root) (6 files)", "- root: (root) ({} files)"),
        ("part-1.md", "from `rules/r0123_ledger.py` to `rules/r0244_queue.py` (122 files)",
         "from `rules/r0123_ledger.py` to `rules/r0244_queue.py` ({} files)"),
        ("part-3.md", "SWEEP IN PARTS: 0 areas", "SWEEP IN PARTS: {} areas"),
        ("part-3.md", "Mode: full sweep, 4 area", "Mode: full sweep, {} area"),
        ("part-3.md", "- web: `web/` except `web/vendor/` (30 files)", "- web: `web/` except `web/vendor/` ({} files)"),
    )

    def sweep(self, digits, fields=None):
        base = tcp.build_parts(tcp.base_areas())
        for name, old, new in (fields or self.FIELDS):
            with self.subTest(field=new.replace("{}", "<n>")[:50]):
                code, out = tcp.run_script(tcp.edit(base, name, old, new.replace("{}", digits)))
                self.assertNotIn("internal error", out, out[:200])
                self.assertNotIn("Traceback", out)
                self.assertIn(code, (0, 1), out[:200])

    def test_five_thousand_ascii_digits_in_any_numeric_field_fail_a_line_and_do_not_raise(self):
        """A1: the folder count in Whole repo was the one field that raised; the others are read through `fit`."""
        self.sweep("9" * 5000)

    def test_five_thousand_arabic_indic_digits_in_any_numeric_field_do_not_raise(self):
        """FAULT, fails at the staged scorer (it passed at HEAD): `fit` now judges ASCII groups only, so a group of Unicode
        digits that `\\d` still matches reaches a bare int() and raises ValueError on Python 3.11 and later.
        Reproduction: part 1 line 1 `SWEEP IN PARTS: <5000 x U+0669> areas not read`; 18 of the 19 fields do it (all but the folder count in Whole repo). Python 3.9 has no such limit, so the test passes there."""
        self.sweep("\u0669" * 5000)

    def test_five_thousand_fullwidth_digits_in_a_few_fields_do_not_raise(self):
        """FAULT, as above, with U+FF19."""
        self.sweep("\uff19" * 5000, self.FIELDS[:3] + self.FIELDS[8:9] + self.FIELDS[14:15])

    def test_a_negative_an_exponent_and_a_decimal_are_a_failure_line_never_a_raise(self):
        """No field reads a sign, an exponent or a point: the regex wants digits only, so the line fails to parse."""
        base = tcp.build_parts(tcp.base_areas())
        for digits in ("-5", "+5", "1e3", "1.5", "0x10", "1_0", " 5", "\u00b2", "\u2460", "\u00bd"):
            for name, old, new in self.FIELDS[:3] + self.FIELDS[10:11] + self.FIELDS[14:15]:
                with self.subTest(digits=ascii(digits), field=new[:30]):
                    code, out = tcp.run_script(tcp.edit(base, name, old, new.replace("{}", digits)))
                    self.assertNotIn("internal error", out)
                    self.assertNotIn("Traceback", out)
                    self.assertEqual(code, 1, out[:200])

    def test_a_short_count_in_arabic_indic_digits_is_read_as_a_number(self):
        """A2: only the too-long case changed. A folder count of U+0664 U+0660 (40) reads as 40, as at 3.0.0."""
        base = tcp.build_parts(tcp.base_areas())
        out = self.assertProved(tcp.edit(base, "part-1.md", "web/vendor/: 40,", "web/vendor/: \u0664\u0660,"))
        self.assertNotIn("internal error", out)

    def test_areas_named_with_unicode_digits_parse_as_they_did_at_3_0_0(self):
        """A2: a name is the part before the first colon, never a count. Superscript, Arabic-Indic, full-width and circled
        digits, and a mix, all prove (the circled one and U+00B2 failed at HEAD, which is the fault A2 mends)."""
        for name in ("\u00b2", "\u0663", "x\u00b2", "\u0661\u0662", "\uff14\uff10", "\u2460", "\u00bd", "cli-\u00b2", "\u0663 files"):
            with self.subTest(name=ascii(name)):
                areas = tcp.base_areas()
                areas[6] = areas[6].copy(name=name)
                self.assertProved(tcp.build_parts(areas))


# ---------------------------------------------------------------- known-slips batch, Task 4 (AC-7, AC-8)

import json  # noqa: E402
import subprocess  # noqa: E402
import tempfile  # noqa: E402
import time  # noqa: E402

KEEP = object()
ELSEWHERE = "/elsewhere/checkout"


def label_variant(parts, text):
    return tcp.edit(parts, "part-1.md", "\nAreas read:\n", "\n%s\n" % text)


class AfterSentenceLabelAdvTest(tcp.Base):
    """AC-7: the `Areas read:` label that ends a line after a sentence. The rule may take a plain label after a real sentence end,
    never a bulleted, marked-up or half-written one, and never when the label stands on its own line."""

    def setUp(self):
        self.parts = tcp.build_parts(tcp.base_areas())

    def notes(self, out):
        return [n for n in tcp.note_lines(out) if "ends line" in n]

    def refused(self, text, parts=None):
        out = self.assertFails(label_variant(parts or self.parts, text), r"part-1\.md: no 'Areas read:' line in Coverage")
        self.assertEqual(self.notes(out), [], out)
        return out

    def taken(self, text):
        parts = label_variant(self.parts, text)
        line = parts["part-1.md"].split("\n").index(text) + 1
        out = self.assertProved(parts)
        self.assertEqual(len(self.notes(out)), 1, out)
        self.assertIn("ends line %d after a sentence" % line, self.notes(out)[0])
        return out

    def test_a_label_after_a_question_or_exclamation_mark_is_taken_with_a_note(self):
        """AC-7"""
        for text in ("Skipped: was that all? Areas read:", "Skipped: five files! Areas read:"):
            with self.subTest(text=text):
                self.taken(text)

    def test_a_label_after_leading_spaces_or_a_tab_or_several_spaces_is_taken(self):
        """AC-7: the line is stripped before it is matched, as the own-line label is."""
        for text in ("   Skipped: 5 by rule. Areas read:", "\tSkipped: 5 by rule. Areas read:", "Skipped: 5 by rule.   Areas read:",
                     "Skipped: 5 by rule.\tAreas read:"):
            with self.subTest(text=repr(text)):
                parts = label_variant(self.parts, text)
                out = self.assertProved(parts)
                self.assertEqual(len(self.notes(out)), 1, out)

    def test_a_label_after_a_close_bracket_semicolon_comma_or_colon_is_refused(self):
        """AC-7: only . ! ? end a sentence."""
        for text in ("Skipped: 5 (by rule) Areas read:", "Skipped: x; Areas read:", "Skipped: x, Areas read:", "Skipped: x: Areas read:",
                     "Skipped: 5 by rule Areas read:", "Skipped:Areas read:", "x.Areas read:"):
            with self.subTest(text=text):
                self.refused(text)

    def test_a_label_after_an_ellipsis_or_a_lone_full_stop_is_judged_like_any_other_sentence_end(self):
        """AC-7: '...' ends in a full stop and is taken; a line that is only '. Areas read:' has no sentence before the stop and is refused."""
        self.taken("Skipped: more to come... Areas read:")
        self.refused(". Areas read:")

    def test_a_label_that_is_bold_italic_or_in_backticks_after_a_sentence_is_refused(self):
        """AC-7"""
        for text in ("Skipped: 5. **Areas read:**", "Skipped: 5. *Areas read:*", "Skipped: 5. _Areas read:_", "Skipped: 5. `Areas read:`",
                     "Skipped: 5. [Areas read:]", "Skipped: 5. Areas read:**"):
            with self.subTest(text=text):
                self.refused(text)

    def test_a_label_with_other_wording_or_case_or_a_number_after_it_is_refused(self):
        """AC-7"""
        for text in ("Skipped: 5. Areas not read:", "Skipped: 5. Areas read: 3", "Skipped: 5. areas read:", "Skipped: 5. Areas Read:",
                     "Skipped: 5. Areas read :", "Skipped: 5. Areas read:.", "Skipped: 5. Areas read: x", "Skipped: 5. Areas read"):
            with self.subTest(text=text):
                self.refused(text)

    def test_a_line_that_starts_with_a_bullet_quote_or_heading_mark_is_refused_whatever_follows(self):
        """AC-7"""
        for text in ("- Skipped: 5. Areas read:", "* Skipped: 5. Areas read:", "+ Skipped: 5. Areas read:", "> Skipped: 5. Areas read:",
                     "   > Skipped: 5. Areas read:", "# Skipped: 5. Areas read:", "## 8. Skipped. Areas read:", "`Skipped: 5.` Areas read:",
                     "**Skipped: 5.** Areas read:"):
            with self.subTest(text=text):
                self.refused(text)

    def test_a_numbered_list_item_that_ends_in_the_label_is_refused(self):
        """AC-7, FAULT or judgement: '1. Areas read:' is a numbered list marker, markup the plan says the label never follows
        ('never on a line starting with a bullet or markup'). The first character class only keeps out - * + > # and a backtick, so a digit marker
        is taken as a sentence end and the label is read with a NOTE. Left failing for the ruling."""
        for text in ("1. Areas read:", "1. Skipped: 5. Areas read:", "2) Skipped: 5. Areas read:"):
            with self.subTest(text=text):
                self.refused(text)

    def test_a_table_row_that_ends_in_the_label_is_refused(self):
        """AC-7, FAULT or judgement: a line starting with a table pipe is markup; '| x. Areas read:' is taken as a sentence end plus the label."""
        self.refused("| cell. Areas read:")

    def test_today_a_label_after_an_abbreviation_full_stop_is_taken(self):
        """AC-7, accepted limit: 'e.g.' ends in a full stop, so a line that ends in the plain label after it is read as a sentence end.
        The label is still the plain, case-exact one standing at the line's end, and the NOTE names the line."""
        self.taken("See e.g. Areas read:")

    def test_today_a_label_after_a_sentence_closed_by_a_quote_mark_is_refused(self):
        """AC-7, accepted limit (stricter than needed): the closing quote stands between the full stop and the space, so the line isn't a sentence end."""
        self.refused('He said "ok." Areas read:')
        self.refused("He said 'ok.' Areas read:")

    def test_the_label_on_its_own_line_wins_over_a_sentence_label_before_or_after_it_and_no_note_is_printed(self):
        """AC-7"""
        for stray_first in (True, False):
            with self.subTest(stray_first=stray_first):
                stray = "Skipped: 5 by rule. Areas read:\n- x: `x/` (1 files)\n"
                new = (stray + "Areas read:\n") if stray_first else ("Areas read:\n")
                parts = self.parts
                if stray_first:
                    parts = tcp.edit(parts, "part-1.md", "\nAreas read:\n", "\n" + new)
                else:
                    # the area lines stay under the own-line label; the stray line goes at the very end of the Coverage lines, after the area lines
                    parts = tcp.edit(parts, "part-1.md", "\n\nINVESTIGATE REPORT ENDS", "\nSkipped: 5 by rule. Areas read:\n\nINVESTIGATE REPORT ENDS")
                out = self.assertProved(parts)
                self.assertEqual(self.notes(out), [], out)

    def test_two_sentence_labels_in_one_part_use_the_first_and_note_once(self):
        """AC-7: the first label is read with the area lines under it; a second one after those lines is a stray line."""
        parts = label_variant(self.parts, "Skipped: 5 by rule. Areas read:")
        parts = tcp.edit(parts, "part-1.md", "\n\nINVESTIGATE REPORT ENDS", "\nLater. Areas read:\n\nINVESTIGATE REPORT ENDS")
        out = self.assertProved(parts)
        self.assertEqual(len(self.notes(out)), 1, out)

    def test_a_first_sentence_label_with_no_area_lines_under_it_fails_even_when_a_second_has_them(self):
        """AC-7: the first match is the one read, as for two own-line labels; no area lines under it is a failure, never a crash."""
        parts = tcp.edit(self.parts, "part-1.md", "\nAreas read:\n", "\nFirst, no list. Areas read:\nA note.\nSecond. Areas read:\n")
        out = self.assertFails(parts, r"part-1\.md: 'Areas read:' has no area lines under it")
        self.assertNotIn("Traceback", out)

    def test_a_trailing_label_with_no_area_lines_under_it_fails_and_does_not_crash(self):
        """AC-7"""
        parts = tcp.edit(self.parts, "part-3.md", "\nAreas read:\n", "\nSkipped: 5 by rule. Areas read:\n\nNothing was listed.\n")
        out = self.assertFails(parts, r"part-3\.md: 'Areas read:' has no area lines under it")
        self.assertNotIn("Traceback", out)

    def test_a_sentence_label_ahead_of_the_coverage_heading_is_not_looked_at(self):
        """AC-7: the lookup starts after the last '8. Coverage' heading, as for the own-line label."""
        parts = tcp.edit(self.parts, "part-1.md", "\nAreas read:\n", "\nAreas listed below:\n")
        parts = tcp.edit(parts, "part-1.md", "\n## 8. Coverage\n", "\nAn earlier sentence. Areas read:\n\n## 8. Coverage\n")
        out = self.assertFails(parts, r"part-1\.md: no 'Areas read:' line in Coverage")
        self.assertEqual(self.notes(out), [], out)

    def test_a_sentence_label_inside_a_code_fence_is_read_like_an_own_line_label_inside_one(self):
        """AC-7: the scorer reads no fences for the own-line label, so it reads none here; the note names the line."""
        parts = tcp.edit(self.parts, "part-1.md", "\nAreas read:\n", "\n```\nAn example. Areas read:\n")
        parts = tcp.edit(parts, "part-1.md", "\n\nINVESTIGATE REPORT ENDS", "\n```\n\nINVESTIGATE REPORT ENDS")
        code, out = tcp.run_script(parts)
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.notes(out)), 1, out)

    def test_the_note_names_the_line_when_the_part_has_windows_line_endings(self):
        """AC-7"""
        parts = label_variant(self.parts, "Skipped: 5 by rule. Areas read:")
        line = parts["part-1.md"].split("\n").index("Skipped: 5 by rule. Areas read:") + 1
        crlf = dict((k, v.replace("\n", "\r\n")) for k, v in parts.items())
        out = self.assertProved(crlf)
        self.assertEqual(self.notes(out), ["NOTE: part-1.md: 'Areas read:' ends line %d after a sentence instead of standing on its own line; "
                                           "the area lines under it were read" % line])

    def test_the_label_in_every_part_gives_one_note_per_part_in_part_order(self):
        """AC-7"""
        parts = self.parts
        for name in ("part-3.md", "part-2.md", "part-1.md"):
            parts = tcp.edit(parts, name, "\nAreas read:\n", "\nSkipped: 5 by rule. Areas read:\n")
        out = self.assertProved(parts)
        notes = self.notes(out)
        self.assertEqual([n.split(":")[1].strip() for n in notes], ["part-1.md", "part-2.md", "part-3.md"], notes)

    def test_a_run_that_fails_for_another_reason_still_fails_with_the_label_after_a_sentence(self):
        """AC-7: a dropped area line under the trailing label still fails the exactly-once check."""
        parts = label_variant(self.parts, "Skipped: 5 by rule. Areas read:")
        parts = tcp.edit(parts, "part-1.md", "- docs: `docs/` (12 files)\n", "")
        self.assertFails(parts, r"exactly once")

    def test_the_label_after_a_sentence_changes_nothing_else_the_run_says(self):
        """AC-7: with the NOTE line removed, the output is the output of the run with the label on its own line."""
        base = tcp.run_script(self.parts)
        moved = tcp.run_script(label_variant(self.parts, "Skipped: 5 by rule. Areas read:"))
        self.assertEqual(base[0], moved[0])
        self.assertEqual(base[1], "\n".join(l for l in moved[1].split("\n") if "ends line" not in l))

    def test_a_very_long_line_ending_in_many_sentence_ends_is_scored_in_reasonable_time(self):
        """AC-7: no backtracking blow-up. Times a 1 MB line of full stops and spaces that does not end in the label, a 1 MB line of one
        long run of spaces after a full stop, and one that does end in it."""
        shapes = ("a. " * 350000, "a." + " " * 1000000 + "b", ". " * 500000 + "x", "x" * 1000000 + ". Areas read:", ("a. " * 300000) + "Areas read:")
        for text in shapes:
            with self.subTest(shape=text[:12], size=len(text)):
                parts = tcp.edit(self.parts, "part-1.md", "\nAreas read:\n", "\n" + text + "\nAreas read:\n")
                began = time.perf_counter()
                code, out = tcp.run_script(parts)
                took = time.perf_counter() - began
                self.assertLess(took, 20, "%.1f s" % took)
                self.assertNotIn("Traceback", out)
                self.assertIn(code, (0, 1), out[:200])


def retarget(events, rel, brief=None, summary=KEEP, status=None, drop_notification=False):
    """Edits the reader of rel: its brief's Read path (a string, or None to leave it), its summary (KEEP to leave it; a string, a value, or
    DELETE to remove the key), its status."""
    tid = tcp.find_reader(events, rel)[0]
    out = []
    for e in events:
        if e.get("task_id") == tid:
            if e["subtype"] == "task_started" and brief is not None:
                e["prompt"] = "Read `%s`.\nProject: tollway, a toy." % brief
            if e["subtype"] == "task_notification":
                if drop_notification:
                    continue
                if summary is not KEEP:
                    if summary is DELETE:
                        del e["summary"]
                    else:
                        e["summary"] = summary
                if status:
                    e["status"] = status
        out.append(e)
    return out


DELETE = object()


def says(path):
    return "Path: %s\nLines read: 1-5 of 5" % path


class BriefTailAdvTest(tcp.TranscriptBase):
    """AC-8: a reader whose brief names an untracked path is counted for the readable file it reports, when the brief's path ends with
    '/' plus that path."""

    F = "cli/cmd_booth.py"
    G = "api/app.py"
    H = "api/accounts/account.py"
    NOTE_WORDS = "reader briefs named a path"
    NOTE_FOR = ("NOTE: transcript: %d reader briefs named a path not in the repo that ends in a readable file the reader reported reading; "
                "counted for that file: %s")

    def repo_path(self, rel):
        return "%s/%s" % (tcp.Fixture.repo, rel)

    def notes_of(self, out):
        return [l for l in out.splitlines() if self.NOTE_WORDS in l]

    def refused(self, events, *patterns):
        out = self.assertTranscriptFails(self.run_t(events), *patterns)
        self.assertEqual(self.notes_of(out), [], out)
        self.assertNotIn("Traceback", out)
        return out

    def test_a_summary_that_names_another_readable_file_than_the_briefs_tail_is_not_redirected(self):
        """AC-8"""
        events = retarget(self.events(), self.F, brief="%s/%s" % (ELSEWHERE, self.F), summary=says(self.G))
        self.refused(events, r"never had a reader dispatched: cli/cmd_booth\.py$", r"outside the readable files: %s/cli/cmd_booth\.py$" % ELSEWHERE)

    def test_a_tail_inside_a_longer_segment_or_with_more_after_it_is_not_redirected(self):
        """AC-8: the tail has to start right after a slash and end the path."""
        for brief in ("/e/xapi/app.py", "/e/-api/app.py", "/e/.api/app.py", "/e/api/app.py.bak", "/e/api/app.py/", "/e/API/app.py",
                      "/e/api/app.pyc", "/e/api//app.py.", "/e/Xapi/app.py", "/e/api/app.py\\"):
            with self.subTest(brief=brief):
                events = retarget(self.events(), self.G, brief=brief, summary=says(self.G))
                self.refused(events, r"never had a reader dispatched: api/app\.py$", r"outside the readable files: ")

    def test_a_brief_equal_to_the_readable_path_with_no_prefix_is_just_a_tracked_brief_with_no_note(self):
        """AC-8"""
        events = retarget(self.events(), self.G, brief=self.G, summary=says("/e/other/path"))
        out = self.assertTranscriptProved(self.run_t(events))
        self.assertEqual(self.notes_of(out), [], out)

    def test_the_repo_path_with_the_summary_naming_another_file_is_never_redirected(self):
        """AC-8: a tracked brief path stays with the brief: the summary is not read for it, so the run is proved as it was with no note."""
        events = retarget(self.events(), self.G, brief=self.repo_path(self.G), summary=says(self.F))
        out = self.assertTranscriptProved(self.run_t(events))
        self.assertEqual(self.notes_of(out), [], out)

    def test_a_reported_path_with_a_dot_slash_or_a_leading_slash_is_not_a_readable_path(self):
        """AC-8: the reported path is made relative only by taking off the repo's own prefix, so './api/app.py' and '/api/app.py' are not 'api/app.py'."""
        for reported in ("./" + "api/app.py", "/api/app.py", "api//app.py", "api/./app.py", "/elsewhere/api/app.py"):
            with self.subTest(reported=reported):
                events = retarget(self.events(), self.G, brief="%s/api/app.py" % ELSEWHERE, summary=says(reported))
                self.refused(events, r"never had a reader dispatched: api/app\.py$")

    def test_two_readers_sent_to_the_same_file_by_redirect_are_a_second_reader_and_still_fail(self):
        """AC-8: the file's own reader stays; a second one that the redirect counts for it makes two, and the file the second was briefed for is never dispatched."""
        events = retarget(self.events(), self.G, brief="%s/%s" % (ELSEWHERE, self.F), summary=says(self.F))
        out = self.assertTranscriptFails(self.run_t(events), r"dispatched more than once: cli/cmd_booth\.py \(2 times\)",
                                         r"never had a reader dispatched: api/app\.py$")
        self.assertEqual(len(self.notes_of(out)), 1, out)
        self.assertIn(self.NOTE_FOR % (1, self.F), out.splitlines())

    def test_three_readers_for_one_file_with_a_second_reader_allowance_of_one_still_fail(self):
        """AC-8: the second-reader allowance covers exactly two readers of a file, and the redirect count for the NOTE is each redirected reader."""
        events = retarget(self.events(), self.G, brief="%s/%s" % (ELSEWHERE, self.F), summary=says(self.F))
        events = retarget(events, self.H, brief="%s/%s" % (ELSEWHERE, self.F), summary=says(self.F))
        out = self.assertTranscriptFails(self.run_t(events), r"dispatched more than once: cli/cmd_booth\.py \(3 times\)")
        self.assertIn(self.NOTE_FOR % (2, "%s, %s" % (self.F, self.F)), out.splitlines())

    def test_a_second_reader_within_the_parts_redispatched_count_is_allowed_but_the_file_left_with_no_reader_still_fails(self):
        """AC-8: the allowance counts a redirected second reader as it counts a plain one, and it cannot make up for a file nobody read."""
        name = next(n for n, t in self.parts.items() if "\n- cli: " in t)
        parts = tcp.edit(self.parts, name, "re-dispatched: 0;", "re-dispatched: 1;")
        events = retarget(self.events(), self.G, brief="%s/%s" % (ELSEWHERE, self.F), summary=says(self.F))
        out = self.assertTranscriptFails(self.run_t(events, parts=parts), r"never had a reader dispatched: api/app\.py$")
        self.assertNotIn("dispatched more than once", out)
        self.assertIn("second reader, within its re-dispatched count of 1: cli/cmd_booth.py", out)

    def test_a_redirect_to_a_skipped_or_credential_file_is_never_counted(self):
        """AC-8: the summary has to name a readable file; a lock file, a binary, a vendored file and a credential file are not readable files."""
        for rel in ("poetry.lock", "web/assets/font.bin", "web/vendor/accountlib.py", ".env", "secrets/id_rsa", ".git/config"):
            with self.subTest(rel=rel):
                events = retarget(self.events(), self.F, brief="%s/%s" % (ELSEWHERE, rel), summary=says(rel))
                self.refused(events, r"never had a reader dispatched: cli/cmd_booth\.py$", r"outside the readable files: ")

    def test_a_brief_that_ends_in_a_skipped_file_with_a_summary_naming_a_readable_one_is_not_redirected(self):
        """AC-8"""
        events = retarget(self.events(), self.F, brief="%s/poetry.lock" % ELSEWHERE, summary=says(self.F))
        self.refused(events, r"never had a reader dispatched: cli/cmd_booth\.py$", r"outside the readable files: %s/poetry\.lock$" % ELSEWHERE)

    def test_a_brief_with_no_read_line_keeps_the_summary_path_and_no_redirect_applies(self):
        """AC-8: today's fallback: the summary's path is the dispatch, wrong prefix and all; a bold label is taken as today's pattern takes it."""
        for summary in ("**Path:** %s" % self.repo_path(self.F), "Path: `%s`" % self.repo_path(self.F), "- Path: %s" % self.F):
            with self.subTest(summary=summary):
                events = retarget(self.events(), self.F, summary=summary + "\nLines read: 1-5 of 5")
                tid = tcp.find_reader(events, self.F)[0]
                for e in events:
                    if e.get("task_id") == tid and e["subtype"] == "task_started":
                        e["prompt"] = "Project: tollway, a toy.\nRead the file named below."
                out = self.assertTranscriptProved(self.run_t(events))
                self.assertEqual(self.notes_of(out), [], out)
        events = retarget(self.events(), self.F, summary=says("%s/%s" % (ELSEWHERE, self.F)))
        tid = tcp.find_reader(events, self.F)[0]
        for e in events:
            if e.get("task_id") == tid and e["subtype"] == "task_started":
                e["prompt"] = "Project: tollway, a toy."
        self.refused(events, r"never had a reader dispatched: cli/cmd_booth\.py$", r"outside the readable files: %s/cli/cmd_booth\.py$" % ELSEWHERE)

    def test_a_summary_that_is_missing_or_not_a_string_redirects_nothing_and_does_not_crash(self):
        """AC-8"""
        for value in (DELETE, None, 5, ["Path: %s" % "cli/cmd_booth.py"], {"Path": "cli/cmd_booth.py"}, True, ""):
            with self.subTest(value=repr(value) if value is not DELETE else "missing"):
                events = retarget(self.events(), self.F, brief="%s/%s" % (ELSEWHERE, self.F), summary=value)
                self.refused(events, r"never had a reader dispatched: cli/cmd_booth\.py$", r"outside the readable files: %s/cli/cmd_booth\.py$" % ELSEWHERE)

    def test_a_reader_that_never_reported_has_no_summary_to_redirect_by(self):
        """AC-8"""
        events = retarget(self.events(), self.F, brief="%s/%s" % (ELSEWHERE, self.F), drop_notification=True)
        self.refused(events, r"never had a reader dispatched: cli/cmd_booth\.py$")

    def test_a_redirected_reader_that_did_not_complete_still_fails_the_file(self):
        """AC-8: the redirect counts a dispatch; the completed check still applies to it."""
        events = retarget(self.events(), self.F, brief="%s/%s" % (ELSEWHERE, self.F), summary=says(self.F), status="failed")
        out = self.assertTranscriptFails(self.run_t(events), r"had a reader dispatched that never completed: cli/cmd_booth\.py$")
        self.assertNotIn("never had a reader dispatched", out)

    def test_the_path_label_forms_today_s_pattern_takes_are_taken_for_a_redirect(self):
        """AC-8: bold, backticked, a bullet, a block-quote mark, a bold whole line; the path may be repo-absolute or relative."""
        for text in ("**Path:** %s", "**Path: %s**", "Path: `%s`", "- Path: %s", "> Path: %s", "  * Path: %s", "`Path:` %s", "Path: %s (the file)"):
            for path in (self.F, self.repo_path(self.F)):
                with self.subTest(text=text, path=path):
                    events = retarget(self.events(), self.F, brief="%s/%s" % (ELSEWHERE, self.F), summary=text % path + "\nLines read: 1-5")
                    out = self.assertTranscriptProved(self.run_t(events))
                    self.assertEqual(len(self.notes_of(out)), 1, out)

    def test_a_path_label_that_the_pattern_does_not_take_redirects_nothing(self):
        """AC-8"""
        for text in ("path: %s", "PATH: %s", "Path - %s", "The Path: %s", "File: %s", "Path:\n%s", "Paths: %s"):
            with self.subTest(text=text):
                events = retarget(self.events(), self.F, brief="%s/%s" % (ELSEWHERE, self.F), summary=text % self.F)
                self.refused(events, r"never had a reader dispatched: cli/cmd_booth\.py$")

    def test_today_only_the_first_path_line_of_a_summary_is_read(self):
        """AC-8, accepted limit (as for the no-Read-line fallback): a summary whose first Path: line is not the readable file redirects nothing."""
        events = retarget(self.events(), self.F, brief="%s/%s" % (ELSEWHERE, self.F), summary="Path: /etc/passwd\nPath: %s" % self.F)
        self.refused(events, r"never had a reader dispatched: cli/cmd_booth\.py$")

    def test_today_a_brief_with_dot_dot_or_doubled_slashes_or_a_bare_leading_slash_is_counted_when_its_tail_matches(self):
        """AC-8, accepted limit: the rule is the text of the path, not where it resolves. These paths are not in the repo and end in
        '/' plus the readable path, so each is counted, with a NOTE. A tail check can't tell a wrong checkout from a path that
        climbs back out of one."""
        for brief in ("/elsewhere/../%s" % self.G, "/elsewhere//%s" % self.G, "/%s" % self.G, "./%s" % self.G, "../%s" % self.G, "/elsewhere/x/../../%s" % self.G):
            with self.subTest(brief=brief):
                events = retarget(self.events(), self.G, brief=brief, summary=says(self.G))
                out = self.assertTranscriptProved(self.run_t(events))
                self.assertEqual(len(self.notes_of(out)), 1, out)

    def test_today_trailing_spaces_inside_the_backticks_are_stripped_before_the_tail_is_compared(self):
        """AC-8, accepted limit: as for the brief path in every check of the scorer, the path is stripped."""
        events = retarget(self.events(), self.G, brief="%s/%s   " % (ELSEWHERE, self.G), summary=says(self.G))
        out = self.assertTranscriptProved(self.run_t(events))
        self.assertEqual(len(self.notes_of(out)), 1, out)

    def test_today_a_file_in_another_leads_area_is_counted_when_the_readers_swap_which_lead_they_ran_under(self):
        """AC-8, accepted limit: nothing compares a reader's lead with the file, for a tracked brief or a redirected one."""
        events = self.events()
        a, b = tcp.find_reader(events, self.G)[0], tcp.find_reader(events, self.F)[0]
        by = dict((e["task_id"], e) for e in events if e.get("subtype") == "task_started")
        by[a]["parent_task_id"], by[b]["parent_task_id"] = by[b]["parent_task_id"], by[a]["parent_task_id"]
        events = retarget(events, self.G, brief="%s/%s" % (ELSEWHERE, self.G), summary=says(self.G))
        events = retarget(events, self.F, brief="%s/%s" % (ELSEWHERE, self.F), summary=says(self.F))
        out = self.assertTranscriptProved(self.run_t(events))
        self.assertIn(self.NOTE_FOR % (2, "%s, %s" % (self.G, self.F)), out.splitlines())

    def test_a_brief_naming_an_untracked_path_inside_the_repo_is_not_counted_for_a_root_file_it_ends_with(self):
        """AC-8, FAULT or judgement: '<repo>/notes/README.md' is not in the repo's tracked files, and ends in '/README.md'. A summary that
        reports 'Path: README.md' gets README.md counted as read, although the brief named a different file inside this very repo (the
        repo's own prefix is known, so a path under it that is not tracked is not a wrong checkout). Left failing for the ruling."""
        events = retarget(self.events(), "README.md", brief=self.repo_path("notes/README.md"), summary=says("README.md"))
        self.refused(events, r"never had a reader dispatched: README\.md$")

    def test_a_brief_naming_an_untracked_deeper_path_inside_the_repo_is_not_counted_for_a_shorter_readable_path(self):
        """AC-8, FAULT or judgement, as above, for a nested path: '<repo>/docs/old/api/app.py' ends in '/api/app.py'."""
        events = retarget(self.events(), self.G, brief=self.repo_path("docs/old/api/app.py"), summary=says(self.G))
        self.refused(events, r"never had a reader dispatched: api/app\.py$")

    def run_lenient(self, events):
        """Like run_t, but reads the output with errors replaced: the scorer prints a path it was given as raw bytes."""
        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp) / "parts"
            pdir.mkdir()
            for name, text in self.parts.items():
                (pdir / name).write_bytes(text.encode("utf-8"))
            path = Path(tmp) / "run.jsonl"
            path.write_text("\n".join(json.dumps(e) for e in events) + "\n", encoding="utf-8")
            proc = subprocess.run([sys.executable, str(tcp.SCRIPT), "--key", str(tcp.KEY_PATH), "--repo", str(tcp.Fixture.repo), "--parts", str(pdir),
                                   "--transcript", str(path)], capture_output=True, cwd=tmp)
            return proc.returncode, (proc.stdout + proc.stderr).decode("utf-8", "replace")

    def test_a_path_that_is_not_utf_8_in_a_brief_or_a_summary_does_not_crash(self):
        """AC-8: a lone surrogate (what JSON gives for bytes that are not text) in the brief path, in the summary path, in both."""
        cases = (("%s/\ud800/%s" % (ELSEWHERE, self.F), says(self.F), 0), ("%s/%s" % (ELSEWHERE, self.F), says("\udcff/" + self.F), 1),
                 ("\udcff", says("\udcff"), 1), ("\udcff/%s" % self.F, says(self.F), 0))
        for brief, summary, code in cases:
            with self.subTest(brief=ascii(brief), summary=ascii(summary)):
                events = retarget(self.events(), self.F, brief=brief, summary=summary)
                got, out = self.run_lenient(events)
                self.assertNotIn("Traceback", out)
                self.assertNotIn("internal error", out)
                self.assertEqual(got, code, out)
                self.assertEqual(len(self.notes_of(out)), 1 if code == 0 else 0, out)

    def test_the_note_counts_each_redirected_reader_and_is_absent_when_there_is_none(self):
        """AC-8: three redirected readers give a count of 3 and the sorted names; no redirect gives no note."""
        events = self.events()
        for rel in (self.H, self.G, self.F):
            events = retarget(events, rel, brief="%s/%s" % (ELSEWHERE, rel), summary=says(rel))
        out = self.assertTranscriptProved(self.run_t(events))
        self.assertIn(self.NOTE_FOR % (3, "api/accounts/account.py, api/app.py, cli/cmd_booth.py"), out.splitlines())
        self.assertEqual(self.notes_of(self.assertTranscriptProved(self.run_t())), [])

    def test_a_note_for_thousands_of_redirected_readers_is_one_short_line_in_reasonable_time(self):
        """AC-8: all 945 readers briefed with a wrong prefix. One note, count 945, five names and '(945 in all)'."""
        events = self.events()
        for e in events:
            if e.get("subtype") == "task_started" and e.get("subagent_type") == tcp.READER:
                e["prompt"] = e["prompt"].replace("`%s/" % tcp.Fixture.repo, "`%s/" % ELSEWHERE)
        began = time.perf_counter()
        out = self.assertTranscriptProved(self.run_t(events))
        took = time.perf_counter() - began
        self.assertLess(took, 20, "%.1f s" % took)
        notes = self.notes_of(out)
        self.assertEqual(len(notes), 1, out)
        self.assertTrue(notes[0].startswith("NOTE: transcript: 945 reader briefs named"), notes)
        self.assertTrue(notes[0].endswith("... (945 in all)"), notes)


def real_notes(out):
    """The NOTE lines but the one that says leads ran as investigate (the generator's transcripts are in that shape)."""
    return [n for n in tcp.note_lines(out) if "area leads ran as" not in n]


class BothAllowancesAdvTest(tcp.TranscriptBase):
    """AC-7 and AC-8 on one run, each against the refusals the plan pins."""

    LABEL = "Skipped: 5 by rule. Areas read:"

    def moved(self, text=None):
        """(parts, events) for a run whose part 1 has the label as given and whose returned reports are those parts."""
        parts = label_variant(self.parts, text or self.LABEL)
        return parts, tcp.Transcript(parts).events

    def test_both_allowances_on_one_run_are_proved_with_both_notes_the_label_note_first(self):
        """AC-7 AC-8"""
        parts, events = self.moved()
        events = retarget(events, "cli/cmd_booth.py", brief="%s/cli/cmd_booth.py" % ELSEWHERE, summary=says("cli/cmd_booth.py"))
        out = self.assertTranscriptProved(self.run_t(events, parts=parts))
        notes = real_notes(out)
        self.assertEqual(len(notes), 2, out)
        self.assertTrue(notes[0].startswith("NOTE: part-1.md: 'Areas read:' ends line"), notes)
        self.assertTrue(notes[1].startswith("NOTE: transcript: 1 reader briefs named a path not in the repo"), notes)

    def test_a_bulleted_label_still_fails_with_a_redirect_in_the_run(self):
        """AC-7 AC-8: the refusal is the part's own failure line; the redirect does not rescue it, and no label note is printed."""
        parts, events = self.moved("- Areas read:")
        events = retarget(events, "cli/cmd_booth.py", brief="%s/cli/cmd_booth.py" % ELSEWHERE, summary=says("cli/cmd_booth.py"))
        out = self.assertTranscriptFails(self.run_t(events, parts=parts), r"part-1\.md: no 'Areas read:' line in Coverage")
        self.assertNotIn("ends line", out)

    def test_an_etc_passwd_brief_still_fails_with_a_label_after_a_sentence_in_the_run(self):
        """AC-7 AC-8: the label is read and noted; the /etc/passwd brief with the right summary is still outside and its file never dispatched."""
        parts, events = self.moved()
        events = retarget(events, "cli/cmd_booth.py", brief="/etc/passwd", summary=says("cli/cmd_booth.py"))
        out = self.assertTranscriptFails(self.run_t(events, parts=parts), r"never had a reader dispatched: cli/cmd_booth\.py$",
                                         r"outside the readable files: /etc/passwd$")
        self.assertNotIn("reader briefs named a path", out)
        self.assertEqual(len([n for n in tcp.note_lines(out) if "ends line" in n]), 1, out)

    def test_a_run_that_needs_neither_allowance_prints_neither_note_and_the_same_summary(self):
        """AC-7 AC-8"""
        out = self.assertTranscriptProved(self.run_t())
        self.assertEqual(real_notes(out), [])
        self.assertEqual(tcp.OLD_SHAPE_NOTE.sub("", out),
                         "LOOP PROVED\nparts: 3; areas: 17; files covered: 950 of 950; read: 945 of 945; facts found: 33 of 33; decoys found: 0 of %d%s\n"
                         % (len(tcp.Fixture.key["decoys"]), tcp.SUMMARY_READERS))


# ---- Steadier measuring, Tasks 1 and 2: the one reading of what a top-level investigate returned -----------------------------------

import builtins  # noqa: E402
import os  # noqa: E402
import random  # noqa: E402

_SCORER = Path(__file__).resolve().parent.parent / "evals-expensive" / "check_parts.py"


def cp_module():
    spec = importlib.util.spec_from_file_location("check_parts_steadier_under_test", str(_SCORER))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


POINTER = "<persisted-output>\nOutput too large (49.4KB). Full output saved to: %s\n\nPreview (first 2KB):\n</persisted-output>"


def user_event(content, **extra):
    block = {"type": "tool_result", "tool_use_id": "toolu_t1", "content": content}
    event = {"type": "user", "parent_tool_use_id": None, "message": {"role": "user", "content": [block]}}
    event.update(extra)
    return event, block


def persisted_event(tool_use_result, path="/tmp/nowhere/x.json", content=None):
    return user_event(POINTER % path if content is None else content, tool_use_result=tool_use_result)


def top_started(task_id, prompt="Look.", depth=1, kind=INVESTIGATE, **extra):
    e = {"type": "system", "subtype": "task_started", "task_id": task_id, "tool_use_id": "toolu_" + task_id, "subagent_type": kind,
         "prompt": prompt, "spawn_depth": depth}
    e.update(extra)
    return e


def old_report_lines(text):
    """The scorer's report_lines as it stood at c0c85f9, copied in as a literal so no test reads .git."""
    cut = re.search(r"^agentId:", text, re.M)
    if cut:
        text = text[:cut.start()]
    text = re.sub(r"<tools-used-before-summary>.*?</tools-used-before-summary>", "", text, flags=re.S)
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    start = next((i for i, line in enumerate(lines) if line.strip().startswith("SWEEP IN PARTS:")), 0)
    return [(line[2:] if line.startswith("  ") else line).rstrip() for line in lines[start:] if line.strip()]


def old_is_lead(prompt, depth):
    """The old test for 'this investigate is an area lead run the old way', as a literal."""
    prompt = prompt if isinstance(prompt, str) else ""
    return prompt.startswith("AREA LEAD") or (isinstance(depth, int) and depth > 1)


class IndentRuleAdversarialTest(unittest.TestCase):
    """A tool_use_result report keeps its indent; a block report loses exactly one two-space indent from each line."""

    def setUp(self):
        self.cp = cp_module()

    def test_tool_use_result_keeps_nesting_tabs_and_turns_a_two_space_line_into_a_blank_one(self):
        # AC-2
        text = "preface\nSWEEP IN PARTS: 1 areas not read\n# H\n  - x\n    - y\n\t- tab\n  \n\nlast  \nagentId: a1\nignored"
        event, block = persisted_event({"content": text})
        self.assertEqual(self.cp.returned_report(event, block),
                         (["SWEEP IN PARTS: 1 areas not read", "# H", "  - x", "    - y", "\t- tab", "", "", "last", ""], "tool_use_result"))

    def test_a_block_report_loses_one_indent_and_keeps_the_report_own_nesting_tabs_and_odd_spacing(self):
        block_body = "  SWEEP IN PARTS: 0 areas not read\n    - own two spaces\n      - four\n \tx\n\t- tab\n   three\n  \n  last"
        event, block = user_event(block_body + "\nagentId: a1")
        got, source = self.cp.returned_report(event, block)
        self.assertEqual(source, "block")
        self.assertEqual(got, ["SWEEP IN PARTS: 0 areas not read", "  - own two spaces", "    - four", " \tx", "\t- tab", " three", "", "last", ""])

    def test_whitespace_or_nbsp_before_a_pointer_still_makes_it_a_pointer(self):
        for lead in (" ", "\n\n", "\t", " ", " \n\t "):
            with self.subTest(lead=repr(lead)):
                event, block = persisted_event({"content": [{"type": "text", "text": "SWEEP IN PARTS: 0 areas not read\n  - x"}]}, content=lead + POINTER % "/tmp/n")
                self.assertEqual(self.cp.returned_report(event, block), (["SWEEP IN PARTS: 0 areas not read", "  - x"], "tool_use_result"))

    def test_today_a_byte_order_mark_before_a_pointer_hides_it_so_the_pointer_text_is_the_report(self):
        # a BOM is not whitespace to str.lstrip; the brief says "after left-stripping", so this is how it reads today
        event, block = persisted_event({"content": "SWEEP IN PARTS: 0 areas not read\n  - real"}, content="﻿" + POINTER % "/tmp/n")
        got, source = self.cp.returned_report(event, block)
        self.assertEqual(source, "block")
        self.assertTrue(got[0].startswith("﻿<persisted-output>"), got)

    def test_a_block_that_only_mentions_persisted_output_mid_text_is_an_ordinary_block(self):
        text = "  SWEEP IN PARTS: 0 areas not read\n  The harness writes <persisted-output> pointers.\n  <persisted-output>\n  - x"
        event, block = user_event(text, tool_use_result={"content": "WRONG"})
        self.assertEqual(self.cp.returned_report(event, block),
                         (["SWEEP IN PARTS: 0 areas not read", "The harness writes <persisted-output> pointers.", "<persisted-output>", "- x"], "block"))

    def test_a_pointer_in_a_second_text_item_of_a_list_block_is_not_at_the_start(self):
        event, block = user_event([{"type": "text", "text": "  hello"}, {"type": "text", "text": POINTER % "/tmp/n"}], tool_use_result={"content": "WRONG"})
        self.assertEqual(self.cp.returned_report(event, block)[1], "block")

    def test_a_pointer_in_the_first_item_of_a_list_block_after_a_non_text_item_is_still_a_pointer(self):
        event, block = user_event([{"type": "image"}, {"type": "text", "text": POINTER % "/tmp/n"}], tool_use_result={"content": "X\n  y"})
        self.assertEqual(self.cp.returned_report(event, block), (["X", "  y"], "tool_use_result"))

    def test_tool_use_result_shapes_that_hold_no_text_give_none(self):
        shapes = ["a string", "", [{"type": "text", "text": "x"}], [], {}, {"content": None}, {"content": {"type": "text", "text": "x"}},
                  {"content": 7}, {"content": True}, {"content": []}, {"content": [{"type": "image", "source": "x"}]},
                  {"content": [{"text": "no type"}]}, {"content": ["x", 3, None]}, {"result": "x"}, 5, 2.5, True, None]
        for shape in shapes:
            with self.subTest(shape=repr(shape)):
                event, block = persisted_event(shape)
                self.assertEqual(self.cp.returned_report(event, block), (None, "none"))
        event, block = user_event(POINTER % "/tmp/n")   # and no tool_use_result key at all
        self.assertEqual(self.cp.returned_report(event, block), (None, "none"))

    def test_text_items_join_with_a_newline_and_only_type_text_items_count(self):
        content = [{"type": "image"}, {"type": "text", "text": "SWEEP IN PARTS: 0 areas not read"}, "junk", {"type": "tool_use", "text": "NO"},
                   {"type": "text", "text": "  - b"}]
        event, block = persisted_event({"content": content})
        self.assertEqual(self.cp.returned_report(event, block), (["SWEEP IN PARTS: 0 areas not read", "  - b"], "tool_use_result"))

    def test_today_whitespace_only_or_non_string_text_items_count_as_text_and_give_blank_lines_not_none(self):
        # the brief says "non-empty string"; "\n" and "   " are non-empty, so they are taken as the report (all blank lines)
        for content in ("   ", "\n", [{"type": "text", "text": None}, {"type": "text", "text": 5}]):
            with self.subTest(content=repr(content)):
                event, block = persisted_event({"content": content})
                lines, source = self.cp.returned_report(event, block)
                self.assertEqual(source, "tool_use_result")
                self.assertTrue(all(not line for line in lines), lines)

    def test_today_a_text_item_whose_text_is_null_in_a_block_list_crashes_the_reader(self):
        # the same crash the scorer had before (line 419 of c0c85f9 joined b.get("text", "") unguarded); pinned so a change shows
        event, block = user_event([{"type": "text", "text": None}])
        with self.assertRaises(TypeError):
            self.cp.returned_report(event, block)

    def test_crlf_and_bare_cr_in_a_tool_use_result_become_newlines(self):
        event, block = persisted_event({"content": "SWEEP IN PARTS: 0 areas not read\r\n  - a\r  - b\r\n"})
        self.assertEqual(self.cp.returned_report(event, block), (["SWEEP IN PARTS: 0 areas not read", "  - a", "  - b", ""], "tool_use_result"))

    def test_a_tool_use_result_with_a_tools_used_block_and_trailer_is_cut_like_a_block(self):
        text = "<tools-used-before-summary>Read, Bash</tools-used-before-summary>\nSWEEP IN PARTS: 0 areas not read\n  - a\nagentId: x\n<usage>1</usage>"
        event, block = persisted_event({"content": text})
        self.assertEqual(self.cp.returned_report(event, block), (["SWEEP IN PARTS: 0 areas not read", "  - a", ""], "tool_use_result"))

    def test_an_ordinary_block_reads_exactly_as_the_old_report_lines_over_many_random_texts(self):
        pieces = ["SWEEP IN PARTS: 1 areas not read", "  - x", "    deep", "", "   ", "\t t", "x  ", "agentId: a1", "  agentId: indented", "text agentId: mid",
                  "<tools-used-before-summary>\n  Read\n</tools-used-before-summary>", "<persisted-output>", "  <persisted-output>", "\r", "  nb", "é"]
        rng = random.Random(20261129)
        for n in range(600):
            text = rng.choice(["\n", "\r\n", "\r"]).join(rng.choice(pieces) for _ in range(rng.randint(0, 9)))
            if text.lstrip().startswith("<persisted-output>"):
                continue   # a pointer is the one case that is meant to differ
            event, block = user_event(text)
            got, source = self.cp.returned_report(event, block)
            self.assertEqual(source, "block")
            self.assertEqual([l for l in got if l.strip()], old_report_lines(text), repr(text))
            self.assertEqual(self.cp.report_lines(text), old_report_lines(text), repr(text))

    def test_the_top_level_test_agrees_with_the_old_rule_over_every_prompt_and_depth(self):
        prompts = ["", "AREA LEAD", "AREA LEAD\nArea: x", " AREA LEAD", "area lead", "Look.", None, 5, ["AREA LEAD"]]
        depths = [None, 0, 1, 2, 3, -1, True, False, 2.0, "2", "3", [2]]
        for prompt in prompts:
            for depth in depths:
                with self.subTest(prompt=repr(prompt), depth=repr(depth)):
                    e = top_started("t", prompt=prompt, depth=depth)
                    self.assertEqual(self.cp.is_top_level_investigate(e), not old_is_lead(prompt, depth))
        e = top_started("t")
        del e["spawn_depth"]
        self.assertTrue(self.cp.is_top_level_investigate(e))
        for change in ({"type": "assistant"}, {"subtype": "task_notification"}, {"subtype": "task_progress"}, {"subagent_type": "investigate"},
                       {"subagent_type": "the-foundry:file-reader"}, {"subagent_type": None}, {"subagent_type": "the-foundry:investigate "}):
            with self.subTest(change=change):
                self.assertFalse(self.cp.is_top_level_investigate(dict(top_started("t"), **change)))
        self.assertFalse(self.cp.is_top_level_investigate({}))


class TopLevelReportsAdversarialTest(unittest.TestCase):
    def setUp(self):
        self.cp = cp_module()

    def numbered(self, events):
        return list(enumerate(events))

    def result(self, task_id, text, parent=None, **extra):
        block = {"type": "tool_result", "tool_use_id": "toolu_" + task_id, "content": [{"type": "text", "text": "  " + text.replace("\n", "\n  ")}]}
        e = {"type": "user", "parent_tool_use_id": parent, "message": {"content": [block]}}
        e.update(extra)
        return e

    def test_reports_follow_dispatch_order_not_the_order_the_results_arrive_in(self):
        events = [top_started("a"), top_started("b"), top_started("c"), self.result("c", "third"), self.result("a", "first"), self.result("b", "second")]
        got = self.cp.top_level_reports(self.numbered(events))
        self.assertEqual([r["lines"] for r in got], [["first"], ["second"], ["third"]])
        self.assertEqual([r["tool_use_id"] for r in got], ["toolu_a", "toolu_b", "toolu_c"])

    def test_a_dispatch_without_a_result_and_a_result_without_a_dispatch_are_both_left_out(self):
        events = [top_started("a"), top_started("b"), self.result("b", "bee"), self.result("zzz", "orphan")]
        got = self.cp.top_level_reports(self.numbered(events))
        self.assertEqual([(r["tool_use_id"], r["lines"]) for r in got], [("toolu_b", ["bee"])])

    def test_a_lead_run_as_investigate_has_its_result_left_out_whatever_its_depth_or_prompt(self):
        events = [top_started("a"), top_started("l1", prompt="AREA LEAD\nArea: x", depth=2), top_started("l2", depth=2), top_started("l3", prompt="AREA LEAD\nA", depth=1),
                  top_started("l4", kind="the-foundry:area-lead", depth=2)]
        events += [self.result(t, t) for t in ("l1", "l2", "l3", "l4", "a")]
        self.assertEqual([r["tool_use_id"] for r in self.cp.top_level_reports(self.numbered(events))], ["toolu_a"])

    def test_a_result_that_belongs_to_a_subagent_is_not_a_top_level_result(self):
        events = [top_started("a"), self.result("a", "inner", parent="toolu_other")]
        self.assertEqual(self.cp.top_level_reports(self.numbered(events)), [])

    def test_two_results_for_one_dispatch_the_later_wins(self):
        events = [top_started("a"), self.result("a", "early"), self.result("a", "late")]
        self.assertEqual([r["lines"] for r in self.cp.top_level_reports(self.numbered(events))], [["late"]])

    def test_today_a_dispatch_with_no_tool_use_id_takes_a_result_block_that_has_none(self):
        d = top_started("a")
        del d["tool_use_id"]
        r = self.result("zz", "stray")
        del r["message"]["content"][0]["tool_use_id"]
        self.assertEqual([x["lines"] for x in self.cp.top_level_reports(self.numbered([d, r]))], [["stray"]])

    def test_a_result_that_is_an_error_block_or_a_plain_string_is_still_a_report_of_that_text(self):
        events = [top_started("a"), {"type": "user", "parent_tool_use_id": None, "message": {"content": [
            {"type": "tool_result", "tool_use_id": "toolu_a", "content": "plain  \nstring", "is_error": True}]}}]
        self.assertEqual([r["lines"] for r in self.cp.top_level_reports(self.numbered(events))], [["plain", "string"]])

    def test_user_events_with_odd_message_shapes_do_not_crash(self):
        events = [top_started("a")] + [{"type": "user", "parent_tool_use_id": None, "message": m} for m in (None, "x", 5, [], {}, {"content": None}, {"content": "s"},
                                                                                                         {"content": [1, None, "x", {"type": "text"}]})]
        self.assertEqual(self.cp.top_level_reports(self.numbered(events)), [])

    def test_a_prompt_that_is_not_text_is_an_empty_prompt(self):
        events = [top_started("a", prompt=None), self.result("a", "x")]
        self.assertEqual(self.cp.top_level_reports(self.numbered(events))[0]["prompt"], "")


class PointerPathNeverOpenedAdversarialTest(unittest.TestCase):
    """A path in a <persisted-output> pointer is never opened, listed or statted: proved by result and by spying on the file calls."""

    def setUp(self):
        self.cp = cp_module()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)

    def test_the_text_comes_from_the_event_never_from_the_planted_file_and_no_file_call_is_made(self):
        planted = self.base / "x.json"
        planted.write_text("SWEEP IN PARTS: 0 areas not read\nFROM THE FILE\n", encoding="utf-8")
        event, block = persisted_event({"content": "SWEEP IN PARTS: 0 areas not read\n  FROM THE EVENT"}, path=str(planted))
        calls = []

        def spy(name):
            def fn(*a, **k):
                calls.append((name, a[:1]))
                raise AssertionError("%s called with %r" % (name, a[:1]))
            return fn

        names = [(builtins, "open"), (os, "open"), (os, "stat"), (os, "lstat"), (os, "listdir"), (os, "scandir"), (os.path, "exists"),
                 (os.path, "isfile"), (os.path, "isdir"), (os.path, "realpath")]
        from unittest import mock
        patches = [mock.patch.object(owner, attr, spy(attr)) for owner, attr in names]
        for p in patches:
            p.start()
        try:
            one = self.cp.returned_report(event, block)
            many = self.cp.top_level_reports([(0, top_started("t1")), (1, event)])
        finally:
            for p in patches:
                p.stop()
        self.assertEqual(calls, [])
        self.assertEqual(one, (["SWEEP IN PARTS: 0 areas not read", "  FROM THE EVENT"], "tool_use_result"))
        self.assertEqual(many[0]["lines"], one[0])
        self.assertEqual(planted.read_text(encoding="utf-8"), "SWEEP IN PARTS: 0 areas not read\nFROM THE FILE\n")

    def test_a_pointer_at_a_fifo_a_folder_dev_zero_or_a_dotted_path_returns_at_once(self):
        fifo = self.base / "pipe"
        os.mkfifo(str(fifo))
        folder = self.base / "folder"
        folder.mkdir()
        paths = [str(fifo), str(folder), "/dev/zero", "/dev/stdin", str(self.base / "a" / ".." / ".." / "etc" / "passwd"), "~/.claude/x", "relative/x"]
        code = ("import sys, json; sys.path.insert(0, %r); import check_parts as c\n"
                "paths = json.loads(sys.argv[1]); out = []\n"
                "for p in paths:\n"
                "    block = {'type': 'tool_result', 'tool_use_id': 't', 'content': '<persisted-output>\\nFull output saved to: %%s\\n</persisted-output>' %% p}\n"
                "    ev = {'type': 'user', 'message': {'content': [block]}, 'tool_use_result': {'content': 'SWEEP IN PARTS: 0 areas not read\\n  ok'}}\n"
                "    out.append(c.returned_report(ev, block))\n"
                "print(json.dumps(out))\n") % str(_SCORER.parent)
        done = subprocess.run([sys.executable, "-I", "-c", code, json.dumps(paths)], capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout), [[["SWEEP IN PARTS: 0 areas not read", "  ok"], "tool_use_result"]] * len(paths))


class PersistedScoringAdversarialTest(TranscriptBase):
    """The scorer on whole transcripts with a persisted result, beyond the builder's cases."""

    def pointer_events(self, which, tur=None, leading="", path="/tmp/nowhere/x.json"):
        events = self.events()
        tops = [e for e in events if e.get("subtype") == "task_started" and e.get("subagent_type") == INVESTIGATE and e["spawn_depth"] == 1]
        want = {"toolu_" + tops[i]["task_id"]: self.parts["part-%d.md" % (i + 1)] for i in which}
        for e in events:
            for b in (e.get("message") or {}).get("content", []) if e.get("type") == "user" else []:
                if isinstance(b, dict) and b.get("tool_use_id") in want:
                    b["content"] = leading + POINTER % path
                    if tur != "none":
                        e["tool_use_result"] = {"status": "completed", "content": [{"type": "text", "text": want[b["tool_use_id"]] if tur is None else tur}]}
        return events

    def test_every_part_persisted_gives_three_notes_one_each_in_part_order_and_still_proves(self):
        code, out = self.run_t(self.pointer_events([0, 1, 2]))
        self.assertEqual((code, out.splitlines()[0]), (0, "LOOP PROVED"), out)
        notes = [l for l in out.splitlines() if "persisted-output" in l]
        self.assertEqual(notes, ["NOTE: transcript: part-%d.md: the returned report was a <persisted-output> pointer; compared with the event's tool_use_result text" % i
                                 for i in (1, 2, 3)])

    def test_a_whitespace_led_pointer_scores_like_a_plain_one(self):
        code, out = self.run_t(self.pointer_events([1], leading="  \n"))
        self.assertEqual((code, out.splitlines()[0]), (0, "LOOP PROVED"), out)
        self.assertEqual(len([l for l in out.splitlines() if "persisted-output" in l]), 1)

    def test_one_changed_character_in_a_persisted_result_fails_the_part(self):
        wrong = self.parts["part-2.md"].replace("# Investigation report (part 2)", "# Investigation report (part 2)!", 1)
        self.assertNotEqual(wrong, self.parts["part-2.md"])
        self.assertTranscriptFails(self.run_t(self.pointer_events([1], tur=wrong)), r"^transcript: part-2\.md differs from the report the investigate returned")

    def test_a_pointer_with_a_blank_tool_use_result_is_a_note_not_a_pass_of_a_wrong_part(self):
        # text of only spaces is a report of blank lines, so the saved part (which has lines) differs and fails: it is not skipped
        self.assertTranscriptFails(self.run_t(self.pointer_events([1], tur="   ")), r"^transcript: part-2\.md differs from the report the investigate returned")

    def test_a_tool_use_result_on_an_ordinary_block_is_never_read(self):
        events = self.events()
        for e in events:
            if e.get("type") == "user" and (e.get("message") or {}).get("content") and e["message"]["content"][0].get("tool_use_id", "").startswith("toolu_t"):
                e["tool_use_result"] = {"content": "something else entirely"}
        out = self.assertTranscriptProved(self.run_t(events))
        self.assertNotIn("persisted-output", out)

    def test_two_pointers_with_no_tool_use_result_give_two_skips_and_the_count_line_is_unchanged(self):
        code, out = self.run_t(self.pointer_events([0, 2], tur="none"))
        self.assertEqual((code, out.splitlines()[0]), (0, "LOOP PROVED"), out)
        skips = [l for l in out.splitlines() if "holds no tool_use_result text" in l]
        self.assertEqual([l.split(":")[2].strip() for l in skips], ["part-1.md", "part-3.md"])
        self.assertEqual(self.run_t(self.events())[1].splitlines()[1], out.splitlines()[1])


if __name__ == "__main__":
    unittest.main()
