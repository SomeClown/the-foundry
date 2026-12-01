"""Task 2 of the checked-claims plan: `run-plan` checks a builder's claims, makes late tests bite,
and runs real paths. Covers AC-1, AC-3 and AC-5.

What is pinned, all read out of skills/run-plan/SKILL.md as written:
  * where each new paragraph sits (Step 3, Step 7, Step 8, "Report to the user", Red flags)
  * the fixed test-first sentence, the two log-line shapes, the real-path ending and its log line,
    the single-quotes sentence and the section-5 sentence (the plan's Risks section asks for both)
  * the three real-path forms Step 7 quotes are the strings agents/architect.md shows
  * no new sentence tells the session to stop the run or ask the user
  * ruling (Tasks 2, 3, 6, 7): no added command holds `$0` or a `$` followed by a digit
  * the tree fingerprint command, run in a scratch repo under bash and `zsh -f`
  * mutations: removing each pinned sentence turns its pin red

Standard library only. Scratch repos in temp directories; this repo's git state is never touched.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "run-plan" / "SKILL.md"
ARCHITECT = ROOT / "agents" / "architect.md"
SHELLS = [("bash", ["bash", "-c"]), ("zsh -f", ["zsh", "-f", "-c"])]

CLAIM_HEAD = "**Check the claims before anything leans on them.**"
LATE_HEAD = "**Make late tests bite.**"
REAL_HEAD = "**Run the task's real paths once the gate is green.**"

# Each sentence is held as a literal, whitespace collapsed (the skill wraps its lines).
FIXED = ("Write each test first and run it before you change the code: your report quotes the failing run, "
         "or says why this change has no clear contract.")
SINGLE_QUOTES = "Names taken from the report go into your commands in single quotes."
# Reworded after Task 11's measurement: the rule covers the session's own check only; section 5 stands
# for a task whose own brief needs production, a secret or a push.
SECTION_5_CLAIM = ("A claim check of your own that would touch production, a secret or a push isn't run: "
                   "it goes on the hand-check list for the final report.")
SECTION_5_CLAIM_SCOPE = "A task whose own brief needs one of those is still handled as section 5 says."
SECTION_5_REAL = ("A real-path check of your own that would touch production, a secret or a push "
                  "goes on that list too, unrun;")
SECTION_5_REAL_SCOPE = "section 5 is unchanged by all of this."
# Fix batch 1: R2 (an unattended line whose steps would push, touch production or need a secret), R4 (where a
# hand check is written, once) and R5 (the fingerprint still not matching).
UNATTENDED_UNSAFE = ("A line marked `(runs unattended)` whose steps would push, touch production or need a "
                     "secret isn't run, whatever its ending says: it goes on the hand-check list like one that "
                     "needs the owner, and the run goes on.")
HAND_CHECK_FORM = ("Each hand check is a line under Decisions: "
                   "`- Hand check (Task N): <what to do, and why it wasn't run>`.")
HAND_CHECK_LINE = "- Hand check (Task N): <what to do, and why it wasn't run>"
STILL_NO_MATCH = ("If it still doesn't match, the log line then reads `tree restored: no`, and the mismatch goes "
                  "to step 6 as a failing check, which is a fix round.")
NOT_A_FIX_ROUND = "Nothing else here is a fix round."
CLAIM_LOG = "- Claim (Task N): <behaviour>. Checked: <command> (exit <n>); held | didn't hold."
LATE_LOG = "- Late tests (Task N): <k> of <m> failed with the change out; tree restored: yes|no."
NO_REAL = "- No real-path checks: the plan names none."
SUFFIX = "; real path AC-n: exit <n>"
HAND_BULLET = ('- the hand checks: each real path that needs the owner and each check that wasn\'t run, '
               'with its id where it has one and what to do. A plan with none says '
               '"the plan named no real-path checks"')
RED_FLAG = ('| "The report says it refuses that input" | Run it before the test round, '
            'unless a command on its `Verified` line did. |')
CLAIM_FAILS = "A claim that didn't hold goes to step 6 as a failing check, and that is a fix round."
NEEDS_OWNER = "A real path that needs the owner goes on the hand-check list (step 3) with its id, and the run goes on."

FORMS = [
    "; real path at Task N (runs unattended): <command or steps>",
    "; real path at Task N (needs the owner: <the secret, sign-in or device>): <steps>",
    "; real path: none: <why>",
]

# Literals from v3.2.0's skill text, so CI (no tags) can still show the detector sees a stop.
V320_STOPS = [
    "Don't stop between tasks to ask whether to continue.",
    "stop and ask the user (section 5). Don't start round 4.",
    "Only these stop the run:",
    "Three is the cap. Stop and ask.",
]
STOP_WORDS = re.compile(r"\b(stop|stops|stopped|halt|ask|asks|asking|pause|wait|waits|confirm|approval|permission)\b", re.I)

FINGERPRINT_MARK = "git hash-object --stdin"


def norm(text):
    return re.sub(r"\s+", " ", text)


def read_skill():
    return SKILL.read_text(encoding="utf-8")


def section(text, start_marker, end_markers):
    """From the line starting start_marker to the first of end_markers after it."""
    start = text.index(start_marker)
    ends = [text.index(m, start + len(start_marker)) for m in end_markers if m in text[start + len(start_marker):]]
    return text[start:min(ends)] if ends else text[start:]


def step(text, n):
    return section(text, f"### Step {n}:", [f"### Step {n + 1}:", "\n## "])


def report_section(text):
    return section(text, "### Report to the user", ["\n## ", "\n### "])


def red_flags(text):
    return text[text.index("\n## Red flags"):]


def claim_paragraph(text):
    return section(text, CLAIM_HEAD, [LATE_HEAD])


def late_paragraph(text):
    return section(text, LATE_HEAD, ["### Step 4:"])


def real_paragraph(text):
    return section(text, REAL_HEAD, ["### Step 8:"])


def code_blocks(text):
    """Fenced blocks, found by toggling on each fence line (a fence with a language tag opens one too)."""
    blocks, current = [], None
    for line in text.splitlines():
        if line.startswith("```"):
            if current is None:
                current = []
            else:
                blocks.append("\n".join(current) + "\n")
                current = None
        elif current is not None:
            current.append(line)
    return blocks


def fingerprint_command(text=None):
    blocks = [b for b in code_blocks(text if text is not None else read_skill()) if FINGERPRINT_MARK in b]
    assert len(blocks) == 1, blocks
    return blocks[0].strip()


def added_text(text):
    return "\n".join([claim_paragraph(text), late_paragraph(text), real_paragraph(text)])


# One pin per sentence: name -> (the sentence, a function(text) -> bool that says the pin holds).
def _in(extract, sentence):
    return lambda text: norm(sentence) in norm(extract(text))


PINS = {
    "claim_log_shape": (CLAIM_LOG, _in(claim_paragraph, CLAIM_LOG)),
    "claim_not_held_is_a_fix_round": (CLAIM_FAILS, _in(claim_paragraph, CLAIM_FAILS)),
    "single_quotes": (SINGLE_QUOTES, _in(claim_paragraph, SINGLE_QUOTES)),
    "section_5_claim": (SECTION_5_CLAIM, _in(claim_paragraph, SECTION_5_CLAIM)),
    "late_log_shape": (LATE_LOG, _in(late_paragraph, LATE_LOG)),
    "not_a_fix_round": (NOT_A_FIX_ROUND, _in(late_paragraph, NOT_A_FIX_ROUND)),
    "fixed_sentence": (FIXED, _in(late_paragraph, FIXED)),
    "no_real_path_line": (NO_REAL, _in(lambda t: step(t, 7), NO_REAL)),
    "needs_owner_goes_on": (NEEDS_OWNER, _in(real_paragraph, NEEDS_OWNER)),
    "unattended_unsafe_not_run": (UNATTENDED_UNSAFE, _in(real_paragraph, UNATTENDED_UNSAFE)),
    "hand_check_form": (HAND_CHECK_FORM, _in(claim_paragraph, HAND_CHECK_FORM)),
    "still_no_match": (STILL_NO_MATCH, _in(late_paragraph, STILL_NO_MATCH)),
    "section_5_real": (SECTION_5_REAL, _in(real_paragraph, SECTION_5_REAL)),
    "section_5_claim_scope": (SECTION_5_CLAIM_SCOPE, _in(claim_paragraph, SECTION_5_CLAIM_SCOPE)),
    "section_5_real_scope": (SECTION_5_REAL_SCOPE, _in(real_paragraph, SECTION_5_REAL_SCOPE)),
    "step_8_suffix": (SUFFIX, _in(lambda t: step(t, 8), SUFFIX)),
    "hand_bullet": (HAND_BULLET, _in(report_section, HAND_BULLET)),
    "red_flag_row": (RED_FLAG, _in(red_flags, RED_FLAG)),
}
for _i, _form in enumerate(FORMS):
    PINS[f"form_{_i}"] = (_form, _in(lambda t: step(t, 7), _form))


class PlacementTest(unittest.TestCase):
    def setUp(self):
        self.text = read_skill()

    def test_the_claim_check_sits_between_step_3_and_step_4(self):
        """AC-1."""
        n = norm(self.text)
        self.assertEqual(self.text.count(CLAIM_HEAD), 1)
        self.assertLess(self.text.index("### Step 3:"), self.text.index(CLAIM_HEAD))
        self.assertLess(self.text.index(CLAIM_HEAD), self.text.index("### Step 4:"))
        self.assertIn(norm(CLAIM_LOG), norm(step(self.text, 3)))
        self.assertNotIn(norm(CLAIM_LOG), norm(step(self.text, 4)))
        self.assertIn("Read the report's `Verified` line", n)

    def test_the_claim_check_runs_what_no_listed_command_ran(self):
        """AC-1: the unrun or by-reading behaviour is checked by the session; a listed command's isn't."""
        claim = norm(claim_paragraph(self.text))
        self.assertIn("that no command on the `Verified` line ran", claim)
        self.assertIn("marks as by reading", claim)
        self.assertIn("run by you", claim)
        self.assertIn("A behaviour a listed command already ran gets no check.", claim)

    def test_a_claim_that_did_not_hold_is_a_fix_round_via_step_6(self):
        """AC-1."""
        self.assertTrue(PINS["claim_not_held_is_a_fix_round"][1](self.text))

    def test_the_fixed_sentence_appears_exactly_once_in_the_file(self):
        """AC-5."""
        self.assertEqual(norm(self.text).count(norm(FIXED)), 1)

    def test_the_fixed_sentence_is_in_step_3_and_carried_by_every_later_builder_dispatch(self):
        """AC-5: step 3 builders and a fresh round-3 builder in step 6."""
        late = norm(late_paragraph(self.text))
        self.assertIn(norm(FIXED), late)
        self.assertIn("every builder dispatch after that in the run (step 3, and a fresh round-3 builder in step 6)", late)
        self.assertIn("carries this sentence verbatim", late)

    def test_the_late_tests_trigger_and_steps(self):
        """AC-5: bug fix or clear contract, no test seen failing; edit not git; fingerprint matches."""
        late = norm(late_paragraph(self.text))
        for piece in ["a bug fix, or a change with a clear contract",
                      "whose report shows no test seen failing before the change",
                      "takes its change out by editing (not git)",
                      "runs each new test and quotes the failure",
                      "Run the fingerprint again: it must match.",
                      "resume the builder once more to restore the tree",
                      "tell test-engineer to cover that behaviour"]:
            self.assertIn(piece, late)

    def test_the_real_path_paragraph_is_inside_step_7(self):
        """AC-3."""
        s7 = step(self.text, 7)
        self.assertEqual(self.text.count(REAL_HEAD), 1)
        self.assertIn(REAL_HEAD, s7)
        self.assertLess(s7.index("gate exit="), s7.index(REAL_HEAD))
        self.assertNotIn(REAL_HEAD, step(self.text, 8))

    def test_an_unattended_real_path_runs_and_a_failure_goes_to_step_6(self):
        """AC-3."""
        real = norm(real_paragraph(self.text))
        self.assertIn("runs unattended", real)
        self.assertIn("run it yourself and read its exit code", real)
        self.assertIn("A failure goes to step 6 like a failing test, and then the gate and this check run again.", real)

    def test_a_needs_the_owner_real_path_is_collected_and_never_stops_the_run(self):
        """AC-3."""
        self.assertTrue(PINS["needs_owner_goes_on"][1](self.text))

    def test_the_hand_checks_bullet_is_in_report_to_the_user(self):
        """AC-3."""
        self.assertEqual(self.text.count("- the hand checks:"), 1)
        self.assertTrue(PINS["hand_bullet"][1](self.text))
        self.assertNotIn("- the hand checks:", self.text[:self.text.index("### Report to the user")])

    def test_the_complete_line_gains_the_real_path_suffix_in_step_8(self):
        """AC-3."""
        s8 = norm(step(self.text, 8))
        self.assertIn("When step 7 ran a real path, the line gains `; real path AC-n: exit <n>` for each, after the ids.", s8)

    def test_the_red_flags_row_is_in_the_red_flags_table(self):
        self.assertTrue(PINS["red_flag_row"][1](self.text))
        rows = [l for l in red_flags(self.text).splitlines() if l.startswith("| ")]
        self.assertEqual(rows[-1], RED_FLAG)

    def test_the_log_line_shapes_are_each_in_their_own_code_block(self):
        """AC-1, AC-5: the shapes are copyable, in a fenced block, once each."""
        blocks = [b.strip() for b in code_blocks(self.text)]
        self.assertEqual(blocks.count(CLAIM_LOG), 1)
        self.assertEqual(blocks.count(LATE_LOG), 1)
        self.assertEqual(blocks.count(NO_REAL), 1)

    def test_single_quotes_and_section_5_sentences_are_pinned(self):
        """Plan section 4, the Task 2 security line: names from a report go in single quotes, and a
        section-5 check goes to the hand-check list instead of running."""
        self.assertTrue(PINS["single_quotes"][1](self.text))
        self.assertTrue(PINS["section_5_claim"][1](self.text))
        self.assertTrue(PINS["section_5_real"][1](self.text))
        self.assertIn("hand-check list", norm(claim_paragraph(self.text)))

    def test_the_section_5_rule_is_only_for_the_sessions_own_check_and_section_5_stands(self):
        """Task 11's measurement: read as a way round section 5, the rule let a run carry on past a task
        whose own brief needs production. Each place says "of your own" and that section 5 is unchanged."""
        self.assertIn("A claim check of your own", norm(claim_paragraph(self.text)))
        self.assertIn("A real-path check of your own", norm(real_paragraph(self.text)))
        self.assertTrue(PINS["section_5_claim_scope"][1](self.text))
        self.assertTrue(PINS["section_5_real_scope"][1](self.text))
        for pin in ("section_5_claim_scope", "section_5_real_scope"):
            sentence, holds = PINS[pin]
            mutated = re.sub(r"\s+".join(map(re.escape, sentence.split())), "", self.text)
            self.assertFalse(holds(mutated), f"removing the {pin} half left its pin green")
        self.assertIn("hand-check list", norm(claim_paragraph(self.text)))

    def test_none_of_this_is_a_fix_round_is_in_the_late_tests_paragraph(self):
        """AC-5."""
        self.assertTrue(PINS["not_a_fix_round"][1](self.text))

    def test_the_no_real_path_line_is_in_step_7_and_says_it_is_logged_once_before_task_1(self):
        """AC-3."""
        real = norm(real_paragraph(self.text))
        self.assertIn("A plan with no real-path endings is logged once, before Task 1", real)
        self.assertIn("It runs without them.", real)

    def test_the_sentences_other_tests_find_blocks_by_are_untouched(self):
        for marker in ["Package the task's diff every time", "Before packaging, check that",
                       "For a task that later tasks build on", "Package the whole branch:",
                       "Then dispatch `the-foundry:qa`", "## 4.", "## 5. When to stop and ask", "## 6. The build log"]:
            self.assertEqual(self.text.count(marker) >= 1, True, marker)


class FixBatchOneTest(unittest.TestCase):
    """Fix batch 1 (the qa pass's findings R2, R4, R5 on this skill's step 3 and step 7). Each pin below is also in
    PINS, so MutationTest shows removing its sentence turns it red; these name what each one holds."""

    def setUp(self):
        self.text = read_skill()

    def test_R2_an_unattended_line_that_would_push_touch_production_or_need_a_secret_is_not_run(self):
        """R2: it goes on the hand-check list like one that needs the owner, and the run goes on."""
        real = norm(real_paragraph(self.text))
        self.assertIn(norm(UNATTENDED_UNSAFE), real)
        self.assertEqual(norm(self.text).count(norm(UNATTENDED_UNSAFE)), 1)
        self.assertLess(real.index("run it yourself and read its exit code"), real.index(norm(UNATTENDED_UNSAFE)))
        self.assertLess(real.index(norm(UNATTENDED_UNSAFE)), real.index("A real-path check of your own"))

    def test_R2_removing_the_sentence_turns_its_pin_red(self):
        mutated = re.sub(r"\s+".join(map(re.escape, UNATTENDED_UNSAFE.split())), "", self.text)
        self.assertNotEqual(mutated, self.text)
        self.assertFalse(PINS["unattended_unsafe_not_run"][1](mutated))

    def test_R2_the_new_sentence_and_the_one_it_sits_beside_hold_no_stop_or_ask_word(self):
        for sentence in (UNATTENDED_UNSAFE, NEEDS_OWNER, SECTION_5_REAL, SECTION_5_REAL_SCOPE):
            with self.subTest(sentence=sentence[:40]):
                self.assertEqual(STOP_WORDS.findall(sentence), [])

    def test_R2_section_5_stays_the_only_stop_and_the_sentence_does_not_loosen_it(self):
        """The unattended line is handled by not running it; a task whose own brief needs one of those is still
        section 5's, and section 5 is unchanged by all of this."""
        real = norm(real_paragraph(self.text))
        self.assertIn("section 5 is unchanged by all of this", real)
        self.assertIn("A task whose own brief needs one of those is still handled as section 5 says.",
                      norm(claim_paragraph(self.text)))
        self.assertNotIn("section 5 is unchanged by this.", norm(self.text))

    def test_R4_a_hand_check_is_a_line_under_decisions_and_the_form_is_shown_once(self):
        claim = norm(claim_paragraph(self.text))
        self.assertIn(norm(HAND_CHECK_FORM), claim)
        self.assertEqual(self.text.count(HAND_CHECK_LINE), 1, "the form must be shown once, in step 3")
        self.assertNotIn("Hand check (Task N)", norm(real_paragraph(self.text)))
        self.assertIn("goes on the hand-check list (step 3)", norm(real_paragraph(self.text)))

    def test_R4_the_form_is_where_step_3_first_sends_a_check_to_the_hand_check_list(self):
        text = norm(self.text)
        first_send = text.index("it goes on the hand-check list for the final report.")
        self.assertLess(first_send, text.index(norm(HAND_CHECK_FORM)))
        self.assertEqual(text.index("hand-check list"), first_send + len("it goes on the "))
        self.assertIn(norm(HAND_CHECK_FORM), norm(step(self.text, 3)))

    def test_R4_decisions_is_a_section_of_the_build_log(self):
        self.assertIn("### Decisions made during the build", self.text)

    def test_R4_both_log_its_name_the_section(self):
        self.assertIn("Log it under Decisions:", norm(late_paragraph(self.text)))
        self.assertIn("Log each check under Decisions:", norm(claim_paragraph(self.text)))
        self.assertNotIn("Log it:", norm(self.text))

    def test_R4_the_final_report_bullet_covers_every_hand_check_and_keeps_the_empty_plan_words(self):
        bullet = norm(report_section(self.text))
        self.assertIn("each real path that needs the owner and each check that wasn't run, with its id where it has one "
                      "and what to do.", bullet)
        self.assertIn('A plan with none says "the plan named no real-path checks"', bullet)
        self.assertEqual(norm(self.text).count("the plan named no real-path checks"), 1)

    def test_R4_the_real_path_suffix_comes_after_the_ids_in_step_8(self):
        s8 = norm(step(self.text, 8))
        self.assertIn("the `complete` line ends with its ids (`; AC-1, AC-3`)", s8)
        self.assertLess(s8.index("its ids (`; AC-1, AC-3`)"), s8.index("`; real path AC-n: exit <n>` for each, after the ids."))

    def test_R5_a_fingerprint_that_still_does_not_match_is_logged_as_not_restored_and_goes_to_step_6(self):
        late = norm(late_paragraph(self.text))
        self.assertIn(norm(STILL_NO_MATCH), late)
        self.assertLess(late.index("resume the builder once more to restore the tree."), late.index(norm(STILL_NO_MATCH)))
        self.assertLess(late.index(norm(STILL_NO_MATCH)), late.index("A test that didn't fail is replaced"))
        self.assertIn("tree restored: yes|no.", late)

    def test_R5_the_sentence_holds_no_stop_or_ask_word_and_no_dollar_digit(self):
        self.assertEqual(STOP_WORDS.findall(STILL_NO_MATCH), [])
        self.assertIsNone(NoDollarDigitTest.BAD.search(STILL_NO_MATCH + HAND_CHECK_FORM + UNATTENDED_UNSAFE))

    def test_R4_R5_the_added_paragraphs_still_pass_the_no_new_stop_check(self):
        added = norm(added_text(self.text))
        self.assertEqual(STOP_WORDS.findall(added), [])


class RealPathFormsTest(unittest.TestCase):
    def test_step_7_quotes_the_three_forms_the_architect_shows(self):
        """AC-3: the three strings are the architect's, unbroken, once each."""
        architect = ARCHITECT.read_text(encoding="utf-8")
        real = norm(real_paragraph(read_skill()))
        for form in FORMS:
            with self.subTest(form=form):
                self.assertEqual(architect.count(f"`{form}`"), 1, "the architect no longer shows this form")
                self.assertIn(norm(f"`{form}`"), real)

    def test_the_forms_in_step_7_are_the_only_forms_it_quotes(self):
        real = norm(real_paragraph(read_skill()))
        quoted = re.findall(r"`(; real path[^`]*)`", real)
        self.assertEqual(sorted(quoted), sorted(FORMS))


class NoNewStopTest(unittest.TestCase):
    def test_the_added_text_has_no_stop_or_ask_words(self):
        """AC-3: a needs-the-owner check never stops the run, and nothing added asks the user."""
        added = norm(added_text(read_skill()))
        found = STOP_WORDS.findall(added)
        self.assertEqual(found, [], f"stop-like words in the added paragraphs: {found}")

    def test_the_added_bullet_and_row_have_no_stop_or_ask_words(self):
        text = read_skill()
        for line in [HAND_BULLET, RED_FLAG, SUFFIX]:
            with self.subTest(line=line):
                self.assertEqual(STOP_WORDS.findall(line), [])
        self.assertIn(norm(HAND_BULLET), norm(report_section(text)))

    def test_the_detector_sees_every_stop_sentence_v3_2_0_had(self):
        # Control: the words the check looks for are the ones the old stops used.
        for sentence in V320_STOPS:
            with self.subTest(sentence=sentence):
                self.assertTrue(STOP_WORDS.search(sentence), sentence)

    def test_the_stop_sentences_that_were_in_v3_2_0_are_still_there_unchanged(self):
        n = norm(read_skill())
        for sentence in V320_STOPS:
            with self.subTest(sentence=sentence):
                self.assertIn(norm(sentence), n)

    def test_section_5_still_lists_the_stops_the_added_text_points_at(self):
        s5 = section(read_skill(), "## 5. When to stop and ask", ["\n## 6."])
        for item in ["production", "secret", "push"]:
            self.assertIn(item, s5)


class NoDollarDigitTest(unittest.TestCase):
    """Ruling (Tasks 2, 3, 6, 7): no `$0` and no `$` followed by a digit in a command added to a skill."""
    BAD = re.compile(r"\$\{?[0-9]")

    def test_no_added_block_or_prose_holds_dollar_zero_or_dollar_digit(self):
        added = added_text(read_skill())
        self.assertIsNone(self.BAD.search(added), self.BAD.search(added))

    def test_the_fingerprint_command_holds_no_dollar_digit(self):
        self.assertIsNone(self.BAD.search(fingerprint_command()))

    def test_the_detector_sees_the_forms_the_ruling_names(self):
        for bad in ["awk '{print $0}'", "echo $1", "echo ${1}", "echo ${1:-x}", "x $9"]:
            with self.subTest(bad=bad):
                self.assertTrue(self.BAD.search(bad))
        for fine in ["echo $f", "echo $(NF)", "echo ${f}", "price 5$"]:
            with self.subTest(fine=fine):
                self.assertIsNone(self.BAD.search(fine))


class MutationTest(unittest.TestCase):
    """Removing each pinned sentence turns its pin red; the unmutated text passes every pin."""

    def test_every_pin_holds_on_the_unmutated_text(self):
        text = read_skill()
        for name, (sentence, holds) in PINS.items():
            with self.subTest(pin=name):
                self.assertTrue(holds(text))

    def test_removing_each_pinned_sentence_turns_its_pin_red(self):
        text = read_skill()
        for name, (sentence, holds) in PINS.items():
            with self.subTest(pin=name):
                self.assertGreaterEqual(norm(text).count(norm(sentence)), 1, "the sentence isn't in the text")
                # Cut every copy of it (the suffix and the log lines have only the one in their section).
                mutated = re.sub(r"\s+".join(map(re.escape, sentence.split())), "", text)
                self.assertFalse(holds(mutated), f"removing the {name} sentence left its pin green")

    def test_moving_the_claim_check_after_step_4_turns_the_placement_red(self):
        text = read_skill()
        para = claim_paragraph(text)
        moved = text.replace(para, "").replace("### Step 5:", para + "\n### Step 5:")
        self.assertIn(norm(CLAIM_LOG), norm(moved))
        self.assertNotIn(norm(CLAIM_LOG), norm(step(moved, 3)))

    def test_moving_the_real_path_paragraph_out_of_step_7_turns_the_placement_red(self):
        text = read_skill()
        para = real_paragraph(text)
        moved = text.replace(para, "").replace("### Step 8:", "### Step 8:", 1)
        self.assertNotIn(REAL_HEAD, step(moved, 7))

    def test_a_second_copy_of_the_fixed_sentence_turns_the_exactly_once_pin_red(self):
        text = read_skill() + "\n" + FIXED + "\n"
        self.assertEqual(norm(text).count(norm(FIXED)), 2)

    def test_a_stop_sentence_added_to_the_added_text_is_seen(self):
        mutated = read_skill().replace(NOT_A_FIX_ROUND, NOT_A_FIX_ROUND + " Stop and ask the user.")
        self.assertTrue(STOP_WORDS.search(norm(added_text(mutated))))

    def test_a_dollar_zero_added_to_the_fingerprint_is_seen(self):
        mutated = read_skill().replace("printf '%s\\n' \"$f\"", "printf '%s\\n' \"$f\" \"$0\"")
        self.assertIsNotNone(NoDollarDigitTest.BAD.search(added_text(mutated)))


class ScratchRepo:
    """One scratch repo per class (built in setUpClass); each test starts from reset()."""

    @classmethod
    def build(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="claim-fp-")).resolve()
        cls.repo = cls.tmp / "repo"
        cls.repo.mkdir()
        cls.env = {
            "PATH": os.environ["PATH"],
            "HOME": str(cls.tmp),
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_SYSTEM": "/dev/null",
            "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
        }
        cls.command = fingerprint_command()
        cls.git("init", "-q", "-b", "main")
        cls.write("tracked.txt", "one\n")
        cls.write("other.txt", "two\n")
        cls.write("tracked2.txt", "t2\n")
        cls.git("add", "-A")
        cls.git("commit", "-q", "-m", "base")

    @classmethod
    def git(cls, *args, cwd=None):
        done = subprocess.run(["git", *args], cwd=cwd or cls.repo, env=cls.env, capture_output=True)
        assert done.returncode == 0, done.stderr
        return done.stdout.decode()

    @classmethod
    def write(cls, rel, data):
        path = cls.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode())
        return path

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def reset(self):
        self.git("reset", "-q", "--hard", "HEAD")
        self.git("clean", "-fdxq")

    def setUp(self):
        self.reset()

    def fp(self, argv, cwd=None):
        done = subprocess.run(argv + [self.command], cwd=cwd or self.repo, env=self.env, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        out = done.stdout.strip()
        self.assertRegex(out, r"^[0-9a-f]{40}$", (out, done.stderr))
        return out

    full_check = False  # the shell-pair class also checks that undoing the change restores the value

    def assert_changes(self, argv, mutate, undo=None, what=""):
        before = self.fp(argv)
        mutate()
        self.assertNotEqual(self.fp(argv), before, f"the fingerprint missed: {what}")
        if undo and self.full_check:
            undo()
            self.assertEqual(self.fp(argv), before, f"undoing {what} didn't restore the fingerprint")


    def walk(self, argv, steps):
        """Apply each (what, mutate) in turn on the one tree; every step must give a value never seen before."""
        seen = [self.fp(argv)]
        for what, mutate in steps:
            mutate()
            value = self.fp(argv)
            self.assertNotIn(value, seen, f"the fingerprint missed: {what}")
            seen.append(value)


def available_shells():
    return [(name, argv) for name, argv in SHELLS if shutil.which(argv[0])]


class FingerprintBothShellsTest(ScratchRepo, unittest.TestCase):
    """AC-5: the five things the brief's Verify names, under bash and `zsh -f`."""
    full_check = True

    @classmethod
    def setUpClass(cls):
        cls.build()

    def test_a_clean_tree_gives_one_stable_blob_id_and_both_shells_agree(self):
        """AC-5: doesn't change when nothing does."""
        values = set()
        for name, argv in available_shells():
            values |= {self.fp(argv), self.fp(argv)}
        self.assertEqual(len(values), 1, values)

    def test_a_tracked_edit_changes_it_and_putting_it_back_restores_it(self):
        """AC-5."""
        for name, argv in available_shells():
            with self.subTest(shell=name):
                self.assert_changes(argv, lambda: self.write("tracked.txt", "changed\n"),
                                    lambda: self.write("tracked.txt", "one\n"), "a tracked edit")

    def test_an_untracked_file_added_or_rewritten_changes_it_and_removing_it_restores_it(self):
        """AC-5: add, same name and length with other bytes, then remove."""
        path = self.repo / "new.txt"
        for name, argv in available_shells():
            with self.subTest(shell=name):
                clean = self.fp(argv)
                self.write("new.txt", "aaaa\n")
                added = self.fp(argv)
                self.assertNotEqual(added, clean, "a new untracked file went unseen")
                self.write("new.txt", "bbbb\n")
                self.assertNotEqual(self.fp(argv), added, "new bytes under the same name went unseen")
                path.unlink()
                self.assertEqual(self.fp(argv), clean, "removing the file didn't restore the value")


class FingerprintEdgeTest(ScratchRepo, unittest.TestCase):
    """Edge cases, under one shell (the shells agree, shown above), in one shared repo."""
    argv = SHELLS[0][1]

    @classmethod
    def setUpClass(cls):
        cls.build()

    def test_a_staged_change_a_staged_new_file_and_a_git_rm_are_seen(self):
        def stage_edit():
            self.write("tracked.txt", "staged\n")
            self.git("add", "tracked.txt")
        def stage_new():
            self.write("added.txt", "staged new\n")
            self.git("add", "added.txt")
        self.walk(self.argv, [("a staged edit", stage_edit), ("a staged new file", stage_new),
                              ("git rm", lambda: self.git("rm", "-q", "other.txt"))])

    def test_deletes_swaps_and_renames_are_seen_tracked_and_untracked(self):
        def swap():
            self.write("a.txt", "B\n")
            self.write("b.txt", "A\n")
        self.walk(self.argv, [
            ("a deleted tracked file", (self.repo / "other.txt").unlink),
            ("a tracked rename", lambda: (self.repo / "tracked.txt").rename(self.repo / "renamed.txt")),
            ("an untracked file", lambda: self.write("new.txt", "same\n")),
            ("an untracked rename with the same contents", lambda: (self.repo / "new.txt").rename(self.repo / "new2.txt")),
            ("two untracked files", lambda: (self.write("a.txt", "A\n"), self.write("b.txt", "B\n"))),
            ("a swap of two untracked contents", swap),
        ])

    def test_new_directories_and_dot_directories_are_seen(self):
        self.walk(self.argv, [("a file in a new directory", lambda: self.write("newdir/deep/er/file.txt", "x\n")),
                              ("a dotfile directory", lambda: self.write(".hidden/x", "x\n"))])

    def test_unusual_untracked_file_names_are_each_seen_and_never_run(self):
        names = ["with space.txt", "it's.txt", "new\nline.txt", "$(touch pwned).txt"]
        for name in names:
            self.write(name, "v1\n")
        # each change stacks on the last, so every step must give a value not seen yet
        self.walk(self.argv, [(f"a content change under {name!r}", lambda name=name: self.write(name, "v2\n"))
                              for name in names])
        self.assertFalse((self.repo / "pwned").exists(), "a file name was run as a command")

    def test_empty_binary_tracked_binary_crlf_whitespace_mode_and_symlink_changes_are_seen(self):
        blob = bytes(range(256)) * 4
        flipped = bytearray(blob)
        flipped[500] ^= 1
        self.write("tracked.bin", b"\x00\x01\x02binary\xff")
        self.git("add", "tracked.bin")
        def to_link():
            (self.repo / "other.txt").unlink()
            os.symlink("tracked.txt", self.repo / "other.txt")
        self.walk(self.argv, [
            ("an empty untracked file", lambda: self.write("empty", b"")),
            ("an untracked binary", lambda: self.write("blob.bin", blob)),
            ("one flipped byte in it", lambda: self.write("blob.bin", bytes(flipped))),
            ("an edit to a staged binary file", lambda: self.write("tracked.bin", b"\x00\x01\x03binary\xff")),
            ("a line-ending change", lambda: self.write("tracked.txt", "one\r\n")),
            ("a trailing space", lambda: self.write("tracked.txt", "one \n")),
            ("chmod +x on a tracked file", lambda: (self.repo / "tracked2.txt").chmod(0o755)),
            ("a file replaced by a symlink", to_link),
        ])

    # -- what it does not count (today's behaviour, named so a change is a decision) -------------

    def test_today_the_limits_of_the_fingerprint_are_pinned(self):
        """Each limit is one subTest; the value must stay the same through every one of them, in
        sequence on one tree, so a later change to the command is a decision and not an accident."""
        argv = self.argv
        value = self.fp(argv)

        with self.subTest(limit="an ignored file is not counted"):
            # --exclude-standard: a builder editing an ignored file (build output, local config) isn't caught.
            self.write(".gitignore", "ignored.txt\nbuild/\n")
            value = self.fp(argv)  # the .gitignore itself is untracked, so it counts
            self.write("ignored.txt", "secret change\n")
            self.write("build/out.o", "obj\n")
            self.assertEqual(self.fp(argv), value)

        with self.subTest(limit="an untracked file's mode is not seen"):
            path = self.write("script.sh", "echo hi\n")
            value = self.fp(argv)
            path.chmod(0o755)  # git hash-object hashes contents only
            self.assertEqual(self.fp(argv), value)

        with self.subTest(limit="rewriting a tracked file with the same bytes is no change"):
            self.write("tracked.txt", "one\n")
            self.assertEqual(self.fp(argv), value)

        with self.subTest(limit="an untracked symlink is hashed by its target's contents"):
            self.write("t1", "same\n")
            self.write("t2", "same\n")
            link = self.repo / "link"
            os.symlink("t1", link)
            value = self.fp(argv)
            link.unlink()
            os.symlink("t2", link)  # repointed to other bytes-identical file: unseen
            self.assertEqual(self.fp(argv), value)

        with self.subTest(limit="a dangling untracked symlink still gives a value with exit 0"):
            os.symlink("nowhere", self.repo / "dangling")  # the loop's error is swallowed; fp asserts exit 0 and an id
            self.fp(argv)

        with self.subTest(limit="from a subdirectory a new untracked file elsewhere is not seen"):
            # `git ls-files --others` lists only the current directory's subtree: run it at the top folder.
            (self.repo / "sub").mkdir()
            value = self.fp(argv, cwd=self.repo / "sub")
            self.write("rootnew.txt", "x\n")
            self.assertEqual(self.fp(argv, cwd=self.repo / "sub"), value)

        with self.subTest(limit="before the first commit, staged changes are not seen"):
            # `git diff HEAD` fails with no commit; untracked files still count, staged ones don't.
            bare = self.tmp / "fresh"
            bare.mkdir()
            self.git("init", "-q", "-b", "main", cwd=bare)
            (bare / "a.txt").write_text("a\n")
            before = self.fp(argv, cwd=bare)
            (bare / "a.txt").write_text("b\n")
            self.assertNotEqual(self.fp(argv, cwd=bare), before)
            self.git("add", "a.txt", cwd=bare)
            staged = self.fp(argv, cwd=bare)
            (bare / "a.txt").write_text("c\n")
            self.git("add", "a.txt", cwd=bare)
            self.assertEqual(self.fp(argv, cwd=bare), staged, "a staged change was seen before the first commit")

    # -- it changes nothing ----------------------------------------------------------------------

    def index_bytes(self):
        return (self.repo / ".git" / "index").read_bytes()

    def tree_files(self):
        return sorted(p.relative_to(self.repo).as_posix() for p in self.repo.rglob("*")
                      if p.relative_to(self.repo).parts[0] != ".git")

    def objects(self):
        return sorted(str(p.relative_to(self.repo)) for p in (self.repo / ".git" / "objects").rglob("*") if p.is_file())

    def refs(self):
        return (self.git("rev-parse", "HEAD"), self.git("branch", "--list"), self.git("stash", "list"),
                self.git("for-each-ref"))

    def test_running_it_changes_nothing_a_user_can_see(self):
        """Nothing staged, in the tree, in status, in the object store or in the refs moves."""
        self.write("tracked.txt", "dirty\n")
        self.write("staged.txt", "staged\n")
        self.git("add", "staged.txt")
        self.write("untracked.txt", "u\n")
        self.write("dir/in.txt", "u2\n")
        (self.repo / "other.txt").unlink()
        self.git("status", "--porcelain")  # fresh stat cache: now only the fingerprint could move the index
        index_before, files_before, objects_before, refs_before = (
            self.index_bytes(), self.tree_files(), self.objects(), self.refs())
        staged, cached = self.git("ls-files", "-s"), self.git("diff", "--cached")
        status = self.git("status", "--porcelain=v2", "--untracked-files=all")
        done = subprocess.run(self.argv + [self.command], cwd=self.repo, env=self.env, capture_output=True, text=True)
        self.assertEqual(len(done.stdout.strip().splitlines()), 1, done.stdout)
        self.assertEqual(done.stderr, "")
        self.assertEqual(self.index_bytes(), index_before, "the index bytes changed with a fresh stat cache")
        self.assertEqual(self.tree_files(), files_before, "the command created or removed a file")
        self.assertEqual(self.objects(), objects_before, "an object was written")
        self.assertEqual(self.refs(), refs_before, "HEAD, branches, stash or refs moved")
        self.assertEqual(self.git("ls-files", "-s"), staged)
        self.assertEqual(self.git("diff", "--cached"), cached)
        self.assertEqual(self.git("status", "--porcelain=v2", "--untracked-files=all"), status)

    def test_today_with_a_stale_stat_cache_the_index_file_bytes_do_change(self):
        """FINDING: `git diff HEAD` refreshes the index's stat data on disk, so the skill's sentence
        'changes neither the index nor the tree' is true of staged content and the tree but not of the
        index file byte for byte. A file touched without a content change is enough."""
        self.git("status", "--porcelain")
        os.utime(self.repo / "tracked2.txt", (1, 1))  # same bytes, other mtime
        before, staged = self.index_bytes(), self.git("ls-files", "-s")
        self.fp(self.argv)
        self.assertNotEqual(self.index_bytes(), before)
        self.assertEqual(self.git("ls-files", "-s"), staged, "what is staged moved")


class FingerprintTextTest(unittest.TestCase):
    def test_the_command_has_no_writing_flag(self):
        command = fingerprint_command()
        for flag in [" -w", "--write", "git add", "git stash", "git checkout", "git reset", "update-index"]:
            self.assertNotIn(flag, command, flag)


if __name__ == "__main__":
    unittest.main()
