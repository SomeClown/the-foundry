"""Adversarial round for Task 2 of docs/plans/2027-01-02-twice-as-fast-round-b.md.

The pins in tests/test_tester_beside_builder.py look for each passage once between two headings. That leaves three
things they don't see: a second copy outside those bounds, a rule moved from one half of the tester's section to the
other, and the new section taking in step 8's words, whose older pins read up to "What Makes a Good Test Here".
Where each passage stands comes from the task's `edit` blocks.

Covers AC-7 (round B). Reads the two agent files and writes nothing; standard library only (Python 3.9 and later).
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_run_plan_reads_rules_carried as R  # noqa: E402
import test_tester_beside_builder as B  # noqa: E402
import test_twice_as_fast as T  # noqa: E402

STEP_8 = "8. **Run new tests more than once.**"
FIRST_HALF = "**The first half, in the copy.**"
SECOND_HALF = "**The second half, in the main tree.**"
# The two additions to the architect, without the neighbouring lines the builder's rows carry.
ARCHITECT_ADDITIONS = (
    "A tester may write from this text before the code exists: give each name, signature, message and exit code "
    "that a test would use",
    "- **In series** — only when a tester can't write this task's tests in a copy of the tree while it is built: "
    "`<why>` (its tests go inside the source files, they share a port or a database, the code decides what there is "
    "to test). Leave the line out otherwise",
)


def tester_sentences():
    return [(label, sentence) for name, label, _, _, sentences in B.SECTIONS if name == T.TESTER
            for sentence in sentences]


def between(text, start, end):
    i = text.index(start)
    return R.flat(text[i:text.index(end, i + len(start))])


class AddedTextStandsWhereItWasPutTest(unittest.TestCase):
    def test_no_added_passage_has_a_second_copy_anywhere_in_its_file(self):
        """AC-7"""
        tester = R.flat(T.read(T.TESTER))
        architect = R.flat(T.read(T.ARCHITECT))
        wanted = [(tester, B.COPY_HEADING)] + [(tester, sentence) for _, sentence in tester_sentences()]
        wanted += [(architect, passage) for passage in ARCHITECT_ADDITIONS]
        for text, passage in wanted:
            with self.subTest(passage=passage):
                self.assertEqual(text.count(passage), 1)

    def test_each_rule_of_the_testers_section_stays_under_its_own_half(self):
        """AC-7"""
        text = T.read(T.TESTER)
        first = between(text, FIRST_HALF, SECOND_HALF)
        second = between(text, SECOND_HALF, B.NEXT_HEADING)
        for label, sentence in tester_sentences():
            if label == "which half":
                continue
            with self.subTest(section=label, sentence=sentence):
                self.assertIn(sentence, second if label == "the second half" else first)

    def test_step_8_keeps_its_own_words_above_the_new_section(self):
        """AC-7: the five runs are step 8's, and the first half is told to skip step 8."""
        step = between(T.read(T.TESTER), STEP_8, B.COPY_HEADING)
        for sentence in (
            "Run each test you wrote or changed at least five times",
            "Make these runs with one command, side by side when the runner has a way and the tests share no port, "
            "file or database, and say in your report which it was.",
        ):
            with self.subTest(sentence=sentence):
                self.assertIn(sentence, step)


if __name__ == "__main__":
    unittest.main()
