"""Task 3 of the checked-claims plan: `run-plan`'s rulings file and mechanics. Covers AC-6, AC-7, AC-8, AC-13.

What is pinned, all read out of skills/run-plan/SKILL.md as written:
  * item 1: section 1 step 6 makes `rulings.md`; its path is in each dispatch list (step 3, the step 4
    spec check, step 5, step 6 rounds 1 and 2 and, through "everything step 3 lists", round 3, the qa
    pass, the docs dispatch) and "Resuming" rebuilds it
  * item 2 (AC-7): a ruling that changes what a user sees is tried first, ends `Tried:` or `Read:`, and
    goes to the report's questions
  * item 3 (AC-6): step 7 stages again and checks the brief's tests exist before the gate
  * item 4 (AC-8): step 8 stages the plan file, edits, then `git diff --quiet -- <plan file>`; the order
    is proved in a scratch repo
  * item 5: the number rule's pinned sentence is kept once and a second sentence is added
  * item 6: "No branch switch beside a builder"; item 7: qa reports a missing named test as `[MISSING]`
  * AC-13: section 5 lists exactly four reasons, its whole body is pinned word for word (so a stop added
    inside it, in a list or as a sub-bullet, goes red), and no sentence matching a wide list of stop words
    is outside an allow-list of v3.2.0's sentences plus two restating ones; a mutation test shows each kind
    of change goes red

Rulings named in the tests: "Ruling (Tasks 2 and 3)" (the fingerprint lead-in and the top folder) and
"Ruling (Tasks 2, 3, 6, 7)" (no `$0`, no `$` and a digit in a command added to a skill).

Standard library only. Scratch repos live in temp directories, shared per class; this repo's git state
and the real home directory are never touched.
"""
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_claim_checks as C  # noqa: E402
import test_plan_retro as P  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "run-plan" / "SKILL.md"


def norm(text):
    return re.sub(r"\s+", " ", text)


def read_skill():
    return SKILL.read_text(encoding="utf-8")


def between(text, start_marker, end_markers):
    """From start_marker to the first of end_markers after it (or to the end)."""
    start = text.index(start_marker)
    after = text[start + len(start_marker):]
    ends = [after.index(m) for m in end_markers if m in after]
    return text[start:start + len(start_marker) + min(ends)] if ends else text[start:]


def step(text, n):
    return between(text, "### Step %d:" % n, ["### Step %d:" % (n + 1), "\n## "])


def section1_step6(text):
    return between(text, "6. **Make the rules file.**", ["7. **Check task sizes once.**"])


def section3(text):
    return between(text, "## 3. Shape rules", ["\n## 4."])


def section4_qa_pass(text):
    return between(text, "Then dispatch `the-foundry:qa`", ["### Fix batches"])


def docs_dispatch(text):
    return between(text, "### Docs", ["### Report to the user"])


def report_section(text):
    return between(text, "### Report to the user", ["\n## "])


def section5(text):
    return between(text, "## 5. When to stop and ask", ["\n## 6."])


def section6(text):
    return between(text, "## 6. The build log", ["\n---"])


def resuming_gone_bullet(text):
    return between(text, "- **The work directory is gone**", ["\n---"])


def spec_check_paragraph(text):
    return between(text, "dispatch `the-foundry:qa` in **spec-check", ["When the brief has a **Covers** line, tell qa"])


def step7_before_gate(text):
    return between(step(text, 7), "**Before the gate, stage again.**", ["Run it yourself and read"])


def step8_check_paragraph(text):
    return between(step(text, 8), "**Check that a build-log edit changed something.**", ["\n## "])


def ruling_paragraph(text):
    return between(section6(text), "**A ruling that changes what a user sees**", ["**Resuming.**"])


def flat_sub(text, old, new=""):
    """Replace `old` once, wherever the skill wraps it (any whitespace between its words); None-safe: the
    caller asserts the text changed."""
    return re.sub(r"\s+".join(map(re.escape, old.split())), lambda m: new, text, count=1)


def has(extract, sentence):
    return lambda text: norm(sentence) in norm(extract(text))


# ---- AC-13: sentence splitting, the watched words, the allow-list --------------------------------

FENCE = "```"
UNIT_START = re.compile(r"^\s*(?:[-*]\s|\||\d+\.\s|#)")
SENTENCE_BREAK = re.compile(r"(?<=[.!?:])\s+(?=[A-Z\"'`*(\[])")

# The brief's pattern, widened. Added: other forms of stop, halt, pause, wait, ask; "hold the run";
# "check with the owner"; "their yes", "okay", "go-ahead", "sign-off", "approval", "permission";
# "confirm" and "until". Each was checked to match no sentence in today's text that v3.2.0's text
# lacks, so the list below is v3.2.0's, plus the two R1 sentences of the checked-claims fix batch 1 (see
# the comment on them). Still missed: a stop in other words ("let the owner decide
# first", "don't go on without a reply"); the allow-list pins the wording, not the intent.
WATCHED = re.compile(
    r"\b(?:stop(?:s|ped|ping)?|halt(?:s|ed|ing)?|paus(?:e|es|ed|ing)|ask(?:s|ed|ing)?|wait(?:s|ed|ing)?"
    r"|hold(?:s|ing)? (?:the|this) run|check(?:s|ing)? with (?:the|your) (?:owner|user)"
    r"|(?:their|your|the user's|the owner's) (?:yes|okay|ok|word|go-ahead|approval|say-so)"
    r"|go-ahead|sign-?off|approval|permission|confirm\w*|okay|until)\b",
    re.I,
)


def sentences(text):
    """Split the skill into sentences, robust to re-wrapped lines.

    A unit starts at a blank line, a fence line, or a line that begins a list item (`- `, `* `, `1. `),
    a table row (`|`) or a heading (`#`); every other line continues the unit above it, so moving a
    line break inside a sentence changes nothing. Lines inside a code fence are one unit each. Each
    unit then splits after `.`, `!`, `?` or `:` followed by a space and a capital, quote, backtick,
    asterisk, parenthesis or bracket. Whitespace inside a sentence is collapsed.
    """
    units, cur, in_fence = [], [], False

    def flush():
        if cur:
            units.append(" ".join(cur))
            del cur[:]

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith(FENCE):
            flush()
            in_fence = not in_fence
            continue
        if in_fence:
            flush()
            if stripped:
                units.append(stripped)
            continue
        if not stripped:
            flush()
            continue
        if UNIT_START.match(line):
            flush()
        cur.append(stripped)
    flush()
    out = []
    for unit in units:
        out.extend(p.strip() for p in SENTENCE_BREAK.split(norm(unit)) if p.strip())
    return out


def watched_sentences(text):
    return [s for s in sentences(text) if WATCHED.search(s)]


# Built once from `git show v3.2.0:skills/run-plan/SKILL.md` with watched_sentences, written as literals
# so CI (no tags) needs nothing. Today's text matches the same 33 sentences and the two at the end.
ALLOWED = [
    "**Settle open owner decisions first.** If the plan lists decisions for the user that haven't been answered, ask them all in one numbered message (options, recommendation first) before any code is written.",
    'Nothing else in this skill needs to stop for the user before Task 1.',
    "Don't stop between tasks to ask whether to continue.",
    'The user asked for the plan to run, so run it.',
    'Section 5 lists the only reasons to stop.',
    "Note `git rev-parse --short HEAD`: it's the base the build log names at step 8, and `HEAD` stays the base until then, since builders don't commit.",
    "Stray changes the build log doesn't explain mean the last task wasn't committed, or the user is editing too; ask which before going on.",
    "It prints the brief's path and line count, or says there's no heading for Task N, or stops if N isn't all digits, PLAN or OUT is empty, or the plan can't be read.",
    '- **After round 3,** stop and ask the user (section 5).',
    "Long gates can run in the background; don't start the next task's builder until this one's gate is green.",
    'Local commits only: pushing waits for the user.',
    "The first line stops with a message when there's no merge-base.",
    "The one check you can't just run is one that would be a stop under section 5: the finding waits on the user there, and no fix is built on it meanwhile.",
    "- run-plan [user]: committed before the user's gate had run; the user said to wait for the exit code (Task 6)",
    'Nothing needed correcting: write `- none` in the build log, so the log shows the step ran, and stop there.',
    'A `### Retro` section already in the log (from an early stop) gets the new lines added to it, not a second section.',
    "Find any heading with the same project and run as the one you're about to write, whatever its date, and the lines under it: those are already written (a resumed session, a run that stopped early and went on, or a session that finished first).",
    "A repeat is the same agent or skill with the same kind word as an earlier line in that file (a line this same run wrote before an early stop isn't a repeat of itself).",
    'Shipping waits for their yes, and then the `ship` skill takes it from there.',
    'Every number and every cause in this message comes from a command\'s output or a file you read in this session, the way "Fix batches" asks it of qa\'s findings.',
    'When to stop and ask',
    'Only these stop the run:',
    "Changing or dropping an item of the design's **Done when** list is a stop of this kind.",
    "The one write outside the branch that doesn't stop the run is the retro's append to `~/.foundry/retro.md` (or `FOUNDRY_RETRO_FILE`).",
    'When you do stop, write the retro first (see "Retro" in section 4: the build log\'s section, then the append), put any repeat in the message, ask everything that\'s open in one numbered message, with options, and log the stop in the build log.',
    "The run waits for the answer; don't start other tasks around it unless the user says to.",
    '**The retro picks up where it stopped.** A `### Retro` section in the build log means the step ran up to that point (an early stop wrote it).',
    'Look for one (the agents your session lists as running, or a report file changed in the last few minutes) before dispatching anything; two writers on the branch is worse than a short wait.',
    'Still failing: the next round is R+1 (or a stop, if R was 3).',
    "Check them against the brief, then either carry on from step 4 or discard them with the user's okay.",
    'Stop only for section 5. |',
    'Stop and ask. |',
    '| "I\'ll push so CI can check it" | Pushing waits for the user. |',
    # Fix batch 1, R1 (section 6, "A ruling that changes what a user sees"). Each is allowed because it
    # restates a stop section 5 already has and adds none:
    #  - the first says that trying and logging such a ruling does not stop the run, which is what the
    #    old sentence ("It isn't one of section 5's reasons, so the run goes on.") said, scoped to the
    #    trying and the logging;
    #  - the second points back at section 5's own sentence ("Changing or dropping an item of the design's
    #    **Done when** list is a stop of this kind.") and says nothing section 5 doesn't.
    # R1_SENTENCES below pins both, their order and their place, and that no third stop word joins them.
    "Trying and logging such a ruling doesn't stop the run.",
    "A ruling that changes or drops an item of the design's **Done when** list still stops it, as section 5 says.",
]

R1_SENTENCES = [
    "Trying and logging such a ruling doesn't stop the run.",
    "A ruling that changes or drops an item of the design's **Done when** list still stops it, as section 5 says.",
]

# Section 5's body, normalised for wrapping, word for word (T1). A stop added inside section 5, as a word in a
# list, a sub-bullet or a new sentence, changes this text, and `stop_problems` reports it with the text beside.
SECTION_5_TEXT = (
    "## 5. When to stop and ask Only these stop the run: "
    "- **A fix cap was hit** (three rounds on one task or batch). Bring the failing tests, what was tried, "
    "and two or three ways forward with a recommendation. "
    "- **The plan is wrong in a way that changes what gets built**, and the design doesn't settle it. "
    "When the user's answers leave gaps and you fill them with calls of your own, write those into the design "
    "as yours (\"Calls I made\"), and give them `brainstorm`'s builder check (a cold read by a fresh read-only "
    "agent) before any builder is briefed on them. The user's own answers don't need it. "
    "Changing or dropping an item of the design's **Done when** list is a stop of this kind. "
    "Once the user answers, the design marks the old id dropped (date and why), a changed item takes the next "
    "number, and the plan's **Covers** lines follow, in one commit. A list the architect wrote itself changes "
    "by ruling. "
    "- **Anything irreversible or outside the branch**: production, a migration on real data, deleting anything "
    "that isn't the run's scratch, a push, a merge, a tag, a release. The one write outside the branch that "
    "doesn't stop the run is the retro's append to `~/.foundry/retro.md` (or `FOUNDRY_RETRO_FILE`). "
    "- **A secret or credential** would have to be read, written, or created. "
    "Everything else (an ambiguous brief, a misread test, a task to split, a qa finding to decline) you decide, "
    "log as a ruling, and keep going. A ruling the user can see and reverse costs less than a run parked on a "
    "question. With the helper, when a run ends early inside a task, `<helper> log N --flush` comes first, "
    "then the retro. When you do stop, write the retro first (see \"Retro\" in section 4: the build log's section, "
    "then the append), put any repeat in the message, ask everything that's open in one numbered message, with "
    "options, and log the stop in the build log. The run waits for the answer; don't start other tasks around "
    "it unless the user says to."
)

# Section 5's four reasons, in order (the brief's AC-13 check, read at SKILL.md section 5).
FOUR_REASONS = [
    "A fix cap was hit",
    "The plan is wrong in a way that changes what gets built",
    "Anything irreversible or outside the branch",
    "A secret or credential",
]


def section5_reasons(text):
    return [norm(m) for m in re.findall(r"^- \*\*(.+?)\*\*", section5(text), re.S | re.M)]


def section5_top_bullets(text):
    return len(re.findall(r"^- ", section5(text), re.M))


def stop_problems(text):
    """What is wrong with the skill's stops, as a list of messages (empty: all as at v3.2.0)."""
    problems = []
    if section5_reasons(text) != FOUR_REASONS:
        problems.append("section 5's bold reasons are %r" % (section5_reasons(text),))
    if section5_top_bullets(text) != len(FOUR_REASONS):
        problems.append("section 5 has %d bullets" % section5_top_bullets(text))
    if norm(section5(text)).strip() != SECTION_5_TEXT:
        problems.append("section 5's text is not the pinned text; now: %r; pinned: %r"
                        % (norm(section5(text)).strip(), SECTION_5_TEXT))
    allowed = {}
    for s in ALLOWED:
        allowed[s] = allowed.get(s, 0) + 1
    seen = {}
    for s in watched_sentences(text):
        seen[s] = seen.get(s, 0) + 1
        if seen[s] > allowed.get(s, 0):
            problems.append("a stop-like sentence not in the allow-list: %r" % s)
    return problems


# ---- the scratch repo for step 8's order ----------------------------------------------------------

class ScratchPlanRepo:
    """One repo per class; each test works in its own copy of it (a file copy, no git start)."""

    @classmethod
    def build(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="run-plan-mech-")).resolve()
        cls.env = {
            "PATH": os.environ["PATH"],
            "HOME": str(cls.tmp),
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_SYSTEM": "/dev/null",
            "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com",
        }
        cls.base = cls.tmp / "base"
        cls.base.mkdir()
        cls.git(cls.base, "init", "-q", "-b", "main")
        (cls.base / "plan.md").write_text("# Plan\n\n## Build log\n- Task 1: complete\n", encoding="utf-8")
        cls.git(cls.base, "add", "-A")
        cls.git(cls.base, "commit", "-q", "-m", "base")

    @classmethod
    def git(cls, cwd, *args):
        return subprocess.run(["git", *args], cwd=str(cwd), env=cls.env, capture_output=True, text=True)

    def fresh(self, name):
        dest = self.tmp / name
        shutil.copytree(self.base, dest)
        return dest


def diff_quiet_argv(text):
    """The skill's own `git diff --quiet -- <plan file>` command, with the plan file filled in."""
    m = re.search(r"`(git diff --quiet -- <plan file>)`", step8_check_paragraph(text))
    assert m, "no `git diff --quiet -- <plan file>` in step 8"
    return shlex.split(m.group(1).replace("<plan file>", "plan.md"))


def append_line_once(repo, line):
    """The edit `run-plan` makes: add the line unless it's already there."""
    path = repo / "plan.md"
    body = path.read_text(encoding="utf-8")
    if line not in body.splitlines():
        path.write_text(body + line + "\n", encoding="utf-8")


# ---- tests -----------------------------------------------------------------------------------------

class RulingsFileTest(unittest.TestCase):
    """Item 1: the rulings file, its path in every dispatch list, and the rebuild when the work dir is gone."""

    @classmethod
    def setUpClass(cls):
        cls.text = read_skill()

    def test_section_1_step_6_makes_rulings_md_beside_the_rules_file(self):
        step6 = norm(section1_step6(self.text))
        self.assertIn("Make `<work dir>/rulings.md` beside the rules file.", step6)

    def test_each_ruling_logged_in_decisions_is_appended_there_in_the_same_words_at_the_same_time(self):
        step6 = norm(section1_step6(self.text))
        self.assertIn("Each ruling you write to the build log's Decisions goes into this file in the same words, "
                      "at the same time.", step6)

    def test_every_dispatch_points_at_it_and_the_ruling_wins_line_is_given(self):
        """Ruling (the run): where the brief and a ruling disagree, the ruling wins."""
        step6 = norm(section1_step6(self.text))
        self.assertIn("Every dispatch points at it too, with this line: "
                      "\"Where the brief and a ruling disagree, the ruling wins.\"", step6)

    def test_step_3_list_has_the_rulings_path_and_the_ruling_wins_line(self):
        step3 = norm(step(self.text, 3))
        self.assertIn("- the rulings file path: \"Where the brief and a ruling disagree, the ruling wins.\"", step3)

    def test_step_3_rulings_bullet_sits_between_the_rules_file_bullet_and_the_plan_sections_bullet(self):
        step3 = norm(step(self.text, 3))
        a = step3.index("- the rules file path")
        b = step3.index("- the rulings file path")
        c = step3.index("- plan sections the brief cites")
        self.assertTrue(a < b < c, (a, b, c))

    def test_step_4_spec_check_dispatch_carries_the_rulings_path(self):
        para = norm(spec_check_paragraph(self.text))
        self.assertIn("the builder's report, the package, and the rulings file path.", para)

    def test_step_5_test_engineer_dispatch_carries_the_rulings_path_and_the_ruling_wins_line(self):
        step5 = norm(step(self.text, 5))
        self.assertIn("Give it the rulings file path too: \"Where the brief and a ruling disagree, the ruling wins.\"",
                      step5)

    def test_step_5_still_hands_over_the_rules_file_and_the_testing_strategy_by_heading(self):
        step5 = norm(step(self.text, 5))
        self.assertIn("the rules file, and the plan's Testing Strategy section by heading", step5)

    def test_step_6_rounds_1_and_2_resend_the_rulings_path_which_has_grown(self):
        step6 = norm(step(self.text, 6))
        self.assertIn("the tests to re-run, and the rulings file path, which has grown since the last dispatch.", step6)

    def test_step_6_round_3_gets_the_rulings_path_through_everything_step_3_lists(self):
        step6 = norm(step(self.text, 6))
        self.assertIn("with everything step 3 lists", step6)
        # ...and step 3's list is where the path is.
        self.assertIn("the rulings file path", norm(step(self.text, 3)))

    def test_qa_pass_dispatch_carries_the_rulings_path(self):
        qa = norm(section4_qa_pass(self.text))
        self.assertIn("the package, the design section, the plan, the rulings file path, and the build log's "
                      "parked items to triage.", qa)

    def test_docs_dispatch_carries_the_rulings_path(self):
        docs = norm(docs_dispatch(self.text))
        self.assertIn("Dispatch `the-foundry:docs` with the design section, the plan, the build log, and the "
                      "rulings file path.", docs)

    def test_resuming_with_the_work_dir_gone_rebuilds_rulings_md_from_the_build_logs_rulings(self):
        bullet = norm(resuming_gone_bullet(self.text))
        self.assertIn("rebuild the brief and rules from the plan and `rulings.md` from the build log's rulings", bullet)

    def test_every_dispatch_list_the_brief_names_mentions_rulings(self):
        """One count, so a dropped list shows by name: the seven places each hold 'rulings'."""
        places = {
            "section 1 step 6": section1_step6(self.text),
            "step 3": step(self.text, 3),
            "step 4 spec check": spec_check_paragraph(self.text),
            "step 5": step(self.text, 5),
            "step 6": step(self.text, 6),
            "qa pass": section4_qa_pass(self.text),
            "docs": docs_dispatch(self.text),
            "resuming": resuming_gone_bullet(self.text),
        }
        missing = [name for name, body in places.items() if "rulings" not in body]
        self.assertEqual(missing, [])

    def test_the_rules_file_path_is_still_in_the_step_3_list(self):
        self.assertIn("- the rules file path", norm(step(self.text, 3)))


class UserVisibleRulingTest(unittest.TestCase):
    """Item 2 (AC-7): a ruling that changes what a user sees is tried first, ends Tried/Read, and is a question."""

    @classmethod
    def setUpClass(cls):
        cls.text = read_skill()
        cls.para = norm(ruling_paragraph(cls.text))

    def test_AC_7_the_paragraph_names_what_counts_as_something_a_user_sees(self):
        self.assertIn("(output text, accepted input such as a grammar or a flag, a default, an error message, "
                      "an exit code)", self.para)

    def test_AC_7_it_is_tried_by_hand_or_the_reference_the_design_names_before_it_is_logged(self):
        self.assertIn("is tried before it's logged: run the case by hand, or read the reference the design names.",
                      self.para)

    def test_AC_7_its_line_ends_tried_with_the_command_and_what_it_showed_or_read_with_the_reference(self):
        self.assertIn("Its line ends `Tried: <command and what it showed>` or `Read: <reference>`.", self.para)

    def test_AC_7_it_goes_into_the_final_reports_questions_as_well_as_decisions(self):
        self.assertIn("It goes into the final report's questions as well as Decisions.", self.para)

    def test_AC_7_the_report_to_the_user_questions_bullet_names_them_with_their_endings(self):
        report = norm(report_section(self.text))
        self.assertIn("- questions only the user can answer, numbered, with options and a recommendation; "
                      "each ruling that changes what a user sees is one of them, with its `Tried:` or `Read:` ending",
                      report)

    def test_AC_7_it_is_not_a_stop_and_the_run_goes_on(self):
        """R1: trying and logging doesn't stop the run, and a Done when change still stops it as section 5 says."""
        self.assertIn(" ".join(R1_SENTENCES), self.para)
        self.assertEqual(section5_reasons(self.text), FOUR_REASONS)

    def test_R1_the_blanket_leave_is_gone(self):
        """R1: the old closing sentence read as leave to carry on past a stop section 5 requires."""
        self.assertNotIn("It isn't one of section 5's reasons, so the run goes on.", norm(self.text))

    def test_R1_the_two_sentences_close_the_paragraph_in_order_and_hold_it_once(self):
        para = norm(ruling_paragraph(self.text)).strip()
        self.assertTrue(para.endswith(" ".join(R1_SENTENCES)), para[-200:])
        self.assertEqual(norm(self.text).count(R1_SENTENCES[0]), 1)
        self.assertEqual(norm(self.text).count(R1_SENTENCES[1]), 1)

    def test_R1_the_second_sentence_restates_section_5s_done_when_stop_and_adds_none(self):
        """Why the allow-list takes both: the stop the second names is section 5's own, in section 5's words,
        and its only watched words are `stops` (the verb section 5 already uses) and nothing else."""
        s5 = norm(section5(self.text))
        self.assertIn("Changing or dropping an item of the design's **Done when** list is a stop of this kind.", s5)
        second = R1_SENTENCES[1]
        self.assertIn("an item of the design's **Done when** list", second)
        self.assertIn("as section 5 says", second)
        self.assertEqual([m.group(0).lower() for m in WATCHED.finditer(second)], ["stops"])
        self.assertEqual([m.group(0).lower() for m in WATCHED.finditer(R1_SENTENCES[0])], ["stop"])
        self.assertIn("doesn't stop", R1_SENTENCES[0])

    def test_R1_dropping_either_sentence_turns_this_pin_red(self):
        for gone in R1_SENTENCES:
            with self.subTest(gone=gone):
                mutated = flat_sub(self.text, gone)
                self.assertNotEqual(mutated, self.text)
                self.assertNotIn(" ".join(R1_SENTENCES), norm(ruling_paragraph(mutated)))

    def test_R1_the_only_watched_sentences_the_paragraph_holds_are_those_two(self):
        """No third stop or ask word joined the paragraph."""
        self.assertEqual(watched_sentences(ruling_paragraph(self.text)), R1_SENTENCES)

    def test_AC_7_the_paragraph_sits_in_section_6_before_resuming(self):
        s6 = section6(self.text)
        self.assertLess(s6.index("**A ruling that changes what a user sees**"), s6.index("**Resuming.**"))


class BeforeTheGateTest(unittest.TestCase):
    """Item 3 (AC-6): stage again before the gate and check the brief's tests exist."""

    @classmethod
    def setUpClass(cls):
        cls.text = read_skill()
        cls.para = norm(step7_before_gate(cls.text))

    def test_AC_6_it_runs_git_status_short_then_stages_new_files_exactly_as_step_4_does(self):
        self.assertIn("Run `git status --short`, then stage new files exactly as step 4 says "
                      "(when the rules say something is never committed, stage the rest by name),", self.para)

    def test_R6_the_old_wording_that_could_read_as_staging_the_never_commit_files_is_gone(self):
        self.assertNotIn("by name for anything the rules say never to commit", norm(self.text))
        self.assertNotIn("git add", self.para)

    def test_R6_a_missing_test_going_back_is_not_a_fix_round(self):
        self.assertIn("missing goes back to whoever was to write it, before the gate runs. That isn't a fix round.",
                      self.para)
        staging = self.para.split("**The spec check, when the task had a copy.**")[0]
        self.assertTrue(staging.rstrip().endswith("That isn't a fix round."))

    def test_R6_the_new_words_add_no_stop_or_ask(self):
        added = ("(when the rules say something is never committed, stage the rest by name), "
                 "That isn't a fix round.")
        self.assertEqual(WATCHED.findall(added), [])

    def test_AC_6_the_reason_is_a_test_file_written_in_step_5_being_tracked_when_the_gate_runs(self):
        self.assertIn("so a test file written in step 5 is tracked when the gate runs.", self.para)

    def test_AC_6_it_checks_that_every_test_the_brief_names_exists_and_sends_a_missing_one_back(self):
        self.assertIn("Then check that every test the brief names exists. One that's missing goes back to "
                      "whoever was to write it, before the gate runs.", self.para)

    def test_AC_6_it_comes_before_the_gate_command_in_step_7(self):
        step7 = step(self.text, 7)
        self.assertLess(step7.index("**Before the gate, stage again.**"), step7.index("set -o pipefail"))

    def test_AC_6_it_points_back_to_step_4_and_does_not_keep_a_second_copy_of_the_staging_command(self):
        self.assertNotIn("git add", self.para)
        step4 = norm(step(self.text, 4))
        self.assertIn("git add -A", step4)
        self.assertIn("get staged by name instead (`git add <paths>`)", step4)

    def test_AC_6_step_5_still_says_a_test_round_writes_tests_so_there_are_files_to_stage(self):
        self.assertIn("It writes tests only", norm(step(self.text, 5)))


class BuildLogEditCheckTest(ScratchPlanRepo, unittest.TestCase):
    """Item 4 (AC-8): stage the plan file, edit, then `git diff --quiet -- <plan file>` before staging anything else."""

    NEW_LINE = "- Task 2: complete; AC-1"

    @classmethod
    def setUpClass(cls):
        cls.build()
        cls.text = read_skill()
        cls.para = norm(step8_check_paragraph(cls.text))
        cls.argv = diff_quiet_argv(cls.text)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # -- the text
    def test_AC_8_it_holds_for_every_commit_that_carries_the_build_log(self):
        self.assertIn("This holds for every commit that carries the build log: a task's, a fix batch's, "
                      "the docs commit.", self.para)

    def test_AC_8_the_order_is_stage_the_plan_file_then_edit_then_diff_quiet_before_staging_anything_else(self):
        p = self.para
        stage = p.index("Stage the plan file first (`git add -- <plan file>`)")
        edit = p.index("make the edit")
        diff = p.index("run `git diff --quiet -- <plan file>`")
        anything = p.index("before staging anything else")
        self.assertTrue(stage < edit < anything < diff, (stage, edit, anything, diff))

    def test_AC_8_exit_0_means_the_edit_changed_nothing_so_say_so_and_make_no_commit_for_the_build_log_alone(self):
        self.assertIn("Exit 0 means the edit changed nothing, because the line was already there: say so in your "
                      "one-line narration. Don't make a commit for that edit alone. Anything else already staged "
                      "in the plan file (an earlier ruling) is a real change, and is committed as usual.", self.para)

    def test_R3_step_8_gives_one_order_and_its_opening_defers_to_the_check(self):
        """R3: the opening paragraph used to say replace, then stage the files and the plan; the check says stage the
        plan file first, then edit. Now the opening defers, and the staging of the task's files comes after."""
        s8 = norm(step(self.text, 8))
        self.assertIn("Replace the task's progress line with its `complete` line (section 6), in the order the check "
                      "below gives. Then stage the task's files and the plan, and commit them together with a subject "
                      "that starts `Task N:`.", s8)
        self.assertNotIn("(section 6), stage the task's files and the plan", s8)
        defers = s8.index("in the order the check below gives")
        stage_files = s8.index("Then stage the task's files and the plan")
        check_stage = s8.index("Stage the plan file first (`git add -- <plan file>`)")
        self.assertTrue(defers < stage_files < check_stage, (defers, stage_files, check_stage))

    def test_R3_the_exit_0_sentence_no_longer_forbids_a_commit_that_carries_an_earlier_staged_ruling(self):
        self.assertNotIn("don't make a commit whose only change would be the build log", norm(self.text))
        self.assertIn("Don't make a commit for that edit alone.", self.para)
        self.assertIn("is a real change, and is committed as usual.", self.para)

    def test_R3_the_new_sentences_add_no_stop_or_ask(self):
        added = ("Don't make a commit for that edit alone. Anything else already staged in the plan file "
                 "(an earlier ruling) is a real change, and is committed as usual.")
        self.assertEqual(WATCHED.findall(added), [])

    def test_R3_exit_0_with_an_earlier_ruling_staged_still_leaves_something_to_commit(self):
        """The case the new sentence names: an earlier ruling is staged in the plan file and the edit adds
        nothing. `git diff --quiet -- <plan file>` says exit 0 (the edit changed nothing), and the staged
        ruling is still a change in the index, so the commit is not empty."""
        repo = self.fresh("ruling-staged")
        append_line_once(repo, "- Ruling (Task 1): an earlier ruling")
        self.assertEqual(self.git(repo, "add", "--", "plan.md").returncode, 0)
        append_line_once(repo, "- Ruling (Task 1): an earlier ruling")        # the edit: the line is there
        self.assertEqual(self.git(repo, *self.argv[1:]).returncode, 0, "the edit changed nothing")
        self.assertEqual(self.git(repo, "diff", "--cached", "--quiet", "--", "plan.md").returncode, 1,
                         "an earlier staged ruling is a real change the commit carries")

    def test_R3_exit_0_with_nothing_else_staged_leaves_nothing_to_commit(self):
        repo = self.fresh("nothing-staged")
        self.assertEqual(self.git(repo, "add", "--", "plan.md").returncode, 0)
        append_line_once(repo, "- Task 1: complete")                           # already there from the base commit
        self.assertEqual(self.git(repo, *self.argv[1:]).returncode, 0)
        self.assertEqual(self.git(repo, "diff", "--cached", "--quiet", "--", "plan.md").returncode, 0,
                         "nothing is staged: this is the commit that would only hold the build log")

    def test_AC_8_exit_1_means_it_landed_and_exit_0_with_the_line_missing_means_redo(self):
        self.assertIn("Exit 1 means the edit landed. If the line isn't there and the exit is 0 anyway, the edit "
                      "missed: redo it.", self.para)

    def test_AC_8_the_command_has_no_dollar_digit_token(self):
        """Ruling (Tasks 2, 3, 6, 7): no `$0` or `$` and a digit in a command a task adds."""
        for chunk in (step7_before_gate(self.text), step8_check_paragraph(self.text), ruling_paragraph(self.text)):
            self.assertIsNone(re.search(r"\$(\d|\{\d)", chunk), chunk)

    # -- the order, proved in a scratch repo
    def test_AC_8_plan_staged_then_an_edit_that_adds_a_line_gives_exit_1(self):
        repo = self.fresh("adds")
        self.assertEqual(self.git(repo, "add", "--", "plan.md").returncode, 0)
        append_line_once(repo, self.NEW_LINE)
        self.assertEqual(self.git(repo, *self.argv[1:]).returncode, 1)

    def test_AC_8_plan_staged_then_an_edit_that_changes_nothing_gives_exit_0(self):
        repo = self.fresh("same")
        append_line_once(repo, self.NEW_LINE)           # an earlier edit, already in the plan...
        self.assertEqual(self.git(repo, "add", "--", "plan.md").returncode, 0)   # ...and staged first
        append_line_once(repo, self.NEW_LINE)           # the same edit again: the line is there
        self.assertEqual(self.git(repo, *self.argv[1:]).returncode, 0)

    def test_AC_8_without_staging_first_an_earlier_unstaged_edit_makes_exit_1_though_the_new_edit_changed_nothing(self):
        repo = self.fresh("unstaged")
        append_line_once(repo, "- Task 1: progress line")   # earlier edit, never staged
        append_line_once(repo, "- Task 1: progress line")   # the new edit changes nothing
        self.assertEqual(self.git(repo, *self.argv[1:]).returncode, 1)  # the false alarm the order prevents

    def test_AC_8_with_staging_first_the_same_earlier_edit_gives_the_right_exit_0(self):
        repo = self.fresh("staged-first")
        append_line_once(repo, "- Task 1: progress line")
        self.assertEqual(self.git(repo, "add", "--", "plan.md").returncode, 0)
        append_line_once(repo, "- Task 1: progress line")
        self.assertEqual(self.git(repo, *self.argv[1:]).returncode, 0)

    def test_AC_8_a_staged_new_line_then_a_real_new_edit_still_shows_exit_1_after_an_earlier_staged_one(self):
        repo = self.fresh("both")
        append_line_once(repo, "- Task 1: progress line")
        self.assertEqual(self.git(repo, "add", "--", "plan.md").returncode, 0)
        append_line_once(repo, self.NEW_LINE)
        self.assertEqual(self.git(repo, *self.argv[1:]).returncode, 1)

    def test_AC_8_the_extracted_command_is_the_diff_quiet_form_against_the_plan_file_only(self):
        self.assertEqual(self.argv, ["git", "diff", "--quiet", "--", "plan.md"])


class FingerprintRulingTest(ScratchPlanRepo, unittest.TestCase):
    """Ruling (Tasks 2 and 3): the fingerprint lead-in is reworded and says to run from the top folder."""

    @classmethod
    def setUpClass(cls):
        cls.build()
        cls.text = read_skill()
        (cls.base / "sub").mkdir()
        (cls.base / "sub" / "keep.txt").write_text("k\n", encoding="utf-8")
        cls.git(cls.base, "add", "-A")
        cls.git(cls.base, "commit", "-q", "-m", "sub")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_the_lead_in_says_the_command_leaves_what_is_staged_and_the_working_tree_as_they_are(self):
        late = norm(C.late_paragraph(self.text))
        self.assertIn("prints one value, and leaves what's staged and the working tree as they are.", late)

    def test_the_lead_in_no_longer_claims_neither_the_index_nor_the_tree_changes(self):
        self.assertNotIn("changes neither the index nor the tree", norm(self.text))

    def test_the_lead_in_says_to_run_it_from_the_top_folder_and_why(self):
        late = norm(C.late_paragraph(self.text))
        self.assertIn("Run it from the repo's top folder, since from a subfolder it misses a new untracked file "
                      "elsewhere:", late)

    def test_run_from_a_subfolder_the_fingerprint_misses_a_new_untracked_file_elsewhere(self):
        """The ruling's claim, shown: the same new file changes the value from the top folder, not from sub/."""
        command = C.fingerprint_command(self.text)

        def value(cwd):
            done = subprocess.run(["bash", "-c", command], cwd=str(cwd), env=self.env, capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            return done.stdout.strip()

        repo = self.fresh("fp")
        top_before, sub_before = value(repo), value(repo / "sub")
        (repo / "new-elsewhere.txt").write_text("n\n", encoding="utf-8")
        self.assertNotEqual(value(repo), top_before)
        self.assertEqual(value(repo / "sub"), sub_before)


class NumberRuleAndShapeTest(unittest.TestCase):
    """Items 5, 6 and 7."""

    @classmethod
    def setUpClass(cls):
        cls.text = read_skill()

    def test_the_pinned_number_sentence_is_kept_once_for_REPORT_PIN(self):
        self.assertEqual(P.fold(self.text).count(P.REPORT_PIN), 1)

    def test_the_number_rule_is_extended_to_build_log_lines_right_after_the_pinned_sentence(self):
        report = norm(report_section(self.text))
        self.assertIn(P.REPORT_PIN + " The same goes for a number in a build-log line.", report)

    def test_a_total_is_counted_from_its_rows_in_this_session_not_copied_from_a_line_that_states_one(self):
        report = norm(report_section(self.text))
        self.assertIn("A total is counted from its rows in this session, not copied from a line that already "
                      "states one.", report)

    def test_the_number_rule_still_opens_with_every_number_and_every_cause(self):
        self.assertIn("Every number and every cause in this message comes from a command's output",
                      norm(report_section(self.text)))

    def test_shape_rules_has_no_branch_switch_beside_a_builder(self):
        shape = norm(section3(self.text))
        self.assertIn("- **No branch switch beside a builder.** Never switch branches in the response that starts a "
                      "builder. Switch, check `git branch --show-current`, then dispatch in a later response.", shape)

    def test_the_qa_pass_tells_qa_to_find_every_named_test_and_report_a_missing_one_as_MISSING(self):
        qa = norm(section4_qa_pass(self.text))
        self.assertIn("Tell qa to find every test the plan names (in its Verify lines and its Testing Strategy) "
                      "and to report one that doesn't exist as `[MISSING]`.", qa)


class StopListPinTest(unittest.TestCase):
    """AC-13: section 5's reasons are the four, and the skill's stop-like sentences are v3.2.0's."""

    @classmethod
    def setUpClass(cls):
        cls.text = read_skill()

    def test_AC_13_section_5_bold_reasons_are_exactly_the_four_in_order(self):
        self.assertEqual(section5_reasons(self.text), FOUR_REASONS)

    def test_AC_13_section_5_has_four_bullets_and_no_unbolded_fifth(self):
        self.assertEqual(section5_top_bullets(self.text), 4)

    def test_AC_13_the_heading_and_opening_of_section_5_are_unchanged(self):
        s5 = norm(section5(self.text))
        self.assertTrue(s5.startswith("## 5. When to stop and ask Only these stop the run:"), s5[:80])

    def test_AC_13_every_stop_like_sentence_is_in_the_v3_2_0_allow_list(self):
        self.assertEqual(stop_problems(self.text), [])

    def test_AC_13_the_allow_list_has_35_sentences_and_each_matches_the_watched_words(self):
        """v3.2.0's 33, plus the two R1 sentences (each restates section 5's Done when stop)."""
        self.assertEqual(len(ALLOWED), 35)
        self.assertEqual(ALLOWED[-2:], R1_SENTENCES)
        self.assertEqual([s for s in ALLOWED if not WATCHED.search(s)], [])

    def test_T1_section_5_is_pinned_word_for_word_and_the_pin_is_the_text_beside_the_failure(self):
        """T1: the whole body of section 5, normalised for wrapping. A failure shows both texts."""
        self.assertEqual(norm(section5(self.text)).strip(), SECTION_5_TEXT)
        self.assertTrue(SECTION_5_TEXT.startswith("## 5. When to stop and ask Only these stop the run: "))

    def test_T1_the_pinned_text_holds_the_four_reasons_and_nothing_else_a_list_could_gain(self):
        self.assertEqual(SECTION_5_TEXT.count("- **"), 4)
        self.assertIn("a push, a merge, a tag, a release. The one write", SECTION_5_TEXT)

    def test_AC_13_today_the_skill_has_exactly_the_allow_listed_sentences(self):
        """Not only 'no extra': none was dropped either, so a deleted stop shows (and the list gets edited)."""
        self.assertEqual(sorted(watched_sentences(self.text)), sorted(ALLOWED))

    def test_AC_13_the_widened_words_catch_phrasings_the_brief_pattern_misses(self):
        brief = re.compile(r"\bstop\b|\bask (the )?user\b|\bwait for the user\b", re.I)
        for sentence in ["Pause for the owner's okay.", "Hold the run until they reply.",
                         "Check with the owner first.", "Wait for their yes.", "Get the owner's sign-off."]:
            with self.subTest(sentence=sentence):
                self.assertIsNone(brief.search(sentence))
                self.assertTrue(WATCHED.search(sentence))

    def test_AC_13_the_split_is_the_same_when_lines_are_re_wrapped(self):
        """Moving a line break to another space inside a paragraph, list item or table row changes nothing."""
        lines, out, in_fence, started, k = self.text.split("\n"), [], False, False, 0
        for line in lines:
            if line.startswith("## "):
                started = True
            if line.startswith(FENCE):
                in_fence = not in_fence
            if started and not in_fence and not line.startswith(FENCE) and not UNIT_START.match(line) and line.strip():
                indent = line[:len(line) - len(line.lstrip())]
                words = line.strip().split(" ")
                rebuilt = [indent]
                for i, w in enumerate(words):
                    k += 1
                    # break before every third word that starts with a letter (never before `-`, `|`, `#`, a digit)
                    if i > 0 and k % 3 == 0 and w[:1].isalpha():
                        rebuilt.append("\n  " + w)
                    else:
                        rebuilt.append(w if i == 0 else " " + w)
                line = "".join(rebuilt)
            out.append(line)
        rewrapped = "\n".join(out)
        self.assertNotEqual(rewrapped, self.text)
        self.assertEqual(sentences(rewrapped), sentences(self.text))
        self.assertEqual(stop_problems(rewrapped), [])


class StopListMutationTest(unittest.TestCase):
    """AC-13: each kind of change turns the check red; harmless changes don't."""

    @classmethod
    def setUpClass(cls):
        cls.text = read_skill()

    def red(self, mutated):
        self.assertNotEqual(mutated, self.text, "the mutation changed nothing")
        return stop_problems(mutated)

    def insert_after(self, anchor, extra):
        self.assertEqual(self.text.count(anchor), 1, anchor)
        return self.text.replace(anchor, anchor + extra)

    def test_the_unmutated_text_is_green(self):
        self.assertEqual(stop_problems(self.text), [])

    def test_a_stop_sentence_added_in_step_2_turns_it_red(self):
        mutated = self.insert_after("Narrate each step in one short line; the build log and git carry the detail.",
                                    " Stop and ask the user before each task.")
        self.assertTrue(self.red(mutated))

    def test_a_stop_sentence_added_at_the_end_of_the_file_turns_it_red(self):
        self.assertTrue(self.red(self.text + "\nPause here for the owner's okay.\n"))

    def test_a_stop_sentence_in_the_new_task_3_text_turns_it_red(self):
        mutated = self.insert_after("Then check that every test the brief names exists.", " Wait for the user if one is missing.")
        self.assertTrue(self.red(mutated))

    def test_a_stop_sentence_wrapped_over_three_lines_turns_it_red(self):
        mutated = self.text + "\nHold the\nrun until\nthe owner replies.\n"
        self.assertTrue(self.red(mutated))

    def test_a_stop_as_a_new_bullet_in_shape_rules_turns_it_red(self):
        mutated = self.insert_after("then dispatch in a later response.", "\n- **Check in.** Check with the owner after each task.")
        self.assertTrue(self.red(mutated))

    def test_a_stop_as_a_new_table_row_in_red_flags_turns_it_red(self):
        mutated = self.text.rstrip("\n") + "\n| \"It's risky\" | Hold the run and ask. |\n"
        self.assertTrue(self.red(mutated))

    def test_each_widened_phrasing_added_anywhere_turns_it_red(self):
        for extra in ["Wait for their yes.", "Get the owner's sign-off.", "Pause for the owner.",
                      "Halt the run.", "Hold the run.", "Get a go-ahead first.", "Confirm with the owner.",
                      "Check with the owner.", "Continue only once they say so, and not until then."]:
            with self.subTest(extra=extra):
                mutated = self.insert_after("Narrate each step in one short line; the build log and git carry the detail.",
                                            " " + extra)
                self.assertTrue(self.red(mutated))

    def test_a_stop_added_to_an_existing_allowed_sentence_turns_it_red(self):
        mutated = self.text.replace("Don't stop between tasks to ask whether to continue.",
                                    "Don't stop between tasks to ask whether to continue, except to wait for the owner.")
        self.assertTrue(self.red(mutated))

    def test_a_duplicate_of_an_allowed_stop_sentence_turns_it_red(self):
        mutated = self.text + "\nOnly these stop the run:\n"
        self.assertTrue(self.red(mutated))

    def test_a_fifth_bold_reason_in_section_5_turns_it_red(self):
        mutated = self.insert_after("- **A secret or credential** would have to be read, written, or created.",
                                    "\n- **The owner asked to review** the plan first.")
        problems = self.red(mutated)
        self.assertTrue(any("bold reasons" in p for p in problems), problems)

    def test_a_fifth_reason_without_bold_in_section_5_turns_it_red(self):
        mutated = self.insert_after("- **A secret or credential** would have to be read, written, or created.",
                                    "\n- A task touching billing.")
        problems = self.red(mutated)
        self.assertTrue(any("bullets" in p for p in problems), problems)

    def test_reordering_two_reasons_turns_it_red(self):
        a = "- **A fix cap was hit** (three rounds on one task or batch)."
        b = "- **A secret or credential** would have to be read, written, or created."
        self.assertIn(a, self.text)
        self.assertIn(b, self.text)
        mutated = self.text.replace(a, "@@A@@").replace(b, a).replace("@@A@@", b)
        problems = self.red(mutated)
        self.assertTrue(any("bold reasons" in p for p in problems), problems)

    def test_rewording_a_reason_turns_it_red(self):
        for old, new in [("**A fix cap was hit**", "**A fix cap is hit**"),
                         ("**A secret or credential**", "**A secret, or a credential**"),
                         ("**Anything irreversible or outside the branch**", "**Anything irreversible**")]:
            with self.subTest(old=old):
                mutated = self.text.replace(old, new)
                problems = self.red(mutated)
                self.assertTrue(any("bold reasons" in p for p in problems), problems)

    def test_removing_a_reason_turns_it_red(self):
        mutated = self.text.replace("- **A secret or credential** would have to be read, written, or created.", "")
        self.assertTrue(self.red(mutated))

    def test_T1_a_stop_added_to_the_end_of_section_5s_list_turns_it_red(self):
        """T1 (reviewer's first change): ", a change to CI config, a failing lint run" after "a tag, a release".
        It holds no stop word, and section 5 opens "Only these stop the run:", so it is a new stop."""
        self.assertEqual(self.text.count("a tag, a release."), 1)
        mutated = self.text.replace("a tag, a release.", "a tag, a release, a change to CI config, a failing lint run.")
        self.assertEqual(watched_sentences(mutated), watched_sentences(self.text),
                         "the mutation must hold no watched word, or the old check would see it")
        problems = self.red(mutated)
        self.assertTrue(any("section 5's text is not the pinned text" in p for p in problems), problems)

    def test_T1_an_indented_sub_bullet_under_a_section_5_bullet_turns_it_red(self):
        """T1 (reviewer's second change): a sub-bullet is not a top bullet and holds no stop word."""
        anchor = "- **A secret or credential** would have to be read, written, or created."
        mutated = self.insert_after(anchor, "\n  - **A flaky test** that fails twice on the gate.")
        self.assertEqual(watched_sentences(mutated), watched_sentences(self.text))
        self.assertEqual(section5_top_bullets(mutated), 4, "the old bullet count can't see a sub-bullet")
        self.assertEqual(section5_reasons(mutated), FOUR_REASONS + [], "nor can the bold-reasons check, which reads line starts")
        problems = self.red(mutated)
        self.assertTrue(any("section 5's text is not the pinned text" in p for p in problems), problems)

    def test_T1_a_sub_bullet_under_the_first_bullet_and_a_changed_word_also_turn_it_red(self):
        mutated = self.insert_after("Bring the failing\n  tests, what was tried, and two or three ways forward with a recommendation.",
                                    "\n  - **A slow gate** that runs past ten minutes.")
        self.assertTrue(self.red(mutated))
        for old, new in [("three rounds on one task", "four rounds on one task"), ("keep going", "carry on"),
                         ("Only these stop the run:", "These stop the run:")]:
            with self.subTest(old=old):
                self.assertIn(old, norm(section5(self.text)))
                mutated = re.sub(r"\s+".join(map(re.escape, old.split())), new, self.text, count=1)
                self.assertTrue(self.red(mutated))

    def test_T1_a_re_wrap_of_section_5_stays_green(self):
        start = self.text.index("## 5. When to stop and ask")
        end = self.text.index("\n## 6.")
        body = self.text[start:end]
        first_line = body.index("\n")
        rewrapped = body[:first_line] + re.sub(r"(?<=[a-z,]) (?=[a-z(])", "\n   ", body[first_line:], count=40)
        self.assertNotEqual(rewrapped, body)
        mutated = self.text[:start] + rewrapped + self.text[end:]
        self.assertEqual(self.red(mutated), [])

    def test_T1_the_failure_message_carries_the_text_beside_the_pin(self):
        mutated = self.text.replace("a tag, a release.", "a tag, a release, a failing lint run.", 1)
        problem = [p for p in self.red(mutated) if "section 5's text" in p][0]
        self.assertIn("a failing lint run", problem)
        self.assertIn("a tag, a release. The one write", problem)

    def test_a_harmless_sentence_added_leaves_it_green(self):
        mutated = self.insert_after("Narrate each step in one short line; the build log and git carry the detail.",
                                    " Keep each line plain.")
        self.assertEqual(self.red(mutated), [])

    def test_a_re_wrapped_stop_sentence_that_is_allowed_leaves_it_green(self):
        old = "Don't stop between tasks to ask whether to continue."
        mutated = self.text.replace(old, "Don't stop between\n   tasks to ask\n   whether to continue.")
        self.assertEqual(self.red(mutated), [])


if __name__ == "__main__":
    unittest.main()
