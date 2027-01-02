"""Task 2 of docs/plans/2027-01-02-twice-as-fast-round-b.md: the tester's two halves, and a plan two agents can build
from.

Covers:
- AC-7 (round B): a break for every new test and the five runs are still owed: the second half takes every test of
  the first, and a test that passes in the copy isn't counted as proof of the new code.

Each added passage stands once between its bounds. Nothing is written to the repo; no network; standard library only
(Python 3.9 and later). No model session is started.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_run_plan_reads_rules_carried as R  # noqa: E402
import test_twice_as_fast as T  # noqa: E402

COPY_HEADING = "## When Your Dispatch Names a Copy"
NEXT_HEADING = "## What Makes a Good Test Here"


def halves(label, *sentences):
    return (T.TESTER, label, COPY_HEADING, NEXT_HEADING, sentences)


SECTIONS = (
    halves(
        "which half",
        "Your work then comes in two halves, and the dispatch says which one this is.",
        "**The first half, in the copy.** A builder is writing the code in the main tree while you write its tests "
        "in a copy of the tree that doesn't have it.",
    ),
    halves(
        "the first half stays in the copy",
        "- Work only in the copy. Start each Bash call with `cd '<the copy>' &&`, and give Read, Write and Edit "
        "paths inside it, apart from the report file your dispatch names, which is in the work directory. Don't "
        "read, run or write anything in the main tree. From the work directory, read the files your dispatch names "
        "and no other.",
    ),
    halves(
        "proving the copy",
        "- When the dispatch says to prove the copy, do that first. Run one existing test file there and see it "
        "pass, break the code it covers, in the copy, see it fail, and edit it back, under step 7's rules for a "
        "break and with its checksum.",
        "If it doesn't pass there, or still passes with the code broken, write no tests: report `BLOCKED`, with the "
        "line `Copy: not proven: <why>`.",
    ),
    halves(
        "writing the tests",
        "- Write step 4's tests, in the new files the dispatch names and nowhere else. Take each name, value and "
        "message from the brief. Where the brief leaves one out, say so in Concerns and don't guess it.",
    ),
    halves(
        "red in the copy",
        "- Run those files there, not the whole suite, and see each test fail because what the brief adds isn't "
        "there yet. A file that can't load, or a build that fails, for want of something the brief adds counts for "
        "each test in it. A slip of your own (a typo, a wrong path, a missing dependency) doesn't: fix it and run "
        "again.",
    ),
    halves(
        "a test that passes there",
        "A test that passes in the copy shows nothing about the new code.",
        "Take it out of its file and list it for the second half.",
    ),
    halves(
        "what waits for the second half",
        "- Change no other file apart from that report, and stage and commit nothing. Steps 3, 6, 7 and 8 belong to "
        "the second half, and so do the rules file's `Gate through the helper:` and `Break runs:` lines.",
    ),
    halves(
        "the first report",
        "- Report these in place of the list under What to Report Back, after the four opening lines: `Copy: proven: "
        "<test file>, <what you broke> -> <the failure>`, or `Copy: proven earlier in this run`; for each test, by "
        "its exact name, on a line of its own, `<test>: red in the copy: <the failure>`; where its expected value "
        "comes from; and what you leave for the second half.",
    ),
    halves(
        "the second half",
        "**The second half, in the main tree.** Your files are there now, beside the code. Work from step 3 as this "
        "file says. Every test from the first half is one you wrote: it gets its break in step 7 and its runs in "
        "step 8.",
        "Put right any the dispatch says misread the brief, and add, in your own files, the tests the diff shows "
        "are needed and the first half couldn't write.",
        "Add this half's report to the same file, under the heading `## Second half`, with its own four opening "
        "lines first under it. If another agent did the first half, take its report and its test files as your own "
        "work.",
    ),
    (T.ARCHITECT, "what a tester reads before the code", "### 2. Tasks", "### 3. Data / Schema Changes", (
        "- **What to do** — specific enough to execute without design decisions A tester may write from this text "
        "before the code exists: give each name, signature, message and exit code that a test would use",
    )),
    (T.ARCHITECT, "the In series line", "### 2. Tasks", "### 3. Data / Schema Changes", (
        "- **In series** — only when a tester can't write this task's tests in a copy of the tree while it is "
        "built: `<why>` (its tests go inside the source files, they share a port or a database, the code decides "
        "what there is to test). Leave the line out otherwise - **Needs** —",
    )),
)


def texts():
    return {name: T.read(name) for name in (T.TESTER, T.ARCHITECT)}


class TwoHalvesTextTest(unittest.TestCase):
    def test_the_real_files_hold_each_added_passage_once_in_its_section(self):
        """AC-7"""
        self.assertEqual(T.problems(texts(), SECTIONS), [])

    def test_each_passage_taken_out_of_a_copy_is_noticed(self):
        """AC-7"""
        base = texts()
        for name, label, start, _, sentences in SECTIONS:
            for sentence in sentences:
                with self.subTest(section=label, sentence=sentence):
                    text = base[name]
                    i = text.find(start)
                    self.assertGreaterEqual(i, 0, "the section is not there")
                    changed = dict(base)
                    changed[name] = text[:i] + R.swap(text[i:], sentence, "")
                    self.assertNotEqual(changed[name], text, "the mutation changed nothing")
                    self.assertNotEqual(T.problems(changed, SECTIONS), [])


if __name__ == "__main__":
    unittest.main()
