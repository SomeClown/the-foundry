"""Adversarial tests for Task 5 of docs/plans/2027-01-02-twice-as-fast-round-b.md: the changelog entry says what the
record says, with each figure in its own place.

The builder's number test asks only that every number in the entry is somewhere in the `- Stop B` lines, so figures
that change places pass it. These tests read what each figure is said of, the scorecard's rows and the changelog's
own earlier entries. Nothing is written to the repo; no network; standard library only (Python 3.9 and later).
"""
import re
import unittest

from tests import test_tester_beside_builder as B

# The sha Stop B scored, and the case the round added, which the entry counts apart from the others.
SCORED = "837b551"
PAIR_CASE = "run-plan-tester-beside-builder"
ROUND_A = "### A helper for run-plan, one gate per tree, and a weight for each task"


class EntryAgainstTheRecordTest(unittest.TestCase):
    def setUp(self):
        self.body = B.fold(B.entry())
        self.assertTrue(self.body, "the entry is not there")

    def test_the_entry_counts_itself_as_the_fourth_round(self):
        """The changelog already has three rounds of this work: the measure, "The second round of work on how long
        a `run-plan` run takes", and after it round A's entry (docs/design.md section 9). This one comes after."""
        log = B.fold(B.T.read("CHANGELOG.md"))
        self.assertIn("The second round of work on how long a `run-plan` run takes.", log)
        self.assertNotRegex(self.body, r"The (first|second|third) round of work on how long")

    def test_the_entry_stands_under_unreleased_or_a_version_above_round_a(self):
        """Task 5's brief: the new heading goes above round A's, under whatever version heading they get."""
        log = B.T.read("CHANGELOG.md")
        mine, older = log.index("\n" + B.ENTRY_HEADING + "\n"), log.index("\n" + ROUND_A + "\n")
        self.assertLess(mine, older)
        self.assertEqual(re.findall(r"(?m)^## .*$", log[mine:older]), [], "the two are under different versions")

    def test_the_cases_named_under_four_of_four_are_those_of_the_scorecard(self):
        """Expected from evals/SCORECARD.md's rows at the scored commit, not from the plan's count of passes (which
        is one out): the same cases, each with its count, out of the same number of other cases."""
        rows = [[cell.strip() for cell in line.split("|")[1:-1]]
                for line in B.T.read("evals/SCORECARD.md").split("\n") if line.startswith("| 2")]
        scored = {row[4]: (int(row[5]), int(row[6])) for row in rows if row[3] == SCORED or row[2] == SCORED}
        self.assertIn(PAIR_CASE, scored, "the rows at the scored commit were not read")
        self.assertEqual(scored.pop(PAIR_CASE), (4, 4))
        under = {name: passed for name, (runs, passed) in scored.items() if (runs, passed) != (4, 4)}
        said = re.search(r"Of the (\d+) other cases, these did not pass all four runs, and the rest did\.", self.body)
        self.assertTrue(said, "the sentence that counts the other cases is not there")
        self.assertEqual(int(said.group(1)), len(scored))
        named = re.findall(r"- `([a-z0-9-]+)` (\d) of 4", self.body[said.end():])
        self.assertEqual({name: int(passed) for name, passed in named}, under)
        self.assertEqual(len(named), len(under))

    def test_each_remaining_figure_is_said_of_the_thing_the_record_says_it_of(self):
        """The `- Stop B` lines: the clock, what it means, the pair case and the floors."""
        for phrase in (
            "Old text (59f7f68): 198 (176.7 to 233.4).",
            "New text (837b551): 201.3 (187.8 to 207.7).",
            "A 10% gain needed 178.2, and it was not reached. Neither was 130 or 165.",
            "Model seconds per task were 127.9 old and 165.6 new, and dispatches per task 3 old and 4 new.",
            "Writing the tests is 25 seconds of a test round of about 90;",
            "The new case passed 4 of 4, all seven graders. On the old text it passed 0 of 2.",
            "`run-plan-resume` 0 of 4, and 0 of 4 on the old text the same day.",
            "the old text the same day scored 1 of 4.",
            "`architect-plan-format` 3 of 4, its floor.",
            "`test-engineer-breaks-the-code` 2 of 4, floor 1.",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.body)


if __name__ == "__main__":
    unittest.main()
